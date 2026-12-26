# SPDX-License-Identifier: GPL-3.0-or-later
"""What Windows draws around our windows, and the curtain that hides the start until our first screen is ready."""
from __future__ import annotations

import ctypes
import re
import sys
from pathlib import Path

from PyQt6.QtCore import QByteArray, QEvent, QObject, QStandardPaths, Qt, QTimer
from PyQt6.QtGui import QWindow
from PyQt6.QtWidgets import QAbstractSpinBox, QApplication, QMainWindow, QWidget

from . import config, theme
from .log import log

_CLOAK, _DARK, _CAPTION, _TEXT = 13, 20, 35, 36  # DWMWINDOWATTRIBUTE


def _put(hwnd: int, attribute: int, value: int):
    if sys.platform == "win32":
        v = ctypes.c_int(value)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(hwnd), attribute, ctypes.byref(v), 4)


def _colorref(name: str) -> int:
    c = theme.qcolor(name)
    return c.red() | c.green() << 8 | c.blue() << 16


def paint(w: QWidget):
    """Title bar in our colours: the rail's for main windows, the page's for dialogs."""
    if w.testAttribute(Qt.WidgetAttribute.WA_WState_Created):
        hwnd = int(w.winId())
        _put(hwnd, _DARK, int(theme.dark))
        _put(hwnd, _CAPTION, _colorref("rail" if isinstance(w, QMainWindow) else "bg"))
        _put(hwnd, _TEXT, _colorref("text"))


def repaint_all():
    for w in QApplication.topLevelWidgets():
        if w.isVisible() and w.windowType() in (Qt.WindowType.Window, Qt.WindowType.Dialog):
            paint(w)


class Curtain(QObject):
    """Krita shows its window about a second before it is finished, with its own start page, and other
    plugins blink empty helper windows before that. They stay invisible (cloaked, not closed) until lift(). Dialogs, such
    as the crash recovery question, are never hidden."""

    LIMIT = 8000  # ms: whatever happens, the window appears

    def __init__(self, app):
        super().__init__(app)
        self._app = app
        self._hidden: list[int] = []
        self._strays: list[QWidget] = []
        self._timed = False
        app.installEventFilter(self)

    def eventFilter(self, obj, ev):
        t = ev.type()
        if t == QEvent.Type.PlatformSurface:  # its window exists now, but is not on screen yet
            if (ev.surfaceEventType() == ev.SurfaceEventType.SurfaceCreated and isinstance(obj, QWindow)
                    and obj.type() == Qt.WindowType.Window):
                self._hide(int(obj.winId()))
                self._keep_back(obj)
        elif t == QEvent.Type.Show and isinstance(obj, QMainWindow) and obj.isWindow():
            self._hide(int(obj.winId()))
            if not self._timed:
                self._timed = True
                QTimer.singleShot(self.LIMIT, lift)
        return False

    def _hide(self, hwnd: int):
        self._hidden.append(hwnd)
        _put(hwnd, _CLOAK, 1)

    def _keep_back(self, handle: QWindow):
        """Krita builds number fields without a parent and shows them before they reach their panel: those get no
        window on the screen at all."""
        for w in QApplication.topLevelWidgets():
            if w.windowHandle() is handle and isinstance(w, QAbstractSpinBox):
                w.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
                self._strays.append(w)

    def lift(self):
        self._app.removeEventFilter(self)
        for w in self._strays:
            try:
                w.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, False)
            except RuntimeError:
                pass  # gone already
        self._strays.clear()
        for hwnd in self._hidden:
            _put(hwnd, _CLOAK, 0)
        log("first screen shown")


_first_launch = False


def remember():
    """At plugin load, before Krita writes anything: was there ever a saved window place? Read from the file itself,
    because Krita's own answer is already filled in by then."""
    global _first_launch
    folder = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.GenericConfigLocation)
    try:
        saved = (Path(folder) / "kritarc").read_text(encoding="utf-8", errors="replace")
    except OSError:
        saved = ""
    _first_launch = not re.search(r"(?m)^ko_geometry=\S", saved)


class _Keeper(QObject):
    """Notes the window's place each time it is closed."""

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Type.Close and obj.isVisible():
            state = config.read_state()
            state["window"] = bytes(obj.saveGeometry().toBase64()).decode()
            config.write_state(state)
        return False


def place(window: QMainWindow):
    """While the window is still hidden: back to where it was closed (Qt brings it into view if that monitor is gone).
    On the very first launch: the monitor left of the main one, if there is one."""
    global _first_launch
    first, _first_launch = _first_launch, False
    window.installEventFilter(_Keeper(window))
    if saved := config.read_state().get("window"):
        if window.restoreGeometry(QByteArray.fromBase64(saved.encode())):
            return
    if not first:
        return  # closed before we kept the place ourselves: Krita has put it back
    main = QApplication.primaryScreen()
    left = [s for s in QApplication.screens() if s.geometry().center().x() < main.geometry().left()]
    if not left:
        return
    area = max(left, key=lambda s: s.geometry().right()).availableGeometry()  # the one next to the main monitor
    state = window.windowState()
    window.setWindowState(Qt.WindowState.WindowNoState)
    window.setGeometry(area.adjusted(40, 60, -40, -40))
    window.setWindowState(state | Qt.WindowState.WindowMaximized)
    log(f"first launch: opens at {area.x()},{area.y()} {area.width()}x{area.height()}")


_curtain: Curtain | None = None


def lower():
    """At plugin load, before Krita builds its window."""
    global _curtain
    app = QApplication.instance()
    if _curtain is None and not any(isinstance(w, QMainWindow) and w.isVisible() for w in app.topLevelWidgets()):
        _curtain = Curtain(app)


def lift():
    global _curtain
    if _curtain is not None:
        c, _curtain = _curtain, None
        c.lift()
