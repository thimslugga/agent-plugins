#!/usr/bin/env bash
# Report whether this shell is on the host or in a distrobox, then list containers.
set -euo pipefail

if [[ -n "${CONTAINER_ID:-}" ]]; then
  echo "context: inside distrobox ${CONTAINER_ID}"
  if command -v distrobox-host-exec >/dev/null; then
    echo "distrobox-host-exec: present"
  else
    echo "distrobox-host-exec: missing"
  fi
else
  echo "context: host"
  distrobox --version
  distrobox list
fi
