from __future__ import annotations

import copy
import json
import logging
from collections.abc import Callable
from pathlib import Path

from ai_usage.domain.localization import Localizer
from ai_usage.domain.models import DisplayPreferences
from ai_usage.services.paths import config_dir

logger = logging.getLogger(__name__)


def _config_dir() -> Path:
    """Compatibility wrapper retained for stores using the original helper."""
    return config_dir()


class SettingsStore:
    def __init__(self, config_dir: Path | None = None):
        self._config_dir = config_dir or _config_dir()
        self._file = self._config_dir / "settings.json"
        self._preferences = self._load()
        self._on_change_callbacks: list[Callable] = []

    @property
    def preferences(self) -> DisplayPreferences:
        # Callers edit preferences before assigning them back. Returning a copy
        # preserves the previous value for change callbacks (notably the
        # refresh timer rescheduler).
        return copy.deepcopy(self._preferences)

    @preferences.setter
    def preferences(self, value: DisplayPreferences) -> None:
        old = self._preferences
        self._preferences = value
        self._persist()
        for cb in self._on_change_callbacks:
            cb(old, value)

    def on_change(self, callback: Callable) -> None:
        self._on_change_callbacks.append(callback)

    @property
    def localizer(self) -> Localizer:
        return Localizer(self._preferences.language)

    @property
    def staleness_threshold(self) -> float:
        return max(float(self._preferences.refresh_interval_minutes * 120), 15 * 60)

    def _load(self) -> DisplayPreferences:
        if not self._file.exists():
            return DisplayPreferences()
        try:
            data = json.loads(self._file.read_text(encoding="utf-8"))
            return DisplayPreferences.from_dict(data)
        except Exception as e:
            logger.warning("Failed to load settings: %s", e)
            return DisplayPreferences()

    def _persist(self) -> None:
        try:
            self._file.write_text(
                json.dumps(self._preferences.to_dict(), indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
        except Exception as e:
            logger.error("Failed to save settings: %s", e)
