#!/bin/bash
set -euo pipefail
set -o errtrace # ERR trap fires inside functions/subshells too
shopt -s inherit_errexit 2>/dev/null || true # bash < 4.4 lacks this option

# Install, configure, and manage Prometheus node_exporter on Fedora IoT
# (rpm-ostree / bootc). Also works on Fedora Server/Workstation/Silverblue.
#
# Two install methods:
#   binary    (default) upstream release tarball, sha256-verified, installed to
#             /usr/local/bin (= /var/usrlocal/bin on ostree, so no layering and
#             no reboot), run as a hardened systemd service under a sysusers.d
#             system user.
#   container Podman Quadlet unit running quay.io/prometheus/node-exporter with
#             host network/PID and the host rootfs mounted read-only.
#
# Usage: install-node-exporter [install|uninstall|status] [options]
#        install-node-exporter --help

#######################################
# Constants
#######################################
SCRIPT_NAME="$(basename "${BASH_SOURCE[0]}")"
readonly SCRIPT_NAME

readonly GH_REPO_URL='https://github.com/prometheus/node_exporter'
readonly IMAGE_REPO='quay.io/prometheus/node-exporter'

readonly SVC_USER='node_exporter'
readonly BIN_PATH='/usr/local/bin/node_exporter'
readonly BIN_BACKUP="${BIN_PATH}.prev"
readonly UNIT_NAME='node_exporter.service'
readonly UNIT_PATH="/etc/systemd/system/${UNIT_NAME}"
readonly SYSCONFIG_PATH='/etc/sysconfig/node_exporter'
readonly SYSUSERS_PATH='/etc/sysusers.d/node_exporter.conf'
readonly TMPFILES_PATH='/etc/tmpfiles.d/node_exporter.conf'
readonly STATE_DIR='/var/lib/node_exporter'
readonly QUADLET_NAME='node-exporter'
readonly QUADLET_PATH="/etc/containers/systemd/${QUADLET_NAME}.container"
readonly QUADLET_UNIT="${QUADLET_NAME}.service"

# Logging knobs (environment overrides welcome).
VERBOSE="${VERBOSE:-false}"
QUIET="${QUIET:-false}"
COLOR="${COLOR:-true}"

readonly __RED=$'\033[0;31m'
readonly __YELLOW=$'\033[0;33m'
readonly __CYAN=$'\033[0;36m'
readonly __GREEN=$'\033[0;32m'
readonly __GRAY=$'\033[2;37m'
readonly __RESET=$'\033[0m'

__ON_ERROR_ACTIVE='false'

#######################################
# Defaults (overridden by flags; some by environment)
#######################################
ACTION='install'
METHOD="${NODE_EXPORTER_METHOD:-binary}"
VERSION="${NODE_EXPORTER_VERSION:-latest}"
LISTEN_ADDRESS="${NODE_EXPORTER_LISTEN:-:9100}"
TEXTFILE_DIR="${STATE_DIR}/textfile_collector"
WEB_CONFIG=''
EXTRA_ARGS=''
AUTO_UPDATE='false'
MANAGE_FIREWALL='true'
PURGE='false'
DRY_RUN='false'
FORCE='false'
ALLOW_FROM=()
ENABLE_COLLECTORS=('systemd')
DISABLE_COLLECTORS=()

TMP_DIR=''
CHANGED='false' # set by write_file when it modifies something

#######################################
# Logging
#######################################
__log() {
  local level="$1"
  local color="$2"
  shift 2
  local ts
  ts="$(date +'%Y-%m-%dT%H:%M:%S%z')"
  if [[ ${COLOR} == 'true' && -t 2 ]]; then
    printf '%s[%s] %-5s %s%s%s\n' "${__GRAY}" "${ts}" "${level}" "${color}" "$*" "${__RESET}" >&2
  else
    printf '[%s] %-5s %s\n' "${ts}" "${level}" "$*" >&2
  fi
  return 0
}

log_info() {
  [[ ${QUIET} == 'true' ]] && return 0
  __log 'INFO' "${__CYAN}" "$@"
}
log_ok() {
  [[ ${QUIET} == 'true' ]] && return 0
  __log 'OK' "${__GREEN}" "$@"
}
log_warn() { __log 'WARN' "${__YELLOW}" "$@"; }
log_error() { __log 'ERROR' "${__RED}" "$@"; }
log_debug() {
  [[ ${VERBOSE} == 'true' ]] || return 0
  __log 'DEBUG' "${__GRAY}" "$@"
}

#######################################
# Log a fatal error and exit.
# Arguments:
#   --status=N  exit status (default 1); remaining args form the message.
#######################################
log_fatal() {
  local status=1
  if [[ ${1:-} == --status=* ]]; then
    status="${1#--status=}"
    shift
  fi
  __log 'FATAL' "${__RED}" "$@"
  exit "${status}"
}

die_usage() {
  log_error "$@"
  printf "Run '%s --help' for usage.\n" "${SCRIPT_NAME}" >&2
  exit 2
}

