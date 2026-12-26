# SPDX-License-Identifier: GPL-3.0-or-later
"""Stippla Studio home screen: replaces Krita's welcome page.

New file, open, presets, recent files with thumbnails (pin / remove from the list) and
drag & drop anywhere to open. Installing, add-ons and updates live in the separate Stippla
Studio launcher. Layout and sizes are shared by all Stippla apps: Stippla Studio/_brand/
home-screen.md and ortak/home-measurements.md.
"""
from __future__ import annotations

import hashlib
import os
import stat
import threading
import time
import zipfile
from pathlib import Path

from PyQt6.QtCore import QByteArray, QEvent, QObject, QPoint, QRect, QRectF, QSize, Qt, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QBrush, QDesktopServices, QFont, QImage, QImageReader, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QMainWindow,
    QMenu,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
    QWidgetItem,
)

from . import APP_NAME, __version__, brand, config, i18n, theme, ui, workspace
from .i18n import tr
from .log import log

THUMB = QSize(176, 124)
IMAGE_EXT = "*.kra *.psd *.png *.jpg *.jpeg *.webp *.tif *.tiff *.exr *.heic *.heif *.avif *.jxl *.svg *.ora *.pdf *.gif *.bmp"

PRESETS = [
    # name, w, h, dpi
    ("A4 print", 2480, 3508, 300),
    ("A3 print", 3508, 4961, 300),
    ("Full HD", 1920, 1080, 72),
    ("4K", 3840, 2160, 72),
    ("Instagram square", 1080, 1080, 72),
    ("Instagram portrait", 1080, 1350, 72),
    ("A1 sheet", 4967, 3508, 150),  # at most 7
]


def style() -> str:
    t = theme.t
    c = theme.qcolor("control")
    me = "#StipplaHome"
    return f"""
{me} {{ background: {t['bg']}; font-family: {theme.FONT}; }}
{me} QLabel {{ color: {t['text']}; background: transparent; font-family: {theme.FONT}; font-size: 14px; }}
{me} QLabel[role="title"] {{ font-family: {theme.DISPLAY}; font-size: 28px; font-weight: 700; }}
{me} QLabel[role="section"] {{ {theme.DISPLAY_SEMI} font-size: 17px; }}
{me} QLabel[role="brand"] {{ {theme.SEMI} font-size: 15px; }}
{me} QLabel[role="lead"] {{ color: {t['muted']}; }}
{me} QLabel[role="card"] {{ font-weight: 500; }}
{me} QLabel[role="file"] {{ font-size: 13px; font-weight: 500; }}
{me} QLabel[role="small"] {{ font-size: 12px; color: {t['muted']}; }}
#StipplaHomeRail {{ background: {t['rail']}; }}
{me} QScrollArea, {me} #StipplaHomeMain {{ background: {t['bg']}; border: none; }}
{me} QPushButton[nav="true"] {{
    color: {t['text']}; background: transparent; border: none; border-radius: 9px; outline: none;
    min-height: 37px; max-height: 37px; padding: 0 11px; text-align: left; font-family: {theme.FONT}; font-size: 14px;
}}
{me} QPushButton[nav="true"]:hover {{ background: rgba({c.red()},{c.green()},{c.blue()},140); }}
{me} QPushButton[nav="true"][current="true"] {{ background: {t['control']}; {theme.SEMI} }}
{me} QPushButton#primary {{
    background: {t['accent']}; color: {t['on_accent']}; border: none; border-radius: 18px; outline: none;
    min-height: 37px; max-height: 37px; padding: 0 18px; font-size: 14px; {theme.SEMI} text-align: center;
}}
{me} QPushButton#primary:hover {{ background: {t['accent_hover']}; }}
{me} #card {{ background: {t['surface']}; border: none; border-radius: 14px; }}
{me} #card:hover {{ background: {t['control']}; }}
{me} #file {{ background: transparent; border: none; border-radius: 14px; }}
{me} #file:hover {{ background: {t['surface']}; }}
{me} QToolButton#fileAction {{ background: {t['float']}; border: none; border-radius: 8px; }}
{me} QToolButton#fileAction:hover {{ background: {t['control']}; }}
""" + ui.field(me)


