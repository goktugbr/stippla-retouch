# SPDX-License-Identifier: GPL-3.0-or-later
"""Interface language: English (the source text), Turkish and German.

The language comes from Stippla Studio's language.json until the user picks one in
Retouch; then that choice wins. Our own texts switch at once. Krita and the AI plugin
read their language when they start, so they follow at the next start.
"""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QCoreApplication, QDateTime, QLocale, QObject, QSettings, QStandardPaths, pyqtSignal

from . import config
from .log import log

LANGUAGES = {"en": "English", "tr": "Türkçe", "de": "Deutsch"}
# names of Krita's own translations; "en" has our names for some built-in texts (scripts/names.ps1), "en_US" would skip them
KRITA = {"en": "en", "tr": "tr", "de": "de"}
LOCALE = {"en": "en_GB", "tr": "tr_TR", "de": "de_DE"}  # for dates

# on the selection bar and in the AI panel when this computer has no ComfyUI
NO_AI = "AI isn’t set up on this computer. Everything else works."

# English: (Turkish, German). A missing text is shown in English.
TEXTS = {
    # menus and actions
    "AI Fill…": ("Yapay Zekâyla Doldur…", "Mit KI füllen…"),
    "Smart Remove": ("Akıllı Kaldır", "Intelligent entfernen"),
    "Edit selection with AI…": ("Seçimi yapay zeka ile düzenle…", "Auswahl mit KI bearbeiten…"),
    "Select subject": ("Konu seç", "Motiv auswählen"),
    "Edit toolbar…": ("Araç çubuğunu düzenle…", "Werkzeugleiste bearbeiten…"),
    "Reset to standard layout": ("Standart düzene dön", "Standardlayout wiederherstellen"),
    "Apply classic shortcuts": ("Klasik kısayolları uygula", "Klassische Tastenkürzel anwenden"),
    "About Stippla Retouch": ("Stippla Retouch hakkında", "Über Stippla Retouch"),
    "Appearance": ("Görünüm", "Darstellung"),
    "System": ("Sistem", "System"),
    "Light": ("Açık", "Hell"),
    "Dark": ("Koyu", "Dunkel"),
    "Restart Retouch to update open documents.": (
        "Açık belgeleri güncellemek için Retouch’ı yeniden başlat.",
        "Starte Retouch neu, um offene Dokumente zu aktualisieren."),
    "Language": ("Dil", "Sprache"),
    "Restart to apply to all menus": (
        "Tüm menülere uygulamak için yeniden başlat", "Neu starten, um alle Menüs umzustellen"),
    "About Krita (base software)": ("Krita hakkında (temel yazılım)", "Über Krita (Basissoftware)"),
    "User manual": ("Kullanım kılavuzu", "Handbuch"),
    "Report a bug…": ("Hata bildir…", "Fehler melden…"),
    # home
    "Stippla settings…": ("Stippla ayarları…", "Stippla-Einstellungen…"),
    "Welcome to Retouch": ("Retouch’a hoş geldin", "Willkommen bei Retouch"),
    "Start something new or carry on with a recent file.": (
        "Yeni bir şeye başla ya da son dosyalardan devam et.",
        "Beginne etwas Neues oder mach mit einer letzten Datei weiter."),
    "Search recent files": ("Son dosyalarda ara", "Letzte Dateien durchsuchen"),
    "Drop files here to open": ("Açmak için dosyaları buraya bırak", "Dateien zum Öffnen hier ablegen"),
    "just now": ("az önce", "gerade eben"),
    "{0} min ago": ("{0} dk önce", "vor {0} Min."),
    "{0} h ago": ("{0} sa önce", "vor {0} Std."),
    "yesterday": ("dün", "gestern"),
    "{0} days ago": ("{0} gün önce", "vor {0} Tagen"),
    "Remove from the list": ("Listeden kaldır", "Aus der Liste entfernen"),
    "More settings…": ("Diğer ayarlar…", "Weitere Einstellungen…"),
    "Performance, brushes, shortcuts, files and more": (
        "Performans, fırçalar, kısayollar, dosyalar ve diğerleri", "Leistung, Pinsel, Tastenkürzel, Dateien und mehr"),
    "Close": ("Kapat", "Schließen"),
    "Float": ("Ayır", "Ablösen"),
    "Home": ("Ana sayfa", "Startseite"),
    "New file…": ("Yeni dosya…", "Neue Datei…"),
    "Open…": ("Aç…", "Öffnen…"),
    "Open": ("Aç", "Öffnen"),
    "New from clipboard": ("Panodan yeni", "Aus Zwischenablage"),
    "Settings": ("Ayarlar", "Einstellungen"),
    "About": ("Hakkında", "Über"),
    "Quick start": ("Hızlı başla", "Schnellstart"),
    "Recent files": ("Son dosyalar", "Zuletzt verwendet"),
    "No recent files yet.": ("Henüz son dosya yok.", "Noch keine zuletzt verwendeten Dateien."),
    "No files match your search.": ("Aramaya uyan dosya yok.", "Keine passenden Dateien gefunden."),
    "Pin": ("Sabitle", "Anheften"),
    "Unpin": ("Sabitlemeyi kaldır", "Lösen"),
    "Show in folder": ("Klasörde göster", "Im Ordner anzeigen"),
    "Images": ("Görüntüler", "Bilder"),
    "All files": ("Tüm dosyalar", "Alle Dateien"),
    "Untitled": ("Adsız", "Unbenannt"),
    "A4 print": ("A4 baskı", "A4 Druck"),
    "A3 print": ("A3 baskı", "A3 Druck"),
    "Instagram square": ("Instagram kare", "Instagram Quadrat"),
    "Instagram portrait": ("Instagram dikey", "Instagram hoch"),
    "A1 sheet": ("A1 pafta", "A1 Plan"),
    # shown instead of a colour profile's own name (names.py)
    "Wide-gamut RGB (1998)": ("Geniş gamlı RGB (1998)", "RGB mit großem Farbumfang (1998)"),
    # about
    "Version {0}": ("Sürüm {0}", "Version {0}"),
    "Based on {0}, {1} and {2} (Acly).": ("Temel: {0}, {1} ve {2} (Acly).", "Basiert auf {0}, {1} und {2} (Acly)."),
    "Some icons are based on Feather, Lucide and Tabler Icons.": (
        "Bazı simgeler Feather, Lucide ve Tabler Icons’a dayanır.",
        "Einige Symbole basieren auf Feather, Lucide und Tabler Icons."),
    "Photo editing with AI that runs on this computer.": (
        "Bu bilgisayarda çalışan yapay zeka ile fotoğraf düzenleme.",
        "Fotobearbeitung mit KI, die auf diesem Computer läuft."),
    "Free and open source, GPL-3.0-or-later.": (
        "Ücretsiz ve açık kaynak, GPL-3.0-or-later.", "Kostenlos und quelloffen, GPL-3.0-or-later."),
    # AI fill bar
    "AI Fill": ("Yapay Zekâyla Doldur", "Mit KI füllen"),
    "Fill the selection with what you describe (Ctrl+Shift+G)": (
        "Seçimi yazdığın şeyle doldur (Ctrl+Shift+G)", "Auswahl mit dem füllen, was du beschreibst (Strg+Umschalt+G)"),
    "Remove": ("Kaldır", "Entfernen"),
    "Remove what is selected and fill from the surroundings (Shift+F5)": (
        "Seçimdekini sil, çevresine göre doldur (Shift+F5)",
        "Auswahl entfernen und passend zur Umgebung füllen (Umschalt+F5)"),
    "Edit": ("Düzenle", "Bearbeiten"),
    "Change the selected area with an instruction": (
        "Seçili alanı talimatla değiştir", "Ausgewählten Bereich per Anweisung ändern"),
    "Generate": ("Oluştur", "Erstellen"),
    "Close (Esc)": ("Kapat (Esc)", "Schließen (Esc)"),
    "Generating…": ("Oluşturuluyor…", "Wird erstellt…"),
    "Removing…": ("Kaldırılıyor…", "Wird entfernt…"),
    "Editing…": ("Düzenleniyor…", "Wird bearbeitet…"),
    "Cancel": ("İptal", "Abbrechen"),
    "Previous": ("Önceki", "Zurück"),
    "Next": ("Sonraki", "Weiter"),
    "Apply": ("Uygula", "Anwenden"),
    "Add as a new layer": ("Yeni katman olarak ekle", "Als neue Ebene hinzufügen"),
    "Generate more": ("Daha fazla", "Mehr erstellen"),
    "New variations with the same prompt": ("Aynı istemle yeni varyasyonlar", "Neue Varianten mit derselben Eingabe"),
    "Discard": ("Vazgeç", "Verwerfen"),
    "ComfyUI is not connected.": ("ComfyUI bağlı değil.", "ComfyUI ist nicht verbunden."),
    "Starting ComfyUI, connecting…": ("ComfyUI başlatılıyor, bağlanılıyor…", "ComfyUI startet, Verbindung wird aufgebaut…"),
    "Start": ("Başlat", "Starten"),
    "Reconnect": ("Yeniden bağlan", "Neu verbinden"),
    "Make a selection first (e.g. Lasso: L)": (
        "Önce bir seçim yap (ör. Kement: L)", "Erstelle zuerst eine Auswahl (z. B. Lasso: L)"),
    "What should change? e.g. 'make the shirt red'": (
        "Ne değişsin? ör. 'gömleği kırmızı yap'", "Was soll sich ändern? z. B. „Hemd rot färben“"),
    "What to add? Leave empty to match the surroundings": (
        "Ne eklensin? Boş bırakırsan çevresine uyar", "Was hinzufügen? Leer = passend zur Umgebung"),
    "The AI plugin is not ready": ("Yapay zeka eklentisi hazır değil", "Das KI-Plugin ist nicht bereit"),
    "Editing needs an edit model (Qwen Image Edit / Flux Kontext).": (
        "Düzenleme için bir edit modeli gerekli (Qwen Image Edit / Flux Kontext).",
        "Zum Bearbeiten ist ein Edit-Modell nötig (Qwen Image Edit / Flux Kontext)."),
    "Could not start generating: {0}": ("Üretim başlatılamadı: {0}", "Erstellen konnte nicht gestartet werden: {0}"),
    "AI error: {0}": ("Yapay zeka hatası: {0}", "KI-Fehler: {0}"),
    "Result added as a new layer": ("Sonuç yeni katman olarak eklendi", "Ergebnis als neue Ebene hinzugefügt"),
    NO_AI: (
        "Yapay zeka bu bilgisayarda kurulu değil. Diğer her şey çalışır.",
        "KI ist auf diesem Computer nicht eingerichtet. Alles andere funktioniert."),
    "Could not start ComfyUI: {0}": ("ComfyUI başlatılamadı: {0}", "ComfyUI konnte nicht gestartet werden: {0}"),
    # select subject
    "Open a file first": ("Önce bir dosya aç", "Öffne zuerst eine Datei"),
    "Krita Vision Tools is not installed (setup.ps1 installs it)": (
        "Krita Vision Tools kurulu değil (setup.ps1 kurar)", "Krita Vision Tools fehlt (setup.ps1 installiert es)"),
    "Selecting the subject…": ("Konu seçiliyor…", "Motiv wird ausgewählt…"),
    "Subject selected": ("Konu seçildi", "Motiv ausgewählt"),
    "No clear subject found": ("Belirgin bir konu bulunamadı", "Kein eindeutiges Motiv gefunden"),
    # toolbar
    "Stippla Tools": ("Stippla Araçlar", "Stippla Werkzeuge"),
    "More tools and editing": ("Ek araçlar ve düzenleme", "Weitere Werkzeuge und Bearbeiten"),
    "Foreground / background colour (X swaps, D resets)": (
        "Ön plan / arka plan rengi (X değiştirir, D sıfırlar)",
        "Vorder-/Hintergrundfarbe (X tauscht, D setzt zurück)"),
    "Foreground colour": ("Ön plan rengi", "Vordergrundfarbe"),
    "Background colour": ("Arka plan rengi", "Hintergrundfarbe"),
    "Edit toolbar": ("Araç çubuğunu düzenle", "Werkzeugleiste bearbeiten"),
    "Two columns": ("İki sütun", "Zwei Spalten"),
    "Toolbar": ("Araç çubuğu", "Werkzeugleiste"),
    "Extra tools": ("Ek araçlar", "Weitere Werkzeuge"),
    "Drag to reorder, drop on a tool to group, double-click to hide.": (
        "Sıralamak için sürükle; gruplamak için bir aracın üstüne bırak; gizlemek için çift tıkla.",
        "Ziehen zum Sortieren, auf ein Werkzeug ablegen zum Gruppieren, Doppelklick zum Ausblenden."),
    "Done": ("Tamam", "Fertig"),
    "Reset to default": ("Varsayılana dön", "Zurücksetzen"),
    # tools
    "Move": ("Taşı", "Verschieben"),
    "Transform": ("Dönüştür", "Transformieren"),
    "Rectangular marquee": ("Dikdörtgen seçim", "Auswahlrechteck"),
    "Elliptical marquee": ("Elips seçim", "Auswahlellipse"),
    "Lasso": ("Kement", "Lasso"),
    "Polygonal lasso": ("Çokgen kement", "Polygon-Lasso"),
    "Magnetic lasso": ("Manyetik kement", "Magnetisches Lasso"),
    "Curve selection": ("Eğri ile seçim", "Kurvenauswahl"),
    "Object selection (box)": ("Nesne seçimi (kutu)", "Objektauswahl (Rahmen)"),
    "Object selection (click)": ("Nesne seçimi (tıkla)", "Objektauswahl (Klick)"),
    "Magic wand": ("Sihirli değnek", "Zauberstab"),
    "Similar colours": ("Benzer renkler", "Ähnliche Farben"),
    "Crop": ("Kırp", "Freistellen"),
    "Eyedropper": ("Damlalık", "Pipette"),
    "Ruler": ("Cetvel", "Lineal"),
    "Smart patch": ("Akıllı yama", "Intelligentes Ausbessern"),
    "Smart fill": ("Akıllı dolgu", "Intelligentes Füllen"),
    "Brush": ("Fırça", "Pinsel"),
    "Symmetry brush": ("Simetrik fırça", "Symmetriepinsel"),
    "Clone stamp": ("Klon", "Kopierstempel"),
    "Eraser": ("Silgi", "Radiergummi"),
    "Gradient": ("Degrade", "Verlauf"),
    "Paint bucket": ("Boya kovası", "Füllwerkzeug"),
    "Text": ("Metin", "Text"),
    "Pen": ("Kalem (eğri)", "Zeichenstift"),
    "Freeform pen": ("Serbest yol", "Freihand-Zeichenstift"),
    "Edit path": ("Yol düzenle", "Pfad bearbeiten"),
    "Rectangle": ("Dikdörtgen", "Rechteck"),
    "Ellipse": ("Elips", "Ellipse"),
    "Polygon": ("Çokgen", "Polygon"),
    "Polyline": ("Çoklu çizgi", "Linienzug"),
    "Line": ("Çizgi", "Linie"),
    "Hand": ("El", "Hand"),
    "Zoom": ("Yakınlaştır", "Zoom"),
    "Select shapes": ("Şekil seç", "Formen auswählen"),
    "Comic panel cutter": ("Panel bölme", "Comic-Panel-Schneider"),
    "Calligraphy": ("Kaligrafi", "Kalligrafie"),
    "Colorize mask": ("Renklendirme maskesi", "Kolorierungsmaske"),
    "Enclose and fill": ("Çevrele ve doldur", "Umschließen und füllen"),
    "Dynamic brush": ("Dinamik fırça", "Dynamischer Pinsel"),
    "Perspective assistant": ("Perspektif yardımcısı", "Perspektivassistent"),
    "Reference images": ("Referans resim", "Referenzbilder"),
}


