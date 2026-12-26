# SPDX-License-Identifier: GPL-3.0-or-later
"""Retouch's own settings, kept in retouch.json next to the plugin's install root.

Look-up order: $STIPPLA_RETOUCH_CONFIG, then <Retouch root>/config/retouch.json (this computer's own,
made by setup.ps1), then retouch.default.json, then built-in defaults.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

PLUGIN_DIR = Path(__file__).resolve().parent

DEFAULTS = {
    # Command that starts the local ComfyUI when it isn't running (list of args); empty = no ComfyUI here.
    "comfyui_launch": [],
    "comfyui_url": "127.0.0.1:8188",
    # Apply the standard dock layout the first time (and from the menu).
    "apply_layout_on_first_run": True,
    # Re-apply the classic shortcut scheme at every start.
    "force_classic_shortcuts": True,
    # Show the floating AI Fill bar under a selection.
    "show_generative_fill_bar": True,
}


# Keys that had another name up to 0.2.1. A retouch.json from then keeps working.
OLD_KEYS = {"force_photoshop_shortcuts": "force_classic_shortcuts"}


def _candidates():
    env = os.environ.get("STIPPLA_RETOUCH_CONFIG")
    if env:
        yield Path(env)
    # PLUGIN_DIR may be a junction: <root>/src/pykrita/stippla_retouch
    for parent in list(PLUGIN_DIR.parents)[:5]:
        yield parent / "config" / "retouch.json"


def find(name: str) -> Path | None:
    """A file from the config folder, e.g. shortcuts.json."""
    for path in _candidates():
        if (f := path.parent / name).is_file():
            return f
    return None


def load() -> dict:
    data = dict(DEFAULTS)
    for path in (find("retouch.json"), find("retouch.default.json")):
        try:
            if path is not None:
                own = json.loads(path.read_text(encoding="utf-8-sig"))
                for old, new in OLD_KEYS.items():
                    if old in own:
                        own.setdefault(new, own.pop(old))
                data.update(own)
                data["_path"] = str(path)
                break
        except Exception:
            continue
    return data


def launch_command(cfg: dict) -> list[str]:
    """How to start ComfyUI on this computer; paths in it may be relative to the Retouch folder."""
    cmd = [str(a) for a in cfg.get("comfyui_launch") or []]
    root = Path(cfg["_path"]).parent.parent if "_path" in cfg else None
    return [str(root / a) if root and ("/" in a or "\\" in a) and (root / a).is_file() else a for a in cmd]


def studio(name: str) -> dict:
    """A choice shared by all Stippla apps, e.g. theme.json in the Stippla Studio folder next to Retouch."""
    if root := find("retouch.json") or find("retouch.default.json"):
        try:
            data = json.loads((root.parents[2] / name).read_text(encoding="utf-8-sig"))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            pass
    return {}


def state_path() -> Path:
    from krita import Krita  # type: ignore

    base = Path(Krita.instance().getAppDataLocation())
    base.mkdir(parents=True, exist_ok=True)
    return base / "stippla_retouch_state.json"


def read_state() -> dict:
    try:
        return json.loads(state_path().read_text(encoding="utf-8"))
    except Exception:
        return {}


def write_state(state: dict):
    try:
        state_path().write_text(json.dumps(state, indent=2), encoding="utf-8")
    except Exception:
        pass
