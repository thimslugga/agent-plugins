#!/usr/bin/env bash
# Install or remove the clean-structure PostToolUse hook in a Claude Code
# settings file. Idempotent: running install twice adds nothing.
#
# Usage:
#   install-hook.sh                    install into ~/.claude/settings.json
#   install-hook.sh --project [DIR]    install into DIR/.claude/settings.json (default: cwd)
#   install-hook.sh --uninstall [...]  remove the hook from the chosen settings file
#   install-hook.sh --dry-run [...]    print the resulting JSON, write nothing
#   install-hook.sh --help
#
# The hook entry points at assets/structure-gate.sh by absolute path, resolved
# from this script's location, so the skill may live anywhere. A backup of the
# settings file is written beside it before any change.
set -euo pipefail

script_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
assets_dir=$(cd "${script_dir}/../assets" && pwd)
gate="${assets_dir}/structure-gate.sh"

mode="install"
dry_run=0
target=""

usage() { sed -n '2,13p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; }

die() { printf 'install-hook: %s\n' "$*" >&2; exit 1; }

while [[ $# -gt 0 ]]; do
  case "$1" in
    --project)
      shift
      dir="${1:-}"
      if [[ -n "${dir}" && "${dir}" != --* ]]; then shift; else dir="${PWD}"; fi
      target="${dir}/.claude/settings.json"
      ;;
    --uninstall) mode="uninstall"; shift ;;
    --dry-run) dry_run=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) die "unknown argument: $1 (try --help)" ;;
  esac
done

[[ -n "${target}" ]] || target="${HOME}/.claude/settings.json"
[[ -x "${gate}" ]] || die "hook script not found or not executable: ${gate}"
command -v python3 >/dev/null 2>&1 || die "python3 is required to merge JSON"

hook_cmd="bash ${gate}"

# Merge or remove the hook entry. Prints a status word ("added", "present",
# "removed", "absent") on the first line, then the new JSON.
output=$(python3 - "${target}" "${mode}" "${hook_cmd}" <<'PY'
import json, sys, os

path, mode, cmd = sys.argv[1:4]
MATCHER = "Edit|Write|MultiEdit"

settings = {}
if os.path.exists(path):
    with open(path) as f:
        raw = f.read().strip()
    if raw:
        try:
            settings = json.loads(raw)
        except json.JSONDecodeError as e:
            sys.exit(f"install-hook: {path} is not valid JSON: {e}")
    if not isinstance(settings, dict):
        sys.exit(f"install-hook: {path} does not contain a JSON object")

hooks = settings.setdefault("hooks", {})
post = hooks.setdefault("PostToolUse", [])

def is_ours(h):
    return h.get("type") == "command" and "structure-gate.sh" in h.get("command", "")

present = any(is_ours(h) for group in post for h in group.get("hooks", []))

if mode == "install":
    if present:
        status = "present"
    else:
        entry = {"type": "command", "command": cmd, "timeout": 30}
        for group in post:
            if group.get("matcher") == MATCHER:
                group.setdefault("hooks", []).append(entry)
                break
        else:
            post.append({"matcher": MATCHER, "hooks": [entry]})
        status = "added"
else:
    if not present:
        status = "absent"
    else:
        for group in post:
            group["hooks"] = [h for h in group.get("hooks", []) if not is_ours(h)]
        post[:] = [g for g in post if g.get("hooks")]
        status = "removed"
    if not post:
        hooks.pop("PostToolUse", None)
    if not hooks:
        settings.pop("hooks", None)

print(status)
print(json.dumps(settings, indent=2))
PY
)
status="${output%%$'\n'*}"
new_json="${output#*$'\n'}"

case "${status}" in
  added|present|removed|absent) ;;
  *) die "merge failed: ${status}" ;;
esac

if [[ ${dry_run} -eq 1 ]]; then
  printf '%s\n' "${new_json}"
  printf 'install-hook: dry run, %s would be %s in %s\n' "hook" "${status}" "${target}" >&2
  exit 0
fi

case "${status}" in
  present) printf 'install-hook: hook already present in %s\n' "${target}"; exit 0 ;;
  absent)  printf 'install-hook: hook not present in %s\n' "${target}"; exit 0 ;;
  *) ;;
esac

mkdir -p "$(dirname "${target}")"
if [[ -f "${target}" ]]; then
  backup="${target}.bak.$(date +%Y%m%d%H%M%S)"
  cp -p "${target}" "${backup}"
  printf 'install-hook: backup written to %s\n' "${backup}"
fi
printf '%s\n' "${new_json}" > "${target}"
printf 'install-hook: hook %s in %s\n' "${status}" "${target}"
if [[ "${status}" == "added" ]]; then
  printf 'install-hook: command: %s\n' "${hook_cmd}"
fi
