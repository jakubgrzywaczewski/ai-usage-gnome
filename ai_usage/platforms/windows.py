from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import QApplication


class QtRuntime(QObject):
    _call_requested = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self._call_requested.connect(self._invoke)

    @staticmethod
    def _invoke(callback: Callable[[], object]) -> None:
        callback()

    def call_soon(self, callback: Callable[[], object]) -> None:
        self._call_requested.emit(callback)

    def schedule_repeating(
        self, interval_seconds: int, callback: Callable[[], object]
    ) -> object:
        timer = QTimer(self)
        timer.setInterval(interval_seconds * 1000)
        timer.timeout.connect(callback)
        timer.start()
        return timer

    def cancel(self, handle: object) -> None:
        if isinstance(handle, QTimer):
            handle.stop()
            handle.deleteLater()

    def quit(self) -> None:
        QApplication.quit()
