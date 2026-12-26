# SPDX-License-Identifier: GPL-3.0-or-later
"""Krita's own window parts in the Stippla look: menus, tabs, panel titles, dividers, scroll bars, status bar.

Each part gets a style of its own (nothing is set on the whole application, that would slow Krita down).
Parts that Krita or Qt create later pass through skin(), called from the event filter in naming.py.
"""
from __future__ import annotations

from PyQt6.QtCore import QEvent, QObject, QSize, Qt, QTimer
from PyQt6.QtGui import QBrush
from PyQt6.QtWidgets import (
    QDockWidget, QHBoxLayout, QLabel, QMainWindow, QMdiArea, QMenu, QProxyStyle, QScrollBar, QStyle, QTabBar,
    QToolBar, QToolButton, QWidget,
)

from . import config, frame, i18n, panels, theme, ui
from .log import log

TITLE_HEIGHT = 36
PLAIN_TITLE = "KoDockWidgetTitleBar"  # panels with extra controls in their title keep Krita's


# ---------- styles ----------
def _dock_tabs() -> str:
    t = theme.t
    return (
        "QTabBar { qproperty-drawBase: 0; }"
        f"QTabBar::tab {{ background: {t['rail']}; color: {t['muted']}; border: none; height: {TITLE_HEIGHT}px;"
        f" padding: 0 8px; }}"
        f"QTabBar::tab:selected {{ background: {t['bg']}; color: {t['text']}; }}"
        f"QTabBar::tab:hover {{ color: {t['text']}; }}"
        f"QTabBar QToolButton {{ background: {t['rail']}; border: none; }}"
    )


def _file_tabs() -> str:
    t = theme.t
    return (
        "QTabBar { qproperty-drawBase: 0; }"
        f"QTabBar::tab {{ background: {t['rail']}; color: {t['muted']}; border: none; height: {TITLE_HEIGHT}px;"
        f" padding: 0 12px; }}"
        f"QTabBar::tab:selected {{ background: {t['bg']}; color: {t['text']}; }}"
        f"QTabBar::tab:hover {{ color: {t['text']}; }}"
    )


def _menu_bar() -> str:
    t = theme.t
    return (
        f"QMenuBar {{ background: {t['rail']}; color: {t['text']}; border: none; padding: 2px 6px;"
        f" font-family: {theme.FONT}; font-size: 13px; }}"
        "QMenuBar::item { background: transparent; padding: 5px 9px; border-radius: 7px; }"
        f"QMenuBar::item:selected, QMenuBar::item:pressed {{ background: {t['control']}; }}"
    )


def _scroll_bar() -> str:
    t = theme.t
    return (
        "QScrollBar { background: transparent; border: none; }"
        "QScrollBar:vertical { width: 12px; } QScrollBar:horizontal { height: 12px; }"
        f"QScrollBar::handle {{ background: {t['control_hover']}; border-radius: 3px; margin: 3px; }}"
        f"QScrollBar::handle:hover {{ background: {t['muted']}; }}"
        "QScrollBar::handle:vertical { min-height: 32px; } QScrollBar::handle:horizontal { min-width: 32px; }"
        "QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; border: none; }"
        "QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }"
    )


def _status_bar() -> str:
    t = theme.t
    return (
        f"QStatusBar {{ background: {t['bg']}; border-top: 1px solid {t['line']}; }}"
        "QStatusBar::item { border: none; }"
        f"QStatusBar QLabel, QStatusBar QToolButton, QStatusBar QPushButton {{ color: {t['muted']}; font-size: 12px; }}"
        "QStatusBar QToolButton, QStatusBar QPushButton { background: transparent; border: none; border-radius: 7px; padding: 0 6px; }"
        f"QStatusBar QToolButton:hover, QStatusBar QPushButton:hover {{ background: {t['control']}; }}"
    )


