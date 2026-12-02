# rumdl LSP Agent Plugin

Connects Claude Code to the [rumdl](https://rumdl.dev/lsp/) language server so
Claude gets Markdown linting and link navigation:

- Diagnostics after each edit to a Markdown file, so Claude sees rule
  violations (MD001 to MD0xx) without running `rumdl check`.
- An `LSP` tool for the heading outline, hover on links, go-to-definition and
  find-references for links and headings.

rumdl reads the same configuration as the CLI, per file: it searches upward
for `.rumdl.toml`, `rumdl.toml`, `.config/rumdl.toml`, `pyproject.toml` or a
`.markdownlint.*` file, then falls back to your user configuration.

## Prerequisites

Install `rumdl` on the `PATH` of the shell that starts `claude`, with any of:

```bash
uv tool install rumdl
cargo install rumdl
brew install rumdl
```

## Installation

Install from this repository's marketplace:

```text
/plugin marketplace add thimslugga/agent-plugins
/plugin install rumdl-lsp@agent-plugins
```

Or load the plugin for one session from a checkout:

```bash
claude --plugin-dir plugins/rumdl-lsp
```

## File types

The plugin sends `.md`, `.markdown`, `.mdx`, `.qmd` and `.Rmd` files to the
server. rumdl picks the Markdown flavor (standard, MDX, Quarto) from the file
name.

## Kiro

`dev.kiro/settings/lsp.json` holds the same server in Kiro CLI format. Kiro
reads LSP config from the workspace file `.kiro/settings/lsp.json`, so merge the
`markdown` entry into that file and restart Kiro CLI.

## Limitations

- In a project with no rumdl or markdownlint config, rumdl uses your user
  configuration or its defaults. The default line length of 80 can produce
  many MD013 warnings in existing documents.
- Claude Code does not start plugin language servers in cloud sessions.
