#!/bin/bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Persistent tmux server as a systemd user service, started at boot.
# Attach from a terminal with:
#   tmux -S "/run/user/$(id -u)/tmux-main.sock" new-session -A -s "$(id -un)@$(hostname)"

TMUX_BIN=/usr/bin/tmux
[ -x "${TMUX_BIN}" ] || { echo "tmux not found at ${TMUX_BIN}; install it first" >&2; exit 1; }

loginctl enable-linger "${USER}"

mkdir -p "${HOME}/.config/systemd/user"
cat > "${HOME}/.config/systemd/user/tmux.service" <<'EOF'
[Unit]
Description=tmux persistent server
Documentation=man:tmux(1)

[Service]
# oneshot+RemainAfterExit: terminals attach with `new-session -A` on the same socket, so
# a server/session may already exist (and live outside this unit's cgroup). ExecStart then
# exits 0 without forking, which Type=forking would treat as "daemon gone" and go inactive.
# ExecReload is the same idempotent command: `systemctl --user reload` recreates a dead server
# inside the unit's cgroup without ever killing anything (unlike restart, whose ExecStop kills it).
Type=oneshot
RemainAfterExit=yes
# Trailing ':' in the has-session target: without it tmux parses the '.' of a dotted hostname as
# the window.pane separator and the exact-match lookup fails.
ExecStart=/bin/sh -c '/usr/bin/tmux -S /run/user/%U/tmux-main.sock has-session -t =%u@%H: 2>/dev/null || exec /usr/bin/tmux -S /run/user/%U/tmux-main.sock new-session -d -s %u@%H'
ExecReload=/bin/sh -c '/usr/bin/tmux -S /run/user/%U/tmux-main.sock has-session -t =%u@%H: 2>/dev/null || exec /usr/bin/tmux -S /run/user/%U/tmux-main.sock new-session -d -s %u@%H'
ExecStop=-/usr/bin/tmux -S /run/user/%U/tmux-main.sock kill-server
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
EOF

systemctl --user daemon-reload
# Do not restart a running service: ExecStop kills the server and every session.
systemctl --user enable --now tmux.service
#systemctl --user status tmux.service
