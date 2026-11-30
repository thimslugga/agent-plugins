# samber/oops structured errors

Use this file only when the project already imports `github.com/samber/oops` or the user asks for it. The house default is stdlib errors (`errors.New`, `fmt.Errorf`, `errors.Is`, `errors.As`, `errors.Join`) as described in `references/errors.md`, with request context added as `slog` attributes where the error is logged. Do not introduce oops into a project that does not use it. This file covers the builder API, wrapping rules, public messages, panic recovery and logger integration.

## Contents

- [What oops adds and what it costs](#what-oops-adds-and-what-it-costs)
- [Builder chain](#builder-chain)
- [Builder methods](#builder-methods)
- [Wrapping rules](#wrapping-rules)
- [Messages and attributes](#messages-and-attributes)
- [Reusable and context-carried builders](#reusable-and-context-carried-builders)
- [Public messages at the boundary](#public-messages-at-the-boundary)
- [Reading an oops error](#reading-an-oops-error)
- [Logging](#logging)
- [Panics and assertions](#panics-and-assertions)
- [Configuration](#configuration)
- [Review checklist](#review-checklist)
- [Related](#related)
- [Sources](#sources)

## What oops adds and what it costs

| Stdlib approach                                       | With oops                                                    |
| ----------------------------------------------------- | ------------------------------------------------------------ |
| Context is added as `slog` attributes at the log site | Attributes travel inside the error from where it was created |
| No stack trace                                        | Stack trace captured at each `Errorf`, `Wrap`, `Wrapf`       |
| Error types or sentinels carry codes                  | `.Code(...)` on any error                                    |
| A separate mapping produces user-facing text          | `.Public(...)` and `oops.GetPublic(err, fallback)`           |

Costs to weigh:

- Every terminal call captures a stack trace and allocates. Keep oops out of hot loops and out of errors used for expected control flow; return a plain sentinel there.
- `Wrap` and `Wrapf` always expose the wrapped error through `Unwrap`, like `%w`. There is no annotation-only form, so every wrapped error becomes inspectable by callers. Where the house rule calls for `%v` (hiding an implementation detail), do not wrap with oops; create a new error with `Errorf` and attach the cause's text as an attribute.
- Attributes, request dumps and user data inside errors end up in logs. The rules on secrets and personal data apply to `.With`, `.User`, `.Request` and `.Response`.
- An exported package of a reusable library should return stdlib errors, so callers do not inherit the dependency's behaviour.

## Builder chain

Builder methods return an `oops.OopsErrorBuilder` value; a terminal method returns a plain `error`.

```go
return oops.
	In("order-repository").
	Tags("database", "postgres").
	Code("order_insert_failed").
	With("order_id", id).
	Wrapf(err, "insert order")
```

| Terminal method                                  | Result                                     |
| ------------------------------------------------ | ------------------------------------------ |
| `.New(msg)`, `.Errorf(format, args...)`          | New error                                  |
| `.Wrap(err)`, `.Wrapf(err, format, args...)`     | Wraps `err`; returns nil when `err` is nil |
| `.Join(errs...)`                                 | Combines several errors                    |
| `.Recover(fn)`, `.Recoverf(fn, format, args...)` | Runs `fn`, turns a panic into an error     |

Each builder method also exists as a package function that starts a chain (`oops.In`, `oops.With`, `oops.Code`, ...), and the terminal ones as `oops.Errorf`, `oops.Wrap`, `oops.Wrapf`, `oops.Join`, `oops.Recover`.

## Builder methods

| Method                                                | Purpose                                                           |
| ----------------------------------------------------- | ----------------------------------------------------------------- |
| `.With("key", value, ...)`                            | Key-value attributes; a `func() any` value is evaluated lazily    |
| `.WithContext(ctx, keys...)`                          | Copies the values stored under those context keys into attributes |
| `.In("domain")`                                       | Feature, service or layer the error belongs to                    |
| `.Tags("auth", "sql")`                                | Categories; test with `HasTag`                                    |
| `.Code("iam_missing_permission")`                     | Machine-readable identifier                                       |
| `.Public("Could not fetch user.")`                    | Message that is safe to show to the end user                      |
| `.Hint("...")`                                        | Debugging hint or runbook link for developers                     |
| `.Owner("team-payments")`                             | Responsible team                                                  |
| `.User(id, "k", v, ...)`                              | User ID plus attributes                                           |
| `.Tenant(id, "k", v, ...)`                            | Tenant ID plus attributes                                         |
| `.Trace(id)`, `.Span(id)`                             | Correlation IDs; a ULID is generated when unset                   |
| `.Time(t)`                                            | Overrides the error timestamp                                     |
| `.Since(t)`, `.Duration(d)`                           | Records how long the failed operation ran                         |
| `.Request(req, withBody)`, `.Response(res, withBody)` | Attaches the HTTP request or response                             |

- On the builder, `.User` and `.Tenant` take variadic key-value pairs. The package-level `oops.User(id, data)` and `oops.Tenant(id, data)` take a `map[string]any` instead. Start chains with `oops.In(...)` or `oops.With(...)` to avoid the mismatch.
- Pass `false` for `withBody` unless the body is known to be free of secrets and small.
- Pass the real trace ID to `.Trace` (from the OpenTelemetry span context) so errors join the rest of the telemetry; the generated ULID correlates nothing.

## Wrapping rules

- Call `Wrap` or `Wrapf` directly on the result when the function ends with the call; a nil error stays nil.
- Add oops context about once per package or layer boundary, not at every call. Each layer adds what only it knows: the repository adds the query, the service adds the operation, the handler adds the request and user.
- The outer layers' attributes are merged with the inner ones when the error is read, so do not repeat attributes already set deeper.
- `errors.Is` and `errors.As` see through oops wrappers. Keep package-level `ErrXxx` sentinels and `XxxError` types as the things callers match on; oops carries the diagnostics around them.
- Declare sentinels with `errors.New`, never with `oops.New` or `oops.Errorf`. `OopsError.Is` reports true for any target that is itself an `OopsError`, so `errors.Is(err, oopsSentinel)` matches every oops error.
- The log-once rule is unchanged: return the oops error, and log it at the boundary that handles it.

```go
// Good: nil passes through, no branch needed.
func (r *Repo) Delete(ctx context.Context, id string) error {
	_, err := r.db.ExecContext(ctx, deleteOrder, id)
	return oops.In("order-repository").With("order_id", id).Wrapf(err, "delete order")
}
```

```go
// Good: a sentinel stays matchable through the wrapper.
if errors.Is(err, sql.ErrNoRows) {
	return nil, oops.In("order-repository").With("order_id", id).Wrap(ErrOrderNotFound)
}
```

## Messages and attributes

Messages are constant strings; variable data goes in `.With`. Error trackers and log platforms group by message, and an interpolated message creates one group per value. This is the main reason to use the library, so apply it even though `Errorf` and `Wrapf` accept format verbs.

```go
// Bad: one group per user and tenant.
return oops.Errorf("failed to process user %s in tenant %s", userID, tenantID)

// Good
return oops.With("user_id", userID, "tenant_id", tenantID).Errorf("process user")
```

Messages follow the house style: lowercase, no trailing punctuation, no "failed to" chains.

## Reusable and context-carried builders

A builder is an immutable value; each method returns a copy. Build the shared part once per function, or once per request in middleware.

```go
func (s *Service) CreateOrder(ctx context.Context, req CreateOrderRequest) error {
	fail := oops.In("order-service").Tenant(req.TenantID).User(req.UserID)

	product, err := s.catalog.Product(ctx, req.ProductID)
	if err != nil {
		return fail.With("product_id", req.ProductID).Wrapf(err, "look up product")
	}
	if product.Stock < req.Quantity {
		return fail.
			Code("insufficient_stock").
			Public("Not enough items in stock.").
			With("requested", req.Quantity, "available", product.Stock).
			Wrap(ErrInsufficientStock)
	}
	return nil
}
```

```go
// Middleware: store a request-scoped builder.
b := oops.In("http").Request(r, false).Trace(traceID)
next.ServeHTTP(w, r.WithContext(oops.WithBuilder(r.Context(), b)))

// Anywhere below:
return oops.FromContext(ctx).Tags("orders").Wrapf(err, "load order")
```

`oops.FromContext` returns an empty builder when none was stored, so it is always safe to call.

## Public messages at the boundary

Never send `err.Error()` to a client. Set `.Public(...)` where the user-facing meaning is known, and read it at the edge with a generic fallback.

```go
if err != nil {
	logger.ErrorContext(ctx, "create order failed", slog.Any("error", err))
	http.Error(w, oops.GetPublic(err, "Internal server error"), statusFor(err))
	return
}
```

Derive the HTTP status from sentinels or error types with `errors.Is` and `errors.As`, not from the public text.

## Reading an oops error

Use `oops.AsOops(err)`, which applies `errors.As`. A direct type assertion `err.(oops.OopsError)` fails as soon as anything else wraps the error.

```go
if oe, ok := oops.AsOops(err); ok && oe.HasTag("retryable") {
	metrics.RetryableErrors.WithLabelValues(oe.Domain()).Inc()
}
```

| Accessor                                      | Returns                                        |
| --------------------------------------------- | ---------------------------------------------- |
| `Code()`, `Domain()`, `Tags()`, `HasTag(tag)` | Classification                                 |
| `Context()`                                   | Merged attributes                              |
| `User()`, `Tenant()`                          | ID and attribute map                           |
| `Trace()`, `Span()`, `Time()`, `Duration()`   | Correlation and timing                         |
| `Public()`, `Hint()`, `Owner()`               | Messages and ownership                         |
| `Request()`, `Response()`                     | Attached HTTP values                           |
| `Stacktrace()`, `StackFrames()`, `Sources()`  | Stack as text, as frames, and source fragments |
| `ToMap()`                                     | Everything as `map[string]any`                 |

Output forms: `err.Error()` and `%s` print the message chain (`message: cause`), `%+v` prints the verbose form with attributes and stack trace, and `json.Marshal(err)` gives the structured form.

## Logging

`oops.OopsError` implements `slog.LogValuer`. Pass the error as an attribute and the handler expands it into a group with message, code, domain, tags, attributes, trace and stack trace.

```go
logger.ErrorContext(ctx, "create order failed", slog.Any("error", err))
```

- Keep the log message a constant and separate from `err.Error()`; do not write `slog.Error(err.Error(), ...)`.
- The expansion happens only when the `error` value itself is an `OopsError`. If stdlib code wrapped it afterwards with `fmt.Errorf`, extract it first with `oops.AsOops` and log that value.
- The expanded group contains the stack trace and every attribute. Check that nothing sensitive was attached before shipping these records to a third party.
- With OpenTelemetry, `span.RecordError(err)` accepts an oops error like any other; add `oe.Code()` as a span attribute when it helps filtering.

## Panics and assertions

`Recover` runs a function and converts a panic into an oops error with the builder's context. Use it at goroutine and job boundaries where a panic must not take the process down.

```go
func (w *Worker) run(ctx context.Context, job Job) error {
	return oops.
		In("worker").
		Code("panic_recovered").
		With("job_id", job.ID).
		Recover(func() {
			w.process(ctx, job)
		})
}
```

- The callback returns nothing. Capture a normal error result in a variable declared outside the closure and check both.
- A recovered panic is a bug report: log it at Error and count it in a metric.
- `oops.Assert(cond)` and `oops.Assertf(cond, format, args...)` panic when the condition is false. Use them only inside a `Recover` callback and only for states that indicate a programming error. Validate input with ordinary returned errors.

## Configuration

Package-level variables, set once in `main` before any error is created:

| Variable                     | Default    | Effect                                                                     |
| ---------------------------- | ---------- | -------------------------------------------------------------------------- |
| `oops.StackTraceMaxDepth`    | `10`       | Frames kept per stack trace                                                |
| `oops.SourceFragmentsHidden` | `true`     | Set to `false` to include source lines around each frame; development only |
| `oops.Local`                 | `time.UTC` | Location used when formatting the error time                               |

## Review checklist

- oops is used because the project already depends on it, not introduced on the side.
- Messages are constant; identifiers and values are in `.With`.
- No secrets, tokens, bodies or personal data in attributes, `.User` data or `.Request`.
- Errors are read with `oops.AsOops`, never with a direct type assertion.
- Clients receive `oops.GetPublic(err, fallback)`, never `err.Error()`.
- Sentinels and error types are still the matching surface (`errors.Is`, `errors.As`); codes are for dashboards and logs.
- Context is added once per layer, and the error is logged once at the boundary.
- Hot paths and expected-condition errors use plain stdlib errors.

## Related

`references/errors.md`, `references/observability.md`, `references/samber-slog.md`, `references/security.md`.

## Sources

- <https://github.com/samber/oops>
- <https://pkg.go.dev/github.com/samber/oops>
