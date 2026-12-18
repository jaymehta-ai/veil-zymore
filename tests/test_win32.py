import ctypes
import sys

from PySide6.QtWidgets import QApplication

from veil.ui.bar import FloatingBar
from veil.ui.overlay import StealthOverlay
from veil.win32.input import INPUT, Win32Input, _get_os_app_index
from veil.win32.screen import ScreenCapture
from veil.win32.stealth import is_capture_excluded, set_capture_excluded
from veil.win32.uia import WindowsUIA


def test_win32_input_struct_size_64bit():
    if ctypes.sizeof(ctypes.c_void_p) == 8:
        assert ctypes.sizeof(INPUT) == 40


def test_shortcut_validation():
    inp = Win32Input()
    try:
        inp.press_shortcut("")
        assert False, "Expected ValueError on empty shortcut"
    except ValueError:
        pass
    try:
        inp.press_shortcut("ctrl+nonexistentkey123")
        assert False, "Expected ValueError on invalid key"
    except ValueError:
        pass


def test_screen_capture_and_norm_mapping():
    fast_shot = ScreenCapture().capture(max_edge=960, jpeg_quality=65)
    assert fast_shot.width > 0
    assert fast_shot.height > 0
    assert len(fast_shot.jpeg_bytes) > 100
    assert fast_shot.png_bytes == b""

    shot = ScreenCapture().capture(max_edge=800, include_png=True)
    assert len(shot.png_bytes) > 100
    px, py = shot.norm_to_screen(500, 500)
    assert shot.left <= px <= shot.left + shot.width
    assert shot.top <= py <= shot.top + shot.height

    zoomed = shot.crop_normalized(500, 500, 500, 500)
    zx, zy = zoomed.norm_to_screen(500, 500)
    assert shot.left + shot.width // 2 <= zx <= shot.left + shot.width
    assert shot.top + shot.height // 2 <= zy <= shot.top + shot.height


def test_uia_foreground_runs_safely():
    title, controls = WindowsUIA().list_controls(max_controls=10, timeout_sec=0.3)
    assert isinstance(title, str)
    assert isinstance(controls, list)


def test_list_displays_and_open_windows():
    displays = ScreenCapture.list_displays()
    assert len(displays) >= 1
    assert displays[0].width > 0
    windows = WindowsUIA().list_open_windows()
    assert isinstance(windows, list)


def test_stealth_wda_excludefromcapture_on_qt_windows():
    app = QApplication.instance() or QApplication(sys.argv)
    bar = FloatingBar(stealth_enabled=True, tts_enabled=True)
    bar.show()
    app.processEvents()

    hwnd = int(bar.winId())
    assert hwnd != 0
    assert set_capture_excluded(hwnd, True) is True
    assert is_capture_excluded(hwnd) is True

    assert set_capture_excluded(hwnd, False) is True
    assert is_capture_excluded(hwnd) is False
    bar.close()

    overlay = StealthOverlay(stealth_enabled=True)
    overlay.show_highlight(100, 100, 80, 40, "Test", duration_ms=200)
    app.processEvents()
    ohwnd = int(overlay.winId())
    assert is_capture_excluded(ohwnd) is True
    overlay.clear_all()
    overlay.close()


def test_chrome_resolution_never_requires_terminal():
    inp = Win32Input()
    idx = _get_os_app_index()
    assert len(idx) > 0
    chrome_path = inp._resolve_windows_app("chrome.exe")
    edge_path = inp._resolve_windows_app("msedge.exe")
    # On Windows at least Edge or Chrome is installed via App Paths / OS Registry
    assert chrome_path is not None or edge_path is not None
