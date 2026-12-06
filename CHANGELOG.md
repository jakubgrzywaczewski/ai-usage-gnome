# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project follows
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.8.1] - 2026-12-06

### Fixed
- A provider hidden from both the tray and the panel is no longer fetched on every refresh. It
  keeps its last snapshot and is refreshed again as soon as it is shown. This also stops the
  "no GitHub OAuth token configured" warning from filling the log when Copilot is hidden.

### Added
- Dependabot: weekly grouped updates for Python dependencies and GitHub Actions. Python minimums
  are raised only when an update requires it.
- CI runs the tests on Python 3.13 and 3.14 as well (3.10–3.14).
- CI scans every tracked file for hidden Unicode (tag characters, bidi overrides, zero-width
  marks) with `apm audit` and blocks merges on critical findings.

### Changed
- README: install into a venv created with `--system-site-packages`, which works on systems where
  pip refuses system-wide installs (PEP 668).

## [0.8.0] - 2026-12-01

### Added
- Claude: Settings › Accounts shows the plan and when the local Claude Code token expires, e.g.
  "Plan Pro · token valid until 21:40" (local time, app language). Read from the credentials file;
  the token itself is never shown.

## [0.7.0] - 2026-12-01

### Added
- Claude: a desktop notification ("Claude Code needs sign-in", with the reason) when Claude usage
  stops loading because the login expired, was removed or was rejected. It fires once per loss and
  only after Claude had loaded successfully; toggle it in Settings › Notifications (on by default).

## [0.6.0] - 2026-12-01

### Added
- Claude: usage is also read from the newer `limits[]` field of the usage API, used when the
  legacy `five_hour` / `seven_day` windows are missing (the legacy fields still win when both
  are present).

### Fixed
- Changing the refresh interval in Settings now takes effect immediately; previously the timer
  kept the old interval until the app was restarted.

## [0.5.1] - 2026-11-28

### Fixed
- Claude: the panel and Settings now say *why* usage is not loading (no login found, no access
  token, missing scope, expired, rejected by the server) instead of a generic "Authentication
  required"; the reason is localized and follows the app language.
- Claude: Settings › Accounts no longer reports an expired or scope-less token as connected.
- Claude: the "% remaining" detail text rounds instead of truncating (34% used showed 65% left).

### Changed
- Claude: help text mentions `/login`; User-Agent updated to the current Claude Code version and
  the unused `Content-Type` header dropped from the usage request. HTTP 403 is treated like 401.
- Added a captured Claude usage payload (with the new `limits[]` / `spend` fields) as a test fixture.

## [0.5.0] - 2026-09-07

### Added
- MIT license, contributing guide and changelog.
- Unit test suite (`pytest`) for the provider parsers, the schedule evaluator and localization coverage.
- GitHub Actions CI running `pytest` (Python 3.10–3.12) and `ruff` on pushes and pull requests.
- Ubuntu autostart instructions in the README.

### Changed
- Applied `ruff` autofixes across the codebase (import order, modern typing); no behaviour change.

## [0.4.2] - 2026-09-07

### Changed
- Reverted the Copilot icon to the GitHub mark (0.4.1 shipped a robot-head glyph).
- Refreshed the usage-panel screenshot for the current layout.

## [0.4.1] - 2026-09-07

### Changed
- Replaced the Copilot icon (was the GitHub octocat) with a Copilot mark.

## [0.4.0] - 2026-09-07

### Fixed
- The Claude icon was two triangles rather than the Anthropic mark; replaced with the radial spark.
- Provider icons were invisible on dark themes (`currentColor` resolved to black when loaded as a pixbuf); they are now recolored to the theme foreground.
- Reset dates followed the system locale instead of the app language.

### Changed
- Usage panel: more card padding and contrast, tabular figures instead of a monospace value.
- Metrics with no data show a "No data for this plan" note at normal card height instead of an empty bar.
- Removed the unlabelled pace bar and the redundant in-window title; tightened vertical spacing.

## [0.3.0] - 2026-09-07

### Fixed
- Claude usage was stuck at 100%: the API reports `utilization` as a percentage, not a `0..1` fraction.
- Codex weekly usage was dropped: rate-limit windows are now classified by duration, not by primary/secondary position.
- Behind-schedule notifications repeated on every refresh because `resets_at` jitters between polls; timestamps within 5 minutes now count as the same window.

### Added
- AI spark tray icon, theme-aware (visible on dark panels).
- Tray label reads `AI <used>%` per visible provider.
- Tray menu lists each usage window with a progress bar and opens the panel on click; middle-click opens the panel.
- Panel shows consumed usage with an explicit "no data" state.

## [0.2.0] - 2026-04-16

- Initial public version: GNOME tray app tracking Claude, Codex, and GitHub Copilot usage.

[Unreleased]: https://github.com/jakubgrzywaczewski/ai-usage-gnome/compare/v0.8.1...HEAD
[0.8.1]: https://github.com/jakubgrzywaczewski/ai-usage-gnome/compare/v0.8.0...v0.8.1
[0.8.0]: https://github.com/jakubgrzywaczewski/ai-usage-gnome/compare/v0.7.0...v0.8.0
[0.7.0]: https://github.com/jakubgrzywaczewski/ai-usage-gnome/compare/v0.6.0...v0.7.0
[0.6.0]: https://github.com/jakubgrzywaczewski/ai-usage-gnome/compare/v0.5.1...v0.6.0
[0.5.1]: https://github.com/jakubgrzywaczewski/ai-usage-gnome/compare/v0.5.0...v0.5.1
[0.5.0]: https://github.com/jakubgrzywaczewski/ai-usage-gnome/compare/v0.4.2...v0.5.0
[0.4.2]: https://github.com/jakubgrzywaczewski/ai-usage-gnome/compare/v0.4.1...v0.4.2
[0.4.1]: https://github.com/jakubgrzywaczewski/ai-usage-gnome/compare/v0.4.0...v0.4.1
[0.4.0]: https://github.com/jakubgrzywaczewski/ai-usage-gnome/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/jakubgrzywaczewski/ai-usage-gnome/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/jakubgrzywaczewski/ai-usage-gnome/releases/tag/v0.2.0