#######################################
# ERR trap: report the failed command and line, then exit.
#######################################
__on_error() {
  local status="$1"
  local lineno="$2"
  local command="$3"

  if ((BASH_SUBSHELL > 0)); then
    exit "${status}"
  fi
  [[ ${__ON_ERROR_ACTIVE} == 'true' ]] && exit 1
  __ON_ERROR_ACTIVE='true'
  if [[ ${command} == return || ${command} == return\ * ]]; then
    exit "${status}"
  fi
  log_fatal --status="${status}" \
    "command failed (exit ${status}) at line ${lineno}: ${command}"
}

cleanup() {
  if [[ -n ${TMP_DIR} && -d ${TMP_DIR} ]]; then
    rm -rf -- "${TMP_DIR:?}"
  fi
  return 0
}

#######################################
# Usage
#######################################
usage() {
  cat <<EOF
Usage: ${SCRIPT_NAME} [ACTION] [OPTIONS]

Install and configure Prometheus node_exporter on Fedora IoT (rpm-ostree).

Actions:
  install              Install or upgrade, configure, enable, and verify (default)
  uninstall            Stop and remove everything this script installed
  status               Show service state, version, and a metrics probe

Options:
  -m, --method METHOD        binary | container            (default: ${METHOD})
  -v, --version VERSION      e.g. 1.9.1 or v1.9.1, or 'latest' (default: ${VERSION})
  -l, --listen-address ADDR  [host]:port                   (default: ${LISTEN_ADDRESS})
  -p, --port PORT            shortcut for --listen-address :PORT
  -a, --allow-from CIDR      only allow scrapes from CIDR via firewalld
                             (repeatable, IPv4 or IPv6). Without it the port
                             is opened to the whole default zone.
      --no-firewall          do not touch firewalld
  -e, --enable-collector C   add --collector.C (repeatable; 'systemd' is on by default)
  -d, --disable-collector C  add --no-collector.C (repeatable)
      --no-default-collectors  do not add --collector.systemd
      --textfile-dir DIR     textfile collector dir        (default: ${TEXTFILE_DIR})
      --web-config FILE      pass --web.config.file=FILE (TLS / basic auth)
      --extra-args "ARGS"    extra raw flags appended to node_exporter
      --auto-update          container: use :latest + enable podman-auto-update.timer
      --purge                uninstall: also remove ${STATE_DIR} and the system user
  -f, --force                reinstall even if the target version is already present
  -n, --dry-run              show what would change, change nothing
  -q, --quiet                only warnings and errors
  -V, --verbose              debug logging
  -h, --help                 show this help

Environment:
  NODE_EXPORTER_METHOD, NODE_EXPORTER_VERSION, NODE_EXPORTER_LISTEN,
  VERBOSE=true, QUIET=true, COLOR=false

Examples:
  sudo ${SCRIPT_NAME}
  sudo ${SCRIPT_NAME} install -v 1.9.1 -a 192.168.1.0/24 -e processes
  sudo ${SCRIPT_NAME} install -m container --auto-update -a 10.0.0.5/32
  sudo ${SCRIPT_NAME} status
  sudo ${SCRIPT_NAME} uninstall --purge
EOF
}

#######################################
# Pure helpers (unit-tested; no side effects)
#######################################

# Map `uname -m` to the upstream release arch suffix.
map_arch() {
  case "$1" in
    x86_64 | amd64) printf 'amd64\n' ;;
    aarch64 | arm64) printf 'arm64\n' ;;
    armv7l | armv7*) printf 'armv7\n' ;;
    armv6l) printf 'armv6\n' ;;
    ppc64le) printf 'ppc64le\n' ;;
    s390x) printf 's390x\n' ;;
    riscv64) printf 'riscv64\n' ;;
    *) return 1 ;;
  esac
}

# Strip a leading 'v' and validate MAJOR.MINOR.PATCH[-pre].
normalize_version() {
  local v="${1#v}"
  [[ ${v} =~ ^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.]+)?$ ]] || return 1
  printf '%s\n' "${v}"
}

# Extract the port from "[host]:port", "host:port", or ":port".
listen_port() {
  local addr="$1"
  local port="${addr##*:}"
  [[ ${addr} == *:* && ${port} =~ ^[0-9]+$ ]] || return 1
  ((port >= 1 && port <= 65535)) || return 1
  printf '%s\n' "${port}"
}

# Host to probe locally: wildcard binds map to loopback.
probe_host() {
  local addr="$1"
  local host="${addr%:*}"
  host="${host#[}"
  host="${host%]}"
  case "${host}" in
    '' | 0.0.0.0) printf '127.0.0.1\n' ;;
    '::') printf '[::1]\n' ;;
    *:*) printf '[%s]\n' "${host}" ;;
    *) printf '%s\n' "${host}" ;;
  esac
}

