#!/usr/bin/env bash
# Tests for scripts/ahk-validate.sh and scripts/ahk-post-edit.sh. They need jq and
# a working interpreter: set AHK_EXE, and AHK_WINE where Wine is not on PATH.
# shellcheck disable=SC2312 # expect() checks the output of each command
set -euo pipefail

plugin=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
work=$(mktemp -d)
trap 'rm -rf -- "${work}"' EXIT
export TMPDIR=${work}
fails=0

hook() { # hook FILE: run the hook as Claude Code would
  jq -n --arg f "$1" '{session_id: "t", tool_input: {file_path: $f}}' |
    bash "${plugin}/scripts/ahk-post-edit.sh"
}

expect() { # expect NAME PATTERN OUTPUT: an empty PATTERN means no output at all
  if { [[ -z $2 && -z $3 ]]; } || { [[ -n $2 && $3 == *"$2"* ]]; }; then
    echo "ok    $1"
  else
    echo "FAIL  $1: wanted '$2', got: $3"
    fails=$((fails + 1))
  fi
}

mkdir -p "${work}/app/Lib" "${work}/with space"
printf 'MsgBox("hi")\n' >"${work}/good.ahk"
printf 'x := (1\n' >"${work}/bad.ahk"
printf 'y := neverSet + 1\n' >"${work}/warn.ahk"
printf '#Requires AutoHotkey v2.1-alpha.30\n' >"${work}/alpha.ahk"
printf 'MsgBox("hi")\n' >"${work}/with space/ok (1).ahk"
printf 'x := (1\n' >"${work}/notes.txt"
printf 'broken (\n' >"${work}/types.d.ahk"
printf '#Requires AutoHotkey v2.0\n#Include Base.ahk\n#Include <Kid>\nKid()\n' >"${work}/app/Main.ahk"
printf 'class Base {\n}\n' >"${work}/app/Base.ahk"
printf 'class Kid extends Base {\n}\n' >"${work}/app/Lib/Kid.ahk"

expect "valid script is silent" "" "$(hook "${work}/good.ahk")"
expect "load error is reported" 'Missing \")\"' "$(hook "${work}/bad.ahk")"
expect "warning is reported, no hang" "neverSet" "$(hook "${work}/warn.ahk")"
expect "version mismatch is reported" "requires AutoHotkey v2.1-alpha.30" "$(hook "${work}/alpha.ahk")"
expect "path with space and brackets" "" "$(hook "${work}/with space/ok (1).ahk")"
expect "other file types are ignored" "" "$(hook "${work}/notes.txt")"
expect "declaration files are ignored" "" "$(hook "${work}/types.d.ahk")"
expect "deleted file is ignored" "" "$(hook "${work}/gone.ahk")"
expect "library is checked through its includer" "" "$(hook "${work}/app/Lib/Kid.ahk")"
printf 'class Kid extends Base {\n    x := (1\n}\n' >"${work}/app/Lib/Kid.ahk"
expect "error in a library names the includer" "checked through" "$(hook "${work}/app/Lib/Kid.ahk")"

expect "missing interpreter is reported" "not found" "$(AHK_EXE=/nonexistent hook "${work}/good.ahk")"
expect "but only once per session" "" "$(AHK_EXE=/nonexistent hook "${work}/good.ahk")"
expect "missing Wine is reported by the validator" "Wine not found" \
  "$(AHK_WINE=no-such-wine bash "${plugin}/scripts/ahk-validate.sh" "${work}/good.ahk" 2>&1 || true)"

expect "a broken interpreter is not a script error" "interpreter failed" \
  "$(AHK_WINE=false bash "${plugin}/scripts/ahk-validate.sh" "${work}/good.ahk" 2>&1 || true)"

echo "${fails} failed"
((fails == 0))
