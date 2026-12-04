#!/usr/bin/env bats
# shellcheck disable=SC2016 # Quoted bash -c programs expand in the child shell.

bats_require_minimum_version 1.5.0

setup() {
  : "${BATS_TEST_DIRNAME:?Bats supplies the test directory}"
  : "${BATS_TEST_TMPDIR:?Bats supplies an isolated temporary directory}"
  generated="${BATS_TEST_TMPDIR}/example"
  helpers="${generated}"
  bash "${BATS_TEST_DIRNAME}/../scripts/init-script.sh" -s \
    "${generated}" 'Example script' >/dev/null
}

@test "generated scripts expose error instead of err" {
  run bash -c '
    source "$1"
    declare -F error >/dev/null
    if declare -F err >/dev/null; then exit 1; fi
  ' _ "${helpers}"
  [[ ${status} -eq 0 && -z ${output} ]]
}

@test "error logs to stderr without exiting" {
  run --separate-stderr bash -c '
    source "$1"
    error "example failure"
    printf "%s\n" continued
  ' _ "${helpers}"
  [[ ${status} -eq 0 && ${output} == continued ]]
  [[ ${stderr:-} == '['*'] ERROR example failure' ]]
}

@test "die uses error and preserves the requested exit status" {
  run --separate-stderr bash -c '
    source "$1"
    die --status=7 "fatal failure"
  ' _ "${helpers}"
  [[ ${status} -eq 7 && -z ${output} ]]
  [[ ${stderr:-} == '['*'] ERROR fatal failure' ]]
}

@test "is_root reports the effective user ID without output" {
  run bash -c '
    source "$1"
    if is_root; then exit 0; else exit 1; fi
  ' _ "${helpers}"
  [[ ${status} -eq $((EUID == 0 ? 0 : 1)) && -z ${output} ]]
}

@test "require_root continues when the root check succeeds" {
  run bash -c '
    source "$1"
    is_root() { return 0; }
    require_root
    printf "%s\n" continued
  ' _ "${helpers}"
  [[ ${status} -eq 0 && ${output} == continued ]]
}

@test "require_root exits with an error when the root check fails" {
  run --separate-stderr bash -c '
    source "$1"
    is_root() { return 1; }
    require_root
    printf "%s\n" unreachable
  ' _ "${helpers}"
  [[ ${status} -eq 1 && -z ${output} ]]
  [[ ${stderr:-} == '['*'] ERROR This script must be run as root.' ]]
}

@test "argument parsing uses error and exits with usage status" {
  run bash -c '
    source "$1"
    parse_args -z
  ' _ "${helpers}"
  [[ ${status} -eq 2 && ${output} == *"ERROR Unexpected option '-z'"* ]]
}

@test "the generated placeholder reports its error once" {
  run bash "${generated}"
  [[ ${status} -eq 1 && ${output} == *'ERROR not implemented yet'* ]]
  [[ ${output} != *'command failed'* ]]
}

@test "retry preserves command arguments and output without sleeping on success" {
  run --separate-stderr bash -c '
    source "$1"
    sleep() { exit 99; }
    retry 3 2 printf "%s\n" "two words" "" "*literal*"
  ' _ "${helpers}"
  [[ ${status} -eq 0 && ${output} == $'two words\n\n*literal*' ]]
  [[ -z ${stderr:-} ]]
}

@test "retry doubles delays and stops as soon as the command succeeds" {
  run --separate-stderr bash -c '
    source "$1"
    delay_log="$2"
    calls=0
    sleep() { printf "%s\n" "$1" >>"${delay_log}"; }
    flaky() {
      calls=$((calls + 1))
      [[ ${calls} -eq 3 ]]
    }
    retry 5 2 flaky
    printf "%s\n" "${calls}"
  ' _ "${helpers}" "${BATS_TEST_TMPDIR}/delays"
  [[ ${status} -eq 0 && ${output} == 3 ]]
  [[ $(<"${BATS_TEST_TMPDIR}/delays") == $'2\n4' ]]
  [[ ${stderr:-} == *WARN*'attempt 1 failed'* ]]
}

