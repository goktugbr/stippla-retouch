# SPDX-License-Identifier: GPL-3.0-or-later
"""Stippla toolbar: grouped tools, editable by the user.

Krita's own ToolBox stays alive (hidden): it creates the tools and its buttons tell us
which tool is active. This docker only shows and triggers them.
"""
from __future__ import annotations

from krita import DockWidget, Krita, ManagedColor  # type: ignore
from PyQt6.QtCore import QPoint, QRect, QSize, Qt, QTimer
from PyQt6.QtGui import QColor, QIcon, QPainter, QPolygon
from PyQt6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QColorDialog, QDockWidget, QGridLayout, QMenu, QScrollArea, QToolBar,
    QToolButton, QTreeWidget, QTreeWidgetItem, QWidget,
)

from . import config, i18n, theme, ui
from .i18n import tr
from .log import log

DOCK_ID = "stippla_tools"
BRUSH = "KritaShape/KisToolBrush"
ERASER, CLONE = "stippla_eraser", "stippla_clone"  # brush modes that we show as tools
MODES = (ERASER, CLONE)

# Top to bottom; the first tool of a group is the one shown. Missing tools are skipped,
# so the object selection tools appear as soon as their plugin is installed.
DEFAULT = [
    ["KritaTransform/KisToolMove", "KisToolTransform"],
    ["KisToolSelectRectangular", "KisToolSelectElliptical"],
    ["KisToolSelectOutline", "KisToolSelectPolygonal", "KisToolSelectMagnetic", "KisToolSelectPath"],
    ["SelectSegmentFromRectTool", "SelectSegmentFromPointTool"],
    ["KisToolSelectContiguous", "KisToolSelectSimilar"],
    ["KisToolCrop"],
    ["KritaSelected/KisToolColorSampler", "KritaShape/KisToolMeasure"],
    ["KritaShape/KisToolSmartPatch", "VisionMLInpaintTool"],
    [BRUSH, "KritaShape/KisToolMultiBrush"],
    [CLONE],
    [ERASER],
    ["KritaFill/KisToolGradient", "KritaFill/KisToolFill"],
    ["SvgTextTool"],
    ["KisToolPath", "KisToolPencil", "PathTool"],
    ["KritaShape/KisToolRectangle", "KritaShape/KisToolEllipse", "KisToolPolygon", "KisToolPolyline",
     "KritaShape/KisToolLine"],
    ["PanTool"],
    ["ZoomTool"],
]

# English, see i18n
NAMES = {
    "KritaTransform/KisToolMove": "Move", "KisToolTransform": "Transform",
    "KisToolSelectRectangular": "Rectangular marquee", "KisToolSelectElliptical": "Elliptical marquee",
    "KisToolSelectOutline": "Lasso", "KisToolSelectPolygonal": "Polygonal lasso",
    "KisToolSelectMagnetic": "Magnetic lasso", "KisToolSelectPath": "Curve selection",
    "SelectSegmentFromRectTool": "Object selection (box)", "SelectSegmentFromPointTool": "Object selection (click)",
    "KisToolSelectContiguous": "Magic wand", "KisToolSelectSimilar": "Similar colours",
    "KisToolCrop": "Crop", "KritaSelected/KisToolColorSampler": "Eyedropper", "KritaShape/KisToolMeasure": "Ruler",
    "KritaShape/KisToolSmartPatch": "Smart patch", "VisionMLInpaintTool": "Smart fill",
    BRUSH: "Brush", "KritaShape/KisToolMultiBrush": "Symmetry brush", CLONE: "Clone stamp", ERASER: "Eraser",
    "KritaFill/KisToolGradient": "Gradient", "KritaFill/KisToolFill": "Paint bucket", "SvgTextTool": "Text",
    "KisToolPath": "Pen", "KisToolPencil": "Freeform pen", "PathTool": "Edit path",
    "KritaShape/KisToolRectangle": "Rectangle", "KritaShape/KisToolEllipse": "Ellipse",
    "KisToolPolygon": "Polygon", "KisToolPolyline": "Polyline", "KritaShape/KisToolLine": "Line",
    "PanTool": "Hand", "ZoomTool": "Zoom", "InteractionTool": "Select shapes",
    "KritaShape/KisToolKnife": "Comic panel cutter", "KarbonCalligraphyTool": "Calligraphy",
    "KritaShape/KisToolLazyBrush": "Colorize mask", "KisToolEncloseAndFill": "Enclose and fill",
    "KritaShape/KisToolDyna": "Dynamic brush", "KisAssistantTool": "Perspective assistant",
    "ToolReferenceImages": "Reference images",
}

