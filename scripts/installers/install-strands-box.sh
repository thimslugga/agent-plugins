#!/usr/bin/env bash

# Install Strands Box: the `box` CLI and Box Core, from GitHub releases.
# Source: https://github.com/strands-agents/box
# Docs:   https://github.com/strands-agents/box/blob/main/docs/cli/install.md
#
# Usage: install-strands-box.sh [-f] [-c DIR] [-v VERSION]
# Env:   BOX_VERSION (e.g. 0.3.1), BOX_CORE_DIR
#
# Both tools are a binary named `box`, so only the CLI goes on PATH:
#   box CLI   upstream install.sh; release in ~/.strands/box/packages, linked
#             from ~/.local/bin/box. Shell startup files are never edited.
#   Box Core  upstream download.sh; unpacked into BOX_CORE_DIR (default
#             ${XDG_DATA_HOME:-~/.local/share}/box-core), with a launcher
#             at ~/.local/bin/box-core that runs it from there.
# Both upstream scripts verify the release against SHA256SUMS.txt.

readonly REPO='strands-agents/box'
readonly RAW_URL="https://raw.githubusercontent.com/${REPO}/main"
readonly LATEST_URL="https://github.com/${REPO}/releases/latest"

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

# Arguments: Zero or more message parts. Outputs: WARN on stderr. Returns: 0.
warn() {
  log 'WARN' "$@"
}

# Log an error and terminate. The EXIT trap handles cleanup.
# Arguments: Zero or more: optional --status=N (default 1), then message parts.
# Outputs: Stderr: ERROR message. Stdout: None.
# Returns: Does not return; exits with the requested status.
die() {
  local status=1
  if [[ ${1:-} == --status=* ]]; then
    status="${1#--status=}"
    shift
  fi
  log 'ERROR' "$@"
  exit "${status}"
}

# Arguments: None. Outputs: usage on stdout. Returns: 0 on success.
usage() {
  cat << EOF
Usage: ${BASH_SOURCE[0]##*/} [-f] [-c DIR] [-v VERSION]

Install Strands Box: the box CLI (linked as ~/.local/bin/box) and Box Core
(unpacked into a directory, with a launcher at ~/.local/bin/box-core).

Options:
  -v VERSION  Release to install, e.g. 0.3.1 (default: latest stable release).
  -c DIR      Box Core directory (default: \${XDG_DATA_HOME:-~/.local/share}/box-core).
  -f          Re-download Box Core even if that version is already there.
              (The box CLI installer skips a release you already have.)
  -h          Show this help.

Env: BOX_VERSION, BOX_CORE_DIR (options take precedence).
EOF
}

# Enable execution settings and remove the temp dir on exit.
# Arguments: None. Outputs: None. Returns: 0 on success.
setup_runtime() {
  set -euo pipefail
  set -o errtrace
  shopt -s inherit_errexit 2> /dev/null || true # Bash < 4.4 lacks this option.
  trap 'die --status="$?" "Command failed at line ${LINENO}."' ERR
  trap 'rm -rf "${tmp_dir:-}"' EXIT
  return 0
}

# Parse options into globals version, core_dir and force.
# Arguments: Zero or more arguments; accepts -v, -c, -f, -h.
# Outputs: Usage on stdout; errors on stderr.
# Returns: 0 on success; exits 0 for help or 2 for bad options.
parse_args() {
  local option
  while getopts ':v:c:fh' option; do
    case "${option}" in
      v) version="${OPTARG}" ;;
      c) core_dir="${OPTARG}" ;;
      f) force=1 ;;
      h)
        usage
        exit 0
        ;;
      :) die --status=2 "Option '-${OPTARG}' needs an argument (use -h)." ;;
      *) die --status=2 "Unexpected option '-${OPTARG}' (use -h)." ;;
    esac
  done
  return 0
}

# Arguments: Exactly 1: command name.
# Outputs: Stderr: ERROR if missing. Returns: 0 if present; exits 1 otherwise.
need() {
  local cmd="$1"
  command -v "${cmd}" > /dev/null || die "Missing required tool: ${cmd}"
}

# Print the newest stable release version from the /releases/latest redirect.
# Arguments: None. Outputs: Stdout: version such as 0.3.1.
# Returns: 0 on success; exits 1 on failure.
latest_version() {
  local url
  url="$(curl -fsSLI -o /dev/null -w '%{url_effective}' "${LATEST_URL}")" \
    || die "Could not query ${LATEST_URL}"
  [[ ${url} == */tag/v* ]] || die "Unexpected latest-release URL: ${url}"
  printf '%s\n' "${url##*/tag/v}"
}

