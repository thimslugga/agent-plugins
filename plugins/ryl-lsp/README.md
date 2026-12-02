# ryl LSP Agent Plugin

Connects Claude Code to the [ryl](https://github.com/owenlamont/ryl) language
server, a fast yamllint-compatible YAML linter, so Claude sees lint findings
such as duplicate keys, truthy values and trailing spaces after each edit to a
`.yaml` or `.yml` file, without running `ryl check` or `yamllint`.

## Prerequisites

Install `ryl` on the `PATH` of the shell that starts `claude`, with any of:

```bash
uv tool install ryl
npm install -g @owenlamont/ryl
cargo install ryl
brew install ryl
```

## Configuration

ryl enables no rules by default. A project needs a config file, or the server
reports nothing. ryl reads its own `.ryl.toml` or `ryl.toml`, and existing
yamllint configs (`.yamllint`, `.yamllint.yml`, `.yamllint.yaml`). ryl 0.30
marks yamllint configs as deprecated and prints a `ryl --migrate-configs`
command that converts one to `.ryl.toml`. To create a starter config, run
`ryl init` in the project root.

## Installation

Install from this repository's marketplace:

```text
/plugin marketplace add thimslugga/agent-plugins
/plugin install ryl-lsp@agent-plugins
```

Or load the plugin for one session from a checkout:

```bash
claude --plugin-dir plugins/ryl-lsp
```

## Kiro

`dev.kiro/settings/lsp.json` holds the same server in Kiro CLI format. Kiro
reads LSP config from the workspace file `.kiro/settings/lsp.json`, so merge the
`yaml` entry into that file and restart Kiro CLI.

## Limitations

- No yaml-language-server. ryl is designed to run beside Red Hat's
  [yaml-language-server](https://github.com/redhat-developer/yaml-language-server),
  which adds JSON Schema validation, completion and document symbols. Claude
  Code uses one language server per file extension, so a second server for
  `.yaml` is not used.
- ryl provides no document symbols or go-to-definition, so the `LSP` tool has
  little to offer for YAML beyond diagnostics.
- Claude Code does not start plugin language servers in cloud sessions.