# Validate an IPv4/IPv6 address or CIDR. Prints the family (ipv4|ipv6).
cidr_family() {
  local cidr="$1"
  local addr="${cidr%%/*}"
  local prefix=''
  [[ ${cidr} == */* ]] && prefix="${cidr#*/}"

  if [[ ${addr} =~ ^([0-9]{1,3})\.([0-9]{1,3})\.([0-9]{1,3})\.([0-9]{1,3})$ ]]; then
    local octet
    for octet in "${BASH_REMATCH[@]:1}"; do
      ((10#${octet} <= 255)) || return 1
    done
    if [[ -n ${prefix} ]]; then
      [[ ${prefix} =~ ^[0-9]{1,2}$ ]] || return 1
      ((10#${prefix} <= 32)) || return 1
    fi
    printf 'ipv4\n'
    return 0
  fi
  if [[ ${addr} == *:* && ${addr} =~ ^[0-9A-Fa-f:.]+$ ]]; then
    if [[ -n ${prefix} ]]; then
      [[ ${prefix} =~ ^[0-9]{1,3}$ ]] || return 1
      ((10#${prefix} <= 128)) || return 1
    fi
    printf 'ipv6\n'
    return 0
  fi
  return 1
}

# Validate a collector name (node_exporter uses [a-z0-9_.] names).
valid_collector() {
  [[ $1 =~ ^[a-z0-9_.]+$ ]]
}

#######################################
# Build the node_exporter flag string.
# Arguments:
#   $1 - rootfs prefix for host paths as seen by the exporter
#        ('' for the binary, '/host' inside the container)
# Globals: LISTEN_ADDRESS ENABLE_COLLECTORS DISABLE_COLLECTORS WEB_CONFIG EXTRA_ARGS
# Outputs: one line of space-separated flags.
#######################################
build_exporter_args() {
  local prefix="${1:-}"
  local -a args=(
    "--web.listen-address=${LISTEN_ADDRESS}"
    "--collector.textfile.directory=${prefix}${TEXTFILE_DIR}"
  )
  local c
  for c in "${ENABLE_COLLECTORS[@]}"; do
    args+=("--collector.${c}")
  done
  for c in "${DISABLE_COLLECTORS[@]}"; do
    args+=("--no-collector.${c}")
  done
  if [[ -n ${WEB_CONFIG} ]]; then
    args+=("--web.config.file=${prefix}${WEB_CONFIG}")
  fi
  if [[ -n ${EXTRA_ARGS} ]]; then
    args+=("${EXTRA_ARGS}")
  fi
  printf '%s\n' "${args[*]}"
}

render_sysconfig() {
  cat <<EOF
# Managed by ${SCRIPT_NAME}. Re-running the installer regenerates this file
# (the previous copy is kept as ${SYSCONFIG_PATH}.bak.<timestamp>).
# Edit, then: systemctl restart ${UNIT_NAME}
NODE_EXPORTER_ARGS="$(build_exporter_args )"
EOF
}

render_sysusers() {
  printf 'u %s - "Prometheus node_exporter" %s /usr/sbin/nologin\n' \
    "${SVC_USER}" "${STATE_DIR}"
}

render_tmpfiles() {
  # Textfile dir is group-writable so a cron/timer job in the
  # node_exporter group can drop *.prom files without being root.
  printf 'd %s 0755 %s %s -\n' "${STATE_DIR}" "${SVC_USER}" "${SVC_USER}"
  printf 'd %s 0775 %s %s -\n' "${TEXTFILE_DIR}" "${SVC_USER}" "${SVC_USER}"
}

render_unit() {
  cat <<EOF
# Managed by ${SCRIPT_NAME}
[Unit]
Description=Prometheus Node Exporter
Documentation=${GH_REPO_URL}
Wants=network-online.target
After=network-online.target

[Service]
Type=simple
User=${SVC_USER}
Group=${SVC_USER}
EnvironmentFile=-${SYSCONFIG_PATH}
# \$VAR (not \${VAR}) so systemd splits the flags into separate argv words.
ExecStart=${BIN_PATH} \$NODE_EXPORTER_ARGS
ExecReload=/bin/kill -HUP \$MAINPID
Restart=on-failure
RestartSec=5s

# --- Hardening (verify with: systemd-analyze security ${UNIT_NAME}) ---
NoNewPrivileges=yes
CapabilityBoundingSet=
AmbientCapabilities=
ProtectSystem=strict
ProtectHome=read-only
PrivateTmp=yes
PrivateDevices=yes
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectKernelLogs=yes
ProtectControlGroups=yes
ProtectClock=yes
ProtectHostname=yes
RestrictNamespaces=yes
RestrictRealtime=yes
RestrictSUIDSGID=yes
LockPersonality=yes
MemoryDenyWriteExecute=yes
RemoveIPC=yes
UMask=0077
# AF_UNIX: systemd collector (D-Bus); AF_NETLINK: netdev/netclass/wifi.
RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6 AF_NETLINK
SystemCallArchitectures=native
# Denied syscalls return EPERM instead of SIGSYS (Go probes setrlimit etc.).
SystemCallErrorNumber=EPERM
SystemCallFilter=@system-service
SystemCallFilter=~@privileged

[Install]
WantedBy=multi-user.target
EOF
}

#######################################
# Render the Podman Quadlet unit.
# Arguments:
#   $1 - image tag (e.g. v1.9.1 or latest)
#######################################
render_quadlet() {
  local tag="$1"
  local args
  args="$(build_exporter_args /host)"
  local auto_update_line=''
  if [[ ${AUTO_UPDATE} == 'true' ]]; then
    auto_update_line='AutoUpdate=registry'
  fi
  cat <<EOF
# Managed by ${SCRIPT_NAME}
[Unit]
Description=Prometheus Node Exporter (container)
Documentation=${GH_REPO_URL}
Wants=network-online.target
After=network-online.target

[Container]
ContainerName=${QUADLET_NAME}
Image=${IMAGE_REPO}:${tag}
${auto_update_line}
Network=host
PodmanArgs=--pid=host
# Host rootfs read-only; rslave so later mounts (e.g. /var) propagate in.
Volume=/:/host:ro,rslave
# Reading arbitrary host paths through /host needs the SELinux label off.
SecurityLabelDisable=true
ReadOnly=true
NoNewPrivileges=true
DropCapability=ALL
# systemd collector talks to the host's system bus through the rootfs mount.
Environment=DBUS_SYSTEM_BUS_ADDRESS=unix:path=/host/run/dbus/system_bus_socket
Exec=--path.rootfs=/host ${args}

[Service]
Restart=on-failure
RestartSec=5s

[Install]
WantedBy=multi-user.target default.target
EOF
}

#######################################
# Argument parsing
#######################################
parse_args() {
  if (($# > 0)); then
    case "$1" in
      install | uninstall | status)
        ACTION="$1"
        shift
        ;;
      *) ;;
    esac
  fi

  local enable_reset='false'
  while (($# > 0)); do
    case "$1" in
      -m | --method)
        METHOD="${2:?--method needs a value}"
        shift
        ;;
      -v | --version)
        VERSION="${2:?--version needs a value}"
        shift
        ;;
      -l | --listen-address)
        LISTEN_ADDRESS="${2:?--listen-address needs a value}"
        shift
        ;;
      -p | --port)
        LISTEN_ADDRESS=":${2:?--port needs a value}"
        shift
        ;;
      -a | --allow-from)
        ALLOW_FROM+=("${2:?--allow-from needs a value}")
        shift
        ;;
      -e | --enable-collector)
        ENABLE_COLLECTORS+=("${2:?--enable-collector needs a value}")
        shift
        ;;
      -d | --disable-collector)
        DISABLE_COLLECTORS+=("${2:?--disable-collector needs a value}")
        shift
        ;;
      --no-default-collectors) enable_reset='true' ;;
      --textfile-dir)
        TEXTFILE_DIR="${2:?--textfile-dir needs a value}"
        shift
        ;;
      --web-config)
        WEB_CONFIG="${2:?--web-config needs a value}"
        shift
        ;;
      --extra-args)
        EXTRA_ARGS="${2:?--extra-args needs a value}"
        shift
        ;;
      --auto-update) AUTO_UPDATE='true' ;;
      --no-firewall) MANAGE_FIREWALL='false' ;;
      --purge) PURGE='true' ;;
      -f | --force) FORCE='true' ;;
      -n | --dry-run) DRY_RUN='true' ;;
      -q | --quiet) QUIET='true' ;;
      -V | --verbose) VERBOSE='true' ;;
      -h | --help)
        usage
        exit 0
        ;;
      --) shift && break ;;
      *) die_usage "unknown argument: $1" ;;
    esac
    shift
  done

  if [[ ${enable_reset} == 'true' ]]; then
    ENABLE_COLLECTORS=("${ENABLE_COLLECTORS[@]:1}") # drop the default 'systemd'
  fi

  validate_args
}

