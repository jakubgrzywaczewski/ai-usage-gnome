# Spec 001 — Claude provider update

| | |
| --- | --- |
| Status | **Approved** (2026-11-28) — Part A implemented in `0.5.1`; Part B implemented (B1 `0.6.0`, B2 `0.7.0`, B3 `0.8.0`); B4 deferred (Q3) |
| Created | 2026-11-28 |
| Scope | `ai_usage/providers/claude_provider.py`, Claude-related UI, localization, tests |
| Target releases | Part A → `0.5.1` (patch); Part B → one minor release per feature (B1 `0.6.0`, B2 `0.7.0`, B3 `0.8.0`) |

## 1. Context

On 2026-11-28 the Claude row stopped updating. "Refresh" did nothing visible. Root cause:
`~/.claude/.credentials.json` had a `claudeAiOauth` block with an empty `accessToken`, so the
provider bailed out with `MISSING_AUTH` before calling the API. `/login` in Claude Code fixed it.

Two things made this hard to diagnose:

1. The panel only said *"Authentication required"*. The actual reason (*expired* / *no access
   token* / *missing scope*) was visible only in the Logs tab.
2. Settings → Accounts kept saying *"Detected local Claude Code auth"* for an **expired** token,
   because `current_auth_state()` does not check `expires_at` or scopes.

The usage API itself (`GET https://api.anthropic.com/api/oauth/usage`, beta `oauth-2025-04-20`)
**has not broken**: `five_hour` / `seven_day` → `utilization` (0–100) and `resets_at` are
unchanged. It has, however, grown new fields we ignore today:

```jsonc
"limits": [
  {"kind": "session",    "group": "session", "percent": 1, "severity": "normal",
   "resets_at": "2026-11-28T17:40:00.231081+00:00", "scope": null, "is_active": true},
  {"kind": "weekly_all", "group": "weekly",  "percent": 0, "severity": "normal",
   "resets_at": "2026-12-01T22:00:00.231104+00:00", "scope": null, "is_active": false}
],
"extra_usage": {"is_enabled": false, "used_credits": null, "monthly_limit": null, ...},
"spend": {"enabled": false, "used": {"amount_minor": 0, "currency": "USD", "exponent": 2}, ...},
// + ~30 code-named keys (tangelo, copper_kite, seven_day_opus, ...) — all null on a Pro plan
```

## 2. Goals / non-goals

**Goals**
- The UI says *why* Claude is not loading and *what to do* (both languages).
- Settings and panel agree on the auth state.
- The parser survives the eventual removal of `five_hour` / `seven_day` by reading `limits[]`.
- The user learns about lost auth without having to open the panel.

**Non-goals**
- **Refreshing the OAuth token ourselves.** `refreshToken` lives in Claude Code's own file;
  refresh tokens may be single-use, so rotating it from here could sign Claude Code out. We stay
  read-only on `~/.claude/.credentials.json`.
- Per-model / per-scope limits (`seven_day_opus`, `limits[].scope`) — no real payload to test
  against yet (see §6, open question Q3).
- Redesigning the panel.

---

## 3. Part A — cosmetic & small fixes (`0.5.1`)

No new metrics, no settings migrations. One PR.

### A1. Show the auth failure reason in the panel

**Now:** `ClaudeAuthError` carries a hard-coded English string that goes only to the log; the
snapshot has `error_description=None`; the panel shows the generic `AUTHENTICATION_REQUIRED`.

**Change:**
- Introduce `ClaudeAuthReason` enum: `NOT_FOUND`, `NO_OAUTH`, `NO_ACCESS_TOKEN`, `MISSING_SCOPE`,
  `EXPIRED`, `REJECTED` (HTTP 401/403). `ClaudeAuthError` carries a `reason`.
- Each reason maps to a new `L10nKey` (EN + PL). Log text stays English (logs are for debugging).
- Snapshot sets `error_description` to the reason key's value; panel renders
  `"<provider>: <localized reason>"` under the header instead of the generic text, for
  `MISSING_AUTH` (fallback to `AUTHENTICATION_REQUIRED` when absent).

  > Note: `error_description` is a free-form string persisted in `usage_store`. To keep it
  > language-independent we store the **reason key** (e.g. `"claudeAuthExpired"`) in a new
  > optional field `ProviderSnapshot.auth_reason: str | None` and localize at render time.
  > `from_dict` defaults it to `None`, so old caches load fine.

**Acceptance:**
- Empty `accessToken` → panel shows *"Claude Code login has no access token. Run
  `claude` and use `/login`."* (PL: equivalent; no redundant provider prefix).
- Expired token → *"…login expired — open `claude` to renew it."*
- Language switch re-renders the reason without a new refresh.
- Unit test: each reason produces the expected `auth_reason`; localization test still passes.

### A2. Consistent auth state between Settings and panel

**Now:** `current_auth_state()` only calls `_load_credentials()`; expired or scope-less tokens
report `CONFIGURED` → Settings shows *"OK / Detected local Claude Code auth"*.

**Change:** move the scope + expiry checks into a single `_validate(creds)` used by both
`current_auth_state()` and `refresh()`. Settings shows the same localized reason as A1 under the
header when signed out.

**Acceptance:** with an expired token, Settings → Accounts shows *Signed out* + reason + the
existing *Refresh now* button. Unit test with a fake credentials dir (`CLAUDE_CONFIG_DIR`).

### A3. Help text mentions `/login`

Update `CLAUDE_SESSION_HELP` (EN/PL): *"…Run `claude` in Terminal (use `/login` if it asks you to
sign in), then refresh."*

### A4. User-Agent

**Now:** `FALLBACK_USER_AGENT = "claude-code/2.1.0"`; installed Claude Code is `2.1.332`. Works
today, but is the first suspect if the endpoint starts gating on version.