# Print the version of a box binary, or nothing.
# Arguments: Exactly 1: path to binary. Outputs: Stdout: version or empty.
# Returns: 0 always.
installed_version() {
  local binary="$1"
  [[ -x ${binary} ]] || return 0
  "${binary}" --version 2> /dev/null | awk '{print $2}' || true
}

# Download an upstream installer script into tmp_dir.
# Arguments: Exactly 1: script name. Outputs: Stdout: local path.
# Returns: 0 on success; exits 1 on failure.
fetch_script() {
  local name="$1"
  curl -fsSL -o "${tmp_dir}/${name}" "${RAW_URL}/${name}" \
    || die "Download failed: ${RAW_URL}/${name}"
  printf '%s\n' "${tmp_dir}/${name}"
}

# Install or upgrade the box CLI with the upstream installer.
# Arguments: None; uses global version.
# Outputs: Stderr: progress. Returns: 0 on success; exits 1 on failure.
install_cli() {
  local script
  script="$(fetch_script install.sh)"
  info "Installing box CLI ${version}"
  BOX_VERSION="${version}" BOX_NO_MODIFY_PATH=1 sh "${script}" \
    || die 'box CLI install failed.'
  case ":${PATH}:" in
    *":${HOME}/.local/bin:"*) ;;
    *) warn "${HOME}/.local/bin is not on PATH; add it to your shell profile." ;;
  esac
}

# Download Box Core with the upstream downloader, unless already current.
# Arguments: None; uses globals version, core_dir, force.
# Outputs: Stderr: progress. Returns: 0 on success; exits 1 on failure.
install_core() {
  local current script
  current="$(installed_version "${core_dir}/box")"
  if [[ ${current} == "${version}" && ${force} -eq 0 ]]; then
    info "Box Core ${version} is already in ${core_dir} (use -f to re-download)."
    return 0
  fi
  script="$(fetch_script download.sh)"
  info "Downloading Box Core ${version} into ${core_dir}${current:+ (replacing ${current})}"
  BOX_VERSION="v${version}" BOX_DOWNLOAD_DIR="${core_dir}" sh "${script}" \
    || die 'Box Core download failed.'
}

# Write ~/.local/bin/box-core, a launcher that execs Box Core from core_dir
# so it still finds its helper binaries next to it. Replaced atomically.
# Arguments: None; uses global core_dir.
# Outputs: Stderr: progress. Returns: 0 on success; exits 1 on failure.
install_core_launcher() {
  local bin_dir="${HOME}/.local/bin"
  local launcher="${bin_dir}/box-core"
  mkdir -p "${bin_dir}"
  {
    printf '#!/usr/bin/env bash\n'
    printf '# Box Core launcher, written by %s.\n' "${BASH_SOURCE[0]##*/}"
    printf 'exec %q "$@"\n' "${core_dir}/box"
  } > "${launcher}.new"
  chmod 0755 "${launcher}.new"
  mv -f "${launcher}.new" "${launcher}"
  info "Wrote launcher ${launcher}"
}

# Coordinate the install.
# Arguments: Zero or more arguments, passed to parse_args.
# Outputs: Stderr: progress. Returns: 0 on success; exits nonzero on failure.
main() {
  version="${BOX_VERSION:-}"
  core_dir="${BOX_CORE_DIR:-${XDG_DATA_HOME:-${HOME}/.local/share}/box-core}"
  force=0
  tmp_dir=''

  setup_runtime
  parse_args "$@"
  shift $((OPTIND - 1))
  (($# == 0)) || die --status=2 "Unexpected argument: $1 (use -h)."

  local tool
  for tool in curl sh tar awk; do need "${tool}"; done

  [[ -n ${version} ]] || version="$(latest_version)"
  version="${version#v}"
  tmp_dir="$(mktemp -d)"

  install_cli
  install_core
  install_core_launcher

  local cli_version core_version
  cli_version="$(installed_version "${HOME}/.local/bin/box")"
  core_version="$(installed_version "${HOME}/.local/bin/box-core")"
  info "box CLI:  ${cli_version:-unknown} (${HOME}/.local/bin/box)"
  info "Box Core: ${core_version:-unknown} (${HOME}/.local/bin/box-core -> ${core_dir}/box)"
}

main "$@"
