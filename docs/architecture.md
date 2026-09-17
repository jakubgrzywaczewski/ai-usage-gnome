# AI Usage — Rust + Tauri Architecture

Status: accepted, being implemented on the `rewrite/rust-tauri` branch  
Scope: Windows, Linux (KDE and GNOME), and eventually macOS  
Decision date: 2026-09-17

## 1. Goal

AI Usage is intended to be a lightweight application that runs primarily in the system tray. It
periodically retrieves Codex, Claude, and GitHub Copilot usage limits, displays the current state,
limit reset times, and notifications, without shipping a large GUI runtime to the user.

The current Python + GTK implementation runs on Linux, while a Python + PySide6 prototype
confirmed that the application works on Windows. However, the Qt package is approximately 113 MB
and would remain around 69 MB even after unused modules were removed. The target implementation
will therefore use neither Python nor Qt.

## 2. Core Principles

1. Application logic is implemented in Rust and does not require Python on the user's computer.
2. Tauri 2 provides the window, native tray icon, menus, notifications, and application packaging.
3. The window UI is shared across platforms and uses plain HTML, CSS, and TypeScript. A heavy
   frontend framework will not be introduced without a clear need.
4. The background process does not keep a WebView open continuously. The window is created only
   after the user clicks the icon and may be destroyed when closed.
5. Tokens and credentials never reach frontend code or `localStorage`.
6. Each operating system receives a separate artifact. The source code is shared; the executable
   is not.
7. Platform differences are contained in adapters and do not leak into provider logic.
8. The data format and behavior of the existing application are migrated, not redesigned from
   scratch.

## 3. Quality Goals

These budgets are acceptance criteria, not promises of exact results before the first build.

| Area | Goal |
| --- | --- |
| Windows package | No more than 20 MB, excluding the system WebView2 runtime |
| macOS package | No more than 20 MB per architecture |
| Linux package | No more than 25 MB, excluding system libraries |
| Background operation | No renderer process while the panel is closed |
| Startup | Tray icon available in less than one second |
| Refresh | Never blocks the UI thread |
| Security | Secrets stored only in the operating system credential store |
| Portability | One implementation of the domain and providers |

## 4. Target Platforms

### Windows

- Windows 10 and 11, initially x86-64;
- WebView2 in Evergreen mode;
- Windows Credential Manager;
- an NSIS or MSI installer;
- autostart in the current user's session;
- an optional ARM64 build after the x86-64 release stabilizes.

### Linux

- KDE Plasma and GNOME;
- X11 and Wayland to the extent supported by Tauri and the user's desktop environment;
- system-provided WebKitGTK;
- StatusNotifier/AppIndicator for the tray icon;
- Secret Service, including KWallet or GNOME Keyring, through a common interface;
- `.deb` and AppImage packages, with `.rpm` and Flatpak potentially added later.

### macOS

- macOS 10.15 or newer, with the option to raise the minimum after testing;
- Apple Silicon as the first target and Intel based on demand;
- system WebKit;
- macOS Keychain;
- a menu bar application that does not require a Dock icon;
- signed and notarized `.app`/`.dmg` packages.

## 5. Logical Architecture

```text
┌─────────────────────────────────────────────────────────────┐
│ Frontend: HTML + CSS + TypeScript                           │
│ Panel, settings, and logs; no tokens or provider logic      │
└──────────────────────────┬──────────────────────────────────┘
                           │ Tauri commands and events
┌──────────────────────────▼──────────────────────────────────┐
│ Application layer                                           │
│ RefreshCoordinator, scheduler, notifications, app state     │
└───────────────┬──────────────────────────────┬──────────────┘
                │                              │
┌───────────────▼────────────────┐ ┌───────────▼──────────────┐
│ Domain                         │ │ Providers                 │
│ Models, metrics, schedules,    │ │ Codex, Claude, Copilot    │
│ thresholds, state evaluation   │ │ HTTP and parsing          │
└───────────────┬────────────────┘ └───────────┬──────────────┘
                │                              │
┌───────────────▼──────────────────────────────▼──────────────┐
│ Infrastructure ports                                        │
│ SecretStore, SettingsStore, SnapshotStore, Notifier, Clock │
└───────────────┬─────────────────────────────────────────────┘
                │
┌───────────────▼─────────────────────────────────────────────┐
│ Platform adapters                                            │
│ Windows / Linux / macOS                                     │
└─────────────────────────────────────────────────────────────┘
```

