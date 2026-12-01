from __future__ import annotations

import enum
import json
import logging
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import requests

from ai_usage.domain.models import (
    MetricUnit,
    ProviderAuthState,
    ProviderFetchState,
    ProviderID,
    ProviderSnapshot,
    UsageMetric,
    UsageMetricKind,
)
from ai_usage.services.log_store import LogStore

USAGE_URL = "https://api.anthropic.com/api/oauth/usage"
USER_AGENT = "claude-code/2.1.332"


@dataclass
class ClaudeOAuthCredentials:
    access_token: str
    expires_at: datetime | None = None
    scopes: list[str] = None
    rate_limit_tier: str | None = None
    subscription_type: str | None = None

    def __post_init__(self):
        if self.scopes is None:
            self.scopes = []

    @property
    def has_usage_scope(self) -> bool:
        return "user:profile" in self.scopes

    @property
    def is_expired(self) -> bool:
        if self.expires_at is None:
            return False
        return datetime.now(timezone.utc) >= self.expires_at


class ClaudeAuthReason(str, enum.Enum):
    """Why Claude auth is unusable. Values are `L10nKey` values, localized at render time."""

    NOT_FOUND = "claudeAuthNotFound"
    NO_OAUTH = "claudeAuthNoOAuth"
    NO_ACCESS_TOKEN = "claudeAuthNoAccessToken"
    MISSING_SCOPE = "claudeAuthMissingScope"
    EXPIRED = "claudeAuthExpired"
    REJECTED = "claudeAuthRejected"


class ClaudeAuthError(Exception):
    def __init__(self, reason: ClaudeAuthReason, message: str):
        super().__init__(message)
        self.reason = reason


def _load_credentials() -> ClaudeOAuthCredentials:
    data = _load_from_file()
    if data is None:
        raise ClaudeAuthError(ClaudeAuthReason.NOT_FOUND, "Claude Code auth was not found. Run `claude` and refresh.")
    return _parse_credentials(data)


def _validate(creds: ClaudeOAuthCredentials) -> None:
    if not creds.has_usage_scope:
        raise ClaudeAuthError(ClaudeAuthReason.MISSING_SCOPE, "Claude Code auth is missing the scope needed for usage data.")
    if creds.is_expired:
        raise ClaudeAuthError(ClaudeAuthReason.EXPIRED, "Claude Code auth expired. Run `claude` again and refresh.")


def _load_valid_credentials() -> ClaudeOAuthCredentials:
    creds = _load_credentials()
    _validate(creds)
    return creds


def _load_from_file() -> dict | None:
    env = os.environ
    config_dir_raw = env.get("CLAUDE_CONFIG_DIR", "")
    first_segment = config_dir_raw.split(",")[0].strip() if config_dir_raw else ""

    if first_segment:
        root = Path(first_segment)
    else:
        root = Path.home() / ".claude"

    cred_file = root / ".credentials.json"
    if not cred_file.exists():
        return None

    try:
        return json.loads(cred_file.read_text(encoding="utf-8"))
    except Exception:
        return None


def _parse_credentials(data: dict) -> ClaudeOAuthCredentials:
    oauth = data.get("claudeAiOauth")
    if oauth is None:
        raise ClaudeAuthError(ClaudeAuthReason.NO_OAUTH, "Claude Code auth is missing OAuth data. Run `claude` again.")

    access_token = (oauth.get("accessToken") or "").strip()
    if not access_token:
        raise ClaudeAuthError(ClaudeAuthReason.NO_ACCESS_TOKEN, "Claude Code auth is missing an access token. Run `claude` again.")

    expires_at_ms = oauth.get("expiresAt")
    expires_at = datetime.fromtimestamp(expires_at_ms / 1000, tz=timezone.utc) if expires_at_ms else None
    scopes = oauth.get("scopes") or []
    rate_limit_tier = oauth.get("rateLimitTier")
    subscription_type = oauth.get("subscriptionType") or None

    return ClaudeOAuthCredentials(
        access_token=access_token,
        expires_at=expires_at,
        scopes=scopes,
        rate_limit_tier=rate_limit_tier,
        subscription_type=subscription_type,
    )


def _parse_reset_date(s: str | None) -> datetime | None:
    if not s:
        return None
    for fmt in ("%Y-%m-%dT%H:%M:%S.%f%z", "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S.%fZ", "%Y-%m-%dT%H:%M:%SZ"):
        try:
            return datetime.strptime(s, fmt).replace(tzinfo=timezone.utc) if "Z" in fmt else datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


logger = logging.getLogger(__name__)

# `limits[]` entries (unscoped) that map onto the metrics we show.
_LIMIT_KINDS = {
    "session": UsageMetricKind.CLAUDE_FIVE_HOUR,
    "weekly_all": UsageMetricKind.CLAUDE_WEEKLY,
}
_logged_unknown_limit_kinds: set[str] = set()


def _legacy_window(data: dict, kind: UsageMetricKind) -> dict | None:
    if kind is UsageMetricKind.CLAUDE_FIVE_HOUR:
        window = data.get("five_hour")
    else:
        window = data.get("seven_day") or data.get("seven_day_oauth_apps")
    return window if isinstance(window, dict) else None


