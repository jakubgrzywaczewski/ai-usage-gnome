import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from ai_usage.domain.localization import L10nKey, Localizer
from ai_usage.domain.models import (
    AppLanguage,
    ProviderAuthState,
    ProviderFetchState,
    ProviderID,
    ProviderSnapshot,
    UsageMetricKind,
)
from ai_usage.providers.claude_provider import (
    ClaudeAuthReason,
    ClaudeProvider,
    _parse_usage_metrics,
)
from ai_usage.providers.codex_provider import _parse_usage_payload

NOW = datetime(2026, 9, 7, 12, 0, tzinfo=timezone.utc)
FIXTURES = Path(__file__).parent / "fixtures"


def _by_kind(metrics):
    return {m.kind: m for m in metrics}


def test_claude_utilization_is_a_percentage():
    # API reports utilization as 0..100, not 0..1.
    data = {
        "five_hour": {"utilization": 4.0, "resets_at": "2026-09-07T16:10:00+00:00"},
        "seven_day": {"utilization": 17.0, "resets_at": "2026-09-08T22:00:00+00:00"},
    }
    metrics = _by_kind(_parse_usage_metrics(data, NOW))

    assert metrics[UsageMetricKind.CLAUDE_FIVE_HOUR].remaining_fraction == 0.96
    assert metrics[UsageMetricKind.CLAUDE_WEEKLY].remaining_fraction == 0.83


def test_claude_missing_window_has_no_fraction():
    metrics = _by_kind(_parse_usage_metrics({}, NOW))
    assert metrics[UsageMetricKind.CLAUDE_WEEKLY].remaining_fraction is None


def test_claude_captured_payload_2026_11_28():
    # Real response: legacy windows plus the newer `limits[]`, `spend`, and ~30 null code-named keys.
    data = json.loads((FIXTURES / "claude_usage_2026-11-28.json").read_text())
    metrics = _by_kind(_parse_usage_metrics(data, NOW))

    five_hour = metrics[UsageMetricKind.CLAUDE_FIVE_HOUR]
    assert five_hour.remaining_fraction == pytest.approx(0.96)
    assert five_hour.reset_at_utc == datetime(2026, 11, 28, 17, 39, 59, 591853, tzinfo=timezone.utc)
    assert metrics[UsageMetricKind.CLAUDE_WEEKLY].remaining_fraction == pytest.approx(0.99)


@pytest.mark.parametrize("utilization", range(101))
def test_claude_detail_text_rounds_instead_of_truncating(utilization):
    data = {"five_hour": {"utilization": float(utilization)}}
    metric = _by_kind(_parse_usage_metrics(data, NOW))[UsageMetricKind.CLAUDE_FIVE_HOUR]
    assert metric.detail_text == f"{100 - utilization}% remaining"


class _NullLog:
    def append(self, **_):
        pass


def _write_credentials(tmp_path, monkeypatch, oauth):
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path))
    if oauth is not ...:
        (tmp_path / ".credentials.json").write_text(json.dumps({} if oauth is None else {"claudeAiOauth": oauth}))


def _expires_in(delta: timedelta) -> int:
    return int((datetime.now(timezone.utc) + delta).timestamp() * 1000)


VALID = {"accessToken": "tok", "scopes": ["user:profile"]}


@pytest.mark.parametrize(
    ("oauth", "reason"),
    [
        (..., ClaudeAuthReason.NOT_FOUND),
        (None, ClaudeAuthReason.NO_OAUTH),
        ({**VALID, "accessToken": ""}, ClaudeAuthReason.NO_ACCESS_TOKEN),
        ({**VALID, "scopes": ["user:inference"]}, ClaudeAuthReason.MISSING_SCOPE),
        ({**VALID, "expiresAt": _expires_in(timedelta(hours=-1))}, ClaudeAuthReason.EXPIRED),
    ],
)
def test_claude_auth_reason_is_reported_by_refresh_and_auth_state(tmp_path, monkeypatch, oauth, reason):
    _write_credentials(tmp_path, monkeypatch, oauth)
    provider = ClaudeProvider(_NullLog())

    snapshot = provider.refresh(NOW)
    assert snapshot.fetch_state == ProviderFetchState.MISSING_AUTH
    assert snapshot.auth_reason == reason.value
    # Settings and panel must agree: an expired or scope-less token is not "connected".
    assert provider.current_auth_state() == ProviderAuthState.SIGNED_OUT
    assert provider.current_auth_reason() == reason


def test_claude_valid_credentials_report_configured(tmp_path, monkeypatch):
    _write_credentials(tmp_path, monkeypatch, {**VALID, "expiresAt": _expires_in(timedelta(hours=1))})
    provider = ClaudeProvider(_NullLog())
    assert provider.current_auth_state() == ProviderAuthState.CONFIGURED
    assert provider.current_auth_reason() is None


@pytest.mark.parametrize("reason", list(ClaudeAuthReason))
def test_every_claude_auth_reason_is_localized(reason):
    key = L10nKey(reason.value)  # raises if a reason has no localization key
    for language in AppLanguage:
        assert Localizer(language).auth_reason(reason.value) == Localizer(language).text(key)


def test_unknown_auth_reason_falls_back_to_generic_message():
    loc = Localizer(AppLanguage.ENGLISH_US)
    assert loc.auth_reason(None) == loc.text(L10nKey.AUTHENTICATION_REQUIRED)
    assert loc.auth_reason("somethingNew") == loc.text(L10nKey.AUTHENTICATION_REQUIRED)


def test_snapshot_auth_reason_round_trips_and_old_caches_load():
    snap = ProviderSnapshot(provider=ProviderID.CLAUDE, auth_reason=ClaudeAuthReason.EXPIRED.value)
    assert ProviderSnapshot.from_dict(snap.to_dict()).auth_reason == ClaudeAuthReason.EXPIRED.value

    legacy = snap.to_dict()
    del legacy["auth_reason"]
    assert ProviderSnapshot.from_dict(legacy).auth_reason is None


def test_codex_classifies_windows_by_duration_not_position():
    # Plan exposes only a weekly window, delivered as `primary_window`.
    payload = {
        "rate_limit": {
            "primary_window": {
                "used_percent": 28,
                "limit_window_seconds": 604800,
                "reset_at": 1789309516,
            },
            "secondary_window": None,
        },
        "credits": {"has_credits": False, "balance": "0"},
    }
    metrics = _by_kind(_parse_usage_payload(payload, NOW))

    assert metrics[UsageMetricKind.CODEX_WEEKLY].remaining_fraction == 0.72
    assert metrics[UsageMetricKind.CODEX_FIVE_HOUR].remaining_fraction is None


def test_codex_five_hour_window_is_recognized():
    payload = {
        "rate_limit": {
            "primary_window": {"used_percent": 10, "limit_window_seconds": 18000},
            "secondary_window": {"used_percent": 40, "limit_window_seconds": 604800},
        }
    }
    metrics = _by_kind(_parse_usage_payload(payload, NOW))

    assert metrics[UsageMetricKind.CODEX_FIVE_HOUR].remaining_fraction == 0.9
    assert metrics[UsageMetricKind.CODEX_WEEKLY].remaining_fraction == 0.6
