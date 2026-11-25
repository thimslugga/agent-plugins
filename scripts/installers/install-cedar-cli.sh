#!/usr/bin/env bash

# Install the Cedar policy CLI (cedar) from GitHub release binaries, and the
# Dogwood policy CLI (dogwood) from crates.io with cargo.
# Source: https://github.com/cedar-policy/cedar/tree/main/cedar-policy-cli
#         https://github.com/dogwood-policy/dogwood/tree/main/dogwood-cli
# Docs:   https://dogwood-policy.github.io/dogwood/
#
# Usage: install-cedar-cli.sh [-f] [-D] [-d DIR] [-v VERSION] [-w VERSION]
#                             [-F FEATURES]
# Env:   CEDAR_VERSION (e.g. 4.15.0), CEDAR_INSTALL_DIR,
#        DOGWOOD_VERSION (e.g. 1.2.0), DOGWOOD_FEATURES (e.g. mcp-schema)
#
# cedar default install dir: the directory of an existing `cedar` on PATH
# (upgrade in place), else ~/.local/bin. Alternative: cargo install
# cedar-policy-cli
#
# dogwood has no release binaries; it is built with `cargo install
# dogwood-cli`, which puts it in cargo's bin dir (usually ~/.cargo/bin).

readonly REPO='cedar-policy/cedar'
readonly TAG_PREFIX='cedar-policy-cli-v'
readonly API_URL="https://api.github.com/repos/${REPO}/releases?per_page=30"
readonly DOWNLOAD_URL="https://github.com/${REPO}/releases/download"
readonly DOGWOOD_CRATE='dogwood-cli'

# Write timestamped diagnostics; message text is never interpreted as escapes.
# Arguments: At least 2: level, tag color (may be empty), then message parts.
# Outputs: Stderr: timestamped message. Stdout: None.
# Returns: 0 on success; nonzero if logging fails.
log() {
  local level="$1"
  local tag_color="$2"
  shift 2
  local timestamp

  if ((BASH_VERSINFO[0] * 100 + BASH_VERSINFO[1] >= 402)); then
    printf -v timestamp '%(%Y-%m-%dT%H:%M:%S%z)T' -1
  else
    timestamp="$(date +'%Y-%m-%dT%H:%M:%S%z')"
  fi
  printf '[%s] %s%-5s%s %s\n' \
    "${timestamp}" "${tag_color}" "${level}" "${color_reset:-}" "$*" >&2
}

# Arguments: Zero or more message parts.
# Outputs: INFO on stderr; stdout: None.
# Returns: 0 on success; nonzero if logging fails.
info() {
  log 'INFO' '' "$@"
}

# Arguments: Zero or more message parts.
# Outputs: WARN on stderr; stdout: None.
# Returns: 0 on success; nonzero if logging fails.
warn() {
  log 'WARN' '' "$@"
}

# Arguments: Zero or more message parts.
# Outputs: ERROR on stderr; stdout: None.
# Returns: 0 on success; nonzero if logging fails.
error() {
  log 'ERROR' "${color_red:-}" "$@"
}

