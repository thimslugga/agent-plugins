# Vale LSP Agent Plugin

Connects Claude Code to [`vale-ls`](https://github.com/vale-cli/vale-ls), the
[Vale](https://vale.sh) language server, so Claude sees prose-lint findings
(style, spelling, terminology) after each edit to a documentation file,
without running `vale` by hand. See the
[Vale LSP guide](https://docs.vale.sh/guides/lsp).

## Prerequisites

Install both binaries on the `PATH` of the shell that starts `claude`:

- `vale`: see the [Vale install guide](https://docs.vale.sh/install), for
  example `brew install vale`.
- `vale-ls`: download a build from the
  [releases page](https://github.com/vale-cli/vale-ls/releases), or run
  `cargo install vale-ls`.

This plugin sets `installVale` to `false`, so `vale-ls` does not download its
own copy of Vale. If `vale` is not on the `PATH`, set `valeBinaryPath` in
`initializationOptions`.

## Configuration

Vale reports nothing useful without a `.vale.ini` that names a style. Run
`vale sync` in the project once to download the packages listed in it. The
plugin does not run `vale sync` at startup (`syncOnStartup` is `false`).

`.lsp.json` passes these `initializationOptions`. Edit them to change
behavior; the full list is in the Vale guide.

| Option          | Plugin value | Reason                                        |
| --------------- | ------------ | --------------------------------------------- |
| `installVale`   | `false`      | Use the `vale` already on the `PATH`.         |
| `syncOnStartup` | `false`      | Avoid network access at session start.        |
| `lintOnChange`  | `false`      | Claude edits files on disk; lint on save.     |
| `showMetrics`   | `false`      | Word-count code lenses are noise for agents.  |

## Installation

Install from this repository's marketplace:

```text
/plugin marketplace add thimslugga/agent-plugins
/plugin install vale-lsp@agent-plugins
```

Or load the plugin for one session from a checkout:

```bash
claude --plugin-dir plugins/vale-lsp
```

## Kiro

`dev.kiro/settings/lsp.json` holds the same server in Kiro CLI format. Kiro
reads LSP config from the workspace file `.kiro/settings/lsp.json`, so merge
the `vale` entry into that file and restart Kiro CLI.

## Limitations

- Markdown is not mapped. Claude Code uses one language server per file
  extension, and `rumdl-lsp` in this repository owns `.md`. The plugin maps
  `.rst`, `.adoc`, `.asciidoc`, `.org`, `.txt`, `.html` and `.xml`. To lint
  Markdown with Vale, run `vale` from the shell, or add `.md` and `.mdx` to
  `extensionToLanguage` in a fork and drop `rumdl-lsp`.
- Vale only checks formats that its `.vale.ini` enables (the `[*.ext]`
  sections). Files without a matching section produce no diagnostics.
- Claude Code does not start plugin language servers in cloud sessions.