### Domain

The domain layer has no knowledge of Tauri, the file system, HTTP, or a specific operating
system. It contains:

- `ProviderId`, `ProviderSnapshot`, `UsageMetric`, and authentication states;
- calculations for used and remaining limits;
- ahead/behind notification rules and early-reset detection;
- data validation and versioning;
- UI-independent value formatting.

### Providers

Every provider implements a shared contract:

```rust
#[async_trait]
pub trait UsageProvider: Send + Sync {
    fn id(&self) -> ProviderId;
    async fn auth_state(&self) -> Result<AuthState, ProviderError>;
    async fn refresh(&self, now: DateTime<Utc>) -> Result<ProviderSnapshot, ProviderError>;
}
```

Providers neither send notifications nor save settings. They return explicit domain errors,
which the application layer records in logs and presents to the user.

### Application Layer

`RefreshCoordinator` is responsible for:

- allowing only one refresh at a time;
- querying providers concurrently with individual timeouts;
- retaining the last successful result after a transient error;
- persisting snapshots;
- evaluating notifications only after the data has been persisted successfully;
- publishing one event that updates the tray and any visible window.

The scheduler runs in the Rust process. It does not depend on an open window or the JavaScript
event loop.

## 6. User Interface

The frontend consists of three views:

1. usage panel;
2. settings;
3. logs and application information.

The tray icon and its menu are native and are built by Rust/Tauri. The menu shows summary data,
and clicking it opens the panel. The frontend receives only a ready-to-render view model, for
example:

```ts
type UsageViewModel = {
  providers: ProviderViewModel[];
  lastRefreshAt: string | null;
  refreshing: boolean;
  lastError: string | null;
};
```

The frontend does not make direct requests to provider APIs. The allowed Tauri commands are small
and explicit: `get_state`, `refresh_now`, `get_settings`, `save_settings`,
`begin_copilot_login`, `sign_out`, and `get_logs`.

## 7. Authentication and Secrets

### Codex and Claude

The application uses existing CLI sessions. A dedicated `CliCredentialLocator` resolves paths
using the home directory and documented environment variables. Files are read-only; the
application never changes CLI configuration.

### GitHub Copilot

Authentication uses the device flow. Only `SecretStore` persists the token:

- Windows: Credential Manager;
- Linux: Secret Service;
- macOS: Keychain.

The Rust library will be selected only after integration testing on all three operating systems.
The `SecretStore` contract remains independent of the selected implementation.

## 8. Data and Migration

Settings and snapshots use versioned JSON. Storage locations follow platform conventions:

- Windows: `%LOCALAPPDATA%\ai-usage`;
- Linux: `$XDG_CONFIG_HOME/ai-usage` or `~/.config/ai-usage`;
- macOS: `~/Library/Application Support/ai-usage`.

On its first run, the Rust version attempts to read data from the Python version. The migration:

1. does not delete old files;
2. preserves visibility settings, language, and refresh interval;
3. ignores unknown fields;
4. writes the new schema version;
5. does not migrate secrets through files because they are read from the operating system
   credential store.

Logs are rotated, size-limited, and never contain tokens, authorization headers, or the complete
contents of CLI authentication files.

## 9. Proposed Project Layout

```text
ai-usage/
├── docs/
│   ├── architecture.md
│   └── adr/
├── src/                         # HTML, CSS, TypeScript
│   ├── index.html
│   ├── main.ts
│   └── styles.css
├── src-tauri/
│   ├── Cargo.toml
│   ├── tauri.conf.json
│   └── src/
│       ├── main.rs
│       ├── domain/
│       ├── application/
│       ├── providers/
│       ├── storage/
│       ├── platform/
│       │   ├── windows.rs
│       │   ├── linux.rs
│       │   └── macos.rs
│       └── commands/
├── tests/
│   └── fixtures/                # API responses with secrets removed
└── .github/workflows/
```

