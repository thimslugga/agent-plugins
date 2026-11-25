#!/bin/bash
set -euo pipefail

# https://herdr.dev/tui/docs/quick-start/
# https://herdr.dev/tui/docs/how-to-work/
# https://herdr.dev/tui/docs/cli-reference/
# https://herdr.dev/tui/docs/session-state/
# https://herdr.dev/tui/docs/agent-skill/
# https://herdr.dev/agent-guide.md

# Install herdr first:
#   curl -fsSL https://herdr.dev/install.sh | sh
#   or https://github.com/herdrdev/herdr/releases -> ~/.local/bin/herdr
HERDR_BIN="$HOME/.local/bin/herdr"
[ -x "$HERDR_BIN" ] || { echo "herdr not found at $HERDR_BIN; install it first" >&2; exit 1; }

"$HERDR_BIN" channel set stable
# Keeps a compatible running server (and its panes) alive; no restart needed.
"$HERDR_BIN" update

#mkdir -p ~/.zfunc
#herdr completion zsh > ~/.zfunc/_herdr

# Config file: ~/.config/herdr/config.toml (herdr --default-config)
HERDR_CONFIG="${HOME}/.config/herdr/config.toml"
if [[ ! -e "${HERDR_CONFIG}" ]]; then
    mkdir -p "$(dirname "${HERDR_CONFIG}")"
    cat > "${HERDR_CONFIG}" <<'EOF'
# ~/.config/herdr/config.toml
onboarding = false
EOF
fi

loginctl enable-linger "$USER"

mkdir -p "$HOME/.config/systemd/user"
cat > "$HOME/.config/systemd/user/herdr.service" <<'EOF'
[Unit]
Description=Herdr TUI server
Documentation=https://herdr.dev
After=network-online.target network.target

[Service]
Type=simple
WorkingDirectory=%h/workspace
# Panes get this PATH; extend it with any other tool dirs your agents need.
Environment=PATH=%h/.local/bin:/usr/local/bin:/usr/bin:/bin
Environment=TERM=xterm-256color
ExecStart=%h/.local/bin/herdr server
ExecStop=%h/.local/bin/herdr server stop
Restart=on-failure
RestartSec=3

[Install]
WantedBy=default.target
EOF

systemctl --user daemon-reload
# Do not restart an already-running service: that ends all pane processes.
systemctl --user enable --now herdr.service
#systemctl --user status herdr.service

# Connect: herdr --remote <host>
