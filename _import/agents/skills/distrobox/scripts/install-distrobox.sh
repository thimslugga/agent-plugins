#!/usr/bin/env bash
# Install or remove a stable 1.x distrobox release under a user prefix.
# Use when the host package (for example an rpm-ostree layer) lags upstream.
# Nothing is written outside the prefix. No sudo, no reboot.
#
# Usage:
#   install-distrobox.sh [-p PREFIX] [VERSION]    install (default: latest release)
#   install-distrobox.sh [-p PREFIX] -u [VERSION] uninstall
#   install-distrobox.sh -h
set -euo pipefail

repo="89luca89/distrobox"
prefix="${HOME}/.local"
uninstall=0

usage() {
  sed -n '2,9p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
}

while getopts 'p:uh' opt; do
  case "${opt}" in
    p) prefix="${OPTARG}" ;;
    u) uninstall=1 ;;
    h)
      usage
      exit 0
      ;;
    *)
      usage >&2
      exit 2
      ;;
  esac
done
shift $((OPTIND - 1))
version="${1:-latest}"

command -v curl >/dev/null || {
  echo "curl is required." >&2
  exit 1
}
command -v tar >/dev/null || {
  echo "tar is required." >&2
  exit 1
}

if [[ "${version}" == latest ]]; then
  version="$(curl -fsSL "https://api.github.com/repos/${repo}/releases/latest" |
    sed -n 's/.*"tag_name": *"\([^"]*\)".*/\1/p' | head -n1)"
  [[ -n "${version}" ]] || {
    echo "Could not resolve the latest release." >&2
    exit 1
  }
fi
case "${version}" in
  1.*) ;;
  *)
    echo "Refusing version '${version}': this script is for stable 1.x tags only." >&2
    exit 1
    ;;
esac

# Download into a fresh directory; never run anything from the current directory.
work="$(mktemp -d)"
trap 'rm -rf "${work}"' EXIT
echo "Fetching ${repo} ${version} ..."
curl -fsSL "https://github.com/${repo}/archive/refs/tags/${version}.tar.gz" |
  tar -xz -C "${work}" --strip-components=1

if ((uninstall)); then
  sh "${work}/uninstall" --prefix "${prefix}"
  echo "Removed distrobox files under ${prefix}."
  exit 0
fi

sh "${work}/install" --prefix "${prefix}"

hash -r
found="$(command -v distrobox || true)"
echo
echo "Installed ${version} to ${prefix}/bin."
echo "Resolved distrobox: ${found:-not on PATH}"
echo "Reported version:   $("${prefix}/bin/distrobox" --version 2>&1 | head -n1)"
echo "Note: some 1.x tags (1.8.2.6) still print the previous version string."
if [[ "${found}" != "${prefix}/bin/distrobox" ]]; then
  echo "Warning: ${prefix}/bin is not ahead of the existing distrobox on PATH." >&2
fi
