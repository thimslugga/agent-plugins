#!/usr/bin/env bash

# Install git-cliff (changelog generator) from GitHub release binaries.
# Source: https://github.com/orhun/git-cliff
# Docs:   https://git-cliff.org/docs/installation/binary-releases
#
# Usage: install-git-cliff.sh [-f] [-d DIR] [-v VERSION]
# Env:   GIT_CLIFF_VERSION (e.g. 2.14.2), GIT_CLIFF_INSTALL_DIR
#
# Default install dir: the directory of an existing `git-cliff` on PATH
# (upgrade in place), else ~/.local/bin. Also installs the man page and the
# bash, zsh and fish completions under ${XDG_DATA_HOME:-~/.local/share}.

readonly REPO='orhun/git-cliff'
readonly LATEST_URL="https://github.com/${REPO}/releases/latest"
readonly DOWNLOAD_URL="https://github.com/${REPO}/releases/download"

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
Usage: ${BASH_SOURCE[0]##*/} [-f] [-d DIR] [-v VERSION]

Install git-cliff from a GitHub release binary, with its man page and
bash, zsh and fish completions.

Options:
  -v VERSION  Version to install, e.g. 2.14.2 (default: latest release).
  -d DIR      Install directory (default: dir of existing git-cliff, else ~/.local/bin).
  -f          Reinstall even if the same version is already installed.
  -h          Show this help.

Env: GIT_CLIFF_VERSION, GIT_CLIFF_INSTALL_DIR (options take precedence).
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

# Parse options into globals version, install_dir and force.
# Arguments: Zero or more arguments; accepts -v, -d, -f, -h.
# Outputs: Usage on stdout; errors on stderr.
# Returns: 0 on success; exits 0 for help or 2 for bad options.
parse_args() {
  local option
  while getopts ':v:d:fh' option; do
    case "${option}" in
      v) version="${OPTARG}" ;;
      d) install_dir="${OPTARG}" ;;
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

# Print the Rust target triple for this host.
# Arguments: None. Outputs: Stdout: triple. Returns: 0; exits 1 if unsupported.
detect_target() {
  local os arch kernel machine
  kernel="$(uname -s)"
  machine="$(uname -m)"
  case "${kernel}" in
    Linux) os='unknown-linux-gnu' ;;
    Darwin) os='apple-darwin' ;;
    *) die "Unsupported OS: ${kernel}" ;;
  esac
  case "${machine}" in
    x86_64 | amd64) arch='x86_64' ;;
    aarch64 | arm64) arch='aarch64' ;;
    i686 | i386) arch='i686' ;;
    *) die "Unsupported architecture: ${machine}" ;;
  esac
  [[ ${arch}-${os} != i686-apple-darwin ]] || die 'No i686 macOS build exists.'
  printf '%s-%s\n' "${arch}" "${os}"
}

# Print the newest release version from the /releases/latest redirect
# (avoids the GitHub API rate limit).
# Arguments: None. Outputs: Stdout: version such as 2.14.2.
# Returns: 0 on success; exits 1 on failure.
latest_version() {
  local url
  url="$(curl -fsSLI -o /dev/null -w '%{url_effective}' "${LATEST_URL}")" \
    || die "Could not query ${LATEST_URL}"
  [[ ${url} == */tag/v* ]] || die "Unexpected latest-release URL: ${url}"
  printf '%s\n' "${url##*/tag/v}"
}

# Print the version of an installed git-cliff binary, or nothing.
# Arguments: Exactly 1: path to binary. Outputs: Stdout: version or empty.
# Returns: 0 always.
installed_version() {
  local binary="$1"
  [[ -x ${binary} ]] || return 0
  "${binary}" --version 2> /dev/null | awk '{print $2}' || true
}

# Print the SHA-512 of a file.
# Arguments: Exactly 1: file path. Outputs: Stdout: hex digest. Returns: 0.
sha512_of() {
  local file="$1"
  if command -v sha512sum > /dev/null; then
    sha512sum "${file}" | cut -d ' ' -f 1
  else
    shasum -a 512 "${file}" | cut -d ' ' -f 1
  fi
}

