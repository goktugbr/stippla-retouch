# SPDX-License-Identifier: GPL-3.0-or-later
"""Classic canvas gestures that depend on the active tool.

Krita's input profile is the same for every tool, so a modifier can only mean one
thing there: with "Shift = line tool" (Krita's own classic profile) Shift could never add
to a selection. The "Stippla (Classic)" profile leaves plain Shift and Ctrl to the
tools, and this filter on the canvas adds the usual behaviour per tool:

  * brush:            Shift+click = straight line from the last stroke, Shift+drag = straight line
  * paint/select/fill: Ctrl+drag = Move tool for the duration of the drag
  * paint tools:      1..9, 0 = opacity 10..90, 100 % (two quick digits = exact value)
  * selection tools:  arrows nudge the selection outline (Shift = 10 px)
  * transform:        proportional scaling is on by default; Enter / Esc go back to the previous tool
  * wheel:            scrolls (Ctrl = sideways, Shift = faster); Alt+wheel zooms (input profile)
"""
from __future__ import annotations

import sys
import time

from PyQt6.QtCore import Q_ARG, QEvent, QMetaObject, QObject, QPoint, QPointF, Qt, QTimer
from PyQt6.QtWidgets import QMainWindow, QToolButton, QWidget

from .log import log

BRUSH = "KritaShape/KisToolBrush"
LINE = "KritaShape/KisToolLine"
MOVE = "KritaTransform/KisToolMove"
TRANSFORM = "KisToolTransform"

PAINT_TOOLS = {BRUSH, LINE, "KritaShape/KisToolMultiBrush", "KritaShape/KisToolDyna", "KisToolPencil"}
SELECT_TOOLS = {
    "KisToolSelectRectangular", "KisToolSelectElliptical", "KisToolSelectOutline", "KisToolSelectContiguous",
    "KisToolSelectSimilar", "KisToolSelectPolygonal", "KisToolSelectMagnetic", "KisToolSelectPath",
    "SelectSegmentFromRectTool", "SelectSegmentFromPointTool",
}
# Click-by-click tools keep Ctrl for themselves: switching away would drop their unfinished outline.
CTRL_MOVE_TOOLS = (PAINT_TOOLS | SELECT_TOOLS | {"KritaFill/KisToolFill", "KritaFill/KisToolGradient"}) - {
    "KisToolSelectPolygonal", "KisToolSelectMagnetic", "KisToolSelectPath",
}
CANVAS_CLASSES = ("KisOpenGLCanvas2", "KisQPainterCanvas")
ARROWS = {
    Qt.Key.Key_Left: (-1, 0), Qt.Key.Key_Right: (1, 0), Qt.Key.Key_Up: (0, -1), Qt.Key.Key_Down: (0, 1),
}
WHEEL_STEP = 0.6  # screen px per wheel unit: 72 px per notch (Krita's own wheel pan is fixed at 10 px)
DRAG_THRESHOLD = 4  # px on screen: below this a Shift press is a click

T = QEvent.Type
PRESS = (T.MouseButtonPress, T.TabletPress)
MOVES = (T.MouseMove, T.TabletMove)
RELEASE = (T.MouseButtonRelease, T.TabletRelease)
KEYS = (T.ShortcutOverride, T.KeyPress)
MOD_MASK = (
    Qt.KeyboardModifier.ShiftModifier | Qt.KeyboardModifier.ControlModifier
    | Qt.KeyboardModifier.AltModifier | Qt.KeyboardModifier.MetaModifier
)


def _krita():
    from krita import Krita  # type: ignore

    return Krita.instance()


