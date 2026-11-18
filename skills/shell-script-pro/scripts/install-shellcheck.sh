#!/usr/bin/env bash
set -euo pipefail
set -o errtrace

# Install ShellCheck with the platform's package manager, or a Linux binary.
# Usage: install-shellcheck.sh [-h|--help]

tmp_dir=''
shellcheck_path='shellcheck'

# Write timestamped diagnostics to stderr (date also works on Bash 3.2).
log() {
  local level="$1"
  local timestamp
  shift
  timestamp="$(date '+%Y-%m-%dT%H:%M:%S%z')"
  printf '[%s] %s %s\n' "${timestamp}" "${level}" "$*" >&2
}

die() {
  log ERROR "$@"
  exit 1
}

# Remove downloads on success, failure, or interruption.
cleanup() {
  if [[ -n ${tmp_dir} ]]; then
    rm -rf -- "${tmp_dir:?}"
  fi
}

# Run system package commands directly as root, otherwise through sudo.
run_as_root() {
  if ((EUID == 0)); then
    "$@"
  elif command -v sudo >/dev/null 2>&1; then
    sudo "$@"
  else
    die "Installing system packages requires root or sudo."
  fi
}

# Install the stable upstream binary without writing to system directories.
install_binary() {
  local arch
  arch="$(uname -m)"
  case "${arch}" in
    x86_64 | aarch64) ;;
    arm64) arch='aarch64' ;;
    *) die "No binary fallback for Linux architecture: ${arch}." ;;
  esac

  [[ -n ${HOME:-} ]] || die 'HOME must be set for the binary fallback.'

  local tool
  for tool in tar xz mktemp mkdir install rm; do
    command -v "${tool}" >/dev/null 2>&1 \
      || die "Binary installation requires ${tool}."
  done

  tmp_dir="$(mktemp -d)"

  local url
  url="https://github.com/koalaman/shellcheck/releases/download/stable"
  url+="/shellcheck-stable.linux.${arch}.tar.xz"

  log INFO 'Downloading the stable ShellCheck binary.'
  if command -v curl >/dev/null 2>&1; then
    curl --fail --location --silent --show-error \
      --output "${tmp_dir}/shellcheck.tar.xz" "${url}"
  elif command -v wget >/dev/null 2>&1; then
    wget -q -O "${tmp_dir}/shellcheck.tar.xz" "${url}"
  else
    die 'Binary installation requires curl or wget.'
  fi

  tar -xJf "${tmp_dir}/shellcheck.tar.xz" -C "${tmp_dir}" \
    shellcheck-stable/shellcheck
  "${tmp_dir}/shellcheck-stable/shellcheck" --version >/dev/null

  mkdir -p "${HOME}/.local/bin"
  shellcheck_path="${HOME}/.local/bin/shellcheck"
  install -m 755 "${tmp_dir}/shellcheck-stable/shellcheck" "${shellcheck_path}"
  log INFO "Installed ${shellcheck_path}."
  case ":${PATH}:" in
    *":${HOME}/.local/bin:"*) ;;
    *) log WARN "Add ${HOME}/.local/bin to PATH to use shellcheck." ;;
  esac
}

# Select exactly one Linux package manager; errors do not trigger a fallback.
install_linux() {
  if command -v apt-get >/dev/null 2>&1; then
    run_as_root apt-get update
    run_as_root apt-get install -y shellcheck
  elif command -v dnf >/dev/null 2>&1; then
    run_as_root dnf install -y ShellCheck
  elif command -v yum >/dev/null 2>&1; then
    run_as_root yum install -y ShellCheck
  elif command -v zypper >/dev/null 2>&1; then
    run_as_root zypper --non-interactive install ShellCheck
  elif command -v apk >/dev/null 2>&1; then
    run_as_root apk add shellcheck
  else
    install_binary
  fi
}

main() {
  local os
  case "${1:-}" in
    -h | --help)
      printf '%s\n' 'Usage: install-shellcheck.sh [-h|--help]' \
        'Install ShellCheck using the detected package manager.' \
        'Linux fallback: stable binary in ~/.local/bin (x86_64/aarch64).'
      exit 0
      ;;
    *) ;;
  esac
  if (($# > 0)); then
    die 'Unexpected arguments. Use --help for usage.'
  fi

  trap cleanup EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM
  trap 'die "Command failed at line ${LINENO} (exit $?)."' ERR

  if command -v shellcheck >/dev/null 2>&1; then
    log INFO 'ShellCheck is already installed.'
    shellcheck --version
    return 0
  fi

  os="$(uname -s)"
  log INFO "Installing ShellCheck on ${os}."
  case "${os}" in
    Linux) install_linux >&2 ;;
    Darwin)
      command -v brew >/dev/null 2>&1 \
        || die 'Install Homebrew first: https://brew.sh/'
      brew install shellcheck >&2
      ;;
    MINGW* | MSYS* | CYGWIN*)
      command -v winget >/dev/null 2>&1 \
        || die 'Install Windows App Installer to provide winget.'
      winget install --id koalaman.shellcheck --exact \
        --accept-package-agreements --accept-source-agreements >&2
      ;;
    *) die "Unsupported operating system: ${os}." ;;
  esac

  "${shellcheck_path}" --version \
    || die 'ShellCheck could not run. Check the install output and PATH.'
}

main "$@"