@test "retry exhausts the attempt limit without sleeping after the last failure" {
  run --separate-stderr bash -c '
    source "$1"
    delay_log="$2"
    sleep() { printf "%s\n" "$1" >>"${delay_log}"; }
    fail() { printf "%s\n" attempt; return 17; }
    retry 3 1 fail
  ' _ "${helpers}" "${BATS_TEST_TMPDIR}/delays"
  [[ ${status} -eq 1 && ${output} == $'attempt\nattempt\nattempt' ]]
  [[ $(<"${BATS_TEST_TMPDIR}/delays") == $'1\n2' ]]
  [[ ${stderr:-} == *WARN*'after 3 attempts'* ]]
}

@test "retry allows one attempt and a zero delay" {
  run --separate-stderr bash -c '
    source "$1"
    sleep() { exit 99; }
    retry 1 0 false
  ' _ "${helpers}"
  [[ ${status} -eq 1 && -z ${output} ]]
  [[ ${stderr:-} == *'after 1 attempts'* ]]
}

@test "retry rejects missing arguments without running a command" {
  run --separate-stderr bash -c 'source "$1"; retry' _ "${helpers}"
  [[ ${status} -eq 2 && -z ${output} ]]
  [[ ${stderr:-} == *ERROR*Usage:* ]]
  run --separate-stderr bash -c 'source "$1"; retry 3 1' _ "${helpers}"
  [[ ${status} -eq 2 && -z ${output} ]]
  [[ ${stderr:-} == *ERROR*Usage:* ]]
}

@test "retry rejects invalid attempt limits before running a command" {
  local attempts
  for attempts in 0 -1 abc '1+1' 01; do
    run --separate-stderr bash -c '
      source "$1"
      retry "$2" 1 printf unreachable
    ' _ "${helpers}" "${attempts}"
    [[ ${status} -eq 2 && -z ${output} ]]
    [[ ${stderr:-} == *ERROR*Usage:* ]]
  done
}

@test "retry rejects invalid delays before running a command" {
  local delay
  for delay in -1 abc 0.5 '1+1' 01; do
    run --separate-stderr bash -c '
      source "$1"
      retry 3 "$2" printf unreachable
    ' _ "${helpers}" "${delay}"
    [[ ${status} -eq 2 && -z ${output} ]]
    [[ ${stderr:-} == *ERROR*Usage:* ]]
  done
}

@test "retry stops on sleep failure even when the caller handles its status" {
  run --separate-stderr bash -c '
    source "$1"
    sleep() { return 9; }
    fail() { printf "%s\n" attempt; return 17; }
    if retry 3 1 fail; then exit 99; else exit "$?"; fi
  ' _ "${helpers}"
  [[ ${status} -eq 1 && ${output} == attempt ]]
  [[ ${stderr:-} == *ERROR*'sleep failed'* ]]
}

@test "require_vars accepts nonempty environment variables including zero" {
  run env APP_ENDPOINT='https://example.com' APP_PORT=0 bash -c '
    source "$1"
    require_vars APP_ENDPOINT APP_PORT
  ' _ "${helpers}"
  [[ ${status} -eq 0 && -z ${output} ]]
}

@test "require_vars reports an unset variable without printing values" {
  run --separate-stderr bash -c '
    source "$1"
    unset APP_MISSING
    APP_SECRET="do-not-log-this"
    require_vars APP_SECRET APP_MISSING
  ' _ "${helpers}"
  [[ ${status} -eq 1 && -z ${output} ]]
  [[ ${stderr:-} == *"required variable 'APP_MISSING' is not set"* ]]
  [[ ${stderr:-} != *do-not-log-this* ]]
}

@test "require_vars rejects an empty environment variable" {
  run --separate-stderr env APP_EMPTY='' bash -c '
    source "$1"
    require_vars APP_EMPTY
  ' _ "${helpers}"
  [[ ${status} -eq 1 && -z ${output} ]]
  [[ ${stderr:-} == *"required variable 'APP_EMPTY' is not set"* ]]
}

@test "load_config handles comments whitespace quotes equals and a final line without newline" {
  local config_file="${BATS_TEST_TMPDIR}/app.conf"
  cat >"${config_file}" <<'CONFIG'
  # comment

 APP_ENDPOINT = "https://example.com/?a=b#fragment"
APP_TITLE='  two words  '
APP_EMPTY=
CONFIG
  printf 'APP_LAST=tail' >>"${config_file}"
  run --separate-stderr bash -c '
    source "$1"
    unset APP_ENDPOINT APP_TITLE APP_EMPTY APP_LAST
    load_config "$2" APP_ENDPOINT APP_TITLE APP_EMPTY APP_LAST
    printf "<%s>\n" "${APP_ENDPOINT}" "${APP_TITLE}" "${APP_EMPTY}" "${APP_LAST}"
  ' _ "${helpers}" "${config_file}"
  [[ ${status} -eq 0 ]]
  [[ ${output} == $'<https://example.com/?a=b#fragment>\n<  two words  >\n<>\n<tail>' ]]
  [[ -z ${stderr:-} ]]
}

