# SPDX-License-Identifier: GPL-3.0-or-later
"""Programs started from Retouch never open a console window.

Retouch has no console of its own, so Windows would give every console program it starts a new, visible one.
Our own code asks for none, but the AI plugin forgets it in one place (the version checks of its server
installer). This makes "no window" the default for every plugin in this Krita; asyncio uses the same class.
"""
from __future__ import annotations

import subprocess
import sys


def install():
    if sys.platform != "win32" or getattr(subprocess.Popen, "stippla_quiet", False):
        return
    start = subprocess.Popen.__init__

    def quiet(self, *args, **kwargs):
        flags = kwargs.get("creationflags", 0)
        if len(args) < 14 and not flags & subprocess.CREATE_NEW_CONSOLE:  # the 14th is creationflags itself
            # DETACHED_PROCESS cancels CREATE_NO_WINDOW, and then the program's own children open windows
            kwargs["creationflags"] = flags & ~subprocess.DETACHED_PROCESS | subprocess.CREATE_NO_WINDOW
        start(self, *args, **kwargs)

    subprocess.Popen.__init__ = quiet
    subprocess.Popen.stippla_quiet = True