class _Dividers(QProxyStyle):
    """1 px lines between the panels, with a little room around them to grab. Only the main window uses it:
    a style sheet there would restyle all 5000 widgets inside and cost a second at every start."""

    WIDTH = 5

    def pixelMetric(self, metric, option=None, widget=None):
        if metric == QStyle.PixelMetric.PM_DockWidgetSeparatorExtent:
            return self.WIDTH
        return super().pixelMetric(metric, option, widget)

    def drawPrimitive(self, element, option, painter, widget=None):
        if element != QStyle.PrimitiveElement.PE_IndicatorDockWidgetResizeHandle:
            return super().drawPrimitive(element, option, painter, widget)
        r = option.rect
        painter.fillRect(r, theme.qcolor("bg"))
        if r.width() < r.height():
            painter.fillRect(r.x() + r.width() // 2, r.y(), 1, r.height(), theme.qcolor("line"))
        else:
            painter.fillRect(r.x(), r.y() + r.height() // 2, r.width(), 1, theme.qcolor("line"))


def _tool_bar() -> str:
    return f"QToolBar {{ background: {theme.t['rail']}; border: none; }}"


def _set(w: QWidget, css: str):
    if w.styleSheet() != css:
        w.setStyleSheet(css)


# ---------- parts created at any time ----------
def skin(w: QWidget):
    """Called when Qt prepares a widget for its first appearance."""
    if isinstance(w, QMenu):
        ui.skin_menu(w)
    elif isinstance(w, QTabBar):
        parent = w.parent()
        if isinstance(parent, QMainWindow):
            _panel_tab_font(w)
            _set(w, _dock_tabs())
        elif isinstance(parent, QMdiArea):
            _file_tab_bar(w)
    elif isinstance(w, QScrollBar) and not w.styleSheet():
        _set(w, _scroll_bar())


_MARK = "/* stippla */"
_keepers: list[QObject] = []  # Python drops the helper together with its wrapper of Krita's bar otherwise


class _TabKeeper(QObject):
    """Krita writes this bar's style again after a theme switch (the close button image): ours goes back behind it."""

    def eventFilter(self, bar, ev):
        if ev.type() == QEvent.Type.StyleChange and _MARK not in bar.styleSheet():
            QTimer.singleShot(0, self.again)
        return False

    def again(self):
        if self in _keepers and _MARK not in self.parent().styleSheet():
            _file_tab_bar(self.parent())

    def gone(self):
        if self in _keepers:
            _keepers.remove(self)


class _FontKeeper(QObject):
    """Krita gives the panel tabs its small font again whenever panels move: ours goes back."""

    def eventFilter(self, bar, ev):
        if ev.type() == QEvent.Type.FontChange and bar.font().families() != theme.font(13, 600).families():
            QTimer.singleShot(0, self.again)
        return False

    def again(self):
        if self in _keepers:
            self.parent().setFont(theme.font(13, 600))

    def gone(self):
        if self in _keepers:
            _keepers.remove(self)


def _panel_tab_font(bar: QTabBar):
    """Not in the style: tabs are measured in the widget's own font."""
    if not bar.property("stippla_font"):
        bar.setProperty("stippla_font", True)
        _keepers.append(_FontKeeper(bar))
        bar.installEventFilter(_keepers[-1])
        bar.destroyed.connect(_keepers[-1].gone)
    bar.setFont(theme.font(13, 600))


def _file_tab_bar(bar: QTabBar):
    if not bar.property("stippla_own"):
        bar.setProperty("stippla_own", True)
        bar.setIconSize(QSize(0, 0))  # our logo is already in the title bar
        _keepers.append(_TabKeeper(bar))
        bar.installEventFilter(_keepers[-1])
        bar.destroyed.connect(_keepers[-1].gone)
    bar.setFont(theme.font(13))
    _set(bar, bar.styleSheet().split(_MARK)[0] + _MARK + _file_tabs())


# ---------- panel titles ----------
class PanelTitle(QWidget):
    """Flat title. Panels that share a place already have their name on the tab: there it folds away."""

    def __init__(self, dock: QDockWidget):
        super().__init__(dock)
        self._dock = dock
        self.setObjectName("StipplaPanelTitle")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 0, 6, 0)
        lay.setSpacing(2)
        self._name = QLabel(dock.windowTitle())
        self._name.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        lay.addWidget(self._name, 1)
        self._buttons = []
        for icon, tip, run in (("float", "Float", lambda: dock.setFloating(not dock.isFloating())),
                               ("close", "Close", dock.close)):
            b = QToolButton()
            b.setProperty("icon_name", icon)
            b.setFixedSize(28, 28)
            b.setIconSize(QSize(16, 16))
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            i18n.live(b.setToolTip, tip)
            b.clicked.connect(run)
            lay.addWidget(b)
            self._buttons.append(b)
        self._folded = False
        self.restyle()
        theme.signals.changed.connect(self.restyle)
        dock.windowTitleChanged.connect(self._name.setText)
        dock.topLevelChanged.connect(self._later)
        dock.dockLocationChanged.connect(self._later)
        dock.visibilityChanged.connect(self._later)

    def restyle(self):
        t = theme.t
        self.setStyleSheet(
            f"#StipplaPanelTitle {{ background: {t['bg']}; }}"
            f"QLabel {{ color: {t['text']}; {theme.SEMI} font-size: 13px; }}"
            "QToolButton { background: transparent; border: none; border-radius: 8px; }"
            f"QToolButton:hover {{ background: {t['control']}; }}"
        )
        for b in self._buttons:
            b.setIcon(theme.icon(b.property("icon_name"), "muted", 16))

    def _later(self, *_):
        QTimer.singleShot(0, self.fold)

    def fold(self):
        window = self._dock.parentWidget()
        folded = (not self._dock.isFloating() and isinstance(window, QMainWindow)
                  and bool(window.tabifiedDockWidgets(self._dock)))
        if folded != self._folded:
            self._folded = folded
            for w in (self._name, *self._buttons):
                w.setVisible(not folded)
            self.updateGeometry()

    def sizeHint(self):
        return QSize(60, 0 if self._folded else TITLE_HEIGHT)

    minimumSizeHint = sizeHint


def _titles(window: QMainWindow):
    for dock in window.findChildren(QDockWidget):
        bar = dock.titleBarWidget()
        if bar is not None and bar.metaObject().className() == PLAIN_TITLE:
            title = PanelTitle(dock)
            dock.setTitleBarWidget(title)
            title.fold()


# ---------- the whole window ----------
class _Look(QObject):
    def __init__(self, window: QMainWindow):
        super().__init__(window)
        self._window = window
        self._titled = False
        theme.signals.changed.connect(self.restyle)

    def restyle(self):
        frame.repaint_all()
        self._dress()
        try:
            self._foreign()
        except RuntimeError as e:  # a widget that went away meanwhile
            log(f"workspace: {e}")
        self.panels()

    def panels(self):
        try:
            panels.dress(self._window)
        except Exception as e:  # noqa: BLE001
            log(f"panels: {e!r}")

    def _dress(self):
        w = self._window
        for bar in w.findChildren(QToolBar):
            _set(bar, _tool_bar())
        _set(w.menuBar(), _menu_bar())
        _set(w.statusBar(), _status_bar())
        w.statusBar().setFixedHeight(26)
        for lab in w.statusBar().findChildren(QLabel, options=Qt.FindChildOption.FindDirectChildrenOnly):
            lab.setContentsMargins(0, 0, 0, 0)  # Krita's 5 px would cut the text in a 26 px bar
        for bar in w.findChildren(QTabBar):
            skin(bar)
        for bar in w.findChildren(QScrollBar):
            if bar.styleSheet().startswith("QScrollBar"):
                _set(bar, _scroll_bar())
        for menu in w.findChildren(QMenu):
            if menu.property("stippla_menu"):
                ui.skin_menu(menu)
        if mdi := w.findChild(QMdiArea):
            mdi.setBackground(QBrush(theme.qcolor("canvas")))

    def _foreign(self):
        """What Krita misses in a live switch: widgets with a style of their own keep the old palette."""
        for w in self._window.findChildren(QWidget):
            css = w.styleSheet()
            if css and w.property("stippla_own") is None and not _ours(w):
                w.setStyleSheet("")
                w.setStyleSheet(css)

    def titles(self):
        if not self._titled:
            self._titled = True
            _titles(self._window)


def _ours(w) -> bool:
    if isinstance(w, (QMainWindow, QMenu, QTabBar, QScrollBar)):
        return True
    while w is not None:
        if w.objectName().startswith("Stippla") or w.objectName() == "stippla_tools" or w.inherits("QStatusBar"):
            return True
        w = w.parentWidget()
    return False


def install(window: QMainWindow):
    window._stippla_look = look = _Look(window)
    try:
        look.titles()
    except Exception as e:  # noqa: BLE001
        log(f"workspace: panel titles failed: {e!r}")
    look._style = _Dividers("fusion")  # keep a reference
    window.setStyle(look._style)
    look._dress()
    look.panels()


# ---------- tool bars on the home screen ----------
class HomeBars:
    """The home screen has no use for tool bars: put them away there, bring the same ones back in the workspace.

    Krita remembers which bars are visible when it closes, also when that happens on the home screen; so the
    list is kept in our state file until the bars are back.
    """

    KEY = "bars_put_away"

    def __init__(self, window: QMainWindow):
        self._window = window

    def away(self):
        shown = [b.objectName() for b in self._window.findChildren(QToolBar) if not b.isHidden() and b.objectName()]
        if shown:
            state = config.read_state()
            state[self.KEY] = sorted({*state.get(self.KEY, []), *shown})
            config.write_state(state)
            for name in shown:
                self._window.findChild(QToolBar, name).hide()

    def back(self):
        state = config.read_state()
        names = state.pop(self.KEY, None)
        if names:
            for name in names:
                if bar := self._window.findChild(QToolBar, name):
                    bar.show()
            config.write_state(state)