@test "load_config keeps shell syntax literal" {
  local config_file="${BATS_TEST_TMPDIR}/app.conf"
  local literal
  literal="\$(touch '${BATS_TEST_TMPDIR}/executed') \${HOME} \`uname\`"
  printf 'APP_VALUE=%s\n' "${literal}" >"${config_file}"
  run bash -c '
    source "$1"
    unset APP_VALUE
    load_config "$2" APP_VALUE
    printf "%s\n" "${APP_VALUE}"
  ' _ "${helpers}" "${config_file}"
  [[ ${status} -eq 0 && ${output} == "${literal}" ]]
  [[ ! -e ${BATS_TEST_TMPDIR}/executed ]]
}

@test "load_config ignores keys outside the allowlist" {
  local config_file="${BATS_TEST_TMPDIR}/app.conf"
  printf '%s\n' 'PATH=/untrusted' 'APP_VALUE=loaded' >"${config_file}"
  run --separate-stderr bash -c '
    source "$1"
    original_path="${PATH}"
    unset APP_VALUE
    load_config "$2" APP_VALUE
    [[ ${PATH} == "${original_path}" ]]
    printf "%s\n" "${APP_VALUE}"
  ' _ "${helpers}" "${config_file}"
  [[ ${status} -eq 0 && ${output} == loaded ]]
  [[ ${stderr:-} == *WARN*'unknown config key PATH'* ]]
}

@test "load_config uses the last occurrence of a repeated key" {
  local config_file="${BATS_TEST_TMPDIR}/app.conf"
  printf '%s\n' 'APP_VALUE=first' 'APP_VALUE=last' >"${config_file}"
  run bash -c '
    source "$1"
    unset APP_VALUE
    load_config "$2" APP_VALUE
    printf "%s\n" "${APP_VALUE}"
  ' _ "${helpers}" "${config_file}"
  [[ ${status} -eq 0 && ${output} == last ]]
}

@test "load_config preserves existing environment values including an empty value" {
  local config_file="${BATS_TEST_TMPDIR}/app.conf"
  printf '%s\n' 'APP_VALUE=from-file' 'APP_EMPTY=from-file' >"${config_file}"
  run --separate-stderr env APP_VALUE=from-environment APP_EMPTY='' bash -c '
    source "$1"
    load_config "$2" APP_VALUE APP_EMPTY
    printf "<%s>\n" "${APP_VALUE}" "${APP_EMPTY}"
  ' _ "${helpers}" "${config_file}"
  [[ ${status} -eq 0 && ${output} == $'<from-environment>\n<>' ]]
  [[ -z ${stderr:-} ]]
}

@test "load_config accepts CRLF files" {
  local config_file="${BATS_TEST_TMPDIR}/app.conf"
  printf 'APP_VALUE=from-file\r\n' >"${config_file}"
  run bash -c '
    source "$1"
    unset APP_VALUE
    load_config "$2" APP_VALUE
    printf "%s\n" "${APP_VALUE}"
  ' _ "${helpers}" "${config_file}"
  [[ ${status} -eq 0 && ${output} == from-file ]]
}

@test "load_config rejects malformed lines without disclosing their contents" {
  local config_file="${BATS_TEST_TMPDIR}/app.conf"
  printf '%s\n' 'APP_VALUE=first' 'sensitive-malformed-content' >"${config_file}"
  run --separate-stderr bash -c '
    source "$1"
    unset APP_VALUE
    load_config "$2" APP_VALUE
  ' _ "${helpers}" "${config_file}"
  [[ ${status} -eq 1 && -z ${output} ]]
  [[ ${stderr:-} == *"${config_file}:2"* ]]
  [[ ${stderr:-} != *sensitive-malformed-content* ]]
}