# line icons (icons folder); tools that are missing here show Krita's icon in one colour
ICONS = {
    "KritaTransform/KisToolMove": "tool-move", "KisToolTransform": "tool-transform",
    "KisToolSelectRectangular": "tool-marquee", "KisToolSelectElliptical": "tool-marquee-ellipse",
    "KisToolSelectOutline": "select", "KisToolSelectPolygonal": "tool-lasso-polygon",
    "KisToolSelectMagnetic": "magnet", "KisToolSelectPath": "tool-lasso-curve",
    "SelectSegmentFromRectTool": "tool-object-box", "SelectSegmentFromPointTool": "tool-object-click",
    "KisToolSelectContiguous": "tool-wand", "KisToolSelectSimilar": "tool-similar",
    "KisToolCrop": "tool-crop", "KritaSelected/KisToolColorSampler": "tool-eyedropper",
    "KritaShape/KisToolMeasure": "tool-ruler", "KritaShape/KisToolSmartPatch": "tool-patch",
    "VisionMLInpaintTool": "sparkle", BRUSH: "tool-brush", "KritaShape/KisToolMultiBrush": "tool-multibrush",
    CLONE: "tool-stamp", ERASER: "eraser", "KritaFill/KisToolGradient": "tool-gradient",
    "KritaFill/KisToolFill": "tool-bucket", "SvgTextTool": "text", "KisToolPath": "tool-pen",
    "KisToolPencil": "pencil", "PathTool": "tool-path-edit", "KritaShape/KisToolRectangle": "tool-rectangle",
    "KritaShape/KisToolEllipse": "tool-ellipse", "KisToolPolygon": "tool-polygon", "KisToolPolyline": "tool-polyline",
    "KritaShape/KisToolLine": "line", "PanTool": "tool-hand", "ZoomTool": "search", "InteractionTool": "tool-pointer",
    "ToolReferenceImages": "image",
}

HOLD_MS = 280  # press and hold opens the group


# ---------- saved arrangement ----------
class Arrangement:
    """Groups + hidden tools, kept in the Retouch state file. Pure data, no widgets."""

    def __init__(self, data: dict | None = None):
        data = data if isinstance(data, dict) else {}
        self.groups = _clean(data.get("groups")) or [list(g) for g in DEFAULT]
        self.hidden = [t for t in data.get("hidden") or [] if isinstance(t, str)]
        self.double = bool(data.get("double"))
        self.faces = [t for t in data.get("faces") or [] if isinstance(t, str)]  # last used tool of each group

    @classmethod
    def load(cls):
        return cls(config.read_state().get("toolbar"))

    def save(self):
        state = config.read_state()
        state["toolbar"] = {"groups": self.groups, "hidden": self.hidden, "double": self.double, "faces": self.faces}
        config.write_state(state)

    def visible(self, available) -> list[list[str]]:
        return [g for g in ([t for t in group if t in available] for group in self.groups) if g]

    def extra(self, available) -> list[str]:
        """Hidden tools, and any tool this arrangement has never heard of."""
        placed = {t for g in self.groups for t in g}
        return [t for t in self.hidden if t in available and t not in placed] + [
            t for t in available if t not in placed and t not in self.hidden
        ]

    def face(self, group: list[str]) -> str:
        return next((t for t in group if t in self.faces), group[0])

    def set_face(self, group: list[str], tool: str):
        self.faces = [t for t in self.faces if t not in group] + [tool]


