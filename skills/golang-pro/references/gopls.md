# gopls

How to use the Go language server for semantic navigation, diagnostics and safe refactoring, from the command line or through its MCP server, and which settings the house standard requires. Read it before a rename or signature change, when text search cannot answer "who calls this" or "what implements this", or when configuring an editor or agent for Go.

## Contents

- [When to use gopls instead of text search](#when-to-use-gopls-instead-of-text-search)
- [Three ways to reach gopls](#three-ways-to-reach-gopls)
- [House settings](#house-settings)
- [Other settings that change results](#other-settings-that-change-results)
- [CLI: positions and write flags](#cli-positions-and-write-flags)
- [CLI: navigation and diagnostics](#cli-navigation-and-diagnostics)
- [CLI: rename, imports, code actions](#cli-rename-imports-code-actions)
- [Code action kinds](#code-action-kinds)
- [MCP server](#mcp-server)
- [Feature matrix](#feature-matrix)
- [Workflows](#workflows)
- [Pitfalls](#pitfalls)
- [Sources](#sources)
- [Related](#related)

## When to use gopls instead of text search

| Question                                                                   | Use                                        |
| -------------------------------------------------------------------------- | ------------------------------------------ |
| Where is this identifier declared, given a position                        | `gopls definition`                         |
| Every use of this exact symbol, not of the same name elsewhere             | `gopls references`, `go_symbol_references` |
| Which types implement this interface; which interfaces this type satisfies | `gopls implementation`                     |
| Who calls this function, and what it calls                                 | `gopls call_hierarchy`                     |
| Rename a symbol everywhere, safely                                         | `gopls rename`, `go_rename_symbol`         |
| Does this file compile and pass vet-style analysis, without a full build   | `gopls check`, `go_diagnostics`            |
| Find a symbol whose name you know only partly                              | `gopls workspace_symbol`, `go_search`      |
| The exported API of a package or dependency                                | `go_package_api`, or `go doc -all <pkg>`   |
| A string, a comment, a file name, a non-Go file                            | Text search                                |

- gopls answers from the type-checked build: the workspace plus every dependency at the version in `go.mod`, with `replace` directives applied. It distinguishes two identifiers with the same name, follows embedding and method sets, and sees shadowing. Text search does none of that.
- It knows nothing about packages that are not in the build. For a module you have not added yet, use `go doc` after a trial `go get`, or pkg.go.dev.
- Requires the `gopls` binary on `PATH`: `go install golang.org/x/tools/gopls@latest`. The MCP server needs gopls v0.20 or newer.

## Three ways to reach gopls

| Path                              | Addressing                       | Use when                                                                       |
| --------------------------------- | -------------------------------- | ------------------------------------------------------------------------------ |
| MCP server (`gopls mcp`)          | Names, file paths, fuzzy queries | Default for an agent when the server is registered. Its tools are named `go_*` |
| Editor or harness LSP integration | `line` and `character` positions | It is already running. It pushes diagnostics after each edit without a call    |
| `gopls` CLI                       | `file:line:col`                  | Neither of the above is available, or for a scripted one-off check             |

- The Go team describes the CLI as experimental and intended for debugging. It works and is the fallback, but each invocation starts a new server and reloads the workspace, so a call on a large module takes seconds.
- All three read files from disk (the CLI and the MCP server always; an editor also sees unsaved buffers). Save every edit before querying.

## House settings

| Setting       | Value                                                 | Effect                                                                                                             |
| ------------- | ----------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| `gofumpt`     | `true`                                                | Format with gofumpt instead of gofmt, as `scripts/fmt` does                                                        |
| `local`       | The module path, for example `github.com/org/project` | Organize Imports puts the module's own imports in a separate group after third-party ones, like `goimports -local` |
| `staticcheck` | `true`                                                | Adds the staticcheck analyzers to diagnostics, as the house lint config does                                       |

Settings are sent by the LSP client in its initialization options. gopls reads no settings file from the workspace. The key is `gopls` in most clients:

```json
{
  "gopls": {
    "gofumpt": true,
    "local": "github.com/org/project",
    "staticcheck": true
  }
}
```

- The CLI and the MCP server run with gopls defaults; they do not receive these settings. Consequences:
  - `gopls format` applies gofmt rules, not gofumpt. Format with `scripts/fmt`, never with `gopls format -w`.
  - `gopls imports` does not apply the `local` grouping. Run `scripts/fmt` afterwards.
  - `gopls check` and `go_diagnostics` report compiler errors and the default analyzers only. They are a fast inner-loop check; `scripts/check` remains the gate.
- Record the three settings in the project's contributor documentation, so that editors agree with `scripts/fmt` and do not reformat files back and forth.

## Other settings that change results

| Setting              | Default                | Change it when                                                                                                                     |
| -------------------- | ---------------------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| `buildFlags`         | `[]`                   | Files behind a build tag are invisible to references, rename and diagnostics. Set `["-tags=integration"]` to bring them into scope |
| `env`                | `{}`                   | The build needs `GOOS`, `GOARCH`, `GOFLAGS` or `GOPRIVATE` values that differ from the shell                                       |
| `directoryFilters`   | `["-**/node_modules"]` | Exclude large non-Go trees: `["-**/node_modules", "-third_party"]`                                                                 |
| `analyses`           | `{}`                   | Turn one analyzer on or off by name: `{"shadow": true}`                                                                            |
| `vulncheck`          | `"Prompt"`             | `"Imports"` shows known vulnerabilities in imported packages as diagnostics on `go.mod`; `"Off"` disables it                       |
| `hints`              | all off                | Editor inlay hints: `parameterNames`, `assignVariableTypes`, `compositeLiteralFields`, `constantValues`, `rangeVariableTypes`      |
| `symbolScope`        | `"all"`                | `"workspace"` restricts symbol search to workspace packages and leaves out dependencies                                            |
| `templateExtensions` | `[]`                   | `["tmpl", "gotmpl"]` enables support for `text/template` and `html/template` files                                                 |

`gopls api-json` prints every setting, analyzer and command of the installed version.

## CLI: positions and write flags

A position is one of:

- `file.go:line:col`: both 1-based; the column counts UTF-8 bytes, not characters. On a line with non-ASCII text before the identifier, compute the byte column.
- `file.go:#offset`: a 0-based byte offset from the start of the file.

Point at the identifier itself: any byte inside the name works. Get positions from `gopls symbols <file>`, from `gopls workspace_symbol`, or from a search with line and column output.

Commands that produce edits (`format`, `imports`, `rename`, `codeaction`, `codelens`, `execute`) share these flags:

| Flag           | Effect                                                  |
| -------------- | ------------------------------------------------------- |
| none           | Print the edited file content to stdout; change nothing |
| `-d`, `-diff`  | Print a unified diff; change nothing                    |
| `-l`, `-list`  | Print the names of the files that would change          |
| `-w`, `-write` | Write the changes to the files                          |
| `-preserve`    | With `-w`, keep a copy of each original file            |

Run with `-d` first, read the diff, then run with `-w`.

## CLI: navigation and diagnostics

| Command                    | Example                                              | Notes                                                                                                                                    |
| -------------------------- | ---------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| `definition`               | `gopls definition internal/order/store.go:42:12`     | Prints the declaration location and doc. `-json` for structured output, `-markdown` for Markdown docs                                    |
| `references`               | `gopls references -d internal/order/store.go:42:12`  | Every use in the workspace. `-d` (`-declaration`) includes the declaration                                                               |
| `implementation`           | `gopls implementation internal/order/store.go:12:6`  | On an interface: implementing types. On a concrete type: interfaces it satisfies. On a method: the corresponding methods                 |
| `call_hierarchy`           | `gopls call_hierarchy internal/order/store.go:42:12` | Callers and callees of the function at the position. Static calls only                                                                   |
| `symbols`                  | `gopls symbols internal/order/store.go`              | Outline of one file with positions                                                                                                       |
| `workspace_symbol`         | `gopls workspace_symbol -matcher fuzzy OrdStore`     | Search by name across the workspace and dependencies. `-matcher` is `fuzzy`, `fastfuzzy`, `casesensitive` or `caseinsensitive` (default) |
| `signature`                | `gopls signature internal/order/store.go:42:20`      | Signature of the function being called at the position                                                                                   |
| `highlight`                | `gopls highlight internal/order/store.go:42:12`      | Other occurrences of the identifier in the same file                                                                                     |
| `prepare_rename`           | `gopls prepare_rename internal/order/store.go:42:12` | Checks that a rename is possible at the position                                                                                         |
| `check`                    | `gopls check -severity=hint internal/order/store.go` | Diagnostics for the file. `-severity` is the minimum level: `hint`, `info`, `warning` (default), `error`                                 |
| `links`                    | `gopls links -json go.mod`                           | Links in a file                                                                                                                          |
| `stats`                    | `gopls stats -anon`                                  | JSON summary of the workspace: modules, packages, file counts, load time                                                                 |
| `folding_ranges`, `semtok` |                                                      | Editor data; rarely useful to an agent                                                                                                   |

- There is no CLI command for hover, type definition or type hierarchy. For documentation and types, use `gopls definition` (it prints the declaration and its doc comment) or `go doc <pkg>.<Symbol>`.
- `gopls check` prints nothing and exits 0 when the file is clean.

## CLI: rename, imports, code actions

```bash
gopls rename -d internal/order/store.go:42:12 FindByID           # preview
gopls rename -w internal/order/store.go:42:12 FindByID           # apply across the workspace
gopls imports -w internal/order/store.go                         # add missing imports, remove unused ones
gopls codeaction -kind=quickfix internal/order/store.go          # list quick fixes
gopls codeaction -kind=quickfix -exec -d internal/order/store.go # preview the first one
gopls codeaction -kind=refactor.rewrite -title 'Fill struct' -exec -w internal/order/store.go:12:3
gopls codeaction -kind=refactor.extract.function -exec -d file.go:30:2-45:3 # a range: start-end
```

Rename:

- Renames the declaration and every reference in the workspace, including test files, and updates the name in the symbol's own doc comment. Mentions in other comments stay; search for them afterwards.
- Refuses a rename that would change meaning: a new name that shadows or is shadowed, a collision in the same scope, or a method rename that would stop a type from satisfying an interface.
- Renaming a method that implements an interface renames the interface method and the other implementations with it. Check the diff.
- Position on a method's receiver name in its declaration renames the receiver in every method of that type.
- Position on the name in a `package` clause renames the package and moves its files to a new directory, updating importers. Refused across module boundaries or onto an existing package.
- It does not rename the same name in files excluded by build constraints, in other modules outside the workspace, or in string literals and non-Go files. Search for leftovers afterwards.

Code actions:

- `-kind` takes a comma-separated list. Kinds are hierarchical: `refactor` includes `refactor.inline.call`.
- `-title` is a regular expression on the action's title. `-exec` executes the first match; without it the matches are only listed. Only one action executes per invocation.
- Extract and inline are less strict than rename: comments can be dropped or moved. Always preview the diff.
- Files with a `// Code generated ... DO NOT EDIT.` header get no code actions.
- `codelens` lists or runs code lenses: `gopls codelens a_test.go` lists; `gopls codelens -exec a_test.go:10 "run test"` runs one.
- `execute` sends a raw command, for example `gopls execute gopls.list_known_packages '{"URI": "file:///abs/path/x.go"}'`. The command set changes between versions; prefer the named subcommands.

## Code action kinds

| Kind                                                        | What it does                                                                                                                                        |
| ----------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------- |
| `quickfix`                                                  | Fixes attached to a diagnostic: fill in a `return`, declare an undefined name, stub the missing methods of an interface, remove an unused parameter |
| `source.organizeImports`                                    | Same as `gopls imports`                                                                                                                             |
| `source.fixAll`                                             | Applies every fix that is considered safe without review                                                                                            |
| `refactor.extract.function`, `refactor.extract.method`      | Turn the selected statements into a new function or method and a call                                                                               |
| `refactor.extract.variable`, `refactor.extract.constant`    | Bind the selected expression to a new local name                                                                                                    |
| `refactor.extract.toNewFile`                                | Move the selected top-level declarations to a new file in the same package                                                                          |
| `refactor.inline.call`                                      | Replace a call with the callee's body. Static calls only; not for generic functions or calls through interfaces                                     |
| `refactor.rewrite.fillStruct`                               | Add the missing fields of a struct literal with zero values or matching names in scope                                                              |
| `refactor.rewrite.fillSwitch`                               | Add the missing cases for an enum-like constant set or a type switch                                                                                |
| `refactor.rewrite.invertIf`                                 | Negate the condition and swap the `if` and `else` blocks                                                                                            |
| `refactor.rewrite.splitLines`, `refactor.rewrite.joinLines` | One item per line, or all on one line, for an argument list or composite literal                                                                    |
| `refactor.rewrite.removeUnusedParam`                        | Remove a parameter and update every caller, keeping arguments with side effects                                                                     |
| `refactor.rewrite.changeQuote`                              | Switch a string literal between raw and interpreted form                                                                                            |
| `source.test`                                               | Test-related actions. Returned only when requested by kind                                                                                          |
| `source.doc`, `source.freesymbols`, `source.assembly`       | Open a report in a browser. Not useful without one                                                                                                  |

`gopls help codeaction` prints the kinds of the installed version. Some actions (add or remove struct tags, implement an interface, move a parameter, generate a test for a function) need an interactive client and are not reachable with `-kind` alone.

## MCP server

`gopls mcp` starts a server over stdio with no editor attached. `-listen=<addr>` serves over HTTP with server-sent events instead; `-logfile=<path>` redirects logs from stderr; `gopls mcp -instructions` prints the usage guidance that ships with the installed version.

Register it once in the agent host as a stdio server whose command is `gopls mcp`, started in the module or workspace root. Do not edit host configuration without the user's agreement.

| Tool                   | Parameters                            | Purpose                                                                                                              |
| ---------------------- | ------------------------------------- | -------------------------------------------------------------------------------------------------------------------- |
| `go_workspace`         | `dir` (optional)                      | Describe the workspace: module, `go.work` workspace or GOPATH; module paths and Go version. Call once at the start   |
| `go_search`            | `query`                               | Fuzzy symbol search by name across the workspace                                                                     |
| `go_file_context`      | `file`                                | Summarise the declarations from other files of the same package that this file uses. Call after first reading a file |
| `go_package_api`       | `packagePaths` (list of import paths) | The exported API of packages, including dependencies. Cheaper than reading the files                                 |
| `go_symbol_references` | `file`, `symbol`                      | Every reference to a symbol. `symbol` is a name as written in that file: `Server`, `Server.Run`, `http.Client`       |
| `go_diagnostics`       | `files` (list; optional)              | Compiler and analysis diagnostics for the files, with suggested fixes as diffs                                       |
| `go_rename_symbol`     | `file`, `symbol`, `new_name`          | Rename a symbol and every reference, with the same safety checks as the CLI rename                                   |
| `go_vulncheck`         | `dir`, `pattern` (optional)           | Run a vulnerability check on the build, for example `pattern: "./..."`                                               |

- Paths are absolute. The server sees files as they are on disk.
- It can read files, run `go` commands to load packages (which may download modules), and write its own cache. It does not edit the source tree except through the edits a tool returns.
- `go_vulncheck` is a convenience for the inner loop. The release gate is still `govulncheck ./...`.

## Feature matrix

| Capability               | CLI                                                       | MCP tool                                        | LSP request (editor)                      |
| ------------------------ | --------------------------------------------------------- | ----------------------------------------------- | ----------------------------------------- |
| Workspace layout         | `gopls stats`                                             | `go_workspace`                                  | none                                      |
| Find a symbol by name    | `gopls workspace_symbol <query>`                          | `go_search`                                     | `workspace/symbol`                        |
| Go to definition         | `gopls definition <pos>`                                  | none; use `go_file_context` or `go_package_api` | `textDocument/definition`                 |
| Go to type definition    | none                                                      | none                                            | `textDocument/typeDefinition`             |
| Find references          | `gopls references <pos>`                                  | `go_symbol_references`                          | `textDocument/references`                 |
| Implementations          | `gopls implementation <pos>`                              | none                                            | `textDocument/implementation`             |
| Type hierarchy           | none                                                      | none                                            | `textDocument/prepareTypeHierarchy`       |
| Call hierarchy           | `gopls call_hierarchy <pos>`                              | none                                            | `textDocument/prepareCallHierarchy`       |
| File outline             | `gopls symbols <file>`                                    | `go_file_context` (cross-file uses)             | `textDocument/documentSymbol`             |
| Package API              | `go doc -all <pkg>`                                       | `go_package_api`                                | none                                      |
| Hover (type, doc, size)  | none                                                      | none                                            | `textDocument/hover`                      |
| Signature at a call      | `gopls signature <pos>`                                   | none                                            | `textDocument/signatureHelp`              |
| Diagnostics              | `gopls check <file>`                                      | `go_diagnostics`                                | pushed after each edit                    |
| Vulnerability check      | `govulncheck ./...`                                       | `go_vulncheck`                                  | `go.mod` diagnostics with `vulncheck` set |
| Rename                   | `gopls rename -w <pos> <name>`                            | `go_rename_symbol`                              | `textDocument/rename`                     |
| Organize imports         | `gopls imports -w <file>`                                 | none                                            | `source.organizeImports`                  |
| Format                   | `gopls format -w <file>` (gofmt rules; use `scripts/fmt`) | none                                            | `textDocument/formatting`                 |
| Extract, inline, rewrite | `gopls codeaction -kind=<kind> -exec -w <pos>`            | none                                            | `textDocument/codeAction`                 |
| Quick fixes              | `gopls codeaction -kind=quickfix -exec -w <file>`         | diffs in `go_diagnostics` output                | `textDocument/codeAction`                 |

## Workflows

Understand before editing:

1. `go_workspace` (or read `go.mod` and `go.work`) to learn the module layout.
2. `go_search` or `gopls workspace_symbol` to locate the symbol.
3. After reading a file, `go_file_context` for what it uses from the rest of its package.
4. `go_package_api` or `go doc` for a dependency's API, instead of reading its source.

Change a declaration (signature, name, type):

1. Find every reference first: `go_symbol_references` or `gopls references -d <pos>`. Read the files it lists and decide which need an edit.
2. For an interface method or a type that may satisfy an interface, also run `gopls implementation <pos>`.
3. For a pure rename, use `gopls rename` or `go_rename_symbol`; do not edit by hand.
4. Make all planned edits, including the reference sites, and save.
5. `go_diagnostics` or `gopls check` on every changed file. Fix and repeat until clean. Review a suggested fix before applying it. Hint and info diagnostics that are unrelated to the task can stay.
6. If `go.mod` changed, run `go_vulncheck` or `govulncheck ./...`.
7. `go test` for the changed packages, then `scripts/fmt` and `scripts/check` before reporting.

## Pitfalls

- Build configuration: references, rename and diagnostics cover only the files that build for the current `GOOS`, `GOARCH` and tags. A query from `foo_linux.go` does not see `foo_windows.go`, and files behind `//go:build integration` are skipped. Repeat with `GOOS=windows gopls references ...`, or with `GOFLAGS=-tags=integration`, for each configuration that matters.
- Call hierarchy shows static calls only. A call through an interface method or a function value does not appear. Combine it with `references` on the interface method and `implementation`.
- `references` on an interface method includes calls made through the interface and the concrete implementations. `references` on an embedded field reports uses of the field, not of the type.
- A package that does not type-check gives partial answers. Fix compile errors (`gopls check`, `go build ./...`) before trusting references or rename.
- A stale `go.mod` or a missing `go.sum` entry makes packages fail to load, and results come back empty with no error. Run `go mod tidy`.
- In a multi-module repository without `go.work`, gopls loads only the module of the file you name. Add a workspace file, or query from inside each module.
- Rename with `-w` writes many files at once. In a repository without version control there is no undo; use `-d` first, or `-w -preserve`.
- Diagnostics from gopls are not the lint gate. A file can be clean for `gopls check` and still fail `scripts/check`.

## Sources

- gopls features: <https://go.dev/gopls/features>
- gopls settings: <https://go.dev/gopls/settings>
- gopls command-line interface: <https://go.dev/gopls/command-line>
- gopls MCP server: <https://go.dev/gopls/features/mcp>

## Related

- `references/refactoring.md` for planning larger moves and renames.
- `references/lint.md` for the lint gate that gopls diagnostics do not replace.
- `references/troubleshooting.md` for build and module loading problems.
- `references/dependency-management.md` for `govulncheck` and `go.mod` hygiene.
