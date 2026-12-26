# SPDX-License-Identifier: GPL-3.0-or-later
"""Shows the colour profile "Adobe RGB (1998)" under a neutral name.

The name is part of the profile file, and Krita finds a profile by it. So it is only replaced while it is
drawn: lists, documents and the profile itself keep the real one, and files from elsewhere still match.
Texts from Krita's own code are replaced in its translation catalogs instead (scripts/names.ps1).
"""
from __future__ import annotations

import re

from PyQt6.QtCore import QEvent, QObject, Qt
from PyQt6.QtGui import QTextCursor
from PyQt6.QtWidgets import (
    QAbstractItemView, QComboBox, QLabel, QStyle, QStyledItemDelegate, QStyleOptionComboBox, QStylePainter,
    QTextBrowser, QToolTip)

from . import i18n
from .log import log

_PROFILE = re.compile(r"Adobe ?RGB ?(?:\(1998\)|1998)")
_TIP = Qt.ItemDataRole.ToolTipRole
_SEEN = "stippla_names"


def shown(text: str) -> str:
    return _PROFILE.sub(i18n.tr("Wide-gamut RGB (1998)"), text) if text and "Adobe" in text else text


def _full(text: str, tip) -> str:
    """Krita shortens long names itself ("Adobe R...") and keeps the whole one in the tooltip."""
    if isinstance(tip, str) and "Adobe" in tip and "\n" not in tip and "<" not in tip:
        return tip
    return text


class _Rows(QStyledItemDelegate):
    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        option.text = shown(_full(option.text, index.data(_TIP)))

    def helpEvent(self, event, view, option, index):
        tip = index.data(_TIP)
        if event.type() == QEvent.Type.ToolTip and isinstance(tip, str) and shown(tip) != tip:
            QToolTip.showText(event.globalPos(), shown(tip), view)
            return True
        return super().helpEvent(event, view, option, index)


class _Painter(QObject):
    """Draws a closed list or a shortened label itself, only while it contains the name."""

    def eventFilter(self, w, ev):
        if ev.type() != QEvent.Type.Paint:
            return False
        try:
            return self._box(w) if isinstance(w, QComboBox) else self._label(w)
        except Exception as e:  # noqa: BLE001
            log(f"names: {e!r}")
            return False

    @staticmethod
    def _box(w):
        old = _full(w.currentText(), w.itemData(w.currentIndex(), _TIP))
        if (new := shown(old)) == old:
            return False
        option = QStyleOptionComboBox()
        w.initStyleOption(option)
        room = w.style().subControlRect(
            QStyle.ComplexControl.CC_ComboBox, option, QStyle.SubControl.SC_ComboBoxEditField, w).width()
        option.currentText = w.fontMetrics().elidedText(new, Qt.TextElideMode.ElideRight, room - 4)
        p = QStylePainter(w)
        p.drawComplexControl(QStyle.ComplexControl.CC_ComboBox, option)
        p.drawControl(QStyle.ControlElement.CE_ComboBoxLabel, option)
        p.end()
        return True

    @staticmethod
    def _label(w):
        old = _full(w.text(), w.toolTip())
        if (new := shown(old)) == old:
            return False
        p = QStylePainter(w)
        room = w.contentsRect()
        text = w.fontMetrics().elidedText(new, Qt.TextElideMode.ElideMiddle, room.width())
        p.drawItemText(room, int(w.alignment().value), w.palette(), w.isEnabled(), text, w.foregroundRole())
        p.end()
        return True


# one of each for all widgets, kept here: Python drops a helper together with its wrapper of Krita's widget
_painter: _Painter | None = None
_delegate: _Rows | None = None
_DEFAULT = {"QStyledItemDelegate", "QComboBoxDelegate", "QComboMenuDelegate"}


def _rows(view: QAbstractItemView):
    if view.itemDelegate().metaObject().className() in _DEFAULT:
        view.setItemDelegate(_delegate)


def tip(w, ev) -> bool:
    """The tooltip of a shortened label is its full text, so it is shown under the new name but not changed."""
    text = w.toolTip()
    if not w.property(_SEEN) or shown(text) == text:
        return False
    QToolTip.showText(ev.globalPos(), shown(text), w)
    return True


def _description(w: QTextBrowser):
    """The text about the chosen profile. A copyright line in it is the profile's own and stays."""
    text = w.toPlainText()
    for m in reversed(list(_PROFILE.finditer(text))):
        cursor = QTextCursor(w.document())
        cursor.setPosition(m.start())
        cursor.setPosition(m.end(), QTextCursor.MoveMode.KeepAnchor)
        cursor.insertText(shown(m[0]))  # keeps the format


def look(w):
    """Called when a widget is about to be shown. Lists of profiles are filled again later, so they are known by
    their kind and not by what is in them now."""
    global _painter, _delegate
    if _painter is None:
        _painter, _delegate = _Painter(), _Rows()
    kind = w.metaObject().className()
    box = kind == "KisSqueezedComboBox" or (isinstance(w, QComboBox) and "rofile" in w.objectName())
    rows = isinstance(w, QAbstractItemView) and "rofile" in w.objectName()
    label = kind == "KSqueezedTextLabel"
    about = isinstance(w, QTextBrowser) and w.objectName() == "textProfileDescription"
    if not (box or rows or label or about) or w.property(_SEEN):
        return
    w.setProperty(_SEEN, True)
    if about:
        w.textChanged.connect(lambda: _description(w))
        return _description(w)
    if rows:
        return _rows(w)
    if box:
        _rows(w.view())
    w.installEventFilter(_painter)