def _clean(groups) -> list[list[str]]:
    """No duplicates, no empty groups, whatever the file says."""
    seen, out = set(), []
    for g in groups if isinstance(groups, list) else []:
        tools = [t for t in (g if isinstance(g, list) else []) if isinstance(t, str)]
        tools = [t for i, t in enumerate(tools) if t not in seen and t not in tools[:i]]
        seen.update(tools)
        if tools:
            out.append(tools)
    return out


# ---------- tools ----------
def _action(tool: str):
    return Krita.instance().action(tool)


def name(tool: str) -> str:
    if tool in NAMES:
        return tr(NAMES[tool])
    a = _action(tool)
    return a.text().replace("&", "") if a else tool


def _tip(tool: str) -> str:
    a = _action(tool)
    key = a.shortcut().toString() if a else ""
    return f"{name(tool)} ({key})" if key else name(tool)


_docks: list[ToolsDock] = []
_before_clone = None  # brush preset to return to
_clone_preset = None


def _view():
    w = Krita.instance().activeWindow()
    return w.activeView() if w else None


def clone():
    """Clone stamp: Krita has it as a brush preset (Ctrl+click sets the source)."""
    global _before_clone, _clone_preset
    view = _view()
    if view is None:
        return
    if _clone_preset is None:
        presets = Krita.instance().resources("preset")
        names = sorted(n for n in presets if "clone" in n.lower())
        if not names:
            log("toolbar: no clone brush preset found")
            return
        _clone_preset = presets[names[0]]
    current = view.currentBrushPreset()
    _action(BRUSH).trigger()  # also leaves eraser mode and an earlier clone mode
    if current and current.name() != _clone_preset.name():
        _before_clone = current
    view.setCurrentBrushPreset(_clone_preset)
    _refresh()


def _leave_clone():
    global _before_clone
    view = _view()
    if view and _before_clone and _mode() == CLONE:
        view.setCurrentBrushPreset(_before_clone)
    _before_clone = None


def _mode() -> str:
    """The brush tool under the name of what it does right now."""
    view = _view()
    if view is not None:
        if view.eraserMode():
            return ERASER
        preset = view.currentBrushPreset()
        if preset and _clone_preset and preset.name() == _clone_preset.name():
            return CLONE
    return BRUSH


def _refresh():
    for d in list(_docks):
        QTimer.singleShot(0, d.sync)


_hooked = False


def _hook():
    """Brush/eraser actions change the mode without changing the Krita tool."""
    global _hooked
    if _hooked or not _action(BRUSH):
        return
    _hooked = True
    _action(BRUSH).triggered.connect(lambda *_: (_leave_clone(), _refresh()))
    if a := _action(ERASER):
        a.triggered.connect(lambda *_: _refresh())


