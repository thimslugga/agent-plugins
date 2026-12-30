#!/usr/bin/env bash
# Install the AutoHotkey v2 language server for the autohotkey-lsp plugin. Run it
# yourself; the plugin never runs it. It downloads one pinned version of the VS Code
# extension thqby.vscode-autohotkey2-lsp, checks its SHA-256, unpacks the server, and
# writes the command autohotkey2-language-server. Never uses sudo.
#
# To update: change version and sha256 together.
#
# Environment:
#   DATA_DIR  where the server goes (default: ~/.local/share/autohotkey2-language-server)
#   BIN_DIR   where the command goes (default: ~/.local/bin)
set -euo pipefail

version=3.1.4
sha256=f9eca09f1daf0f1ffd08871dc35706cc48fd010be169f8510ad4402f7ee40d8e
url="https://marketplace.visualstudio.com/_apis/public/gallery/publishers/thqby/vsextensions/vscode-autohotkey2-lsp/${version}/vspackage"
data_dir=${DATA_DIR:-${XDG_DATA_HOME:-${HOME}/.local/share}/autohotkey2-language-server}
bin_dir=${BIN_DIR:-${HOME}/.local/bin}
target="${data_dir}/${version}"

for tool in node curl unzip sha256sum; do
  if ! command -v "${tool}" >/dev/null 2>&1; then
    echo "${tool} is required and was not found." >&2
    exit 1
  fi
done

if [[ -f ${target}/server/dist/server.js ]]; then
  echo "Version ${version} is already in ${target}"
else
  work=$(mktemp -d)
  trap 'rm -rf -- "${work}"' EXIT
  echo "Downloading version ${version}"
  curl -fsSL --compressed -o "${work}/extension.zip" "${url}"
  echo "${sha256}  ${work}/extension.zip" | sha256sum --check --quiet
  unzip -q "${work}/extension.zip" 'extension/server/*' 'extension/syntaxes/*' \
    'extension/package.json' 'extension/LICENSE*' -d "${work}"
  mkdir -p "${data_dir}"
  mv -- "${work}/extension" "${target}"
fi

mkdir -p "${bin_dir}"
command_file="${bin_dir}/autohotkey2-language-server"
printf '#!/usr/bin/env bash\nexec node %q "$@"\n' "${target}/server/dist/server.js" >"${command_file}"
chmod +x "${command_file}"
echo "Wrote ${command_file}"

if ! command -v autohotkey2-language-server >/dev/null 2>&1; then
  echo "Warning: ${bin_dir} is not on PATH in this shell. The shell that starts claude needs it." >&2
fi
echo "Restart claude so the language server is picked up."