@test "load_config rejects unmatched quotes" {
  local config_file="${BATS_TEST_TMPDIR}/app.conf"
  printf '%s\n' 'APP_VALUE="unclosed' >"${config_file}"
  run --separate-stderr bash -c '
    source "$1"
    unset APP_VALUE
    load_config "$2" APP_VALUE
  ' _ "${helpers}" "${config_file}"
  [[ ${status} -eq 1 && ${stderr:-} == *"Unmatched config quote at ${config_file}:1"* ]]
}

@test "load_config does not partially assign values when parsing fails" {
  local config_file="${BATS_TEST_TMPDIR}/app.conf"
  printf '%s\n' 'APP_VALUE=first' 'malformed' >"${config_file}"
  run --separate-stderr bash -c '
    source "$1"
    unset APP_VALUE
    report_value() { printf "%s\n" "${APP_VALUE-unset}"; }
    trap report_value EXIT
    load_config "$2" APP_VALUE
  ' _ "${helpers}" "${config_file}"
  [[ ${status} -eq 1 && ${output} == unset ]]
}

@test "load_config rejects a missing file" {
  run --separate-stderr bash -c '
    source "$1"
    load_config "$2" APP_VALUE
  ' _ "${helpers}" "${BATS_TEST_TMPDIR}/missing.conf"
  [[ ${status} -eq 1 && -z ${output} ]]
  [[ ${stderr:-} == *'Cannot read config file'* ]]
}

@test "load_config requires a file and an explicit list of uppercase variable names" {
  run --separate-stderr bash -c 'source "$1"; load_config' _ "${helpers}"
  [[ ${status} -eq 2 && ${stderr:-} == *Usage:* ]]
  run --separate-stderr bash -c 'source "$1"; load_config "$2"' \
    _ "${helpers}" "${BATS_TEST_TMPDIR}/app.conf"
  [[ ${status} -eq 2 && ${stderr:-} == *Usage:* ]]
  local name
  for name in app_value 'APP_VALUE[0]' 'APP_VALUE;false'; do
    run --separate-stderr bash -c 'source "$1"; load_config "$2" "$3"' \
      _ "${helpers}" "${BATS_TEST_TMPDIR}/app.conf" "${name}"
    [[ ${status} -eq 2 && ${stderr:-} == *'Invalid config variable name'* ]]
  done
}

@test "load_config rejects typed variables that could evaluate config values" {
  local config_file="${BATS_TEST_TMPDIR}/app.conf"
  printf 'APP_VALUE=$(touch "%s")\n' "${BATS_TEST_TMPDIR}/executed" >"${config_file}"
  run --separate-stderr bash -c '
    source "$1"
    declare -i APP_VALUE
    load_config "$2" APP_VALUE
  ' _ "${helpers}" "${config_file}"
  [[ ${status} -eq 2 && ${stderr:-} == *'plain scalar'* ]]
  [[ ! -e ${BATS_TEST_TMPDIR}/executed ]]
}

@test "require_bash_version accepts the current version and an older major" {
  run bash -c '
    source "$1"
    require_bash_version "${BASH_VERSINFO[0]}" "${BASH_VERSINFO[1]}"
    require_bash_version "$((BASH_VERSINFO[0] - 1))" 999
  ' _ "${helpers}"
  [[ ${status} -eq 0 && -z ${output} ]]
}

@test "require_bash_version rejects a newer major or minor with a clear error" {
  local component
  for component in major minor; do
    run --separate-stderr bash -c '
      source "$1"
      if [[ $2 == major ]]; then
        require_bash_version "$((BASH_VERSINFO[0] + 1))" 0
      else
        require_bash_version "${BASH_VERSINFO[0]}" "$((BASH_VERSINFO[1] + 1))"
      fi
    ' _ "${helpers}" "${component}"
    [[ ${status} -eq 2 && -z ${output} ]]
    [[ ${stderr:-} == *ERROR*'or newer required; found '* ]]
  done
}

@test "require_bash_version rejects missing or invalid version arguments" {
  run bash -c 'source "$1"; require_bash_version' _ "${helpers}"
  [[ ${status} -eq 2 && ${output} == *Usage:* ]]
  run bash -c 'source "$1"; require_bash_version 4 invalid' _ "${helpers}"
  [[ ${status} -eq 2 && ${output} == *Usage:* ]]
}

