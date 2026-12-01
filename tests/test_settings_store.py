from pathlib import Path

from ai_usage.services.settings_store import SettingsStore


def test_change_callbacks_receive_previous_preferences(tmp_path: Path) -> None:
    store = SettingsStore(config_dir=tmp_path)
    changes: list[tuple[int, int]] = []
    store.on_change(
        lambda old, new: changes.append(
            (old.refresh_interval_minutes, new.refresh_interval_minutes)
        )
    )

    updated = store.preferences
    updated.refresh_interval_minutes = 10
    store.preferences = updated

    assert changes == [(5, 10)]


def test_editing_returned_preferences_does_not_change_store(tmp_path: Path) -> None:
    store = SettingsStore(config_dir=tmp_path)

    store.preferences.refresh_interval_minutes = 30

    assert store.preferences.refresh_interval_minutes == 5


def test_assigned_preferences_are_persisted(tmp_path: Path) -> None:
    store = SettingsStore(config_dir=tmp_path)
    updated = store.preferences
    updated.refresh_interval_minutes = 15
    store.preferences = updated

    assert SettingsStore(config_dir=tmp_path).preferences.refresh_interval_minutes == 15
