# samber/do

Use samber/do only when the project already uses `github.com/samber/do/v2` or the user asks for it; otherwise use manual DI per `references/dependency-injection.md`. This file covers the v2 API: the injector, lazy, eager and transient providers, named services, interface aliasing, packages, scopes, health checks, shutdown, and testing with cloned injectors or overrides.

## Contents

- [What samber/do is](#what-samberdo-is)
- [Injector and providers](#injector-and-providers)
- [Service kinds](#service-kinds)
- [Invoking services](#invoking-services)
- [Interfaces and aliasing](#interfaces-and-aliasing)
- [Named services](#named-services)
- [Packages](#packages)
- [Scopes](#scopes)
- [Health checks](#health-checks)
- [Shutdown](#shutdown)
- [Debugging](#debugging)
- [Common errors](#common-errors)
- [Testing](#testing)
- [Review checklist](#review-checklist)
- [Related](#related)
- [Sources](#sources)

## What samber/do is

- A runtime container built on generics: services are registered and fetched by type parameter, so results need no type assertion. No code generation, no reflection for ordinary provide and invoke.
- Each provider resolves its own dependencies by calling the injector it is given. The graph is therefore discovered at runtime: a missing service is an error at first invoke, not at compile time.
- Lifecycle is by convention: a service that has a `Shutdown` or `HealthCheck` method is picked up automatically.
- Use v2 only (`github.com/samber/do/v2`). v1 has a different API (`*do.Injector` in provider signatures, no scopes); v1 examples do not compile against v2.

```bash
go get github.com/samber/do/v2
```

## Injector and providers

```go
injector := do.New() // *do.RootScope; satisfies do.Injector

do.Provide(injector, func(i do.Injector) (*sql.DB, error) {
	cfg := do.MustInvoke[Config](i)
	return sql.Open("pgx", cfg.DSN)
})
```

- A provider has the type `do.Provider[T]`, that is `func(do.Injector) (T, error)`.
- Inside a provider, resolve dependencies from the `i` parameter, never from an injector captured from the enclosing function. The parameter is how the container records which service depends on which; that record drives shutdown order and cycle detection.
- Keep the real constructors plain (`func NewSignup(users UserStore, logger *slog.Logger) *Signup`) and write the `do.Injector` closure in the composition root or the package's registration file. Constructors that take `do.Injector` directly cannot be unit-tested without a container and turn the container into a service locator.
- Registering a second service for the same type or name panics (`service ... has already been declared`). Registration functions return nothing; treat that panic as a programming error surfaced at startup.
- The injector exists in the composition root. Do not store it in a service or pass it to handlers.

## Service kinds

| Kind      | Register with                      | Package form             | Instantiation                                                                   | Use for                                           |
| --------- | ---------------------------------- | ------------------------ | ------------------------------------------------------------------------------- | ------------------------------------------------- |
| Lazy      | `do.Provide(i, provider)`          | `do.Lazy(provider)`      | Provider runs on first invoke; the result is cached for the injector's lifetime | Default: clients, stores, services                |
| Eager     | `do.ProvideValue(i, value)`        | `do.Eager(value)`        | You build the value before registering it; the container only holds it          | Config, logger, anything already constructed      |
| Transient | `do.ProvideTransient(i, provider)` | `do.Transient(provider)` | Provider runs on every invoke; nothing is cached                                | Cheap per-use objects such as builders or buffers |

- Each has a named variant: `do.ProvideNamed`, `do.ProvideNamedValue`, `do.ProvideNamedTransient`, and `do.LazyNamed`, `do.EagerNamed`, `do.TransientNamed`.
- Lazy services that are never invoked are never built, so their configuration errors stay hidden. Invoke every root service at startup (server, workers) so failures surface before traffic.
- A transient instance is not tracked by the container. Whoever invokes it owns its cleanup.
- Anything holding a connection, pool or goroutine is lazy (or eager), never transient.

## Invoking services

| Function                                                       | Behaviour                                                                                                   |
| -------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| `do.Invoke[T](i) (T, error)`                                   | Resolve by type; build if lazy and not yet built.                                                           |
| `do.MustInvoke[T](i) T`                                        | Same, panics on error.                                                                                      |
| `do.InvokeNamed[T](i, name)`, `do.MustInvokeNamed[T](i, name)` | Resolve by explicit name.                                                                                   |
| `do.InvokeAs[T](i)`, `do.MustInvokeAs[T](i)`                   | Resolve a service whose type is assignable to `T` (typically an interface).                                 |
| `do.InvokeStruct[T](i)`, `do.MustInvokeStruct[T](i)`           | Fill the fields of a struct `T` that carry a `do` tag: `do:""` resolves by field type, `do:"name"` by name. |

- Inside a provider use the `Must` forms. The library recovers a panic raised while a provider runs and returns it as the error of the outer invoke, so dependency failures propagate without an `if err != nil` per dependency.
- Outside providers (the composition root) use `do.Invoke` and handle the error. This is the one place the house rule against panicking applies unchanged.
- `do.InvokeStruct` uses reflection and ties the struct to the container. Prefer explicit invokes passed to a constructor.

## Interfaces and aliasing

Register the concrete type; let consumers ask for the interface they declare.

```go
do.Provide(injector, func(i do.Injector) (*postgres.UserStore, error) {
	return postgres.NewUserStore(do.MustInvoke[*sql.DB](i)), nil
})

do.Provide(injector, func(i do.Injector) (*account.Signup, error) {
	users := do.MustInvokeAs[account.UserStore](i) // implicit: any service assignable to the interface
	return account.NewSignup(users, do.MustInvoke[*slog.Logger](i)), nil
})
```

- `do.InvokeAs` searches registered services for one assignable to `T`. When more than one matches, which one is returned is not deterministic. With several implementations, use an explicit alias or a named service.
- Explicit alias: `do.As[*postgres.UserStore, account.UserStore](injector)` returns an error (`do.MustAs` panics); afterwards `do.Invoke[account.UserStore]` works. Named form: `do.AsNamed[Initial, Alias](i, initialName, aliasName)`. In a package list use `do.Bind[Initial, Alias]()` or `do.BindNamed`.
- `do.Invoke[T]` matches the registered type exactly. Invoking an interface that was only registered as its concrete type fails with `do.ErrServiceNotFound` unless aliased.

## Named services

```go
do.ProvideNamed(injector, "db.primary", func(i do.Injector) (*sql.DB, error) { return openPrimary(i) })
do.ProvideNamed(injector, "db.replica", func(i do.Injector) (*sql.DB, error) { return openReplica(i) })

replica := do.MustInvokeNamed[*sql.DB](i, "db.replica")
```

- Names distinguish several services of one type. Declare the names as constants next to the registrations; a typo is a runtime `do.ErrServiceNotFound`.
- An unnamed registration uses a name derived from the type, so a named and an unnamed service of the same type coexist.

## Packages

`do.Package` bundles registrations so each Go package exposes one value and the root lists them.

```go
// package postgres
var Package = do.Package(
	do.Lazy(func(i do.Injector) (*sql.DB, error) {
		return Open(do.MustInvoke[Config](i))
	}),
	do.Lazy(func(i do.Injector) (*UserStore, error) {
		return NewUserStore(do.MustInvoke[*sql.DB](i)), nil
	}),
	do.Bind[*UserStore, account.UserStore](),
)

// package main
injector := do.New(config.Package, postgres.Package, account.Package, httpapi.Package)
```

- Registration order does not matter for lazy services; resolution happens at invoke. `do.Bind` must come after the registration of the service it aliases.
- `do.New(packages...)`, `do.NewWithOpts(opts, packages...)` and `scope.Scope(name, packages...)` all accept packages.

## Scopes

```go
root := do.New(config.Package, postgres.Package)
admin := root.Scope("admin", adminapi.Package) // *do.Scope
```

- A scope is a child injector. Invoking from a scope searches the scope, then its ancestors. Services registered in a scope are invisible to its parent and siblings.
- Use scopes for a fixed set of long-lived modules whose services must not leak into each other, or that are shut down as a unit.
- Scope names are unique under a parent; creating a second scope with the same name panics. A scope stays registered in its parent until the parent shuts down. Do not create a scope per request; pass request data as function arguments.
- Shutting down a scope shuts down its children and its own services, not its ancestors'.

## Health checks

A service opts in by having one of these methods:

```go
func (s *Store) HealthCheck() error                    // do.Healthchecker
func (s *Store) HealthCheck(ctx context.Context) error // do.HealthcheckerWithContext
```

- One service: `do.HealthCheck[T](i) error`, `do.HealthCheckWithContext[T](ctx, i)`, `do.HealthCheckNamed(i, name)`, `do.HealthCheckNamedWithContext(ctx, i, name)`.
- Everything visible from an injector: `injector.HealthCheck()` and `injector.HealthCheckWithContext(ctx)` return `map[string]error` keyed by service name; a nil value means healthy. Expose this from the readiness endpoint and fail when any value is non-nil.
- Prefer the context form and pass the request context so a hung dependency cannot hang the probe. `do.InjectorOpts` offers `HealthCheckTimeout` (per service), `HealthCheckGlobalTimeout` and `HealthCheckParallelism`; timeouts surface as `do.ErrHealthCheckTimeout`.
- The check is made on the built instance, so it works whatever type the service is registered under. A lazy service that has not been invoked is not checked and reports nil.

## Shutdown

A service opts in by having one `Shutdown` method in any of four shapes:

```go
func (s *Store) Shutdown()                          // do.Shutdowner
func (s *Store) Shutdown() error                    // do.ShutdownerWithError
func (s *Store) Shutdown(ctx context.Context)       // do.ShutdownerWithContext
func (s *Store) Shutdown(ctx context.Context) error // do.ShutdownerWithContextAndError
```

Default to the last shape: it can report failure and respect a deadline.

```go
func run(ctx context.Context) error {
	injector := do.New(config.Package, postgres.Package, account.Package, httpapi.Package)

	srv, err := do.Invoke[*httpapi.Server](injector) // builds the graph; fails fast
	if err != nil {
		return fmt.Errorf("build server: %v", err)
	}
	go srv.Serve() // ends when the container calls srv.Shutdown

	_, report := injector.ShutdownOnSignalsWithContext(ctx, syscall.SIGTERM, os.Interrupt)
	if !report.Succeed {
		return fmt.Errorf("shutdown: %v", report)
	}
	return nil
}
```

- `injector.Shutdown()` and `injector.ShutdownWithContext(ctx)` shut down child scopes, then the injector's services, dependants before their dependencies, and return a `*do.ShutdownReport`.
- `injector.ShutdownOnSignals(signals...)` and `ShutdownOnSignalsWithContext(ctx, signals...)` block until one of the signals arrives, then shut down and return `(os.Signal, *do.ShutdownReport)`. With no signals listed they listen for SIGTERM and interrupt. They are methods of the root injector only.
- `*do.ShutdownReport` has `Succeed bool` and `Errors map[do.ServiceDescription]error`. It implements `error`, and the pointer is non-nil even on success: check `report.Succeed`, never `if err := injector.Shutdown(); err != nil`, and never return the report as an `error`.
- Only services that were built are shut down. A lazy service never invoked has nothing to release.
- Shutdown order comes from the dependencies recorded at invoke time. A dependency reached outside the provider's `i` is not recorded and may be shut down too early.
- Single service: `do.Shutdown[T](i) error`, `do.ShutdownWithContext[T](ctx, i)`, `do.ShutdownNamed(i, name)`, plus `Must` forms.
- Bound the whole shutdown with a context deadline: `injector.ShutdownWithContext(ctx)` with a `context.WithTimeout`.
- Types such as `*sql.DB` have `Close`, not `Shutdown`. Register a small wrapper type with a `Shutdown` method, or close them in the composition root after the container has shut down.

## Debugging

- `do.ExplainInjector(injector)` returns a description of the scope tree and its services; print its `String()`.
- `do.ExplainService[T](i)` and `do.ExplainNamedService(i, name)` describe one service with its dependencies and dependants; the second result reports whether it was found.
- `injector.ListProvidedServices()` and `injector.ListInvokedServices()` list what is registered and what has been built. Comparing the two at startup finds services nothing uses.
- `do.NewWithOpts(&do.InjectorOpts{Logf: ...})` logs container activity; the options also carry hook slices (`HookBeforeRegistration`, `HookAfterRegistration`, `HookBeforeInvocation`, `HookAfterInvocation`, `HookBeforeShutdown`, `HookAfterShutdown`) for timing or metrics.

## Common errors

| Symptom                                            | Cause                                                                                                                                | Fix                                                                                                                  |
| -------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------- |
| `do.ErrServiceNotFound` (`could not find service`) | Type not registered; registered as `*T` but invoked as `T` or as an interface; wrong name; service lives in a sibling or child scope | Match the exact registered type; use `do.InvokeAs` or an alias for interfaces; invoke from the scope that can see it |
| `do.ErrServiceNotMatch`                            | `do.InvokeAs` found no service assignable to the interface                                                                           | Register an implementation, or fix the method set (pointer versus value receiver)                                    |
| `do.ErrCircularDependency`                         | Providers invoke each other in a loop                                                                                                | Redesign the dependency; do not hide the cycle behind a transient or a named alias                                   |
| Panic `has already been declared` at startup       | Duplicate registration, or a duplicate scope name                                                                                    | Remove one, name them, or use `do.Override` in tests                                                                 |
| Wrong implementation injected intermittently       | `do.InvokeAs` with several matching services                                                                                         | Alias explicitly with `do.As`/`do.Bind`, or use named services                                                       |
| Provider error appears only under traffic          | Lazy service first invoked by a request                                                                                              | Invoke roots at startup; check `injector.HealthCheck()` before serving                                               |
| Resource closed while still in use during shutdown | Dependency resolved from a captured injector, so the edge was not recorded                                                           | Resolve through the provider's `i` parameter                                                                         |
| Shutdown "fails" although nothing went wrong       | `*do.ShutdownReport` compared to nil as an `error`                                                                                   | Check `report.Succeed`                                                                                               |
| Tests need a container to build one service        | Constructors take `do.Injector`                                                                                                      | Keep constructors plain; put the invokes in the registration closure                                                 |

## Testing

Unit tests call plain constructors with fakes and do not need the container. Use the container in tests only to exercise the wired graph with selected pieces replaced.

```go
func newTestInjector(t *testing.T) *do.RootScope {
	t.Helper()
	injector := do.New(config.Package, postgres.Package, account.Package)
	do.Override(injector, func(do.Injector) (*postgres.UserStore, error) {
		return postgres.NewUserStore(testDB(t)), nil
	})
	do.OverrideNamedValue(injector, "smtp.addr", "127.0.0.1:0")
	t.Cleanup(func() {
		if report := injector.Shutdown(); !report.Succeed {
			t.Errorf("shutdown: %v", report)
		}
	})
	return injector
}
```

- The override family replaces a registration without the duplicate panic: `do.Override`, `do.OverrideNamed`, `do.OverrideValue`, `do.OverrideNamedValue`, `do.OverrideTransient`, `do.OverrideNamedTransient`.
- Override before the service, or anything depending on it, has been invoked. Overriding a service that was already built does not shut the old instance down, and services built earlier keep the old dependency.
- The override's type parameter must be the registered type. To replace a service that is registered concretely but consumed through an interface, either override the concrete type or register the fake under the interface with `do.OverrideValue[account.UserStore](injector, fake)` and make sure consumers resolve the interface exactly (an alias), not through `do.InvokeAs`, which could still pick the real one.
- `injector.Clone()` (root injector only; `CloneWithOpts(opts)` to change options) copies registrations, including child scopes, without the built instances: lazy services are rebuilt on first invoke in the clone, while eager values are shared with the original. Clone a fully registered base injector per test, then override in the clone, so tests do not share lazily built state.
- Build one injector per test (or per clone); never share a mutable injector between parallel tests.
- For a graph check without real infrastructure, build the injector with fakes for the infrastructure layer and invoke every root service; any `do.ErrServiceNotFound` or cycle fails the test.

## Review checklist

- Import path is `github.com/samber/do/v2`; provider signatures use `do.Injector`, not `*do.Injector`.
- The injector appears only in the composition root and registration files; constructors and services never receive it.
- Providers resolve dependencies through their own `i` parameter, with `Must` forms; the root uses `do.Invoke` and handles errors.
- Root services are invoked at startup; stateful services are lazy or eager, not transient.
- Multiple implementations of an interface are aliased or named; no reliance on `do.InvokeAs` choosing.
- Stateful services implement `Shutdown(ctx context.Context) error`; shutdown is bounded by a deadline and judged by `report.Succeed`.
- No per-request scopes or per-request injectors.
- Tests override before first invoke and shut their injector down.

## Related

- `references/dependency-injection.md`: the manual default, and when a container is justified at all.
- `references/wire.md`, `references/dig-fx.md`: the other containers.
- `references/context.md`: deadlines for health checks and shutdown.
- `references/testing.md`: fakes and test helpers.
- `references/samber-lo.md`, `references/samber-oops.md`, `references/samber-slog.md`: other libraries by the same author, under the same "only if already used" rule.

## Sources

- Documentation: <https://do.samber.dev>
- Package documentation: <https://pkg.go.dev/github.com/samber/do/v2>
