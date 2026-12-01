from datetime import datetime, timezone

import pytest

from ai_usage.domain.models import (
    AppLanguage,
    DisplayPreferences,
    ProviderAuthState,
    ProviderFetchState,
    ProviderID,
    ProviderSnapshot,
)
from ai_usage.services.notification_service import NotificationService
from ai_usage.services.usage_store import UsageStore

NOW = datetime(2026, 12, 1, 20, 0, tzinfo=timezone.utc)

OK = ProviderFetchState.OK
MISSING = ProviderFetchState.MISSING_AUTH
FAILED = ProviderFetchState.FAILED


def _claude(state: ProviderFetchState, reason: str | None = "claudeAuthExpired") -> dict:
    return {
        ProviderID.CLAUDE: ProviderSnapshot(
            provider=ProviderID.CLAUDE,
            auth_state=ProviderAuthState.AUTHENTICATED if state == OK else ProviderAuthState.SIGNED_OUT,
            fetch_state=state,
            auth_reason=reason if state == MISSING else None,
        )
    }


@pytest.fixture
def service(tmp_path):
    svc = NotificationService(UsageStore(config_dir=tmp_path))
    svc.sent = []
    svc._send = lambda title, body: svc.sent.append((title, body))
    return svc


def _run(service, states, preferences=None):
    """Feed a sequence of Claude fetch states through process_refresh; return sent count after each."""
    preferences = preferences or DisplayPreferences()
    previous: dict = {}
    counts = []
    for state in states:
        current = _claude(state)
        service.process_refresh(previous, current, preferences, NOW)
        previous = current
        counts.append(len(service.sent))
    return counts


def test_ok_to_missing_notifies_once_then_stays_silent(service):
    assert _run(service, [OK, MISSING, MISSING, MISSING]) == [0, 1, 1, 1]


def test_notifies_again_after_auth_comes_back(service):
    assert _run(service, [OK, MISSING, OK, MISSING]) == [0, 1, 1, 2]


def test_network_failure_between_ok_and_missing_still_notifies(service):
    assert _run(service, [OK, FAILED, MISSING]) == [0, 0, 1]


def test_never_signed_in_is_silent(service):
    assert _run(service, [MISSING, FAILED, MISSING]) == [0, 0, 0]


def test_state_survives_restart(tmp_path):
    first = NotificationService(UsageStore(config_dir=tmp_path))
    first._send = lambda *_: None
    first.process_refresh({}, _claude(OK), DisplayPreferences(), NOW)

    second = NotificationService(UsageStore(config_dir=tmp_path))
    sent = []
    second._send = lambda title, body: sent.append(title)
    second.process_refresh({}, _claude(MISSING), DisplayPreferences(), NOW)

    assert len(sent) == 1


def test_disabled_preference_is_silent_and_does_not_fire_later(service):
    off = DisplayPreferences(show_claude_auth_notifications=False)
    assert _run(service, [OK, MISSING], off) == [0, 0]
    # Turning it back on must not announce the loss that already happened.
    assert _run(service, [MISSING]) == [0]


def test_notification_text_is_localized_with_the_auth_reason(service):
    _run(service, [OK, MISSING], DisplayPreferences(language=AppLanguage.POLISH))
    title, body = service.sent[0]
    assert title == "Claude Code wymaga zalogowania"
    assert body.startswith("Logowanie Claude Code wygasło.")


def test_old_settings_without_the_key_default_to_enabled():
    assert DisplayPreferences.from_dict({"language": "polish", "refresh_interval_minutes": 5}).show_claude_auth_notifications is True
    assert DisplayPreferences().to_dict()["show_claude_auth_notifications"] is True
