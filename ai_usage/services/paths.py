from __future__ import annotations

from pathlib import Path

from platformdirs import user_config_path


def config_dir() -> Path:
    """Return the platform-appropriate directory for mutable application data."""
    directory = user_config_path("ai-usage", appauthor=False, roaming=False)
    directory.mkdir(parents=True, exist_ok=True)
    return directory
