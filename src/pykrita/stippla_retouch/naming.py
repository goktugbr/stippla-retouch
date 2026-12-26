# SPDX-License-Identifier: GPL-3.0-or-later
"""Shows the app as "Stippla Retouch" in window titles, dialogs, menus and tooltips.

Krita's credit stays where it belongs: our About box and Krita's own About dialog
(Help menu). Texts are only looked at when their widget is about to be shown, so
nothing is scanned in the background. File names and paths are never touched.
"""
from __future__ import annotations

import re

from PyQt6.QtCore import QEvent, QObject, Qt
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QAbstractButton, QApplication, QGroupBox, QLabel, QMainWindow, QWidget, QTabBar

from . import APP_NAME, i18n, names
from .log import log

# "Krita" as a word, but not in paths, addresses or other names (Krita_4_Default, krita.org, Krita Foundation)
_WORD = re.compile(r"(?<![\w\\/.\-])Krita(?![\w\\/\-]|\.\w| Foundation| Artists)")
# Turkish endings follow the sound of the name: Krita’nın, but Retouch’ın
_SUFFIX = {"nın": "ın", "yı": "ı", "ya": "a", "da": "ta", "dan": "tan", "yla": "la"}
_TURKISH = re.compile(r"(?<![\w\\/.\-])Krita[’'](nın|yı|yla|ya|dan|da)(?!\w)")
# German compounds (Krita-Datei), not file names (Krita-Backup.kra)
_GERMAN = re.compile(r"(?<![\w\\/.\-])Krita-(?!Stiftung|Foundation)(?=[A-ZÄÖÜ][a-zäöüß]+(?![\w\\/]|\.\w))")
KEEP = "stippla_keep_names"  # dynamic property: leave this window alone
KEEP_CLASSES = {"KisAboutApplication", "KAboutApplicationDialog"}

ACTION_TEXTS = {
    "help_about_app": "About Krita (base software)",
    "help_contents": "User manual",
    "help_report_bug": "Report a bug…",
}

_FRAMED = (Qt.WindowType.Window, Qt.WindowType.Dialog)
_SHOW, _TITLE, _TIP = QEvent.Type.Show, QEvent.Type.WindowTitleChange, QEvent.Type.ToolTip
_ICON, _POLISH = QEvent.Type.WindowIconChange, QEvent.Type.Polish
_WATCHED = {_SHOW, _TITLE, _TIP, _ICON, _POLISH}


def neutral(text: str) -> str:
    text = names.shown(text)
    if "Krita" not in text:
        return text
    text = _TURKISH.sub(lambda m: f"{APP_NAME}’{_SUFFIX[m[1]]}", text)
    if i18n.current == "de":
        text = _GERMAN.sub(APP_NAME.replace(" ", "-") + "-", text)
    text = _WORD.sub(APP_NAME, text)
    return text.replace(f"{APP_NAME} - {APP_NAME}", APP_NAME)


def _kept(w: QWidget) -> bool:
    top = w.window()
    return bool(top.property(KEEP)) or top.metaObject().className() in KEEP_CLASSES


class _Namer(QObject):
    def eventFilter(self, obj, ev):
        t = ev.type()
        if t not in _WATCHED:
            return False
        if not isinstance(obj, QWidget):
            return False
        try:
            if t == _POLISH:
                workspace.skin(obj)
                return False
            if t == _TIP:
                if names.tip(obj, ev):
                    return True
                self._swap(obj, obj.toolTip, obj.setToolTip)
                return False
            if isinstance(obj, QMainWindow) and obj.isWindow():
                self._own(obj)
            if t == _ICON:
                return False
            if obj.isWindow():
                self._title(obj)
                if t == _SHOW and obj.windowType() in _FRAMED:
                    frame.paint(obj)
            if t == _SHOW:
                names.look(obj)
                if isinstance(obj, QTabBar):
                    workspace.skin(obj)  # Krita gives the panel tabs its small font after the first time
                if isinstance(obj, (QLabel, QAbstractButton)):
                    self._swap(obj, obj.text, obj.setText)
                elif isinstance(obj, QGroupBox):
                    self._swap(obj, obj.title, obj.setTitle)
        except Exception as e:  # noqa: BLE001
            log(f"naming: {e!r}")
        return False

    @staticmethod
    def _own(w):
        """Krita gives its new window its own logo and no title; ours must be there before it is first drawn."""
        if not _icon.isNull() and w.windowIcon().cacheKey() != _icon.cacheKey():
            w.setWindowIcon(_icon)
        if not w.windowTitle():
            w.setWindowTitle(APP_NAME)

    @staticmethod
    def _swap(w, get, put):
        old = get()
        if old and ("Krita" in old or "Adobe" in old) and not _kept(w):
            new = neutral(old)
            if new != old:
                put(new)

    @staticmethod
    def _title(w):
        old = w.windowTitle()
        if "Krita" in old and not _kept(w):
            new = neutral(old)
            if new != old:
                w.setWindowTitle(new)


_namer: _Namer | None = None
_icon = QIcon()


def install():
    """Once per application."""
    global _namer, _icon
    if _namer is not None:
        return
    global workspace, frame
    from . import brand, frame, workspace

    _icon = brand.window_icon()
    QApplication.setWindowIcon(_icon)
    app = QApplication.instance()
    # Qt appends the display name to every title ("Krita - Stippla Retouch"); our titles are complete
    QApplication.setApplicationDisplayName("")
    _namer = _Namer(app)
    app.installEventFilter(_namer)
    for top in app.topLevelWidgets():  # anything that was quicker than us
        for w in (top, *top.findChildren(QWidget)):
            if w.isVisible():
                _namer.eventFilter(w, QEvent(_SHOW))


def rename_actions():
    """Menu entries: done once per window, after Krita has created its actions."""
    from krita import Krita  # type: ignore

    for action in Krita.instance().actions():
        name, text = action.objectName(), action.text()
        if name in ACTION_TEXTS:
            i18n.live(action.setText, ACTION_TEXTS[name])
            i18n.live(action.setToolTip, ACTION_TEXTS[name])
            continue
        if "Krita" in text:
            action.setText(neutral(text))
        if "Krita" in (tip := action.toolTip()):
            action.setToolTip(neutral(tip))
