# SPDX-License-Identifier: GPL-3.0-or-later
"""Contextual task bar for AI Fill.

Appears at the bottom of the canvas whenever there is a selection (lasso, marquee,
magic wand...). It drives the krita-ai-diffusion plugin, which talks to the local
ComfyUI server:

  * AI Fill         - fill the selection from a text prompt (empty prompt = fill from surroundings)
  * Remove          - remove what is inside the selection and fill from the surroundings
  * Edit            - change the selection with an instruction, using an edit model (Qwen Edit / Flux Kontext)

Results come back as variations shown as a preview on the canvas; ◀ ▶ to browse,
"Apply" adds the chosen one as a new layer.
"""
from __future__ import annotations

import subprocess
import sys
import time

from PyQt6.QtCore import QEvent, QObject, Qt, QTimer
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QWidget,
)

from . import config, i18n, theme, ui
from .i18n import tr
from .log import log


def style() -> str:
    t = theme.t
    me = "#StipplaGenFillBar"
    return f"""
{me} {{ background: {t['float']}; border: none; border-radius: 14px; font-family: {theme.FONT}; }}
{me} QLabel {{ color: {t['text']}; font-size: 13px; background: transparent; }}
{me} QLineEdit {{ min-width: 340px; }}
{me} QProgressBar {{
    background: {t['control']}; border: none; border-radius: 3px;
    min-width: 200px; max-height: 6px; color: transparent;
}}
{me} QProgressBar::chunk {{ background: {t['accent']}; border-radius: 3px; }}
""" + ui.pills(me) + ui.field(me, "control")


IDLE, PROMPT, BUSY, RESULTS, OFFLINE = range(5)
VARIATIONS = 3
KRITA_BAR = "selectionActionBar"


def _ai():
    """Import the AI plugin lazily: it may be missing or still loading."""
    if "ai_diffusion" not in sys.modules:  # not there: asked several times a second, so do not search the disk for it
        return None
    try:
        from ai_diffusion.backend.api import InpaintMode  # type: ignore
        from ai_diffusion.model.connection import ConnectionState  # type: ignore
        from ai_diffusion.model.model import Workspace  # type: ignore
        from ai_diffusion.model.root import root  # type: ignore
        from ai_diffusion.settings import settings  # type: ignore

        return root, Workspace, InpaintMode, ConnectionState, settings
    except Exception as e:  # noqa: BLE001
        log(f"genfill: AI plugin not available: {e}")
        return None


def _button(text: str, tip: str = "", primary=False, icon="") -> QPushButton:
    b = ui.pill(text, tip, primary, icon)
    if not primary:
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    return b


def hide_krita_bar(cfg: dict):
    """At plugin load: Krita has a floating bar of its own for selections; two at once are too many.
    Only while the user has not chosen in Krita's settings (Tools: selection action bar)."""
    from krita import Krita  # type: ignore

    app = Krita.instance()
    if cfg.get("show_generative_fill_bar", True) and not app.readSetting("", KRITA_BAR, ""):
        app.writeSetting("", KRITA_BAR, "false")