validate_args() {
  case "${METHOD}" in
    binary | container) ;;
    *) die_usage "invalid --method '${METHOD}' (binary|container)" ;;
  esac

  if [[ ${VERSION} != 'latest' ]]; then
    VERSION="$(normalize_version "${VERSION}")" \
      || die_usage "invalid --version '${VERSION}' (expected e.g. 1.9.1)"
  fi

  listen_port "${LISTEN_ADDRESS}" >/dev/null \
    || die_usage "invalid --listen-address '${LISTEN_ADDRESS}' (expected [host]:port)"

  local item
  for item in "${ALLOW_FROM[@]}"; do
    cidr_family "${item}" >/dev/null \
      || die_usage "invalid --allow-from '${item}' (expected IPv4/IPv6 address or CIDR)"
  done
  for item in "${ENABLE_COLLECTORS[@]}" "${DISABLE_COLLECTORS[@]}"; do
    valid_collector "${item}" || die_usage "invalid collector name '${item}'"
  done

  [[ ${TEXTFILE_DIR} == /* ]] || die_usage "--textfile-dir must be an absolute path"
  if [[ -n ${WEB_CONFIG} && ${WEB_CONFIG} != /* ]]; then
    die_usage "--web-config must be an absolute path"
  fi
  if [[ ${AUTO_UPDATE} == 'true' && ${METHOD} != 'container' ]]; then
    die_usage "--auto-update only applies to --method container"
  fi
  return 0
}

#######################################
# Side-effect helpers (all honor --dry-run)
#######################################

# Run a mutating command, or just print it under --dry-run.
run_cmd() {
  if [[ ${DRY_RUN} == 'true' ]]; then
    log_info "[dry-run] $*"
    return 0
  fi
  log_debug "exec: $*"
  "$@"
}

#######################################
# Write stdin to PATH atomically if content differs. Sets CHANGED=true when
# the file was created or modified.
# Arguments:
#   $1 - destination path   $2 - mode (octal)   $3 - 'backup' to keep old copy
#######################################
write_file() {
  local dest="$1"
  local mode="$2"
  local backup="${3:-}"
  local content
  content="$(cat)"

  if [[ -f ${dest} ]] && [[ "$(cat -- "${dest}")" == "${content}" ]]; then
    log_debug "unchanged: ${dest}"
    return 0
  fi

  CHANGED='true'
  if [[ ${DRY_RUN} == 'true' ]]; then
    log_info "[dry-run] would write ${dest} (mode ${mode}):"
    printf '%s\n' "${content}" | sed 's/^/    | /' >&2
    return 0
  fi

  local dir
  dir="$(dirname -- "${dest}")"
  install -d -m 0755 -- "${dir}"
  if [[ ${backup} == 'backup' && -f ${dest} ]]; then
    cp -a -- "${dest}" "${dest}.bak.$(date +%Y%m%d%H%M%S)"
  fi

  local tmp
  tmp="$(mktemp -- "${dest}.XXXXXX")"
  printf '%s\n' "${content}" >"${tmp}"
  chmod "${mode}" -- "${tmp}"
  mv -f -- "${tmp}" "${dest}"
  restore_context "${dest}"
  log_info "wrote ${dest}"
}

restore_context() {
  if command -v restorecon >/dev/null 2>&1 && [[ ${DRY_RUN} != 'true' ]]; then
    restorecon -F -- "$@" 2>/dev/null || log_warn "restorecon failed on $*"
  fi
  return 0
}

remove_path() {
  local p
  for p in "$@"; do
    if [[ -e ${p} || -L ${p} ]]; then
      run_cmd rm -rf -- "${p:?}"
      log_info "removed ${p}"
    fi
  done
}

#######################################
# Preconditions
#######################################
require_root() {
  if ((EUID != 0)) && [[ ${DRY_RUN} != 'true' ]]; then
    log_fatal "must run as root (try: sudo ${SCRIPT_NAME} $*)"
  fi
}

require_cmds() {
  local missing=()
  local c
  for c in "$@"; do
    command -v "${c}" >/dev/null 2>&1 || missing+=("${c}")
  done
  if ((${#missing[@]} > 0)); then
    log_fatal "missing required commands: ${missing[*]}"
  fi
}

check_platform() {
  local id='' variant=''
  if [[ -r /etc/os-release ]]; then
    # shellcheck disable=SC1091 # system file, not present at lint time
    id="$(. /etc/os-release && printf '%s' "${ID:-}")"
    # shellcheck disable=SC1091 # system file, not present at lint time
    variant="$(. /etc/os-release && printf '%s' "${VARIANT_ID:-}")"
  fi
  if [[ ${id} != 'fedora' ]]; then
    log_warn "untested distro '${id:-unknown}' (built for Fedora IoT); continuing"
  elif [[ ${variant} != 'iot' ]]; then
    log_info "Fedora variant '${variant:-none}' (not IoT); script works here too"
  fi
  if [[ -e /run/ostree-booted ]]; then
    log_debug "ostree system: /usr/local -> $(readlink -f /usr/local)"
  fi
  command -v systemctl >/dev/null 2>&1 || log_fatal "systemd is required"
}

#######################################
# Release resolution and download
#######################################

# Resolve 'latest' by following the releases/latest redirect (no API token,
# no rate limit). Falls back to the REST API.
resolve_version() {
  if [[ ${VERSION} != 'latest' ]]; then
    printf '%s\n' "${VERSION}"
    return 0
  fi
  local url tag
  url="$(curl -fsSLI -o /dev/null -w '%{url_effective}' \
    --retry 3 --connect-timeout 10 "${GH_REPO_URL}/releases/latest")" || url=''
  tag="${url##*/}"
  if ! normalize_version "${tag}" >/dev/null 2>&1; then
    log_debug "redirect lookup failed (${url:-no url}); trying GitHub API"
    tag="$(curl -fsSL --retry 3 --connect-timeout 10 \
      https://api.github.com/repos/prometheus/node_exporter/releases/latest \
      | sed -n 's/.*"tag_name"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' \
      | head -n1)" || tag=''
  fi
  normalize_version "${tag}" \
    || log_fatal "could not resolve the latest node_exporter release; pass --version"
}

