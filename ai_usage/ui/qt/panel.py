from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtGui import QCloseEvent, QDesktopServices
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ai_usage.domain.formatters import format_relative_time, format_reset_date
from ai_usage.domain.localization import L10nKey
from ai_usage.domain.models import MetricUnit, ProviderFetchState, ProviderID
from ai_usage.ui.qt.common import app_icon, metrics_for, provider_icon, used_percentage

if TYPE_CHECKING:
    from ai_usage.app import AppEnvironment


class PanelWindow(QDialog):
    def __init__(self, env: AppEnvironment) -> None:
        super().__init__()
        self._env = env
        self._last_update_label = QLabel()
        self.setWindowTitle("AI Usage")
        self.setWindowIcon(app_icon())
        self.setMinimumWidth(460)
        self.resize(500, 680)

        self._root = QVBoxLayout(self)
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._root.addWidget(self._scroll)

        self._clock = QTimer(self)
        self._clock.setInterval(1_000)
        self._clock.timeout.connect(self._update_footer)
        self.refresh_ui()

    def closeEvent(self, event: QCloseEvent) -> None:
        event.ignore()
        self.hide()

    def is_visible(self) -> bool:
        return self.isVisible()

    def show_panel(self) -> None:
        self.refresh_ui()
        self.show()
        self.raise_()
        self.activateWindow()
        self._clock.start()

    def refresh_ui(self) -> None:
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(14)

        prefs = self._env.settings.preferences
        now = datetime.now(timezone.utc)
        for provider in sorted(prefs.visible_panel_providers, key=lambda item: item.value):
            layout.addWidget(self._provider_group(provider, now))

        footer = QHBoxLayout()
        settings_button = QPushButton(self._env.localizer.text(L10nKey.OPEN_SETTINGS))
        settings_button.clicked.connect(self._env.show_settings)
        footer.addWidget(settings_button)
        footer.addStretch()
        self._last_update_label = QLabel()
        footer.addWidget(self._last_update_label)
        refresh_button = QPushButton(self._env.localizer.text(L10nKey.REFRESH_NOW))
        refresh_button.clicked.connect(self._env.trigger_refresh)
        footer.addWidget(refresh_button)
        layout.addLayout(footer)
        layout.addStretch()

        old = self._scroll.takeWidget()
        if old is not None:
            old.deleteLater()
        self._scroll.setWidget(content)
        self._update_footer()

    def _provider_group(self, provider: ProviderID, now: datetime) -> QGroupBox:
        loc = self._env.localizer
        group = QGroupBox(loc.provider_display_name(provider))
        group.setWindowIcon(provider_icon(provider))
        layout = QVBoxLayout(group)

        header = QHBoxLayout()
        header.addStretch()
        link = QPushButton("↗")
        link.setToolTip(loc.text(L10nKey.OPEN_PROVIDER_USAGE_PAGE))
        link.setFixedWidth(34)
        link.clicked.connect(
            lambda _checked=False, url=provider.usage_settings_url: QDesktopServices.openUrl(
                QUrl(url)
            )
        )
        header.addWidget(link)
        layout.addLayout(header)

        snapshot = self._env.snapshots.get(provider)
        if snapshot and snapshot.fetch_state == ProviderFetchState.MISSING_AUTH:
            label = QLabel(loc.text(L10nKey.AUTHENTICATION_REQUIRED))
            label.setWordWrap(True)
            layout.addWidget(label)
        elif snapshot and snapshot.fetch_state == ProviderFetchState.FAILED:
            label = QLabel(snapshot.error_description or loc.text(L10nKey.FETCH_FAILED))
            label.setStyleSheet("color: #c62828;")
            label.setWordWrap(True)
            layout.addWidget(label)

        if snapshot and snapshot.fetch_state != ProviderFetchState.MISSING_AUTH:
            for kind in metrics_for(
                provider, self._env.settings.preferences.show_codex_spark_usage
            ):
                metric = snapshot.metric(kind)
                layout.addWidget(self._metric_card(kind, metric, now))
        return group

    def _metric_card(self, kind, metric, now: datetime) -> QWidget:
        loc = self._env.localizer
        card = QFrame()
        card.setFrameShape(QFrame.Shape.StyledPanel)
        layout = QVBoxLayout(card)
        header = QHBoxLayout()
        header.addWidget(QLabel(loc.metric_title(kind)))
        header.addStretch()

        if metric is None:
            value = "—"
        elif metric.unit == MetricUnit.CREDITS:
            value = "—" if metric.remaining_value is None else str(int(round(metric.remaining_value)))
        else:
            used = used_percentage(metric.remaining_fraction)
            value = "—" if used is None else f"{used}%"
        value_label = QLabel(value)
        font = value_label.font()
        font.setBold(True)
        value_label.setFont(font)
        header.addWidget(value_label)
        layout.addLayout(header)

        if metric is not None and metric.unit != MetricUnit.CREDITS:
            used = used_percentage(metric.remaining_fraction)
            if used is not None:
                progress = QProgressBar()
                progress.setRange(0, 100)
                progress.setValue(used)
                progress.setTextVisible(False)
                if used > 90:
                    progress.setStyleSheet("QProgressBar::chunk { background: #d32f2f; }")
                elif used > 70:
                    progress.setStyleSheet("QProgressBar::chunk { background: #d6a700; }")
                layout.addWidget(progress)

        if metric is not None and metric.reset_at_utc is not None:
            lang = "pl" if self._env.settings.preferences.language.value == "polish" else "en"
            reset = format_reset_date(metric.reset_at_utc, now, lang)
            reset_label = QLabel(f"{loc.text(L10nKey.RESET_AT)}: {reset}")
            layout.addWidget(reset_label)
        return card

    def _update_footer(self) -> None:
        loc = self._env.localizer
        last = self._env.last_refresh_at_utc
        if last is None:
            value = loc.text(L10nKey.NOT_CONFIGURED)
        else:
            lang = "pl" if self._env.settings.preferences.language.value == "polish" else "en"
            value = format_relative_time(last, datetime.now(timezone.utc), lang)
        self._last_update_label.setText(f"{loc.text(L10nKey.LAST_UPDATE)}: {value}")
