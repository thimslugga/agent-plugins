# knap LSP Agent Plugin

Connects Claude Code to the [knap](https://knap.md/) language server
([source](https://github.com/sleb/knap)) so Claude gets link-aware Markdown
editing in a workspace of linked docs:

- Diagnostics after each edit, such as broken links and dangling anchors.
- An `LSP` tool for go-to-definition, find-references (links, headings and
  frontmatter tags), document and workspace symbols, and rename.

The plugin also ships the upstream `knap` skill (`skills/knap/`), which tells
Claude to run `knap lint --suggest` after doc edits and to fix links with
`knap rename-*` and `knap apply`.

knap reads `knap.toml` at the workspace root, or `initializationOptions` from
the editor. The same engine backs the headless CLI (`knap lint`, `knap index`,
`knap rename-file`), which suits bulk checks and refactors.

## Prerequisites

Install `knap` on the `PATH` of the shell that starts `claude`:

```bash
cargo install knap
```

Pre-built binaries are listed in the
[knap README](https://github.com/sleb/knap#install).

## Installation

Install from this repository's marketplace:

```text
/plugin marketplace add thimslugga/agent-plugins
/plugin install knap-lsp@agent-plugins
```

Or load the plugin for one session from a checkout:

```bash
claude --plugin-dir plugins/knap-lsp
```

## File types

The plugin sends `.md` files to the server. To index other extensions, set
`extensions` in `knap.toml`. The plugin file map must list them too.

## Kiro

`dev.kiro/settings/lsp.json` holds the same server in Kiro CLI format. Kiro
reads LSP config from the workspace file `.kiro/settings/lsp.json`, so merge the
`markdown` entry into that file and restart Kiro CLI.

## Limitations

- knap shares the `.md` extension with other Markdown servers, such as
  `rumdl-lsp`. Both can run side by side.
- Claude Code does not start plugin language servers in cloud sessions.
