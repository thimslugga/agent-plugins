#!/usr/bin/env bash

# Install or upgrade YAML tooling for editors and the CLI:
#   ryl                  YAML linter/formatter; `ryl server` is its LSP.
#                        https://github.com/owenlamont/ryl (via uv tool)
#   yaml-language-server Red Hat's schema-aware YAML LSP; runs alongside ryl.
#                        https://github.com/redhat-developer/yaml-language-server
#                        (via npm -g)
# Editor setup: https://ryl-docs.pages.dev/editor-integration/
#
# Usage: install-yaml-tools.sh [-h]
# Env:   RYL_VERSION, YAML_LS_VERSION (default: latest)

readonly YAML_LS_MIN_NODE_MAJOR=22
readonly YAML_LS_MIN_NODE_MINOR=13

# Write timestamped diagnostics; message text is never interpreted as escapes.
# Arguments: At least 1: level, then message parts.
# Outputs: Stderr: timestamped message. Stdout: None.
# Returns: 0 on success; nonzero if logging fails.
log() {
  local level="$1"
  shift
  local timestamp

  if ((BASH_VERSINFO[0] * 100 + BASH_VERSINFO[1] >= 402)); then
    printf -v timestamp '%(%Y-%m-%dT%H:%M:%S%z)T' -1
  else
    timestamp="$(date +'%Y-%m-%dT%H:%M:%S%z')"
  fi
  printf '[%s] %-5s %s\n' "${timestamp}" "${level}" "$*" >&2
}

# Arguments: Zero or more message parts. Outputs: INFO on stderr. Returns: 0.
info() {
  log 'INFO' "$@"
}

# Arguments: Zero or more message parts. Outputs: ERROR on stderr. Returns: 0.
error() {
  log 'ERROR' "$@"
}

# Log an error and terminate.
# Arguments: Zero or more: optional --status=N (default 1), then message parts.
# Outputs: Stderr: ERROR message. Stdout: None.
# Returns: Does not return; exits with the requested status.
die() {
  local status=1
  if [[ ${1:-} == --status=* ]]; then
    status="${1#--status=}"
    shift
  fi
  error "$@"
  exit "${status}"
}

# Arguments: None. Outputs: usage on stdout. Returns: 0 on success.
usage() {
  cat <<EOF
Usage: ${BASH_SOURCE[0]##*/} [-h]

Install or upgrade ryl (uv tool) and yaml-language-server (npm -g).

Env: RYL_VERSION, YAML_LS_VERSION pin versions (default: latest).
EOF
}

# Enable strict execution settings.
# Arguments: None. Outputs: None. Returns: 0 on success.
setup_runtime() {
  set -euo pipefail
  set -o errtrace
  shopt -s inherit_errexit 2>/dev/null || true # Bash < 4.4 lacks this option.
  trap 'die --status="$?" "Command failed at line ${LINENO}."' ERR
  return 0
}

# Parse help options. OPTIND identifies remaining arguments.
# Arguments: Zero or more arguments; accepts -h.
# Outputs: Usage on stdout; errors on stderr.
# Returns: 0 on success; exits 0 for help or 2 for bad options.
parse_args() {
  local option
  while getopts ':h' option; do
    case "${option}" in
      h)
        usage
        exit 0
        ;;
      *) die --status=2 "Unexpected option '-${OPTARG}' (use -h)." ;;
    esac
  done
  return 0
}

# Arguments: Exactly 1: command name.
# Outputs: Stderr: ERROR if missing. Returns: 0 if present; exits 1 otherwise.
need() {
  local cmd="$1"
  command -v "${cmd}" >/dev/null || die "Missing required tool: ${cmd}"
}

# Exit unless node meets yaml-language-server's engines requirement.
# Arguments: None. Outputs: Stderr: ERROR if too old.
# Returns: 0 when supported; exits 1 otherwise.
require_node_version() {
  local node_version major minor
  node_version="$(node --version)"
  node_version="${node_version#v}"
  IFS=. read -r major minor _ <<<"${node_version}"
  if ((major < YAML_LS_MIN_NODE_MAJOR || (\
    major == YAML_LS_MIN_NODE_MAJOR && minor < YAML_LS_MIN_NODE_MINOR))); then
    die "yaml-language-server needs Node >= ${YAML_LS_MIN_NODE_MAJOR}.${YAML_LS_MIN_NODE_MINOR}; found ${node_version}."
  fi
}

# Install or upgrade ryl as a uv tool.
# Arguments: Exactly 1: version, or empty for latest.
# Outputs: Stderr: progress. Returns: 0 on success; exits 1 on failure.
install_ryl() {
  local ver="$1"
  info "Installing ryl ${ver:-(latest)} with uv"
  uv tool install --upgrade "ryl${ver:+==${ver}}"
}

# Install or upgrade yaml-language-server as a global npm package.
# Arguments: Exactly 1: version, or empty for latest.
# Outputs: Stderr: progress. Returns: 0 on success; exits 1 on failure.
install_yaml_ls() {
  local ver="$1"
  info "Installing yaml-language-server ${ver:-(latest)} with npm"
  npm install --global "yaml-language-server@${ver:-latest}"
}

# Log the installed version of each tool.
# Arguments: None. Outputs: Stderr: versions. Returns: 0; exits 1 if missing.
report_versions() {
  local ryl_version yaml_ls_version
  hash -r
  ryl_version="$(ryl --version)"
  yaml_ls_version="$(yaml-language-server --version)"
  info "Installed: ${ryl_version}, yaml-language-server ${yaml_ls_version}"
}

# Coordinate the install.
# Arguments: Zero or more arguments, passed to parse_args.
# Outputs: Stderr: progress. Returns: 0 on success; exits nonzero on failure.
main() {
  setup_runtime
  parse_args "$@"
  shift $((OPTIND - 1))
  (($# == 0)) || die --status=2 "Unexpected argument: $1 (use -h)."

  local tool
  for tool in uv node npm; do need "${tool}"; done
  require_node_version

  install_ryl "${RYL_VERSION:-}"
  install_yaml_ls "${YAML_LS_VERSION:-}"
  report_versions
}

main "$@"