installed_version() {
  [[ -x ${BIN_PATH} ]] || return 1
  "${BIN_PATH}" --version 2>&1 \
    | sed -n 's/^node_exporter, version \([^ ]*\).*/\1/p' | head -n1
}

#######################################
# Download, verify, and extract the release binary into TMP_DIR.
# Arguments: $1 version   $2 arch
# Outputs:   path to the extracted binary
#######################################
fetch_release() {
  local ver="$1"
  local arch="$2"
  local base="node_exporter-${ver}.linux-${arch}"
  local url="${GH_REPO_URL}/releases/download/v${ver}"
  local dl_dir="${TMP_DIR}/download"
  local out_dir="${TMP_DIR}/extract"
  mkdir -p -- "${dl_dir}" "${out_dir}"

  log_info "downloading ${base}.tar.gz"
  curl -fsSL --retry 3 --connect-timeout 10 -o "${dl_dir}/${base}.tar.gz" \
    "${url}/${base}.tar.gz" || log_fatal "download failed: ${url}/${base}.tar.gz"
  curl -fsSL --retry 3 --connect-timeout 10 -o "${dl_dir}/sha256sums.txt" \
    "${url}/sha256sums.txt" || log_fatal "download failed: ${url}/sha256sums.txt"

  local expected actual
  expected="$(awk -v f="${base}.tar.gz" '$2 == f { print $1 }' "${dl_dir}/sha256sums.txt")"
  [[ ${expected} =~ ^[0-9a-f]{64}$ ]] \
    || log_fatal "no checksum for ${base}.tar.gz in sha256sums.txt"
  actual="$(sha256sum -- "${dl_dir}/${base}.tar.gz" | awk '{ print $1 }')"
  [[ ${actual} == "${expected}" ]] \
    || log_fatal "checksum mismatch for ${base}.tar.gz (expected ${expected}, got ${actual})"
  log_ok "sha256 verified (${actual:0:16}...)"

  # Extract only the one member we need; never trust archive ownership.
  tar -xzf "${dl_dir}/${base}.tar.gz" -C "${out_dir}" \
    --no-same-owner --no-same-permissions "${base}/node_exporter" \
    || log_fatal "tarball did not contain ${base}/node_exporter"
  printf '%s\n' "${out_dir}/${base}/node_exporter"
}