def _limits_windows(data: dict) -> dict[UsageMetricKind, dict]:
    """Map unscoped `limits[]` entries to legacy-shaped windows ({utilization, resets_at})."""
    limits = data.get("limits")
    if not isinstance(limits, list):
        return {}

    windows: dict[UsageMetricKind, dict] = {}
    for entry in limits:
        if not isinstance(entry, dict):
            continue
        kind = str(entry.get("kind"))
        metric_kind = _LIMIT_KINDS.get(kind)
        if metric_kind is None:
            if kind not in _logged_unknown_limit_kinds:
                _logged_unknown_limit_kinds.add(kind)
                logger.debug("Ignoring unknown Claude limit kind: %s", kind)
            continue
        if entry.get("scope") is not None or metric_kind in windows:
            continue
        # `percent` uses the same 0..100 scale as the legacy `utilization`.
        windows[metric_kind] = {"utilization": entry.get("percent"), "resets_at": entry.get("resets_at")}
    return windows


def _parse_usage_metrics(data: dict, now: datetime) -> list[UsageMetric]:
    def _metric(kind: UsageMetricKind, window: dict | None) -> UsageMetric:
        if window is None:
            return UsageMetric(kind=kind, last_updated_at_utc=now)

        utilization = window.get("utilization")
        if utilization is not None:
            # The API reports utilization as a percentage (e.g. 17.0 == 17%).
            utilization = max(0.0, min(1.0, utilization / 100.0))
            remaining = max(0.0, min(1.0, 1.0 - utilization))
        else:
            remaining = None

        return UsageMetric(
            kind=kind,
            remaining_fraction=remaining,
            remaining_value=remaining,
            total_value=1.0 if utilization is not None else None,
            unit=MetricUnit.PERCENTAGE,
            reset_at_utc=_parse_reset_date(window.get("resets_at")),
            last_updated_at_utc=now,
            detail_text=f"{round(remaining * 100)}% remaining" if remaining is not None else None,
        )

    # Legacy fields stay primary; `limits[]` fills in when a legacy window has no utilization.
    fallback = _limits_windows(data)
    metrics: list[UsageMetric] = []
    sources: list[str] = []
    for kind in (UsageMetricKind.CLAUDE_FIVE_HOUR, UsageMetricKind.CLAUDE_WEEKLY):
        legacy = _legacy_window(data, kind)
        if legacy is not None and legacy.get("utilization") is not None:
            window, source = legacy, "legacy"
        elif kind in fallback:
            window, source = fallback[kind], "limits"
        else:
            window, source = legacy, "none"
        metrics.append(_metric(kind, window))
        sources.append(f"{kind.value}={source}")
    logger.debug("Claude usage source: %s", ", ".join(sources))
    return metrics


class ClaudeProvider:
    id = ProviderID.CLAUDE
    source_description = "Local Claude Code OAuth auth"

    def __init__(self, log_store: LogStore):
        self._log_store = log_store

    def current_auth_state(self) -> ProviderAuthState:
        return ProviderAuthState.SIGNED_OUT if self.current_auth_reason() else ProviderAuthState.CONFIGURED

    def current_auth_reason(self) -> ClaudeAuthReason | None:
        try:
            _load_valid_credentials()
            return None
        except ClaudeAuthError as e:
            return e.reason

    def current_auth_details(self) -> tuple[str | None, datetime | None]:
        """Plan (`subscriptionType`) and token expiry from valid local credentials; never the token."""
        try:
            creds = _load_valid_credentials()
        except ClaudeAuthError:
            return None, None
        return creds.subscription_type, creds.expires_at

    def clear_auth(self) -> None:
        pass

    def refresh(self, now: datetime) -> ProviderSnapshot:
        base_metrics = [
            UsageMetric(kind=UsageMetricKind.CLAUDE_FIVE_HOUR, last_updated_at_utc=now),
            UsageMetric(kind=UsageMetricKind.CLAUDE_WEEKLY, last_updated_at_utc=now),
        ]

        try:
            creds = _load_valid_credentials()

            resp = requests.get(
                USAGE_URL,
                headers={
                    "Authorization": f"Bearer {creds.access_token}",
                    "Accept": "application/json",
                    "anthropic-beta": "oauth-2025-04-20",
                    "User-Agent": USER_AGENT,
                },
                timeout=30,
            )
            self._log_store.append(category="claude", message=f"HTTP {resp.status_code} for {USAGE_URL}")

            if resp.status_code in (401, 403):
                raise ClaudeAuthError(ClaudeAuthReason.REJECTED, "Claude Code auth is no longer valid. Run `claude` again and refresh.")
            resp.raise_for_status()

            metrics = _parse_usage_metrics(resp.json(), now)
            self._log_store.append(category="claude", message="Loaded Claude usage from local Claude Code auth.")

            return ProviderSnapshot(
                provider=self.id,
                auth_state=ProviderAuthState.AUTHENTICATED,
                fetch_state=ProviderFetchState.OK,
                fetched_at_utc=now,
                metrics=metrics,
                source_description=self.source_description,
            )

        except ClaudeAuthError as e:
            self._log_store.append(category="claude", message=str(e), level="warning")
            return ProviderSnapshot(
                provider=self.id,
                auth_state=ProviderAuthState.SIGNED_OUT,
                fetch_state=ProviderFetchState.MISSING_AUTH,
                metrics=base_metrics,
                auth_reason=e.reason.value,
                source_description=self.source_description,
            )
        except Exception as e:
            self._log_store.append(category="claude", message=f"Refresh failed: {e}", level="error")
            return ProviderSnapshot(
                provider=self.id,
                auth_state=ProviderAuthState.CONFIGURED,
                fetch_state=ProviderFetchState.FAILED,
                fetched_at_utc=now,
                metrics=base_metrics,
                error_description=str(e),
                source_description=self.source_description,
            )
