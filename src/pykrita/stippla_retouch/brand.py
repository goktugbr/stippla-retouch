# SPDX-License-Identifier: GPL-3.0-or-later
"""Window title and icon for Stippla Retouch."""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtGui import QIcon, QPixmap
from PyQt6.QtWidgets import QMainWindow

from . import APP_NAME, naming

ICON = Path(__file__).parent / "icons" / "retouch.png"


def icon() -> QIcon:
    return QIcon(str(ICON)) if ICON.exists() else QIcon()


def logo(size: int) -> QPixmap:
    return icon().pixmap(size, size)


def window_icon() -> QIcon:
    """The .exe's own icon, with its bolder small sizes: nothing changes when Krita takes over from Windows."""
    ic = QIcon(str(ICON.with_suffix(".ico")))
    return ic if ic.availableSizes() else icon()


class TitleKeeper:
    """Krita rewrites the title on every document switch; keep ours in it."""

    def __init__(self, window: QMainWindow):
        self._window = window
        self._busy = False
        window.windowTitleChanged.connect(self._fix)
        self._fix(window.windowTitle())

    def _fix(self, title: str):
        if self._busy:
            return
        new = title.replace("Krita", APP_NAME) if "Krita" in title else title
        if not new.strip() or new.strip() == "[*]":
            new = APP_NAME
        elif APP_NAME not in new:
            new = f"{new} - {APP_NAME}"
        if new != title:
            self._busy = True
            self._window.setWindowTitle(new)
            self._busy = False


def apply(window: QMainWindow):
    naming.install()
    window._stippla_title = TitleKeeper(window)  # keep a reference
