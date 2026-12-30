#!/usr/bin/env bash
# PostToolUse hook: load-check the AutoHotkey script Claude just wrote or edited,
# and pass errors and warnings back as additional context. The script is never run.
#
# A file that another script includes is checked through that script. On its own it
# would report every class from a sibling file as an unassigned variable.
set -euo pipefail

input=$(cat)
# Every edit of any file gets here, so leave early and without starting jq.
[[ ${input,,} == *.ahk* ]] || exit 0

if ! command -v jq >/dev/null 2>&1; then
  echo "autohotkey plugin: jq is not installed, so .ahk edits are not checked." >&2
  exit 1
fi

file=$(jq -r '.tool_input.file_path // empty' <<<"${input}")
session=$(jq -r '.session_id // "none"' <<<"${input}")
if [[ ${file} == [A-Za-z]:* ]] && command -v cygpath >/dev/null 2>&1; then
  file=$(cygpath -u -- "${file}")
fi
# A .d.ahk file holds declarations for the language server, not a script.
[[ ${file,,} == *.ahk && ${file,,} != *.d.ahk && -f ${file} ]] || exit 0

here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)

report() {
  jq -n --arg context "$1" '{
    hookSpecificOutput: {hookEventName: "PostToolUse", additionalContext: $context}
  }'
}

# Print the first script in the file's folder or its parent that includes it.
includer_of() {
  local target=$1 dir base name pattern
  dir=$(dirname -- "${target}")
  base=$(basename -- "${target}")
  name=${base%.*}
  # shellcheck disable=SC2001 # the bracket expression does not fit ${//}
  base=$(sed 's/[][(){}.^$*+?|\\]/\\&/g' <<<"${base}")
  # shellcheck disable=SC2001
  name=$(sed 's/[][(){}.^$*+?|\\]/\\&/g' <<<"${name}")
  pattern="^[[:space:]]*#Include(Again)?[[:space:]]+(\\*i[[:space:]]+)?[\"']?(([^;\"']*[\\/])?${base}|<${name}>)[\"']?[[:space:]]*(;.*)?"$'\r?$'
  grep -liE -- "${pattern}" "${dir}"/*.ahk "${dir}"/../*.ahk 2>/dev/null |
    while IFS= read -r found; do
      [[ ${found} -ef ${target} ]] || { realpath -- "${found}" && break; }
    done
}

# Follow includes upward, at most three levels, to the script that gets started.
root=${file}
for _ in 1 2 3; do
  # shellcheck disable=SC2310 # no includer is a normal result
  next=$(includer_of "${root}") || true
  [[ -n ${next} && ! ${next} -ef ${file} ]] || break
  root=${next}
done

status=0
output=$("${here}/ahk-validate.sh" "${root}" 2>&1) || status=$?

via=""
[[ ${root} -ef ${file} ]] || via=" (checked through ${root}, which includes it)"

case ${status} in
0)
  [[ -n ${output} ]] || exit 0
  report "AutoHotkey loads ${file}${via}, with warnings:"$'\n'"${output}"
  ;;
1)
  report "AutoHotkey cannot load ${file}${via}:"$'\n'"${output}"
  ;;
*)
  # Say it once per session, not after every edit.
  marker="${TMPDIR:-/tmp}/autohotkey-hook-${UID}-${session//[^A-Za-z0-9_-]/}-${status}"
  [[ -e ${marker} ]] && exit 0
  : >"${marker}"
  report "The AutoHotkey load check did not work, so .ahk edits are unchecked. Tell the user. ${output}"
  ;;
esac
