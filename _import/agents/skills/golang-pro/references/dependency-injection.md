# Dependency injection

How to wire a Go program: constructor injection by hand in `main` is the default, and a DI container is the exception. Read this when designing or refactoring how services get their dependencies, when ordering startup and shutdown, or when deciding whether a container (wire, dig, fx, samber/do) is justified.

## Contents

- [Default: manual constructor injection](#default-manual-constructor-injection)
- [Constructors](#constructors)
- [Composition root](#composition-root)
- [Lifecycle and shutdown ordering](#lifecycle-and-shutdown-ordering)
- [Testing with fakes](#testing-with-fakes)
- [When a container is justified](#when-a-container-is-justified)
- [Which container](#which-container)
- [The same wiring in each style](#the-same-wiring-in-each-style)
- [Review checklist](#review-checklist)
- [Related](#related)

## Default: manual constructor injection

- Every component receives its dependencies as constructor parameters. `main` (or a `run` function it calls) builds the whole graph in order. No library, no reflection, no generated code.
- This stays the default at any project size. A long `run` function is boring, greppable and checked by the compiler; that is the point.
- Use a container only when the project already uses one, or the user asks for one. If the signals in [When a container is justified](#when-a-container-is-justified) apply, say so and let the user decide; do not introduce one unprompted.

## Constructors

- Shape: `func NewX(deps...) *X` or `func NewX(deps...) (*X, error)`. Return the concrete type.
- Required dependencies are positional parameters. Optional ones use functional options or a config struct (see `references/design-patterns.md`).
- Accept an interface only when the consumer needs substitution (a test fake, a second implementation). Declare that interface in the consuming package, 1 to 3 methods. Otherwise accept the concrete type.
- A constructor does not read the environment, flags, files or package-level variables. Configuration is loaded once in the composition root and passed in as values.
- A constructor does not start goroutines. Long-running work goes in a `Run(ctx context.Context) error` method that the composition root starts and stops.
- No service setup in `init()` and no package-level service variables. Both hide the dependency from the caller and from tests.
- Never pass a container, registry or "app context" bag into a component (service locator). Inject the specific values it uses.
- More than about five constructor parameters usually means the type has more than one job. Split the type before reaching for a parameter struct.
- A dependency chain deeper than three or four levels is a design smell; most services should depend on stores and config directly, not on other services.

```go
// Bad: hidden dependencies, discarded error, cannot be tested without a database.
func NewSignup() *Signup {
	db, _ := sql.Open("pgx", os.Getenv("DATABASE_URL"))
	return &Signup{db: db}
}

// Good: package account declares what it needs and receives it.
type UserStore interface {
	FindByEmail(ctx context.Context, email string) (User, error)
	Insert(ctx context.Context, u User) error
}

func NewSignup(users UserStore, logger *slog.Logger) *Signup {
	return &Signup{users: users, logger: logger}
}
```

## Composition root

- One place builds the graph: `main` calls `run(ctx)`, and `run` returns an error. `os.Exit` and `log.Fatal` appear only in `main`, so every `defer` in `run` executes.
- Build in dependency order: configuration and logger, then infrastructure (database, cache, clients), then stores, then services, then transport (HTTP or gRPC server, consumers).
- Interface satisfaction is implicit: pass `*postgres.UserStore` where `account.UserStore` is wanted. No binding declarations.
- Keep `run` flat. Extract a helper such as `newInfra(cfg) (*infra, func(), error)` only when one function no longer fits on a screen; do not build a home-made container.
- Programs with several binaries share constructors, not a shared wiring package. Each `cmd/<name>/main.go` wires what it needs.

```go
func main() {
	if err := run(context.Background()); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}

func run(ctx context.Context) error {
	ctx, stop := signal.NotifyContext(ctx, os.Interrupt, syscall.SIGTERM)
	defer stop()

	cfg, err := config.Load()
	if err != nil {
		return fmt.Errorf("load config: %v", err)
	}
	logger := slog.New(slog.NewJSONHandler(os.Stderr, nil))

	db, err := sql.Open("pgx", cfg.DatabaseURL)
	if err != nil {
		return fmt.Errorf("open database: %v", err)
	}
	defer db.Close() //nolint:errcheck // process is exiting; nothing to do with the error

	users := postgres.NewUserStore(db)
	signup := account.NewSignup(users, logger)
	srv := &http.Server{
		Addr:              cfg.Addr,
		Handler:           httpapi.NewHandler(signup, logger),
		ReadHeaderTimeout: 5 * time.Second,
	}

	serveErr := make(chan error, 1)
	go func() { serveErr <- srv.ListenAndServe() }()

	select {
	case err := <-serveErr:
		return fmt.Errorf("serve: %v", err)
	case <-ctx.Done():
	}

	shutdownCtx, cancel := context.WithTimeout(context.WithoutCancel(ctx), 10*time.Second)
	defer cancel()
	if err := srv.Shutdown(shutdownCtx); err != nil {
		return fmt.Errorf("shutdown: %v", err)
	}
	return nil
}
```

## Lifecycle and shutdown ordering

- Shut down in reverse construction order. `defer` gives this for free: register each cleanup immediately after the successful construction it belongs to.
- Order by role, not only by construction: (1) stop accepting new work (HTTP `Shutdown`, stop consumers), (2) wait for in-flight work and background workers, (3) flush telemetry and buffered writers, (4) close stores and connections. A database closed before the server has drained fails the in-flight requests.
- The shutdown context must not derive from the already-cancelled signal context. Use `context.WithoutCancel(ctx)` plus a timeout, as above, so values survive and the deadline is fresh.
- Every goroutine the root starts has a stop condition the root controls: a cancelled `ctx`, a closed channel, or a `Shutdown` call. The serve goroutine above ends when `Shutdown` makes `ListenAndServe` return, and the buffered channel means it never blocks.
- With several long-running components, start each with its own goroutine and collect the first error; on any error or signal, cancel the shared context and wait for all of them before the deferred cleanups run (see `references/concurrency.md`).
- A cleanup that can fail and matters (flushing a buffered writer, committing offsets) is called explicitly and its error returned. Use a bare `defer` only for cleanups whose error cannot be acted on.
- A failed construction halfway through must still release what was already built. Early `return` with deferred cleanups does this; hand-rolled "close everything" blocks do not.

## Testing with fakes

- Unit tests call the constructor directly with fakes. No container, no test wiring.
- A fake is a small hand-written type in the `_test.go` file that implements the consumer's interface with in-memory state. Prefer fakes to mock frameworks and call-count assertions: assert on outcomes.
- A nil dependency is acceptable only when the code path under test provably never touches it; otherwise pass a no-op (`slog.New(slog.DiscardHandler)` for loggers).
- To cover the wiring itself, keep `run` testable (it takes `ctx` and returns an error) and add one smoke test that starts it against test infrastructure and cancels the context.

```go
type fakeUsers struct {
	byEmail map[string]account.User
}

func (f *fakeUsers) FindByEmail(_ context.Context, email string) (account.User, error) {
	u, ok := f.byEmail[email]
	if !ok {
		return account.User{}, account.ErrNotFound
	}
	return u, nil
}

func (f *fakeUsers) Insert(_ context.Context, u account.User) error {
	f.byEmail[u.Email] = u
	return nil
}

func TestSignupRejectsDuplicate(t *testing.T) {
	users := &fakeUsers{byEmail: map[string]account.User{"a@example.com": {Email: "a@example.com"}}}
	s := account.NewSignup(users, slog.New(slog.DiscardHandler))

	err := s.Register(t.Context(), "a@example.com")
	if !errors.Is(err, account.ErrDuplicate) {
		t.Fatalf("Register() error = %v, want %v", err, account.ErrDuplicate)
	}
}
```

## When a container is justified

A container replaces the ordered calls in `run` with a set of providers that a tool or runtime orders for you. That is the only thing it buys, plus (for fx and samber/do) a lifecycle framework. It costs a dependency, indirection when reading the code, and for runtime containers the loss of compile-time checking of the graph.

| Situation                                                                                               | Action                                                                                      |
| ------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------- |
| The project already wires with wire, dig, fx or samber/do                                               | Follow the existing library. Do not mix styles or migrate unasked.                          |
| The user asks for a specific library                                                                    | Use it, per its reference file.                                                             |
| New project or service, any size                                                                        | Manual injection.                                                                           |
| `run` is long but linear                                                                                | Still manual. Extract helpers by layer.                                                     |
| Many binaries assemble different subsets of a large graph, and wiring edits dominate review churn       | Raise a container as an option; wire keeps the result closest to manual code.               |
| Dozens of components each with start and stop steps, and hand-ordering has already caused shutdown bugs | Raise fx (or samber/do) as an option.                                                       |
| Plugin-style assembly where the set of components is only known at runtime                              | A runtime container (dig, fx, samber/do) fits; wire and manual wiring cannot express it.    |
| Tests need "the real graph with one piece swapped"                                                      | Not a reason on its own: pass the fake to the same constructors, or give `run` a parameter. |

Rules that hold with any container:

- The container exists only in the composition root. Components never receive it and never resolve their own dependencies from it.
- Constructors stay plain Go functions that work without the container, so unit tests remain manual.
- One container per process. Never build one per request.

## Which container

|                                  | wire                                                         | dig                          | fx                                                           | samber/do                                           |
| -------------------------------- | ------------------------------------------------------------ | ---------------------------- | ------------------------------------------------------------ | --------------------------------------------------- |
| Mechanism                        | Code generation; emits the manual wiring                     | Runtime reflection           | dig plus an application framework                            | Generics; providers resolve dependencies explicitly |
| Missing provider found           | At `wire gen` (before compile)                               | At first `Invoke` (startup)  | At `fx.New` (startup)                                        | At first invoke of the affected service             |
| Runtime dependency in the binary | None (generated code is plain Go)                            | Yes                          | Yes                                                          | Yes                                                 |
| Generated files to commit        | `wire_gen.go`                                                | None                         | None                                                         | None                                                |
| Interface binding                | Explicit `wire.Bind`                                         | `dig.As`                     | `fx.Annotate` with `fx.As`                                   | `do.InvokeAs` or `do.As`                            |
| Instantiation                    | Eager, in generated order                                    | Lazy, memoized per container | Only what an `fx.Invoke` needs                               | Lazy by default; eager and transient available      |
| Start and stop hooks             | None; cleanup `func()` returned by providers, run in reverse | None                         | `fx.Lifecycle` `OnStart`/`OnStop`, signal handling, timeouts | `Shutdown` methods on services, signal handling     |
| Health checks                    | None                                                         | None                         | None                                                         | `HealthCheck` methods on services                   |
| Scoped overrides                 | Separate injector per variant                                | Child scopes, decorators     | Modules, `fx.Decorate`, `fx.Replace`                         | Child scopes, `do.Override`, cloned injector        |
| Maintenance                      | Repository archived (read-only)                              | Active                       | Active                                                       | Active                                              |

Choosing when the choice is open:

- Want the compiler to keep checking the graph and no runtime dependency: wire. Accept that its repository is archived and it has no lifecycle support.
- Long-running service that needs ordered start and stop hooks managed for it: fx.
- Need runtime resolution only, inside a program that owns its own lifecycle (CLI, test harness, library): dig.
- Want a container without reflection or code generation, with built-in shutdown and health checks: samber/do.

## The same wiring in each style

The graph is `Config -> *sql.DB -> *postgres.UserStore -> *account.Signup -> *http.Server`, where `account.NewSignup` takes the `account.UserStore` interface.

```go
// Manual: the order is the code; the interface is satisfied implicitly.
cfg := config.MustLoad()
db, err := postgres.Open(cfg)
if err != nil {
	return err
}
defer db.Close() //nolint:errcheck // process is exiting
srv := httpapi.NewServer(cfg, account.NewSignup(postgres.NewUserStore(db)))
```

```go
// wire: an injector stub in a wireinject-tagged file; `wire gen` writes the manual version.
func initServer() (*http.Server, error) {
	panic(wire.Build(
		config.MustLoad,
		postgres.Open,
		postgres.NewUserStore,
		wire.Bind(new(account.UserStore), new(*postgres.UserStore)),
		account.NewSignup,
		httpapi.NewServer,
	))
}
```

```go
// dig: providers in any order; resolution and errors happen at Invoke.
c := dig.New()
for _, ctor := range []any{config.MustLoad, postgres.Open, account.NewSignup, httpapi.NewServer} {
	if err := c.Provide(ctor); err != nil {
		return err
	}
}
if err := c.Provide(postgres.NewUserStore, dig.As(new(account.UserStore))); err != nil {
	return err
}
return c.Invoke(func(srv *http.Server) error { return srv.ListenAndServe() })
```

```go
// fx: dig plus lifecycle; httpapi.NewServer registers OnStart/OnStop hooks on fx.Lifecycle.
fx.New(
	fx.Provide(
		config.MustLoad,
		postgres.Open,
		fx.Annotate(postgres.NewUserStore, fx.As(new(account.UserStore))),
		account.NewSignup,
		httpapi.NewServer,
	),
	fx.Invoke(func(*http.Server) {}),
).Run()
```

```go
// samber/do: each provider pulls its own dependencies from the injector.
i := do.New()
do.ProvideValue(i, config.MustLoad())
do.Provide(i, func(i do.Injector) (*sql.DB, error) {
	return postgres.Open(do.MustInvoke[config.Config](i))
})
do.Provide(i, func(i do.Injector) (*postgres.UserStore, error) {
	return postgres.NewUserStore(do.MustInvoke[*sql.DB](i)), nil
})
do.Provide(i, func(i do.Injector) (*account.Signup, error) {
	return account.NewSignup(do.MustInvokeAs[account.UserStore](i)), nil
})
do.Provide(i, func(i do.Injector) (*http.Server, error) {
	return httpapi.NewServer(do.MustInvoke[config.Config](i), do.MustInvoke[*account.Signup](i)), nil
})
srv, err := do.Invoke[*http.Server](i)
```

What the comparison shows: only the manual and wire versions fail to compile (or generate) when a dependency is missing; dig and fx take the constructors unchanged but move graph errors to startup; samber/do needs a provider closure per service unless constructors are written against `do.Injector`. Closing the database is still someone's job in every version: a `defer` (manual), a cleanup function returned by the provider (wire), an `OnStop` hook (fx), a `Shutdown` method on a wrapper service (samber/do), or the caller after `Invoke` returns (dig).

## Review checklist

- No package-level service variables, no service setup in `init()`, no `os.Getenv` or flag reads outside the composition root.
- Constructors take dependencies as parameters, return concrete types, start no goroutines, and discard no errors.
- Interfaces are declared by the consumer, are small, and exist because something substitutes them.
- No container, registry or locator is passed into a component.
- Cleanups are deferred right after each successful construction; shutdown stops intake before closing stores; the shutdown context has a fresh timeout.
- Every goroutine started by the root has a stop condition and is waited for.
- A container, if present, was already in the project or was requested, and appears only in the composition root.

## Related

- `references/wire.md`, `references/dig-fx.md`, `references/samber-do.md`: library specifics, only when that library is in use or requested.
- `references/structs-interfaces.md`: where interfaces belong and how to size them.
- `references/design-patterns.md`: functional options and constructor design.
- `references/concurrency.md` and `references/context.md`: running and stopping long-lived components.
- `references/testing.md`: fakes, table-driven tests, test helpers.
- `references/project-layout.md`: where `main`, `run` and the wired packages live.
