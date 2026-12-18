"""Win32 SetWindowDisplayAffinity wrapper for hiding Veil from screen shares & recordings."""

from __future__ import annotations

import ctypes
from ctypes import wintypes

WDA_NONE = 0x00000000
WDA_MONITOR = 0x00000001
WDA_EXCLUDEFROMCAPTURE = 0x00000011


def _user32():
    if hasattr(ctypes, "windll"):
        return ctypes.windll.user32
    return None


def set_capture_excluded(hwnd: int, excluded: bool = True) -> bool:
    """Exclude a top-level window from Discord, Meet, Zoom, Teams, and OBS display capture.

    Uses Windows 10 (2004+) / Windows 11 WDA_EXCLUDEFROMCAPTURE (0x11).
    Returns True if Windows accepted and confirmed the display affinity.
    """
    if not hwnd:
        return False
    user32 = _user32()
    if user32 is None:
        return False
    affinity = WDA_EXCLUDEFROMCAPTURE if excluded else WDA_NONE
    ok = bool(user32.SetWindowDisplayAffinity(wintypes.HWND(hwnd), wintypes.DWORD(affinity)))
    if not ok:
        return False
    return is_capture_excluded(hwnd) if excluded else not is_capture_excluded(hwnd)


def is_capture_excluded(hwnd: int) -> bool:
    """Return True if the window currently has WDA_EXCLUDEFROMCAPTURE set."""
    if not hwnd:
        return False
    user32 = _user32()
    if user32 is None:
        return False
    current = wintypes.DWORD(0)
    ok = bool(user32.GetWindowDisplayAffinity(wintypes.HWND(hwnd), ctypes.byref(current)))
    return ok and current.value == WDA_EXCLUDEFROMCAPTURE
