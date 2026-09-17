from __future__ import annotations

from collections.abc import Callable
from typing import Protocol


class ApplicationRuntime(Protocol):
    def call_soon(self, callback: Callable[[], object]) -> None: ...

    def schedule_repeating(
        self, interval_seconds: int, callback: Callable[[], object]
    ) -> object: ...

    def cancel(self, handle: object) -> None: ...

    def quit(self) -> None: ...


class DirectRuntime:
    """Non-GUI fallback used by tests and headless consumers."""

    def call_soon(self, callback: Callable[[], object]) -> None:
        callback()

    def schedule_repeating(
        self, interval_seconds: int, callback: Callable[[], object]
    ) -> object:
        return None

    def cancel(self, handle: object) -> None:
        return None

    def quit(self) -> None:
        return None
