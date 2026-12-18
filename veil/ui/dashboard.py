"""Stealth-protected Dark-Glass Activity & Direct Chat Dashboard window for Veil."""

from __future__ import annotations

import json
from dataclasses import asdict

from PySide6.QtCore import QObject, Qt, Signal, Slot
from PySide6.QtGui import QColor, QGuiApplication
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QVBoxLayout, QWidget

from ..history import ActivityStore
from ..win32.stealth import set_capture_excluded
from .dashboard_html import DASHBOARD_HTML
from .web import inject_webchannel


class _DashboardBridge(QObject):
    ready = Signal()
    refresh_req = Signal()
    clear_req = Signal()
    delete_entry_req = Signal(str)
    send_msg_req = Signal(str)
    new_chat_req = Signal()
    close_req = Signal()
    dragged = Signal(int, int)

    @Slot()
    def on_ready(self) -> None:
        self.ready.emit()

    @Slot()
    def on_refresh(self) -> None:
        self.refresh_req.emit()

    @Slot()
    def on_clear(self) -> None:
        self.clear_req.emit()

    @Slot(str)
    def on_delete_entry(self, entry_id: str) -> None:
        self.delete_entry_req.emit(entry_id)

    @Slot(str)
    def on_send_message(self, text: str) -> None:
        self.send_msg_req.emit(text)

    @Slot()
    def on_new_chat(self) -> None:
        self.new_chat_req.emit()

    @Slot()
    def on_close(self) -> None:
        self.close_req.emit()

    @Slot(int, int)
    def on_drag(self, dx: int, dy: int) -> None:
        self.dragged.emit(dx, dy)


class DashboardDialog(QWidget):
    """Displays conversation history, screenshots, deletion controls, and direct chat input."""

    send_message = Signal(str)
    new_chat_requested = Signal()

    def __init__(
        self,
        store: ActivityStore,
        stealth_enabled: bool = True,
        agent_name: str = "Veil",
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._store = store
        self._stealth = stealth_enabled
        self._agent_name = (agent_name or "").strip() or "Veil"
        self._page_ready = False
        self._busy = False

        self.setWindowTitle("Veil Chat & Activity Dashboard")
        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.resize(840, 640)
        screen = QGuiApplication.primaryScreen()
        if screen:
            area = screen.availableGeometry()
            self.move(area.x() + (area.width() - self.width()) // 2, area.y() + max(24, (area.height() - self.height()) // 2))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.view = QWebEngineView(self)
        self.view.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.view.setStyleSheet("background: transparent;")
        self.view.page().setBackgroundColor(QColor(0, 0, 0, 0))
        self.view.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)

        self._bridge = _DashboardBridge(self)
        self._channel = QWebChannel(self.view.page())
        self._channel.registerObject("dashBridge", self._bridge)
        self.view.page().setWebChannel(self._channel)

        self._bridge.ready.connect(self._on_ready)
        self._bridge.refresh_req.connect(self.refresh)
        self._bridge.clear_req.connect(self._clear)
        self._bridge.delete_entry_req.connect(self._delete_entry)
        self._bridge.send_msg_req.connect(self.send_message.emit)
        self._bridge.new_chat_req.connect(self._on_new_chat)
        self._bridge.close_req.connect(self.hide)
        self._bridge.dragged.connect(lambda dx, dy: self.move(self.x() + dx, self.y() + dy))

        self.view.setHtml(inject_webchannel(DASHBOARD_HTML))
        layout.addWidget(self.view)

    def _on_ready(self) -> None:
        self._page_ready = True
        self.set_agent_name(self._agent_name)
        self.set_busy(self._busy)
        self.refresh()

    def set_agent_name(self, name: str) -> None:
        self._agent_name = (name or "").strip() or "Veil"
        if self._page_ready:
            self.view.page().runJavaScript(f"setAgentName({json.dumps(self._agent_name)})")

    def set_busy(self, busy: bool, status_text: str = "Thinking…") -> None:
        self._busy = busy
        if self._page_ready:
            self.view.page().runJavaScript(f"setBusy({json.dumps(busy)}, {json.dumps(status_text)})")

    def set_stealth(self, enabled: bool) -> None:
        self._stealth = enabled
        if self.isVisible():
            set_capture_excluded(int(self.winId()), enabled)

    def refresh(self) -> None:
        if not self._page_ready:
            return
        # Pass chronological oldest -> newest for natural chat window flow
        entries = [asdict(e) for e in reversed(self._store.list_entries())]
        self.view.page().runJavaScript(f"render({json.dumps(entries)})")

    def _delete_entry(self, entry_id: str) -> None:
        if self._store.delete_entry(entry_id):
            self.refresh()

    def _clear(self) -> None:
        self._store.clear()
        self.new_chat_requested.emit()
        self.refresh()

    def _on_new_chat(self) -> None:
        self.new_chat_requested.emit()
        if self._page_ready:
            self.view.page().runJavaScript("focusComposer()")

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        set_capture_excluded(int(self.winId()), self._stealth)
        self.refresh()
