from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QIcon

from ai_usage.domain.models import ProviderID, UsageMetricKind


def resources_dir() -> Path:
    return Path(__file__).resolve().parents[2] / "resources"


def app_icon() -> QIcon:
    return QIcon(str(resources_dir() / "app-icon.svg"))


def provider_icon(provider: ProviderID) -> QIcon:
    return QIcon(str(resources_dir() / f"{provider.icon_resource_name}.svg"))


def metrics_for(provider: ProviderID, show_spark: bool) -> list[UsageMetricKind]:
    if provider == ProviderID.CLAUDE:
        return [UsageMetricKind.CLAUDE_FIVE_HOUR, UsageMetricKind.CLAUDE_WEEKLY]
    if provider == ProviderID.CODEX:
        metrics = [UsageMetricKind.CODEX_FIVE_HOUR, UsageMetricKind.CODEX_WEEKLY]
        if show_spark:
            metrics.extend(
                [
                    UsageMetricKind.CODEX_SPARK_FIVE_HOUR,
                    UsageMetricKind.CODEX_SPARK_WEEKLY,
                ]
            )
        metrics.append(UsageMetricKind.CODEX_CREDITS)
        return metrics
    return [UsageMetricKind.COPILOT_MONTHLY]


def used_percentage(remaining_fraction: float | None) -> int | None:
    if remaining_fraction is None:
        return None
    return int(round(max(0.0, min(1.0, 1.0 - remaining_fraction)) * 100))
