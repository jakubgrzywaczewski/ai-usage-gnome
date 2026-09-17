from __future__ import annotations

import ctypes
import sys

from PySide6.QtWidgets import QApplication, QMessageBox, QSystemTrayIcon

from ai_usage.app import AppEnvironment
from ai_usage.platforms.windows import QtRuntime
from ai_usage.ui.qt.common import app_icon
from ai_usage.ui.qt.panel import PanelWindow
from ai_usage.ui.qt.settings import SettingsWindow
from ai_usage.ui.qt.tray import WindowsTray


def _set_windows_app_id() -> None:
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "com.jakubgrzywaczewski.ai-usage"
        )
    except (AttributeError, OSError):
        pass


def run() -> int:
    _set_windows_app_id()
    app = QApplication(sys.argv)
    app.setApplicationName("AI Usage")
    app.setOrganizationName("Jakub Grzywaczewski")
    app.setWindowIcon(app_icon())
    app.setQuitOnLastWindowClosed(False)

    if not QSystemTrayIcon.isSystemTrayAvailable():
        QMessageBox.critical(
            None,
            "AI Usage",
            "Windows notification area is not available.",
        )
        return 1

    runtime = QtRuntime()
    env = AppEnvironment(runtime=runtime)
    panel = PanelWindow(env)
    settings = SettingsWindow(env)
    tray = WindowsTray(env)
    env.attach_ui(tray, panel, settings)
    env.notification_service.set_sender(tray.notify)
    env.start()

    return app.exec()
