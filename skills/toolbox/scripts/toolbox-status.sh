#!/usr/bin/env bash
# Report whether this shell is on the host or in a toolbox, then list containers.
set -euo pipefail

if [[ -f /run/.toolboxenv ]]; then
  name="$(sed -n 's/^name="\(.*\)"/\1/p' /run/.containerenv 2>/dev/null || true)"
  echo "context: inside toolbox container ${name:-unknown}"
  command -v host-spawn >/dev/null && echo "host-spawn: present" || echo "host-spawn: missing"
else
  echo "context: host"
  toolbox --version
  toolbox list
fi
