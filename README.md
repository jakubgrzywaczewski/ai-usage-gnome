# AI Usage

[![CI](https://github.com/jakubgrzywaczewski/ai-usage-gnome/actions/workflows/ci.yml/badge.svg)](https://github.com/jakubgrzywaczewski/ai-usage-gnome/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

GNOME tray application for tracking Claude, Codex, and GitHub Copilot usage limits on Linux.

## Screenshots

![Usage panel with per-window bars and reset times](screenshots/panel.png)

| Tray menu | Settings |
| --- | --- |
| ![Tray menu with per-window usage bars](screenshots/tray-menu.png) | ![Settings window, Accounts tab](screenshots/settings-accounts.png) |

## Features

- GNOME system tray icon showing consumed usage per provider (`AI Claude 18% Codex 28%`).
- Tray menu lists each usage window with a progress bar; click a row or the panel item to open the full usage panel. Middle-clicking the tray icon opens it directly.
- Claude tracking for 5-hour and 7-day usage windows.
- Codex tracking for 5-hour, weekly, spark, and credit usage.
- GitHub Copilot monthly quota tracking.
- Configurable refresh cadence, visible providers, and language (English / Polish).
- Desktop notifications for ahead/behind-schedule usage and early resets.
- Credentials stored securely in GNOME Keyring via libsecret.
- Settings window with tabs for Accounts, Appearance, Notifications, Logs, and About.

## Requirements

- Ubuntu 22.04+ (or any Linux with GNOME / AppIndicator support)
- Python 3.10+
- System packages:

```bash
sudo apt install gir1.2-appindicator3-0.1 gir1.2-notify-0.7 \
    libsecret-1-dev python3-gi python3-gi-cairo gir1.2-gtk-3.0
```

## Install

Ubuntu 23.04 and newer refuse `pip install` into the system Python
(`error: externally-managed-environment`, PEP 668). Install the app into its own
virtual environment that can see the system PyGObject and pycairo:

```bash
sudo apt install python3-venv
python3 -m venv --system-site-packages ~/.local/share/ai-usage/venv
~/.local/share/ai-usage/venv/bin/pip install .
mkdir -p ~/.local/bin
ln -sf ~/.local/share/ai-usage/venv/bin/ai-usage ~/.local/bin/ai-usage
```

Keep `--system-site-packages`: without it pip tries to build PyGObject and pycairo
from source, which needs a compiler and the GTK development headers. If
`~/.local/bin` did not exist before, log out and back in so it is on your `PATH`.

To update after `git pull`, run the `pip install .` line again. For development
from a checkout, see [CONTRIBUTING.md](CONTRIBUTING.md).

## Run

```bash
ai-usage
```

Or directly:

```bash
python -m ai_usage.main
```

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
4. The token is stored in GNOME Keyring.

## Data Sources

- Codex: local CLI auth from `~/.codex/auth.json`, usage from the Codex API.
- Claude: local Claude Code OAuth from `~/.claude/.credentials.json`, usage from Anthropic's API.
- Copilot: GitHub device flow OAuth, usage from GitHub's internal Copilot API.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Tests and lint run in CI on every pull request.

## License

[MIT](LICENSE).

The OpenAI, Claude, and GitHub Copilot marks are used only to identify their respective services. All trademarks belong to their respective owners. This project is independent and not affiliated with OpenAI, Anthropic, or GitHub.
