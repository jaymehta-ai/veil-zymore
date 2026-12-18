"""In-process Windows UI Automation (cached COM + Invoke/Toggle patterns) inspector."""

from __future__ import annotations

import ctypes
import os
import sys
import threading
import time
from dataclasses import dataclass

from .dpi import ensure_dpi_aware

# UIA ControlType IDs
UIA_BUTTON = 50000
UIA_CHECKBOX = 50002
UIA_COMBOBOX = 50003
UIA_EDIT = 50004
UIA_HYPERLINK = 50005
UIA_LISTITEM = 50007
UIA_MENUITEM = 50011
UIA_RADIOBUTTON = 50013
UIA_SLIDER = 50015
UIA_SPINNER = 50016
UIA_TABITEM = 50019
UIA_TREEITEM = 50024
UIA_SPLITBUTTON = 50031

ROLE_NAMES: dict[int, str] = {
    UIA_BUTTON: "button",
    UIA_CHECKBOX: "checkbox",
    UIA_COMBOBOX: "combobox",
    UIA_EDIT: "input",
    UIA_HYPERLINK: "link",
    UIA_MENUITEM: "menuitem",
    UIA_RADIOBUTTON: "radio",
    UIA_SLIDER: "slider",
    UIA_SPINNER: "spinner",
    UIA_TABITEM: "tab",
    UIA_LISTITEM: "listitem",
    UIA_TREEITEM: "treeitem",
    UIA_SPLITBUTTON: "splitbutton",
}

# UIA Property IDs & Pattern IDs
UIA_BOUNDING_RECT_PROP = 30001
UIA_CONTROL_TYPE_PROP = 30003
UIA_NAME_PROP = 30005
UIA_IS_ENABLED_PROP = 30010
UIA_IS_PASSWORD_PROP = 30019
UIA_IS_OFFSCREEN_PROP = 30022

UIA_INVOKE_PATTERN = 10000
UIA_SELECTION_ITEM_PATTERN = 10010
UIA_TOGGLE_PATTERN = 10015


@dataclass(frozen=True)
class WindowInfo:
    hwnd: int
    title: str
    left: int
    top: int
    width: int
    height: int


