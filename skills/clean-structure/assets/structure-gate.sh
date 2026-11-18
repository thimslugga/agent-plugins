#!/usr/bin/env bash
# PostToolUse hook: run the project's own size/complexity gate on the file the
# agent just edited and feed any diagnostics back into the conversation.
#
# Reads the hook payload on stdin, finds tool_input.file_path, picks a tool by
# extension, and runs it ONLY if the tool is installed and the project has a
# configuration for it. Exit 2 returns stderr to the agent; exit 0 is silent.
# Layer rules (import-linter, depcruise, depguard) need whole-package context
# and are left to pre-commit and CI.
set -u

payload=$(cat)

json_field() {
  printf '%s' "${payload}" | python3 -c '
import json, sys
try:
    d = json.load(sys.stdin)
except Exception:
    sys.exit(0)
for key in sys.argv[1].split("."):
    d = d.get(key, {}) if isinstance(d, dict) else {}
print(d if isinstance(d, str) else "")
' "$1" 2>/dev/null
}

file=$(json_field tool_input.file_path)
[[ -n "${file}" && -f "${file}" ]] || exit 0

cwd=$(json_field cwd)
if [[ -n "${cwd}" ]]; then
  cd "${cwd}" 2>/dev/null || exit 0
fi

# Walk up from the file to find a project root holding one of the markers.
find_up() {
  local dir marker
  dir=$(dirname "${file}")
  while [[ "${dir}" != "/" ]]; do
    for marker in "$@"; do
      if [[ -e "${dir}/${marker}" ]]; then
        printf '%s' "${dir}"
        return 0
      fi
    done
    dir=$(dirname "${dir}")
  done
  return 1
}

# ESLint 9 has no line-oriented formatter in core; flatten its JSON output.
eslint_lines() {
  python3 -c '
import json, sys
try:
    results = json.load(sys.stdin)
except Exception:
    sys.exit(0)
for r in results:
    for m in r.get("messages", []):
        print("%s:%s:%s: %s %s" % (r["filePath"], m.get("line", 0), m.get("column", 0), m.get("ruleId") or "error", m.get("message", "")))
'
}

out=""
root=""
case "${file}" in
  *.py)
    command -v ruff >/dev/null 2>&1 || exit 0
    root=$(find_up ruff.toml .ruff.toml pyproject.toml) || exit 0
    # Only the structure codes, so this hook never duplicates the project's full lint.
    out=$(cd "${root}" && ruff check --quiet --output-format concise \
      --select C901,PLR0911,PLR0912,PLR0913,PLR0915 "${file}" 2>&1)
    ;;
  *.js|*.mjs|*.cjs|*.ts|*.mts|*.cts|*.jsx|*.tsx|*.html|*.htm)
    # Oxlint first when the project has a config for it; it covers the same
    # size and complexity rules and runs in milliseconds. HTML goes to ESLint.
    if [[ "${file}" != *.htm* ]] && root=$(find_up .oxlintrc.json oxlintrc.json); then
      oxlint_bin="${root}/node_modules/.bin/oxlint"
      [[ -x "${oxlint_bin}" ]] || oxlint_bin=$(command -v oxlint 2>/dev/null) || oxlint_bin=""
      if [[ -n "${oxlint_bin}" ]]; then
        out=$(cd "${root}" && "${oxlint_bin}" --format unix "${file}" 2>/dev/null \
          | grep -E 'complexity|max-(depth|params|statements|lines|nested-callbacks|classes-per-file)' || true)
      fi
    fi
    if [[ -z "${out}" ]]; then
      root=$(find_up eslint.config.js eslint.config.mjs eslint.config.cjs eslint.config.ts .eslintrc.json .eslintrc.cjs .eslintrc.js) || exit 0
      eslint_bin="${root}/node_modules/.bin/eslint"
      [[ -x "${eslint_bin}" ]] || eslint_bin=$(command -v eslint 2>/dev/null) || exit 0
      out=$(cd "${root}" && "${eslint_bin}" --format json --no-warn-ignored "${file}" 2>/dev/null | eslint_lines || true)
    fi
    ;;
  *.css|*.scss|*.sass|*.less)
    root=$(find_up .stylelintrc .stylelintrc.json .stylelintrc.yml .stylelintrc.yaml .stylelintrc.js .stylelintrc.cjs .stylelintrc.mjs stylelint.config.js stylelint.config.cjs stylelint.config.mjs) || exit 0
    stylelint_bin="${root}/node_modules/.bin/stylelint"
    [[ -x "${stylelint_bin}" ]] || stylelint_bin=$(command -v stylelint 2>/dev/null) || exit 0
    # Stylelint prints its report on stderr.
    out=$(cd "${root}" && "${stylelint_bin}" --formatter unix "${file}" 2>&1 || true)
    ;;
  *.rb)
    command -v rubocop >/dev/null 2>&1 || exit 0
    root=$(find_up .rubocop.yml) || exit 0
    out=$(cd "${root}" && rubocop --only Metrics --format emacs "${file}" 2>/dev/null || true)
    ;;
  *.go)
    command -v golangci-lint >/dev/null 2>&1 || exit 0
    root=$(find_up .golangci.yml .golangci.yaml .golangci.toml) || exit 0
    pkg=$(dirname "${file}")
    out=$(cd "${root}" && golangci-lint run --enable-only gocyclo,gocognit,funlen,nestif "${pkg}" 2>&1)
    ;;
  *.rs)
    command -v cargo >/dev/null 2>&1 || exit 0
    root=$(find_up clippy.toml) || exit 0
    out=$(cd "${root}" && cargo clippy --quiet --message-format short 2>&1 \
      | grep -E 'too_many_(lines|arguments)|cognitive_complexity|excessive_nesting' || true)
    ;;
  *) exit 0 ;;
esac

# Keep only findings for the edited file, and only the first few.
base=$(basename "${file}")
out=$(printf '%s\n' "${out}" | grep -F -- "${base}" | head -15 || true)
[[ -z "${out}" ]] && exit 0

{
  echo "Structure gate: the file you just edited fails structure limits."
  echo "Apply the clean-structure tests: one responsibility, one concern family, one level of abstraction. Extract lower-rung lines into named helpers; move presentation and behaviour out of markup."
  echo
  printf '%s\n' "${out}"
} >&2
exit 2