class _Signals(QObject):
    changed = pyqtSignal()


signals = _Signals()
current = "en"
_krita_running = "en"  # the language Krita's own menus have in this run
_live: list[tuple] = []


# ---------- texts ----------
def tr(text: str, *args) -> str:
    if current != "en" and text in TEXTS:
        text = TEXTS[text][0 if current == "tr" else 1]
    return text.format(*args) if args else text


def live(put, text: str, prefix: str = ""):
    """Set a text now and again whenever the language changes."""
    put(prefix + tr(text))
    _live.append((put, text, prefix))


def _refresh_live():
    kept = []
    for entry in _live:
        put, text, prefix = entry
        try:
            put(prefix + tr(text))
            kept.append(entry)
        except RuntimeError:
            pass  # its window is closed
    _live[:] = kept


def ago(timestamp: float) -> str:
    """"20 min ago"; older than a week: the date."""
    then, now = QDateTime.fromSecsSinceEpoch(int(timestamp)), QDateTime.currentDateTime()
    minutes, days = then.secsTo(now) // 60, then.date().daysTo(now.date())
    if minutes < 1:
        return tr("just now")
    if minutes < 60:
        return tr("{0} min ago", minutes)
    if days == 0 or minutes < 6 * 60:
        return tr("{0} h ago", minutes // 60)
    if days == 1:
        return tr("yesterday")
    if days < 7:
        return tr("{0} days ago", days)
    return QLocale(LOCALE[current]).toString(then.date(), QLocale.FormatType.ShortFormat)


def date(timestamp: float) -> str:
    locale = QLocale(LOCALE[current])
    return locale.toString(QDateTime.fromSecsSinceEpoch(int(timestamp)), QLocale.FormatType.ShortFormat)


# ---------- which language ----------
def _wanted() -> str:
    lang = config.read_state().get("language")
    if lang not in LANGUAGES:
        lang = config.studio("language.json").get("language")
    return lang if lang in LANGUAGES else "en"


def _override() -> QSettings:
    folder = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.GenericConfigLocation)
    return QSettings(str(Path(folder) / "klanguageoverridesrc"), QSettings.Format.IniFormat)


