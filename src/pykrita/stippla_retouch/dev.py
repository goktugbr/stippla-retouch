# SPDX-License-Identifier: GPL-3.0-or-later
"""Developer probe: only active when STIPPLA_RETOUCH_DEV points to a folder.

Drop a probe.py into that folder; it is executed inside Krita (with `Krita`, `log`
and `out` available) and whatever is passed to out() lands in probe.out.
"""
from __future__ import annotations

import os
import traceback
from pathlib import Path

from PyQt6.QtCore import QTimer

from .log import log

_timer = None


def start():
    global _timer
    folder = os.environ.get("STIPPLA_RETOUCH_DEV")
    if not folder:
        return
    base = Path(folder)
    base.mkdir(parents=True, exist_ok=True)
    script, result = base / "probe.py", base / "probe.out"
    state = {"mtime": script.stat().st_mtime if script.exists() else 0.0}

    def tick():
        try:
            m = script.stat().st_mtime if script.exists() else 0.0
        except OSError:
            return
        if m == state["mtime"]:
            return
        state["mtime"] = m
        lines: list[str] = []

        def out(*a):
            lines.append(" ".join(str(x) for x in a))

        from krita import Krita  # type: ignore

        try:
            exec(script.read_text(encoding="utf-8"), {"Krita": Krita, "log": log, "out": out})
        except Exception:
            lines.append(traceback.format_exc())
        result.write_text("\n".join(lines) + "\n", encoding="utf-8")

    _timer = QTimer()
    _timer.timeout.connect(tick)
    _timer.start(500)
    log(f"dev probe active in {base}")