# ---------- widgets ----------
class GroupButton(QToolButton):
    """One slot: shows a tool, holds the rest of its group behind press-and-hold or right-click."""

    def __init__(self, dock: ToolsDock, group: list[str]):
        super().__init__()
        self._dock, self.group = dock, group
        self._held = False
        self.setAutoRaise(True)
        self.setCheckable(True)
        self.setIconSize(QSize(20, 20))
        self.setFixedSize(36, 36)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._timer = QTimer(self, singleShot=True, interval=HOLD_MS)
        self._timer.timeout.connect(self._hold)
        self.show_tool(dock.plan.face(group))

    def show_tool(self, tool: str):
        self.tool = tool
        self.repaint_icon()
        self.setToolTip(_tip(tool))
        self.setAccessibleName(name(tool))

    def repaint_icon(self):
        self.setIcon(self._dock.icon(self.tool, "link" if self.isChecked() else "text"))

    def nextCheckState(self):
        pass  # the active tool decides, not the click

    def mousePressEvent(self, ev):
        self._held = False
        if ev.button() == Qt.MouseButton.LeftButton and len(self.group) > 1:
            self._timer.start()
        super().mousePressEvent(ev)

    def mouseReleaseEvent(self, ev):
        self._timer.stop()
        fire = ev.button() == Qt.MouseButton.LeftButton and not self._held and self.rect().contains(ev.position().toPoint())
        super().mouseReleaseEvent(ev)
        if fire:
            self._dock.use(self.tool)

    def contextMenuEvent(self, ev):
        self._timer.stop()
        self._dock.group_menu(self, self.group)
        ev.accept()

    def _hold(self):
        self._held = True
        self._dock.group_menu(self, self.group)
        self.setDown(False)

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        fill = ("selected" if self.isChecked() else "control_hover" if self.isDown()
                else "control" if self.underMouse() else "")
        if fill:
            p.setBrush(theme.qcolor(fill))
            p.drawRoundedRect(self.rect(), 8, 8)
        at = QRect(QPoint(0, 0), self.iconSize())
        at.moveCenter(self.rect().center())
        self.icon().paint(p, at)
        if len(self.group) > 1:  # the small corner triangle
            p.setBrush(theme.qcolor("link" if self.isChecked() else "muted"))
            r, b = self.width() - 4, self.height() - 4
            p.drawPolygon(QPolygon([QPoint(r, b), QPoint(r - 4, b), QPoint(r, b - 4)]))


class Swatches(QWidget):
    """Foreground / background colour: click to edit, arrow to swap, small squares to reset."""

    def __init__(self):
        super().__init__()
        self.setFixedSize(34, 46)
        i18n.live(self.setToolTip, "Foreground / background colour (X swaps, D resets)")
        self._fg, self._bg = QColor("black"), QColor("white")

    FG, BG = QRect(2, 14, 20, 20), QRect(12, 24, 20, 20)
    SWAP, RESET = QRect(20, 0, 14, 13), QRect(0, 0, 14, 13)

    def update_from(self, view):
        if view is None or view.canvas() is None:
            return
        fg, bg = view.foregroundColor(), view.backgroundColor()
        if fg and bg:
            colors = fg.colorForCanvas(view.canvas()), bg.colorForCanvas(view.canvas())
            if colors != (self._fg, self._bg):
                self._fg, self._bg = colors
                self.update()

    def paintEvent(self, _ev):
        p = QPainter(self)
        text = self.palette().windowText().color()
        for rect, color in ((self.BG, self._bg), (self.FG, self._fg)):
            p.fillRect(rect, text)
            p.fillRect(rect.adjusted(1, 1, -1, -1), color)
        p.fillRect(QRect(5, 5, 7, 7), text)
        p.fillRect(QRect(6, 6, 5, 5), QColor("white"))
        p.fillRect(QRect(2, 2, 7, 7), text)
        p.fillRect(QRect(3, 3, 5, 5), QColor("black"))
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(text)
        p.drawLine(23, 4, 29, 4)
        p.drawLine(29, 4, 29, 11)
        p.setBrush(text)
        p.drawPolygon(QPolygon([QPoint(21, 4), QPoint(24, 2), QPoint(24, 6)]))
        p.drawPolygon(QPolygon([QPoint(29, 13), QPoint(27, 10), QPoint(31, 10)]))

    def mousePressEvent(self, ev):
        pos, view = ev.position().toPoint(), _view()
        if ev.button() != Qt.MouseButton.LeftButton or view is None:
            return
        if self.SWAP.contains(pos):
            _action("toggle_fg_bg").trigger()
        elif self.RESET.contains(pos):
            _action("reset_fg_bg").trigger()
        elif self.FG.contains(pos):
            self._pick(view, self._fg, tr("Foreground colour"), view.setForeGroundColor)
        elif self.BG.contains(pos):
            self._pick(view, self._bg, tr("Background colour"), view.setBackGroundColor)
        QTimer.singleShot(0, lambda: self.update_from(_view()))

    def _pick(self, view, color: QColor, title: str, put):
        new = QColorDialog.getColor(color, self.window(), title)
        if new.isValid():
            put(ManagedColor.fromQColor(new, view.canvas()))