class CanvasGestures(QObject):
    """One per main window; watches its canvases."""

    def __init__(self, window: QMainWindow):
        super().__init__(window)
        self._window = window
        self._tools: list[QToolButton] = []
        self._tool = ""
        self._before_transform = BRUSH
        self._canvases: set[int] = set()
        self._back_to: str | None = None  # tool to return to after a temporary switch
        self._line_from: QPointF | None = None  # Shift press position (widget px) until it becomes a drag
        self._last_point: tuple[str, QPointF] | None = None  # document id, image px
        self._digit: tuple[float, int] = (0.0, 0)
        notifier = _krita().notifier()
        notifier.viewCreated.connect(lambda *_: QTimer.singleShot(0, self.watch))
        self.watch()

    # ---------- setup ----------
    def watch(self):
        """Attach to canvases we have not seen yet."""
        for w in self._window.findChildren(QWidget):
            if w.metaObject().className() in CANVAS_CLASSES and id(w) not in self._canvases:
                key = id(w)
                self._canvases.add(key)
                w.destroyed.connect(lambda *_, key=key: self._canvases.discard(key))
                w.installEventFilter(self)
        if not self._tools:
            self._tools = [
                b for b in self._window.findChildren(QToolButton)
                if b.isCheckable() and ("KisTool" in b.objectName() or b.objectName().endswith("Tool"))
            ]
            for b in self._tools:
                b.toggled.connect(lambda on, name=b.objectName(): on and self._on_tool(name))
                if b.isChecked():
                    self._tool = b.objectName()

    def tool(self) -> str:
        return self._tool

    def _on_tool(self, name: str):
        if name == TRANSFORM and self._tool != TRANSFORM:
            self._before_transform = self._tool or BRUSH
            for ms in (0, 200, 600):  # Krita resets the option while the transform is being set up
                QTimer.singleShot(ms, self._keep_proportions)
        self._tool = name

    @staticmethod
    def _activate(tool: str):
        if action := _krita().action(tool):
            action.trigger()

    # ---------- events ----------
    def eventFilter(self, obj, ev):
        t = ev.type()
        try:
            if t in MOVES:
                return self._line_from is not None and self._on_line_move(ev)
            if t in PRESS:
                return self._on_press(obj, ev)
            if t in RELEASE:
                return self._on_release(ev)
            if t == T.Wheel:
                return self._on_wheel(ev)
            if t in KEYS:
                return self._on_key(ev, t)
            if t in (T.Enter, T.FocusIn):
                # Krita re-installs its own filter when a canvas gets focus; ours has to stay in front
                QTimer.singleShot(0, lambda: self._to_front(obj))
        except Exception as e:  # noqa: BLE001
            log(f"gestures: {e!r}")
            self._line_from = None
        return False

    def _to_front(self, canvas):
        try:
            canvas.installEventFilter(self)  # moves an already installed filter to the front
        except RuntimeError:
            pass  # the view was closed meanwhile

    def _on_press(self, canvas, ev) -> bool:
        if ev.button() != Qt.MouseButton.LeftButton or self._back_to is not None:
            return False
        mods = ev.modifiers() & MOD_MASK
        if mods == Qt.KeyboardModifier.ControlModifier:
            tool = self.tool()
            if tool in CTRL_MOVE_TOOLS and not _space_down():
                self._back_to = tool
                self._activate(MOVE)
        elif mods == Qt.KeyboardModifier.ShiftModifier:
            if self.tool() == BRUSH and not _space_down():
                self._back_to = BRUSH
                self._line_from = ev.position()
                self._activate(LINE)
        return False

    def _on_line_move(self, ev) -> bool:
        d = ev.position() - self._line_from
        if abs(d.x()) + abs(d.y()) < DRAG_THRESHOLD:
            return True  # still a click: keep the line tool at zero length
        self._line_from = None
        return False

    def _on_release(self, ev) -> bool:
        if ev.button() != Qt.MouseButton.LeftButton:
            return False
        clicked = self._line_from is not None
        self._line_from = None
        back, self._back_to = self._back_to, None
        pos = self._image_pos(ev.position())
        if back is None:
            if self.tool() == BRUSH:
                self._remember(pos)
            return False
        # let the temporary tool see the release first
        QTimer.singleShot(0, lambda: self._finish(back, clicked, pos))
        return False

    def _finish(self, back: str, clicked: bool, pos: QPointF | None):
        self._activate(back)
        if back != BRUSH or pos is None:
            return
        if clicked:
            try:
                self._line_to(pos)
            except Exception as e:  # noqa: BLE001
                log(f"gestures: line failed: {e!r}")
        if clicked or self.tool() == BRUSH:
            self._remember(pos)

    def _on_wheel(self, ev) -> bool:
        mods, d = ev.modifiers() & MOD_MASK, ev.angleDelta()
        if mods == Qt.KeyboardModifier.NoModifier:
            dx, dy = d.x(), d.y()
        elif mods == Qt.KeyboardModifier.ControlModifier:
            dx, dy = d.y(), 0
        elif mods == Qt.KeyboardModifier.ShiftModifier:
            dx, dy = d.x() * 4, d.y() * 4
        else:
            return False
        view = self._view()
        if view is None or ev.buttons() != Qt.MouseButton.NoButton:
            return False
        view.canvas().pan(QPoint(round(-dx * WHEEL_STEP), round(-dy * WHEEL_STEP)))
        ev.accept()
        return True

    def _on_key(self, ev, t) -> bool:
        key, mods = ev.key(), ev.modifiers() & MOD_MASK
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Escape) and self._tool == TRANSFORM:
            if t == T.ShortcutOverride and not ev.isAutoRepeat():
                # Krita applies / cancels on this same event; leave the tool once that is done
                QTimer.singleShot(150, self._leave_transform)
            return False
        if key in ARROWS and not (mods & ~Qt.KeyboardModifier.ShiftModifier):
            if self.tool() not in SELECT_TOOLS or not self._selection():
                return False
            if t == T.ShortcutOverride:
                ev.accept()  # otherwise the Move tool's nudge shortcut takes it
                return True
            step = 10 if mods else 1
            self._nudge(ARROWS[key][0] * step, ARROWS[key][1] * step)
            return True
        if Qt.Key.Key_0 <= key <= Qt.Key.Key_9 and mods == Qt.KeyboardModifier.NoModifier:
            if self.tool() not in PAINT_TOOLS:
                return False
            if t == T.ShortcutOverride:
                ev.accept()
                return True
            if not ev.isAutoRepeat():
                self._opacity(int(key) - int(Qt.Key.Key_0))
            return True
        return False

    # ---------- helpers ----------
    @staticmethod
    def _view():
        w = _krita().activeWindow()
        return w.activeView() if w else None

    def _image_pos(self, p: QPointF) -> QPointF | None:
        view = self._view()
        if view is None:
            return None
        inv, ok = view.flakeToCanvasTransform().inverted()
        return view.flakeToImageTransform().map(inv.map(p)) if ok else None

    @staticmethod
    def _doc_id():
        doc = _krita().activeDocument()
        return doc.rootNode().uniqueId().toString() if doc else None

    def _remember(self, pos: QPointF | None):
        doc = self._doc_id()
        self._last_point = (doc, pos) if doc and pos is not None else None

    def _line_to(self, pos: QPointF):
        doc = _krita().activeDocument()
        node = doc.activeNode() if doc else None
        if node is None or node.locked():
            return
        start = self._last_point[1] if self._last_point and self._last_point[0] == self._doc_id() else pos
        node.paintLine(start.toPoint(), pos.toPoint(), 1.0, 1.0, "ForegroundColor")
        doc.refreshProjection()

    @staticmethod
    def _selection():
        doc = _krita().activeDocument()
        return doc.selection() if doc else None

    def _nudge(self, dx: int, dy: int):
        doc = _krita().activeDocument()
        sel = self._selection()
        if sel is None:
            return
        from krita import Selection  # type: ignore

        x, y, w, h = sel.x(), sel.y(), sel.width(), sel.height()
        moved = Selection()  # a copy, so that the step can be undone
        moved.setPixelData(sel.pixelData(x, y, w, h), x + dx, y + dy, w, h)
        doc.setSelection(moved)

    def _opacity(self, digit: int):
        view = self._view()
        if view is None:
            return
        now, (then, first) = time.monotonic(), self._digit
        if now - then < 0.6:
            percent, self._digit = first * 10 + digit, (0.0, 0)
        else:
            percent, self._digit = (digit * 10 or 100), (now, digit)
        view.setPaintingOpacity(max(percent, 1) / 100)

    def _leave_transform(self):
        if self._tool == TRANSFORM:
            self._activate(self._before_transform)

    def _keep_proportions(self):
        """Scale proportionally by default: switch on the chain button of the tool options."""
        if self._tool != TRANSFORM:
            return
        for w in self._window.findChildren(QWidget, "aspectButton"):
            if _inside(w, "KisToolTransformConfigWidget"):
                QMetaObject.invokeMethod(w, "setKeepAspectRatio", Q_ARG(bool, True))
                return

def _inside(w: QWidget, class_name: str) -> bool:
    while w is not None:
        if w.metaObject().className() == class_name:
            return True
        w = w.parentWidget()
    return False


def _space_down() -> bool:
    """Space is not a Qt modifier, but Ctrl+Space / Shift+Space belong to zoom and rotate."""
    if sys.platform != "win32":
        return False
    import ctypes

    return bool(ctypes.windll.user32.GetKeyState(0x20) & 0x8000)


def eraser():
    """E: eraser "tool", i.e. the brush in eraser mode. B goes back to painting (see install)."""
    _krita().action(BRUSH).trigger()
    if view := CanvasGestures._view():
        view.setEraserMode(True)


def _painting():
    if view := CanvasGestures._view():
        if view.eraserMode():
            view.setEraserMode(False)


_brush_hooked = False


def install(window: QMainWindow) -> CanvasGestures:
    global _brush_hooked
    if not _brush_hooked and (action := _krita().action(BRUSH)):
        action.triggered.connect(lambda *_: _painting())
        _brush_hooked = True
    return CanvasGestures(window)