#######################################
# Firewalld
#######################################
firewalld_active() {
  [[ ${MANAGE_FIREWALL} == 'true' ]] || return 1
  command -v firewall-cmd >/dev/null 2>&1 || return 1
  firewall-cmd --state >/dev/null 2>&1
}

rich_rule() {
  local family="$1" cidr="$2" port="$3"
  printf 'rule family="%s" source address="%s" port port="%s" protocol="tcp" accept' \
    "${family}" "${cidr}" "${port}"
}

configure_firewall() {
  local port="$1"
  if ! firewalld_active; then
    log_info "firewalld not active or disabled by flag; skipping firewall"
    return 0
  fi
  local zone
  zone="$(firewall-cmd --get-default-zone)"

  # Start clean so re-runs with different --allow-from don't accumulate.
  remove_firewall_rules "${port}" quiet

  if ((${#ALLOW_FROM[@]} == 0)); then
    log_warn "opening ${port}/tcp to all sources in zone '${zone}' (use --allow-from to restrict)"
    run_cmd firewall-cmd --permanent --zone="${zone}" --add-port="${port}/tcp" >/dev/null
  else
    local cidr fam
    for cidr in "${ALLOW_FROM[@]}"; do
      fam="$(cidr_family "${cidr}")"
      run_cmd firewall-cmd --permanent --zone="${zone}" \
        --add-rich-rule="$(rich_rule "${fam}" "${cidr}" "${port}")" >/dev/null
      log_info "firewall: allow ${cidr} -> ${port}/tcp (zone ${zone})"
    done
  fi
  run_cmd firewall-cmd --reload >/dev/null
}

remove_firewall_rules() {
  local port="$1"
  local mode="${2:-}"
  firewalld_active || return 0
  local zone rule
  zone="$(firewall-cmd --get-default-zone)"
  if firewall-cmd --permanent --zone="${zone}" --query-port="${port}/tcp" >/dev/null 2>&1; then
    run_cmd firewall-cmd --permanent --zone="${zone}" --remove-port="${port}/tcp" >/dev/null
  fi
  while IFS= read -r rule; do
    [[ -n ${rule} ]] || continue
    run_cmd firewall-cmd --permanent --zone="${zone}" --remove-rich-rule="${rule}" >/dev/null
  done < <(firewall-cmd --permanent --zone="${zone}" --list-rich-rules 2>/dev/null \
    | grep -F "port port=\"${port}\" protocol=\"tcp\"" || true)
  if [[ ${mode} != 'quiet' ]]; then
    run_cmd firewall-cmd --reload >/dev/null
    log_info "firewall rules for ${port}/tcp removed"
  fi
}

#######################################
# Health check
#######################################
wait_healthy() {
  local url="$1"
  local tries="${2:-15}"
  if [[ ${DRY_RUN} == 'true' ]]; then
    log_info "[dry-run] would probe ${url}"
    return 0
  fi
  local -a tls_opts=()
  # TLS via --web-config: probe with -k (self-signed is common on a LAN).
  if [[ -n ${WEB_CONFIG} ]] && grep -q 'tls_server_config' "${WEB_CONFIG}" 2>/dev/null; then
    url="${url/http:/https:}"
    tls_opts+=(-k)
  fi
  local i body
  for ((i = 1; i <= tries; i++)); do
    # Read the whole response before matching. Never pipe curl into
    # `grep -q`: grep exits on the first match, curl gets EPIPE (exit 23),
    # pipefail fails the check, and node_exporter logs "broken pipe" once
    # per remaining metric family.
    if body="$(curl -fsS --max-time 5 "${tls_opts[@]}" "${url}" 2>/dev/null)" \
      && [[ ${body} == *$'\nnode_exporter_build_info'* ]]; then
      log_ok "metrics endpoint healthy: ${url}"
      return 0
    fi
    sleep 1
  done
  # Basic auth returns 401 without credentials: the server is up, just locked.
  local code
  code="$(curl -s -o /dev/null -w '%{http_code}' --max-time 3 "${tls_opts[@]}" "${url}" || true)"
  if [[ ${code} == '401' ]]; then
    log_ok "endpoint up and requiring auth (HTTP 401): ${url}"
    return 0
  fi
  return 1
}

#######################################
# Install: binary method
#######################################
install_binary() {
  local port="$1"
  local ver arch current
  arch="$(map_arch "$(uname -m)")" || log_fatal "unsupported architecture: $(uname -m)"
  ver="$(resolve_version)"
  current="$(installed_version || true)"
  log_info "target node_exporter ${ver} (linux-${arch}); installed: ${current:-none}"

  if [[ -f ${QUADLET_PATH} ]]; then
    log_fatal "container method is installed (${QUADLET_PATH}); run '${SCRIPT_NAME} uninstall' first"
  fi

  local binary_changed='false'
  if [[ ${current} == "${ver}" && ${FORCE} != 'true' ]]; then
    log_ok "node_exporter ${ver} already installed (use --force to reinstall)"
  else
    if [[ ${DRY_RUN} == 'true' ]]; then
      log_info "[dry-run] would download, verify, and install ${ver} to ${BIN_PATH}"
    else
      local new_bin
      new_bin="$(fetch_release "${ver}" "${arch}")"
      "${new_bin}" --version >/dev/null 2>&1 \
        || log_fatal "downloaded binary does not execute on this host"
      if [[ -x ${BIN_PATH} ]]; then
        cp -a -- "${BIN_PATH}" "${BIN_BACKUP}"
      fi
      install -D -m 0755 -o root -g root -- "${new_bin}" "${BIN_PATH}"
      restore_context "${BIN_PATH}"
      log_ok "installed ${BIN_PATH} (${ver})"
    fi
    binary_changed='true'
  fi

  CHANGED='false'
  write_file "${SYSUSERS_PATH}" 0644 < <(render_sysusers)
  if [[ ${CHANGED} == 'true' ]] || ! id -u "${SVC_USER}" >/dev/null 2>&1; then
    run_cmd systemd-sysusers "${SYSUSERS_PATH}"
  fi
  write_file "${TMPFILES_PATH}" 0644 < <(render_tmpfiles)
  run_cmd systemd-tmpfiles --create "${TMPFILES_PATH}"
  restore_context "${STATE_DIR}"

  CHANGED='false'
  write_file "${SYSCONFIG_PATH}" 0644 backup < <(render_sysconfig)
  write_file "${UNIT_PATH}" 0644 < <(render_unit)
  local config_changed="${CHANGED}"

  if [[ -n ${WEB_CONFIG} && ! -r ${WEB_CONFIG} ]]; then
    log_warn "--web-config ${WEB_CONFIG} does not exist yet; the service will fail until it does"
  fi

  configure_firewall "${port}"

  run_cmd systemctl daemon-reload
  run_cmd systemctl enable "${UNIT_NAME}" --quiet
  if [[ ${binary_changed} == 'true' || ${config_changed} == 'true' ]] \
    || ! systemctl is-active --quiet "${UNIT_NAME}"; then
    run_cmd systemctl restart "${UNIT_NAME}"
  fi

  local url
  url="http://$(probe_host "${LISTEN_ADDRESS}"):${port}/metrics"
  if wait_healthy "${url}"; then
    run_cmd rm -f -- "${BIN_BACKUP}"
    return 0
  fi

  log_error "node_exporter failed its health check; recent logs:"
  journalctl -u "${UNIT_NAME}" -n 20 --no-pager >&2 || true
  if [[ ${binary_changed} == 'true' && -x ${BIN_BACKUP} ]]; then
    log_warn "rolling back to the previous binary"
    mv -f -- "${BIN_BACKUP}" "${BIN_PATH}"
    restore_context "${BIN_PATH}"
    systemctl restart "${UNIT_NAME}" || true
  fi
  log_fatal "install failed; see the logs above"
}

#######################################
# Install: container (Quadlet) method
#######################################
install_container() {
  local port="$1"
  require_cmds podman
  if [[ -f ${UNIT_PATH} ]]; then
    log_fatal "binary method is installed (${UNIT_PATH}); run '${SCRIPT_NAME} uninstall' first"
  fi

  local tag
  if [[ ${AUTO_UPDATE} == 'true' ]]; then
    tag='latest'
  else
    tag="v$(resolve_version)"
  fi
  log_info "image ${IMAGE_REPO}:${tag}"

  # Same textfile dir on the host as the binary method, owned by root here
  # (the container reads it through the read-only /host mount).
  if [[ ! -d ${TEXTFILE_DIR} ]]; then
    run_cmd install -d -m 0755 -- "${TEXTFILE_DIR}"
  fi

  CHANGED='false'
  write_file "${QUADLET_PATH}" 0644 backup < <(render_quadlet "${tag}")
  local config_changed="${CHANGED}"

  run_cmd podman pull --quiet "${IMAGE_REPO}:${tag}" >/dev/null

  configure_firewall "${port}"

  # Quadlet generates the .service at daemon-reload; [Install] wires boot start.
  run_cmd systemctl daemon-reload
  if [[ ${config_changed} == 'true' ]] || ! systemctl is-active --quiet "${QUADLET_UNIT}"; then
    run_cmd systemctl restart "${QUADLET_UNIT}"
  fi
  if [[ ${AUTO_UPDATE} == 'true' ]]; then
    run_cmd systemctl enable --now podman-auto-update.timer --quiet
  fi

  local url
  url="http://$(probe_host "${LISTEN_ADDRESS}"):${port}/metrics"
  if ! wait_healthy "${url}" 30; then
    journalctl -u "${QUADLET_UNIT}" -n 20 --no-pager >&2 || true
    log_fatal "container failed its health check; see the logs above"
  fi
}

#######################################
# Actions
#######################################
do_install() {
  require_root install
  require_cmds curl tar sha256sum awk sed install systemctl
  check_platform
  TMP_DIR="$(mktemp -d)"

  local port
  port="$(listen_port "${LISTEN_ADDRESS}")"
  case "${METHOD}" in
    binary) install_binary "${port}" ;;
    container) install_container "${port}" ;;
    *) log_fatal "unreachable method ${METHOD}" ;;
  esac

  if [[ ${DRY_RUN} == 'true' ]]; then
    log_info "dry-run complete; nothing was changed"
    return 0
  fi
  log_ok "node_exporter (${METHOD}) is running on ${LISTEN_ADDRESS}"
  printf 'Prometheus scrape target: %s:%s\n' "$(hostname -f 2>/dev/null || hostname)" "${port}"
}

