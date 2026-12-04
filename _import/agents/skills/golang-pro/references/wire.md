# google/wire

Use wire only when the project already uses `github.com/google/wire` or the user asks for it; otherwise use manual DI per `references/dependency-injection.md`. This file covers providers, injectors, provider sets, bindings, cleanup functions, the `wire` command, generated-file handling, generation errors and testing.

## Contents

- [What wire is](#what-wire-is)
- [Setup and commands](#setup-and-commands)
- [Providers](#providers)
- [Injectors](#injectors)
- [Provider sets](#provider-sets)
- [Binding interfaces](#binding-interfaces)
- [Struct providers, values and fields](#struct-providers-values-and-fields)
- [Cleanup functions](#cleanup-functions)
- [Generated file handling](#generated-file-handling)
- [Common errors](#common-errors)
- [Testing](#testing)
- [Review checklist](#review-checklist)
- [Related](#related)
- [Sources](#sources)

## What wire is

- A code generator. It reads an injector stub and writes the ordered constructor calls you would have written by hand into `wire_gen.go`. There is no runtime container and no reflection; the binary does not link wire.
- The graph is keyed by Go type. Exactly one provider per type per injector.
- All providers reachable from the injector's outputs run eagerly, in dependency order, when the injector is called. No lazy construction, no lifecycle hooks, no health checks: the caller owns signal handling and shutdown (see `references/dependency-injection.md`).
- The upstream repository is archived (read-only). Do not expect fixes or features; this is a reason not to adopt wire in a project that does not already use it.

## Setup and commands

Track the generator as a module tool so its version is pinned in `go.mod` (Go 1.24+):

```bash
go get github.com/google/wire
go get -tool github.com/google/wire/cmd/wire
go tool wire gen ./...
```

| Command                 | Effect                                                                                                                                  |
| ----------------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| `wire gen [packages]`   | Write `wire_gen.go` next to each injector file. Packages default to `.`. Bare `wire [packages]` is the same command.                    |
| `wire check [packages]` | Type-check the provider graph and report errors without writing files.                                                                  |
| `wire diff [packages]`  | Print the difference between what would be generated and the files on disk. Exit status 0 when identical, 1 when different, 2 on error. |
| `wire show [packages]`  | Describe the top-level provider sets of a package: their outputs and what they need.                                                    |

| Flag                    | Commands      | Meaning                                                                                     |
| ----------------------- | ------------- | ------------------------------------------------------------------------------------------- |
| `-tags "a b"`           | all           | Extra build tags, appended to the implicit `wireinject`.                                    |
| `-header_file path`     | `gen`, `diff` | Insert the file's content (for example a licence comment) at the top of the generated file. |
| `-output_file_prefix s` | `gen`         | Prepend `s` to the output file name; the file becomes `<s>wire_gen.go`.                     |

Flags follow the subcommand: `go tool wire gen -tags integration ./...`.

## Providers

A provider is an ordinary exported or unexported Go function. Parameters are its dependencies; the first result is what it provides. Three result shapes are accepted:

```go
func NewConfig() Config
func NewDB(cfg Config) (*sql.DB, error)
func NewCache(cfg Config) (*Cache, func(), error) // func() is the cleanup
```

- Providers are the same constructors manual wiring would call. Keep them free of wire imports so they stay usable and testable without it.
- One provider per type. To provide two values of the same underlying type, declare distinct named types (`type PrimaryDSN string`, `type ReplicaDSN string`) or wrapper structs (`type ReplicaDB struct{ *sql.DB }`). Wire has no named or tagged dependencies.
- A provider that returns an interface type provides that interface directly and needs no binding, but house style returns concrete types; use `wire.Bind` instead.

## Injectors

An injector is a function whose signature you write and whose body wire generates. Its file carries the `wireinject` build constraint so the stub is never compiled into the program.

```go
//go:build wireinject

package main

import "github.com/google/wire"

func initApp(ctx context.Context, cfg Config) (*App, func(), error) {
	panic(wire.Build(infraSet, serviceSet, NewApp))
}
```

- The stub body is `panic(wire.Build(...))`. Wire also accepts `wire.Build(...)` followed by a dummy zero-value return, but that form writes `return nil, nil, nil`, which the house standard forbids anywhere a reader might copy it.
- `//go:build wireinject` is the first line of the file, followed by a blank line. Without it the stub and the generated function are both compiled and the build fails with a redeclaration error.
- Injector parameters are treated as already-provided values of their types. Use them for anything built before wiring: `ctx`, parsed configuration, flags, a test fake. They need no entry in `wire.Build`.
- Result shapes mirror providers: `T`, `(T, error)`, `(T, func(), error)`. The injector must return `error` if any provider it uses does, and a cleanup `func()` if any provider it uses has one.
- An injector has one output type besides the cleanup and error. To hand back several objects, return a struct (see `wire.Struct`).
- Several injectors may live in one package; all are generated into the same `wire_gen.go`. Use this for variants (`initServer`, `initWorker`) instead of build-tag tricks on generated files.
- Keep the argument list of `wire.Build` short: provider sets plus the final constructor.
- Call the injector from the composition root only, check `err` before using the cleanup, then `defer cleanup()`. On error the generated code returns a nil cleanup after already running the cleanups of whatever it had built.

## Provider sets

```go
// package postgres
var Set = wire.NewSet(
	Open,
	NewUserStore,
	wire.Bind(new(account.UserStore), new(*UserStore)),
)
```

- `wire.NewSet` groups providers, bindings, values and other sets. A set may include other sets.
- Default layout: one exported set per package, declared in an ordinary (untagged) file next to the constructors it lists. Only injector files carry the `wireinject` tag.
- Every provider, value, binding and set passed to `wire.Build` must be used by the injector's outputs. Unused ones are generation errors, so a shared set that carries extras for another binary breaks this one: keep sets small and compose them.
- A set exported from a library is API. Compatible changes: adding a provider for a type the set did not output before (and that no injector is likely to provide already), or replacing a provider with one that needs the same or fewer inputs. Breaking changes: adding a required input, removing an output, or adding an output that downstream injectors already provide (duplicate binding).

## Binding interfaces

Wire never matches a concrete type to an interface implicitly. Declare it:

```go
wire.Bind(new(account.UserStore), new(*postgres.UserStore))
```

- First argument: pointer to the interface type. Second: pointer to the concrete type as it is provided, so a provider returning `*postgres.UserStore` is bound with `new(*postgres.UserStore)`.
- The concrete type still needs its own provider in the same build; `wire.Bind` only adds the edge.
- Put the binding where the choice is made. A binding in the implementation's set suits one implementation; with several, bind in the injector's `wire.Build` so each binary chooses.

## Struct providers, values and fields

| Form                                | Provides                      | Notes                                                                                                                                       |
| ----------------------------------- | ----------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| `wire.Struct(new(T), "A", "B")`     | `T` and `*T`                  | Fills the named fields from the graph. Other fields stay zero.                                                                              |
| `wire.Struct(new(T), "*")`          | `T` and `*T`                  | Fills every field except those tagged `wire:"-"`.                                                                                           |
| `wire.Value(expr)`                  | The static type of `expr`     | The expression is copied into the generated file. It may not contain function calls or channel receives, and may not be an interface value. |
| `wire.InterfaceValue(new(I), expr)` | `I`                           | For a value that must be provided as an interface, for example `wire.InterfaceValue(new(io.Reader), os.Stdin)`.                             |
| `wire.FieldsOf(new(T), "A", "B")`   | The types of the named fields | Reads fields out of a provided `T` (or `*T`), for example config sections out of a loaded `Config`.                                         |

- Prefer a real constructor to `wire.Struct` once a type has invariants to check. `wire.Struct` suits plain aggregates such as the application struct an injector returns.
- With `"*"`, tag fields that wire must not fill (mutexes, caches, defaulted settings) with `wire:"-"`; otherwise wire demands a provider for their types.
- `wire.FieldsOf` beats writing one accessor provider per config field. Give fields distinct types so they do not collide.
- For runtime values (anything computed, read or opened) use an injector parameter or a provider, never `wire.Value`.

## Cleanup functions

A provider that acquires a resource returns `(T, func(), error)`.

```go
func Open(cfg Config) (*sql.DB, func(), error) {
	db, err := sql.Open("pgx", cfg.DSN)
	if err != nil {
		return nil, nil, fmt.Errorf("open database: %v", err)
	}
	cleanup := func() {
		if err := db.Close(); err != nil {
			slog.Error("close database", "err", err)
		}
	}
	return db, cleanup, nil
}
```

- The generated injector returns one combined cleanup that calls the individual cleanups in reverse construction order, so dependants are released before their dependencies.
- If a provider fails partway, the generated code calls the cleanups of everything already built, then returns the error.
- The cleanup signature is exactly `func()`. It cannot return an error or take a context: handle or log the error inside it, and enforce any deadline inside it.
- A cleanup is for releasing resources. Ordered shutdown of running components (stop the server, drain workers) stays in the composition root, before the deferred cleanup runs.

## Generated file handling

- `wire_gen.go` begins with `// Code generated by Wire. DO NOT EDIT.`, carries a `!wireinject` build constraint, and contains a `//go:generate go run -mod=mod github.com/google/wire/cmd/wire` line, so after the first generation `go generate ./...` regenerates it.
- Commit `wire_gen.go`. A plain `go build` must work without wire installed. Never edit it; change providers or the injector and regenerate.
- Regenerate after any change to a provider signature, a set, a binding or an injector. A stale file usually still compiles against old signatures or fails with confusing argument errors.
- CI gate: `go tool wire diff ./...` fails (exit status 1) when the committed file is stale. Alternatively run `go tool wire gen ./...` followed by `git diff --exit-code`.
- `github.com/google/wire` stays in `go.mod` because injector files import it, even though the compiled program does not.
- Injector files are excluded from normal builds, so `go vet`, gopls and golangci-lint skip them unless given `-tags wireinject`. Passing that tag excludes `wire_gen.go` instead; do not add it to the default lint or build configuration.
- The generated file is recognised as generated code by golangci-lint and needs no exclusion rule. Keep formatters away from it: any rewrite makes `wire diff` report it as stale. If a formatter has touched it, regenerate.

## Common errors

| Message from `wire` (or the compiler)                                                                                                     | Cause                                                                                                                          | Fix                                                                                                                        |
| ----------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------- |
| `no provider found for T`                                                                                                                 | Nothing in the build provides `T`; often an interface with no binding, or a value/pointer mismatch (`T` provided, `*T` wanted) | Add the provider or set; add `wire.Bind`; make provider result and consumer parameter the same type                        |
| `multiple bindings for T`                                                                                                                 | Two providers, sets, values or injector parameters provide `T`                                                                 | Remove one, or give them distinct named types                                                                              |
| `unused provider set`, `unused provider "pkg.Name"`, `unused value of type T`, `unused interface binding to type I`, `unused field "T".F` | Something passed to `wire.Build` is not needed for the outputs                                                                 | Remove it from the build or split the set                                                                                  |
| `cycle for T`                                                                                                                             | Providers depend on each other in a loop                                                                                       | Break the cycle in the design: extract the shared part, or pass one side as a function or interface set after construction |
| `T does not implement I`                                                                                                                  | `wire.Bind` pairs a type with an interface it does not satisfy; usually value versus pointer receiver                          | Bind the pointer type: `new(*Impl)`                                                                                        |
| `argument to Value is too complex`                                                                                                        | `wire.Value` contains a call or similar                                                                                        | Use a provider function or an injector parameter                                                                           |
| `argument to Value may not be an interface value`                                                                                         | Interface-typed expression in `wire.Value`                                                                                     | Use `wire.InterfaceValue`                                                                                                  |
| Compiler: `initApp redeclared in this block`                                                                                              | Injector file lacks `//go:build wireinject`                                                                                    | Add the constraint as the first line                                                                                       |
| Compiler: undefined injector function                                                                                                     | `wire_gen.go` was never generated or not committed                                                                             | Run `wire gen` and commit the result                                                                                       |

## Testing

- Unit tests do not involve wire. Call the constructors directly with fakes, exactly as with manual wiring.
- To test the wired graph with a substitute, write another injector that takes the fake as a parameter. The parameter provides its type, so the real provider for that type must not be in the build:

```go
//go:build wireinject

package app

func InitForTest(users account.UserStore, cfg Config) (*App, func(), error) {
	panic(wire.Build(serviceSet, NewApp))
}
```

- For larger substitutions, compose a test injector from the real sets for the layers under test plus a small set of fake providers with their `wire.Bind` entries. This only works when sets are split by layer; a set that includes its own infrastructure cannot have that infrastructure replaced.
- Put test injectors in an ordinary `wireinject`-tagged file of a non-test package (for example an `apptest` package). The wire command does not load `_test.go` files, so an injector declared there is never generated.
- In a test, check the error before deferring the cleanup: `app, cleanup, err := InitForTest(fake, cfg)`, fail on `err`, then `t.Cleanup(cleanup)`.
- Keep the staleness gate (`wire diff`) in CI; a green test run against an out-of-date `wire_gen.go` proves little.

## Review checklist

- Injector files start with `//go:build wireinject`; stubs use `panic(wire.Build(...))`.
- `wire_gen.go` is committed, unedited and current (`wire diff` exits 0).
- Providers have no wire imports and return concrete types; interfaces are attached with `wire.Bind`.
- No two providers for one type; same-typed values use distinct named types.
- Resource providers return a `func()` cleanup that handles its own error; callers check `err` before `defer cleanup()`.
- Sets are small, per package, and contain nothing the injectors do not use.
- Signal handling and ordered shutdown are written explicitly in the composition root.

## Related

- `references/dependency-injection.md`: the manual default, and when a container is justified at all.
- `references/dig-fx.md`, `references/samber-do.md`: runtime containers.
- `references/ci.md`: where the generated-file gate belongs.
- `references/testing.md`: fakes and test structure.

## Sources

- Repository and guides: <https://github.com/google/wire> (`docs/guide.md`, `docs/best-practices.md`)
- Package documentation: <https://pkg.go.dev/github.com/google/wire>
