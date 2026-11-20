#!/usr/bin/env bash
set -euo pipefail

# Install the 20 tools listed in README.md. Run as your normal user.

die() { printf 'Error: %s\n' "$*" >&2; exit 1; }

usage() {
  cat <<'EOF'
Usage: bash install-agent-tools.sh [--dry-run] [TOOL ...]

With no TOOL arguments, install all 20 tools. Existing commands are skipped.
Tools: ripgrep git jq gh ast-grep playwright curl just uv mise fd yq
       shellcheck actionlint ruff semgrep podman sqlite hyperfine watchexec

Supports Fedora (DNF or rpm-ostree), Debian/Ubuntu, and macOS (Homebrew).
--dry-run prints commands without downloading, installing, or changing files.
EOF
}

run() {
  printf '+'
  printf ' %q' "$@"
  printf '\n'
  if [[ $dry_run == false ]]; then "$@"; fi
}

dry_run=false
selected=()
for arg in "$@"; do
  case "$arg" in
    --dry-run) dry_run=true ;;
    --help|-h) usage; exit 0 ;;
    -*) die "Unknown option: $arg" ;;
    *) selected+=("$arg") ;;
  esac
done
if [[ ${#selected[@]} -eq 0 ]]; then
  selected=(ripgrep git jq gh ast-grep playwright curl just uv mise fd yq
    shellcheck actionlint ruff semgrep podman sqlite hyperfine watchexec)
fi

# Validate the entire request before making changes.
for tool in "${selected[@]}"; do
  case "$tool" in
    ripgrep|git|jq|gh|ast-grep|playwright|curl|just|uv|mise|fd|yq|shellcheck|actionlint|ruff|semgrep|podman|sqlite|hyperfine|watchexec) ;;
    *) die "Unknown tool: $tool (see --help)" ;;
  esac
done

[[ $EUID -ne 0 || $dry_run == true ]] || die 'Run as your normal user; sudo is used only for OS packages.'
export PATH="$HOME/.local/bin:${MISE_DATA_DIR:-$HOME/.local/share/mise}/shims:$PATH"

case "$(uname -s)" in
  Darwin)
    command -v brew >/dev/null || die 'Install Homebrew first: https://brew.sh'
    manager=brew ;;
  Linux)
    if [[ -e /run/ostree-booted ]] && command -v rpm-ostree >/dev/null; then
      manager=rpm-ostree
    elif command -v dnf >/dev/null; then manager=dnf
    elif command -v apt-get >/dev/null; then manager=apt
    else die 'Supported Linux package managers: dnf, apt-get, rpm-ostree.'
    fi ;;
  *) die 'Supported operating systems: Linux and macOS.' ;;
esac

system_packages=()
managed_tools=()
python_tools=()
want_playwright=false
for tool in "${selected[@]}"; do
  cmd=$tool
  case "$tool" in
    ripgrep) cmd=rg ;; playwright) cmd=playwright-cli ;; sqlite) cmd=sqlite3 ;;
  esac
  if command -v "$cmd" >/dev/null; then
    printf 'Already available: %s\n' "$cmd"
    continue
  fi
  case "$tool" in
    git|curl|podman) system_packages+=("$tool") ;;
    sqlite)
      if [[ $manager == apt ]]; then system_packages+=(sqlite3)
      else system_packages+=(sqlite); fi ;;
    mise) ;; # Bootstrapped below, also needed to install other user tools.
    ruff|semgrep) python_tools+=("$tool") ;;
    playwright) want_playwright=true ;;
    *) managed_tools+=("$tool@latest") ;;
  esac
done

# Download/extraction prerequisites for mise and its binary backends.
for cmd in curl tar gzip unzip xz; do
  if ! command -v "$cmd" >/dev/null; then
    pkg=$cmd
    if [[ $cmd == xz && $manager == apt ]]; then pkg=xz-utils; fi
    system_packages+=("$pkg")
  fi
done

if [[ ${#system_packages[@]} -gt 0 ]]; then
  case "$manager" in
    brew) run brew install "${system_packages[@]}" ;;
    apt)
      run sudo apt-get update
      run sudo apt-get install -y ca-certificates "${system_packages[@]}" ;;
    dnf) run sudo dnf install -y ca-certificates "${system_packages[@]}" ;;
    rpm-ostree)
      run sudo rpm-ostree install --idempotent "${system_packages[@]}"
      printf 'rpm-ostree stages packages for the next boot. Reboot, then rerun this script.\n'
      if [[ $dry_run == false ]]; then exit 0; fi ;;
  esac
fi

if ! command -v mise >/dev/null; then
  if [[ $dry_run == true ]]; then
    printf '+ Download https://mise.run and run with MISE_INSTALL_PATH=%q MISE_INSTALL_NO_MODIFY_PATH=1\n' "$HOME/.local/bin/mise"
  else
    installer=$(mktemp)
    trap 'rm -f "$installer"' EXIT
    curl --fail --show-error --silent --location https://mise.run --output "$installer"
    MISE_INSTALL_PATH="$HOME/.local/bin/mise" MISE_INSTALL_NO_MODIFY_PATH=1 sh "$installer"
  fi
fi

if [[ ${#python_tools[@]} -gt 0 ]]; then
  command -v uv >/dev/null || managed_tools+=(uv@latest)
fi
if [[ $want_playwright == true ]]; then
  # A dedicated supported Node version avoids relying on an old OS Node package.
  managed_tools+=(node@22 'npm:@playwright/cli@latest')
fi
if [[ ${#managed_tools[@]} -gt 0 ]]; then
  run mise use --global --yes "${managed_tools[@]}"
fi
run mise reshim
for tool in "${python_tools[@]}"; do
  run uv tool install --python 3.12 "$tool"
done

if [[ $dry_run == false ]]; then
  missing=false
  for tool in "${selected[@]}"; do
    cmd=$tool
    case "$tool" in
      ripgrep) cmd=rg ;; playwright) cmd=playwright-cli ;; sqlite) cmd=sqlite3 ;;
    esac
    if ! command -v "$cmd" >/dev/null; then
      printf 'Missing after installation: %s\n' "$cmd" >&2
      missing=true
    fi
  done
  [[ $missing == false ]] || exit 1
fi

printf '\nAdd this to your shell startup file so agents can find installed tools:\n'
printf 'export PATH="%s/.local/bin:%s/shims:$PATH"\n' "$HOME" "${MISE_DATA_DIR:-$HOME/.local/share/mise}"
printf '\nGitHub authentication: gh auth login\n'
printf 'Browser setup in a web project: playwright-cli install\n'
if [[ $manager == brew ]]; then
  printf 'Podman on macOS: podman machine init && podman machine start\n'
fi
