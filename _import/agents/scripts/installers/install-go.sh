#!/usr/bin/env bash
set -euo pipefail

# Install Go into the current user's home directory (no root needed).
#
# Usage: ./install-go.sh [version]      e.g. ./install-go.sh 1.23.4
#        GO_VERSION=1.23.4 ./install-go.sh
# Env:   GO_INSTALL_DIR (default ~/.local/go)   GOPATH (default ~/go)
#
# Alternative way, if golang already installed:
# go install golang.org/dl/go1.10.7@latest
# go1.10.7 download

INSTALL_DIR="${GO_INSTALL_DIR:-$HOME/.local/go}"
GOPATH_DIR="${GOPATH:-$HOME/go}"

MARK_BEGIN="# >>> go (install-go.sh) >>>"
MARK_END="# <<< go (install-go.sh) <<<"

die() { echo "error: $*" >&2; exit 1; }

need() { command -v "$1" >/dev/null || die "missing required tool: $1"; }

need tar;
need sha256sum;

if command -v curl >/dev/null; then
  fetch() { curl -fsSL "$1"; }
elif command -v wget >/dev/null; then
  fetch() { wget -qO- "$1"; }
else
  die "need curl or wget";
fi

[ "$(uname -s)" = Linux ] || die "Linux only"

case "$(uname -m)" in
  x86_64|amd64)  ARCH=amd64 ;;
  aarch64|arm64) ARCH=arm64 ;;
  *) die "unsupported architecture: $(uname -m)" ;;
esac

VERSION="${1:-${GO_VERSION:-}}"
if [ -z "$VERSION" ]; then
  VERSION="$(fetch 'https://go.dev/VERSION?m=text' | head -n1)"   # e.g. go1.23.4
fi
VERSION="go${VERSION#go}"

# Skip if this exact version is already installed.
if [ -x "$INSTALL_DIR/bin/go" ] && [ "$("$INSTALL_DIR/bin/go" env GOVERSION 2>/dev/null)" = "$VERSION" ]; then
  echo "$VERSION already installed at $INSTALL_DIR"
  exit 0
fi

TARBALL="$VERSION.linux-$ARCH.tar.gz"
URL="https://dl.google.com/go/$TARBALL"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

echo "Downloading $TARBALL ..."
fetch "$URL" > "$TMP/$TARBALL"

echo "Verifying checksum ..."
EXPECTED="$(fetch "$URL.sha256" | tr -d '[:space:]')"
ACTUAL="$(sha256sum "$TMP/$TARBALL" | cut -d' ' -f1)"
[ "$EXPECTED" = "$ACTUAL" ] || die "checksum mismatch (expected $EXPECTED, got $ACTUAL)"

echo "Installing to $INSTALL_DIR ..."
tar -C "$TMP" -xzf "$TMP/$TARBALL"            # extracts to $TMP/go
mkdir -p "$(dirname "$INSTALL_DIR")" "$GOPATH_DIR"/{bin,pkg,src}
rm -rf "$INSTALL_DIR"                          # Go docs: never untar over an old tree
mv "$TMP/go" "$INSTALL_DIR"

# Add env block to shell rc files (idempotent: replaced if already present).
BLOCK="$MARK_BEGIN
export GOROOT=\"$INSTALL_DIR\"
export GOPATH=\"$GOPATH_DIR\"
export PATH=\"\$GOROOT/bin:\$GOPATH/bin:\$PATH\"
$MARK_END"

update_rc() {
  local rc="$1"
  [ -f "$rc" ] || return 0
  if grep -qF "$MARK_BEGIN" "$rc"; then
    sed -i "\|$MARK_BEGIN|,\|$MARK_END|d" "$rc"
  fi
  printf '\n%s\n' "$BLOCK" >> "$rc"
  echo "Updated $rc"
}

touch "$HOME/.bashrc"
update_rc "$HOME/.bashrc"
update_rc "$HOME/.zshrc"
if [ -d "$HOME/.config/fish" ]; then
  mkdir -p "$HOME/.config/fish/conf.d"
  cat > "$HOME/.config/fish/conf.d/go.fish" <<EOF
set -gx GOROOT "$INSTALL_DIR"
set -gx GOPATH "$GOPATH_DIR"
fish_add_path "\$GOROOT/bin" "\$GOPATH/bin"
EOF
  echo "Wrote ~/.config/fish/conf.d/go.fish"
fi

"$INSTALL_DIR/bin/go" version
echo "Done. Open a new shell or run: source ~/.bashrc"
