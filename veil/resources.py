"""Bundle-safe resource & icon path resolution for both dev and PyInstaller frozen builds."""

from __future__ import annotations

import sys
from pathlib import Path


def resource_roots() -> list[Path]:
    """Return candidate directories where bundled assets/markdown files may live."""
    roots: list[Path] = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        roots.append(Path(meipass))
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        roots.append(exe_dir)
        roots.append(exe_dir / "_internal")
    # Repo root (d:\proj\Antigravity\veil) and package dir
    pkg_dir = Path(__file__).resolve().parent
    roots.append(pkg_dir.parent)
    roots.append(pkg_dir)
    # Deduplicate preserving order
    seen: set[Path] = set()
    unique: list[Path] = []
    for r in roots:
        if r not in seen:
            seen.add(r)
            unique.append(r)
    return unique


def find_resource(relative_path: str) -> Path | None:
    """Locate a bundled asset (markdown, ONNX, icon/logo) across dev and frozen roots."""
    for root in resource_roots():
        cand = root / relative_path
        if cand.exists():
            return cand
    return None


def find_brand_icon() -> Path | None:
    """Locate a user-provided custom logo/icon inside veil/assets or root if packaged."""
    for rel in ("veil/assets/veil.ico", "veil/assets/logo.png", "assets/veil.ico", "assets/logo.png", "veil.ico", "logo.png"):
        found = find_resource(rel)
        if found is not None:
            return found
    return None
