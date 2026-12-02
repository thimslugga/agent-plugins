#!/usr/bin/env bash
# PostToolUse hook: type-check the project that owns the JavaScript or
# TypeScript file Claude just wrote or edited, and pass the errors in that file
# back as additional context. The TypeScript 7 language server reports errors
# only when asked (pull diagnostics) and pushes empty lists, so Claude Code does
# not show them; this hook fills that gap.
set -euo pipefail

command -v jq >/dev/null 2>&1 || exit 0

file=$(jq -r '.tool_input.file_path // empty')
[[ -n ${file} && -f ${file} ]] || exit 0

case ${file} in
*/node_modules/*) exit 0 ;;
*.ts | *.tsx | *.mts | *.cts | *.js | *.jsx | *.mjs | *.cjs) ;;
*) exit 0 ;;
esac

# The nearest tsconfig.json above the file decides the project.
file=$(realpath -- "${file}")
project=$(dirname -- "${file}")
while [[ ! -f ${project}/tsconfig.json ]]; do
  [[ ${project} == / ]] && exit 0
  project=$(dirname -- "${project}")
done

# Prefer the project's own TypeScript, which may sit in a parent workspace.
tsc=""
dir=${project}
while [[ -z ${tsc} ]]; do
  if [[ -x ${dir}/node_modules/.bin/tsc ]]; then
    tsc=${dir}/node_modules/.bin/tsc
  elif [[ ${dir} == / ]]; then
    tsc=$(command -v tsc) || exit 0
  else
    dir=$(dirname -- "${dir}")
  fi
done

# tsc exits non-zero when it finds errors; the errors are still on stdout.
output=$(cd -- "${project}" && "${tsc}" --noEmit --pretty false -p tsconfig.json 2>&1) || true
[[ -n ${output} ]] || exit 0

# tsc prints paths relative to the project. Keep the errors that start with the
# edited file, together with their indented continuation lines.
relative=$(realpath --relative-to="${project}" -- "${file}")
in_file=$(awk -v prefix="${relative}(" '/^[^ ]/ { keep = (index($0, prefix) == 1) } keep' <<<"${output}")
total=$(grep -c ': error TS' <<<"${output}" || true)
mine=$(grep -c ': error TS' <<<"${in_file}" || true)
others=$((total - mine))

context=""
if ((mine > 0)); then
  context="tsc reported these errors in ${file}:"$'\n'"${in_file}"
fi
if ((others > 0)); then
  [[ -n ${context} ]] && context+=$'\n'
  context+="tsc also reported ${others} error(s) elsewhere in the project at ${project}."
fi
[[ -n ${context} ]] || exit 0

jq -n --arg context "${context}" '{
  hookSpecificOutput: {
    hookEventName: "PostToolUse",
    additionalContext: $context
  }
}'
