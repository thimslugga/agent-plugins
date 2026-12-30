# AutoHotkey LSP Agent Plugin

Connects Claude Code to the language server of [vscode-autohotkey2-lsp](https://github.com/thqby/vscode-autohotkey2-lsp), so Claude can look up definitions, references, symbols and the documentation of built-in functions in AutoHotkey v2 scripts. It runs on Linux and macOS too, without AutoHotkey.

The server reports syntax errors. In a test it did not report a wrong number of arguments, an unknown method or an unassigned variable. The `autohotkey` plugin's load check finds the first and the last of these, so use both.

## Prerequisites

Node.js, and the server on the `PATH` of the shell that starts `claude`. Install it from a checkout of this repository:

```bash
bash plugins/autohotkey-lsp/scripts/install.sh
```

The script downloads a pinned version from the Visual Studio Marketplace, checks its SHA-256, unpacks it to `~/.local/share/autohotkey2-language-server`, and writes `~/.local/bin/autohotkey2-language-server`. It needs `curl`, `unzip` and `sha256sum`. Restart `claude` afterwards.

## Installation

```text
/plugin marketplace add thimslugga/agent-plugins
/plugin install autohotkey-lsp@agent-plugins
```

## Kiro

`dev.kiro/settings/lsp.json` is the same configuration in Kiro CLI format. Kiro reads LSP config from the workspace file `.kiro/settings/lsp.json`, so merge the `ahk2` entry into that file and restart Kiro CLI.

## Limitations

- The server understands v2 only. A v1 script produces many errors.
- The install script needs Bash. On Windows, run it in Git Bash.
- Claude Code does not start plugin language servers in cloud sessions.
