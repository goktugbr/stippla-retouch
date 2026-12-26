# SPDX-License-Identifier: GPL-3.0-or-later
"""Building blocks every Stippla screen shares: buttons, fields, segmented switch, dialogs, shadow, focus ring."""
from __future__ import annotations

from PyQt6.QtCore import QEvent, QObject, QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QFontMetrics, QPainter, QPen
from PyQt6.QtWidgets import QAbstractButton, QDialog, QHBoxLayout, QLabel, QLineEdit, QMenu, QPushButton, QVBoxLayout, QWidget

from . import i18n, naming, theme


# ---------- style sheets ----------
def pills(scope: str) -> str:
    """Primary / secondary pill buttons inside scope."""
    t = theme.t
    b = f'{scope} QPushButton[pill="true"]'
    return f"""
{b} {{
    background: {t['control']}; color: {t['text']}; border: none; border-radius: 16px; outline: none;
    min-height: 32px; max-height: 32px; padding: 0 18px; font-size: 13px; {theme.SEMI}
}}
{b}:hover {{ background: {t['control_hover']}; }}
{b}[primary="true"] {{ background: {t['accent']}; color: {t['on_accent']}; }}
{b}[primary="true"]:hover {{ background: {t['accent_hover']}; }}
{b}[bare="true"] {{ background: transparent; padding: 0; min-width: 32px; max-width: 32px; }}
{b}[bare="true"]:hover {{ background: {t['control']}; }}
"""


def field(scope: str, fill: str = "surface") -> str:
    t = theme.t
    return f"""
{scope} QLineEdit {{
    background: {t[fill]}; color: {t['text']}; border: none; border-radius: 9px;
    min-height: 32px; max-height: 32px; padding: 0 12px; font-family: {theme.FONT}; font-size: 13px;
    selection-background-color: {t['selected']}; selection-color: {t['text']}; placeholder-text-color: {t['muted']};
}}
"""


def menu_style() -> str:
    t = theme.t
    ring = "rgba(255,255,255,20)" if theme.dark else "rgba(0,0,0,30)"
    return f"""
QMenu {{ background: {t['float']}; color: {t['text']}; border: 1px solid {ring}; border-radius: 12px; padding: 5px;
    font-family: {theme.FONT}; font-size: 13px; }}
QMenu::item {{ height: 32px; padding: 0 22px 0 11px; border-radius: 7px; background: transparent; }}
QMenu::item:selected {{ background: {t['control']}; }}
QMenu::item:disabled {{ color: {t['muted']}; background: transparent; }}
QMenu::separator {{ height: 1px; background: {t['line']}; margin: 5px 11px; }}
"""


def skin_menu(menu: QMenu):
    """Before its window exists: a rounded menu needs a see-through window without Windows' square shadow."""
    if not menu.property("stippla_menu"):
        menu.setProperty("stippla_menu", True)
        menu.setWindowFlags(
            menu.windowFlags() | Qt.WindowType.FramelessWindowHint | Qt.WindowType.NoDropShadowWindowHint)
        menu.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
    css = menu_style()
    if menu.styleSheet() != css:
        menu.setStyleSheet(css)


# ---------- buttons ----------
def pill(text: str, tip: str = "", primary=False, icon: str = "") -> QPushButton:
    b = QPushButton()
    b.setProperty("pill", True)
    b.setProperty("primary", primary)
    if text:
        i18n.live(b.setText, text)
    if icon:
        b.setProperty("line_icon", icon)
        b.setProperty("line_color", "on_accent" if primary else "text" if text else "muted")
        b.setProperty("bare", not text)
        b.setIconSize(QSize(18, 18))
        i18n.live(b.setAccessibleName, text or tip)
    if tip:
        i18n.live(b.setToolTip, tip)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    ring(b, 16)
    return b


def paint_icons(root: QWidget):
    """Icons are drawn in theme colours, so they are drawn again when the theme changes."""
    for b in root.findChildren(QPushButton):
        if name := b.property("line_icon"):
            b.setIcon(theme.icon(name, b.property("line_color"), b.iconSize().width()))


