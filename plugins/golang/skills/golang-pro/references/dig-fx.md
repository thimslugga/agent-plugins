# uber-go/dig and uber-go/fx

Use dig or fx only when the project already uses `go.uber.org/dig` or `go.uber.org/fx`, or the user asks for it; otherwise use manual DI per `references/dependency-injection.md`. This file covers the dig container, then what fx adds on top (lifecycle, modules, annotations, logging, shutdown), the errors both produce, and testing.

## Contents

- [dig or fx](#dig-or-fx)
- [dig: container, Provide and Invoke](#dig-container-provide-and-invoke)
- [dig: parameter and result objects](#dig-parameter-and-result-objects)
- [dig: named values, groups and interfaces](#dig-named-values-groups-and-interfaces)
- [dig: decorators and scopes](#dig-decorators-and-scopes)
- [dig: errors and debugging](#dig-errors-and-debugging)
- [fx: application and boot order](#fx-application-and-boot-order)
- [fx: Provide, Supply and Invoke](#fx-provide-supply-and-invoke)
- [fx: lifecycle hooks](#fx-lifecycle-hooks)
- [fx: Annotate](#fx-annotate)
- [fx: modules, Decorate and Replace](#fx-modules-decorate-and-replace)
- [fx: logging](#fx-logging)
- [fx: shutdown](#fx-shutdown)
- [Common errors](#common-errors)
- [Testing](#testing)
- [Review checklist](#review-checklist)
- [Related](#related)
- [Sources](#sources)

## dig or fx

fx is built on dig. The graph primitives (constructors, `In`/`Out` structs, `name`, `group` and `optional` tags, decorators) are the same engine; `fx.In` and `fx.Out` are `dig.In` and `dig.Out`.

| Need                                                                                                 | Use |
| ---------------------------------------------------------------------------------------------------- | --- |
| Resolve a graph at runtime inside a program that owns its own lifecycle (CLI, library, test harness) | dig |
| Long-running service wanting ordered start and stop hooks, signal handling, timeouts, modules        | fx  |

Both resolve by reflection: a missing or mistyped dependency is a startup error, never a compile error. Compensate with a graph-validation test (see [Testing](#testing)).

Rules for both:

- The container or `fx.App` lives in the composition root only. Never inject `*dig.Container`, never resolve from it inside a component.
- Constructors remain plain functions (`func NewX(deps...) (*X, error)`) usable without the container. Return an error instead of panicking; the container reports which dependency path failed.
- One provider per type (per name). The graph is keyed by exact type: `*T` and `T` are different keys, and an interface is never matched to an implementation implicitly.

## dig: container, Provide and Invoke

```go
c := dig.New()
if err := c.Provide(NewConfig); err != nil {
	return err
}
if err := c.Provide(NewDB); err != nil { // func(Config) (*sql.DB, error)
	return err
}
return c.Invoke(func(db *sql.DB) error {
	return db.PingContext(ctx)
})
```

- `Provide` registers a constructor and returns an error for a malformed constructor or a duplicate type. Check every one; an ignored registration error resurfaces later as a confusing missing-type error. Register through one `register(c *dig.Container) error` function shared by `main` and the validation test.
- Constructors are lazy and memoized: nothing runs until an `Invoke` needs the type, and each type is built once per container.
- `Invoke` runs a function with its parameters resolved. If the function returns an error it is returned; a constructor failure comes back wrapped with the dependency path.
- dig has no lifecycle. Closing what was built and handling signals stay in the composition root.

| Container option                 | Effect                                                                                                                             |
| -------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| `dig.DryRun(true)`               | `Provide` and `Invoke` validate the graph but call no constructors and no invoked functions. For validation tests.                 |
| `dig.RecoverFromPanics()`        | A panicking constructor or invoked function becomes a `dig.PanicError` instead of crashing.                                        |
| `dig.DeferAcyclicVerification()` | Cycle detection moves from each `Provide` (the default) to the first `Invoke`. Only for registering very many providers in a loop. |

## dig: parameter and result objects

Embed `dig.In` in a parameter struct to use tags, or when a constructor has more than about four dependencies. Embed `dig.Out` in a result struct to provide several values, or tagged values, from one constructor.

```go
type HandlerParams struct {
	dig.In

	Logger *slog.Logger
	DB     *sql.DB
	Cache  *Cache  `optional:"true"`
	ReadDB *sql.DB `name:"readonly"`
	Routes []Route `group:"routes"`
}

type DBResult struct {
	dig.Out

	Primary  *sql.DB `name:"primary"`
	ReadOnly *sql.DB `name:"readonly"`
}
```

| Tag                 | Where                               | Meaning                                                                          |
| ------------------- | ----------------------------------- | -------------------------------------------------------------------------------- |
| `name:"x"`          | `In` and `Out` fields               | Select or provide the value registered under that name.                          |
| `group:"x"`         | `In` (slice field) and `Out` fields | Consume all values in the group, or contribute one.                              |
| `group:"x,flatten"` | `Out` slice field                   | Contribute each element of the slice to the group, not the slice as one element. |
| `optional:"true"`   | `In` fields                         | Leave the zero value when no provider exists.                                    |

- Fields of `In` and `Out` structs must be exported.
- `optional` hides configuration mistakes: a missing core dependency turns into a nil dereference at first use. Reserve it for features that may truly be absent, and handle the zero value in the constructor.
- A value cannot be both named and in a group, and a group cannot be optional.
- These structs tie the constructor to dig. Keep the core constructor plain and put the `In` struct on a thin adapter when the type is also built by hand in tests.

## dig: named values, groups and interfaces

```go
err = c.Provide(NewPrimaryDB, dig.Name("primary"))
err = c.Provide(NewUserRoute, dig.Group("routes"))
err = c.Provide(NewUserStore, dig.As(new(account.UserStore)))
```

- `dig.Name` and `dig.Group` are the option forms of the result tags, for constructors with a single result.
- Group order is not guaranteed. When order matters (middleware chain, migrations) provide one ordered slice from one constructor instead.
- `dig.As` registers the result under the listed interfaces and not under its concrete type. Consumers request the interface.

## dig: decorators and scopes

```go
err = c.Decorate(func(l *slog.Logger) *slog.Logger { return l.With("component", "worker") })

worker := c.Scope("worker")
err = worker.Provide(NewQueue)                         // visible in this scope and its children only
err = worker.Provide(NewSharedCache, dig.Export(true)) // visible to every scope
```

- A decorator receives the provided value and returns the replacement seen by its scope and that scope's descendants. A type can be decorated once per scope; a second decorator fails with `already decorated`.
- A scope is a child container: it inherits the parent's providers and can add private ones. `dig.Export(true)` on a scope's `Provide` makes that constructor available to all scopes.
- A parent keeps a reference to every scope created from it and there is no way to dispose of one. Use scopes for a fixed set of long-lived modules, not per request; pass request data as function arguments.

## dig: errors and debugging

- `dig.RootCause(err)` returns the error your constructor or invoked function returned, without dig's dependency-path wrapping. Use it before `errors.Is`/`errors.As` on domain errors.
- `dig.IsCycleDetected(err)` reports whether a `Provide` or `Invoke` error is a dependency cycle.
- With `dig.RecoverFromPanics()`, detect a recovered panic with `var pe dig.PanicError; errors.As(err, &pe)`.
- `dig.Visualize(c, w)` writes the graph in DOT format; add `dig.VisualizeError(err)` to mark what failed. Render with `dot -Tsvg`.
- `c.String()` gives a plain-text summary of the container.

## fx: application and boot order

```go
func main() {
	fx.New(
		fx.Supply(cfg),
		fx.Provide(NewLogger, NewDB, NewHTTPServer),
		fx.Invoke(func(*http.Server) {}),
	).Run()
}
```

| Stage                            | What happens                                                                                                                                                                                                                                     |
| -------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `fx.New(opts...)`                | Registers everything, then immediately runs every `fx.Invoke` function, which runs the constructors they need, serially and in dependency order. Constructors append lifecycle hooks as they run. Errors are stored: read them with `app.Err()`. |
| `app.Start(ctx)`                 | Runs `OnStart` hooks one at a time, in the order they were appended (dependencies first). If one fails, the hooks already started are stopped and the error is returned.                                                                         |
| `<-app.Done()` or `<-app.Wait()` | Blocks until SIGINT, SIGTERM or a `Shutdowner.Shutdown` call.                                                                                                                                                                                    |
| `app.Stop(ctx)`                  | Runs `OnStop` hooks in reverse order. Only hooks whose `OnStart` ran are stopped, and all of them run even if one fails.                                                                                                                         |

- `app.Run()` does all four. It returns after a clean shutdown and calls `os.Exit` with a non-zero status when start or stop fails or a `Shutdowner` supplied a non-zero exit code. Deferred calls in `main` do not run on that path; put cleanup in `OnStop` hooks.
- Start and stop each have a timeout of 15 seconds for the whole phase. Change them with `fx.StartTimeout(d)` and `fx.StopTimeout(d)`.
- To embed fx in a program that manages its own signals or exit codes, call `app.Start`, wait, then `app.Stop` yourself with your own contexts instead of `Run`.

## fx: Provide, Supply and Invoke

- `fx.Provide(ctors...)` registers constructors. A constructor runs only if something an `fx.Invoke` needs depends on it. An app with no `Invoke` builds nothing.
- `fx.Invoke(fns...)` runs functions during `fx.New`, in the order given. Use it to force construction of roots (server, workers) and for registration side effects (routes). Keep invoked functions fast: they run before any `OnStart`.
- `fx.Supply(values...)` provides already-built values (parsed config, flags) under their concrete type. Prefer it to `fx.Provide(func() T { return v })`. To supply a value as an interface, wrap it: `fx.Supply(fx.Annotate(v, fx.As(new(I))))`.
- `fx.Options(opts...)` bundles options into one value without creating a module scope.
- Parameter and result objects work as in dig, with `fx.In` and `fx.Out`.

## fx: lifecycle hooks

Constructors must return quickly and do no I/O beyond what construction needs; connecting, listening and starting goroutines belong in `OnStart`. Take `fx.Lifecycle` as a parameter and append a hook.

```go
func NewHTTPServer(lc fx.Lifecycle, cfg Config, h http.Handler, logger *slog.Logger) *http.Server {
	srv := &http.Server{Addr: cfg.Addr, Handler: h, ReadHeaderTimeout: 5 * time.Second}
	lc.Append(fx.Hook{
		OnStart: func(ctx context.Context) error {
			var lcfg net.ListenConfig
			ln, err := lcfg.Listen(ctx, "tcp", srv.Addr)
			if err != nil {
				return fmt.Errorf("listen on %s: %v", srv.Addr, err)
			}
			go func() {
				if err := srv.Serve(ln); !errors.Is(err, http.ErrServerClosed) {
					logger.Error("http server stopped", "err", err)
				}
			}()
			return nil
		},
		OnStop: srv.Shutdown,
	})
	return srv
}
```

- `OnStart` must return promptly: do the part that can fail (bind the port, ping the database) synchronously, then start a goroutine for the blocking part. A blocking `OnStart` stalls every later hook until the start timeout fails the boot.
- Every goroutine started in `OnStart` is stopped and waited for in the matching `OnStop`. `OnStop` waits with `select` on the worker's done channel and `ctx.Done()`.
- The `ctx` passed to a hook is the start or stop context with the phase timeout. Use it for the hook's own work only; do not keep it for the goroutine, it is cancelled when the phase ends.
- Never start goroutines or open listeners in constructors or `init()`: they would run outside the ordering and with no stop hook.
- `fx.StartHook(fn)`, `fx.StopHook(fn)` and `fx.StartStopHook(start, stop)` build a `Hook` from functions with simpler signatures (with or without `context.Context`, with or without an `error` result).
- `fx.ErrorHook(handlers...)` registers handlers called when the application fails to start, for alerting.

## fx: Annotate

`fx.Annotate` attaches tags and interface conversions to an ordinary constructor, so the constructor itself needs no `fx.In`/`fx.Out` struct and stays usable without fx. Prefer it to result structs.

```go
fx.Provide(
	fx.Annotate(NewPrimaryDB, fx.ResultTags(`name:"primary"`)),
	fx.Annotate(NewUserStore, fx.As(new(account.UserStore))),
	fx.Annotate(NewReport, fx.ParamTags(``, `name:"primary"`)),
	fx.Annotate(NewUserHandler, fx.As(new(Route)), fx.ResultTags(`group:"routes"`)),
)
```

- `fx.ParamTags` and `fx.ResultTags` are positional: one tag string per parameter or result, with an empty string to skip a position.
- `fx.As` replaces the result type: the constructor above provides `account.UserStore` and no longer provides `*UserStore`. Several interfaces in one `fx.As` map positionally to several results, not to one result. To keep the concrete type as well, use `fx.As(fx.Self())` alongside.
- `fx.From(new(*Concrete))` is the parameter-side counterpart: it makes an interface parameter resolve from a specific provided concrete type.
- Wrap repeated annotation patterns in a helper, for example `func AsRoute(ctor any) any { return fx.Annotate(ctor, fx.As(new(Route)), fx.ResultTags(`group:"routes"`)) }`.
- Group order is not guaranteed, as in dig.

## fx: modules, Decorate and Replace

```go
var Module = fx.Module("store",
	fx.Provide(
		fx.Annotate(NewUserStore, fx.As(new(account.UserStore))),
		fx.Private, // applies to the constructors in this Provide call
	),
	fx.Decorate(func(l *slog.Logger) *slog.Logger { return l.With("module", "store") }),
)
```

- `fx.Module(name, opts...)` groups options by concern (database, HTTP, metrics), one exported `Module` variable per package. Types provided in a module are visible to the whole application unless marked `fx.Private`, which limits them to the module and the modules it contains.
- `fx.Decorate(fn)` replaces a value for the module it appears in and that module's children. At the top level of `fx.New` it applies everywhere. Siblings are unaffected. One decorator per type per module.
- `fx.Replace(values...)` is `Decorate` with a fixed value, scoped the same way. It matches on the value's concrete type; to replace an interface use `fx.Replace(fx.Annotate(fake, fx.As(new(I))))`.
- Keep `main` to configuration loading, the module list and `Run`.

## fx: logging

fx reports its own events (provided, invoked, hook executed, errors) through an `fxevent.Logger`, by default a console logger writing to stderr.

```go
fx.WithLogger(func(l *slog.Logger) fxevent.Logger {
	return &fxevent.SlogLogger{Logger: l}
})
```

- `fx.WithLogger` takes a constructor, so the event logger can depend on the application's logger. `fxevent.ZapLogger{Logger: l}` is the zap equivalent, for projects already on zap.
- `fx.NopLogger` silences event output.
- To cut noise, wrap a logger and drop `*fxevent.Provided`, `*fxevent.Supplied` and `*fxevent.Decorated` events in `LogEvent`, forwarding the rest.

## fx: shutdown

- Signals: `Run`, `Done` and `Wait` react to SIGINT and SIGTERM.
- From code: inject `fx.Shutdowner` and call `Shutdown(fx.ExitCode(1))` to stop the application, for example when a background worker hits a fatal error. Call it from a goroutine or hook, never from a constructor.
- `app.Wait()` yields an `fx.ShutdownSignal` carrying either the received `Signal` or the requested `ExitCode`; use it instead of `Done` when driving the lifecycle manually and the exit code matters.
- `OnStop` hooks must honour their context. When the stop timeout expires fx reports failure but cannot kill a hook's goroutine.

## Common errors

| Symptom                                                                | Cause                                                                                                                                                            | Fix                                                                                                        |
| ---------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------- |
| `missing type: *T` at `Invoke` or `fx.New`                             | No provider for that exact type: not registered, registered as `T` not `*T`, registered under a name, or only an implementation exists for a requested interface | Register it; match pointer versus value; add the `name` tag; expose the interface with `dig.As` or `fx.As` |
| `already provided by ...` at `Provide`                                 | Two constructors for one type                                                                                                                                    | Name them, or merge into one constructor with an `Out` struct                                              |
| `cannot decorate ...: already decorated`                               | Second decorator for a type in one scope or module                                                                                                               | Combine the decorators, or decorate in a child scope or module                                             |
| Cycle error (`dig.IsCycleDetected`)                                    | Constructors depend on each other                                                                                                                                | Redesign: extract the shared dependency or invert one edge with a callback set after construction          |
| fx app starts but nothing runs                                         | No `fx.Invoke` reaches the constructor                                                                                                                           | Invoke the root type                                                                                       |
| fx boot hangs, then times out                                          | Blocking call in `OnStart`                                                                                                                                       | Move the blocking part into a goroutine; return after the fallible setup                                   |
| Decorator affects the whole app, or not the expected module            | `fx.Decorate` placed at top level, or in a sibling module                                                                                                        | Place it inside the module that should see the change                                                      |
| `fx.Replace` or `fx.Supply` has no effect on consumers of an interface | Value registered under its concrete type                                                                                                                         | Wrap with `fx.Annotate(v, fx.As(new(I)))`                                                                  |
| Nil dereference in a component with an `optional` field                | Provider missing and zero value unchecked                                                                                                                        | Remove `optional` for required dependencies; otherwise substitute a no-op in the constructor               |
| Handlers or middleware run in a varying order                          | Value groups are unordered                                                                                                                                       | Provide one ordered slice from a single constructor                                                        |
| Deferred cleanup in `main` skipped after `Run`                         | `Run` exits the process on failure                                                                                                                               | Use `OnStop` hooks, or drive `Start`/`Stop` manually                                                       |

## Testing

Unit tests call constructors directly with fakes; neither container is involved. Use the container in tests only to validate the graph or to exercise the wired application.

Graph validation, to restore what the compiler would have checked. Run it in CI:

```go
func TestGraph(t *testing.T) {
	if err := fx.ValidateApp(app.Options()); err != nil { // same options main passes to fx.New
		t.Fatal(err)
	}
}

func TestDigGraph(t *testing.T) {
	c := dig.New(dig.DryRun(true))
	if err := register(c); err != nil {
		t.Fatal(err)
	}
	if err := c.Invoke(func(*http.Server) {}); err != nil {
		t.Fatal(err)
	}
}
```

- `fx.ValidateApp(opts...)` checks that the graph is complete without calling constructors or invoked functions. Do not use `fx.New(...).Err()` for this: `fx.New` runs the invoked functions and therefore the real constructors.
- With dig, build a fresh container per test (they are cheap), provide fakes with small constructor functions, and substitute a single dependency of shared test wiring with `Decorate`.

Wired application tests use `go.uber.org/fx/fxtest`:

```go
func TestSignupFlow(t *testing.T) {
	var svc *account.Signup
	app := fxtest.New(t,
		app.Options(),
		fx.Replace(fx.Annotate(&fakeUsers{}, fx.As(new(account.UserStore)))),
		fx.Populate(&svc),
	)
	app.RequireStart()
	t.Cleanup(app.RequireStop)

	// exercise svc
}
```

- `fxtest.New(t, opts...)` fails the test if `fx.New` reports an error and routes fx event logs to the test log. `RequireStart` and `RequireStop` fail the test on hook errors.
- `fx.Populate(&target)` copies a value out of the graph; use it instead of an `fx.Invoke` that assigns to an outer variable.
- `fx.Replace` swaps a dependency even when its provider is buried in a module.
- To assert that wiring fails, use `fx.New(..., fx.NopLogger).Err()`, not `fxtest.New`, which would fail the test.
- `fxtest.NewLifecycle(t)` is an `fx.Lifecycle` for testing one hook-registering constructor without an application: pass it to the constructor, then call `RequireStart()` and `RequireStop()`, or `Start(ctx)`/`Stop(ctx)` to assert on the returned error.

## Review checklist

- Container or app is confined to the composition root; no component takes `*dig.Container` or resolves from it.
- Every `Provide` error is checked (dig); a graph-validation test runs in CI (both).
- Constructors are plain, fast, free of goroutines and return errors; fallible and blocking startup lives in `OnStart`.
- Each `OnStart` goroutine has a matching `OnStop` that stops it and respects `ctx`.
- Interfaces are exposed with `dig.As` or `fx.As`; no reliance on implicit satisfaction.
- No ordering assumptions on value groups; `optional` only on truly optional dependencies.
- Decorators and `fx.Private` are placed in the module they are meant to affect.

## Related

- `references/dependency-injection.md`: the manual default, and when a container is justified at all.
- `references/wire.md`, `references/samber-do.md`: the other containers.
- `references/context.md`, `references/concurrency.md`: hook contexts and stopping goroutines.
- `references/observability.md`: structured logging with `log/slog`.
- `references/testing.md`: fakes and test structure.

## Sources

- dig: <https://pkg.go.dev/go.uber.org/dig>
- fx: <https://uber-go.github.io/fx/> and <https://pkg.go.dev/go.uber.org/fx>