def _keys() -> list[str]:
    """Krita looks its language up under the name of the program file."""
    return ["krita", Path(QCoreApplication.applicationFilePath()).stem]


def prepare():
    """At plugin load, before any of our texts exist."""
    global current, _krita_running
    current = _wanted()
    value = _override().value(f"Language/{_keys()[-1]}", "") or ""
    if isinstance(value, (bytes, bytearray)) or hasattr(value, "data"):
        value = bytes(value).decode("utf-8", "replace")
    value = str(value) or QLocale.system().uiLanguages()[0]
    _krita_running = value.split(":")[0].replace("-", "_").split("_")[0]
    _hand_over()


def _hand_over():
    """Tell Krita once per change, so a language picked in Krita's own dialog is left alone."""
    state = config.read_state()
    settings = _override()
    missing = [k for k in _keys() if not settings.contains(f"Language/{k}")]
    if state.get("krita_language") == current and not missing:
        # up to 0.1.0 English was written as en_US
        keys = [k for k in _keys() if str(settings.value(f"Language/{k}", "")) == "en_US"]
        if not keys:
            return
    else:
        keys = _keys()
    for key in keys:
        settings.setValue(f"Language/{key}", KRITA[current])
    settings.sync()
    if settings.status() != QSettings.Status.NoError:
        return log("language: klanguageoverridesrc could not be written")
    state["krita_language"] = current
    config.write_state(state)
    log(f"language: Krita starts in {KRITA[current]} from the next start")


