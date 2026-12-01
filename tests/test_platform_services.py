from __future__ import annotations

from pathlib import Path

from ai_usage.domain.models import DisplayPreferences
from ai_usage.runtime import DirectRuntime
from ai_usage.services.notification_service import NotificationService
from ai_usage.services.paths import config_dir
from ai_usage.services.secret_store import SecretStore
from ai_usage.services.settings_store import SettingsStore
from ai_usage.services.usage_store import UsageStore


class MemorySecretBackend:
    def __init__(self) -> None:
        self.values: dict[tuple[str, str], str] = {}

    def save(self, service: str, account: str, value: str) -> None:
        self.values[(service, account)] = value

    def load(self, service: str, account: str) -> str | None:
        return self.values.get((service, account))

    def delete(self, service: str, account: str) -> None:
        self.values.pop((service, account), None)


def test_secret_store_uses_injected_system_backend() -> None:
    backend = MemorySecretBackend()
    store = SecretStore(service="test.ai-usage", backend=backend)

    store.save("copilot", "token")
    assert backend.values[("test.ai-usage", "copilot")] == "token"
    assert store.load("copilot") == "token"

    store.delete("copilot")
    assert ("test.ai-usage", "copilot") not in backend.values


def test_notification_service_accepts_platform_sender(tmp_path: Path) -> None:
    sent: list[tuple[str, str]] = []
    service = NotificationService(
        UsageStore(config_dir=tmp_path), sender=lambda title, body: sent.append((title, body))
    )

    assert service.notifications_available
    service._send("Title", "Body")
    assert sent == [("Title", "Body")]


def test_direct_runtime_dispatches_immediately() -> None:
    calls: list[str] = []
    DirectRuntime().call_soon(lambda: calls.append("called"))
    assert calls == ["called"]


def test_config_dir_uses_platformdirs(monkeypatch, tmp_path: Path) -> None:
    target = tmp_path / "native-config"
    monkeypatch.setattr("ai_usage.services.paths.user_config_path", lambda *args, **kwargs: target)

    assert config_dir() == target
    assert target.is_dir()


def test_settings_callbacks_receive_previous_preferences(tmp_path: Path) -> None:
    store = SettingsStore(config_dir=tmp_path)
    changes: list[tuple[int, int]] = []
    store.on_change(
        lambda old, new: changes.append(
            (old.refresh_interval_minutes, new.refresh_interval_minutes)
        )
    )

    updated: DisplayPreferences = store.preferences
    updated.refresh_interval_minutes = 10
    store.preferences = updated

    assert changes == [(5, 10)]
