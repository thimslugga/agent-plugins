#!/usr/bin/env bats
# shellcheck disable=SC2030,SC2031 # Bats isolates tests and reruns setup for each.

setup() {
  bats_require_minimum_version 1.7.0
  installer="${BATS_TEST_DIRNAME:?}/../scripts/install-browser39"
  mock_bin="${BATS_TEST_TMPDIR:?}/bin"
  install_dir="${BATS_TEST_TMPDIR}/install with spaces"
  mkdir -p "${mock_bin}"
  ln -s "${BATS_TEST_DIRNAME}/fixtures/mock-command" "${mock_bin}/curl"
  ln -s "${BATS_TEST_DIRNAME}/fixtures/mock-command" "${mock_bin}/uname"
  export PATH="${mock_bin}:${PATH}"
  export BROWSER39_INSTALL_DIR="${install_dir}"
  export BROWSER39_VERSION=latest BROWSER39_REPO=alejandroqh/browser39
  export VERBOSE=0 QUIET=0 NO_COLOR=1
  export MOCK_CURL_LOG="${BATS_TEST_TMPDIR}/curl.log"
  export MOCK_OS=Linux MOCK_ARCH=x86_64 MOCK_CURL_EXIT=0 MOCK_BINARY_EXIT=0
  export MOCK_SIGNAL=''
  export MOCK_LATEST_URL=https://github.com/alejandroqh/browser39/releases/tag/v1.8.0
}

@test "help prints to stdout without platform detection or network access" {
  rm "${mock_bin}/uname"
  printf '%s\n' '#!/usr/bin/env bash' 'exit 99' >"${mock_bin}/uname"
  chmod +x "${mock_bin}/uname"
  run --separate-stderr "${installer}" --help
  [[ ${status} == 0 && ${output} == Usage:* && -z ${stderr} ]]
  [[ ! -e ${MOCK_CURL_LOG} ]]
  run "${installer}" -h
  [[ ${status} == 0 && ${output} == Usage:* ]]
}

@test "invalid arguments fail with status 2 before network access" {
  local args
  for args in --version --dir --unknown unexpected; do
    run "${installer}" "${args}"
    [[ ${status} == 2 && ${output} == *ERROR* ]]
  done
  run "${installer}" --dir ''
  [[ ${status} == 2 ]]
  run "${installer}" --version --force
  [[ ${status} == 2 ]]
  run "${installer}" -- unexpected
  [[ ${status} == 2 ]]
  [[ ! -e ${MOCK_CURL_LOG} && ! -e ${install_dir} ]]
}

@test "CLI overrides environment and dry run writes no files or downloads" {
  export BROWSER39_VERSION=v0.0.1
  run --separate-stderr "${installer}" --version 1.8.0 \
    --dir "${BATS_TEST_TMPDIR}/override" --dry-run
  [[ ${status} == 0 && -z ${stderr} ]]
  [[ ${output} == *'@v1.8.0 (browser39-linux-x64)'* ]]
  [[ ${output} == *"${BATS_TEST_TMPDIR}/override/browser39"* ]]
  [[ ! -e ${MOCK_CURL_LOG} && ! -e ${BATS_TEST_TMPDIR}/override ]]
}

@test "latest resolution uses the redirect and rejects unexpected URLs" {
  run "${installer}" --dry-run
  [[ ${status} == 0 && ${output} == *'@v1.8.0'* ]]
  [[ ! -e ${install_dir} ]]
  export MOCK_LATEST_URL=https://github.com/alejandroqh/browser39/releases
  run "${installer}" --dry-run
  [[ ${status} != 0 && ${output} == *'unexpected latest release URL'* ]]
  export MOCK_LATEST_URL=https://github.com/alejandroqh/browser39/releases/tag/
  run "${installer}" --dry-run
  [[ ${status} != 0 && ${output} == *'could not resolve latest release tag'* ]]
}

@test "platform aliases select the published macOS and Windows assets" {
  export MOCK_OS=Darwin MOCK_ARCH=arm64
  run "${installer}" --dry-run --version v1.8.0
  [[ ${status} == 0 && ${output} == *'browser39-macos-arm64'* ]]
  export MOCK_OS=MINGW64_NT MOCK_ARCH=amd64
  run "${installer}" --dry-run --version v1.8.0
  [[ ${status} == 0 && ${output} == *'browser39-windows-x64.exe'* ]]
  [[ ${output} == *'/browser39.exe'* ]]
  export MOCK_OS=Linux MOCK_ARCH=aarch64
  run "${installer}" --dry-run --version v1.8.0
  [[ ${status} == 0 && ${output} == *'browser39-linux-arm64'* ]]
}

@test "unsupported platforms fail before network access" {
  export MOCK_OS=FreeBSD
  run "${installer}" --dry-run
  [[ ${status} != 0 && ${output} == *'unsupported OS'* ]]
  export MOCK_OS=Linux MOCK_ARCH=riscv64
  run "${installer}" --dry-run
  [[ ${status} != 0 && ${output} == *'unsupported arch'* ]]
  export MOCK_OS=MSYS_NT MOCK_ARCH=arm64
  run "${installer}" --dry-run
  [[ ${status} != 0 && ${output} == *'no windows arm64 release'* ]]
  [[ ! -e ${MOCK_CURL_LOG} ]]
}

