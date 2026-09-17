# AI Usage

[![CI](https://github.com/jakubgrzywaczewski/ai-usage-gnome/actions/workflows/ci.yml/badge.svg)](https://github.com/jakubgrzywaczewski/ai-usage-gnome/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Desktop tray application for tracking Claude, Codex, and GitHub Copilot usage limits on Windows
and GNOME Linux.

> [!NOTE]
> Windows support is currently in preview. Run from source while the packaged installer and
> code-signing pipeline are being prepared.

> [!IMPORTANT]
> The `rewrite/rust-tauri` branch contains the in-progress lightweight Rust/Tauri rewrite.
> Its architecture and migration constraints are documented in
> [`docs/architecture.md`](docs/architecture.md). The Python implementation remains in place
> until the rewrite reaches provider and data-migration parity.

## Screenshots

![Usage panel with per-window bars and reset times](screenshots/panel.png)

| Tray menu | Settings |
| --- | --- |
| ![Tray menu with per-window usage bars](screenshots/tray-menu.png) | ![Settings window, Accounts tab](screenshots/settings-accounts.png) |

## Features

- GNOME panel or Windows notification-area icon showing consumed usage per provider.
- Tray menu lists each usage window; the full panel shows progress bars and reset times. Clicking or middle-clicking the tray icon opens it directly.
- Claude tracking for 5-hour and 7-day usage windows.
- Codex tracking for 5-hour, weekly, spark, and credit usage.
- GitHub Copilot monthly quota tracking.
- Configurable refresh cadence, visible providers, and language (English / Polish).
- Desktop notifications for ahead/behind-schedule usage and early resets.
- Credentials stored in GNOME Keyring on Linux and Windows Credential Manager on Windows.
- Settings window with tabs for Accounts, Appearance, Notifications, Logs, and About.

## Requirements

### Windows

- Windows 10 or Windows 11
- Python 3.10+

The Qt frontend and Windows Credential Manager integration are installed automatically with the
Python package.

### Linux

- Ubuntu 22.04+ (or any Linux with GNOME / AppIndicator support)
- Python 3.10+
- System packages:

```bash
sudo apt install gir1.2-appindicator3-0.1 gir1.2-notify-0.7 \
    libsecret-1-dev python3-gi python3-gi-cairo gir1.2-gtk-3.0
```

## Install

Using a virtual environment is recommended on both platforms:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e .
```

On Linux:

```bash
pip install -e .
```

## Run

```bash
ai-usage
```

Or directly:

```bash
python -m ai_usage.main
```

### Develop the Rust/Tauri rewrite

Install Node.js, Rust, and the platform prerequisites from the Tauri documentation. On Windows,
Visual Studio must include the **Desktop development with C++** workload. Import the repository's
`.vsconfig` file in Visual Studio Installer to add it to an existing installation.

```powershell
npm install
npm run build
npm run tauri dev
```

The Tauri application starts without creating a WebView window. Click its notification-area icon
to create and open the usage panel.

### Build the Windows executable

Install the build dependency and create an unpacked application directory:

```powershell
.venv\Scripts\python -m pip install -e ".[build]"
.\tools\build_windows.ps1
```

The executable is written to `dist\AIUsage\AIUsage.exe`. The unpacked directory is intentional
for the preview build; an installer and code signing will be added after the runtime is validated
on clean Windows 10 and Windows 11 machines.

## Autostart (Ubuntu / GNOME)

Start the tray app automatically on login by adding a desktop entry:

```bash
mkdir -p ~/.config/autostart
cat > ~/.config/autostart/ai-usage.desktop <<EOF
[Desktop Entry]
Type=Application
Name=AI Usage
Comment=Tray app for Claude, Codex, and GitHub Copilot usage limits
Exec=$(command -v ai-usage)
Icon=ai-usage
Terminal=false
Categories=Utility;
X-GNOME-Autostart-enabled=true
EOF
```

`$(command -v ai-usage)` writes the full path, so it works regardless of your
login shell's `PATH`. To disable autostart later, delete the file or set
`X-GNOME-Autostart-enabled=false` (GNOME Tweaks › Startup Applications also
toggles it).

## Authentication

### Codex

1. Run `codex login` in your terminal.
2. The app detects `~/.codex/auth.json` automatically.

### Claude

1. Run `claude` in your terminal and complete sign-in.
2. The app detects `~/.claude/.credentials.json` automatically.

### GitHub Copilot

1. Open Settings > Accounts in the app.
2. Click "Sign in to GitHub".
3. Complete the device flow in your browser.
4. The token is stored in the operating system credential manager.

On Windows, Codex and Claude credentials are detected below `%USERPROFILE%\.codex` and
`%USERPROFILE%\.claude` unless their respective environment variables override those locations.

## Data Sources

- Codex: local CLI auth from `~/.codex/auth.json`, usage from the Codex API.
- Claude: local Claude Code OAuth from `~/.claude/.credentials.json`, usage from Anthropic's API.
- Copilot: GitHub device flow OAuth, usage from GitHub's internal Copilot API.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Tests and lint run in CI on every pull request.

## License

[MIT](LICENSE).

The OpenAI, Claude, and GitHub Copilot marks are used only to identify their respective services. All trademarks belong to their respective owners. This project is independent and not affiliated with OpenAI, Anthropic, or GitHub.
