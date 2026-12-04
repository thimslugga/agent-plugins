# Lint

How to run the house lint standard, what each enabled linter reports and how to fix it, which linters are banned, and the rules for `//nolint`. Read it when `scripts/check` or `golangci-lint` reports a finding, when someone proposes a change to `.golangci.yml`, or before writing a suppression.

## Contents

- [The standard](#the-standard)
- [Run](#run)
- [Read the output](#read-the-output)
- [Two profiles](#two-profiles)
- [Enabled linters](#enabled-linters)
- [Settings and exclusions that change behaviour](#settings-and-exclusions-that-change-behaviour)
- [Error formatting under this config](#error-formatting-under-this-config)
- [Banned and disabled linters](#banned-and-disabled-linters)
- [Rules for nolint](#rules-for-nolint)
- [A finding you disagree with](#a-finding-you-disagree-with)
- [Adopting the config on existing code](#adopting-the-config-on-existing-code)
- [Troubleshooting](#troubleshooting)
- [Related](#related)

## The standard

- Format: gofumpt plus goimports. Vet: `go vet`. Lint: golangci-lint v2 with the curated config `assets/.golangci.yml`, installed into a module as `.golangci.yml` by `scripts/init-config`.
- The project’s discovered lint configuration controls what runs. `scripts/init-config` preserves local and inherited configs by default. Do not select linters on the command line in scripts or CI.
- The config uses `linters.default: none`. Only the listed linters run. A linter that is not listed is off, whatever the golangci-lint default is.
- No file is done until `scripts/check` is clean, or each remaining finding has a specific, justified `//nolint`.
- Do not edit `.golangci.yml` to make a finding go away. A config change is a decision for the project owner; see [A finding you disagree with](#a-finding-you-disagree-with).

## Run

```bash
scripts/fmt                      # gofumpt -w, plus goimports -w when installed
scripts/check                    # gofumpt -l gate, go vet, golangci-lint run
scripts/check ./internal/order   # limit to files, directories or package patterns
scripts/check --script           # gofumpt gate and go vet only, no golangci-lint
```

- Order: `scripts/fmt` first, then `scripts/check`. `scripts/check` exits 0 when clean, 1 on findings, 2 for tool, target selection, or parsing errors.
- Direct commands, when the scripts are not available:

```bash
golangci-lint fmt                               # apply the configured formatters (gofumpt, goimports)
golangci-lint fmt --diff                        # show what would change; exits non-zero on a difference
golangci-lint run                               # all configured linters, plus formatter differences as findings
golangci-lint run --fix                         # apply the automatic fixes that linters provide
golangci-lint run --enable-only errcheck ./...  # one linter, to work through a backlog
golangci-lint run ./internal/order/...          # one package tree
golangci-lint config verify                     # validate .golangci.yml against the schema
golangci-lint linters                           # what the installed version supports and what is enabled
```

- `--fix` is safe for `modernize`, `perfsprint`, `intrange`, `copyloopvar`, `usestdlibvars`, `tagalign`, `godot`, `dupword`, `misspell`, `whitespace` and the formatters. Review the diff.
- Use a pinned golangci-lint release, the same locally and in CI. `modernize` needs v2.6.0 or newer. Install a release binary; do not build it at HEAD.
- golangci-lint checks only code that compiles. Fix `go build ./...` first; a type error produces `typecheck` lines and hides the real findings.

## Read the output

```text
internal/order/store.go:42:10: Error return value of `rows.Close` is not checked (errcheck)
```

- The name in parentheses is the linter. For `staticcheck`, `govet` and `revive` the message starts with the check or rule name (`SA4006`, `printf`, `exported`).
- By default golangci-lint shows one finding per line and caps repeated findings. A fix can therefore reveal a second finding on the same line. Re-run until clean. To see everything at once: `golangci-lint run --max-issues-per-linter 0 --max-same-issues 0 --uniq-by-line=false`.
- Fix in this order: compile errors, `govet` and `staticcheck` (likely bugs), the error-handling group, resource leaks, then style and modernisation.

## Two profiles

|                | Strict: `assets/.golangci.yml`                                                       | Script: `assets/.golangci-script.yml`                                                                                |
| -------------- | ------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------- |
| For            | Modules                                                                              | Single-file `package main` programs created by `scripts/new-script`                                                  |
| `govet`        | All analyzers except `shadow` and `fieldalignment`                                   | Default analyzers                                                                                                    |
| `errcheck`     | Also flags `_ =` assignments and unchecked type assertions                           | Defaults                                                                                                             |
| Not enabled    |                                                                                      | `ireturn`, `interfacebloat`, `unparam`, `dupl`, `thelper`, `usetesting`, `tagalign`, `rowserrcheck`, `sqlclosecheck` |
| Generated code | `strict`: skipped only with the standard `// Code generated ... DO NOT EDIT.` header | `lax`                                                                                                                |

Everything else is the same in both. The rest of this file describes the strict profile.

## Enabled linters

### Correctness

| Linter          | Reports                                                                                                                                                                                                                        | Typical fix                                                                                                        |
| --------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------ |
| `govet`         | `printf` verb and argument mismatch, copied locks, lost `cancel` functions, unusable struct tags, impossible nil checks, unreachable code, misuse of `sync/atomic`, `slog` key-value pairs, loop-variable and `defer` mistakes | These are bugs. Fix the code; do not suppress                                                                      |
| `staticcheck`   | `SA` bugs (ineffective calls, wrong API use, deprecated APIs), `S` simplifications, `ST` style (receiver names such as `this` or `self`, error string form, dot imports)                                                       | Apply the suggested change. For a deprecation, move to the replacement named in the message                        |
| `ineffassign`   | A value assigned and never read                                                                                                                                                                                                | Delete the assignment, or use the value. Often a shadowed `err`                                                    |
| `unused`        | Unused constants, variables, functions, types and fields                                                                                                                                                                       | Delete it. Do not keep code "for later"                                                                            |
| `unconvert`     | A conversion to the type the value already has                                                                                                                                                                                 | Remove the conversion                                                                                              |
| `unparam`       | An unexported function parameter that is never used or always receives the same value; a result that is always the same                                                                                                        | Remove the parameter or result. If a signature is fixed by an interface or a callback type, name the parameter `_` |
| `durationcheck` | Two `time.Duration` values multiplied together: `d * time.Second` where `d` is already a duration                                                                                                                              | Multiply by a plain number: `time.Duration(n) * time.Second`, or use `d` as is                                     |

### Errors

| Linter      | Reports                                                                                      | Typical fix                                                                                                                             |
| ----------- | -------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| `errcheck`  | An unchecked error return; `_ =` discarding an error; a type assertion without the `ok` form | Handle the error or return it. Use `v, ok := x.(T)`. Never discard silently                                                             |
| `errorlint` | `err == ErrX`, `err.(*T)`, a `switch` on an error value or type                              | `errors.Is`, `errors.As`. The format verb is not checked; see [Error formatting under this config](#error-formatting-under-this-config) |
| `errname`   | A sentinel not named `ErrXxx`; an error type not named `XxxError`                            | Rename                                                                                                                                  |
| `nilerr`    | `return nil` inside `if err != nil`, and `return err` inside `if err == nil`                 | Return the error in the first case, `nil` in the second. If dropping the error is intended, suppress with the reason                    |
| `nilnil`    | `return nil, nil`                                                                            | Return a sentinel (`ErrNotFound`) or add a `bool` result: `(T, bool, error)`                                                            |

### Interfaces

| Linter           | Reports                                                          | Typical fix                                                                                                                                               |
| ---------------- | ---------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `ireturn`        | A function that returns an interface type declared in the module | Return the concrete type (`*Store`). Standard-library interfaces, `error`, empty interfaces, anonymous interfaces and generic type parameters are allowed |
| `interfacebloat` | An interface with more than 10 methods                           | Split by consumer need. Aim for 1 to 3 methods; 10 is only the hard limit                                                                                 |
| `inamedparam`    | An interface method with unnamed parameters                      | Name them: `Get(ctx context.Context, id string) (User, error)`                                                                                            |

### Documentation, naming and comment hygiene

| Linter                         | Reports                                                                                           | Typical fix                                                              |
| ------------------------------ | ------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------ |
| `revive` (`exported`)          | An exported identifier without a doc comment, or with a comment that does not start with its name | `// Name does ...`, a full sentence                                      |
| `revive` (`package-comments`)  | A package without a package comment                                                               | `// Package x ...` in one file of the package (`doc.go` when it is long) |
| `revive` (`indent-error-flow`) | `else` after an `if` block that ends in `return`                                                  | Drop the `else` and outdent: guard clauses                               |
| `revive` (`var-naming`)        | An initialism in mixed case (`UserId`, `parseUrl`) and underscores in Go names                    | `UserID`, `parseURL`. Rename with gopls                                  |
| `godot`                        | A top-level comment that does not end in a period                                                 | Add the period                                                           |
| `misspell`                     | Common English misspellings in comments and strings                                               | Correct it                                                               |
| `dupword`                      | A repeated word ("the the") in comments and strings                                               | Delete one                                                               |
| `whitespace`                   | Blank lines at the start or end of a block                                                        | Delete them                                                              |
| `predeclared`                  | A declaration that shadows a predeclared identifier (`len`, `new`, `error`, `max`)                | Rename (`n`, `size`, `limit`)                                            |

### Complexity and duplication

| Linter   | Reports                                                               | Typical fix                                                                                                                                    |
| -------- | --------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| `cyclop` | A function with cyclomatic complexity above 15                        | Extract a named helper for a coherent step, replace a long `switch` with a map or table, return early. Do not split only to satisfy the number |
| `dupl`   | Two code blocks of at least 150 tokens that are structurally the same | Extract the shared part, or use a table. If the two blocks must evolve separately, suppress with that reason                                   |

### Context

| Linter         | Reports                                                                                                                        | Typical fix                                                                                                                           |
| -------------- | ------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------- |
| `containedctx` | A struct with a `context.Context` field                                                                                        | Pass `ctx` as the first parameter of each method that needs it                                                                        |
| `noctx`        | Outbound calls without a context: `http.Get`, `http.NewRequest`, `(*sql.DB).Query` and similar, `net.Dial`, `exec.Command`     | The context form: `http.NewRequestWithContext` plus `client.Do`, `QueryContext`, `(&net.Dialer{}).DialContext`, `exec.CommandContext` |
| `fatcontext`   | A context reassigned from itself inside a loop (`ctx = context.WithValue(ctx, ...)`), so each iteration nests one level deeper | Derive a new variable inside the loop: `ictx := context.WithValue(ctx, ...)`                                                          |

### Tests

| Linter       | Reports                                                                                                                              | Typical fix                                                                                                                                                |
| ------------ | ------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `thelper`    | A test helper that does not call `t.Helper()` first, does not take `t` as the first parameter, or names it something else            | `func mustX(t *testing.T, ...) { t.Helper(); ... }`                                                                                                        |
| `usetesting` | In a test, `os.MkdirTemp`, `os.CreateTemp("", ...)`, `os.Setenv` or `os.Chdir` where a `testing.T` method does the job and cleans up | `t.TempDir()`, `os.CreateTemp(t.TempDir(), ...)`, `t.Setenv()`, `t.Chdir()`. Prefer `t.Context()` over `context.Background()` too (not checked by default) |

### Modernisation and small performance wins

| Linter          | Reports                                                                                                                                                                                                                                             | Typical fix                                                                                                                        |
| --------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| `modernize`     | Code that a newer language or library feature expresses directly: `min`/`max`, `slices` and `maps` functions, `range` over an integer, `any`, `strings.CutPrefix`, `sync.WaitGroup.Go` and others, limited to what the `go` line in `go.mod` allows | Accept the fix (`--fix`)                                                                                                           |
| `intrange`      | `for i := 0; i < n; i++` where `for i := range n` works (Go 1.22+)                                                                                                                                                                                  | Accept the fix                                                                                                                     |
| `copyloopvar`   | `x := x` copies of a loop variable, unnecessary since Go 1.22                                                                                                                                                                                       | Delete the copy                                                                                                                    |
| `perfsprint`    | `fmt.Sprintf` or `fmt.Errorf` where a cheaper call does the same: `strconv.Itoa`, string concatenation, `errors.New`                                                                                                                                | Accept the fix. When it suggests `errors.New` inside a function, declare a package-level sentinel instead (house rule, not linted) |
| `usestdlibvars` | A literal where a standard-library constant exists: `"GET"`, `200`                                                                                                                                                                                  | `http.MethodGet`, `http.StatusOK`                                                                                                  |
| `tagalign`      | Struct tags that are not aligned across fields                                                                                                                                                                                                      | Accept the fix                                                                                                                     |

### Resources

| Linter          | Reports                                                  | Typical fix                                              |
| --------------- | -------------------------------------------------------- | -------------------------------------------------------- |
| `bodyclose`     | An `http.Response.Body` that is not closed on every path | `defer resp.Body.Close()` directly after the error check |
| `rowserrcheck`  | `sql.Rows` iterated without checking `rows.Err()`        | Check `rows.Err()` after the loop                        |
| `sqlclosecheck` | `sql.Rows` or `sql.Stmt` not closed                      | `defer rows.Close()` directly after the error check      |

### Directives and formatting

| Linter                              | Reports                                                                                                                          | Typical fix                                                                    |
| ----------------------------------- | -------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------ |
| `nolintlint`                        | A `//nolint` without a linter name or without a `// reason`; one that suppresses nothing; one written with a space (`// nolint`) | Name the linter and give the reason, delete the directive, or correct its form |
| `gofumpt`, `goimports` (formatters) | "File is not properly formatted"                                                                                                 | `scripts/fmt`. Never format by hand                                            |

## Settings and exclusions that change behaviour

- `govet` runs every analyzer except `shadow` (too many false positives) and `fieldalignment` (reordering churn). Do not reorder struct fields for alignment unless profiling shows a need.
- `errcheck` has `check-type-assertions: true` and `check-blank: true`. `x.(T)` without `ok` and `_ = f()` are findings.
- `errcheck` ignores the `fmt.Print` family and `fmt.Fprint*` to `os.Stdout`, `os.Stderr`, `bytes.Buffer` and `strings.Builder` (its built-in list plus `exclude-functions` for stdout). Everything else is reported, including `Close`, `Flush`, `os.Remove` and `os.Setenv`, and writes to an `http.ResponseWriter`.
- The `std-error-handling` exclusion preset is deliberately not used; it would hide unchecked `Close` and `os.Remove`. Check `Close` on anything you wrote to (a file, a `gzip.Writer`, a `bufio.Writer` via `Flush`), because that is where a write error surfaces. For a deliberate ignore, such as `Close` on a file opened read-only, write `//nolint:errcheck // <reason>`.
- `errorlint` has `errorf: false`: it does not check the verb used for an error in `fmt.Errorf`. Comparisons and type assertions are still checked.
- `nolintlint` has `require-specific` and `require-explanation`: a directive without a linter name or a `// reason` is a finding.
- `revive` runs only `exported`, `package-comments`, `indent-error-flow` and `var-naming`. Its other rules are off.
- The `common-false-positives` preset hides a few `gosec` and `staticcheck` messages that are known to be wrong.
- Checks the config does not make, although the house rules require them. Verify these by review:
  - `Get` prefixes. `GetName` passes the linter; `var-naming` only checks initialism case.
  - A package-level sentinel for a fixed message. `errors.New("empty name")` inside a function passes the linter.
  - Security findings. `gosec` is not in the config; run it separately.
- `generated: strict` means generated files are skipped only when they carry the standard header. A generated file without it is linted; fix the generator, not the output.
- `run.timeout` is 5 minutes.

## Error formatting under this config

The house error rule: wrap with `%w` only when callers should be able to inspect the underlying error, because that makes it part of your API; otherwise annotate without exposing it. Two linters interact with that rule, so use these forms:

| Intent                                                                      | Write                                                                 | Lint result                                                 |
| --------------------------------------------------------------------------- | --------------------------------------------------------------------- | ----------------------------------------------------------- |
| Expose the cause to callers (`errors.Is` and `errors.As` see through)       | `fmt.Errorf("read config %s: %w", path, err)`                         | Clean                                                       |
| Return a condition callers match on                                         | `return ErrNotFound`, or `fmt.Errorf("user %d: %w", id, ErrNotFound)` | Clean                                                       |
| Hide the cause at a boundary, keep its text, give callers your own sentinel | `fmt.Errorf("%w: query users: %s", ErrStore, err.Error())`            | Clean                                                       |
| Annotate only, with no sentinel                                             | `fmt.Errorf("query users: %v", err)`                                  | Clean                                                       |

- No linter checks the verb, so the choice between `%w` and `%v` is made in review. Treat each `%w` as an API decision.
- When callers need to tell this failure apart from others, prefer the third form over the last one.
- Do not switch to `%w` only to quiet the linter when the underlying error is an implementation detail (a driver error, an internal package's type). That is the API leak the rule exists to prevent.
- A message with no dynamic part is a sentinel: `var ErrEmptyName = errors.New("empty name")` at package level.
- In a one-off program under the script profile, inline `errors.New` and `fmt.Errorf` without an error argument are fine.

## Banned and disabled linters

Never add these to the config. A request to add one goes to the project owner with this table.

| Linter                                    | Why it is banned                                                                                                             |
| ----------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------- |
| `wsl`, `wsl_v5`, `nlreturn`               | gofumpt owns whitespace. A whitespace linter fights the formatter                                                            |
| `lll`                                     | The style guide sets no line length. Break long lines for readability, not for a number                                      |
| `funlen`, `gocognit`, `nestif`, `gocyclo` | One complexity family only: `cyclop` at 15. Stacked metrics report the same function several times                           |
| `wrapcheck`                               | It demands wrapping of every external error, which contradicts the rule against wrapping implementation details into the API |
| `gochecknoglobals`                        | It rejects idiomatic package-level values: sentinel errors, `template.Must`, `regexp.MustCompile`                            |

Off by decision, not banned. Enable only when the owner asks:

| Linter                       | Why it is off                                                                                                                            | When to turn it on                                          |
| ---------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------- |
| `err113`                     | Demands `%w` in every `fmt.Errorf`, which contradicts the rule that `%w` only exposes a cause; `errorlint` already covers `==` on errors | Not planned                                                 |
| `gosec`                      | Noisy as a gate                                                                                                                          | Run separately (report-only CI job); see `references/ci.md` |
| `gocritic`                   | The full set is noisy; `staticcheck` covers the important part                                                                           | Individual checks, chosen by the owner                      |
| `exhaustive`                 | Noisy without per-enum configuration                                                                                                     | A codebase with many enum switches                          |
| `nakedret`, `nonamedreturns` | Naked returns are acceptable in short functions                                                                                          | Not planned                                                 |
| `godox`                      | Tracking TODO comments is a workflow choice                                                                                              | Not planned                                                 |
| `testpackage`                | Forcing `_test` packages everywhere is too strict                                                                                        | To enforce black-box tests                                  |
| `depguard`                   | Needs a per-project allow or deny list                                                                                                   | To forbid specific imports                                  |
| `forbidigo`                  | Needs per-project patterns                                                                                                               | To forbid specific calls, such as `fmt.Print` in a service  |
| `sloglint`                   | Only useful where code logs with `log/slog`                                                                                              | A project that uses `log/slog`                              |

## Rules for nolint

1. Fix first. A suppression is the last option, after the finding is understood.
2. Name the linter: `//nolint:errcheck`. A bare `//nolint` is banned; it also hides every future finding on that line.
3. Give the reason after a second `//`, in terms of this code, not of the linter: what makes the finding wrong or the pattern intended here.
4. Keep the scope minimal. Put the directive at the end of the line it applies to, or on its own line directly above. On a `func` line it covers the whole function; on the `package` line it covers the whole file. Use those wider forms only for `cyclop` and `dupl`, never for correctness linters.
5. No space after the slashes: `//nolint:x`, not `// nolint:x`. `nolintlint` reports the spaced form.
6. Several linters on one line: `//nolint:errcheck,gosec // reason`.
7. Delete a directive when it stops suppressing anything. `nolintlint` reports those.
8. `nolintlint` rejects a missing name or reason. Whether the reason is true is still a review question; check every `//nolint` in a diff.

```go
// Good: specific linter, reason about this code.
_ = logger.Sync() //nolint:errcheck // best effort at exit; stderr sync fails on some terminals

//nolint:cyclop // one case per protocol message type; splitting would hide the dispatch table
func (d *decoder) next() (Message, error) {

// Bad: bare, no reason.
_ = logger.Sync() //nolint
```

| Linter group                                                                 | Suppression                                                                                                          |
| ---------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------- |
| `govet`, `staticcheck` `SA` checks, `nilerr`, `ineffassign`                  | Almost never. These are bugs                                                                                         |
| `errcheck` on production paths, `bodyclose`, `sqlclosecheck`, `rowserrcheck` | Only with a specific reason why the error or resource cannot matter                                                  |
| `cyclop`, `dupl`                                                             | Acceptable for a dispatch function or deliberately parallel code that is clearer unsplit                             |
| `ireturn`                                                                    | Acceptable for a factory that selects among implementations at run time                                              |
| `unparam`                                                                    | Acceptable when the signature must match a function type                                                             |
| `revive` (`exported`)                                                        | Do not suppress. Write the comment or unexport the identifier                                                        |

## A finding you disagree with

1. Read the message and the linter's documentation for that check. Most disagreements end here.
2. Decide which case it is:
   - The code is wrong or can be simpler: fix it.
   - The finding is correct in general but this instance is intended: suppress that line with a specific `//nolint` and reason.
   - The linter is wrong about this code (a false positive): suppress that line, and say "false positive" with the cause in the reason.
   - The same finding repeats across the codebase and suppressing each one is noise: stop. Do not edit the config. Report it to the user with the linter name, three example locations, and the options (a setting, a path exclusion, removing the linter).
3. Never do any of these to get a clean run: disable a linter in `.golangci.yml`, add a path or text exclusion, add a blanket `//nolint`, rewrite code into a worse form that the linter happens to accept, or move code into a file with a generated-code header.
4. In review mode, report the finding and your assessment; do not suppress it for the author.
5. Vendored, third-party and generated code is not held to this standard. Say so in the report and leave it unchanged.

## Adopting the config on existing code

- Install with `scripts/init-config`, run `scripts/fmt` as its own commit, then count findings per linter from the summary at the end of `golangci-lint run`.
- Clear automatic fixes first: `golangci-lint run --fix`. Then work one linter at a time with `--enable-only <name>`, correctness linters first, one commit per linter.
- To gate only new code while the backlog exists, run CI with `golangci-lint run --new-from-merge-base=origin/main`. Remove the flag when the backlog is gone. Do not write `new-from-rev` into the shared config permanently.
- Do not mass-insert `//nolint` to reach zero. An honest backlog is better than hidden findings.
- When editing a file in a project that does not use this config, match the existing style and fix only findings in the lines you touch, unless a full cleanup was requested.

## Troubleshooting

| Symptom                                                                | Cause and fix                                                                                                                              |
| ---------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------ |
| `typecheck` findings                                                   | The code does not compile, or the tool was built with an older Go than the module's `go` line. Run `go build ./...`; upgrade golangci-lint |
| "unsupported version of the configuration" or schema errors            | A v1 config with a v2 binary. Run `golangci-lint migrate`, or reinstall the house config with `scripts/init-config --force`                |
| A linter name is unknown                                               | The installed release is older than the linter (`modernize` needs v2.6.0+). Upgrade                                                        |
| Different results locally and in CI                                    | Different golangci-lint versions or Go versions. Pin both                                                                                  |
| A `modernize` suggestion uses an API that the minimum Go version lacks | The `go` line in `go.mod` is higher than intended. `modernize` follows that line                                                           |
| A fix for one linter triggers another                                  | Apply the final form directly instead of following the chain one fix at a time                                                             |
| Timeout                                                                | Raise `run.timeout`, or lint a narrower path. Check that generated or vendored trees are not being analysed                                |
| A stale result after changing the config                               | `golangci-lint cache clean`                                                                                                                |

## Related

- `references/errors.md` for the error-handling rules behind the error linters.
- `references/code-style.md` and `references/naming.md` for the rules that linters do not check.
- `references/documentation.md` for doc comments (`revive`, `godot`).
- `references/modernize.md` for what `modernize` rewrites.
- `references/security.md` for `gosec` and `govulncheck`.
- `references/ci.md` for the lint workflow.
