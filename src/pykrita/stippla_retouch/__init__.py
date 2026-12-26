# Stippla Retouch - part of Stippla Studio
# Copyright (C) 2026 Stippla Studio
# SPDX-License-Identifier: GPL-3.0-or-later
"""Stippla Retouch: a familiar image-editor shell around Krita + krita-ai-diffusion."""

__version__ = "0.2.5"
APP_NAME = "Stippla Retouch"
APP_ID = "com.stippla.retouch"
SUITE = "Stippla Studio"

from krita import Krita  # type: ignore

from . import offline, quiet

quiet.install()  # before anything can start a program
offline.install()  # before Krita's event loop runs, so before the AI plugin's update check is sent

from .extension import RetouchExtension

from . import toolbar

toolbar.register()
Krita.instance().addExtension(RetouchExtension(Krita.instance()))