do_uninstall() {
  require_root uninstall
  local port=''
  if [[ -r ${SYSCONFIG_PATH} ]]; then
    port="$(sed -n 's/.*--web.listen-address=[^ "]*:\([0-9]*\).*/\1/p' "${SYSCONFIG_PATH}" | head -n1)"
  elif [[ -r ${QUADLET_PATH} ]]; then
    port="$(sed -n 's/.*--web.listen-address=[^ ]*:\([0-9]*\).*/\1/p' "${QUADLET_PATH}" | head -n1)"
  fi
  port="${port:-$(listen_port "${LISTEN_ADDRESS}")}"

  if [[ -f ${UNIT_PATH} ]]; then
    run_cmd systemctl disable --now "${UNIT_NAME}" --quiet || true
  fi
  if [[ -f ${QUADLET_PATH} ]]; then
    run_cmd systemctl stop "${QUADLET_UNIT}" || true
  fi

  remove_path "${UNIT_PATH}" "${QUADLET_PATH}" "${SYSCONFIG_PATH}" \
    "${BIN_PATH}" "${BIN_BACKUP}" "${TMPFILES_PATH}" "${SYSUSERS_PATH}"
  run_cmd systemctl daemon-reload
  remove_firewall_rules "${port}"

  if [[ ${PURGE} == 'true' ]]; then
    remove_path "${STATE_DIR}"
    if id -u "${SVC_USER}" >/dev/null 2>&1; then
      run_cmd userdel "${SVC_USER}"
      log_info "removed user ${SVC_USER}"
    fi
    if command -v podman >/dev/null 2>&1; then
      run_cmd podman image rm --ignore "${IMAGE_REPO}" >/dev/null 2>&1 || true
    fi
  else
    log_info "kept ${STATE_DIR} and user '${SVC_USER}' (use --purge to remove)"
  fi
  log_ok "node_exporter uninstalled"
}