# Log an error and terminate. An EXIT trap, if installed, handles cleanup.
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
Usage: ${BASH_SOURCE[0]##*/} [-f] [-D] [-d DIR] [-v VERSION] [-w VERSION] [-F FEATURES]

Install the Cedar policy CLI (cedar) from a GitHub release binary, and the
Dogwood policy CLI (dogwood) from crates.io with cargo.

Options:
  -v VERSION   cedar version, e.g. 4.15.0 (default: latest CLI release).
  -d DIR       cedar install directory (default: dir of existing cedar, else ~/.local/bin).
  -w VERSION   dogwood version, e.g. 1.2.0 (default: latest on crates.io).
  -F FEATURES  dogwood cargo features, e.g. mcp-schema (comma-separated).
  -D           Skip dogwood; install cedar only.
  -f           Reinstall even if the same version is already installed.
  -h           Show this help.

Env: CEDAR_VERSION, CEDAR_INSTALL_DIR, DOGWOOD_VERSION, DOGWOOD_FEATURES
(options take precedence). dogwood needs cargo (https://rustup.rs).
EOF
}

# Enable execution settings and remove the temp dir on exit.
# Arguments: None. Outputs: None. Returns: 0 on success.
setup_runtime() {
  set -euo pipefail
  set -o errtrace
  shopt -s inherit_errexit 2>/dev/null || true # Bash < 4.4 lacks this option.
  trap 'die --status="$?" "Command failed at line ${LINENO}."' ERR
  trap 'rm -rf "${tmp_dir:-}"' EXIT
  return 0
}

# Parse options into globals version, install_dir, dogwood_version,
# dogwood_features, skip_dogwood and force.
# Arguments: Zero or more arguments; accepts -v, -d, -w, -F, -D, -f, -h.
# Outputs: Usage on stdout; errors on stderr.
# Returns: 0 on success; exits 0 for help or 2 for bad options.
parse_args() {
  local option
  while getopts ':v:d:w:F:Dfh' option; do
    case "${option}" in
      v) version="${OPTARG}" ;;
      d) install_dir="${OPTARG}" ;;
      w) dogwood_version="${OPTARG}" ;;
      F) dogwood_features="${OPTARG}" ;;
      D) skip_dogwood=1 ;;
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
  command -v "${cmd}" >/dev/null || die "Missing required tool: ${cmd}"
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
    *) die "Unsupported architecture: ${machine}" ;;
  esac
  printf '%s-%s\n' "${arch}" "${os}"
}

# Print the newest CLI release version (the repo also tags core and symcc).
# Arguments: None. Outputs: Stdout: version such as 4.15.0.
# Returns: 0 on success; exits 1 if no CLI release is found.
latest_version() {
  local tag
  tag="$(curl -fsSL "${API_URL}" \
    | grep -o "\"tag_name\": *\"${TAG_PREFIX}[^\"]*\"" \
    | head -n 1 | cut -d '"' -f 4)" \
    || die "Could not query ${API_URL}"
  [[ -n ${tag} ]] || die "No ${TAG_PREFIX}* release found."
  printf '%s\n' "${tag#"${TAG_PREFIX}"}"
}

# Print the version of an installed cedar binary, or nothing.
# Arguments: Exactly 1: path to binary. Outputs: Stdout: version or empty.
# Returns: 0 always.
installed_version() {
  local binary="$1"
  [[ -x ${binary} ]] || return 0
  "${binary}" --version 2>/dev/null | awk '{print $2}' || true
}

# Print the SHA-256 of a file.
# Arguments: Exactly 1: file path. Outputs: Stdout: hex digest. Returns: 0.
sha256_of() {
  local file="$1"
  if command -v sha256sum >/dev/null; then
    sha256sum "${file}" | cut -d ' ' -f 1
  else
    shasum -a 256 "${file}" | cut -d ' ' -f 1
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
  local asset="cedar-policy-cli-${target}.tar.xz"
  local url="${DOWNLOAD_URL}/${TAG_PREFIX}${ver}/${asset}"
  local expected actual

  info "Downloading ${url}"
  curl -fsSL -o "${dest}/${asset}" "${url}" || die "Download failed: ${url}"
  expected="$(curl -fsSL "${url}.sha256" | cut -d ' ' -f 1)" \
    || die "Checksum download failed: ${url}.sha256"
  actual="$(sha256_of "${dest}/${asset}")"
  [[ ${expected} == "${actual}" ]] \
    || die "Checksum mismatch (expected ${expected}, got ${actual})."
  info "Checksum OK"
  printf '%s\n' "${dest}/${asset}"
}

