from __future__ import annotations

import copy
import threading
import webbrowser
from collections.abc import Callable
from typing import TYPE_CHECKING

from PySide6.QtGui import QCloseEvent, QGuiApplication
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ai_usage import __version__
from ai_usage.domain.localization import L10nKey
from ai_usage.domain.models import (
    AppLanguage,
    ClaudeMenuBarMetric,
    CodexMenuBarMetric,
    DisplayPreferences,
    ProviderID,
)
from ai_usage.providers.copilot_provider import CopilotDeviceFlow
from ai_usage.ui.qt.common import app_icon

if TYPE_CHECKING:
    from ai_usage.app import AppEnvironment


class SettingsWindow(QDialog):
    def __init__(self, env: AppEnvironment) -> None:
        super().__init__()
        self._env = env
        self._status_label = QLabel()
        self.setWindowTitle("AI Usage — Settings")
        self.setWindowIcon(app_icon())
        self.resize(760, 620)
        self._root = QVBoxLayout(self)
        self._tabs = QTabWidget()
        self._root.addWidget(self._tabs)
        self._build_tabs()

    def closeEvent(self, event: QCloseEvent) -> None:
        event.ignore()
        self.hide()

    def is_visible(self) -> bool:
        return self.isVisible()

    def show_settings(self) -> None:
        self._build_tabs()
        self.show()
        self.raise_()
        self.activateWindow()

    def _build_tabs(self) -> None:
        self._tabs.clear()
        loc = self._env.localizer
        self._tabs.addTab(self._accounts_tab(), loc.text(L10nKey.SETTINGS_TAB_ACCOUNTS))
        self._tabs.addTab(self._appearance_tab(), loc.text(L10nKey.SETTINGS_TAB_DISPLAY))
        self._tabs.addTab(
            self._notifications_tab(), loc.text(L10nKey.SETTINGS_TAB_NOTIFICATIONS)
        )
        self._tabs.addTab(self._logs_tab(), loc.text(L10nKey.SETTINGS_TAB_LOGS))
        self._tabs.addTab(self._about_tab(), loc.text(L10nKey.SETTINGS_TAB_ABOUT))

    @staticmethod
    def _scrollable(widget: QWidget) -> QScrollArea:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(widget)
        return scroll

    def _accounts_tab(self) -> QWidget:
        loc = self._env.localizer
        content = QWidget()
        layout = QVBoxLayout(content)

        for provider in (ProviderID.CLAUDE, ProviderID.CODEX, ProviderID.COPILOT):
            group = QGroupBox(loc.provider_display_name(provider))
            group_layout = QVBoxLayout(group)
            signed_in = self._env.current_auth_state(provider).value != "signedOut"
            status = loc.text(L10nKey.CONNECTED if signed_in else L10nKey.SIGNED_OUT)
            status_label = QLabel(status)
            font = status_label.font()
            font.setBold(True)
            status_label.setFont(font)
            group_layout.addWidget(status_label)

            if provider == ProviderID.CLAUDE:
                key = L10nKey.CLAUDE_CLI_CONNECTED if signed_in else L10nKey.CLAUDE_SESSION_HELP
                help_label = QLabel(loc.text(key))
                help_label.setWordWrap(True)
                group_layout.addWidget(help_label)
                if not signed_in:
                    button = QPushButton(loc.text(L10nKey.REFRESH_NOW))
                    button.clicked.connect(self._env.trigger_refresh)
                    group_layout.addWidget(button)
            elif provider == ProviderID.CODEX:
                key = L10nKey.CODEX_CLI_CONNECTED if signed_in else L10nKey.CODEX_SESSION_HELP
                help_label = QLabel(loc.text(key))
                help_label.setWordWrap(True)
                group_layout.addWidget(help_label)
                if not signed_in:
                    button = QPushButton(loc.text(L10nKey.REFRESH_NOW))
                    button.clicked.connect(self._env.trigger_refresh)
                    group_layout.addWidget(button)
            else:
                help_label = QLabel(
                    loc.text(
                        L10nKey.COPILOT_CONNECTED_HELP
                        if signed_in
                        else L10nKey.COPILOT_PLAN_HELP
                    )
                )
                help_label.setWordWrap(True)
                group_layout.addWidget(help_label)
                button = QPushButton(
                    loc.text(
                        L10nKey.SIGN_OUT
                        if signed_in
                        else L10nKey.SIGN_IN_TO_GITHUB_COPILOT
                    )
                )
                if signed_in:
                    button.clicked.connect(self._copilot_sign_out)
                else:
                    button.clicked.connect(self._copilot_sign_in)
                group_layout.addWidget(button)
            layout.addWidget(group)

        self._status_label = QLabel()
        self._status_label.setWordWrap(True)
        layout.addWidget(self._status_label)
        layout.addStretch()
        return self._scrollable(content)

    def _appearance_tab(self) -> QWidget:
        loc = self._env.localizer
        prefs = self._env.settings.preferences
        content = QWidget()
        layout = QVBoxLayout(content)

        general = QGroupBox(loc.text(L10nKey.GENERAL_SECTION))
        form = QFormLayout(general)
        language = QComboBox()
        language.addItem("English (US)", AppLanguage.ENGLISH_US)
        language.addItem("Polski", AppLanguage.POLISH)
        language.setCurrentIndex(language.findData(prefs.language))
        language.currentIndexChanged.connect(
            lambda: self._set_language(language.currentData())
        )
        form.addRow(loc.text(L10nKey.LANGUAGE), language)

        refresh = QComboBox()
        for value in (1, 5, 10, 15):
            refresh.addItem(f"{value} min", value)
        refresh.setCurrentIndex(refresh.findData(prefs.refresh_interval_minutes))
        refresh.currentIndexChanged.connect(
            lambda: self._update_pref(
                lambda updated: setattr(
                    updated, "refresh_interval_minutes", refresh.currentData()
                )
            )
        )
        form.addRow(loc.text(L10nKey.REFRESH_INTERVAL), refresh)
        layout.addWidget(general)

        tray_group = QGroupBox(loc.text(L10nKey.MENU_BAR_SECTION))
        tray_layout = QVBoxLayout(tray_group)
        for provider in ProviderID:
            checkbox = QCheckBox(loc.provider_display_name(provider))
            checkbox.setChecked(provider in prefs.visible_providers)
            checkbox.toggled.connect(
                lambda checked, selected=provider: self._toggle_provider(
                    selected, checked, panel=False
                )
            )
            tray_layout.addWidget(checkbox)

        codex_metric = QComboBox()
        for metric in CodexMenuBarMetric:
            codex_metric.addItem(loc.codex_menu_bar_metric_label(metric), metric)
        codex_metric.setCurrentIndex(codex_metric.findData(prefs.codex_menu_bar_metric))
        codex_metric.currentIndexChanged.connect(
            lambda: self._update_pref(
                lambda updated: setattr(
                    updated, "codex_menu_bar_metric", codex_metric.currentData()
                )
            )
        )
        tray_layout.addWidget(QLabel(loc.text(L10nKey.CODEX_MENU_BAR_METRIC)))
        tray_layout.addWidget(codex_metric)

        claude_metric = QComboBox()
        for metric in ClaudeMenuBarMetric:
            claude_metric.addItem(loc.claude_menu_bar_metric_label(metric), metric)
        claude_metric.setCurrentIndex(claude_metric.findData(prefs.claude_menu_bar_metric))
        claude_metric.currentIndexChanged.connect(
            lambda: self._update_pref(
                lambda updated: setattr(
                    updated, "claude_menu_bar_metric", claude_metric.currentData()
                )
            )
        )
        tray_layout.addWidget(QLabel(loc.text(L10nKey.CLAUDE_MENU_BAR_METRIC)))
        tray_layout.addWidget(claude_metric)
        layout.addWidget(tray_group)

        panel_group = QGroupBox(loc.text(L10nKey.MAIN_PANEL_SECTION))
        panel_layout = QVBoxLayout(panel_group)
        for provider in ProviderID:
            checkbox = QCheckBox(loc.provider_display_name(provider))
            checkbox.setChecked(provider in prefs.visible_panel_providers)
            checkbox.toggled.connect(
                lambda checked, selected=provider: self._toggle_provider(
                    selected, checked, panel=True
                )
            )
            panel_layout.addWidget(checkbox)
        spark = QCheckBox(loc.text(L10nKey.SHOW_CODEX_SPARK_USAGE))
        spark.setChecked(prefs.show_codex_spark_usage)
        spark.toggled.connect(
            lambda checked: self._update_pref(
                lambda updated: setattr(updated, "show_codex_spark_usage", checked)
            )
        )
        panel_layout.addWidget(spark)
        layout.addWidget(panel_group)
        layout.addStretch()
        return self._scrollable(content)

    def _notifications_tab(self) -> QWidget:
        loc = self._env.localizer
        prefs = self._env.settings.preferences
        content = QWidget()
        layout = QVBoxLayout(content)
        options = (
            ("show_ahead_notifications", L10nKey.NOTIFICATIONS_AHEAD),
            ("show_behind_notifications", L10nKey.NOTIFICATIONS_BEHIND),
            ("show_codex_reset_notifications", L10nKey.NOTIFICATIONS_CODEX_RESET),
            ("show_claude_reset_notifications", L10nKey.NOTIFICATIONS_CLAUDE_RESET),
        )
        for attribute, key in options:
            checkbox = QCheckBox(loc.text(key))
            checkbox.setChecked(bool(getattr(prefs, attribute)))
            checkbox.toggled.connect(
                lambda checked, name=attribute: self._update_pref(
                    lambda updated: setattr(updated, name, checked)
                )
            )
            layout.addWidget(checkbox)
        layout.addStretch()
        return content

    def _logs_tab(self) -> QWidget:
        loc = self._env.localizer
        content = QWidget()
        layout = QVBoxLayout(content)
        text = QPlainTextEdit()
        text.setReadOnly(True)
        text.setPlainText(self._env.log_store.export_text or loc.text(L10nKey.NO_LOGS))
        layout.addWidget(text)
        buttons = QHBoxLayout()
        buttons.addStretch()
        copy_button = QPushButton(loc.text(L10nKey.COPY_LOGS))
        copy_button.clicked.connect(
            lambda: QGuiApplication.clipboard().setText(self._env.log_store.export_text)
        )
        buttons.addWidget(copy_button)
        clear_button = QPushButton(loc.text(L10nKey.CLEAR_LOGS))
        clear_button.clicked.connect(self._clear_logs)
        buttons.addWidget(clear_button)
        layout.addLayout(buttons)
        return content

    def _about_tab(self) -> QWidget:
        loc = self._env.localizer
        content = QWidget()
        layout = QVBoxLayout(content)
        title = QLabel(loc.text(L10nKey.MENU_BAR_APP_NAME))
        font = title.font()
        font.setPointSize(font.pointSize() + 4)
        font.setBold(True)
        title.setFont(font)
        layout.addWidget(title)
        layout.addWidget(QLabel(f"{loc.text(L10nKey.APP_VERSION)} {__version__}"))
        disclaimer = QLabel(loc.text(L10nKey.LOGO_DISCLAIMER))
        disclaimer.setWordWrap(True)
        layout.addWidget(disclaimer)
        layout.addStretch()
        return content

    def _update_pref(self, update: Callable[[DisplayPreferences], None]) -> None:
        prefs = copy.deepcopy(self._env.settings.preferences)
        update(prefs)
        self._env.settings.preferences = prefs

    def _set_language(self, language: AppLanguage) -> None:
        if language is None:
            return
        self._update_pref(lambda prefs: setattr(prefs, "language", language))
        self._build_tabs()

    def _toggle_provider(self, provider: ProviderID, checked: bool, panel: bool) -> None:
        def update(prefs: DisplayPreferences) -> None:
            visible = (
                set(prefs.visible_panel_providers) if panel else set(prefs.visible_providers)
            )
            if checked:
                visible.add(provider)
            elif len(visible) > 1:
                visible.discard(provider)
            if panel:
                prefs.visible_panel_providers = visible
            else:
                prefs.visible_providers = visible

        self._update_pref(update)

    def _copilot_sign_in(self) -> None:
        loc = self._env.localizer
        self._status_label.setText("…")

        def flow() -> None:
            try:
                response = CopilotDeviceFlow.request_device_code()
                user_code = response.get("user_code", "")
                verification_uri = response.get("verification_uri", "")
                interval = response.get("interval", 5)
                self._env.runtime.call_soon(
                    lambda: self._status_label.setText(
                        loc.formatted(L10nKey.COPILOT_DEVICE_FLOW_WAITING, user_code)
                    )
                )
                webbrowser.open(verification_uri)
                token = CopilotDeviceFlow.poll_for_token(
                    response.get("device_code", ""), interval
                )
                self._env.copilot_provider.save_token(token)

                def finish() -> None:
                    self._status_label.setText(
                        loc.text(L10nKey.COPILOT_DEVICE_FLOW_CONNECTED)
                    )
                    self._env.trigger_refresh()
                    self._build_tabs()

                self._env.runtime.call_soon(finish)
            except Exception as error:
                self._env.runtime.call_soon(
                    lambda message=str(error): self._status_label.setText(message)
                )

        threading.Thread(target=flow, daemon=True).start()

    def _copilot_sign_out(self) -> None:
        self._env.clear_auth(ProviderID.COPILOT)
        self._build_tabs()

    def _clear_logs(self) -> None:
        self._env.log_store.clear()
        self._build_tabs()
