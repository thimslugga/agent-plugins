# TypeScript 7 LSP Agent Plugin

Connects Claude Code to the language server built into TypeScript 7
(`tsc --lsp --stdio`, the Go port), and type-checks the project after each edit,
so Claude gets code navigation and type errors for JavaScript and TypeScript.

Use it instead of the official `typescript-lsp` plugin when your TypeScript is
version 7. That plugin runs `typescript-language-server`, which wraps
`tsserver`, and TypeScript 7 no longer ships `tsserver`.

## How it works

| Feature                                                  | Mechanism                                                        |
| -------------------------------------------------------- | ---------------------------------------------------------------- |
| Hover, go-to-definition, references, symbols             | `tsc --lsp --stdio` language server (`.lsp.json`)                |
| Type errors after Claude writes or edits a JS or TS file | `PostToolUse` hook that runs `tsc --noEmit` (`hooks/hooks.json`) |

The language server reports type errors only when the client asks for them
(pull diagnostics), and pushes an empty list for each file. Claude Code shows
none of them, so the hook supplies the type errors instead.

The hook finds the nearest `tsconfig.json` above the edited file and checks
that project with the project's own `node_modules/.bin/tsc` if there is one,
otherwise the global `tsc`. It reports the errors in the edited file, plus a
count of errors elsewhere in the project, and does not block the edit. It does
nothing when the file has no `tsconfig.json` above it, is under
`node_modules/`, or when `jq` is not installed.

## Prerequisites

Install these on the `PATH` of the shell that starts `claude`:

- TypeScript 7: `npm install -g typescript`. Check with `tsc --version`.
- `jq`: used by the hook to read its input.

## Installation

Disable the official TypeScript plugin first. Claude Code runs one language
server per file extension, and both plugins claim `.ts` and `.js`:

```text
/plugin disable typescript-lsp@claude-plugins-official
/plugin marketplace add thimslugga/agent-plugins
/plugin install typescript7-lsp@agent-plugins
```

Or load the plugin for one session from a checkout:

```bash
claude --plugin-dir plugins/typescript7-lsp
```

## Kiro

`dev.kiro/settings/lsp.json` holds the same server in Kiro CLI format. Kiro
reads LSP config from the workspace file `.kiro/settings/lsp.json`, so merge the
`typescript` entry into that file and restart Kiro CLI. The type-check hook is
Claude Code only.

## Limitations

- The hook checks the whole project on every edit. TypeScript 7 is fast, but a
  large project adds that time to each edit, up to the hook's 60-second timeout.
- A solution-style `tsconfig.json` that only lists `references` checks no
  files, so the hook reports nothing for that project.
- Files changed by shell commands are not checked.
- Claude Code does not start plugin language servers in cloud sessions. The
  hook still runs there if `tsc` and `jq` are installed.
