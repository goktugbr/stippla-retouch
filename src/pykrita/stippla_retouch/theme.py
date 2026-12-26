# SPDX-License-Identifier: GPL-3.0-or-later
"""Light / dark look shared by everything Stippla draws, and Krita's matching colour scheme.

The values are the shared Stippla design (Stippla Studio/_brand/theme.md): change them there first.
Modes: "system" follows Windows, "light" / "dark" are fixed. Until the user picks one here,
Stippla Studio's theme.json decides. Krita itself is switched through its own theme menu.
"""
from __future__ import annotations

import sys
from pathlib import Path

from PyQt6.QtCore import QObject, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QActionGroup, QColor, QFont, QIcon, QImage, QPalette, QPixmap
from PyQt6.QtWidgets import QApplication

from . import config, i18n
from .log import log

LIGHT = {
    "bg": "#FFFFFF", "rail": "#F5F5F7", "surface": "#F5F5F7", "control": "#E6E6EB", "control_hover": "#DADAE0",
    "line": "#E1E1E6", "float": "#FFFFFF", "canvas": "#E9E9ED", "selected": "#DCE8FB",
    "text": "#1D1D1F", "muted": "#66666B", "accent": "#1F6FE5", "accent_hover": "#1A60C9", "link": "#1A60C9",
    "ok": "#1B7F4B", "bad": "#C0362C", "danger": "#B3362D", "on_accent": "#FFFFFF",
}
DARK = {
    "bg": "#1C1C1E", "rail": "#161618", "surface": "#2A2A2D", "control": "#3A3A3E", "control_hover": "#48484D",
    "line": "#3A3A3E", "float": "#303034", "canvas": "#121214", "selected": "#22385A",
    "text": "#F5F5F7", "muted": "#A1A1A8", "accent": "#2F78EA", "accent_hover": "#4688F0", "link": "#6FB1FF",
    "ok": "#5CC98A", "bad": "#FF8F86", "danger": "#B3362D", "on_accent": "#FFFFFF",
}
SCHEMES = {True: "Stippla Dark", False: "Stippla Light"}  # colour scheme names, see config/color-schemes
FONT = '"Segoe UI Variable Text", "Segoe UI"'
DISPLAY = '"Segoe UI Variable Display", "Segoe UI"'
# Qt finds only Regular and Bold under the names above and takes Bold for 600: semibold has a name of its own.
# A style sheet names the family in every rule: child widgets do not inherit it.
SEMI = 'font-family: "Segoe UI Variable Text Semibold", "Segoe UI Semibold", "Segoe UI"; font-weight: 600;'
DISPLAY_SEMI = 'font-family: "Segoe UI Variable Display Semibold", "Segoe UI Semibold", "Segoe UI"; font-weight: 600;'
MODES = {"system": "System", "light": "Light", "dark": "Dark"}
ICONS = Path(__file__).parent / "icons"  # line icons in currentColor: the shared Stippla set plus our tools
CANVAS_KEY = "canvasBorderColor"


def _krita():
    from krita import Krita  # type: ignore

    return Krita.instance()


# ---------- mode ----------
def mode() -> str:
    m = config.read_state().get("theme")
    if m not in MODES:
        m = config.studio("theme.json").get("mode")
    return m if m in MODES else "system"


def _system_dark() -> bool:
    if sys.platform == "win32":
        import winreg

        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
            ) as key:
                return winreg.QueryValueEx(key, "AppsUseLightTheme")[0] == 0
        except OSError:
            pass
    return True


def wants_dark() -> bool:
    m = mode()
    return _system_dark() if m == "system" else m == "dark"


# ---------- current look ----------
class _Signals(QObject):
    changed = pyqtSignal()  # connect methods of widgets only: they disconnect themselves when the widget goes


signals = _Signals()
dark = True
t = dict(DARK)  # the current tokens; the dict is updated in place


def _use(is_dark: bool):
    global dark
    dark = is_dark
    t.update(DARK if is_dark else LIGHT)
    _pixmaps.clear()


_pixmaps: dict[tuple, QPixmap] = {}
_svgs: dict[str, str] = {}


def pixmap(name: str, color: str = "text", size: int = 18) -> QPixmap:
    app = QApplication.instance()
    ratio = app.devicePixelRatio() if app else 1.0
    key = (name, color, size, ratio)
    if key not in _pixmaps:
        if name not in _svgs:
            _svgs[name] = (ICONS / f"{name}.svg").read_text(encoding="utf-8")
        px = round(size * ratio)
        svg = _svgs[name].replace("<svg ", f'<svg width="{px}" height="{px}" ', 1)
        svg = svg.replace("currentColor", t.get(color, color))
        img = QImage()
        if not img.loadFromData(svg.encode(), "svg"):
            log(f"theme: icon {name} did not render")
        pm = QPixmap.fromImage(img)
        pm.setDevicePixelRatio(ratio)
        _pixmaps[key] = pm
    return _pixmaps[key]


def icon(name: str, color: str = "text", size: int = 18) -> QIcon:
    return QIcon(pixmap(name, color, size))


