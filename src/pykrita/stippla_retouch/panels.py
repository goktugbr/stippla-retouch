# SPDX-License-Identifier: GPL-3.0-or-later
"""The colour, layer and AI panels in the Stippla look: fields as filled shapes without outlines, one background.

The AI plugin's files stay as they are. It writes some colours in code each time its state changes (the prompt's title
and outline) or paints them itself (the box for generated images); prepare() hooks in behind those few places.
Nothing here may stop Krita or the plugin: whatever a new plugin version renames is skipped and logged.
"""
from __future__ import annotations

import sys

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QPainter, QPalette
from PyQt6.QtWidgets import (
    QAbstractItemView, QAbstractSpinBox, QComboBox, QDockWidget, QFrame, QMainWindow, QTableView, QTreeView,
)

from . import config, i18n, theme
from .log import log

FIELDS = ("imageDiffusion", "KisLayerBox")  # panels whose lists and number fields lose their outline
COLOURS = "ColorSelectorNg"


def _combo() -> str:
    t = theme.t
    return (
        f"QComboBox {{ background: {t['surface']}; color: {t['text']}; border: none; border-radius: 9px; padding: 0 4px 0 8px; }}"
        f"QComboBox:hover {{ background: {t['control']}; }}"
        f"QComboBox:focus {{ border: 1px solid {t['accent']}; }}"
        "QComboBox::drop-down { border: none; width: 22px; }"
        f"QComboBox::down-arrow {{ image: url({theme.icon_file('down', 'muted')}); width: 14px; height: 14px; }}"
    )


def _put(w, css: str):
    w.setProperty("stippla_own", True)  # a theme switch leaves its style to us, see workspace._foreign
    if w.styleSheet() != css:
        w.setStyleSheet(css)


def dress(window: QMainWindow):
    """Once at the start and again after every theme switch."""
    for name in FIELDS:
        dock = window.findChild(QDockWidget, name)
        if dock is None:
            continue
        for box in dock.findChildren(QComboBox):
            if not box.styleSheet() or box.property("stippla_own"):
                _put(box, _combo())
        for spin in dock.findChildren(QAbstractSpinBox):
            spin.setFrame(False)
        for tree in dock.findChildren(QTreeView):
            tree.setFrameShape(QFrame.Shape.NoFrame)
        for w in dock.findChildren(QFrame, "GenerationPromptFrame"):
            if hasattr(w.parentWidget().parentWidget(), "update_generate_options"):
                _prompt(w.parentWidget().parentWidget())
    if dock := window.findChild(QDockWidget, COLOURS):
        for table in dock.findChildren(QTableView):  # recent and common colours
            _base(table, "bg")


def _base(view: QAbstractItemView, colour: str):
    for w in (view, view.viewport()):
        p = w.palette()
        p.setColor(QPalette.ColorRole.Base, theme.qcolor(colour))
        w.setPalette(p)


# ---------- the AI plugin ----------
def _prompt(panel):
    """Title and field of the prompt; panel is the plugin's GenerationWidget."""
    t = theme.t
    _put(panel.prompt_frame, "QFrame#GenerationPromptFrame { border: none; }")
    for b in (panel.mode_button, panel.mode_menu_button):
        _put(b, f"QToolButton {{ background: transparent; color: {t['text']}; border: none; border-radius: 8px;"
                f" padding: 2px 5px; {theme.SEMI} }}"
                f"QToolButton:hover {{ background: {t['control']}; }}"
                "QToolButton::menu-indicator { image: none; }")
    size = panel.mode_button.sizeHint().expandedTo(panel.mode_button.minimumSize())
    panel.mode_button.setFixedWidth(size.width())
    _field(panel.region_prompt)


def _field_css(line: str) -> str:
    t = theme.t
    return (f"QFrame#ActiveRegionWidget {{ background-color: {t['surface']}; border: 1px solid {t[line]};"
            " border-radius: 6px; }")