class Segment(QWidget):
    """One choice out of a few: control track, the chosen part raised on it."""

    def __init__(self, options: list[tuple[str, str]], current: str, choose, icons=False):
        """options: (key, English text); with icons, the key is the icon name and the text its tooltip"""
        super().__init__()
        self._buttons: dict[str, QPushButton] = {}
        self._choose, self._current, self._icons = choose, current, icons
        lay = QHBoxLayout(self)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(2)
        for key, text in options:
            b = QPushButton()
            b.setCheckable(True)
            b.setAutoDefault(False)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            if icons:
                b.setIconSize(QSize(16, 16))
                b.setFixedSize(38, 26)
                i18n.live(b.setToolTip, text)
            else:
                b.setFixedHeight(26)
                i18n.live(b.setText, text)
            i18n.live(b.setAccessibleName, text)
            b.clicked.connect(lambda _=False, key=key: self._pick(key))
            ring(b, 7)
            self._buttons[key] = b
            lay.addWidget(b)
        self.setFixedHeight(30)
        self.setSizePolicy(self.sizePolicy().Policy.Fixed, self.sizePolicy().Policy.Fixed)
        self.restyle()
        theme.signals.changed.connect(self.restyle)
        i18n.signals.changed.connect(self.restyle)

    def _pick(self, key):
        self._choose(key)
        self.set(key)

    def set(self, key: str):
        self._current = key
        self.restyle()

    def restyle(self):
        t = theme.t
        pad = 0 if self._icons else 11
        self.setStyleSheet(
            f"QPushButton {{ background: transparent; border: none; outline: none; padding: 0 {pad}px; "
            f"font-family: {theme.FONT}; font-size: 13px; color: {t['muted']}; }}"
            f"QPushButton:hover, QPushButton:checked {{ color: {t['text']}; }}"
            f"QPushButton:checked {{ {theme.SEMI} }}"
        )
        bold = theme.font(13, 600)
        for key, b in self._buttons.items():
            b.setChecked(key == self._current)
            if not self._icons:  # room for the bold text, so nothing moves or gets cut when it is chosen
                b.setFixedWidth(QFontMetrics(bold).horizontalAdvance(b.text().replace("&", "")) + 2 * pad + 4)
            if self._icons:
                b.setIcon(theme.icon(key, "text" if b.isChecked() else "muted", 16))
        self.update()

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(theme.qcolor("control"))
        p.drawRoundedRect(QRectF(self.rect()), 9, 9)
        if b := self._buttons.get(self._current):
            r = QRectF(b.geometry())
            for i in range(3):  # 0 1px 3px, 20 % black
                p.setBrush(QColor(0, 0, 0, 16))
                p.drawRoundedRect(r.adjusted(-i * .5, 1 - i * .4, i * .5, 1 + i * .5), 7 + i * .5, 7 + i * .5)
            p.setBrush(theme.qcolor("bg"))
            p.drawRoundedRect(r, 7, 7)


class Appearance(Segment):
    def __init__(self, icons=False):
        super().__init__(list(theme.MODES.items()), theme.mode(), theme.set_mode, icons)

    def restyle(self):
        self._current = theme.mode()  # may also have been changed in the menu or in Stippla Studio
        super().restyle()


# ---------- floating things ----------
BLUR, DROP = 34, 10


def paint_shadow(p: QPainter, r: QRectF, radius: float):
    """0 10px 34px black plus a 1 px ring, drawn around r."""
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    top, reach, steps = (.55 if theme.dark else .18), BLUR / 2, 18
    at = r.translated(0, DROP)
    done = 0.0  # how dark the layers drawn so far have made it
    for i in range(1, steps):
        x = i / (steps - 1)
        out = reach * (1 - 2 * x)  # from the far edge inwards
        want = top * x * x * (3 - 2 * x)
        alpha, done = (want - done) / (1 - done), want
        rr = max(radius + out, 1)
        p.setBrush(QColor.fromRgbF(0, 0, 0, alpha))
        p.drawRoundedRect(at.adjusted(-out, -out, out, out), rr, rr)
    p.setBrush(QColor(255, 255, 255, 20) if theme.dark else QColor(0, 0, 0, 15))
    p.drawRoundedRect(r.adjusted(-1, -1, 1, 1), radius + 1, radius + 1)


