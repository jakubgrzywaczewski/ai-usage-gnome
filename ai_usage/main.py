"""Platform-selecting entry point for AI Usage."""

from __future__ import annotations

import signal
import sys


def _run_linux() -> int:
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import GLib, Gtk

    from ai_usage.app import AppEnvironment
    from ai_usage.platforms.linux import GLibRuntime, LibNotifySender
    from ai_usage.tray import TrayIcon
    from ai_usage.ui.panel_window import PanelWindow
    from ai_usage.ui.settings_window import SettingsWindow

    GLib.set_application_name("AI Usage")
    GLib.set_prgname("ai-usage")

    signal.signal(signal.SIGINT, signal.SIG_DFL)

    env = AppEnvironment(runtime=GLibRuntime())
    notification_sender = LibNotifySender()
    if notification_sender.available:
        env.notification_service.set_sender(notification_sender)

    panel = PanelWindow(env)
    settings = SettingsWindow(env)
    tray = TrayIcon(env)
    env.attach_ui(tray, panel, settings)
    env.start()

    Gtk.main()
    return 0


def main() -> int:
    if sys.platform == "win32":
        from ai_usage.ui.qt.application import run

        return run()
    return _run_linux()


if __name__ == "__main__":
    raise SystemExit(main())
