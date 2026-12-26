# SPDX-License-Identifier: GPL-3.0-or-later
"""Select Subject: one click selects the main object, with the background model of Krita Vision Tools."""
from __future__ import annotations

import time

from PyQt6.QtCore import QByteArray, Qt
from PyQt6.QtWidgets import QApplication

from .i18n import tr
from .log import log

MODEL = "birefnet/BiRefNet-lite-F16.gguf"


def _krita():
    from krita import Krita  # type: ignore

    return Krita.instance()


def _alpha(pixels: bytes, w: int, h: int, backend: str) -> bytes:
    """Works on a scratch document, so the user's image and undo history stay untouched."""
    app = _krita()
    f = app.filter("background_removal")
    cfg = f.configuration()
    cfg.setProperties({"backend": backend, "foreground_estimation": False, "model": MODEL})
    f.setConfiguration(cfg)
    doc = app.createDocument(w, h, "subject", "RGBA", "U8", "", 72.0)
    try:
        node = doc.createNode("subject", "paintlayer")
        doc.rootNode().addChildNode(node, None)
        node.setPixelData(QByteArray(pixels), 0, 0, w, h)
        f.apply(node, 0, 0, w, h)
        return bytes(node.pixelData(0, 0, w, h))[3::4]
    finally:
        doc.close()


def select(window):
    from krita import Selection  # type: ignore

    app = _krita()
    doc = app.activeDocument()
    say = window.statusBar().showMessage
    if doc is None:
        return say(tr("Open a file first"), 4000)
    if "background_removal" not in app.filters():
        return say(tr("Krita Vision Tools is not installed (setup.ps1 installs it)"), 6000)
    say(tr("Selecting the subject…"))
    QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
    QApplication.processEvents()
    started = time.time()
    try:
        w, h = doc.width(), doc.height()
        image = doc.projection(0, 0, w, h)
        data = image.constBits()
        data.setsize(image.sizeInBytes())
        pixels = bytes(data)
        mask = b""
        for backend in ("gpu", "cpu"):
            try:
                mask = _alpha(pixels, w, h, backend)
            except Exception as e:  # noqa: BLE001
                log(f"subject: {backend} failed: {e!r}")
                mask = b""
            # an untouched image is opaque everywhere: then the model did not run
            if mask and min(mask) < 128:
                break
        found = bool(mask) and min(mask) < 128 <= max(mask)
        if found:
            sel = Selection()
            sel.setPixelData(QByteArray(mask), 0, 0, w, h)
            doc.setSelection(sel)
        log(f"subject: {backend} {time.time() - started:.1f} s, found={found}")
        say(tr("Subject selected" if found else "No clear subject found"), 4000)
    finally:
        QApplication.restoreOverrideCursor()