**Change:** rename to `USER_AGENT`, bump to `claude-code/2.1.332`. Drop the meaningless
`Content-Type` header on a body-less `GET`. (Dynamic detection via `claude --version` — see Q1.)

### A5. Rounding of `detail_text`

`int(remaining * 100)` truncates: utilization 34 → *"65% remaining"*. Affects 14 of 101 integer
values. Use `round()` like the Codex provider. (Field is not rendered today, but is persisted.)

**Acceptance:** parametrized test over utilization 0..100 → `detail_text == f"{100-u}% remaining"`.

### A6. Captured payload fixture

Add `tests/fixtures/claude_usage_2026-11-28.json` (the response from §1, no account IDs in it) and
a test that parses it, per CONTRIBUTING ("add a test with a captured payload").

---

## 4. Part B — features

One PR per feature, in this order. Each PR is its own release: the CHANGELOG entry goes straight
into a versioned section (not `[Unreleased]`) and the version is bumped in the same PR.

### B1. Read `limits[]` (fallback, then primary)

**Change:** `_parse_usage_metrics` builds windows from two sources:

| Metric | Legacy source | New source |
| --- | --- | --- |
| `CLAUDE_FIVE_HOUR` | `five_hour` | `limits[]` where `kind == "session"` and `scope is None` |
| `CLAUDE_WEEKLY` | `seven_day` → `seven_day_oauth_apps` | `limits[]` where `kind == "weekly_all"` and `scope is None` |

- `percent` is 0–100 (verified equal to `utilization` in the captured payload).
- Precedence: **legacy first, `limits[]` as fallback** in this release; flip later if legacy
  disappears (see Q2). Unknown `kind`s are ignored and logged once at debug level.
- Log which source was used (`"Claude usage source: legacy|limits"`).

**Acceptance:**
- Fixture with only `limits[]` → both metrics populated, same values as legacy fixture.
- Fixture with both, disagreeing → legacy wins.
- Fixture with neither → metrics with `remaining_fraction=None` (current behaviour).

### B2. Notify when Claude auth is lost

**Change:** in `NotificationService.process_refresh`, when Claude goes from `fetch_state OK` to
`MISSING_AUTH`, send one desktop notification: title *"Claude Code needs sign-in"*, body = the A1
reason. Don't repeat until it has been `OK` again. New preference
`show_claude_auth_notifications` (default **on**), checkbox in Settings → Notifications.

**Acceptance:** unit test on the transition logic (OK→MISSING notifies once; MISSING→MISSING
silent; MISSING→OK→MISSING notifies again). Old `settings.json` without the key loads with `True`.

### B3. Token validity in Settings

**Change:** Settings → Accounts → Claude, when connected, shows *"Token valid until 21:40"*
(local time, app language) and the plan from `subscriptionType` (*Pro*, *Max*…), e.g.
*"Detected local Claude Code auth · Pro · token valid until 21:40."* Read-only, from the
credentials file; never displays the token.

**Acceptance:** formatter unit test for the line; missing `expiresAt`/`subscriptionType` → those
parts are omitted.

### B4. (Optional) Extra-usage credits

When `extra_usage.is_enabled` is true, add a `CLAUDE_EXTRA_USAGE` metric (unit `CREDITS`,
`used_credits` / `monthly_limit`, hidden in tray like `CODEX_CREDITS`). **Blocked on Q3**: no
enabled payload to test against.

---

## 5. Task breakdown

| # | Task | Files | Test |
| --- | --- | --- | --- |
| A1 | `ClaudeAuthReason`, `auth_reason` field, panel render | `claude_provider.py`, `models.py`, `localization.py`, `panel_window.py` | `test_providers.py`, `test_localization.py` |
| A2 | `_validate()`, Settings reason | `claude_provider.py`, `settings_window.py` | `test_providers.py` |
| A3 | Help text | `localization.py` | — |
| A4 | User-Agent, headers | `claude_provider.py` | — |
| A5 | `round()` | `claude_provider.py` | `test_providers.py` |
| A6 | Fixture | `tests/fixtures/` | `test_providers.py` |
| — | CHANGELOG `[Unreleased]`, bump `0.5.1` | `CHANGELOG.md`, `__init__.py`, `setup.py` | `test_package_version_matches_setup` |
| B1 | `limits[]` parser | `claude_provider.py` | fixtures ×3 |
| B2 | Auth-lost notification + pref | `notification_service.py`, `models.py`, `settings_window.py`, `localization.py` | new test |
| B3 | Token/plan line | `claude_provider.py`, `formatters.py`, `settings_window.py`, `localization.py` | `test_formatters.py` |
| — | Per feature: CHANGELOG version section + version bump | `CHANGELOG.md`, `__init__.py`, `setup.py` | `test_package_version_matches_setup` |

Every step: `pytest` + `ruff check .` green; branch off `main`, one PR per part/feature.

## 6. Decisions

All proposed defaults accepted on 2026-11-28:

- **Q1** → static User-Agent bump.
- **Q2** → legacy fields primary, `limits[]` as fallback.
- **Q3** → B4 and per-model limits deferred until a real payload is available.
- **Q4** → auth-lost notification on by default.

Original questions:

- **Q1.** User-Agent: static bump (proposed) vs. reading `claude --version` at startup
  (always current, but spawns a process and breaks if `claude` isn't on `PATH`)?
- **Q2.** B1 precedence: keep legacy fields primary (proposed) or prefer `limits[]` now?
- **Q3.** B4 and per-model limits: worth doing without a real payload, or defer until one shows
  up (e.g. a Max plan / extra usage enabled)?
- **Q4.** B2 default: notification **on** (proposed) or off?