do_status() {
  local unit='' method=''
  if [[ -f ${QUADLET_PATH} ]]; then
    unit="${QUADLET_UNIT}" method='container'
  elif [[ -f ${UNIT_PATH} ]]; then
    unit="${UNIT_NAME}" method='binary'
  else
    printf 'node_exporter: not installed by %s\n' "${SCRIPT_NAME}"
    exit 3 # LSB: program is not running / not installed
  fi

  local listen port ver state
  local cfg="${SYSCONFIG_PATH}"
  [[ ${method} == 'container' ]] && cfg="${QUADLET_PATH}"
  listen="$(grep -o -- '--web.listen-address=[^ "]*' "${cfg}" 2>/dev/null \
    | head -n1 | cut -d= -f2 || true)"
  listen="${listen:-${LISTEN_ADDRESS}}"
  port="$(listen_port "${listen}" || printf '9100')"
  state="$(systemctl is-active "${unit}" 2>/dev/null || true)"
  if [[ ${method} == 'binary' ]]; then
    ver="$(installed_version || printf 'unknown')"
  else
    ver="$(sed -n 's/^Image=.*:\(.*\)$/\1/p' "${QUADLET_PATH}")"
  fi

  printf 'method:   %s\nunit:     %s (%s)\nversion:  %s\nlisten:   %s\n' \
    "${method}" "${unit}" "${state}" "${ver}" "${listen}"
  if wait_healthy "http://$(probe_host "${listen}"):${port}/metrics" 2; then
    printf 'probe:    ok\n'
  else
    printf 'probe:    FAILED\n'
    exit 1
  fi
}

main() {
  trap '__on_error "$?" "${LINENO}" "${BASH_COMMAND}"' ERR
  trap cleanup EXIT
  parse_args "$@"
  log_debug "action=${ACTION} method=${METHOD} version=${VERSION} listen=${LISTEN_ADDRESS}"
  case "${ACTION}" in
    install) do_install ;;
    uninstall) do_uninstall ;;
    status) do_status ;;
    *) die_usage "unknown action ${ACTION}" ;;
  esac
}

# Allow `source`-ing for unit tests without running main.
if [[ ${BASH_SOURCE[0]} == "${0}" ]]; then
  main "$@"
fi