def _field(prompt):
    """The plugin swaps between these two styles when the field gets and loses the focus."""
    from ai_diffusion.ui import region  # type: ignore

    region.ActiveRegionWidget._style_base = _field_css("surface")
    region.ActiveRegionWidget._style_focus = _field_css("accent")
    for w in (prompt, *prompt.findChildren(region.ActiveRegionWidget)):
        if isinstance(w, region.ActiveRegionWidget):
            w.__dict__.pop("_style_focus", None)  # the plugin's own colour for this mode
            focused = w.positive.has_focus or w.negative.has_focus
            _put(w, w._style_focus if focused else w._style_base)


def _reel(self, _event):
    """The strip of generated images: the plugin's own, with a filled background in place of the outline."""
    from ai_diffusion.ui import history  # type: ignore

    p = QPainter(self)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(theme.qcolor("surface"))
    p.drawRoundedRect(QRectF(self.rect()), 9, 9)
    inside = self.rect().adjusted(1, 1, -2, -2)
    if not self._items:
        p.setPen(theme.qcolor("muted"))
        p.drawText(inside, Qt.AlignmentFlag.AlignCenter, history._("No generated images yet."))
    else:
        p.setClipRect(inside)
        for i, item in enumerate(self._items):
            r = self._item_rect(i)
            if r.right() >= 0 and r.left() <= self.width():
                self._paint_item(p, item, r)
    p.end()


def _without_comfy():
    """No ComfyUI on this computer: one calm line in the panel, and one try at the start instead of five."""
    from ai_diffusion.model.connection import ConnectionState  # type: ignore
    from ai_diffusion.model.root import root  # type: ignore
    from ai_diffusion.settings import ServerMode, settings  # type: ignore
    from ai_diffusion.ui import diffusion  # type: ignore

    update, autostart = diffusion.ConnectionWidget.update_content, root.autostart

    def update_content(self):
        update(self)
        if not self.property("stippla_live"):
            self.setProperty("stippla_live", True)
            self._connect_status.setWordWrap(True)
            i18n.signals.changed.connect(self.update_content)
        if settings.server_mode is ServerMode.external and root.connection.state in (
                ConnectionState.disconnected, ConnectionState.connecting, ConnectionState.error):
            self._connect_status.setText(i18n.tr(i18n.NO_AI))
            self._connect_error.setVisible(False)

    async def once(signal_server_change):
        if settings.server_mode is not ServerMode.external:
            return await autostart(signal_server_change)
        if client := root.connection.create_client(settings):  # started by hand, perhaps
            await root.connection._connect(client)

    diffusion.ConnectionWidget.update_content = update_content
    root.autostart = once


def prepare():
    """At plugin load: the AI plugin is imported before us, its panels are built after us."""
    if "ai_diffusion" not in sys.modules:
        return
    try:
        from ai_diffusion.ui import generation, history  # type: ignore
        from ai_diffusion.ui import theme as ai_theme  # type: ignore

        ai_theme.is_dark = theme.dark  # it looked before our theme was set: wrong icons at the first start after a change
        update = generation.GenerationWidget.update_generate_options
        icon = ai_theme.icon

        def update_generate_options(self, *args):
            update(self)
            try:
                _prompt(self)
            except Exception as e:  # noqa: BLE001
                log(f"panels: prompt keeps the plugin's colours: {e!r}")

        # dark=False: a dark icon for the coloured title; ours has the panel's background
        ai_theme.icon = lambda name, dark=None: icon(name, theme.dark if dark is False else dark)
        generation.GenerationWidget.update_generate_options = update_generate_options
        if all(hasattr(history.PreviewReel, n) for n in ("_item_rect", "_paint_item", "rebuild")):
            history.PreviewReel.paintEvent = _reel
    except Exception as e:  # noqa: BLE001
        log(f"panels: the AI panel keeps its own look: {e!r}")
    try:
        if not config.load().get("comfyui_launch"):
            _without_comfy()
    except Exception as e:  # noqa: BLE001
        log(f"panels: the AI panel keeps its own messages: {e!r}")
