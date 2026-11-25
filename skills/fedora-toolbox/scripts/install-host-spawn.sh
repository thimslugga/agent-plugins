#!/bin/bash
set -euo pipefail

# Install host-spawn to /usr/local/bin. Run inside a toolbox/distrobox container.
# Usage: install-host-spawn.sh [VERSION]   (default: latest)

if [[ ! -f /run/.toolboxenv && ! -f /run/.containerenv ]]; then
  echo "Run this inside a container, not on the host." >&2
  exit 1
fi

version="${1:-latest}"
arch="$(uname -m)"
case "${arch}" in
  x86_64 | aarch64 | armv7 | i686 | riscv64 | loongarch64) ;;
  *) echo "Unsupported architecture: ${arch}" >&2; exit 1 ;;
esac

if [[ "${version}" == latest ]]; then
  url="https://github.com/1player/host-spawn/releases/latest/download/host-spawn-${arch}"
else
  url="https://github.com/1player/host-spawn/releases/download/${version}/host-spawn-${arch}"
fi

tmp="$(mktemp)"
trap 'rm -f "$tmp"' EXIT
curl -fsSL -o "${tmp}" "${url}"
sudo install -m 0755 "${tmp}" /usr/local/bin/host-spawn
host-spawn --version 2>/dev/null || true
echo "Installed /usr/local/bin/host-spawn. Test: host-spawn uname -a"