class Grip(QWidget):
    """Thin title bar without buttons: drag it to move the toolbar."""

    def sizeHint(self):
        return QSize(20, 8)

    minimumSizeHint = sizeHint

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c = self.palette().windowText().color()
        c.setAlpha(70)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(c)
        p.drawRoundedRect(QRect(self.width() // 2 - 9, 3, 18, 3), 1.5, 1.5)


def _tinted(icon: QIcon, color: str) -> QIcon:
    """Krita's own icon in one of our colours, for tools we have not drawn."""
    ratio = QApplication.instance().devicePixelRatio()
    pm = icon.pixmap(QSize(20, 20), ratio)
    if not pm.isNull():
        q = QPainter(pm)
        q.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        q.fillRect(pm.rect(), theme.qcolor(color))
        q.end()
    return QIcon(pm)


class ToolsDock(DockWidget):
    """The docker itself; Krita creates one per main window."""

    def __init__(self):
        super().__init__()
        i18n.live(self.setWindowTitle, "Stippla Tools")
        self.plan = Arrangement.load()
        self._krita: dict[str, QToolButton] = {}  # Krita's own toolbox buttons
        self._buttons: list[GroupButton] = []
        self._tool = ""
        self._scroll = QScrollArea()
        self._scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)  # the wheel still scrolls
        self.setWidget(self._scroll)
        self.setTitleBarWidget(Grip())
        self.restyle()
        self._swatches = Swatches()
        self._swatches.hide()
        self._asked = False
        theme.signals.changed.connect(lambda: QTimer.singleShot(0, self._reload_icons))  # after Krita's own icons
        i18n.signals.changed.connect(self.build)
        self._view = None
        _docks.append(self)
        self.destroyed.connect(lambda *_, me=self: me in _docks and _docks.remove(me))

    def restyle(self):
        t = theme.t
        self._scroll.setStyleSheet(
            f"QScrollArea, QScrollArea > QWidget > QWidget {{ background: {t['bg']}; border: none; }}"
            "QToolButton { background: transparent; border: none; border-radius: 8px; }"
            f"QToolButton:hover {{ background: {t['control']}; }}"
        )

    # Krita calls this on every view switch
    def canvasChanged(self, canvas):
        if not self._asked and Krita.instance().activeDocument() is not None:
            # not earlier: on the start screen Krita hides all dockers and later restores its own list
            self._asked = True
            QTimer.singleShot(300, lambda: _first_show(self.window()))
        self._watch(_view())

    def _watch(self, view):
        self._swatches.update_from(view)
        if self._view is not None:
            try:
                self._view.foregroundColorChanged.disconnect(self._colors)
                self._view.backgroundColorChanged.disconnect(self._colors)
            except (TypeError, RuntimeError):
                pass  # that view is closed
        self._view = view  # Krita hands out short-lived wrappers: without a reference the signals die
        if view is not None:
            view.foregroundColorChanged.connect(self._colors)
            view.backgroundColorChanged.connect(self._colors)

    def _colors(self, *_):
        self._swatches.update_from(_view())

    def attach(self, window):
        """Once Krita's toolbox is filled: read its tools and build our buttons."""
        box = window.findChild(QDockWidget, "ToolBox")
        if box is None:
            return log("toolbar: Krita's ToolBox is missing")
        self._krita = {b.objectName(): b for b in box.findChildren(QToolButton) if b.objectName() and b.isCheckable()}
        for tool, b in self._krita.items():
            b.toggled.connect(lambda on, tool=tool: on and self._on_tool(tool))
            if b.isChecked():
                self._tool = tool
        _hook()
        self.build()

    def available(self) -> list[str]:
        return [*self._krita, *(m for m in MODES if _action(m))] if self._krita else []

    def icon(self, tool: str, color: str = "text") -> QIcon:
        if tool in ICONS:
            return theme.icon(ICONS[tool], color, 20)
        b = self._krita.get(tool)
        return _tinted(b.icon(), color) if b else QIcon()

    def build(self):
        self._buttons = []
        self._swatches.setParent(None)
        body = QWidget()
        grid = QGridLayout(body)
        grid.setContentsMargins(4, 4, 4, 4)
        grid.setSpacing(2)
        columns = 2 if self.plan.double else 1
        available = self.available()
        slots: list[QWidget] = []
        for group in self.plan.visible(available):
            b = GroupButton(self, group)
            self._buttons.append(b)
            slots.append(b)
        more = QToolButton()
        self._more = more
        more.setIcon(theme.icon("more", "muted", 20))
        more.setIconSize(QSize(20, 20))
        more.setFixedSize(36, 28)
        more.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        more.setToolTip(tr("More tools and editing"))
        more.clicked.connect(lambda: self.group_menu(more, self.plan.extra(self.available())))
        slots.append(more)
        for i, w in enumerate(slots):
            grid.addWidget(w, i // columns, i % columns)
        row = (len(slots) + columns - 1) // columns
        grid.addWidget(self._swatches, row, 0, 1, columns, Qt.AlignmentFlag.AlignHCenter)
        self._swatches.show()
        grid.setRowStretch(row + 1, 1)
        old = self._scroll.takeWidget()
        self._scroll.setWidget(body)
        if old:
            old.deleteLater()
        width = 36 * columns + 2 * (columns - 1) + 8
        self._scroll.setFixedWidth(width)
        self.sync()

    # ---------- state ----------
    def _on_tool(self, tool: str):
        self._tool = tool
        self.sync()

    def current(self) -> str:
        return _mode() if self._tool == BRUSH else self._tool

    def sync(self):
        """Highlight the active tool; if it sits inside a group, bring it to the front."""
        tool = self.current()
        for b in self._buttons:
            inside = tool in b.group
            if inside and b.tool != tool:
                b.show_tool(tool)
                self.plan.set_face(b.group, tool)
            b.setChecked(inside)
            b.repaint_icon()

    def use(self, tool: str):
        if tool == CLONE:
            clone()
        elif a := _action(tool):
            a.trigger()
        self.sync()

    # ---------- menus ----------
    def group_menu(self, button: QWidget, tools: list[str]):
        menu = QMenu(self)
        current = self.current()
        for tool in tools:
            a = menu.addAction(self.icon(tool), _tip(tool))
            a.setIconVisibleInMenu(True)
            if tool == current:
                font = a.font()
                font.setBold(True)
                a.setFont(font)
            a.triggered.connect(lambda _=False, tool=tool: self._choose(tool))
        if tools:
            menu.addSeparator()
        menu.addAction(tr("Edit toolbar…")).triggered.connect(lambda: self.edit())
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        menu.popup(button.mapToGlobal(QPoint(button.width() + 2, 0)))

    def _choose(self, tool: str):
        self.use(tool)
        self.plan.save()

    def contextMenuEvent(self, ev):
        self.group_menu(self, [])
        ev.accept()

    def edit(self):
        dialog = Editor(self)
        accepted = []
        dialog.accepted.connect(lambda: accepted.append(dialog.result_plan()))
        dialog.run()
        if accepted:
            plan = accepted[0]
            plan.save()
            for d in _docks:
                d.plan = Arrangement.load()
                d.build()

    def _reload_icons(self):
        for b in self._buttons:
            b.repaint_icon()
        self._more.setIcon(theme.icon("more", "muted", 20))
        self.restyle()


# ---------- editor ----------
_ID = Qt.ItemDataRole.UserRole


class ToolTree(QTreeWidget):
    """Top level = a slot of the toolbar, children = the tools behind it."""

    def __init__(self, dock: ToolsDock, nested: bool):
        super().__init__()
        self._dock, self._nested = dock, nested
        self.setHeaderHidden(True)
        self.setIconSize(QSize(20, 20))
        self.setIndentation(22 if nested else 0)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)

    def fill(self, groups: list[list[str]]):
        self.clear()
        for group in groups:
            top = self._item(group[0])
            self.addTopLevelItem(top)
            for tool in group[1:]:
                top.addChild(self._item(tool))
        self.expandAll()

    def _item(self, tool: str) -> QTreeWidgetItem:
        it = QTreeWidgetItem([name(tool)])
        it.setIcon(0, self._dock.icon(tool))
        it.setData(0, _ID, tool)
        if not self._nested:
            it.setFlags(it.flags() & ~Qt.ItemFlag.ItemIsDropEnabled)
        return it

    def dropEvent(self, ev):
        """Only reads what was dropped where; the editor moves the names and redraws both lists."""
        source = ev.source()
        item = source.currentItem() if isinstance(source, ToolTree) and source.window() is self.window() else None
        if item is None:
            return ev.ignore()
        tools = [item.data(0, _ID)] + [item.child(i).data(0, _ID) for i in range(item.childCount())]
        pos = ev.position().toPoint()
        target, where = self.itemAt(pos), self.dropIndicatorPosition()
        P = QAbstractItemView.DropIndicatorPosition
        side = {P.OnItem: "on", P.AboveItem: "above", P.BelowItem: "below"}.get(where, "below")
        editor, at = self.window(), target.data(0, _ID) if target else None
        ev.setDropAction(Qt.DropAction.CopyAction)  # so that Qt does not delete the source row itself
        ev.accept()
        QTimer.singleShot(0, lambda: editor.move_tools(tools, self is editor.shown, at, side))


def move(groups, hidden, tools, to_shown, target, side):
    """New (groups, hidden) after dropping tools on / above / below target. Pure, never loses a tool."""
    if target in tools:
        return groups, hidden
    groups = [g for g in ([t for t in g if t not in tools] for g in groups) if g]
    hidden = [t for t in hidden if t not in tools]
    if not to_shown:
        i = hidden.index(target) + (side != "above") if target in hidden else len(hidden)
        return groups, hidden[:i] + tools + hidden[i:]
    gi = next((i for i, g in enumerate(groups) if target in g), None)
    if gi is None:
        return groups + [tools], hidden
    group = groups[gi]
    k = group.index(target)
    if side == "on" or k > 0:  # into the group
        k += side != "above"
        groups[gi] = group[:k] + tools + group[k:]
    else:  # a slot of its own
        groups.insert(gi + (side == "below"), tools)
    return groups, hidden


class Editor(ui.Dialog):
    def __init__(self, dock: ToolsDock):
        super().__init__(dock.window(), "Edit toolbar", width=560)
        self._dock = dock
        self.shown, self.extra = ToolTree(dock, True), ToolTree(dock, False)
        self._double = QCheckBox(tr("Two columns"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(8)
        for column, (title, tree) in enumerate((("Toolbar", self.shown), ("Extra tools", self.extra))):
            grid.addWidget(ui.label(title), 0, column)
            grid.addWidget(tree, 1, column)
            tree.setMinimumHeight(400)
        self.body.addWidget(ui.label("Drag to reorder, drop on a tool to group, double-click to hide.", "muted"))
        self.body.addLayout(grid, 1)
        self.body.addWidget(self._double)
        done, cancel = ui.pill("Done", primary=True), ui.pill("Cancel")
        reset = ui.pill("Reset to default")
        done.clicked.connect(self.accept)
        cancel.clicked.connect(self.reject)
        reset.clicked.connect(lambda: self._load(Arrangement()))
        self.buttons(cancel, done, left=reset)
        self.shown.itemDoubleClicked.connect(lambda it, _c: self._toggle(it, False))
        self.extra.itemDoubleClicked.connect(lambda it, _c: self._toggle(it, True))
        self.shown.setExpandsOnDoubleClick(False)
        self._load(dock.plan)

    def extra_style(self) -> str:
        t = theme.t
        return (
            f"#StipplaDialog QTreeWidget {{ background: {t['control']}; color: {t['text']}; border: none; border-radius: 9px;"
            f" padding: 5px; font-size: 13px; outline: none; }}"
            f"#StipplaDialog QTreeWidget::item {{ height: 32px; border-radius: 7px; }}"
            f"#StipplaDialog QTreeWidget::item:hover {{ background: {t['control_hover']}; }}"
            f"#StipplaDialog QTreeWidget::item:selected {{ background: {t['selected']}; color: {t['text']}; }}"
            f"#StipplaDialog QCheckBox {{ color: {t['text']}; font-size: 13px; spacing: 8px; }}"
        )

    def _load(self, plan: Arrangement):
        self._plan = plan
        available = self._dock.available()
        self.groups, self.hidden = plan.visible(available), plan.extra(available)
        self._double.setChecked(plan.double)
        self._draw()

    def _draw(self):
        self.shown.fill(self.groups)
        self.extra.fill([[t] for t in self.hidden])

    def move_tools(self, tools, to_shown, target, side):
        self.groups, self.hidden = move(self.groups, self.hidden, tools, to_shown, target, side)
        self._draw()

    def _toggle(self, item, to_shown):
        self.move_tools([item.data(0, _ID)], to_shown, None, "below")

    def result_plan(self) -> Arrangement:
        available = self._dock.available()
        # tools whose plugin is not installed keep their slot for later
        missing = [g for g in ([t for t in g if t not in available] for g in self._plan.groups) if g]
        return Arrangement({
            "groups": self.groups + missing,
            "hidden": self.hidden,
            "double": self._double.isChecked(),
            "faces": self._plan.faces,
        })


# ---------- wiring ----------
def register():
    """At plugin load, before Krita builds its main window."""
    from krita import DockWidgetFactory, DockWidgetFactoryBase  # type: ignore

    where = getattr(DockWidgetFactoryBase, "DockLeft", None)
    if where is None:
        where = DockWidgetFactoryBase.DockPosition.DockLeft
    Krita.instance().addDockWidgetFactory(DockWidgetFactory(DOCK_ID, where, ToolsDock))


def install(window) -> ToolsDock | None:
    dock = window.findChild(QDockWidget, DOCK_ID)
    if dock is None:
        log("toolbar: docker was not created")
        return None
    dock.attach(window)
    return dock


def _first_show(window):
    """First run with this version: ours in, Krita's out."""
    state = config.read_state()
    if not state.get("toolbar_shown"):
        show(window)
    if not state.get("toolbars_trimmed"):  # we show no new/open/save bar; Settings > Toolbars Shown has it
        for bar in window.findChildren(QToolBar, "mainToolBar"):
            bar.hide()
    if not (state.get("toolbar_shown") and state.get("toolbars_trimmed")):
        state["toolbar_shown"] = state["toolbars_trimmed"] = True
        config.write_state(state)


def show(window):
    box, dock = window.findChild(QDockWidget, "ToolBox"), window.findChild(QDockWidget, DOCK_ID)
    if dock is None:
        return
    dock.setFloating(False)
    window.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, dock)
    dock.show()
    if box:
        box.hide()


def edit():
    w = Krita.instance().activeWindow()
    dock = w.qwindow().findChild(QDockWidget, DOCK_ID) if w else None
    if dock:
        dock.edit()