# Extract the cedar binary and install it atomically.
# Arguments: Exactly 3: archive path, target triple, install dir.
# Outputs: Stderr: progress. Returns: 0 on success; exits 1 on failure.
install_binary() {
  local archive="$1"
  local target="$2"
  local dir="$3"
  local work_dir
  work_dir="$(dirname "${archive}")"

  tar -xJf "${archive}" -C "${work_dir}"
  mkdir -p "${dir}"
  install -m 0755 "${work_dir}/cedar-policy-cli-${target}/cedar" "${dir}/.cedar.new"
  mv -f "${dir}/.cedar.new" "${dir}/cedar"
}

# Install or upgrade cedar from the GitHub release binary.
# Arguments: None; uses globals version, install_dir, force, tmp_dir.
# Outputs: Stderr: progress. Returns: 0 on success; exits nonzero on failure.
install_cedar() {
  local tool
  for tool in curl tar xz awk install; do need "${tool}"; done

  if [[ -z ${install_dir} ]]; then
    local existing
    existing="$(command -v cedar || true)"
    install_dir="${existing:+$(dirname "${existing}")}"
    install_dir="${install_dir:-${HOME}/.local/bin}"
  fi

  local target current archive installed
  target="$(detect_target)"
  [[ -n ${version} ]] || version="$(latest_version)"
  version="${version#v}"
  current="$(installed_version "${install_dir}/cedar")"

  if [[ ${current} == "${version}" && ${force} -eq 0 ]]; then
    info "cedar ${version} is already installed in ${install_dir} (use -f to reinstall)."
    return 0
  fi
  info "Installing cedar ${version} (${target}) into ${install_dir}${current:+ (replacing ${current})}"

  tmp_dir="$(mktemp -d)"
  # The subshell already logged why; exit without a second ERR-trap line.
  # shellcheck disable=SC2310 # download_archive checks every step with || die.
  archive="$(download_archive "${version}" "${target}" "${tmp_dir}")" || exit
  install_binary "${archive}" "${target}" "${install_dir}"

  installed="$("${install_dir}/cedar" --version)"
  info "Installed: ${installed}"
  case ":${PATH}:" in
    *":${install_dir}:"*) ;;
    *) warn "${install_dir} is not on PATH; add it to your shell profile." ;;
  esac
}

# Install or upgrade dogwood with cargo install. cargo itself skips the build
# when the requested version and features are already installed.
# Arguments: None; uses globals dogwood_version, dogwood_features, force.
# Outputs: Stderr: progress and cargo output.
# Returns: 0 on success; exits nonzero on failure.
install_dogwood() {
  need cargo
  local -a args=(install --locked "${DOGWOOD_CRATE}")
  [[ -z ${dogwood_version} ]] || args+=(--version "${dogwood_version#v}")
  [[ -z ${dogwood_features} ]] || args+=(--features "${dogwood_features}")
  ((force == 0)) || args+=(--force)

  info "Running: cargo ${args[*]}"
  cargo "${args[@]}" || die "cargo install ${DOGWOOD_CRATE} failed."

  local binary installed
  binary="$(command -v dogwood || true)"
  binary="${binary:-${CARGO_HOME:-${HOME}/.cargo}/bin/dogwood}"
  [[ -x ${binary} ]] || die "dogwood not found after install (expected ${binary})."
  installed="$("${binary}" --version)"
  info "Installed: ${installed} (${binary})"
  command -v dogwood >/dev/null \
    || warn "$(dirname "${binary}") is not on PATH; add it to your shell profile."
}

# Coordinate the install.
# Arguments: Zero or more arguments, passed to parse_args.
# Outputs: Stderr: progress. Returns: 0 on success; exits nonzero on failure.
main() {
  version="${CEDAR_VERSION:-}"
  install_dir="${CEDAR_INSTALL_DIR:-}"
  dogwood_version="${DOGWOOD_VERSION:-}"
  dogwood_features="${DOGWOOD_FEATURES:-}"
  skip_dogwood=0
  force=0
  tmp_dir=''

  setup_runtime
  parse_args "$@"
  shift $((OPTIND - 1))
  (($# == 0)) || die --status=2 "Unexpected argument: $1 (use -h)."

  install_cedar
  ((skip_dogwood == 1)) || install_dogwood
}

main "$@"
