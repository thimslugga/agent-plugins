#!/usr/bin/env bash

# Install or upgrade JavaScript/TypeScript tools (npm -g):
#   typescript  TypeScript 7 compiler (tsc); `tsc --lsp --stdio` is its
#               language server. It has no tsserver, so it replaces
#               typescript-language-server. https://www.typescriptlang.org/
#   oxlint      Oxc linter; `oxlint --lsp` is its language server.
#               https://oxc.rs/docs/guide/usage/linter
#   oxfmt       Oxc formatter (Prettier-compatible).
#               https://oxc.rs/docs/guide/usage/formatter
#   eslint      ESLint CLI. https://eslint.org/
#   prettier    Prettier formatter. https://prettier.io/
#
# Per-project only, so not installed here: type-aware backends (tsrs or
# oxlint-tsgolint), ESLint plugins (including ones oxlint loads through
# `jsPlugins`) and Prettier plugins. Add them as devDependencies in each project.
#
# Usage: install-js-tools.sh [-h]
# Env:   TYPESCRIPT_VERSION, OXLINT_VERSION, OXFMT_VERSION, ESLINT_VERSION,
#        PRETTIER_VERSION (default: latest)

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

Install or upgrade typescript, oxlint, oxfmt, eslint and prettier globally
with npm.

Env: TYPESCRIPT_VERSION, OXLINT_VERSION, OXFMT_VERSION, ESLINT_VERSION,
     PRETTIER_VERSION pin versions (default: latest).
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

# Install or upgrade global npm packages; npm rejects an unsupported Node.
# Arguments: One or more package specs (name@version).
# Outputs: Stderr: progress. Returns: 0 on success; exits 1 on failure.
install_packages() {
  info "Installing with npm: $*"
  npm install --global --engine-strict "$@"
}

# Log the installed version of each tool.
# Arguments: None. Outputs: Stderr: versions. Returns: 0; exits 1 if missing.
report_versions() {
  local tsc_version oxlint_version oxfmt_version eslint_version prettier_version
  hash -r
  tsc_version="$(tsc --version)"
  oxlint_version="$(oxlint --version)"
  oxfmt_version="$(oxfmt --version)"
  eslint_version="$(eslint --version)"
  prettier_version="$(prettier --version)"
  oxlint_version="${oxlint_version#Version: }" # Oxc prints "Version: X".
  oxfmt_version="${oxfmt_version#Version: }"
  tsc_version="${tsc_version#Version }" # tsc prints "Version X".
  info "Installed: typescript ${tsc_version}, oxlint ${oxlint_version}, oxfmt ${oxfmt_version}," \
    "eslint ${eslint_version}, prettier ${prettier_version}"
}

# Coordinate the install.
# Arguments: Zero or more arguments, passed to parse_args.
# Outputs: Stderr: progress. Returns: 0 on success; exits nonzero on failure.
main() {
  setup_runtime
  parse_args "$@"
  shift $((OPTIND - 1))
  (($# == 0)) || die --status=2 "Unexpected argument: $1 (use -h)."

  need node
  need npm

  install_packages \
    "typescript@${TYPESCRIPT_VERSION:-latest}" \
    "oxlint@${OXLINT_VERSION:-latest}" \
    "oxfmt@${OXFMT_VERSION:-latest}" \
    "eslint@${ESLINT_VERSION:-latest}" \
    "prettier@${PRETTIER_VERSION:-latest}"
  report_versions
}

main "$@"
