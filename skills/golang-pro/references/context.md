# Context

How to create, pass, cancel and read `context.Context`: deadlines, request-scoped values, HTTP servers and clients, database calls and trace propagation. Read it when work must stop on cancel or timeout, when background work must outlive a request, or when deciding whether data belongs in a context value.

## Contents

- [Rules](#rules)
- [Which context to use](#which-context-to-use)
- [Cancellation](#cancellation)
- [Timeouts and deadlines](#timeouts-and-deadlines)
- [Work that outlives the request](#work-that-outlives-the-request)
- [Values](#values)
- [HTTP servers](#http-servers)
- [Outbound calls](#outbound-calls)
- [Trace propagation](#trace-propagation)
- [Review checklist](#review-checklist)
- [Related](#related)

## Rules

- `ctx context.Context` is the first parameter, named `ctx`. Never store it in a struct and never put it in an option struct: the struct outlives the call, and later calls would run on a context that is already cancelled or belongs to another request.
- Pass the caller's context down the whole call chain, to every function that blocks or does I/O. One `context.Background()` in the middle detaches everything below it from the caller's cancellation and deadline.
- Create `context.Background()` only at the top: `main`, a long-lived background loop started from `main`, and test setup. In tests use `t.Context()` (Go 1.24+), which is cancelled just before the test's cleanup functions run.
- Never pass a nil context. Use `context.TODO()` when no context is available yet; it marks a gap to close, and it must not stay in finished code.
- Call the `cancel` function of every `WithCancel`, `WithTimeout` and `WithDeadline` on all paths, normally `defer cancel()` on the next line. The only exception is a function that hands both the context and `cancel` to its caller.
- Context values carry request-scoped metadata only. They never carry function arguments, dependencies or configuration.
- Do not write your own type that implements `context.Context`. Derive from an existing context.

## Which context to use

| Situation                                             | Use                                                                                   |
| ----------------------------------------------------- | ------------------------------------------------------------------------------------- |
| `main`, process-level setup                           | `context.Background()`, usually wrapped by `signal.NotifyContext`                     |
| Test                                                  | `t.Context()`                                                                         |
| HTTP handler                                          | `r.Context()`                                                                         |
| A caller gave you one                                 | That one, or a context derived from it                                                |
| Signature not yet migrated                            | `context.TODO()` as a temporary marker                                                |
| Stop a group of goroutines yourself                   | `context.WithCancel(ctx)`                                                             |
| Bound one operation by a duration                     | `context.WithTimeout(ctx, d)`                                                         |
| Bound by an absolute time (job SLA, budget passed in) | `context.WithDeadline(ctx, t)`                                                        |
| Background work that must survive the request         | `context.WithoutCancel(ctx)` with its own timeout                                     |
| Run cleanup when a context ends                       | `context.AfterFunc(ctx, f)`                                                           |
| Record why it was cancelled                           | `context.WithCancelCause`, `context.WithTimeoutCause`, read with `context.Cause(ctx)` |

## Cancellation

- Cancellation is cooperative. Nothing stops unless the code checks: pass `ctx` to every blocking call, select on `<-ctx.Done()` around channel operations, and check `ctx.Err()` in long CPU-bound loops (every iteration, or every N iterations when one iteration is cheap).
- Cancelling a parent cancels all children. Cancelling a child never affects the parent.
- Return `ctx.Err()` when you stop because of the context. It is `context.Canceled` or `context.DeadlineExceeded`; callers test it with `errors.Is`. When adding context to that error, wrap with `%w`, because callers do inspect it.
- At the top of a request or job, treat `context.Canceled` as "the caller went away", not as a failure: do not log it at error level, do not count it as a server error, do not retry.
- An operation that failed with a context error left its work in an unknown state. Do not continue with partial results.

A wait that respects cancellation (use it instead of `time.Sleep` wherever a context exists):

```go
func sleep(ctx context.Context, d time.Duration) error {
	t := time.NewTimer(d)
	defer t.Stop()
	select {
	case <-ctx.Done():
		return ctx.Err()
	case <-t.C:
		return nil
	}
}
```

`context.AfterFunc` runs `f` in its own goroutine once `ctx` is done. Use it to unblock an API that takes no context:

```go
stop := context.AfterFunc(ctx, func() {
	conn.SetDeadline(time.Now()) // makes the blocked Read return
})
defer stop()
```

`stop()` reports true if it prevented `f` from running. It does not wait for an `f` that has already started.

`context.WithCancelCause` gives a `cancel(err)` function. `ctx.Err()` still returns `context.Canceled`; `context.Cause(ctx)` returns `err`. Use it when several conditions can cancel the same context and the caller must tell them apart.

## Timeouts and deadlines

- Every call that leaves the process (HTTP, RPC, database, queue, DNS) needs a deadline from somewhere: the caller's context or a `WithTimeout` at the call site. A call with no deadline can hold a goroutine and a connection forever.
- A child deadline can only shorten the parent's. `WithTimeout(parent, 10*time.Second)` under a parent that expires in 2 seconds still expires in 2 seconds. To get more time than the request has, detach with `WithoutCancel`.
- Set the overall budget at the edge (per request, per job) and tighter timeouts per downstream call. Do not put an arbitrary `WithTimeout` in every layer.
- Libraries accept a context and do not impose timeouts of their own. If a library needs a default, make it an option.
- Before a costly step, `ctx.Deadline()` tells you whether enough time is left. Fail early instead of starting work that cannot finish.
- `WithTimeout` inside a loop: do not `defer cancel()` in the loop body, because the deferred calls pile up until the function returns. Move the body into a function, or call `cancel()` at the end of each iteration.

```go
for _, id := range ids {
	if err := func() error {
		ctx, cancel := context.WithTimeout(ctx, 2*time.Second)
		defer cancel()
		return fetch(ctx, id)
	}(); err != nil {
		return fmt.Errorf("fetch %s: %w", id, err)
	}
}
```

## Work that outlives the request

The request context is cancelled when the handler returns, so a goroutine that keeps using it is cancelled almost at once. `context.Background()` survives but drops the values (trace ID, request ID). `context.WithoutCancel(ctx)` keeps the values and removes both the cancellation and the deadline.

```go
func (h *Handler) audit(ctx context.Context, e Event) {
	ctx = context.WithoutCancel(ctx)
	h.bg.Go(func() { // h.bg is a sync.WaitGroup that shutdown waits on
		ctx, cancel := context.WithTimeout(ctx, 5*time.Second)
		defer cancel()
		if err := h.auditLog.Write(ctx, e); err != nil {
			h.log.ErrorContext(ctx, "audit write failed", "err", err)
		}
	})
}
```

- A detached context has no deadline. Always add one.
- Nothing waits for a detached goroutine unless you arrange it. Track it (`WaitGroup`, or a bounded queue with a worker) so that shutdown can drain it, and bound how many can exist at once.
- Copy what the goroutine needs out of the request before the handler returns. `*http.Request`, its body and the `ResponseWriter` are not valid after that.
- Use this for work that must finish and is small (audit record, cache refill, metric flush). Work that must survive a process restart belongs in a durable queue.

## Values

| Data                                                       | In context?                                                                                                                |
| ---------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------- |
| Trace, span, request and correlation IDs                   | Yes                                                                                                                        |
| Authenticated principal or tenant, set by middleware       | Yes                                                                                                                        |
| Arguments the function needs to do its job (IDs, payloads) | No. Parameters                                                                                                             |
| Database handle, clients, other dependencies               | No. Struct fields set by the constructor                                                                                   |
| Configuration, feature flags                               | No. Explicit parameters or fields                                                                                          |
| Logger                                                     | No by default: pass it explicitly, and let the `slog` handler read IDs from the context given to `InfoContext` and friends |

Keys are an unexported type, so no other package can collide with them or read the value except through your accessors:

```go
type principalKey struct{}

// WithPrincipal returns a copy of ctx that carries p.
func WithPrincipal(ctx context.Context, p Principal) context.Context {
	return context.WithValue(ctx, principalKey{}, p)
}

// PrincipalFrom returns the principal stored in ctx, if any.
func PrincipalFrom(ctx context.Context) (Principal, bool) {
	p, ok := ctx.Value(principalKey{}).(Principal)
	return p, ok
}
```

- Never use a `string` or other built-in type as a key (staticcheck SA1029).
- Export the accessor pair, not the key. Return `(T, bool)` so that a missing value is visible; do not panic on absence.
- A function that cannot work without a value should take it as a parameter. A value read from the context is invisible in the signature and unchecked by the compiler.
- Stored values must be immutable or safe for concurrent use; many goroutines share them.
- `Value` walks the chain of parent contexts. Do not call `WithValue` in a loop or build deep chains; store one struct with several fields instead.

## HTTP servers

- Use `r.Context()` in handlers. The server cancels it when the client connection closes, when an HTTP/2 request is cancelled, and when `ServeHTTP` returns.
- Middleware adds values with `next.ServeHTTP(w, r.WithContext(ctx))`.
- Bound handler time with `context.WithTimeout(r.Context(), d)` in the handler or in middleware, or with `http.TimeoutHandler`. `http.Server` timeouts (`ReadHeaderTimeout`, `ReadTimeout`, `WriteTimeout`, `IdleTimeout`) limit connection I/O and are still required, but they are not a handler deadline: set both.
- When a call fails and `r.Context().Err() != nil`, the client is gone: return without writing a response and without logging an error.
- Treat IDs taken from request headers as untrusted input. Bound the length and the character set before storing or logging them.
- `srv.Shutdown(ctx)` stops accepting and waits for running handlers, up to the deadline of its own context. It does not cancel the contexts of in-flight requests. To make handlers see process shutdown, set `http.Server.BaseContext` to return a context that you cancel when the drain period ends.

## Outbound calls

- HTTP: build requests with `http.NewRequestWithContext`. `http.Get`, `http.Post` and `http.NewRequest` ignore the caller's context.
- The request context also governs reading the response body. Do not `defer cancel()` in a function that returns `resp.Body` to its caller: the body read then fails with `context canceled`. Read the body before returning, or return `cancel` together with the body.
- `http.Client.Timeout` is a ceiling for the whole exchange, body read included. Keep it as a safety net on the shared client and use the context for per-call limits.
- `database/sql`: always the `Context` variants (`QueryContext`, `QueryRowContext`, `ExecContext`, `PrepareContext`, `PingContext`, `BeginTx`). When the context passed to `BeginTx` is cancelled, the transaction is rolled back; a later `Commit` returns an error.
- gRPC carries the deadline and the cancellation to the server automatically. Values do not cross the wire; send them as metadata.
- Retries: check `ctx.Err()` before each attempt and wait between attempts with a context-aware sleep. Never retry after the context is done.
- Locks and pools: a call that can wait for a resource takes `ctx` and gives up on `ctx.Done()`.

## Trace propagation

Values in a context do not cross the process boundary by themselves. Something must write them to the outgoing request and read them from the incoming one.

- Project uses OpenTelemetry: do not hand-roll headers. The SDK keeps the span in the context; `otelhttp` and `otelgrpc` instrumentation inject and extract the W3C `traceparent` header. For a transport with no instrumentation (queue message, custom protocol), call the propagator yourself:

```go
otel.GetTextMapPropagator().Inject(ctx, propagation.HeaderCarrier(req.Header))

ctx = otel.GetTextMapPropagator().Extract(r.Context(), propagation.HeaderCarrier(r.Header))
```

- No tracing library: one request-ID middleware is enough. Read the incoming header (or generate an ID), store it with an unexported key, set it on outgoing requests in one shared client wrapper or `http.RoundTripper`, and add it to log records in the `slog` handler. Do not add OpenTelemetry for this alone.
- Either way, propagation works only if every layer passes the same `ctx`. A `context.Background()` in the chain starts a new, unconnected trace.
- Asynchronous hops (queues, scheduled jobs): put the trace headers in the message, extract them in the consumer, and start the consumer's context from `context.Background()` plus the extracted values, never from the producer's request context.

## Review checklist

| Finding                                                                                         | Fix                                             |
| ----------------------------------------------------------------------------------------------- | ----------------------------------------------- |
| `context.Background()` or `context.TODO()` below the entry point                                | Pass the caller's `ctx`                         |
| Context in a struct field or option struct                                                      | First parameter of each method                  |
| `ctx, _ := context.WithTimeout(...)`, or `cancel` not called on some path (`go vet` lostcancel) | `defer cancel()` right after creation           |
| `defer cancel()` inside a loop body                                                             | Function per iteration                          |
| nil passed as a context (staticcheck SA1012)                                                    | `context.TODO()` or a real context              |
| `string` key in `WithValue` (staticcheck SA1029)                                                | Unexported key type with accessors              |
| Dependency or argument fetched with `ctx.Value`                                                 | Field or parameter                              |
| `http.NewRequest`, `http.Get`, `db.Query`, `db.Exec` inside a function that has `ctx`           | Context variants                                |
| `go f(r.Context())` in a handler for work that must finish                                      | `WithoutCancel`, own timeout, tracked goroutine |
| `time.Sleep` in code that has a context                                                         | Timer in a `select` with `ctx.Done()`           |
| Long loop that never checks the context                                                         | `ctx.Err()` check per iteration                 |
| `err == context.Canceled`                                                                       | `errors.Is(err, context.Canceled)`              |
| Client disconnect logged as a server error                                                      | Check `ctx.Err()` first and return quietly      |
| External call with no deadline anywhere up the chain                                            | `WithTimeout` at the edge or the call site      |

## Related

- `references/concurrency.md`: goroutine lifecycle, `select` with `ctx.Done()`, `errgroup.WithContext`.
- `references/design-patterns.md`: graceful shutdown with `signal.NotifyContext`, retries and limits.
- `references/observability.md`: OpenTelemetry setup, `slog` handlers that read the context.
- `references/database.md`: transactions and context-aware queries.
- `references/grpc.md`: deadlines and metadata across RPC boundaries.
- `references/errors.md`: wrapping and inspecting errors, including context errors.
