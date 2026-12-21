#!/usr/bin/env bash
# Install bash-language-server for the bash-lsp plugin. Run it yourself; the
# plugin never runs it. Installs with mise when present, then npm, then bun.
# Never uses sudo. shellcheck and shfmt are only checked, not installed.
set -euo pipefail

if existing=$(command -v bash-language-server); then
  echo "bash-language-server already installed: ${existing}"
elif command -v mise >/dev/null 2>&1; then
  echo "Installing bash-language-server with mise (global)"
  mise use --global npm:bash-language-server
elif command -v npm >/dev/null 2>&1; then
  echo "Installing bash-language-server with npm (global)"
  npm install --global bash-language-server || {
    echo "npm install failed. If the global prefix is not writable, set one you own:" >&2
    echo "  npm config set prefix ~/.local" >&2
    exit 1
  }
elif command -v bun >/dev/null 2>&1; then
  echo "Installing bash-language-server with bun (global)"
  bun add --global bash-language-server
  # The installed binary starts with "#!/usr/bin/env node". Replace it with a
  # wrapper that runs the same script under bun's runtime, so a bun install
  # uses bun whether or not node is present.
  bun_bin=$(bun pm bin --global)
  cli=$(readlink -f "${bun_bin}/bash-language-server")
  bun_path=$(command -v bun)
  rm -f -- "${bun_bin}/bash-language-server"
  printf '#!/usr/bin/env bash\nexec %q --bun %q "$@"\n' "${bun_path}" "${cli}" \
    >"${bun_bin}/bash-language-server"
  chmod +x "${bun_bin}/bash-language-server"
  echo "Wrote a bun wrapper at ${bun_bin}/bash-language-server"
  echo "Re-running bun add --global replaces the wrapper; run this script again."
else
  echo "None of mise, npm or bun found. Install one, then re-run this script." >&2
  exit 1
fi

if ! command -v bash-language-server >/dev/null 2>&1; then
  echo "Warning: bash-language-server is installed but not on PATH in this shell." >&2
  echo "Make sure the shell that starts claude has it on PATH (for example mise activate, or ~/.bun/bin for bun)." >&2
fi

missing=()
for tool in shellcheck shfmt; do
  command -v "${tool}" >/dev/null 2>&1 || missing+=("${tool}")
done
if ((${#missing[@]} > 0)); then
  echo "Not found: ${missing[*]}. Install with your package manager, for example:" >&2
  echo "  dnf install ShellCheck shfmt | apt install shellcheck shfmt | brew install shellcheck shfmt" >&2
  echo "shellcheck is required for diagnostics; shfmt is optional." >&2
fi

echo "Restart claude so the language server is picked up."
