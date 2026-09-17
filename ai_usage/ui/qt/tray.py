from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from ai_usage.domain.localization import L10nKey
from ai_usage.domain.models import ProviderID, UsageMetricKind
from ai_usage.ui.qt.common import app_icon, metrics_for, used_percentage

if TYPE_CHECKING:
    from ai_usage.app import AppEnvironment


class WindowsTray:
    def __init__(self, env: AppEnvironment) -> None:
        self._env = env
        self._menu = QMenu()
        self._tray = QSystemTrayIcon(app_icon())
        self._tray.setContextMenu(self._menu)
        self._tray.activated.connect(self._on_activated)
        self.update()
        self._tray.show()

    @property
    def available(self) -> bool:
        return QSystemTrayIcon.isSystemTrayAvailable()

    def update(self) -> None:
        self._build_menu()
        self._tray.setToolTip(self._tooltip())

    def notify(self, title: str, body: str) -> None:
        self._env.runtime.call_soon(
            lambda: self._tray.showMessage(
                title, body, QSystemTrayIcon.MessageIcon.Information, 10_000
            )
        )

    def _tooltip(self) -> str:
        parts = ["AI Usage"]
        names = {
            ProviderID.CODEX: "Codex",
            ProviderID.CLAUDE: "Claude",
            ProviderID.COPILOT: "Copilot",
        }
        for item in self._env.visible_menu_bar_items:
            used = used_percentage(item.remaining_fraction)
            parts.append(f"{names[item.provider]}: {'—' if used is None else f'{used}%'}")
        return "\n".join(parts)

    def _build_menu(self) -> None:
        self._menu.clear()
        loc = self._env.localizer
        prefs = self._env.settings.preferences

        for provider in sorted(prefs.visible_providers, key=lambda item: item.value):
            snapshot = self._env.snapshots.get(provider)
            for kind in metrics_for(provider, prefs.show_codex_spark_usage):
                if kind == UsageMetricKind.CODEX_CREDITS:
                    continue
                metric = snapshot.metric(kind) if snapshot else None
                used = used_percentage(metric.remaining_fraction if metric else None)
                value = "—" if used is None else f"{used}%"
                action = QAction(f"{loc.notification_metric_name(kind)}   {value}", self._menu)
                action.setEnabled(False)
                self._menu.addAction(action)

        if self._menu.actions():
            self._menu.addSeparator()

        open_action = self._menu.addAction(loc.text(L10nKey.USAGE_PANEL_TITLE))
        open_action.triggered.connect(self._env.show_panel)
        refresh_action = self._menu.addAction(loc.text(L10nKey.MENU_ACTION_REFRESH))
        refresh_action.triggered.connect(self._env.trigger_refresh)
        settings_action = self._menu.addAction(loc.text(L10nKey.MENU_ACTION_SETTINGS))
        settings_action.triggered.connect(self._env.show_settings)
        self._menu.addSeparator()
        quit_action = self._menu.addAction(loc.text(L10nKey.QUIT_APP))
        quit_action.triggered.connect(self._env.quit_app)

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in {
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
            QSystemTrayIcon.ActivationReason.MiddleClick,
        }:
            self._env.show_panel()
