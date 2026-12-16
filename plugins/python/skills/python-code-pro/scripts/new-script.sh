#!/usr/bin/env bash
# new-script.sh: scaffold a stdlib-only Python one-off script to the
# python-code-pro standard (argparse, logging, main() -> int), plus a
# script-profile pyproject.toml so plain `scripts/check.sh` enforces the
# standard with no flags.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

usage() {
  cat <<'EOF'
Usage: new-script.sh [--stdout] [--no-config] <name>

Scaffold a stdlib-only Python script. <name> may be given with or without
the .py suffix. Refuses to overwrite an existing file.

Also writes a script-profile pyproject.toml (from assets/pyproject-script.toml)
next to the script, so Ruff and the selected type checker pick up the script settings.
Skipped when a ruff config is already discoverable in the target directory
or its parents. If that directory has project metadata without Ruff
settings, writes ruff.toml alongside it.

  --stdout     print to stdout instead of writing a file
  --no-config  do not write the script-profile pyproject.toml
EOF
}

to_stdout=0
write_config=1
name=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --stdout)
      to_stdout=1
      shift
      ;;
    --no-config)
      write_config=0
      shift
      ;;
    -h | --help)
      usage
      exit 0
      ;;
    --)
      shift
      break
      ;;
    -*)
      echo "error: unknown flag $1" >&2
      usage >&2
      exit 2
      ;;
    *)
      [[ -z ${name} ]] || {
        echo "error: only one name" >&2
        exit 2
      }
      name="$1"
      shift
      ;;
  esac
done
[[ -n ${name} ]] || {
  usage >&2
  exit 2
}

file="${name%.py}.py"
if [[ ${to_stdout} -eq 0 && -e ${file} ]]; then
  echo "error: ${file} already exists, refusing to overwrite" >&2
  exit 1
fi

template() {
  cat <<'EOF'
#!/usr/bin/env python3
"""One-line description of what this script does."""

from __future__ import annotations

import argparse
import logging
import sys

log = logging.getLogger(__name__)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-v", "--verbose", action="store_true", help="enable debug logging")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run the script."""
    args = parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )
    # TODO: implement
    log.info("done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
EOF
}

if [[ ${to_stdout} -eq 1 ]]; then
  template
else
  (
    set -C
    template >"${file}"
  )
  chmod +x "${file}"
  echo "wrote ${file}"
  if [[ ${write_config} -eq 1 ]]; then
    if ! python3 "${SCRIPT_DIR}/project_config.py" script-config "$(dirname -- "${file}")"; then
      rm -f -- "${file}"
      exit 1
    fi
  fi
fi