@test "successful installation verifies the binary and removes staging files" {
  run --separate-stderr "${installer}" --version v1.8.0
  [[ ${status} == 0 && ${output} == 'browser39 fixture' ]]
  [[ ${stderr} == *INFO* && ${stderr} == *WARN* ]]
  [[ -x ${install_dir}/browser39 ]]
  local files=("${install_dir}"/.browser39.*)
  [[ ! -e ${files[0]} ]]
}

@test "an existing installation is verified without network access" {
  run "${installer}" --version v1.8.0
  [[ ${status} == 0 ]]
  rm "${MOCK_CURL_LOG}"
  export MOCK_CURL_EXIT=22
  run "${installer}"
  [[ ${status} == 0 && ${output} == *'already installed'* ]]
  [[ ! -e ${MOCK_CURL_LOG} ]]
}

@test "failed downloads preserve the existing installation and clean staging" {
  run "${installer}" --version v1.8.0
  [[ ${status} == 0 ]]
  export MOCK_CURL_EXIT=22
  run "${installer}" --force --version v1.8.0
  [[ ${status} != 0 && ${output} == *'download failed'* ]]
  run "${install_dir}/browser39" --version
  [[ ${status} == 0 && ${output} == 'browser39 fixture' ]]
  local files=("${install_dir}"/.browser39.*)
  [[ ! -e ${files[0]} ]]
}

@test "a broken download cannot replace a working installation" {
  run "${installer}" --version v1.8.0
  [[ ${status} == 0 ]]
  export MOCK_BINARY_EXIT=42
  run "${installer}" --force --version v1.8.0
  [[ ${status} != 0 && ${output} == *'downloaded binary failed to run'* ]]
  run "${install_dir}/browser39" --version
  [[ ${status} == 0 ]]
  local files=("${install_dir}"/.browser39.*)
  [[ ! -e ${files[0]} ]]
}

@test "bad install paths and directory targets fail without downloading" {
  printf '%s\n' 'file' >"${install_dir}"
  run "${installer}" --version v1.8.0
  [[ ${status} != 0 && ${output} == *'install directory:'* ]]
  rm "${install_dir}"
  mkdir -p "${install_dir}/browser39"
  run "${installer}" --version v1.8.0 --force
  [[ ${status} != 0 && ${output} == *'install target is a directory'* ]]
  [[ ! -e ${MOCK_CURL_LOG} ]]
}

@test "filesystem command failures clean staging and preserve the target" {
  run "${installer}" --version v1.8.0
  [[ ${status} == 0 ]]
  printf '%s\n' '#!/usr/bin/env bash' 'exit 1' >"${mock_bin}/mv"
  chmod +x "${mock_bin}/mv"
  run "${installer}" --force --version v1.8.0
  [[ ${status} != 0 && ${output} == *'could not install binary'* ]]
  run "${install_dir}/browser39" --version
  [[ ${status} == 0 ]]
  local files=("${install_dir}"/.browser39.*)
  [[ ! -e ${files[0]} ]]
}

@test "missing required commands are diagnosed" {
  local bash_path="${BASH}" command command_path
  mkdir "${BATS_TEST_TMPDIR}/minimal-bin"
  ln -s "${bash_path}" "${BATS_TEST_TMPDIR}/minimal-bin/bash"
  for command in uname mkdir mktemp chmod mv rm; do
    command_path="$(command -v "${command}")"
    ln -s "${command_path}" "${BATS_TEST_TMPDIR}/minimal-bin/${command}"
  done
  run env PATH="${BATS_TEST_TMPDIR}/minimal-bin" \
    "${bash_path}" "${installer}" --dry-run --version v1.8.0
  [[ ${status} != 0 && ${output} == *'curl is required'*PATH* ]]
}

@test "termination reports status 143 and removes staging files" {
  export MOCK_SIGNAL=TERM
  run "${installer}" --version v1.8.0
  [[ ${status} == 143 && ${output} == *terminated* ]]
  [[ ! -e ${install_dir}/browser39 ]]
  local files=("${install_dir}"/.browser39.*)
  [[ ! -e ${files[0]} ]]
}

@test "cleanup failures are reported with a nonzero status" {
  printf '%s\n' '#!/usr/bin/env bash' 'exit 1' >"${mock_bin}/rm"
  chmod +x "${mock_bin}/rm"
  run "${installer}" --version v1.8.0
  unlink "${mock_bin}/rm"
  [[ ${status} == 1 && ${output} == *'could not remove temporary directory'* ]]
  [[ -x ${install_dir}/browser39 ]]
}

@test "logging respects verbosity and keeps diagnostics on stderr" {
  export VERBOSE=1 QUIET=1
  run --separate-stderr "${installer}" --version v1.8.0
  [[ ${status} == 0 && ${output} == 'browser39 fixture' ]]
  [[ ${stderr} == *DEBUG* && ${stderr} == *WARN* && ${stderr} != *INFO* ]]
  [[ ${stderr} =~ ^\[[0-9]{4}-[0-9]{2}-[0-9]{2}T ]]
  [[ ${stderr} != *$'\033'* ]]
}