# ---------------------------------------------------------------- helpers
class FlowLayout(QLayout):
    """Wraps child widgets into rows (Qt's classic flow layout example)."""

    def __init__(self, parent=None, spacing=14):
        super().__init__(parent)
        self._items: list = []
        self._spacing = spacing
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._do(QRect(0, 0, width, 0), True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._do(rect, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QSize()
        for it in self._items:
            size = size.expandedTo(it.minimumSize())
        return size

    def _do(self, rect, test):
        x, y, line = rect.x(), rect.y(), 0
        for it in self._items:
            hint = it.sizeHint()
            nx = x + hint.width() + self._spacing
            if nx - self._spacing > rect.right() + 1 and line > 0:
                x, y = rect.x(), y + line + self._spacing
                nx, line = x + hint.width() + self._spacing, 0
            if not test:
                it.setGeometry(QRect(QPoint(x, y), hint))
            x, line = nx, max(line, hint.height())
        return y + line - rect.y()

    def clear(self):
        while self._items:
            it = self._items.pop()
            if w := it.widget():
                w.setParent(None)
                w.deleteLater()


class AutoGrid(FlowLayout):
    """As many equal columns of at least `least` px as fit, filling the whole width."""

    def __init__(self, parent=None, spacing=10, least=148):
        super().__init__(parent, spacing)
        self._least = least

    def _do(self, rect, test):
        if not self._items:
            return 0
        gap = self._spacing
        columns = max(1, (rect.width() + gap) // (self._least + gap))
        width = (rect.width() - gap * (columns - 1)) / columns
        height = max(it.sizeHint().height() for it in self._items)
        for i, it in enumerate(self._items):
            if not test:
                x, y = round((i % columns) * (width + gap)), (i // columns) * (height + gap)
                it.setGeometry(QRect(rect.x() + x, rect.y() + y, round(width), height))
        rows = (len(self._items) + columns - 1) // columns
        return rows * (height + gap) - gap


class Elided(QLabel):
    """One line, shortened at the end with the font it is really drawn in."""

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setPen(self.palette().windowText().color())
        text = self.fontMetrics().elidedText(self.text(), Qt.TextElideMode.ElideRight, self.width())
        p.drawText(self.rect(), int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), text)


def _label(text, role="", live=False):
    lab = QLabel(text)
    if live:
        i18n.live(lab.setText, text)
    if role:
        lab.setProperty("role", role)
    if role == "card":
        lab.setFont(theme.font(14, 500))
    return lab


def _nav(text: str, icon: str) -> QPushButton:
    b = QPushButton()
    i18n.live(b.setText, text, "  ")  # with the icon's own margin: 11 px
    b.setProperty("nav", True)
    b.setProperty("current", False)
    b.setProperty("nav_icon", icon)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setIconSize(QSize(18, 18))
    ui.ring(b, 9)
    return b


def _cache_file(path: Path, mtime: float) -> Path:
    key = hashlib.sha1(f"{os.path.normcase(path)}|{mtime}|{THUMB.width()}".encode()).hexdigest()[:24]
    return config.state_path().parent / "stippla_thumbs" / f"{key}.png"


def _thumbnail(path: Path, mtime: float) -> QImage | None:
    """Runs on the loader thread: QImage only, no widgets or pixmaps."""
    cached = _cache_file(path, mtime)
    if cached.is_file():
        img = QImage(str(cached))
        if not img.isNull():
            return img
    img = QImage()
    try:
        if path.suffix.lower() in (".kra", ".ora"):
            with zipfile.ZipFile(path) as z:
                names = set(z.namelist())
                for n in ("mergedimage.png", "preview.png", "Thumbnails/thumbnail.png"):
                    if n in names:
                        img.loadFromData(QByteArray(z.read(n)))
                        break
        else:
            reader = QImageReader(str(path))
            reader.setAutoTransform(True)
            size = reader.size()
            if size.isValid():
                reader.setScaledSize(size.scaled(THUMB * 2, Qt.AspectRatioMode.KeepAspectRatioByExpanding))
            img = reader.read()
    except Exception:
        return None
    if img.isNull():
        return None
    size = THUMB * 2  # sharp on high-DPI screens
    img = img.scaled(size, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
    img = img.copy((img.width() - size.width()) // 2, (img.height() - size.height()) // 2, size.width(), size.height())
    try:
        cached.parent.mkdir(parents=True, exist_ok=True)
        img.save(str(cached))
    except OSError:
        pass
    return img


def _rounded(img: QImage) -> QPixmap:
    pm = QPixmap(img.size())
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(QBrush(img))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRoundedRect(pm.rect(), 18, 18)  # 9 px at double size
    p.end()
    pm.setDevicePixelRatio(2)
    return pm


class _Loader(QObject):
    """File checks and thumbnails off the UI thread: a sleeping network drive must not freeze the start page."""

    listed = pyqtSignal(int, list)  # run, [(path, mtime, pinned)]
    thumb = pyqtSignal(int, str, QImage)

    def __init__(self, parent):
        super().__init__(parent)
        self.run = 0

    def start(self, state: dict, krita_recent: list[str]):
        self.run += 1
        threading.Thread(target=self._work, args=(self.run, state, krita_recent), daemon=True).start()

    def _work(self, run, state, krita_recent):
        try:
            files = _recent_files(state, krita_recent)
            self.listed.emit(run, files)
            for path, mtime, _ in files:
                if run != self.run:
                    return
                if (img := _thumbnail(path, mtime)) is not None:
                    self.thumb.emit(run, str(path), img)
        except RuntimeError:
            pass  # the window was closed meanwhile
        except Exception as e:  # noqa: BLE001
            log(f"home: loading recent files failed: {e!r}")


class PageIcon(QWidget):
    """Little sheet in the proportions of a preset, in the space of a 22 px icon."""

    def __init__(self, w: int, h: int):
        super().__init__()
        self._ratio = w / h
        self.setFixedSize(26, 22)

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self._ratio
        pw, ph = (24, 24 / r) if r >= 1.2 else (20 * r, 20)
        p.setPen(QPen(theme.qcolor("muted"), 1.6))
        p.drawRoundedRect(QRectF(1, (22 - ph) / 2, pw, ph), 2, 2)


class Thumb(QWidget):
    """176 x 124, rounded, with a hairline; an icon until the picture is there."""

    def __init__(self):
        super().__init__()
        self.setFixedSize(THUMB)
        self._pixmap: QPixmap | None = None

    def set(self, img: QImage):
        self._pixmap = _rounded(img)
        self.update()

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        if self._pixmap:
            p.drawPixmap(0, 0, self._pixmap)
        else:
            shape = QPainterPath()
            shape.addRoundedRect(r, 9, 9)
            p.fillPath(shape, theme.qcolor("surface"))
            pm = theme.pixmap("image", "muted", 34)
            p.drawPixmap((self.width() - 34) // 2, (self.height() - 34) // 2, pm)
        p.setPen(QPen(theme.qcolor("line"), 1))
        p.drawRoundedRect(r.adjusted(.5, .5, -.5, -.5), 8.5, 8.5)


def _open_files(paths: list[str]):
    from krita import Krita  # type: ignore

    app = Krita.instance()
    window = app.activeWindow()
    opened = 0
    for p in paths:
        if not p or not os.path.isfile(p):
            continue
        doc = app.openDocument(p)
        if doc is None:
            log(f"home: could not open {p}")
            continue
        if window is not None:
            window.addView(doc)
        _remember(p)
        opened += 1
    return opened


def _remember(path: str):
    """Our own recent list, with the time: documents opened through the Python API don't reach Krita's."""
    state = config.read_state()
    recent = [p for p in state.get("recent", []) if os.path.normcase(p) != os.path.normcase(path)]
    recent.insert(0, path)
    state["recent"] = recent[:40]
    hidden = [p for p in state.get("hidden", []) if os.path.normcase(p) != os.path.normcase(path)]
    state["hidden"] = hidden
    opened = state.get("opened", {})
    opened[os.path.normcase(os.path.normpath(path))] = int(time.time())
    state["opened"] = dict(sorted(opened.items(), key=lambda e: -e[1])[:40])
    config.write_state(state)


def _recent_files(state: dict, krita_recent: list[str]) -> list[tuple[Path, float, bool]]:
    paths: list[str] = list(state.get("recent", [])) + krita_recent
    seen, out = set(), []
    hidden = {os.path.normcase(p) for p in state.get("hidden", [])}
    for p in paths:
        if not p:
            continue
        p = p.replace("file:///", "")
        key = os.path.normcase(os.path.normpath(p))
        if key in seen or key in hidden:
            continue
        seen.add(key)
        try:
            info = os.stat(p)
        except OSError:
            continue
        if stat.S_ISREG(info.st_mode):
            out.append((Path(p), max(info.st_mtime, state.get("opened", {}).get(key, 0)), key))
    pinned = [os.path.normcase(os.path.normpath(p)) for p in state.get("pinned", [])]
    out.sort(key=lambda f: (0, pinned.index(f[2]), 0.0) if f[2] in pinned else (1, 0, -f[1]))
    return [(path, mtime, key in pinned) for path, mtime, key in out[:40]]


# ---------------------------------------------------------------- widgets
class _Card(QFrame):
    """Something to click; Enter and Space work as well."""

    clicked = pyqtSignal()

    def __init__(self, name: str):
        super().__init__()
        self.setObjectName(name)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        ui.ring(self, 14)

    def mouseReleaseEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton and self.rect().contains(ev.position().toPoint()):
            self.clicked.emit()
        super().mouseReleaseEvent(ev)

    def keyPressEvent(self, ev):
        if ev.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.clicked.emit()
        else:
            super().keyPressEvent(ev)


class RecentCard(_Card):
    open_requested = pyqtSignal(str)
    pin_toggled = pyqtSignal(str)
    remove_requested = pyqtSignal(str)

    def __init__(self, path: Path, when: float, pinned: bool):
        super().__init__("file")
        self.path, self._pinned = path, pinned
        self.setFixedWidth(THUMB.width() + 16)
        self.setToolTip(f"{path}\n{i18n.date(when)}")
        self.setAccessibleName(path.name)
        self.clicked.connect(lambda: self.open_requested.emit(str(path)))
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(0)
        self._thumb = Thumb()
        name, small = Elided(path.name), Elided(f"{i18n.ago(when)} · {path.parent.name or path.anchor}")
        for lab, role, height in ((name, "file", 20), (small, "small", 18)):
            lab.setProperty("role", role)
            lab.setFixedSize(THUMB.width(), height)
        name.setFont(theme.font(13, 500))
        lay.addWidget(self._thumb)
        lay.addSpacing(8)
        lay.addWidget(name)
        lay.addWidget(small)

        self._pin = self._action("pin", "Unpin" if pinned else "Pin", lambda: self.pin_toggled.emit(str(path)))
        remove = self._action("close", "Remove from the list", lambda: self.remove_requested.emit(str(path)))
        self._hover = [self._pin, remove]
        for i, b in enumerate(reversed(self._hover)):
            b.move(self.width() - 14 - 28 * (i + 1) - 4 * i, 14)
        self.restyle()
        self._actions(False)

    def _action(self, icon: str, tip: str, run) -> QToolButton:
        b = QToolButton(self)
        b.setObjectName("fileAction")
        b.setProperty("line_icon", icon)
        b.setIconSize(QSize(16, 16))
        b.setFixedSize(28, 28)
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        b.setToolTip(tr(tip))
        b.setAccessibleName(tr(tip))
        b.clicked.connect(run)
        return b

    def _actions(self, on: bool):
        for b in self._hover:
            b.setVisible(on)
        if self._pinned:
            self._pin.show()  # a pinned file keeps its pin

    def restyle(self):
        for b in self._hover:
            name = b.property("line_icon")
            b.setIcon(theme.icon(name, "link" if name == "pin" and self._pinned else "text", 16))

    def set_thumb(self, img: QImage):
        self._thumb.set(img)

    def contextMenuEvent(self, ev):
        menu = QMenu(self)
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        path = str(self.path)
        menu.addAction(tr("Unpin" if self._pinned else "Pin")).triggered.connect(lambda: self.pin_toggled.emit(path))
        menu.addAction(tr("Show in folder")).triggered.connect(
            lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.path.parent))))
        menu.addAction(tr("Remove from the list")).triggered.connect(lambda: self.remove_requested.emit(path))
        menu.popup(ev.globalPos())

    def enterEvent(self, ev):
        self._actions(True)
        super().enterEvent(ev)

    def leaveEvent(self, ev):
        self._actions(False)
        super().leaveEvent(ev)


class PresetCard(_Card):
    def __init__(self, name, w, h, dpi):
        super().__init__("card")
        self.setToolTip(f"{w} × {h} px, {dpi} dpi")
        i18n.live(self.setAccessibleName, name)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 14, 14, 14)
        lay.setSpacing(12)
        col = QVBoxLayout()
        col.setSpacing(0)
        col.addWidget(_label(name, "card", live=True))
        col.addWidget(_label(f"{w} × {h}", "small"))
        lay.addWidget(PageIcon(w, h))
        lay.addLayout(col)


class DropOverlay(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.hide()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        veil = theme.qcolor("bg")
        veil.setAlpha(225)
        p.fillRect(self.rect(), veil)
        p.setPen(QPen(theme.qcolor("accent"), 2, Qt.PenStyle.DashLine))
        p.drawRoundedRect(self.rect().adjusted(24, 24, -24, -24), 14, 14)
        p.setPen(theme.qcolor("text"))
        p.setFont(theme.font(17, 600))
        p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, tr("Drop files here to open"))
        p.end()


class HomeScreen(QWidget):
    def __init__(self, window: QMainWindow):
        super().__init__()
        self._window = window
        self._bars = workspace.HomeBars(window)
        QTimer.singleShot(1500, self._bars_at_start)
        self.setObjectName("StipplaHome")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setAcceptDrops(True)

        self._cards: list[RecentCard] = []
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_rail())
        root.addWidget(self._build_main(), 1)
        self._overlay = DropOverlay(self)
        self._shown = None  # what the cards show, to skip needless rebuilds
        self._loader = _Loader(self)
        self._loader.listed.connect(self._on_listed)
        self._loader.thumb.connect(self._on_thumb)
        self.restyle()
        theme.signals.changed.connect(self.restyle)
        i18n.signals.changed.connect(self._relabel)
        self._relabel()

    def restyle(self):
        self.setStyleSheet(style())
        self._nav_icons()
        for card in self._cards:
            card.restyle()

    def _nav_icons(self):
        for b in self.findChildren(QPushButton):
            if name := b.property("nav_icon"):
                b.setIcon(theme.icon(name, "link" if b.property("current") else "muted"))

    def _go(self, page: str):
        """Home shows everything, Recent files only the files."""
        for name, b in self._pages.items():
            b.setProperty("current", name == page)
            b.style().unpolish(b)
            b.style().polish(b)
        self._nav_icons()
        self._start.setVisible(page == "home")
        self._scroll.verticalScrollBar().setValue(0)

    def _relabel(self):
        """The cards carry dates and menus in the old language: build them again."""
        self._restart_note.setVisible(i18n.pending())
        self._shown = None
        if self.isVisible():
            self.refresh()

    # ---- layout
    def _build_rail(self):
        rail = QFrame()
        rail.setObjectName("StipplaHomeRail")
        rail.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        rail.setFixedWidth(224)
        lay = QVBoxLayout(rail)
        lay.setContentsMargins(12, 22, 12, 18)
        lay.setSpacing(3)

        head = QHBoxLayout()
        head.setContentsMargins(6, 0, 6, 0)
        head.setSpacing(11)
        ic = QLabel()
        ic.setPixmap(brand.logo(36))
        ic.setFixedSize(36, 36)
        head.addWidget(ic)
        head.addWidget(_label(APP_NAME, "brand"), 1)
        lay.addLayout(head)
        lay.addSpacing(17)  # and the 3 px of the layout

        new = QPushButton()
        new.setObjectName("primary")
        new.setCursor(Qt.CursorShape.PointingHandCursor)
        i18n.live(new.setText, "New file…")
        new.clicked.connect(lambda: self._trigger("file_new"))
        ui.ring(new, 18)
        lay.addWidget(new)
        lay.addSpacing(11)

        def row(text, icon, run):
            b = _nav(text, icon)
            b.clicked.connect(lambda: run())
            lay.addWidget(b)
            return b

        self._pages = {"home": row("Home", "home", lambda: self._go("home"))}
        row("Open…", "open", self._open_dialog)
        row("New from clipboard", "clipboard", lambda: self._trigger("paste_new"))
        self._pages["recent"] = row("Recent files", "recent", lambda: self._go("recent"))
        self._pages["home"].setProperty("current", True)
        lay.addStretch(1)
        look = QHBoxLayout()
        look.setContentsMargins(6, 0, 6, 7)
        look.addWidget(ui.Appearance(icons=True))
        look.addStretch(1)
        lay.addLayout(look)
        row("Settings", "settings", lambda: ui.show_settings(self._window))
        row("About", "about", lambda: ui.show_about(self._window))
        version = _label("", "small")
        i18n.live(lambda text: version.setText(text.format(__version__)), "Version {0}")
        version.setContentsMargins(11, 6, 11, 0)
        lay.addWidget(version)
        return rail

    def _build_main(self):
        self._scroll = scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        body = QWidget()
        body.setObjectName("StipplaHomeMain")
        body.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        lay = QVBoxLayout(body)
        lay.setContentsMargins(36, 38, 36, 48)
        lay.setSpacing(0)

        self._start = QWidget()
        top = QVBoxLayout(self._start)
        top.setContentsMargins(8, 0, 8, 32)
        top.setSpacing(0)
        title = _label("Welcome to Retouch", "title", live=True)
        font = title.font()
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, -.56)
        title.setFont(font)
        top.addWidget(title)
        top.addSpacing(4)
        top.addWidget(_label("Start something new or carry on with a recent file.", "lead", live=True))
        self._restart_note = _label("Restart to apply to all menus", "small", live=True)
        top.addWidget(self._restart_note)
        top.addSpacing(28)
        top.addWidget(_label("Quick start", "section", live=True))
        top.addSpacing(12)
        presets = QWidget()
        grid = AutoGrid(presets)
        for name, w, h, dpi in PRESETS:
            card = PresetCard(name, w, h, dpi)
            card.clicked.connect(lambda w=w, h=h, dpi=dpi: self._new_document(w, h, dpi))
            grid.addWidget(card)
        top.addWidget(presets)
        lay.addWidget(self._start)

        head = QHBoxLayout()
        head.setContentsMargins(8, 0, 8, 0)
        head.addWidget(_label("Recent files", "section", live=True))
        head.addStretch(1)
        self._search = QLineEdit()
        i18n.live(self._search.setPlaceholderText, "Search recent files")
        i18n.live(self._search.setAccessibleName, "Search recent files")
        self._search.setFixedWidth(240)
        self._search.textChanged.connect(self._filter)
        ui.ring(self._search, 9)
        head.addWidget(self._search)
        lay.addLayout(head)
        lay.addSpacing(12)

        # the thumbnails, not their hover areas, line up with the text: the body starts 8 px further out
        self._recent_box = QWidget()
        self._recent_flow = FlowLayout(self._recent_box, spacing=16)
        lay.addWidget(self._recent_box)
        self._empty = _label("", "small")
        self._empty.setContentsMargins(8, 0, 8, 0)
        lay.addWidget(self._empty)
        lay.addStretch(1)
        scroll.setWidget(body)
        return scroll

    # ---- data
    def refresh(self):
        from krita import Krita  # type: ignore

        try:
            recent = list(Krita.instance().recentDocuments())
        except Exception:  # noqa: BLE001
            recent = []
        self._loader.start(config.read_state(), recent)

    def _on_listed(self, run: int, files: list):
        if run != self._loader.run or files == self._shown:
            return  # same list: keep the cards (their thumbnails follow anyway)
        self._shown = files
        self._recent_flow.clear()
        self._cards = []
        for path, mtime, pinned in files:
            card = RecentCard(path, mtime, pinned)
            card.open_requested.connect(lambda p: _open_files([p]))
            card.pin_toggled.connect(self._toggle_pin)
            card.remove_requested.connect(self._hide)
            self._recent_flow.addWidget(card)
            self._cards.append(card)
        self._filter(self._search.text())

    def _on_thumb(self, run: int, path: str, img: QImage):
        if run == self._loader.run:
            for card in self._cards:
                if str(card.path) == path:
                    card.set_thumb(img)

    def _filter(self, text: str):
        text = text.strip().lower()
        shown = 0
        for card in self._cards:
            ok = not text or text in card.path.name.lower()
            card.setVisible(ok)
            shown += ok
        self._empty.setVisible(shown == 0)
        self._empty.setText(tr("No files match your search." if text else "No recent files yet."))
        self._recent_box.updateGeometry()

    def _toggle_pin(self, path: str):
        state = config.read_state()
        pinned = state.get("pinned", [])
        key = os.path.normcase(os.path.normpath(path))
        if any(os.path.normcase(os.path.normpath(p)) == key for p in pinned):
            pinned = [p for p in pinned if os.path.normcase(os.path.normpath(p)) != key]
        else:
            pinned.insert(0, path)
        state["pinned"] = pinned
        config.write_state(state)
        QTimer.singleShot(0, self.refresh)

    def _hide(self, path: str):
        state = config.read_state()
        hidden = state.get("hidden", [])
        if path not in hidden:
            hidden.append(path)
        state["hidden"] = hidden
        state["pinned"] = [p for p in state.get("pinned", []) if os.path.normcase(p) != os.path.normcase(path)]
        config.write_state(state)
        QTimer.singleShot(0, self.refresh)

    # ---- actions
    def _trigger(self, name: str):
        from krita import Krita  # type: ignore

        if action := Krita.instance().action(name):
            action.trigger()
        else:
            log(f"home: action {name} not found")

    def _open_dialog(self):
        from PyQt6.QtCore import QStandardPaths

        start = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.PicturesLocation)
        files, _ = QFileDialog.getOpenFileNames(
            self._window, tr("Open"), start, f"{tr('Images')} ({IMAGE_EXT});;{tr('All files')} (*)"
        )
        if files:
            _open_files(files)

    def _new_document(self, w: int, h: int, dpi: int):
        from krita import Krita  # type: ignore

        app = Krita.instance()
        doc = app.createDocument(w, h, tr("Untitled"), "RGBA", "U8", "", float(dpi))
        if window := app.activeWindow():
            window.addView(doc)

    # ---- events
    def showEvent(self, ev):
        super().showEvent(ev)
        QTimer.singleShot(0, self._bars.away)
        QTimer.singleShot(0, self.refresh)

    def hideEvent(self, ev):
        super().hideEvent(ev)
        if not self._window.isMinimized() and self._window.isVisible():
            QTimer.singleShot(0, self._bars.back)

    def _bars_at_start(self):
        """Closed on the home screen, then started with a file: this screen never shows, the bars are still due."""
        if not self.isVisible():
            self._bars.back()

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._overlay.setGeometry(self.rect())

    def dragEnterEvent(self, ev):
        if ev.mimeData().hasUrls():
            ev.acceptProposedAction()
            self._overlay.setGeometry(self.rect())
            self._overlay.show()
            self._overlay.raise_()

    def dragMoveEvent(self, ev):
        if ev.mimeData().hasUrls():
            ev.acceptProposedAction()

    def dragLeaveEvent(self, ev):
        self._overlay.hide()

    def dropEvent(self, ev):
        self._overlay.hide()
        paths = [u.toLocalFile() for u in ev.mimeData().urls() if u.isLocalFile()]
        if paths:
            ev.acceptProposedAction()
            QTimer.singleShot(0, lambda: _open_files(paths))


