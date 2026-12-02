# Cedar LSP Agent Plugin

Connects Claude Code to
[cedar-language-server](https://github.com/cedar-policy/cedar/tree/main/cedar-language-server)
so Claude gets code intelligence for [Cedar](https://www.cedarpolicy.com/)
policies and schemas:

- Diagnostics after each edit to a `.cedar` policy or `.cedarschema` schema, so
  Claude sees parse and schema errors without running the `cedar` CLI.
- An `LSP` tool for document symbols, go-to-definition in schemas, and hover
  documentation for policy elements such as `principal`.

## Prerequisites

The server is not published on crates.io. Build it from the Cedar repository:

```bash
cargo install --locked --git https://github.com/cedar-policy/cedar cedar-language-server
```

The binary must be on the `PATH` of the shell that starts `claude`.

## Installation

Install from this repository's marketplace:

```text
/plugin marketplace add thimslugga/agent-plugins
/plugin install cedar-lsp@agent-plugins
```

Or load the plugin for one session from a checkout:

```bash
claude --plugin-dir plugins/cedar-lsp
```

## Server logs

The server writes logs to `./logs/` in its working directory. The plugin starts
it from `${XDG_STATE_HOME:-~/.local/state}/cedar-language-server`, so logs go
there and not into your project.

## Kiro

`dev.kiro/settings/lsp.json` holds the same server in Kiro CLI format. Kiro
reads LSP config from the workspace file `.kiro/settings/lsp.json`, so merge the
`cedar` entry into that file and restart Kiro CLI.

## Limitations

- No schema-aware policy validation. The server links a policy to its schema
  only when the editor sends an "associate schema" command, which the VS Code
  extension does and Claude Code does not. Policies get syntax checks; type
  errors against the schema are not reported. Run `cedar validate` for those.
- JSON schemas (`.cedarschema.json`) and entity files (`.cedarentities.json`)
  are not sent to the server. Both Claude Code and Kiro pick a language server
  by the last file extension, and claiming `.json` would capture every JSON
  file.
- Claude Code does not start plugin language servers in cloud sessions.
