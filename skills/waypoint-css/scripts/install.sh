#!/bin/sh
set -eu

# Copy the bundled Waypoint framework into a project.
#
# Usage: sh install.sh <site-root>
#
# Result: <site-root>/waypoint/{dist,fonts,vendor,LICENSE,README.md}

if [ "$#" -ne 1 ] || [ -z "$1" ]; then
  printf '%s\n' 'Usage: sh install.sh <site-root>' >&2
  exit 2
fi

src=$(CDPATH='' cd "$(dirname "$0")/../assets/waypoint" 2>/dev/null && pwd) || {
  printf '%s\n' 'ERROR: assets/waypoint is missing next to this skill' >&2
  exit 1
}

dest="$1/waypoint"
mkdir -p -- "${dest}"
cp -R -- "${src}/dist" "${src}/fonts" "${src}/vendor" "${src}/LICENSE" "${src}/README.md" "${dest}/"

printf 'INFO: Waypoint copied to %s\n' "${dest}"
