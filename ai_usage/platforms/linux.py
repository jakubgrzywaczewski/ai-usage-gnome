from __future__ import annotations

import logging
from collections.abc import Callable

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk

logger = logging.getLogger(__name__)


class GLibRuntime:
    def call_soon(self, callback: Callable[[], object]) -> None:
        GLib.idle_add(callback)

    def schedule_repeating(
        self, interval_seconds: int, callback: Callable[[], object]
    ) -> object:
        return GLib.timeout_add_seconds(interval_seconds, callback)

    def cancel(self, handle: object) -> None:
        if handle:
            GLib.source_remove(handle)

    def quit(self) -> None:
        Gtk.main_quit()


class LibNotifySender:
    def __init__(self) -> None:
        self._notify = None
        try:
            gi.require_version("Notify", "0.7")
            from gi.repository import Notify

            if Notify.init("AI Usage"):
                self._notify = Notify
        except Exception as error:
            logger.warning("Could not initialize libnotify: %s", error)

    @property
    def available(self) -> bool:
        return self._notify is not None

    def __call__(self, title: str, body: str) -> None:
        if self._notify is not None:
            self._notify.Notification.new(title, body, "dialog-information").show()
