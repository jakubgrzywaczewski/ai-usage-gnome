from datetime import datetime, timedelta, timezone

from ai_usage.domain.formatters import (
    format_claude_auth_details,
    format_relative_time,
    format_reset_date,
)


def test_reset_date_uses_app_language_not_system_locale():
    now = datetime(2026, 9, 7, 12, 0, tzinfo=timezone.utc)
    future = datetime(2026, 9, 13, 16, 25, tzinfo=timezone.utc)

    assert "Sep" in format_reset_date(future, now, "en")
    assert "wrz" in format_reset_date(future, now, "pl")


def test_reset_date_shows_time_only_when_same_day():
    now = datetime(2026, 9, 7, 12, 0, tzinfo=timezone.utc)
    later_today = now + timedelta(hours=3)
    assert format_reset_date(later_today, now, "en") == later_today.astimezone().strftime("%H:%M")


def test_reset_date_unknown_language_falls_back_to_english():
    now = datetime(2026, 9, 7, 12, 0, tzinfo=timezone.utc)
    future = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)
    assert "Dec" in format_reset_date(future, now, "de")


def test_relative_time():
    now = datetime(2026, 9, 7, 12, 0, tzinfo=timezone.utc)
    assert format_relative_time(now - timedelta(seconds=10), now, "en") == "just now"
    assert format_relative_time(now - timedelta(minutes=5), now, "en") == "5m ago"
    assert format_relative_time(now - timedelta(hours=2), now, "pl") == "2 godz. temu"
    assert format_relative_time(now - timedelta(days=3), now, "en") == "3d ago"


def test_claude_auth_details_full_line_same_day():
    now = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
    expires = now + timedelta(hours=3)
    local = expires.astimezone().strftime("%H:%M")
    assert format_claude_auth_details("pro", expires, now, "en") == f"Plan Pro · token valid until {local}"
    assert format_claude_auth_details("max", expires, now, "pl") == f"Plan Max · token ważny do {local}"


def test_claude_auth_details_other_day_shows_date_in_app_language():
    now = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
    line = format_claude_auth_details("pro", datetime(2026, 12, 3, 9, 0, tzinfo=timezone.utc), now, "pl")
    assert line.startswith("Plan Pro · token ważny do ") and "gru 2026" in line


def test_claude_auth_details_omits_missing_parts():
    now = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
    expires = now + timedelta(hours=1)
    assert format_claude_auth_details(None, expires, now, "en").startswith("token valid until ")
    assert format_claude_auth_details("pro", None, now, "en") == "Plan Pro"
    assert format_claude_auth_details(None, None, now, "en") is None
    assert format_claude_auth_details("", None, now, "en") is None


def test_claude_auth_details_unknown_plan_is_capitalized():
    now = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
    assert format_claude_auth_details("ultra", None, now, "en") == "Plan Ultra"
