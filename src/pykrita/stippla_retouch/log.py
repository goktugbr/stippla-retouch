# SPDX-License-Identifier: GPL-3.0-or-later
from __future__ import annotations

import datetime
from pathlib import Path

_path: Path | None = None


def _file() -> Path | None:
    global _path
    if _path is None:
        try:
            from krita import Krita  # type: ignore

            _path = Path(Krita.instance().getAppDataLocation()) / "stippla_retouch.log"
        except Exception:
            return None
    return _path


def log(msg: str):
    line = f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} {msg}"
    print(f"[Stippla Retouch] {msg}")
    try:
        if f := _file():
            with f.open("a", encoding="utf-8") as fh:
                fh.write(line + "\n")
    except Exception:
        pass