@dataclass(frozen=True)
class UIAControl:
    index: int
    name: str
    role: str
    x: int
    y: int
    width: int
    height: int
    hwnd: int = 0

    @property
    def center(self) -> tuple[int, int]:
        return (self.x + self.width // 2, self.y + self.height // 2)


class WindowsUIA:
    """Fast in-process UI Automation tree reader with per-thread COM caching & pattern invocation."""

    _tls = threading.local()

    def __init__(self, self_pid: int | None = None) -> None:
        self._self_pid = self_pid or os.getpid()
        ensure_dpi_aware()

    @classmethod
    def _get_uia(cls):
        cached = getattr(cls._tls, "uia_ctx", None)
        if cached is not None:
            return cached
        import comtypes
        import comtypes.client

        if getattr(sys, "frozen", False):
            try:
                from ..config import default_config_dir

                gen_dir = default_config_dir() / "comtypes_gen"
                gen_dir.mkdir(parents=True, exist_ok=True)
                comtypes.client.gen_dir = str(gen_dir)
                import comtypes.gen

                if str(gen_dir) not in comtypes.gen.__path__:
                    comtypes.gen.__path__.insert(0, str(gen_dir))
            except Exception:
                pass

        try:
            comtypes.CoInitializeEx(comtypes.COINIT_APARTMENTTHREADED)
        except OSError:
            # RPC_E_CHANGED_MODE if caller thread already initialized MTA — still usable
            pass
        uia_mod = comtypes.client.GetModule("UIAutomationCore.dll")
        uia = comtypes.client.CreateObject(
            "{FF48DBA4-60EF-4201-AA87-54103EEF594E}",
            interface=uia_mod.IUIAutomation,
        )
        walker = uia.ControlViewWalker
        cache_req = None
        try:
            cache_req = uia.CreateCacheRequest()
            for pid in (
                UIA_NAME_PROP,
                UIA_CONTROL_TYPE_PROP,
                UIA_BOUNDING_RECT_PROP,
                UIA_IS_ENABLED_PROP,
                UIA_IS_PASSWORD_PROP,
                UIA_IS_OFFSCREEN_PROP,
            ):
                cache_req.AddProperty(pid)
        except Exception:
            cache_req = None
        ctx = (uia_mod, uia, walker, cache_req)
        cls._tls.uia_ctx = ctx
        return ctx

    def foreground_info(self) -> tuple[int, str]:
        user32 = getattr(ctypes, "windll", None)
        if user32 is None:
            return 0, ""
        hwnd = int(user32.user32.GetForegroundWindow())
        if not hwnd:
            return 0, ""
        length = user32.user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(max(1, length + 1))
        user32.user32.GetWindowTextW(hwnd, buf, len(buf))
        return hwnd, buf.value

    def window_title(self, hwnd: int) -> str:
        user32 = getattr(ctypes, "windll", None)
        if user32 is None or not hwnd:
            return ""
        length = user32.user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(max(1, length + 1))
        user32.user32.GetWindowTextW(hwnd, buf, len(buf))
        return buf.value

    def _window_pid(self, hwnd: int) -> int:
        user32 = getattr(ctypes, "windll", None)
        if user32 is None or not hwnd:
            return 0
        pid = ctypes.c_ulong(0)
        user32.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return int(pid.value)

    def resolve_target_window(
        self,
        preferred_hwnd: int = 0,
        monitor_rect: tuple[int, int, int, int] | None = None,
    ) -> tuple[int, str]:
        """Choose the active non-Veil window (preferring monitor_rect if specified)."""
        fg_hwnd, fg_title = self.foreground_info()
        if fg_hwnd and self._window_pid(fg_hwnd) != self._self_pid:
            if monitor_rect is None:
                return fg_hwnd, fg_title
            # Check if foreground window overlaps target monitor
            for win in self.list_open_windows(max_windows=25):
                if win.hwnd == fg_hwnd and self._overlaps_monitor(win, monitor_rect):
                    return fg_hwnd, fg_title

        windows = self.list_open_windows(max_windows=25)
        if preferred_hwnd:
            for win in windows:
                if win.hwnd == preferred_hwnd and (monitor_rect is None or self._overlaps_monitor(win, monitor_rect)):
                    return win.hwnd, win.title
        if monitor_rect is not None:
            for win in windows:
                if self._overlaps_monitor(win, monitor_rect):
                    return win.hwnd, win.title
        if fg_hwnd and self._window_pid(fg_hwnd) != self._self_pid:
            return fg_hwnd, fg_title
        if windows:
            return windows[0].hwnd, windows[0].title
        return 0, ""

    @staticmethod
    def _overlaps_monitor(win: WindowInfo, monitor_rect: tuple[int, int, int, int]) -> bool:
        mx, my, mw, mh = monitor_rect
        cx = win.left + win.width // 2
        cy = win.top + win.height // 2
        return mx <= cx < mx + mw and my <= cy < my + mh

    def list_open_windows(self, max_windows: int = 30) -> list[WindowInfo]:
        """List visible top-level windows in Z-order (excluding Veil's own process)."""
        windll = getattr(ctypes, "windll", None)
        if windll is None:
            return []
        ensure_dpi_aware()
        u32 = windll.user32
        windows: list[WindowInfo] = []

        class RECT(ctypes.Structure):
            _fields_ = [
                ("left", ctypes.c_long),
                ("top", ctypes.c_long),
                ("right", ctypes.c_long),
                ("bottom", ctypes.c_long),
            ]

        enum_proc_type = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

        def _cb(hwnd_val, _lparam):
            if len(windows) >= max_windows:
                return False
            if not u32.IsWindowVisible(hwnd_val) or u32.IsIconic(hwnd_val):
                return True
            pid = ctypes.c_ulong(0)
            u32.GetWindowThreadProcessId(hwnd_val, ctypes.byref(pid))
            if int(pid.value) == self._self_pid:
                return True
            length = u32.GetWindowTextLengthW(hwnd_val)
            if length <= 0:
                return True
            buf = ctypes.create_unicode_buffer(length + 1)
            u32.GetWindowTextW(hwnd_val, buf, len(buf))
            title = buf.value.strip()
            if not title or title in {"Program Manager", "Windows Input Experience"}:
                return True
            rect = RECT()
            if not u32.GetWindowRect(hwnd_val, ctypes.byref(rect)):
                return True
            w = int(rect.right - rect.left)
            h = int(rect.bottom - rect.top)
            if w < 80 or h < 60:
                return True
            windows.append(
                WindowInfo(
                    hwnd=int(hwnd_val),
                    title=title,
                    left=int(rect.left),
                    top=int(rect.top),
                    width=w,
                    height=h,
                )
            )
            return True

        u32.EnumWindows(enum_proc_type(_cb), 0)
        return windows

    def list_controls(
        self,
        max_controls: int = 80,
        timeout_sec: float = 0.6,
        include_inputs: bool = True,
        preferred_hwnd: int = 0,
        monitor_rect: tuple[int, int, int, int] | None = None,
    ) -> tuple[str, list[UIAControl]]:
        """Inspect interactive controls in the active/target window using cached COM traversal."""
        hwnd, title = self.resolve_target_window(preferred_hwnd=preferred_hwnd, monitor_rect=monitor_rect)
        if not hwnd:
            return "", []

        try:
            _, uia, walker, cache_req = self._get_uia()
        except Exception:
            return title, []

        try:
            root = uia.ElementFromHandleBuildCache(hwnd, cache_req) if cache_req is not None else uia.ElementFromHandle(hwnd)
            if not root:
                return title, []

            controls: list[UIAControl] = []
            seen_rects: set[tuple[int, int, int, int, str]] = set()
            deadline = time.monotonic() + timeout_sec

            stack = [root]
            while stack and len(controls) < max_controls and time.monotonic() < deadline:
                el = stack.pop()
                try:
                    use_cache = cache_req is not None
                    is_pw = el.CachedIsPassword if use_cache else el.CurrentIsPassword
                    if int(is_pw):
                        continue
                    is_off = el.CachedIsOffscreen if use_cache else el.CurrentIsOffscreen
                    if int(is_off):
                        continue
                    is_en = el.CachedIsEnabled if use_cache else el.CurrentIsEnabled
                    if not int(is_en):
                        continue

                    ctype = int(el.CachedControlType if use_cache else el.CurrentControlType)
                    role = ROLE_NAMES.get(ctype)
                    if role and (include_inputs or role != "input"):
                        rect = el.CachedBoundingRectangle if use_cache else el.CurrentBoundingRectangle
                        w = int(rect.right - rect.left)
                        h = int(rect.bottom - rect.top)
                        if w >= 4 and h >= 4:
                            raw_name = el.CachedName if use_cache else el.CurrentName
                            name = (raw_name or "").strip()
                            if name and len(name) <= 100:
                                key = (int(rect.left), int(rect.top), w, h, name)
                                if key not in seen_rects:
                                    seen_rects.add(key)
                                    controls.append(
                                        UIAControl(
                                            index=len(controls) + 1,
                                            name=name,
                                            role=role,
                                            x=int(rect.left),
                                            y=int(rect.top),
                                            width=w,
                                            height=h,
                                            hwnd=hwnd,
                                        )
                                    )

                    if cache_req is not None:
                        child = walker.GetFirstChildElementBuildCache(el, cache_req)
                    else:
                        child = walker.GetFirstChildElement(el)
                    children: list = []
                    while child and len(children) < 64:
                        children.append(child)
                        if cache_req is not None:
                            child = walker.GetNextSiblingElementBuildCache(child, cache_req)
                        else:
                            child = walker.GetNextSiblingElement(child)
                    for c in reversed(children):
                        stack.append(c)
                except Exception:
                    continue

            return title, controls
        except Exception:
            return title, []

    def invoke_control(self, query: str, preferred_hwnd: int = 0) -> tuple[bool, str]:
        """Try invoking a named control via UIA Invoke/Toggle/SelectionItem pattern (zero mouse hijack)."""
        q = query.strip().lower()
        if not q:
            return False, ""
        hwnd, _ = self.resolve_target_window(preferred_hwnd=preferred_hwnd)
        if not hwnd:
            return False, ""
        try:
            uia_mod, uia, walker, cache_req = self._get_uia()
            root = uia.ElementFromHandle(hwnd)
            if not root:
                return False, ""
            deadline = time.monotonic() + 0.35
            stack = [root]
            partial_match = None
            while stack and time.monotonic() < deadline:
                el = stack.pop()
                try:
                    if int(el.CurrentIsPassword) or int(el.CurrentIsOffscreen) or not int(el.CurrentIsEnabled):
                        continue
                    ctype = int(el.CurrentControlType)
                    if ctype in ROLE_NAMES:
                        name = (el.CurrentName or "").strip()
                        low = name.lower()
                        if low == q:
                            if self._try_invoke_element(el, uia_mod):
                                return True, f"Activated {name}."
                            return False, ""
                        if partial_match is None and q in low:
                            partial_match = (el, name)
                    child = walker.GetFirstChildElement(el)
                    children = []
                    while child and len(children) < 64:
                        children.append(child)
                        child = walker.GetNextSiblingElement(child)
                    for c in reversed(children):
                        stack.append(c)
                except Exception:
                    continue
            if partial_match is not None:
                el, name = partial_match
                if self._try_invoke_element(el, uia_mod):
                    return True, f"Activated {name}."
        except Exception:
            pass
        return False, ""

    @staticmethod
    def _try_invoke_element(el, uia_mod) -> bool:
        try:
            pat = el.GetCurrentPattern(UIA_INVOKE_PATTERN)
            if pat:
                pat.QueryInterface(uia_mod.IUIAutomationInvokePattern).Invoke()
                return True
        except Exception:
            pass
        try:
            pat = el.GetCurrentPattern(UIA_TOGGLE_PATTERN)
            if pat:
                pat.QueryInterface(uia_mod.IUIAutomationTogglePattern).Toggle()
                return True
        except Exception:
            pass
        try:
            pat = el.GetCurrentPattern(UIA_SELECTION_ITEM_PATTERN)
            if pat:
                pat.QueryInterface(uia_mod.IUIAutomationSelectionItemPattern).Select()
                return True
        except Exception:
            pass
        return False

    def find_control(
        self,
        query: str,
        controls: list[UIAControl] | None = None,
        preferred_hwnd: int = 0,
    ) -> UIAControl | None:
        q = query.strip().lower()
        if not q:
            return None
        if controls is None:
            _, controls = self.list_controls(preferred_hwnd=preferred_hwnd)
        for c in controls:
            if c.name.lower() == q:
                return c
        for c in controls:
            if q in c.name.lower():
                return c
        return None
