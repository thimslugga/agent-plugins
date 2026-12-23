#!/usr/bin/env bats
# shellcheck disable=SC2030,SC2031 # Bats runs each test in its own subshell.

setup() {
  : "${BATS_TEST_DIRNAME:?Bats supplies the test directory}"
  : "${BATS_TEST_TMPDIR:?Bats supplies an isolated temporary directory}"
  installer="${BATS_TEST_DIRNAME}/../scripts/install-shellcheck.sh"
  export MOCK_BIN="${BATS_TEST_TMPDIR}/bin"
  export MOCK_LOG="${BATS_TEST_TMPDIR}/commands.log"
  export MOCK_SHELLCHECK="${BATS_TEST_TMPDIR}/shellcheck"
  export MOCK_OS='Linux'
  export MOCK_ARCH='x86_64'
  export MOCK_FAIL=''
  mkdir -p "${MOCK_BIN}" "${BATS_TEST_TMPDIR}/downloads"
  : >"${MOCK_LOG}"

  local tool
  local tool_path
  for tool in date cp tar xz mktemp mkdir install rm; do
    tool_path="$(command -v "${tool}")"
    ln -s "${tool_path}" "${MOCK_BIN}/${tool}"
  done
  cat >"${MOCK_SHELLCHECK}" <<'MOCK'
#!/bin/bash
printf '%s\n' 'ShellCheck - mock version'
MOCK
  cat >"${MOCK_BIN}/uname" <<'MOCK'
#!/bin/bash
case "$1" in
  -s) printf '%s\n' "${MOCK_OS}" ;;
  -m) printf '%s\n' "${MOCK_ARCH}" ;;
  *) exit 2 ;;
esac
MOCK
  cat >"${BATS_TEST_TMPDIR}/command" <<'MOCK'
#!/bin/bash
set -euo pipefail
name="${0##*/}"
printf '%s %s\n' "${name}" "$*" >>"${MOCK_LOG}"
[[ ${MOCK_FAIL} != "${name}" ]] || exit 42
case "${name}" in
  sudo) exec "$@" ;;
  curl | wget)
    while (($# > 0)); do
      case "$1" in
        --output | -O) cp "${MOCK_ARCHIVE}" "$2"; shift ;;
        *) ;;
      esac
      shift
    done
    ;;
  *) cp "${MOCK_SHELLCHECK}" "${MOCK_BIN}/shellcheck" ;;
esac
MOCK
  chmod +x "${MOCK_SHELLCHECK}" "${MOCK_BIN}/uname" \
    "${BATS_TEST_TMPDIR}/command"
  mock_command sudo
}

mock_command() {
  ln -s "${BATS_TEST_TMPDIR}/command" "${MOCK_BIN}/$1"
}

run_installer() {
  run env PATH="${MOCK_BIN}" HOME="${BATS_TEST_TMPDIR}/home with spaces" \
    TMPDIR="${BATS_TEST_TMPDIR}/downloads" /bin/bash "${installer}" "$@"
}

make_archive() {
  mkdir -p "${BATS_TEST_TMPDIR}/source/shellcheck-stable"
  cp "${MOCK_SHELLCHECK}" \
    "${BATS_TEST_TMPDIR}/source/shellcheck-stable/shellcheck"
  export MOCK_ARCHIVE="${BATS_TEST_TMPDIR}/shellcheck.tar.xz"
  tar -cJf "${MOCK_ARCHIVE}" -C "${BATS_TEST_TMPDIR}/source" shellcheck-stable
}

assert_downloads_clean() {
  local remaining
  remaining="$(ls -A "${BATS_TEST_TMPDIR}/downloads")"
  [[ -z ${remaining} ]]
}

@test "help succeeds without attempting installation" {
  run_installer --help
  [[ ${status} -eq 0 && ${output} == *Usage:* ]]
  [[ ! -s ${MOCK_LOG} ]]
}

@test "unexpected arguments fail before attempting installation" {
  run_installer unexpected
  [[ ${status} -ne 0 && ${output} == *'Unexpected arguments'* ]]
  [[ ! -s ${MOCK_LOG} ]]
}

@test "an existing ShellCheck is reported without installing" {
  cp "${MOCK_SHELLCHECK}" "${MOCK_BIN}/shellcheck"
  mock_command apt-get
  run_installer
  [[ ${status} -eq 0 && ${output} == *'already installed'* ]]
  [[ ${output} == *'mock version'* && ! -s ${MOCK_LOG} ]]
}

@test "Linux uses only apt-get when multiple managers are available" {
  mock_command apt-get
  mock_command dnf
  run_installer
  [[ ${status} -eq 0 && ${output} == *'mock version'* ]]
  local commands
  commands="$(<"${MOCK_LOG}")"
  [[ ${commands} == *'apt-get update'* ]]
  [[ ${commands} == *'apt-get install -y shellcheck'* ]]
  [[ ${commands} != *dnf* ]]
  if ((EUID != 0)); then
    [[ ${commands} == *'sudo apt-get'* ]]
  fi
}

