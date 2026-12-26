# SPDX-License-Identifier: GPL-3.0-or-later
"""Retouch does not connect to the internet by itself.

Three things in the programs it is made of would, without anyone asking for it:
  * the AI plugin's update check, at every start (api.interstice.cloud)
  * the AI plugin's lookup of LoRA files by their checksum (civitai.com)
  * the crash handler's search for debug symbols, after a crash (msdl.microsoft.com)

The first two have a setting, saved per Windows user. It is switched off once; a marker remembers that, so whoever
switches one on again keeps it. uninstall.ps1 reads the marker too. This runs while the plugins load. The AI plugin
loads before us and has its check waiting by then, but nothing is sent until Krita's event loop runs.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from .log import log

AI_KEYS = ("auto_update", "civitai_collection")


def marker_path() -> Path:
    return Path(os.environ["LOCALAPPDATA"]) / "StipplaRetouch" / "network-defaults.json"


def install():
    if sys.platform != "win32":
        return
    # A folder on this computer in place of the crash handler's default, Microsoft's symbol server
    if "_NT_ALT_SYMBOL_PATH" not in os.environ:
        os.environ.setdefault("_NT_SYMBOL_PATH", str(Path(__file__).resolve().parent))
    try:
        _ai_defaults()
        marker = marker_path()
        if marker.exists():
            return
        done = {"version": 1, "switched_off": _switch_off_ai()}
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text(json.dumps(done, indent=2), encoding="utf-8")
        log(f"automatic connections switched off: {done}")
    except Exception as e:  # no marker then: the next start tries again
        log(f"automatic connections: {e!r}")


def _ai():
    """The AI plugin's root object, once it has started completely"""
    root = getattr(sys.modules.get("ai_diffusion.model.root"), "root", None)
    return root if "ai_diffusion.extension" in sys.modules and hasattr(root, "_auto_update") else None


def _ai_defaults():
    """Its "Restore Defaults" button keeps them off as well"""
    if _ai():
        from ai_diffusion.settings import Settings  # type: ignore

        for key in AI_KEYS:
            getattr(Settings, f"_{key}").default = False


def _switch_off_ai() -> list[str]:
    """Returns what was on"""
    if _ai():
        from ai_diffusion import eventloop  # type: ignore
        from ai_diffusion.settings import settings  # type: ignore

        on = [key for key in AI_KEYS if getattr(settings, key)]
        for key in on:
            setattr(settings, key, False)
        for task in list(eventloop._pending_tasks):
            if "AutoUpdate" in getattr(task.get_coro(), "__qualname__", ""):
                task.cancel()
        if on:
            settings.save()
        return on
    path = Path(os.environ["APPDATA"]) / "krita" / "ai_diffusion" / "settings.json"
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    on = [key for key in AI_KEYS if data.get(key, True)]
    if on:
        data.update(dict.fromkeys(on, False))
        path.write_text(json.dumps(data, indent=4), encoding="utf-8")
    return on
