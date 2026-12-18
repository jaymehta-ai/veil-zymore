"""Windows native integration: stealth capture exclusion, input injection, UIA, screen capture."""

from .input import Win32Input
from .screen import ScreenCapture
from .stealth import is_capture_excluded, set_capture_excluded
from .uia import UIAControl, WindowsUIA

__all__ = [
    "ScreenCapture",
    "UIAControl",
    "Win32Input",
    "WindowsUIA",
    "is_capture_excluded",
    "set_capture_excluded",
]