@test "minimal and full templates support help and remain executable" {
  local template
  local target
  for template in minimal full; do
    target="${BATS_TEST_TMPDIR}/${template}"
    run bash "${BATS_TEST_DIRNAME}/../scripts/init-script.sh" -t "${template}" "${target}"
    [[ ${status} -eq 0 && -x ${target} ]]
    run bash "${target}" -h
    [[ ${status} -eq 0 && ${output} == *Usage:* ]]
  done
}

@test "minimal scripts provide core helpers without the full helper set" {
  local target="${BATS_TEST_TMPDIR}/minimal"
  run bash "${BATS_TEST_DIRNAME}/../scripts/init-script.sh" -t minimal -s "${target}"
  [[ ${status} -eq 0 ]]
  run bash -c '
    source "$1"
    for helper in log error die require_bash_version; do
      declare -F "${helper}" >/dev/null || exit 1
    done
    for helper in retry load_config run_cmd; do
      if declare -F "${helper}" >/dev/null; then exit 1; fi
    done
  ' _ "${target}"
  [[ ${status} -eq 0 && -z ${output} ]]
}

@test "sourcing either sourceable template preserves caller options traps and state" {
  local template
  local target
  for template in minimal full; do
    target="${BATS_TEST_TMPDIR}/sourceable-${template}"
    run bash "${BATS_TEST_DIRNAME}/../scripts/init-script.sh" -t "${template}" -s "${target}"
    [[ ${status} -eq 0 ]]
    run bash -c '
      set -u
      readonly SCRIPT_NAME=caller
      verbose=caller
      trap ": caller-trap" TERM
      before_options="$(set +o)"
      before_shopt="$(shopt -p)"
      before_traps="$(trap -p)"
      source "$1"
      [[ $(set +o) == "${before_options}" ]] || exit 1
      [[ $(shopt -p) == "${before_shopt}" ]] || exit 1
      [[ $(trap -p) == "${before_traps}" ]] || exit 1
      [[ ${SCRIPT_NAME} == caller && ${verbose} == caller ]] || exit 1
      error "helpers available"
    ' _ "${target}"
    [[ ${status} -eq 0 && ${output} == *'ERROR helpers available'* ]]
    [[ ${output} != *'not implemented yet'* ]]
  done
}

@test "both sourceable templates still execute main and reject bad options" {
  local template
  local target
  for template in minimal full; do
    target="${BATS_TEST_TMPDIR}/sourceable-${template}"
    run bash "${BATS_TEST_DIRNAME}/../scripts/init-script.sh" -t "${template}" -s "${target}"
    [[ ${status} -eq 0 ]]
    run bash "${target}"
    [[ ${status} -eq 1 && ${output} == *'not implemented yet'* ]]
    run bash "${target}" -z
    [[ ${status} -eq 2 && ${output} == *'Unexpected option'* ]]
  done
}

@test "sourceable templates retain strict error handling during execution" {
  local template
  local target
  for template in minimal full; do
    target="${BATS_TEST_TMPDIR}/strict-${template}"
    run bash "${BATS_TEST_DIRNAME}/../scripts/init-script.sh" -t "${template}" -s "${target}"
    [[ ${status} -eq 0 ]]
    sed 's/error "not implemented yet"/false/' "${target}" >"${target}.modified"
    run bash "${target}.modified"
    [[ ${status} -eq 1 && ${output} == *ERROR*'line '* ]]
  done
}

@test "scaffold options fail before creating a file when invalid" {
  local target="${BATS_TEST_TMPDIR}/invalid"
  run bash "${BATS_TEST_DIRNAME}/../scripts/init-script.sh" -t unknown "${target}"
  [[ ${status} -eq 2 && ! -e ${target} ]]
  run bash "${BATS_TEST_DIRNAME}/../scripts/init-script.sh" -t
  [[ ${status} -eq 2 ]]
  run bash "${BATS_TEST_DIRNAME}/../scripts/init-script.sh" -h
  [[ ${status} -eq 0 && ${output} == *Usage:* ]]
}

@test "template rendering preserves quotes and ampersands in paths and descriptions" {
  local template
  local target
  for template in minimal full; do
    target="${BATS_TEST_TMPDIR}/${template}'s & script"
    run bash "${BATS_TEST_DIRNAME}/../scripts/init-script.sh" -t "${template}" \
      "${target}" "Inspect 'a & b' paths"
    [[ ${status} -eq 0 ]]
    run bash "${target}" -h
    [[ ${status} -eq 0 && ${output} == *"${template}'s & script"* ]]
  done
}
