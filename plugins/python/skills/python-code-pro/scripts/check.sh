#!/usr/bin/env bash
# check.sh: lint + format-check (+ typecheck) Python code to the python-code-pro
# standard. Exit 0 clean, 1 findings, 2 tooling/usage error.
set -euo pipefail

usage() {
  cat <<'EOF'
Usage: check.sh [--script] [--ty | --pyrefly | --mypy | --no-typecheck] [path ...]

  --script        use script defaults where Ruff has no project settings;
                  skip type checking unless a checker is explicitly selected
  --ty            run ty explicitly
  --pyrefly       run Pyrefly explicitly
  --mypy          run mypy explicitly (strict when there is no mypy config)
  --no-typecheck  skip type checking (--no-mypy is a compatibility alias)
  path ...        files/dirs to check (default: .)

Auto mode uses the nearest configured checker for each target. When both are
configured together it prefers ty, then Pyrefly, then mypy (the first one installed).
Requires ruff on PATH (uv tool install ruff / pipx install ruff).
EOF
}

profile="project"
checker="auto"
paths=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --script)
      profile="script"
      shift
      ;;
    --ty | --pyrefly | --mypy)
      checker="${1#--}"
      shift
      ;;
    --no-typecheck | --no-mypy)
      checker="off"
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
ruff check --no-fix --no-fix-only -- "${paths[@]}" || status=$?
((status < 2)) || exit "${status}"
format_status=0
ruff format --check -- "${paths[@]}" || format_status=$?
((format_status < 2)) || exit "${format_status}"
((format_status == 0)) || status=1

if [[ ${checker} == "off" || (${profile} == "script" && ${checker} == "auto") ]]; then
  echo "typecheck: skipped by option"
else
  type_status=0
  python3 "${script_dir}/project_config.py" typecheck "${checker}" "${paths[@]}" || type_status=$?
  ((type_status < 2)) || exit "${type_status}"
  ((type_status == 0)) || status=1
fi

if ((status == 0)); then
  echo "check: clean"
fi
exit "${status}"