# Download the release archive and verify its checksum.
# Arguments: Exactly 3: version, target triple, destination dir.
# Outputs: Stdout: archive path. Stderr: progress.
# Returns: 0 on success; exits 1 on download or checksum failure.
download_archive() {
  local ver="$1"
  local target="$2"
  local dest="$3"
  local asset="git-cliff-${ver}-${target}.tar.gz"
  local url="${DOWNLOAD_URL}/v${ver}/${asset}"
  local expected actual

  info "Downloading ${url}"
  curl -fsSL -o "${dest}/${asset}" "${url}" || die "Download failed: ${url}"
  expected="$(curl -fsSL "${url}.sha512" | cut -d ' ' -f 1)" \
    || die "Checksum download failed: ${url}.sha512"
  actual="$(sha512_of "${dest}/${asset}")"
  [[ -n ${expected} && ${expected} == "${actual}" ]] \
    || die "Checksum mismatch (expected ${expected}, got ${actual})."
  info "Checksum OK"
  printf '%s\n' "${dest}/${asset}"
}

# Extract the archive; install the binary atomically, plus man page and
# shell completions.
# Arguments: Exactly 3: archive path, version, install dir.
# Outputs: Stderr: progress. Returns: 0 on success; exits 1 on failure.
install_files() {
  local archive="$1"
  local ver="$2"
  local dir="$3"
  local work_dir src data_dir
  work_dir="$(dirname "${archive}")"
  src="${work_dir}/git-cliff-${ver}"
  data_dir="${XDG_DATA_HOME:-${HOME}/.local/share}"

  tar -xzf "${archive}" -C "${work_dir}"
  [[ -f ${src}/git-cliff ]] || die "Binary not found in archive: ${archive}"

  mkdir -p "${dir}"
  install -m 0755 "${src}/git-cliff" "${dir}/.git-cliff.new"
  mv -f "${dir}/.git-cliff.new" "${dir}/git-cliff"

  install -Dm 0644 "${src}/man/git-cliff.1" \
    "${data_dir}/man/man1/git-cliff.1"
  install -Dm 0644 "${src}/completions/git-cliff.bash" \
    "${data_dir}/bash-completion/completions/git-cliff"
  install -Dm 0644 "${src}/completions/_git-cliff" \
    "${data_dir}/zsh/site-functions/_git-cliff"
  install -Dm 0644 "${src}/completions/git-cliff.fish" \
    "${data_dir}/fish/vendor_completions.d/git-cliff.fish"
  info "Installed man page and completions under ${data_dir}"
}

# Coordinate the install.
# Arguments: Zero or more arguments, passed to parse_args.
# Outputs: Stderr: progress. Returns: 0 on success; exits nonzero on failure.
main() {
  version="${GIT_CLIFF_VERSION:-}"
  install_dir="${GIT_CLIFF_INSTALL_DIR:-}"
  force=0
  tmp_dir=''

  setup_runtime
  parse_args "$@"
  shift $((OPTIND - 1))
  (($# == 0)) || die --status=2 "Unexpected argument: $1 (use -h)."

  local tool
  for tool in curl tar gzip awk install; do need "${tool}"; done

  if [[ -z ${install_dir} ]]; then
    local existing
    existing="$(command -v git-cliff || true)"
    install_dir="${existing:+$(dirname "${existing}")}"
    install_dir="${install_dir:-${HOME}/.local/bin}"
  fi

  local target current archive installed
  target="$(detect_target)"
  [[ -n ${version} ]] || version="$(latest_version)"
  version="${version#v}"
  current="$(installed_version "${install_dir}/git-cliff")"

  if [[ ${current} == "${version}" && ${force} -eq 0 ]]; then
    info "git-cliff ${version} is already installed in ${install_dir} (use -f to reinstall)."
    return 0
  fi
  info "Installing git-cliff ${version} (${target}) into ${install_dir}${current:+ (replacing ${current})}"

  tmp_dir="$(mktemp -d)"
  # The subshell already logged why; exit without a second ERR-trap line.
  # shellcheck disable=SC2310 # download_archive checks every step with || die.
  archive="$(download_archive "${version}" "${target}" "${tmp_dir}")" || exit
  install_files "${archive}" "${version}" "${install_dir}"

  installed="$("${install_dir}/git-cliff" --version)"
  info "Installed: ${installed}"
  case ":${PATH}:" in
    *":${install_dir}:"*) ;;
    *) warn "${install_dir} is not on PATH; add it to your shell profile." ;;
  esac
}

main "$@"
