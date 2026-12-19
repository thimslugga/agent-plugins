# Ruff LSP Agent Plugin

Connects Claude Code to the [Ruff](https://docs.astral.sh/ruff/editors/)
language server (`ruff server`), so Claude sees lint diagnostics after each edit
to a `.py` or `.pyi` file, without running `ruff check`.

Ruff reads the same configuration as the CLI: the closest `.ruff.toml`,
`ruff.toml` or `pyproject.toml` with a `[tool.ruff]` table, then your user
configuration or its defaults.

The `ruff-lsp` skill tells Claude how to resolve the diagnostics with the `ruff`
CLI, suppress a rule, and troubleshoot the server.

## Prerequisites

Install `ruff` on the `PATH` of the shell that starts `claude`, with any of:

```bash
uv tool install ruff
pipx install ruff
brew install ruff
```

The plugin runs the `ruff` found on `PATH`, not the one in a project's `.venv`.
If the two versions differ, diagnostics can differ from `uv run ruff check`.

## Installation

Install from this repository's marketplace:

```text
/plugin marketplace add thimslugga/agent-plugins
/plugin install ruff-lsp@agent-plugins
```

Or load the plugin for one session from a checkout:

```bash
claude --plugin-dir plugins/ruff-lsp
```

## Kiro

`dev.kiro/settings/lsp.json` holds the same server in Kiro CLI format. Kiro
reads LSP config from the workspace file `.kiro/settings/lsp.json`, so merge the
`python` entry into that file and restart Kiro CLI.

## Limitations

- Ruff is a linter and formatter, not a type checker. Its server provides no
  go-to-definition, references or document symbols.
- Claude Code uses one language server per file extension. Do not enable this
  plugin together with another Python language server plugin, such as a
  Pyright one.
- Claude Code does not start plugin language servers in cloud sessions.
