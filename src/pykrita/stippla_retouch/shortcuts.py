# SPDX-License-Identifier: GPL-3.0-or-later
"""Classic image-editor keyboard shortcuts.

Setup selects Krita's scheme "classic_shortcuts" (its name in our copy, see scripts/labels.ps1) in kritarc and writes
the Stippla extras (lasso on L, etc.) to kritashortcutsrc. This module is the
runtime fallback: it applies the same set to the live actions when the scheme
isn't active (for example after a reset of Krita's settings).
"""
from __future__ import annotations

import configparser
import json
import sys
from pathlib import Path

from PyQt6.QtCore import QStandardPaths
from PyQt6.QtGui import QKeySequence

from . import config
from .log import log

# our name for it first; the second is what a fresh Krita calls it
SCHEMES = ("classic_shortcuts", "photoshop_compatible")

# Usual shortcuts that Krita's classic scheme leaves out or maps differently.
# The list lives in config/shortcuts.json, which setup.ps1 also writes to kritashortcutsrc.
def overrides() -> dict[str, str]:
    path = config.find("shortcuts.json")
    if path is None:
        log("shortcuts: config/shortcuts.json not found")
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        log(f"shortcuts: {path} is not readable: {e!r}")
        return {}
    return {k: v for k, v in data.items() if not k.startswith("_")}

def _scheme_file() -> Path | None:
    exe = Path(sys.executable).resolve()
    for base in [exe.parent.parent, exe.parent, *exe.parents]:
        for name in SCHEMES:
            f = base / "share" / "krita" / "shortcuts" / f"{name}.shortcuts"
            if f.exists():
                return f
    return None


def _kritarc() -> Path:
    return Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.GenericConfigLocation)) / "kritarc"


def _scheme_active() -> bool:
    try:
        text = _kritarc().read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return False
    in_group = False
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("["):
            in_group = line == "[Shortcut Schemes]"
        elif in_group and line.startswith("Current Scheme="):
            name = line.partition("=")[2].strip()
            path = _scheme_file()  # a scheme whose file is gone is not active
            return name in SCHEMES and path is not None and path.stem == name
    return False


def _read_scheme() -> dict[str, str]:
    path = _scheme_file()
    if path is None:
        log("shortcuts: scheme file not found")
        return {}
    parser = configparser.ConfigParser(interpolation=None, delimiters=("=",))
    parser.optionxform = str  # keep case
    parser.read(path, encoding="utf-8")
    return dict(parser["Shortcuts"]) if parser.has_section("Shortcuts") else {}


def ensure_classic(force=False):
    from krita import Krita  # type: ignore

    mapping = {} if (_scheme_active() and not force) else _read_scheme()
    mapping.update(overrides())
    app = Krita.instance()
    applied = 0
    for name, keys in mapping.items():
        action = app.action(name)
        if action is None:
            continue
        if keys.strip().lower() == "none":
            action.setShortcuts([])
        else:
            action.setShortcuts([QKeySequence(k.strip()) for k in keys.split(";") if k.strip()])
        applied += 1
    log(f"shortcuts: applied {applied} shortcuts (scheme active={_scheme_active()}, force={force})")