## 10. Dependencies and Selection Criteria

Every Rust dependency must have a functional justification. Prefer:

- Tauri 2 with only the required features;
- `serde`/`serde_json` for models and persistent data;
- `reqwest` with a single selected TLS backend;
- `tokio` only to the extent required by Tauri and HTTP;
- a time library with UTC support;
- a small platform-directory adapter;
- one audited mechanism for accessing operating system credential stores.

Do not add a database engine, React, a complete icon set, or telemetry. Cargo features must be
explicitly limited, while `cargo tree` and artifact size are monitored in CI.

## 11. Security

- CSP blocks remote scripts and untrusted sources.
- The frontend has no general access to the shell or file system.
- Every Tauri command has the smallest required permission scope.
- Provider API addresses are fixed or validated.
- External links open in the system browser.
- The device flow can be canceled and has a timeout.
- HTTP errors do not write sensitive headers to logs.
- An updater, if added, requires signed manifests.

## 12. Builds and CI

No single operating system is expected to build every artifact. GitHub Actions uses a matrix:

- `windows-latest`: tests and NSIS/MSI packages;
- `ubuntu-latest`: tests and Linux packages;
- `macos-latest`: tests, Apple Silicon/Intel builds, and a DMG.

Every job runs domain tests, provider tests against fixtures, linting, license checks, and artifact
size measurement. Exceeding an approved size budget requires an explicit architecture decision.
Signing and notarization use CI secrets exclusively.

## 13. Migration Plan

### Stage 1 — Behavior Contract

- freeze anonymized provider-response fixtures;
- test expected snapshots and schedules;
- document existing settings mappings.

### Stage 2 — Rust/Tauri Skeleton

- tray icon without a permanently open window;
- application state and scheduler;
- minimal panel with test data;
- first Windows size measurement.

### Stage 3 — Providers

- Codex;
- Claude;
- GitHub Copilot with device flow;
- contract tests against fixtures from the Python version.

### Stage 4 — System Adapters

- credential stores;
- notifications;
- autostart;
- data paths and settings migration.

### Stage 5 — Platform Releases

- Windows as the first production platform;
- Linux on KDE and GNOME;
- macOS after CI runs on an Apple runner and signing is configured.

The Python implementation remains until feature parity is achieved and migration tests pass. It
will not be removed merely because the Tauri skeleton starts successfully.

## 14. Open Decisions

The following decisions require short spikes and separate ADRs:

1. the specific library that provides Credential Manager, Secret Service, and Keychain access;
2. `rustls` or native TLS for the HTTP client;
3. destroying the window when closed versus retaining a hidden WebView;
4. AppImage or Flatpak as the primary general-purpose Linux format;
5. separate macOS builds or a universal artifact;
6. the update mechanism and update signing;
7. the minimum supported macOS version after initial testing.

## 15. Migration Definition of Done

The migration is complete when:

- all three providers have feature parity;
- settings and snapshots migrate without data loss;
- the Copilot token remains in the operating system credential store;
- contract tests pass on Windows, Linux, and macOS;
- a closed panel does not keep a renderer process running;
- packages fit within the approved size budgets;
- the application has signed Windows and macOS artifacts;
- installation documentation covers KDE, GNOME, Windows, and macOS.

## 16. Decision Sources

- [Tauri architecture](https://v2.tauri.app/concept/architecture/)
- [Tauri prerequisites](https://v2.tauri.app/start/prerequisites/)
- [Tauri system tray](https://v2.tauri.app/learn/system-tray/)
- [Tauri platform-specific configuration](https://v2.tauri.app/reference/config/)
- [Tauri macOS application bundle](https://v2.tauri.app/distribute/macos-application-bundle/)
- [Rust platform support](https://doc.rust-lang.org/rustc/platform-support.html)
