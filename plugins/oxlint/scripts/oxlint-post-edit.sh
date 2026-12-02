#!/usr/bin/env bash
# PostToolUse hook: lint the JavaScript or TypeScript file Claude just wrote or
# edited, and pass any findings back as additional context. These extensions are
# left to a TypeScript language server plugin, because Claude Code runs one
# language server per extension.
set -euo pipefail

command -v oxlint >/dev/null 2>&1 || exit 0
command -v jq >/dev/null 2>&1 || exit 0

file=$(jq -r '.tool_input.file_path // empty')
[[ -n ${file} && -f ${file} ]] || exit 0

case ${file} in
*/node_modules/*) exit 0 ;;
*.js | *.mjs | *.cjs | *.jsx | *.ts | *.mts | *.cts | *.tsx) ;;
*) exit 0 ;;
esac

# oxlint exits non-zero when it finds errors; the findings are still on stdout.
findings=$(oxlint --format=agent "${file}" 2>/dev/null) || true
[[ -n ${findings} ]] || exit 0

jq -n --arg file "${file}" --arg findings "${findings}" '{
  hookSpecificOutput: {
    hookEventName: "PostToolUse",
    additionalContext: ("oxlint reported these findings in " + $file + ":\n" + $findings)
  }
}'