def sync_ai_plugin():
    """Once the AI plugin has loaded its settings."""
    state = config.read_state()
    if state.get("ai_language") == current:
        return
    try:
        from ai_diffusion.settings import settings  # type: ignore

        settings.language = current
        settings.save()
    except Exception as e:  # noqa: BLE001
        return log(f"language: AI plugin not updated: {e!r}")
    state["ai_language"] = current
    config.write_state(state)


# our presets in the AI plugin's model list; files from older versions have the Turkish names
STYLES = {
    "stippla-foto-realvisxl.json": ("Photo (RealVisXL)", "Fotoğraf (RealVisXL)", "Foto (RealVisXL)", "Ana Fotoğraf (RealVisXL)"),
    "stippla-duzenle-qwen-edit-2509.json": (
        "Edit (Qwen Image Edit 2509)", "Düzenle (Qwen Image Edit 2509)", "Bearbeiten (Qwen Image Edit 2509)"),
}


def name_styles():
    """Shown names only, the files stay; a preset the user renamed keeps that name."""
    try:
        from ai_diffusion.style import Styles  # type: ignore

        styles, changed = Styles.list(), False
        for filename, names in STYLES.items():
            style = styles.find(filename)
            want = names[list(LANGUAGES).index(current)]
            if style is not None and style.name in names and style.name != want:
                style.name, changed = want, True
        if changed:
            styles.name_changed.emit()
    except Exception as e:  # noqa: BLE001
        log(f"language: AI presets not renamed: {e!r}")


def pending() -> bool:
    """Krita's own menus are still in another language."""
    return _krita_running != current


def refresh():
    """Pick up a change of the wanted language; does nothing when there is none."""
    global current
    want = _wanted()
    if want == current:
        return
    current = want
    _hand_over()
    sync_ai_plugin()
    name_styles()
    _refresh_live()
    signals.changed.emit()


def choose(lang: str):
    state = config.read_state()
    state["language"] = lang
    config.write_state(state)
    refresh()


def add_menu(menu):
    from PyQt6.QtGui import QActionGroup

    sub = menu.addMenu("")
    live(sub.setTitle, "Language")
    group = QActionGroup(sub)
    actions = {}
    for key, name in LANGUAGES.items():  # every language in its own name
        a = actions[key] = sub.addAction(name)
        a.setCheckable(True)
        group.addAction(a)
        a.triggered.connect(lambda _=False, key=key: choose(key))
    sub.addSeparator()
    note = sub.addAction("")
    note.setEnabled(False)
    live(note.setText, "Restart to apply to all menus")

    def show():
        actions[current].setChecked(True)
        note.setVisible(pending())

    sub.aboutToShow.connect(show)
    show()
    return sub