class Shadow(QWidget):
    """Lies right below a floating child widget and follows it."""

    PAD = BLUR // 2 + DROP + 2

    def __init__(self, target: QWidget, radius: float):
        super().__init__(target.parentWidget())
        self._radius = radius
        self.setObjectName("StipplaShadow")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        target.installEventFilter(self)
        self.hide()

    def eventFilter(self, obj, ev):
        t = ev.type()
        if t in (QEvent.Type.Move, QEvent.Type.Resize, QEvent.Type.Show, QEvent.Type.ZOrderChange):
            p = self.PAD
            self.setGeometry(obj.geometry().adjusted(-p, -p, p, p))
            self.stackUnder(obj)
            if t == QEvent.Type.Show:
                self.show()
        elif t == QEvent.Type.Hide:
            self.hide()
        return False

    def paintEvent(self, _ev):
        p = self.PAD
        paint_shadow(QPainter(self), QRectF(self.rect()).adjusted(p, p, -p, -p), self._radius)


class Dialog(QDialog):
    """Floating sheet: title top-left, no title bar, buttons bottom right with the primary one last."""

    def __init__(self, parent, title: str, width: int = 420):
        super().__init__(parent, Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setObjectName("StipplaDialog")
        m = Shadow.PAD
        self.setFixedWidth(width + 2 * m)
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(24 + m, 24 + m, 24 + m, 24 + m)
        self.body.setSpacing(12)
        self._drag = None
        i18n.live(self.setWindowTitle, title)
        if title:
            self.body.addWidget(label(title, "title"))
        theme.signals.changed.connect(self.restyle)

    def restyle(self):
        t = theme.t
        me = "#StipplaDialog"
        self.setStyleSheet(
            f"{me} {{ font-family: {theme.FONT}; }}"
            f"{me} QLabel {{ color: {t['text']}; font-family: {theme.FONT}; font-size: 13px; background: transparent; }}"
            f"{me} QLabel[role=\"title\"] {{ {theme.DISPLAY_SEMI} font-size: 17px; }}"
            f"{me} QLabel[role=\"small\"] {{ font-size: 12px; color: {t['muted']}; }}"
            f"{me} QLabel[role=\"muted\"] {{ color: {t['muted']}; }}"
            + pills(me) + field(me, "control") + self.extra_style()
        )
        paint_icons(self)
        self.update()

    def extra_style(self) -> str:
        return ""

    def buttons(self, *right: QPushButton, left: QPushButton | None = None):
        row = QHBoxLayout()
        row.setSpacing(8)
        if left:
            left.setAutoDefault(False)
            row.addWidget(left)
        row.addStretch(1)
        for b in right:
            b.setAutoDefault(False)
            row.addWidget(b)
        right[-1].setDefault(True)
        right[-1].setFocus()
        self.body.addSpacing(8)
        self.body.addLayout(row)

    def run(self) -> int:
        """Opens it in the middle of its window and cleans up afterwards."""
        self.restyle()
        self.adjustSize()
        if p := self.parentWidget():
            self.move(p.window().frameGeometry().center() - self.rect().center())
        try:
            return self.exec()
        finally:
            self.deleteLater()

    def showEvent(self, ev):
        super().showEvent(ev)
        for b in self.findChildren(QAbstractButton):
            b.installEventFilter(self)

    def eventFilter(self, obj, ev):
        # KDE gives every button an underlined shortcut letter some time after it appears; these sheets have none
        if ev.type() == QEvent.Type.Paint and "&" in obj.text():
            obj.setText(obj.text().replace("&", ""))
        return False

    def paintEvent(self, _ev):
        p = QPainter(self)
        m = Shadow.PAD
        r = QRectF(self.rect()).adjusted(m, m, -m, -m)
        paint_shadow(p, r, 14)
        p.setBrush(theme.qcolor("float"))
        p.drawRoundedRect(r, 14, 14)

    def mousePressEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton:
            self._drag = ev.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, ev):
        if self._drag is not None:
            self.move(ev.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, _ev):
        self._drag = None


def label(value: str, role: str = "", live=True) -> QLabel:
    lab = QLabel(value)
    if live:
        i18n.live(lab.setText, value)
    if role:
        lab.setProperty("role", role)
    lab.setWordWrap(True)
    return lab


# ---------- keyboard focus ----------
_KEYBOARD = (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason, Qt.FocusReason.ShortcutFocusReason)