def qcolor(name: str) -> QColor:
    return QColor(t[name])


def icon_file(name: str, color: str) -> str:
    """For style sheets, which only take files: the icon in a theme colour, as a path."""
    folder = config.state_path().parent / "stippla_icons"
    path = folder / f"{name}-{t[color][1:]}.svg"
    if not path.exists():
        folder.mkdir(exist_ok=True)
        path.write_text((ICONS / f"{name}.svg").read_text(encoding="utf-8").replace("currentColor", t[color]), encoding="utf-8")
    return path.as_posix()


def font(px: int, weight: int = 400) -> QFont:
    """Text font for widgets that measure or paint with their own font. 500 has no face of its own: the variable
    font draws it (a style sheet for the same widget may set the size, the weight stays)."""
    f = QFont()
    if weight == 600:
        f.setFamilies(["Segoe UI Variable Text Semibold", "Segoe UI Semibold", "Segoe UI"])
        f.setWeight(QFont.Weight.DemiBold)
    else:
        f.setFamilies(["Segoe UI Variable Text", "Segoe UI"])
        if weight == 500:
            f.setVariableAxis(QFont.Tag("wght"), 500)
    f.setPixelSize(px)
    return f


# ---------- switching ----------
def prepare():
    """At plugin load: let Krita build its window in the right colours straight away."""
    _use(wants_dark())
    app = _krita()
    if app.readSetting("theme", "Theme", "") != SCHEMES[dark]:
        app.writeSetting("theme", "Theme", SCHEMES[dark])
        _palette()  # Krita has started in the other look: panels and icons are built from these colours
    _canvas_colour()


def _palette():
    """The main colours of our scheme until Krita loads the scheme itself, together with its window."""
    p = QPalette(qcolor("control"), qcolor("bg"))
    role = QPalette.ColorRole
    for r, name in ((role.WindowText, "text"), (role.Text, "text"), (role.ButtonText, "text"), (role.Base, "surface"),
                    (role.AlternateBase, "bg"), (role.Highlight, "selected"), (role.HighlightedText, "text"),
                    (role.Link, "link"), (role.ToolTipBase, "float"), (role.ToolTipText, "text"),
                    (role.PlaceholderText, "muted")):
        p.setColor(r, qcolor(name))
    for r in (role.WindowText, role.Text, role.ButtonText):
        p.setColor(QPalette.ColorGroup.Disabled, r, qcolor("muted"))
    QApplication.setPalette(p)


def _rgb(colour: str) -> str:
    return ",".join(str(int(colour[i:i + 2], 16)) for i in (1, 3, 5))


def _canvas_colour():
    """Krita keeps the colour around the image in its own settings; one the user picked there stays."""
    app = _krita()
    ours = {_rgb(LIGHT["canvas"]), _rgb(DARK["canvas"]), "128,128,128", ""}
    if app.readSetting("", CANVAS_KEY, "") in ours:
        app.writeSetting("", CANVAS_KEY, _rgb(t["canvas"]))


def _restart_note():
    """Krita draws parts of an open document's window once, in the colours of that moment."""
    app = _krita()
    if app.documents():
        for window in app.windows():
            window.qwindow().statusBar().showMessage(i18n.tr("Restart Retouch to update open documents."), 8000)


def _scheme_action():
    menu = _krita().action("theme_menu")
    if menu is None or menu.menu() is None:
        return None
    return next((a for a in menu.menu().actions() if a.text().replace("&", "") == SCHEMES[dark]), None)


def apply():
    """Bring Krita and our own widgets to the wanted look; does nothing when it already fits."""
    want = wants_dark()
    changed = want != dark
    if changed:
        _use(want)
        _canvas_colour()
    action = _scheme_action()
    if action is None:
        log(f"theme: colour scheme {SCHEMES[dark]!r} is not installed (run setup.ps1)")
    elif not action.isChecked():
        action.trigger()
        changed = True
    if changed:
        signals.changed.emit()
        QTimer.singleShot(0, _restart_note)  # after the menu has closed: that clears the status bar


def set_mode(m: str):
    state = config.read_state()
    state["theme"] = m
    config.write_state(state)
    apply()


def add_menu(menu):
    sub = menu.addMenu("")
    i18n.live(sub.setTitle, "Appearance")
    group = QActionGroup(sub)
    actions = {}
    for key, text in MODES.items():
        a = actions[key] = sub.addAction("")
        i18n.live(a.setText, text)
        a.setCheckable(True)
        group.addAction(a)
        a.triggered.connect(lambda _=False, key=key: set_mode(key))
    actions[mode()].setChecked(True)
    sub.aboutToShow.connect(lambda: actions[mode()].setChecked(True))
    return sub


def install(window):
    from . import workspace

    apply()
    workspace.install(window)
    app = QApplication.instance()
    if not app.property("stippla_theme"):
        app.setProperty("stippla_theme", True)
        # coming back from Windows settings or Stippla Studio: two tiny reads, no timer
        app.applicationStateChanged.connect(
            lambda s: apply() if s == Qt.ApplicationState.ApplicationActive else None
        )
