#!/usr/bin/env bash
# Load-check an AutoHotkey v2 script without running it.
#
#   ahk-validate.sh FILE
#
# Prints errors and warnings. Exit status: 0 loads (warnings may be printed),
# 1 does not load, 3 no working interpreter, 4 timed out, 64 usage error.
#
# Environment:
#   AHK_EXE      path to AutoHotkey64.exe, when it is not in a standard place
#   AHK_WINE     command that runs Windows programs on Linux and macOS (default: wine)
#   AHK_TIMEOUT  seconds to wait (default: 30)
set -euo pipefail

if [[ $# -ne 1 || ! -f $1 ]]; then
  echo "usage: ahk-validate.sh FILE" >&2
  exit 64
fi

here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)

# windows: Git Bash, MSYS2 or Cygwin. wsl: Windows programs run directly.
if command -v cygpath >/dev/null 2>&1; then
  platform=windows
elif [[ -n ${WSL_DISTRO_NAME:-} ]]; then
  platform=wsl
else
  platform=wine
fi

to_win() {
  local path
  case ${platform} in
  windows) cygpath -w -- "$1" ;;
  wsl) wslpath -w -- "$1" ;;
  *)
    path=$(realpath -- "$1")
    printf 'Z:%s\n' "${path//\//\\}"
    ;;
  esac
}

find_exe() {
  local dir
  local -a dirs=()
  if [[ -n ${AHK_EXE:-} ]]; then
    if [[ -f ${AHK_EXE} ]]; then printf '%s\n' "${AHK_EXE}"; fi
    return
  fi
  case ${platform} in
  windows)
    dirs+=("$(cygpath -u "${PROGRAMFILES:-C:\\Program Files}")/AutoHotkey/v2")
    [[ -n ${LOCALAPPDATA:-} ]] && dirs+=("$(cygpath -u "${LOCALAPPDATA}")/Programs/AutoHotkey/v2")
    ;;
  wsl) dirs+=("/mnt/c/Program Files/AutoHotkey/v2") ;;
  *) dirs+=("${WINEPREFIX:-${HOME}/.wine}/drive_c/Program Files/AutoHotkey/v2") ;;
  esac
  for dir in "${dirs[@]}"; do
    if [[ -f ${dir}/AutoHotkey64.exe ]]; then
      printf '%s\n' "${dir}/AutoHotkey64.exe"
      return
    fi
  done
}

exe=$(find_exe)
if [[ -z ${exe} ]]; then
  echo "AutoHotkey v2 not found. Install it, or set AHK_EXE to AutoHotkey64.exe." >&2
  exit 3
fi

command=("${exe}")
if [[ ${platform} == wine ]]; then
  if ! command -v "${AHK_WINE:-wine}" >/dev/null 2>&1; then
    echo "Wine not found. Install it, or set AHK_WINE to a command that runs Windows programs." >&2
    exit 3
  fi
  command=("${AHK_WINE:-wine}" "$(to_win "${exe}")")
  export WINEDEBUG="${WINEDEBUG:--all}"
fi

include=$(to_win "${here}/warn-stdout.ahk")
script=$(to_win "$1")
status=0
# Git Bash would rewrite the /switches into paths without these two variables.
output=$(MSYS_NO_PATHCONV=1 MSYS2_ARG_CONV_EXCL='*' timeout "${AHK_TIMEOUT:-30}" \
  "${command[@]}" /ErrorStdOut=UTF-8 /include "${include}" /validate "${script}" 2>&1 </dev/null) || status=$?
output=${output//$'\r'/}
[[ -n ${output} ]] && printf '%s\n' "${output}"

case ${status} in
0) exit 0 ;;
2) exit 1 ;; # AutoHotkey's own status for a script that does not load
124)
  echo "Timed out. The script may set #Warn to MsgBox, which waits for a click." >&2
  exit 4
  ;;
*)
  echo "The interpreter failed with exit status ${status}." >&2
  exit 3
  ;;
esac
