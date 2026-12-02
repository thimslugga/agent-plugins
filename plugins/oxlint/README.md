# Oxlint Agent Plugin

Gives Claude Code [Oxlint](https://oxc.rs/docs/guide/usage/linter.html)
findings after it edits JavaScript, TypeScript, Vue, Svelte or Astro files, so
it sees problems such as a leftover `debugger` statement without running
`oxlint` itself.

## How it works

Claude Code runs one language server per file extension. A TypeScript plugin,
the official `typescript-lsp` or this repository's `typescript7-lsp`, already
handles `.js`, `.jsx`, `.mjs`, `.cjs`, `.ts`, `.tsx`, `.mts` and `.cts`. If
`oxlint --lsp` took those extensions, Claude would lose type errors, hover and
go-to-definition. This plugin splits the work:

| Files                       | Mechanism                                                                                    |
| --------------------------- | -------------------------------------------------------------------------------------------- |
| `.vue`, `.svelte`, `.astro` | `oxlint --lsp` language server (`.lsp.json`)                                                 |
| JavaScript and TypeScript   | `PostToolUse` hook that runs `oxlint --format=agent` on the edited file (`hooks/hooks.json`) |

The hook adds findings to Claude's context next to the edit result and does
not block the edit. It does nothing for clean files, for files under
`node_modules/`, or when `oxlint` or `jq` is not installed.

Oxlint reads the project's `.oxlintrc.json` and nested configs. With no config,
it runs its default correctness rules.

## Prerequisites

Install these on the `PATH` of the shell that starts `claude`:

- `oxlint`: `npm install -g oxlint`
- `jq`: used by the hook to read its input

## Installation

Install from this repository's marketplace:

```text
/plugin marketplace add thimslugga/agent-plugins
/plugin install oxlint@agent-plugins
```

Or load the plugin for one session from a checkout:

```bash
claude --plugin-dir plugins/oxlint
```

## Kiro

`dev.kiro/settings/lsp.json` holds the language server for `.vue`, `.svelte`
and `.astro` in Kiro CLI format. Kiro reads LSP config from the workspace file
`.kiro/settings/lsp.json`, so merge the `oxlint` entry into that file and
restart Kiro CLI. The JavaScript and TypeScript hook is Claude Code only.

## Limitations

- Oxfmt is not included. `oxfmt --lsp` only formats, and Claude Code does not
  use language servers for formatting.
- The hook lints only files Claude writes or edits, not files changed by shell
  commands.
- Claude Code does not start plugin language servers in cloud sessions. The
  hook still runs there if `oxlint` and `jq` are installed.