class GenerativeFillBar(QFrame):
    def __init__(self, window: QMainWindow, cfg: dict):
        super().__init__(window)
        self._window = window
        self._cfg = cfg
        self._kind = "fill"
        self._state = IDLE
        self._results: list[tuple[str, int]] = []
        self._old_jobs: set[str] = set()
        self._index = 0
        self._model = None
        self._doc_id = None
        self._hooked_model = None
        self._started = 0.0
        self._connect_deadline = 0.0
        self._has_comfy = bool(cfg.get("comfyui_launch"))
        self._dismissed = False  # the "not set up" message was closed: not again in this session

        self.setObjectName("StipplaGenFillBar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        self._pages = QStackedWidget(self)
        outer = QHBoxLayout(self)
        outer.setContentsMargins(12, 12, 12, 12)
        outer.addWidget(self._pages)
        self._pages.addWidget(self._build_idle())
        self._pages.addWidget(self._build_prompt())
        self._pages.addWidget(self._build_busy())
        self._pages.addWidget(self._build_results())
        self._pages.addWidget(self._build_offline())

        self.restyle()
        theme.signals.changed.connect(self.restyle)
        i18n.signals.changed.connect(self._relabel)
        self._shadow = ui.Shadow(self, 14)
        self.hide()
        self._set_state(self._state)  # as wide as its first page, not the widest one
        window.installEventFilter(self)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._poll)
        self._timer.start(400)

    def restyle(self):
        self.setStyleSheet(style())
        ui.paint_icons(self)
        self._kind_icon()

    def _relabel(self):
        self._placeholder()
        self._busy_text()
        self._offline_label.setText(self._offline_text())  # the next poll adds the details
        self._set_state(self._state)  # new texts, new width

    def _placeholder(self):
        self._prompt.setPlaceholderText(tr(
            "What should change? e.g. 'make the shirt red'" if self._kind == "edit"
            else "What to add? Leave empty to match the surroundings"
        ))

    def _busy_text(self):
        self._busy_label.setText(tr({"remove": "Removing…", "edit": "Editing…"}.get(self._kind, "Generating…")))

    def _kind_icon(self):
        self._prompt_label.setPixmap(theme.pixmap("pencil" if self._kind == "edit" else "sparkle", "muted", 20))

    # ---------- pages ----------
    def _row(self) -> tuple[QWidget, QHBoxLayout]:
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        return w, lay

    def _build_idle(self):
        w, lay = self._row()
        fill = _button("AI Fill", "Fill the selection with what you describe (Ctrl+Shift+G)", primary=True, icon="sparkle")
        fill.clicked.connect(lambda: self.open_prompt("fill"))
        remove = _button("Remove", "Remove what is selected and fill from the surroundings (Shift+F5)", icon="eraser")
        remove.clicked.connect(lambda: self.run("remove"))
        edit = _button("Edit", "Change the selected area with an instruction", icon="pencil")
        edit.clicked.connect(lambda: self.open_prompt("edit"))
        lay.addWidget(fill)
        lay.addWidget(remove)
        lay.addWidget(edit)
        return w

    def _build_prompt(self):
        w, lay = self._row()
        self._prompt_label = QLabel()
        self._prompt = QLineEdit()
        ui.ring(self._prompt, 9)
        self._prompt.returnPressed.connect(lambda: self.run(self._kind))
        go = _button("Generate", "Enter", primary=True)
        go.clicked.connect(lambda: self.run(self._kind))
        close = _button("", "Close (Esc)", icon="close")
        close.clicked.connect(self.reset)
        lay.addWidget(self._prompt_label)
        lay.addWidget(self._prompt, 1)
        lay.addWidget(close)
        lay.addWidget(go)
        return w

    def _build_busy(self):
        w, lay = self._row()
        self._busy_label = QLabel(tr("Generating…"))
        self._progress = QProgressBar()
        self._progress.setRange(0, 100)
        cancel = _button("Cancel")
        cancel.clicked.connect(self.cancel)
        lay.addWidget(self._busy_label)
        lay.addWidget(self._progress, 1)
        lay.addWidget(cancel)
        return w

    def _build_results(self):
        w, lay = self._row()
        prev = _button("", "Previous", icon="left")
        prev.clicked.connect(lambda: self.browse(-1))
        self._counter = QLabel("1/1")
        self._counter.setMinimumWidth(44)
        self._counter.setAlignment(Qt.AlignmentFlag.AlignCenter)
        nxt = _button("", "Next", icon="right")
        nxt.clicked.connect(lambda: self.browse(1))
        apply = _button("Apply", "Add as a new layer", primary=True, icon="check")
        apply.clicked.connect(self.apply)
        more = _button("Generate more", "New variations with the same prompt", icon="add")
        more.clicked.connect(lambda: self.run(self._kind, keep=True))
        discard = _button("", "Discard", icon="close")
        discard.clicked.connect(self.discard)
        for x in (prev, self._counter, nxt, more, discard, apply):
            lay.addWidget(x)
        return w

    def _build_offline(self):
        w, lay = self._row()
        self._offline_label = QLabel(self._offline_text())
        start = _button("Start", primary=True)
        start.clicked.connect(self.start_comfyui)
        retry = _button("Reconnect")
        retry.clicked.connect(self.reconnect)
        lay.addWidget(self._offline_label)
        lay.addWidget(retry)
        lay.addWidget(start)
        close = _button("", "Close (Esc)", icon="close")
        close.clicked.connect(self._dismiss)
        lay.addWidget(close)
        self._retry_button = retry
        start.setVisible(self._has_comfy)
        close.setVisible(not self._has_comfy)
        return w

    def _offline_text(self) -> str:
        return tr("ComfyUI is not connected." if self._has_comfy else i18n.NO_AI)

    def _dismiss(self):
        self._dismissed = True
        self._set_state(IDLE)
        self.hide()

    def _no_ai(self) -> bool:
        """Nothing on this computer can answer: say so instead of asking for a prompt first."""
        ai = _ai()
        if ai is not None and (self._has_comfy or self._connected(ai)):
            return False
        self._dismissed = False
        self._retry_button.setVisible(ai is not None)
        self._set_state(OFFLINE)
        self.show()
        return True

    # ---------- helpers ----------
    def _set_state(self, state: int):
        self._state = state
        for i in range(self._pages.count()):  # the bar is as wide as the page it shows
            fit = QSizePolicy.Policy.Preferred if i == state else QSizePolicy.Policy.Ignored
            self._pages.widget(i).setSizePolicy(fit, QSizePolicy.Policy.Preferred)
        self._pages.setCurrentIndex(state)
        self._pages.updateGeometry()
        self.adjustSize()
        self._place()

    def _place(self):
        central = self._window.centralWidget()
        if central is None:
            return
        self.adjustSize()
        top_left = central.mapTo(self._window, central.rect().topLeft())
        x = top_left.x() + (central.width() - self.width()) // 2
        y = top_left.y() + central.height() - self.height() - 28
        self.move(max(x, 0), max(y, 0))
        self.raise_()

    def eventFilter(self, obj: QObject, ev: QEvent):
        if obj is self._window and ev.type() in (QEvent.Type.Resize, QEvent.Type.Show):
            QTimer.singleShot(0, self._place)
        return False

    def showEvent(self, ev):
        super().showEvent(ev)
        QTimer.singleShot(0, self._place)

    def keyPressEvent(self, ev):
        if ev.key() == Qt.Key.Key_Escape:
            if self._state == OFFLINE and not self._has_comfy:
                self._dismiss()
            else:
                self.reset() if self._state != RESULTS else self.discard()
            return
        super().keyPressEvent(ev)

    def _active_model(self):
        ai = _ai()
        if ai is None:
            return None, None
        root = ai[0]
        try:
            return root.model_for_active_document(), ai
        except Exception as e:  # noqa: BLE001
            log(f"genfill: no model: {e}")
            return None, ai

    def _connected(self, ai) -> bool:
        root, _, _, ConnectionState, _ = ai
        return root.connection.state is ConnectionState.connected

    def _hook(self, model):
        if model is self._hooked_model:
            return
        if self._hooked_model is not None:
            try:
                self._hooked_model.jobs.job_finished.disconnect(self._on_job_finished)
                self._hooked_model.progress_changed.disconnect(self._on_progress)
                self._hooked_model.error_changed.disconnect(self._on_error)
            except Exception:
                pass
        model.jobs.job_finished.connect(self._on_job_finished)
        model.progress_changed.connect(self._on_progress)
        model.error_changed.connect(self._on_error)
        self._hooked_model = model

    @staticmethod
    def _has_selection(doc) -> bool:
        if doc is None:
            return False
        try:
            sel = doc.selection()
            return sel is not None and sel.width() > 0 and sel.height() > 0
        except Exception:
            return False

    # ---------- polling ----------
    def _poll(self):
        from krita import Krita  # type: ignore

        if not self._cfg.get("show_generative_fill_bar", True):
            self.hide()
            return
        app = Krita.instance()
        doc = app.activeDocument()
        doc_id = doc.rootNode().uniqueId() if doc is not None else None
        if doc_id != self._doc_id:
            self._doc_id = doc_id
            if self._state in (PROMPT, RESULTS):
                self._set_state(IDLE)
                self._results = []
        if self._state in (BUSY, RESULTS, PROMPT):
            self.setVisible(doc is not None)
            return
        # "Deselect" is enabled exactly when there is a selection; asking for the selection itself copies it
        gate = app.action("deselect")
        if (gate is not None and not gate.isEnabled()) or not self._has_selection(doc):
            if self._state == OFFLINE and time.time() < self._connect_deadline:
                return  # keep showing the "starting" message
            self.hide()
            return
        model, ai = self._active_model()
        if ai is None or not self._connected(ai) and not self._has_comfy:
            if self._dismissed:
                return
            self._retry_button.setVisible(ai is not None)
            if self._state != OFFLINE:
                self._set_state(OFFLINE)
        elif not self._connected(ai):
            if self._state != OFFLINE:
                self._set_state(OFFLINE)
            if time.time() < self._connect_deadline:
                self._offline_label.setText(tr("Starting ComfyUI, connecting…"))
            else:
                err = ai[0].connection.error
                self._offline_label.setText(
                    tr("ComfyUI is not connected.") + (f"  ({err[:80]})" if err else "")
                )
        elif self._state == OFFLINE:
            self._set_state(IDLE)
        if not self.isVisible():
            self.show()
            self._place()

    # ---------- actions ----------
    def open_prompt(self, kind="fill"):
        from krita import Krita  # type: ignore

        if not self._has_selection(Krita.instance().activeDocument()):
            self._window.statusBar().showMessage(tr("Make a selection first (e.g. Lasso: L)"), 4000)
            return
        if self._no_ai():
            return
        self._kind = kind
        self._placeholder()
        self._kind_icon()
        self.show()
        self._set_state(PROMPT)
        self._prompt.setFocus()
        self._prompt.selectAll()

    def run(self, kind: str, keep=False):
        if self._no_ai():
            return
        model, ai = self._active_model()
        if model is None or ai is None:
            self._window.statusBar().showMessage(tr("The AI plugin is not ready"), 5000)
            return
        root, Workspace, InpaintMode, _, _ = ai
        if not self._connected(ai):
            self._set_state(OFFLINE)
            return
        self._kind = kind
        prompt = "" if kind == "remove" else self._prompt.text().strip()
        if kind == "edit" and not prompt:
            self._prompt.setFocus()
            return
        try:
            self._hook(model)
            model.workspace = Workspace.generation
            if kind == "edit":
                if not model.can_toggle_edit:
                    self._window.statusBar().showMessage(
                        tr("Editing needs an edit model (Qwen Image Edit / Flux Kontext)."), 6000
                    )
                    return
                model.edit_mode = True
            elif model.edit_mode:
                model.edit_mode = False
            model.strength = 1.0
            try:  # always work on the selection, not on a region layer
                from ai_diffusion.model.region import MaskSource  # type: ignore

                model.mask_source = MaskSource.selection
            except Exception:
                pass
            model.regions.positive = prompt
            if kind == "remove":
                model.inpaint.mode = InpaintMode.remove_object
            elif kind == "fill" and prompt:
                model.inpaint.mode = InpaintMode.add_object
            elif kind == "fill":
                model.inpaint.mode = InpaintMode.fill
            else:  # edit: let the edit model decide
                model.inpaint.mode = InpaintMode.automatic
            # 3 variations; the big edit model is slow, so one at a time there
            model.batch_count = 1 if kind == "edit" else VARIATIONS
            if not keep:
                self._old_jobs = {j.id for j in model.jobs if j.id}
            if not keep:
                self._discard_preview(model)
                self._results = []
            self._started = time.time()
            self._busy_text()
            self._progress.setValue(0)
            self._set_state(BUSY)
            log(f"genfill: run kind={kind} prompt={prompt!r}")
            model.generate()
        except Exception as e:  # noqa: BLE001
            log(f"genfill: generate failed: {e!r}")
            self._window.statusBar().showMessage(tr("Could not start generating: {0}", e), 8000)
            self._set_state(IDLE)

    def _on_progress(self, value: float):
        if self._state == BUSY:
            self._progress.setValue(int(value * 100))

    def _on_error(self, error):
        if self._state != BUSY or not error:
            return
        msg = getattr(error, "message", str(error))
        log(f"genfill: error {msg}")
        self._window.statusBar().showMessage(tr("AI error: {0}", msg), 10000)
        self._set_state(RESULTS if self._results else PROMPT)

    def _pending(self) -> bool:
        model = self._hooked_model
        if model is None:
            return False
        return any(j.state.name in ("queued", "executing") and j.id not in self._old_jobs for j in model.jobs)

    def _on_job_finished(self, job):
        # Jobs of this run finish one by one: show the first variation as soon as it is
        # there and keep adding the others to the ◀ ▶ list.
        if self._state not in (BUSY, RESULTS) or not job.id or job.id in self._old_jobs:
            return
        if any(jid == job.id for jid, _ in self._results):
            return
        try:
            n = len(job.results)
        except Exception:
            n = 0
        first_new = len(self._results)
        self._results.extend((job.id, i) for i in range(n))
        if self._state == BUSY:
            if not self._results:
                if not self._pending():
                    self._set_state(PROMPT)
                return
            self._index = first_new
            self._show_current()
            self._set_state(RESULTS)
        else:
            self._counter.setText(f"{self._index + 1}/{len(self._results)}" + (" …" if self._pending() else ""))
        if self._pending():
            self._counter.setText(f"{self._index + 1}/{len(self._results)} …")

    def _show_current(self):
        model = self._hooked_model
        if model is None or not self._results:
            return
        job_id, idx = self._results[self._index]
        try:
            model.jobs.select(job_id, idx)  # shows the preview layer on canvas
        except Exception as e:  # noqa: BLE001
            log(f"genfill: preview failed: {e!r}")
        self._counter.setText(f"{self._index + 1}/{len(self._results)}")

    def browse(self, step: int):
        if self._results:
            self._index = (self._index + step) % len(self._results)
            self._show_current()

    def apply(self):
        model = self._hooked_model
        if model is None or not self._results:
            return
        job_id, idx = self._results[self._index]
        try:
            model.apply_generated_result(job_id, idx)
            self._window.statusBar().showMessage(tr("Result added as a new layer"), 4000)
        except Exception as e:  # noqa: BLE001
            log(f"genfill: apply failed: {e!r}")
        self._results = []
        self._set_state(IDLE)

    def _discard_preview(self, model):
        try:
            model.jobs.selection = []
            model.hide_preview(delete_layer=True)
        except Exception:
            pass

    def discard(self):
        if self._hooked_model is not None:
            self._discard_preview(self._hooked_model)
        self._results = []
        self._set_state(IDLE)

    def cancel(self):
        if self._hooked_model is not None:
            self._hooked_model.cancel(active=True, queued=True)
        self._set_state(RESULTS if self._results else IDLE)

    def reset(self):
        self._set_state(IDLE)

    def reconnect(self):
        ai = _ai()
        if ai is None:
            return
        root, _, _, _, settings = ai
        conn = root.connection
        if client := conn.create_client(settings):
            conn.connect(client)

    def start_comfyui(self):
        cmd = config.launch_command(self._cfg)
        if not cmd:
            return
        flags = 0
        if sys.platform == "win32":
            flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW  # not detached: its log would stay empty
        try:
            subprocess.Popen(cmd, creationflags=flags, close_fds=True)
            log(f"genfill: started ComfyUI: {cmd}")
        except Exception as e:  # noqa: BLE001
            self._window.statusBar().showMessage(tr("Could not start ComfyUI: {0}", e), 8000)
            return
        self._connect_deadline = time.time() + 180
        self._offline_label.setText(tr("Starting ComfyUI, connecting…"))
        self._retry_connect()

    def _retry_connect(self):
        ai = _ai()
        if ai is None:
            return
        if self._connected(ai) or time.time() > self._connect_deadline:
            self._connect_deadline = 0
            return
        root = ai[0]
        state = root.connection.state.name
        if state not in ("connecting", "discover_models"):
            self.reconnect()
        QTimer.singleShot(5000, self._retry_connect)
