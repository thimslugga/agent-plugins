# Code style

Style decisions the formatter does not make: where to break a line, which declaration form to use, how to shape control flow and function signatures, and how to order a file. Read it when writing or reviewing Go for clarity. Whitespace, alignment and import grouping belong to gofumpt and goimports (`scripts/fmt`); never hand-format around them.

## Contents

- [Line breaks](#line-breaks)
- [Declarations](#declarations)
- [Slices, maps and literals](#slices-maps-and-literals)
- [Control flow](#control-flow)
- [Conditions](#conditions)
- [Function shape](#function-shape)
- [Value or pointer parameters](#value-or-pointer-parameters)
- [File organization](#file-organization)
- [Imports](#imports)
- [Strings and conversions](#strings-and-conversions)
- [Abstraction and API surface](#abstraction-and-api-surface)
- [What the linters enforce](#what-the-linters-enforce)
- [Review checklist](#review-checklist)
- [Related](#related)

## Line breaks

- There is no line-length limit and no linter for one. Break a line when it is hard to read, not when it passes a column.
- Break at semantic boundaries: after an opening parenthesis, between arguments, before a chained call. Never split in the middle of an expression to fit a width.
- When a call or literal does not fit on one line, go all the way: one argument per line, with a trailing comma, and the closing parenthesis on its own line. Do not leave a ragged mix of two-per-line.
- A signature that needs wrapping usually has too many parameters. Fix the parameter list first (see [Function shape](#function-shape)); if it still wraps, put each parameter on its own line.
- Do not break a long string literal (an error message, a URL, a struct tag) to shorten the line. It stops being greppable.

```go
srv, err := newServer(
	ctx,
	cfg.Addr,
	logger,
	withReadTimeout(5*time.Second),
)
```

## Declarations

| Situation                                                           | Form                                                         |
| ------------------------------------------------------------------- | ------------------------------------------------------------ |
| Starts at a non-zero value                                          | `name := "default"`                                          |
| Starts at the zero value and is set later, or is ready to use empty | `var count int`, `var buf bytes.Buffer`, `var mu sync.Mutex` |
| Pointer to a zero value                                             | `new(T)` or `&T{}`                                           |
| Pointer to a populated struct                                       | `&T{Field: v}`                                               |
| Needed only for one check                                           | `if err := validate(in); err != nil {`                       |
| Package-level                                                       | `var` or `const`, grouped in a block when related            |

- The form carries meaning: `var` says "this starts at zero". Do not write `x := 0` or `s := ""` for a value that is about to be assigned.
- Scope a variable to the `if`, `for` or `switch` that uses it. Do not use the init form when the value is needed after the block.
- Watch `:=` in an inner scope: it declares a new variable and silently shadows the outer one, most often `err`. Assign with `=` when you mean the outer variable.
- Prefer a constant to a magic literal when the value has a role (`maxRetries`), and leave self-evident literals (`0`, `1`, `""`) alone.

## Slices, maps and literals

- A nil slice is the default empty slice. `var users []User` works with `len`, `range` and `append`; do not allocate `[]User{}` out of habit, and do not design APIs that distinguish nil from empty.
- Exception: `encoding/json` encodes a nil slice as `null` and an empty slice as `[]`. When the wire format must be `[]`, initialize with `[]User{}` or `make`.
- A nil map panics on write. Create a map before the first assignment: `m := map[string]int{}` or `make(map[string]int, n)`.
- Preallocate when the size is known: `make([]User, 0, len(ids))`, `make(map[string]int, len(items))`. Do not guess a large capacity; `make([]T, 0, 1000)` wastes memory when the usual case is ten.
- Composite literals of struct types from another package use field names. A positional literal breaks when the type gains or reorders a field, and `go vet` (`composites`) reports it.
- Omit zero-value fields from a literal unless stating them documents intent.

## Control flow

- Handle errors and edge cases first and return. The happy path stays at the left margin.
- No `else` after a block that ends in `return`, `break`, `continue` or `goto`. `revive` (`indent-error-flow`) reports the `return` case.
- For a simple assignment, set the default and then override it. An `else` chain hides which branch is the default.

```go
level := slog.LevelInfo
switch {
case debug:
	level = slog.LevelDebug
case quiet:
	level = slog.LevelWarn
}
```

- Use `switch` when the same value is compared more than twice. A tagless `switch` replaces an `if`/`else if` chain.
- A `switch` over an enum has a `default` that reports the unexpected value (return an error; panic only for a state the program cannot reach). Go cases do not fall through, so never write `break` at the end of a case.
- Use `range` instead of an index loop. Count with `for i := range n` (Go 1.22+). Loop variables are per-iteration (Go 1.22+): do not write `v := v` copies.
- Label a `break` or `continue` that must leave an outer loop from inside a `select` or `switch`; a bare `break` there only leaves the inner statement.

## Conditions

- When a condition has three or more operands, name the parts. A wall of `||` and `&&` hides the rule being applied.
- Keep an expensive operand inline and last so that short-circuit evaluation can skip it. Hoisting it into a named boolean makes it run every time.

```go
isAdmin := user.Role == RoleAdmin
isOwner := resource.OwnerID == user.ID
if isAdmin || isOwner || hasOverride(ctx, user, resource) {
	allow()
}
```

- Compare against the positive case where you can (`if ok`, `if len(s) == 0`), and do not compare a boolean with `true` or `false`.

## Function shape

- One function, one job. Split when a function mixes levels of abstraction or when `cyclop` passes 15; do not split a linear function only because it is long.
- At most three or four parameters. Past that, group them in an option struct, or use functional options for an API whose optional settings will grow.
- Parameter order: `ctx context.Context` first, then inputs, then output destinations. `error` is the last result.
- Do not pass `ctx` inside an option struct, and do not store it in a struct.
- Avoid boolean parameters that switch behaviour (`render(doc, true, false)`). Use two functions, a named constant type, or an option.
- Name results only when the names document something the types do not: two results of the same type (`(written int64, err error)`, `(advance int, token []byte, err error)`), or a result a deferred function must modify. Do not name results only to enable a bare `return`.
- A bare `return` is acceptable in a function short enough to see whole (a few lines). In anything longer, return the values explicitly.
- `defer` the cleanup immediately after the acquire succeeds, so the pair stays together and every return path is covered.

## Value or pointer parameters

This is about function parameters. Receiver choice is a type-level decision and is covered elsewhere.

| Pass                        | When                                                                                                     |
| --------------------------- | -------------------------------------------------------------------------------------------------------- |
| Value                       | `string`, numbers, `bool`, `time.Time`, small structs read without mutation                              |
| Value (already a reference) | slices, maps, channels, functions, interfaces: never `*[]T`, `*map[K]V` or `*io.Reader`                  |
| Pointer                     | the function mutates the argument                                                                        |
| Pointer                     | the struct is large (rule of thumb: past about 128 bytes) or holds a `sync.Mutex` or other no-copy field |
| Pointer                     | nil is meaningful, such as an optional field in a partial update (`name *string`)                        |

- Do not take a pointer "to save memory" on a small type. The copy is cheap and the value stays on the stack.
- If the choice matters for performance, benchmark it; do not reason from the size alone.

## File organization

- Order within a file: package comment and clause, imports, constants, variables, types, constructors, methods, unexported helpers.
- Keep a type, its constructor and its methods together. Give a type its own file when it has a substantial method set; name the file after the type.
- Order functions so a reader can go top down: exported API first, the helpers it calls below.
- Keep `init` rare and small. Prefer explicit initialization from `main`, where failure can be handled.

## Imports

- goimports owns grouping: standard library first, then everything else. Do not hand-order.
- Blank imports (`_ "pkg"`) exist for their side effects. Put them in `main` or in tests, where the side effect is visible at the root of the program, never in a library package. Comment each one with what it registers.
- No dot imports in production code. They hide where a name comes from.
- Alias an import only on a collision.

## Strings and conversions

- Use `strconv` for a single number or boolean conversion (`strconv.Itoa(n)`), and `fmt.Sprintf` when composing several values. `perfsprint` reports the simple cases.
- Use `%q` for a string in an error or log message so empty values and stray whitespace are visible: `fmt.Errorf("unknown region %q", name)`.
- Concatenate with `+` for a fixed, small number of parts. Build in a loop with `strings.Builder`, or `strings.Join` when the parts are already a slice.
- Use the named constants the standard library provides (`http.MethodGet`, `http.StatusOK`, `time.RFC3339`); `usestdlibvars` reports the literals.
- Convert explicitly and narrowly. Check the range before a narrowing integer conversion.
- Use a type parameter when a function works on a set of types and must stay type-safe: `func Contains[T comparable](s []T, v T) bool`, not `[]any`. Do not reach for generics when one concrete type is all the code needs.

## Abstraction and API surface

- Use `slices`, `maps` and `cmp` before writing a helper or adding a dependency. A third-party collection library is justified only when the project already uses it.
- A little copying is better than a little dependency. Three similar lines do not need an abstraction; extract when the pattern has proved stable.
- Avoid `reflect` unless the problem is inherently about unknown types (encoding, generic tooling).
- Unexport by default. Exporting later is compatible; unexporting is a breaking change. Every exported name is a commitment.
- When you edit an existing file, match its style. Restyle the whole file only when asked.

## What the linters enforce

| Rule                                           | Enforced by                        |
| ---------------------------------------------- | ---------------------------------- |
| Whitespace, grouping, import order             | gofumpt, goimports (`scripts/fmt`) |
| No `else` after `return`                       | `revive` (`indent-error-flow`)     |
| Keyed fields for imported struct literals      | `go vet` (`composites`)            |
| `for i := range n`, no loop-variable copies    | `intrange`, `copyloopvar`          |
| Newer standard library and language forms      | `modernize`                        |
| `strconv` and concatenation over `fmt.Sprintf` | `perfsprint`                       |
| Standard library constants                     | `usestdlibvars`                    |
| Function complexity                            | `cyclop` (max 15)                  |
| Redundant conversions, unused parameters       | `unconvert`, `unparam`             |

Everything else in this file needs a reviewer. Do not add whitespace, line-length or function-length linters to get it: gofumpt owns whitespace and `cyclop` is the only complexity gate.

## Review checklist

- [ ] Errors and edge cases return early; the happy path is not nested.
- [ ] No `else` after a terminating block; defaults are set first and then overridden.
- [ ] Conditions with three or more operands use named booleans, with expensive checks kept inline and last.
- [ ] `var` for zero values, `:=` for non-zero values; no accidental shadowing of `err`.
- [ ] Maps are created before the first write; slices are left nil unless JSON must be `[]`; capacity is preallocated only when known.
- [ ] Struct literals use field names.
- [ ] Functions take at most three or four parameters, `ctx` first; no behaviour-switching booleans.
- [ ] Named results only where they document; no bare `return` in a long function.
- [ ] No pointers to small values, slices, maps or interfaces without a reason.
- [ ] Wrapped calls are one argument per line with a trailing comma.
- [ ] Blank imports only in `main` or tests; no dot imports.
- [ ] Nothing is exported that does not need to be.

## Related

- `references/naming.md`: every naming rule.
- `references/documentation.md`: comments and doc comments.
- `references/structs-interfaces.md`: receiver choice, struct and interface design.
- `references/design-patterns.md`: option structs and functional options.
- `references/errors.md`: error handling inside the control flow shown here.
- `references/modernize.md`: replacing older forms with current language and standard library features.
- `references/lint.md`: linter configuration.