class _Cover(QObject):
    """Keeps the home screen sized to Krita's welcome page."""

    def __init__(self, page: QWidget, home: "HomeScreen"):
        super().__init__(page)
        self._page, self._home = page, home
        page.installEventFilter(self)

    def eventFilter(self, obj, ev):
        if obj is self._page and ev.type() in (QEvent.Type.Resize, QEvent.Type.Show):
            self._home.setGeometry(self._page.rect())
            self._home.raise_()
        return False


def install(window: QMainWindow) -> HomeScreen | None:
    """Cover Krita's welcome page with the home screen.

    The home screen is a child of the welcome page widget rather than a new page of the
    central stack: Krita's main window decides its layout (dockers hidden on the start
    page) from the stack index and keeps pointers into the welcome page, so switching the
    stack to a page of our own crashed Krita when the last document was closed.
    """
    stack = window.centralWidget()
    if not isinstance(stack, QStackedWidget):
        log(f"home: central widget is {type(stack).__name__}, not a stack; home screen not installed")
        return None
    pages = [(type(stack.widget(i)).__name__, stack.widget(i).objectName()) for i in range(stack.count())]
    log(f"home: central stack pages {pages}")
    welcome = next((stack.widget(i) for i in range(stack.count()) if not stack.widget(i).inherits("QMdiArea")), None)
    if welcome is None:
        return None
    home = HomeScreen(window)
    home.setParent(welcome)
    home.setGeometry(welcome.rect())
    home.show()
    home.raise_()
    home._cover = _Cover(welcome, home)  # keep a reference
    return home
