"""Shared Qt WebEngine helpers (inline QWebChannel injection for setHtml)."""

from __future__ import annotations

import functools

import PySide6.QtWebChannel  # noqa: F401 - registers :/qtwebchannel/qwebchannel.js resource
from PySide6.QtCore import QFile, QIODevice


@functools.lru_cache(maxsize=1)
def qwebchannel_script() -> str:
    """Read Qt's embedded qwebchannel.js so setHtml() pages never hit qrc:// origin restrictions."""
    res = QFile(":/qtwebchannel/qwebchannel.js")
    if res.exists() and res.open(QIODevice.OpenModeFlag.ReadOnly):
        try:
            return bytes(res.readAll()).decode("utf-8")
        finally:
            res.close()
    raise RuntimeError("Qt resource :/qtwebchannel/qwebchannel.js could not be loaded.")


def inject_webchannel(html: str) -> str:
    tag = '<script src="qrc:///qtwebchannel/qwebchannel.js"></script>'
    inline = f"<script>\n{qwebchannel_script()}\n</script>"
    if tag in html:
        return html.replace(tag, inline, 1)
    return html.replace("</head>", f"{inline}\n</head>", 1)
