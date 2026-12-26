# SPDX-License-Identifier: GPL-3.0-or-later
"""Standard dock layout: tools on the left, panels stacked on the right."""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QDockWidget, QMainWindow

from .log import log

LEFT = ["stippla_tools"]  # our toolbar; Krita's ToolBox stays available in Settings > Dockers
# Each inner list is one tab group, stacked top to bottom on the right side,
# in the usual order: Color/Swatches, Properties (AI + tool options), Layers/Channels/History.
RIGHT_GROUPS = [
    ["ColorSelectorNg", "SmallColorSelector", "PaletteDocker"],
    ["imageDiffusion", "sharedtooldocker"],
    ["KisLayerBox", "ChannelDocker", "History"],
]
RIGHT_HEIGHTS = [230, 380, 360]
RIGHT_WIDTH = 330


def _docks(window: QMainWindow) -> dict[str, QDockWidget]:
    return {d.objectName(): d for d in window.findChildren(QDockWidget) if d.objectName()}


def apply(window: QMainWindow):
    docks = _docks(window)
    log(f"layout: dockers found: {sorted(docks)}")
    wanted = set(LEFT) | {n for g in RIGHT_GROUPS for n in g}

    for name, dock in docks.items():
        if name not in wanted and not dock.isFloating():
            dock.hide()

    for name in LEFT:
        if d := docks.get(name):
            d.setFloating(False)
            window.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, d)
            d.show()

    firsts: list[QDockWidget] = []
    heights: list[int] = []
    for group, height in zip(RIGHT_GROUPS, RIGHT_HEIGHTS):
        present = [docks[n] for n in group if n in docks]
        if not present:
            continue
        head = present[0]
        head.setFloating(False)
        window.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, head, Qt.Orientation.Vertical)
        head.show()
        for other in present[1:]:
            other.setFloating(False)
            window.tabifyDockWidget(head, other)
            other.show()
        head.raise_()
        firsts.append(head)
        heights.append(height)

    if firsts:
        window.resizeDocks(firsts, heights, Qt.Orientation.Vertical)
        window.resizeDocks([firsts[0]], [RIGHT_WIDTH], Qt.Orientation.Horizontal)
    log("layout: applied the standard layout")