class _Ring(QWidget):
    """2 px in the link colour, 2 px away from the control."""

    def __init__(self, target: QWidget, radius: float):
        super().__init__(target.parentWidget())
        self._target, self._radius = target, radius
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.follow()
        self.show()
        self.raise_()

    def follow(self):
        self.setGeometry(self._target.geometry().adjusted(-4, -4, 4, 4))

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(theme.qcolor("link"), 2))
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        radius = min(self._radius + 3, r.height() / 2)
        p.drawRoundedRect(r, radius, radius)


class _RingKeeper(QObject):
    """Shows the ring for keyboard users; fields show it on a click as well."""

    def __init__(self, target: QWidget, radius: float):
        super().__init__(target)
        self._radius, self._ring = radius, None
        target.installEventFilter(self)

    def eventFilter(self, obj, ev):
        t = ev.type()
        if t == QEvent.Type.FocusIn:
            if self._ring is None and (ev.reason() in _KEYBOARD or isinstance(obj, QLineEdit)):
                self._ring = _Ring(obj, self._radius)
        elif t in (QEvent.Type.FocusOut, QEvent.Type.Hide):
            if self._ring is not None:
                self._ring.hide()
                self._ring.deleteLater()
                self._ring = None
        elif t in (QEvent.Type.Move, QEvent.Type.Resize) and self._ring is not None:
            self._ring.follow()
        return False


def ring(target: QWidget, radius: float):
    _RingKeeper(target, radius)


# ---------- settings and about ----------
class Settings(Dialog):
    def __init__(self, parent=None):
        super().__init__(parent, "Settings")
        self.body.addSpacing(4)
        self._row("Appearance", Appearance())
        self._language = Segment(list(i18n.LANGUAGES.items()), i18n.current, i18n.choose)
        self._row("Language", self._language)
        self._note = label("Restart to apply to all menus", "small")
        self.body.addWidget(self._note)
        more = pill("More settings…", "Performance, brushes, shortcuts, files and more")
        more.clicked.connect(self._more)
        done = pill("Done", primary=True)
        done.clicked.connect(self.accept)
        self.buttons(done, left=more)
        self._sync()
        i18n.signals.changed.connect(self._sync)

    def _row(self, name: str, control: QWidget):
        row = QHBoxLayout()
        row.addWidget(label(name), 1)
        row.addWidget(control)
        self.body.addLayout(row)

    def _sync(self):
        self._language.set(i18n.current)
        self._note.setVisible(i18n.pending())

    def _more(self):
        from krita import Krita  # type: ignore

        self.accept()
        if action := Krita.instance().action("options_configure"):
            action.trigger()


def show_settings(parent=None):
    Settings(parent).run()


def show_about(parent=None):
    from krita import Krita  # type: ignore

    from . import APP_NAME, __version__, brand

    box = Dialog(parent, "")
    box.setWindowTitle(i18n.tr("About"))
    box.setProperty(naming.KEEP, True)  # Krita is credited by name here
    pic = QLabel()
    pic.setPixmap(brand.logo(64))
    link = f"style='color: {theme.t['link']}; text-decoration: none;'"
    krita = f"<a {link} href='https://krita.org'>Krita {Krita.instance().version()}</a>"
    ai = f"<a {link} href='https://github.com/Acly/krita-ai-diffusion'>Generative AI for Krita</a>"
    vision = f"<a {link} href='https://github.com/Acly/krita-vision-tools'>Krita Vision Tools</a>"
    credit = label(i18n.tr("Based on {0}, {1} and {2} (Acly).", krita, ai, vision), live=False)
    credit.setOpenExternalLinks(True)
    names = QVBoxLayout()
    names.setSpacing(2)
    names.addWidget(label(APP_NAME, "title", live=False))
    names.addWidget(label(i18n.tr("Version {0}", __version__), "small", live=False))
    box.body.addWidget(pic)
    box.body.addLayout(names)
    box.body.addWidget(label("Photo editing with AI that runs on this computer."))
    box.body.addWidget(label("Free and open source, GPL-3.0-or-later.", "muted"))
    box.body.addWidget(credit)
    box.body.addWidget(label("Some icons are based on Feather, Lucide and Tabler Icons.", "muted"))
    close = pill("Close", primary=True)
    close.clicked.connect(box.accept)
    box.buttons(close)
    box.run()
