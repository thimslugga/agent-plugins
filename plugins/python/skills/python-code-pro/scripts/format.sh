#!/usr/bin/env bash
# format.sh: auto-fix (ruff check --fix) and format (ruff format) Python code.
# Always run this last; never hand-format around its output.
set -euo pipefail

usage() {
  cat <<'EOF'
Usage: format.sh [--script] [path ...]

  --script   use the one-off script defaults where Ruff has no project settings
  path ...   files/dirs to format (default: .)
EOF
}

profile="project"
paths=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --script)
      profile="script"
      shift
      ;;
    -h | --help)
      usage
      exit 0
      ;;
    --)
      shift
      paths+=("$@")
      break
      ;;
    -*)
      echo "error: unknown flag $1" >&2
      usage >&2
      exit 2
      ;;
    *)
      paths+=("$1")
      shift
      ;;
  esac
done
[[ ${#paths[@]} -gt 0 ]] || paths=(".")
for target in "${paths[@]}"; do
  [[ -e ${target} ]] || {
    echo "error: path not found: ${target}" >&2
    exit 2
  }
done

if ! command -v ruff >/dev/null 2>&1; then
  echo "error: ruff not found on PATH (uv tool install ruff)" >&2
  exit 2
fi

script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
if [[ ${profile} == "script" ]]; then
  # Create pyproject.toml from the script template where no Ruff config applies.
  python3 "${script_dir}/project_config.py" script-config "${paths[@]}" >&2 || exit 2
fi

status=0
ruff check --fix --no-fix-only -- "${paths[@]}" || status=$?
((status < 2)) || exit "${status}"
ruff format -- "${paths[@]}" || exit "$?"
exit "${status}"