@test "other Linux package managers install the correct package" {
  local manager
  local expected
  for manager in dnf yum zypper apk; do
    mock_command "${manager}"
    run_installer
    [[ ${status} -eq 0 && ${output} == *'mock version'* ]]
    case "${manager}" in
      dnf | yum) expected="${manager} install -y ShellCheck" ;;
      zypper) expected='zypper --non-interactive install ShellCheck' ;;
      apk) expected='apk add shellcheck' ;;
      *) return 1 ;;
    esac
    [[ $(<"${MOCK_LOG}") == *"${expected}"* ]]
    rm "${MOCK_BIN}/${manager}" "${MOCK_BIN}/shellcheck"
  done
}

@test "a package-manager failure stops installation" {
  mock_command apt-get
  mock_command dnf
  export MOCK_FAIL='apt-get'
  run_installer
  [[ ${status} -ne 0 && ${output} == *ERROR* ]]
  [[ $(<"${MOCK_LOG}") != *'apt-get install'* ]]
  [[ $(<"${MOCK_LOG}") != *dnf* ]]
}

@test "a non-root user without sudo gets an actionable error" {
  if ((EUID == 0)); then
    skip 'requires a non-root user'
  fi
  mock_command apk
  rm "${MOCK_BIN}/sudo"
  run_installer
  [[ ${status} -ne 0 && ${output} == *'requires root or sudo'* ]]
  [[ ! -s ${MOCK_LOG} ]]
}

@test "macOS uses Homebrew and never sudo" {
  export MOCK_OS='Darwin'
  mock_command brew
  run_installer
  [[ ${status} -eq 0 && ${output} == *'mock version'* ]]
  [[ $(<"${MOCK_LOG}") == 'brew install shellcheck' ]]
}

@test "macOS without Homebrew fails with an install hint" {
  export MOCK_OS='Darwin'
  run_installer
  [[ ${status} -ne 0 && ${output} == *https://brew.sh/* ]]
}

@test "Windows shells use winget" {
  export MOCK_OS='MINGW64_NT-10.0'
  mock_command winget
  run_installer
  [[ ${status} -eq 0 && ${output} == *'mock version'* ]]
  [[ $(<"${MOCK_LOG}") == 'winget install --id koalaman.shellcheck --exact '* ]]
}

@test "an unsupported operating system fails without installing" {
  export MOCK_OS='FreeBSD'
  run_installer
  [[ ${status} -ne 0 && ${output} == *'Unsupported operating system'* ]]
  [[ ! -s ${MOCK_LOG} ]]
}

@test "binary fallback supports curl and wget and cleans downloads" {
  make_archive
  local downloader
  for downloader in curl wget; do
    mock_command "${downloader}"
    run_installer
    [[ ${status} -eq 0 && ${output} == *'mock version'* ]]
    [[ ${output} == *'Add '*'/home with spaces/.local/bin to PATH'* ]]
    [[ -x ${BATS_TEST_TMPDIR}/home\ with\ spaces/.local/bin/shellcheck ]]
    [[ $(<"${MOCK_LOG}") == *shellcheck-stable.linux.x86_64.tar.xz* ]]
    assert_downloads_clean
    rm "${MOCK_BIN}/${downloader}"
  done
}

@test "binary fallback maps arm64 to the upstream aarch64 asset" {
  export MOCK_ARCH='arm64'
  make_archive
  mock_command curl
  run_installer
  [[ ${status} -eq 0 ]]
  [[ $(<"${MOCK_LOG}") == *shellcheck-stable.linux.aarch64.tar.xz* ]]
}

@test "failed downloads leave no installation or temporary files" {
  mock_command curl
  export MOCK_FAIL='curl'
  run_installer
  [[ ${status} -ne 0 && ${output} == *ERROR* ]]
  [[ ! -e ${BATS_TEST_TMPDIR}/home\ with\ spaces/.local/bin/shellcheck ]]
  assert_downloads_clean
}

@test "unsupported binary architectures fail before downloading" {
  export MOCK_ARCH='riscv64'
  mock_command curl
  run_installer
  [[ ${status} -ne 0 && ${output} == *'No binary fallback'* ]]
  [[ ! -s ${MOCK_LOG} ]]
}

@test "a missing downloader produces an actionable error and cleans up" {
  run_installer
  [[ ${status} -ne 0 && ${output} == *'requires curl or wget'* ]]
  assert_downloads_clean
}

@test "invalid archives fail without installing and clean up downloads" {
  export MOCK_ARCHIVE="${BATS_TEST_TMPDIR}/invalid.tar.xz"
  printf '%s\n' 'not an archive' >"${MOCK_ARCHIVE}"
  mock_command curl
  run_installer
  [[ ${status} -ne 0 && ${output} == *ERROR* ]]
  [[ ! -e ${BATS_TEST_TMPDIR}/home\ with\ spaces/.local/bin/shellcheck ]]
  assert_downloads_clean
}

@test "missing extraction tools fail before downloading" {
  mock_command curl
  rm "${MOCK_BIN}/xz"
  run_installer
  [[ ${status} -ne 0 && ${output} == *'requires xz'* ]]
  [[ ! -s ${MOCK_LOG} ]]
}
