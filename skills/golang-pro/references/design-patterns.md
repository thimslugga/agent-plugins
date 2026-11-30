# Design patterns

Package and dependency rules, constructors and options, initialization, resource lifecycle, limits and retries, large-data handling, and how much architecture a project needs. Read it when designing a new package or API, wiring a service's startup and shutdown, or deciding whether layers (clean, hexagonal, DDD) are warranted.

## Contents

- [Least mechanism](#least-mechanism)
- [Packages and dependencies](#packages-and-dependencies)
- [Constructors and options](#constructors-and-options)
- [Initialization](#initialization)
- [Resource management](#resource-management)
- [Graceful shutdown](#graceful-shutdown)
- [Limits, timeouts and retries](#limits-timeouts-and-retries)
- [Data handling](#data-handling)
- [Architecture](#architecture)
- [Review checklist](#review-checklist)
- [Related](#related)

## Least mechanism

Choose the simplest tool that does the job, in this order:

1. The core language (a function, a struct, a slice, a map, a channel).
2. The standard library.
3. A shared library the project already depends on.
4. A new dependency, only when the options above cannot do the job.

The same order applies to structure: a function before a type, a concrete type before an interface, one package before several, a flat layout before layers. Add the next mechanism when a present problem needs it, not for a future that may not come. Some repetition is cheaper than the wrong abstraction.

## Packages and dependencies

- A package is a directory, and its name is the access path: callers write `pkg.Name`, so design the two together (`http.Client`, not `http.HTTPClient`).
- One concept per package. Keep its exported API small and focused; everything else stays unexported or under `internal/`.
- Split a package when its name no longer describes everything in it. Do not split earlier, and do not split by kind of thing (`models`, `types`, `utils`, `helpers`, `common`): those names describe nothing, so they collect everything.
- Minimize dependencies, explicit and implicit. Explicit ones are imports and `go.mod` requirements. Implicit ones are things the code assumes without stating: environment variables, the working directory, global state, registration by blank import, the order in which something else ran.
- Do not depend on undocumented or internal behaviour of another package: unexported state reached by reflection or `go:linkname`, unspecified ordering (map iteration, goroutine scheduling), the text of error messages, or the exact output of `String()`.
- Before adding a dependency, check: can the stdlib do it in a screen of code, is the module maintained, what does it pull in transitively, and is its licence acceptable. A small copy of the one function you need is often better than a large module.
- Import cycles are a design signal. Move the shared type to the package both sides depend on, or have the consumer declare a small interface. Do not create a catch-all `types` package to break the cycle.
- Dependencies are passed in, not reached for. A type receives its collaborators through its constructor; it does not read package-level variables or call singletons.

## Constructors and options

Pick the lightest form that fits:

| Situation                                                                                                 | Form                                                      |
| --------------------------------------------------------------------------------------------------------- | --------------------------------------------------------- |
| Zero value is ready to use                                                                                | No constructor. Document that the zero value is usable    |
| A few required inputs, nothing optional                                                                   | `New(a, b) *T`, or `(*T, error)` when validation can fail |
| Several optional settings, mostly plain data                                                              | `New(required, Config{...})`. Zero fields mean "default"  |
| Public API that must grow without breaking callers, options with behaviour, or zero cannot mean "default" | Functional options: `New(required, opts ...Option)`       |
| Building needs a multi-step protocol with validation between steps                                        | Builder. Rare in Go; try the forms above first            |

Functional options are not the default. They cost one exported function per setting and hide the full set from a reader. Use them where a config struct falls short.

```go
// Option configures a Server.
type Option func(*Server) error

// WithReadTimeout sets the read timeout. The default is 5s.
func WithReadTimeout(d time.Duration) Option {
	return func(s *Server) error {
		if d <= 0 {
			return fmt.Errorf("read timeout %v: must be positive", d)
		}
		s.readTimeout = d
		return nil
	}
}

// NewServer returns a Server that listens on addr.
func NewServer(addr string, opts ...Option) (*Server, error) {
	s := &Server{addr: addr, readTimeout: 5 * time.Second} // defaults first
	for _, opt := range opts {
		if err := opt(s); err != nil {
			return nil, fmt.Errorf("server option: %w", err)
		}
	}
	return s, nil
}
```

- Required inputs are positional parameters. Options are for optional settings only.
- Set defaults before applying options. When the same option is given twice, the last one wins.
- If any option can be invalid, options return an error and the constructor returns `(*T, error)`. If none can, use `type Option func(*T)` and keep the constructor infallible.
- Validate in the constructor, including combinations of settings. A constructed value is valid; methods do not re-check configuration.
- A constructor does no I/O and starts no goroutines unless its name and doc comment say so (`Dial`, `Open`, `Start`). Then it takes `ctx` and returns an error.
- `ctx` is never an option and never a config field. It is the first parameter of the call that uses it.
- Return the concrete type (`*Server`), not an interface.
- With a config struct, copy it into the type. Do not keep the caller's pointer, or later changes by the caller change your state.

## Initialization

- Avoid `init()`. It runs implicitly before `main` and before every test, cannot return an error, cannot take parameters, and its order across files and packages is easy to break. Build things in an explicit constructor called from `main`.
- Acceptable `init()` uses are pure, cannot fail and touch nothing outside the process: registering a driver or codec in a registry that exists for that purpose.
- No mutable package-level state (connections, clients, caches, configuration). Hold it in a struct and pass that struct. Package-level variables are fine for values that never change after declaration: sentinel errors, compiled regular expressions, lookup tables, embedded files.
- Read configuration (flags, environment, files) once, in `main`, into a typed struct. Pass the fields down. Library packages do not read the environment.
- Put defaults in code (`Config{Port: 8080}`), where a reader and the compiler can see them. Avoid defaults hidden in struct tags that a reflection library applies.
- Compile a regular expression once: `var nameRE = regexp.MustCompile(...)` at package level with a constant pattern. `MustCompile` inside a function recompiles on every call. A pattern that comes from input uses `regexp.Compile` and handles the error.
- Embed static assets with `//go:embed` (into a `string`, `[]byte` or `embed.FS`) instead of reading files relative to the working directory at run time.
- Enumerations: make the zero value mean "unknown or unset", so that an uninitialized or undecoded field is not mistaken for a real member. Give the type a `String()` method.

```go
// Status is the lifecycle state of an order.
type Status int

// Order states. The zero value is StatusUnknown.
const (
	StatusUnknown Status = iota
	StatusActive
	StatusSuspended
)
```

Start at zero with a real member only when that member is the correct default and absence does not need to be detected.

## Resource management

- Release on the line after the error check of the acquire: `defer f.Close()`, `defer rows.Close()`, `defer resp.Body.Close()`, `defer cancel()`, `defer mu.Unlock()`, `defer ticker.Stop()`. Cleanup placed further down is skipped by the next early return someone adds.
- Whoever opens a resource closes it. A function that receives an `io.Reader` or a `*sql.DB` does not close it. A constructor that opens something returns a type with `Close`.
- `defer` runs at function exit, not at the end of a loop iteration. In a loop, move the body into a function so that each iteration releases its resource.
- For anything written to, the `Close` error is the write error: buffered data may reach the disk only then. Return it. For a read-only resource, a plain `defer f.Close()` is fine.

```go
func writeFile(path string, data []byte) (err error) {
	f, err := os.Create(path)
	if err != nil {
		return fmt.Errorf("create %s: %w", path, err)
	}
	defer func() { err = errors.Join(err, f.Close()) }()

	if _, err := f.Write(data); err != nil {
		return fmt.Errorf("write %s: %w", path, err)
	}
	return nil
}
```

- Wrapping writers (`bufio.Writer`, `gzip.Writer`, `csv.Writer`, `tar.Writer`) need their own `Flush` or `Close`, checked, before the underlying file is closed.
- HTTP response bodies: always close. Read the body to the end before closing if the connection should be reused.
- After a `rows.Next()` loop, check `rows.Err()`. The loop also ends on an error.
- Release several resources in reverse order of acquisition. Stacked `defer`s do this.
- Make `Close` safe to call twice when shutdown paths can overlap (`sync.Once`, or a closed flag under the mutex).
- Do not use finalizers for correctness. Offer an explicit `Close`. As a safety net for a native handle only, use `runtime.AddCleanup` (Go 1.24+) instead of `runtime.SetFinalizer`: several cleanups can attach to one object, cycles do not block them, and the cleanup receives a separate argument instead of the object, so it cannot resurrect it. The cleanup function and its argument must not reference the object, or it never runs.

```go
r := &Resource{handle: acquire()}
runtime.AddCleanup(r, release, r.handle) // release(handle uintptr); gets the handle, not r
```

## Graceful shutdown

```go
func run(ctx context.Context, cfg Config) error {
	ctx, stop := signal.NotifyContext(ctx, os.Interrupt, syscall.SIGTERM)
	defer stop()

	db, err := sql.Open("pgx", cfg.DSN)
	if err != nil {
		return fmt.Errorf("open database: %w", err)
	}
	defer db.Close() // closed last, after the server has drained

	srv := &http.Server{Addr: cfg.Addr, Handler: newHandler(db), ReadHeaderTimeout: 5 * time.Second}
	errc := make(chan error, 1)
	go func() { errc <- srv.ListenAndServe() }()

	select {
	case err := <-errc:
		return fmt.Errorf("listen: %w", err) // failed to start, or stopped by itself
	case <-ctx.Done():
		stop() // a second signal now ends the process at once
	}

	shutdownCtx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()
	if err := srv.Shutdown(shutdownCtx); err != nil {
		return fmt.Errorf("shutdown: %w", err)
	}
	return nil
}
```

- `main` only calls `run` and maps its error to an exit code. All setup lives in `run`, so that deferred cleanup executes and the function can be tested. `os.Exit` and `log.Fatal` skip deferred functions; call them in `main` only.
- The shutdown context starts from `context.Background()`: the signal context is already cancelled at that point.
- Order: stop accepting new work, drain in-flight work within a deadline, stop background goroutines and wait for them, then close shared resources (database, queue clients) in reverse order of creation.
- `ListenAndServe` returns `http.ErrServerClosed` after `Shutdown`; test for it with `errors.Is` where that return value is read after shutdown. `Shutdown` does not wait for hijacked connections (WebSocket) or for goroutines that handlers started; track those yourself.
- Keep the drain deadline below the platform's kill grace period (Kubernetes sends SIGKILL 30 seconds after SIGTERM by default).
- The same shape applies to gRPC servers, queue consumers and workers: signal context, start, block, drain with a deadline, close.

## Limits, timeouts and retries

- Bound everything that can grow with load: goroutines, queue depth, channel buffers, in-memory batches, connection pools, cache entries, request body size (`http.MaxBytesReader`), response size read from others (`io.LimitReader`). An unbounded resource grows until the process dies.
- When a limit is reached, decide explicitly: block (backpressure), reject with an error, or drop. Do not grow.
- A fixed-capacity channel is the simplest bounded pool: fill it with the resources, acquire with a `select` on the channel and `ctx.Done()`, release by sending back. Use the pool built into the client (`database/sql`, `http.Transport`) when one exists, and set its limits (`SetMaxOpenConns`, `MaxConnsPerHost`).
- Every call that leaves the process has a deadline. `http.DefaultClient` has none; create a client with `Timeout` set and reuse it. Set `http.Server` timeouts, at least `ReadHeaderTimeout`.
- Retry only what can succeed on retry: timeouts, connection errors, HTTP 429 and 503. Do not retry validation errors, other 4xx, or a done context. Retry a non-idempotent operation only with an idempotency key.
- Bound the attempts, back off exponentially with jitter, and stop when the context ends:

```go
func retry(ctx context.Context, attempts int, base time.Duration, op func(context.Context) error) error {
	var err error
	for i := range attempts {
		if err = op(ctx); err == nil || !retryable(err) {
			return err
		}
		if i == attempts-1 {
			break
		}
		t := time.NewTimer(base<<i + rand.N(base)) // math/rand/v2
		select {
		case <-ctx.Done():
			t.Stop()
			return errors.Join(ctx.Err(), err)
		case <-t.C:
		}
	}
	return fmt.Errorf("after %d attempts: %w", attempts, err)
}
```

- Retry at one layer only. Retries stacked in the client, the service and the caller multiply the load during an outage.

## Data handling

| Type     | Use for                                                                               |
| -------- | ------------------------------------------------------------------------------------- |
| `string` | The default: immutable text, map keys, values that are compared or displayed          |
| `[]byte` | I/O buffers and data that is mutated in place or built up                             |
| `[]rune` | Only when indexing by code point is needed; to walk text, `for range` over the string |

- Each `string` to `[]byte` conversion (either direction) can allocate and copy. Stay in one representation along a path. The `bytes` package mirrors `strings`, and `strconv.Append*` and `fmt.Append*` write into a `[]byte` directly.
- Build strings in a loop with `strings.Builder`, not `+=`.
- Do not load an unbounded dataset into a slice. Return an iterator, or take a callback, so that the caller handles one item at a time and memory stays constant.

```go
// Users yields every user row. It stops at the first error and yields it.
func (s *Store) Users(ctx context.Context) iter.Seq2[User, error] {
	return func(yield func(User, error) bool) {
		rows, err := s.db.QueryContext(ctx, `SELECT id, name FROM users`)
		if err != nil {
			yield(User{}, fmt.Errorf("query users: %w", err))
			return
		}
		defer rows.Close()
		for rows.Next() {
			var u User
			if err := rows.Scan(&u.ID, &u.Name); err != nil {
				yield(User{}, fmt.Errorf("scan user: %w", err))
				return
			}
			if !yield(u, nil) {
				return // the consumer stopped; the deferred Close releases the rows
			}
		}
		if err := rows.Err(); err != nil {
			yield(User{}, fmt.Errorf("iterate users: %w", err))
		}
	}
}
```

- An iterator that holds a resource releases it with `defer` inside the iterator function, as above. It must stop when `yield` returns false, and must not call `yield` again after that.
- Stream between services: decode with `json.Decoder` and encode with one `json.Encoder` on the `http.ResponseWriter`, item by item; copy bodies with `io.Copy`. Never `io.ReadAll` a body with no size limit.
- Once a streamed response has started, the status code is sent. A later error can only be logged and the stream cut short, so validate everything possible before the first write.
- Page large reads by key (`WHERE id > $last ORDER BY id LIMIT n`) when the consumer is slow or the work must be resumable; a long-lived cursor holds a connection and a snapshot.

## Architecture

Follow the architecture the project already has. For new code, start with the least structure that works and add a layer only when a concrete problem calls for it. No architecture style is a default.

Rules that hold at every size:

- Keep business rules free of transport and storage details: no `http.Request`, SQL or vendor SDK types in the functions that decide things. In a small program this is a matter of which function does what, not of extra packages.
- Validate input once, at the boundary (HTTP handler, CLI parsing, message consumer), and convert it to internal types. Code inside the boundary trusts those types and does not re-validate.
- Make invalid states unrepresentable where it is cheap: a typed enumeration instead of a raw string, a type with unexported fields and a validating constructor (`NewEmail(raw) (Email, error)`) instead of a string checked in ten places.
- Dependencies are explicit: passed to constructors, wired by hand in `main`. No globals, no service locators.
- Interfaces are declared by the consumer, small, and introduced when there is a second implementation or a test that truly cannot use the real thing.

How much structure:

| Situation                                                                                                                             | Structure                                                                                                    |
| ------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------ |
| Script, small CLI, single-purpose tool                                                                                                | One `package main`, a few files. No layers, no interfaces for their own sake                                 |
| Library                                                                                                                               | One package per concept; `internal/` for what is not API                                                     |
| Service with a few endpoints over one datastore (CRUD)                                                                                | Handlers call a store type directly. Packages by feature (`order`, `billing`), not by layer                  |
| Business rules that are substantial and need tests without infrastructure; or a second transport or storage is real, not hypothetical | Separate the core from its adapters (layered: clean or hexagonal)                                            |
| Several subdomains with different rules and vocabulary, usually several teams                                                         | Bounded contexts as top-level packages under `internal/`; DDD tactical patterns inside the complex ones only |

Signs of over-engineering:

- An interface with exactly one implementation and no test double that needs it.
- Layers that only forward calls: handler to service to repository, each a one-line pass-through.
- The same struct copied field by field between layers with no difference in meaning.
- Packages named after pattern roles (`usecase`, `entity`, `port`, `adapter`, `infrastructure`) in a program with one transport and one datastore.
- A "domain" layer that holds only structs with getters, while the rules live in handlers.
- A repository interface per table, written before any query exists.

Signs that a layer is now warranted:

- Handlers contain business decisions next to SQL and JSON, and the same rule exists in two handlers.
- Testing a rule needs a database or an HTTP server.
- A second entry point (CLI, queue consumer, gRPC) must reuse the logic of the first.
- A change of vendor or schema touches files that hold business rules.

### Layered: clean and hexagonal

Both styles express one rule: dependencies point inward. The core (domain types, rules, use-case orchestration) imports no transport, storage or vendor package. Adapters import the core and never the reverse. `cmd/<name>/main.go` builds the concrete adapters and passes them in. The two differ mainly in vocabulary, so pick one vocabulary and use it throughout.

| Term                          | In Go                                                                                                                               |
| ----------------------------- | ----------------------------------------------------------------------------------------------------------------------------------- |
| Entity (domain)               | Struct with methods that enforce its rules; imports only the stdlib                                                                 |
| Use case, application service | Concrete struct with one method per operation; takes `ctx`; depends on small interfaces it declares                                 |
| Driven (secondary) port       | Small interface declared in the core package that uses it, such as an order store or a payment charger                              |
| Driven (secondary) adapter    | Concrete type in its own package (`postgres`, `stripe`) that satisfies that interface; returns a concrete type from its constructor |
| Driving (primary) adapter     | HTTP handler, gRPC server, CLI command or consumer that calls the use case                                                          |
| Driving (primary) port        | Usually no interface at all: the adapter holds the concrete use-case type                                                           |

A layout that follows Go package rules:

```text
cmd/server/main.go        wiring only
internal/order/           core: Order, its rules, Service, the interfaces Service needs
internal/order/postgres/  driven adapter: implements the order store
internal/payment/stripe/  driven adapter: implements the charger
internal/httpapi/         driving adapter: handlers, request and response types, error mapping
```

- Do not create a shared `port` or `interfaces` package. An interface lives next to the code that calls it.
- Do not make a constructor return an interface so that it "implements the port". Return the concrete type; the consumer's interface is satisfied implicitly.
- Do not declare an interface for the use case itself unless a handler test needs a fake. If it does, the handler package declares the one or two methods it calls.
- The adapter translates errors at the boundary: `sql.ErrNoRows` becomes the core's `ErrNotFound`, so that storage errors do not leak into the core. The driving adapter maps core errors to status codes and does not send internal error text to clients.
- Keep transactions out of the core's vocabulary. Give the store a method that covers the whole unit of work, or pass a function to run inside a transaction.

### Domain-driven design

Use the tactical patterns only where the domain has real rules and invariants. A context that is plain CRUD stays plain CRUD.

| Concept        | In Go                                                                                                                                                                 |
| -------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Value object   | Small struct with unexported fields, a validating constructor, value receivers, compared with `==`; methods return new values (`Money.Add` returns `(Money, error)`)  |
| Entity         | Struct with an identity field; equality by ID                                                                                                                         |
| Aggregate      | Root entity that owns its children. Fields unexported; every change goes through a root method that checks the invariants. Load and save the aggregate as a whole     |
| Repository     | Interface with a few methods per aggregate root (find by ID, save), declared where it is used; implemented in a storage package                                       |
| Domain service | Plain function or small struct, for a rule that spans aggregates                                                                                                      |
| Domain event   | Immutable struct named in the past tense (`OrderPlaced`), returned by the aggregate method that caused it; the application layer publishes it after the save succeeds |

- One bounded context is one top-level package under `internal/`, organized vertically (its domain, its use cases, its adapters). Do not create global `domain/`, `application/` and `infrastructure/` trees shared by all contexts.
- Contexts do not import each other's domain types. They communicate through events, or through a small interface that the consuming context declares; a translation function in the consumer (anti-corruption layer) converts the other context's data into its own types.
- Represent money as integer minor units with a currency, never as a float.
- Refer to other aggregates by ID, not by pointer.
- Split contexts into separate modules (`go.work`) only when they are released or owned separately.

## Review checklist

| Finding                                                                             | Fix                                                             |
| ----------------------------------------------------------------------------------- | --------------------------------------------------------------- |
| New dependency for something the stdlib does in a few lines                         | Use the stdlib                                                  |
| Package named `utils`, `common`, `helpers`, `models`                                | Move each item to the package that owns the concept             |
| Functional options for two settings, or on an internal type                         | Plain parameters or a config struct                             |
| Option validation that panics or is ignored                                         | Options return `error`; the constructor returns `(*T, error)`   |
| `init()` that opens connections, reads the environment or can fail                  | Explicit constructor called from `main`                         |
| Mutable package-level variable                                                      | Field on a struct that is passed in                             |
| `regexp.MustCompile` inside a function                                              | Package-level variable                                          |
| Enumeration whose zero value is a real state, where "unset" matters                 | Zero value is `Unknown`                                         |
| `Close` far from the open, or missing on an error path                              | `defer` right after the error check                             |
| `defer` inside a loop                                                               | Function per iteration                                          |
| Error from `Close` or `Flush` on a written file dropped                             | Join it into the returned error                                 |
| `rows.Next()` loop without `rows.Err()`                                             | Check it after the loop                                         |
| `runtime.SetFinalizer`                                                              | Explicit `Close`; `runtime.AddCleanup` as a safety net          |
| `log.Fatal` or `os.Exit` outside `main`                                             | Return an error                                                 |
| Server without signal handling or a drain deadline                                  | `signal.NotifyContext` and `Shutdown` with a timeout            |
| `http.DefaultClient`, `http.Get`, or a server with no timeouts                      | Client with `Timeout`; server with `ReadHeaderTimeout`          |
| Unbounded queue, cache, goroutine count or `io.ReadAll` of external input           | Explicit limit and a policy when it is reached                  |
| Retry loop with no attempt bound, no backoff, or blind to the context               | Bounded attempts, backoff with jitter, `select` on `ctx.Done()` |
| Whole table or file loaded into a slice                                             | Iterator or streaming                                           |
| Layers, ports or repositories with a single implementation and pass-through methods | Remove the layer; call the concrete type                        |
| Business rules inside handlers or SQL adapters, duplicated                          | Move them to a core function or type with no I/O                |

## Related

- `references/structs-interfaces.md`: interface design, receivers, option structs, compile-time interface checks.
- `references/errors.md`: panic versus error, wrapping, sentinel errors, error translation at boundaries.
- `references/concurrency.md`: goroutine lifecycle, worker pools, `errgroup`.
- `references/context.md`: timeouts, cancellation, work that outlives a request.
- `references/project-layout.md`: directory structure, `cmd/` and `internal/`, workspaces.
- `references/dependency-injection.md`: manual wiring and when a DI library is justified.
- `references/dependency-management.md`: adding, auditing and upgrading modules.
- `references/database.md`: transactions, pools, repositories.
- `references/data-structures.md`: choosing slices, maps and containers.
- `references/code-style.md`: guard clauses and control flow.
