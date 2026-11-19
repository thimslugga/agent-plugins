#!/bin/bash
set -euo pipefail
set -o errtrace # ERR trap fires inside functions too

# Install the Dropbox daemon, the dropbox.py CLI and a systemd user service
# for the current user on a headless x86_64 Linux host. Safe to run again.
#
# Usage: install-dropbox-headless.sh [options]

shopt -s inherit_errexit

#######################################
# Constants
#######################################
SCRIPT_NAME="${BASH_SOURCE[0]##*/}"
readonly SCRIPT_NAME
SCRIPT_DIR="$(cd -- "${BASH_SOURCE[0]%/*}" && pwd)"
readonly SCRIPT_DIR

readonly DAEMON_URL='https://www.dropbox.com/download?plat=lnx.x86_64'
readonly CLI_URL='https://linux.dropbox.com/packages/dropbox.py'
readonly UNIT_NAME='dropbox.service'
readonly UNIT_SRC="${SCRIPT_DIR}/../assets/${UNIT_NAME}"
readonly DIST_DIR="${HOME}/.dropbox-dist"
readonly DAEMON_BIN="${DIST_DIR}/dropboxd"
readonly PID_FILE="${HOME}/.dropbox/dropbox.pid"
readonly UNIT_DIR="${XDG_CONFIG_HOME:-${HOME}/.config}/systemd/user"
USER_NAME="$(id -un)"
readonly USER_NAME
readonly CURL_OPTS=(--fail --silent --show-error --location --retry 3 --proto '=https')

#######################################
# Script state (set by parse_args)
#######################################
bin_dir="${HOME}/.local/bin"
dry_run='false'
enable_unit='true'
reinstall='false'
verbose="${VERBOSE:-false}"

# Set when files change that a running service must pick up.
needs_restart='false'

# Working directory; cleanup removes it.
tmp_dir=''

#######################################
# Logging
#######################################

#######################################
# Write a timestamped, leveled log line to stderr.
# Arguments:
#   $1 - level tag: INFO, WARN, ERROR, DEBUG.
#   $@ - message parts.
# Outputs:
#   Writes to stderr.
#######################################
log() {
  local level="$1"
  shift
  printf '[%(%Y-%m-%dT%H:%M:%S%z)T] %-5s %s\n' -1 "${level}" "$*" >&2
}

info() { log 'INFO' "$@"; }
warn() { log 'WARN' "$@"; }
err() { log 'ERROR' "$@"; }

debug() {
  [[ ${verbose} == 'true' ]] || return 0
  log 'DEBUG' "$@"
}

#######################################
# Log an error and exit. The EXIT trap removes temporary files.
# Arguments:
#   $@ - message parts.
#######################################
die() {
  err "$@"
  exit 1
}

#######################################
# ERR trap: report the failed command and its line.
# Arguments:
#   $1 - exit status, $2 - line number, $3 - command text.
#######################################
on_error() {
  local status="$1"
  local lineno="$2"
  local command="$3"

  ((BASH_SUBSHELL > 0)) && exit "${status}"
  err "command failed (exit ${status}) at line ${lineno}: ${command}"
  exit "${status}"
}

#######################################
# EXIT trap: remove the working directory.
# Globals:
#   tmp_dir
#######################################
cleanup() {
  if [[ -n ${tmp_dir} && -d ${tmp_dir} ]]; then
    rm -rf -- "${tmp_dir}"
  fi
  return 0
}

#######################################
# Helpers
#######################################

#######################################
# Run a side-effecting command, or print it in dry-run mode.
# Globals:
#   dry_run
# Arguments:
#   $@ - command and arguments. No pipes or redirection.
#######################################
run_cmd() {
  if [[ ${dry_run} == 'true' ]]; then
    info "DRY-RUN: $*"
    return 0
  fi
  debug "exec: $*"
  "$@"
}

#######################################
# Exit unless every named command is on PATH.
# Arguments:
#   $@ - command names.
#######################################
require_cmds() {
  local -a missing=()
  local cmd

  for cmd in "$@"; do
    command -v "${cmd}" > /dev/null 2>&1 || missing+=("${cmd}")
  done
  if ((${#missing[@]} > 0)); then
    die "missing required commands: ${missing[*]}"
  fi
  return 0
}

#######################################
# Create the working directory once.
# Globals:
#   tmp_dir
#######################################
make_tmp_dir() {
  [[ -n ${tmp_dir} ]] && return 0
  tmp_dir="$(mktemp -d)"
  debug "working directory: ${tmp_dir}"
}

#######################################
# Download a URL to a file over HTTPS.
# Arguments:
#   $1 - URL, $2 - destination file.
#######################################
download() {
  local url="$1"
  local dest="$2"

  debug "download ${url} -> ${dest}"
  curl "${CURL_OPTS[@]}" --output "${dest}" "${url}"
}

#######################################
# Print the installed daemon version, or "unknown".
# Outputs:
#   Writes the version to stdout.
#######################################
daemon_version() {
  local version='unknown'

  if [[ -r ${DIST_DIR}/VERSION ]]; then
    read -r version < "${DIST_DIR}/VERSION" || true
  fi
  printf '%s\n' "${version:-unknown}"
}

#######################################
# Return 0 if the systemd user unit is active.
#######################################
service_active() {
  systemctl --user is-active --quiet "${UNIT_NAME}"
}

#######################################
# Return 0 if a Dropbox daemon from the PID file is alive.
#######################################
daemon_alive() {
  local pid=''

  [[ -r ${PID_FILE} ]] || return 1
  read -r pid < "${PID_FILE}" || return 1
  [[ ${pid} =~ ^[0-9]+$ ]] || return 1
  [[ -r /proc/${pid}/cmdline ]] || return 1
  grep -qi dropbox "/proc/${pid}/cmdline"
}

#######################################
# Report a command-line error with usage and exit 2.
# Arguments:
#   $@ - message parts.
#######################################
usage_error() {
  err "$@"
  usage >&2
  exit 2
}

#######################################
# Print usage information.
# Outputs:
#   Writes usage to stdout.
#######################################
usage() {
  cat << USAGE
Usage: ${SCRIPT_NAME} [options]

Install Dropbox for the current user on a headless x86_64 Linux host:
  1. daemon     -> ~/.dropbox-dist/ (official tarball)
  2. CLI        -> ~/.local/bin/dropbox (dropbox.py), or --bin-dir
  3. user unit  -> ${UNIT_DIR}/${UNIT_NAME}, enabled and started

Options:
  -n, --dry-run       Print the actions, change nothing.
      --no-enable     Install the unit but do not enable or start it.
      --reinstall     Download the daemon again even if it exists.
      --bin-dir DIR   Install the CLI into DIR.
  -v, --verbose       Debug output (same as VERBOSE=true).
  -h, --help          Show this help.

Do not run as root. After it finishes, get the link URL with:
  journalctl --user -u ${UNIT_NAME} -n 50 --no-pager
USAGE
}

#######################################
# Parse options. Long options are documented in SKILL.md, so this uses a
# case loop instead of getopts (which has no long options).
# Globals:
#   bin_dir, dry_run, enable_unit, reinstall, verbose
# Arguments:
#   $@ - the script's command-line arguments.
#######################################
parse_args() {
  while (($# > 0)); do
    case "$1" in
      -n | --dry-run) dry_run='true' ;;
      --no-enable) enable_unit='false' ;;
      --reinstall) reinstall='true' ;;
      --bin-dir)
        (($# >= 2)) || usage_error "--bin-dir needs a directory"
        bin_dir="$2"
        shift
        ;;
      -v | --verbose) verbose='true' ;;
      -h | --help)
        usage
        exit 0
        ;;
      *) usage_error "unknown option: $1" ;;
    esac
    shift
  done
  [[ ${bin_dir} == /* ]] || usage_error "--bin-dir must be an absolute path: ${bin_dir}"
}

#######################################
# Preflight checks: no side effects
#######################################

check_not_root() {
  ((EUID != 0)) || die "run as the user who owns the Dropbox folder, not root"
}

check_platform() {
  local os
  local arch

  os="$(uname -s)"
  arch="$(uname -m)"
  [[ ${os} == Linux ]] || die "Linux only; this host is ${os}"
  [[ ${arch} == x86_64 ]] \
    || die "Dropbox ships only an x86_64 daemon; this host is ${arch}"
}

check_python() {
  command -v python3 > /dev/null 2>&1 \
    || warn "python3 not found; the dropbox CLI will not run until it is installed"
  return 0
}

check_unit_source() {
  [[ -r ${UNIT_SRC} ]] || die "unit file not found: ${UNIT_SRC}"
}

#######################################
# Exit if the systemd user manager is unreachable (su/sudo -u shells).
#######################################
check_user_bus() {
  systemctl --user show-environment > /dev/null 2>&1 \
    || die "cannot reach the systemd user manager; log in as ${USER_NAME} over SSH or use: sudo machinectl shell ${USER_NAME}@"
}

#######################################
# Exit if a daemon runs outside the unit: starting the unit would make two.
#######################################
check_no_stray_daemon() {
  [[ ${enable_unit} == 'true' ]] || return 0
  # shellcheck disable=SC2310 # predicate: a non-zero status is the answer, not an error
  service_active && return 0
  # shellcheck disable=SC2310 # predicate: a non-zero status is the answer, not an error
  daemon_alive || return 0
  die "a Dropbox daemon runs outside ${UNIT_NAME}; stop it first with: dropbox stop"
}

#######################################
# Install steps
#######################################

#######################################
# Return 0 if the daemon must be downloaded.
# Globals:
#   reinstall
#######################################
daemon_needed() {
  [[ ${reinstall} == 'true' || ! -x ${DAEMON_BIN} ]]
}

#######################################
# Exit unless every archive member is under .dropbox-dist/.
# Arguments:
#   $1 - tarball path.
#######################################
verify_daemon_archive() {
  local archive="$1"
  local listing="${tmp_dir}/listing"
  local -a bad=()

  # List to a file first: piping tar into "grep -q" lets grep exit early,
  # tar dies of SIGPIPE, and pipefail turns a match into a failed test.
  tar -tzf "${archive}" > "${listing}"
  mapfile -t bad < <(grep -v -e '^\.dropbox-dist/' -e '^\.dropbox-dist$' "${listing}" || true)
  if ((${#bad[@]} > 0)); then
    die "archive has paths outside .dropbox-dist/ (first: ${bad[0]}); refusing to extract"
  fi
  [[ -s ${listing} ]] || die "archive is empty: ${archive}"
}

#######################################
# Download, check and unpack the daemon into the home directory.
# Globals:
#   needs_restart
#######################################
install_daemon() {
  local archive
  local version

  # shellcheck disable=SC2310 # predicate: a non-zero status is the answer, not an error
  if ! daemon_needed; then
    version="$(daemon_version)"
    info "daemon: already installed (${version}); use --reinstall to replace it"
    return 0
  fi
  if [[ ${dry_run} == 'true' ]]; then
    info "DRY-RUN: download ${DAEMON_URL} and unpack into ${HOME}"
    return 0
  fi

  info "daemon: downloading ${DAEMON_URL}"
  make_tmp_dir
  archive="${tmp_dir}/dropbox.tar.gz"
  download "${DAEMON_URL}" "${archive}"
  verify_daemon_archive "${archive}"
  tar -xzf "${archive}" -C "${HOME}"
  [[ -x ${DAEMON_BIN} ]] || die "archive did not contain ${DAEMON_BIN}"
  needs_restart='true'
  version="$(daemon_version)"
  info "daemon: installed ${version}"
}

#######################################
# Download dropbox.py and install it as <bin_dir>/dropbox. The download
# goes to a temporary file, so a failure never leaves a broken CLI behind.
# Globals:
#   bin_dir
#######################################
install_cli() {
  local dest="${bin_dir}/dropbox"
  local staged

  info "cli: ${dest}"
  if [[ ${dry_run} == 'true' ]]; then
    info "DRY-RUN: download ${CLI_URL} and install as ${dest}"
    return 0
  fi

  make_tmp_dir
  staged="${tmp_dir}/dropbox.py"
  download "${CLI_URL}" "${staged}"
  head -n 1 "${staged}" | grep -q '^#!.*python' \
    || die "downloaded CLI is not a Python script: ${CLI_URL}"
  install -D -m 0755 "${staged}" "${dest}"
}

#######################################
# Warn if the CLI directory is not on PATH.
# Globals:
#   bin_dir
#######################################
check_cli_on_path() {
  case ":${PATH}:" in
    *":${bin_dir}:"*) ;;
    *) warn "${bin_dir} is not on PATH; add it to run 'dropbox'" ;;
  esac
  return 0
}

#######################################
# Copy the unit file if it differs from the installed one.
# Globals:
#   needs_restart
#######################################
install_unit() {
  local dest="${UNIT_DIR}/${UNIT_NAME}"

  if [[ -f ${dest} ]] && cmp -s "${UNIT_SRC}" "${dest}"; then
    info "unit: ${dest} is up to date"
    return 0
  fi
  info "unit: ${dest}"
  run_cmd install -D -m 0644 "${UNIT_SRC}" "${dest}"
  run_cmd systemctl --user daemon-reload
  needs_restart='true'
}

#######################################
# Enable and start the unit, or restart it when files changed.
# Globals:
#   enable_unit, needs_restart
#######################################
start_unit() {
  if [[ ${enable_unit} != 'true' ]]; then
    info "unit: not enabled (--no-enable)"
    return 0
  fi
  # shellcheck disable=SC2310 # predicate: a non-zero status is the answer, not an error
  if service_active; then
    if [[ ${needs_restart} == 'true' ]]; then
      info "unit: restarting to apply changes"
      run_cmd systemctl --user restart "${UNIT_NAME}"
    else
      info "unit: already running"
    fi
    return 0
  fi
  info "unit: enabling and starting"
  run_cmd systemctl --user enable --now "${UNIT_NAME}"
}

#######################################
# Print what the user must still do.
# Outputs:
#   Writes the next steps to stderr.
#######################################
print_next_steps() {
  local linger

  linger="$(loginctl show-user "${USER_NAME}" --property=Linger --value 2> /dev/null)" \
    || linger='unknown'

  {
    printf '\nNext steps:\n'
    if [[ ${linger} != 'yes' ]]; then
      printf '  - Keep Dropbox running without a login:\n'
      printf '      sudo loginctl enable-linger %s\n' "${USER_NAME}"
    fi
    printf '  - Get the link URL and open it in any browser:\n'
    printf "      journalctl --user -u %s -n 50 --no-pager | grep -o 'https://www.dropbox.com/cli_link_nonce?nonce=[^ ]*' | tail -1\n" "${UNIT_NAME}"
    printf '  - Check sync: dropbox status\n'
  } >&2
}

#######################################
# Main
#######################################
main() {
  trap cleanup EXIT
  trap 'on_error "$?" "${LINENO}" "${BASH_COMMAND}"' ERR

  parse_args "$@"

  check_not_root
  check_platform
  require_cmds curl tar grep head cmp install mktemp systemctl loginctl
  check_python
  check_unit_source
  check_user_bus
  check_no_stray_daemon

  install_daemon
  install_cli
  check_cli_on_path
  install_unit
  start_unit
  print_next_steps
}

main "$@"
