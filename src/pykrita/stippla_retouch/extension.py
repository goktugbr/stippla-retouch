# SPDX-License-Identifier: GPL-3.0-or-later
from __future__ import annotations

import time

from krita import Extension, Krita  # type: ignore
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import QApplication

from . import APP_NAME, __version__, brand, config, frame, genfill, i18n, layout, naming, panels, shortcuts, theme, toolbar, ui
from .log import log

ACTIONS = [
    # name, English text (see i18n), handler attribute
    ("stippla_generative_fill", "AI Fill…", "_generative_fill"),
    ("stippla_content_aware_fill", "Smart Remove", "_content_aware_fill"),
    ("stippla_ai_edit", "Edit selection with AI…", "_ai_edit"),
    ("stippla_select_subject", "Select subject", "_select_subject"),
    ("stippla_edit_toolbar", "Edit toolbar…", "_edit_toolbar"),
    ("stippla_standard_layout", "Reset to standard layout", "_apply_layout"),
    ("stippla_classic_shortcuts", "Apply classic shortcuts", "_apply_shortcuts"),
    ("stippla_eraser", "Eraser", "_eraser"),
    ("stippla_clone", "Clone stamp", "_clone"),
    ("stippla_settings", "Stippla settings…", "_settings"),
    ("stippla_about", "About Stippla Retouch", "_about"),
]


class RetouchExtension(Extension):
    def __init__(self, parent):
        super().__init__(parent)
        self._cfg = config.load()
        self._bars = []
        self._homes = []
        self._gestures = []
        i18n.prepare()
        theme.prepare()
        panels.prepare()
        genfill.hide_krita_bar(self._cfg)
        frame.lower()
        frame.remember()
        naming.install()  # before any window: the crash-recovery prompt comes first
        log(f"{APP_NAME} {__version__} loading, config={self._cfg.get('_path', 'defaults')}")

    def setup(self):
        notifier = Krita.instance().notifier()
        notifier.setActive(True)
        notifier.windowCreated.connect(self._on_window_created)
        from . import dev

        dev.start()

    def createActions(self, window):
        for name, text, handler in ACTIONS:
            action = window.createAction(name, i18n.tr(text), "tools/scripts")
            i18n.live(action.setText, text)
            action.triggered.connect(getattr(self, handler))

    # ---------- window ----------
    def _on_window_created(self):
        window = Krita.instance().activeWindow()
        if window is None:
            return
        started = time.perf_counter()
        qwin = window.qwindow()
        brand.apply(qwin)
        try:
            theme.install(qwin)
        except Exception as e:  # noqa: BLE001
            log(f"theme failed: {e!r}")
        self._add_menu(qwin)
        naming.rename_actions()
        i18n.sync_ai_plugin()
        i18n.name_styles()
        self._bars.append(genfill.GenerativeFillBar(qwin, self._cfg))
        try:
            from . import home

            if h := home.install(qwin):
                self._homes.append(h)
        except Exception as e:  # noqa: BLE001
            log(f"home screen failed: {e!r}")
        try:
            from . import gestures

            self._gestures.append(gestures.install(qwin))
        except Exception as e:  # noqa: BLE001
            log(f"canvas gestures failed: {e!r}")
        try:
            toolbar.install(qwin)
        except Exception as e:  # noqa: BLE001
            log(f"toolbar failed: {e!r}")
        app = QApplication.instance()
        if not app.property("stippla_language"):
            app.setProperty("stippla_language", True)
            app.applicationStateChanged.connect(
                lambda s: i18n.refresh() if s == Qt.ApplicationState.ApplicationActive else None
            )
        frame.place(qwin)
        QTimer.singleShot(0, lambda: self._show(qwin))
        log(f"window ready, our part took {(time.perf_counter() - started) * 1000:.0f} ms")
        state = config.read_state()
        if self._cfg.get("apply_layout_on_first_run", True) and not state.get("layout_applied"):
            self._first_layout(qwin)
        if self._cfg.get("force_classic_shortcuts", True):
            QTimer.singleShot(500, shortcuts.ensure_classic)

    def _show(self, qwin):
        """Everything is in place: draw it once, then let Windows show it."""
        try:
            qwin.repaint()
        finally:
            frame.lift()

    def _first_layout(self, qwin):
        """The first time, once a picture is open: Krita hides its panels on the start screen and puts its own
        arrangement back with the first picture, which would end up mixed with ours."""
        timer = QTimer(qwin)

        def look():
            stack = qwin.centralWidget()
            page = stack.currentWidget() if hasattr(stack, "currentWidget") else None
            if page is not None and not page.inherits("QMdiArea"):
                return  # still on the start screen
            timer.stop()
            QTimer.singleShot(300, lambda: self._apply_first_layout(qwin))

        timer.timeout.connect(look)
        timer.start(500)

    def _apply_first_layout(self, qwin):
        layout.apply(qwin)
        state = config.read_state()
        state["layout_applied"] = True
        config.write_state(state)

    def _add_menu(self, qwin):
        bar = qwin.menuBar()
        menu = bar.addMenu("Stippla")
        app = Krita.instance()
        for i, (name, _, _) in enumerate(ACTIONS):
            if name in ("stippla_edit_toolbar", "stippla_about"):
                menu.addSeparator()
            if name == "stippla_edit_toolbar":
                theme.add_menu(menu)
                i18n.add_menu(menu)
            if name in toolbar.MODES:
                continue  # tools: they live in the toolbar and have shortcuts
            if action := app.action(name):
                menu.addAction(action)

        # Select Subject belongs in the Select menu as well
        select_all, subject = app.action("select_all"), app.action("stippla_select_subject")
        for top in bar.actions():
            if subject and top.menu() and select_all in top.menu().actions():
                top.menu().addSeparator()
                top.menu().addAction(subject)

    def _bar(self):
        window = Krita.instance().activeWindow()
        if window is None:
            return None
        qwin = window.qwindow()
        return next((b for b in self._bars if b.parent() is qwin), None)

    # ---------- handlers ----------
    def _generative_fill(self):
        if bar := self._bar():
            bar.open_prompt("fill")

    def _content_aware_fill(self):
        if bar := self._bar():
            bar.run("remove")

    def _ai_edit(self):
        if bar := self._bar():
            bar.open_prompt("edit")

    def _eraser(self):
        from . import gestures

        gestures.eraser()

    def _clone(self):
        toolbar.clone()

    def _select_subject(self):
        from . import subject

        if window := Krita.instance().activeWindow():
            subject.select(window.qwindow())

    def _edit_toolbar(self):
        toolbar.edit()

    def _apply_layout(self):
        if window := Krita.instance().activeWindow():
            layout.apply(window.qwindow())

    def _apply_shortcuts(self):
        shortcuts.ensure_classic(force=True)

    def _settings(self):
        window = Krita.instance().activeWindow()
        ui.show_settings(window.qwindow() if window else None)

    def _about(self):
        window = Krita.instance().activeWindow()
        ui.show_about(window.qwindow() if window else None)
