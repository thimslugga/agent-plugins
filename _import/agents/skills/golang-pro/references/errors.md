# Errors

How to create, wrap, inspect, combine and handle errors, and when panic is allowed. Read it when a change adds or alters an error path, defines a sentinel or error type, or when reviewing error handling.

## Contents

- [Core rules](#core-rules)
- [Choosing an error form](#choosing-an-error-form)
- [Wrapping: `%w` or `%v`](#wrapping-w-or-v)
- [Inspecting errors](#inspecting-errors)
- [Custom error types](#custom-error-types)
- [Combining errors](#combining-errors)
- [Handle each error once](#handle-each-error-once)
- [Panic and recover](#panic-and-recover)
- [Error messages](#error-messages)
- [The error contract](#the-error-contract)
- [Lint enforcement](#lint-enforcement)
- [Review checklist](#review-checklist)
- [Related](#related)

## Core rules

- Errors are values. Return `error` as the last result; do not panic for normal error handling.
- Check every returned error before using the other results. Never discard one silently: no `_ =`, no unchecked call. A deliberate ignore needs `//nolint:errcheck // <reason>`.
- Never `return nil, nil`. A nil error comes with a valid, usable value. Report "nothing found" with a sentinel (`ErrNotFound`) or a `(T, bool)` result.
- Return the untyped `nil` for "no error", never a nil pointer of a concrete error type (it is a non-nil `error`; see `references/safety.md`).
- Handle an error once: log it or return it, not both.
- Wrap with `%w` only when callers are meant to inspect the cause; otherwise annotate with `%v`.
- Compare with `errors.Is` and `errors.As`, never `==` on a chain that may be wrapped, never a type assertion on a chain, never string matching.
- Sentinels are package-level `ErrXxx` variables; error types end in `Error`.
- Error strings are lowercase with no trailing punctuation.

## Choosing an error form

| Situation                                                 | Form                                                                                                                    |
| --------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- |
| Caller must match one condition                           | Sentinel: `var ErrNotFound = errors.New("not found")`                                                                   |
| Caller must read data from the error                      | Error type: `type ValidationError struct{ Field, Reason string }`                                                       |
| Nobody matches on it, context only                        | `fmt.Errorf("load config: %v", err)`                                                                                    |
| Caller must match your condition, and you hide the cause  | `fmt.Errorf("%w: %v", ErrUnavailable, err)`                                                                             |
| Several independent failures                              | `errors.Join(errs...)`                                                                                                  |
| Stack traces or structured attributes on the error itself | A library such as samber/oops, only when the project already uses it or the user asks (see `references/samber-oops.md`) |

- Declare sentinels once at package level. Do not create a fresh `errors.New` at each return site: two values with the same text are not equal.
- Do not return the bare sentinel when the documented contract says "wraps X". Always wrap it, so callers must use `errors.Is` and cannot come to depend on `==`.

## Wrapping: `%w` or `%v`

`%w` makes the wrapped error part of your API: callers can match it, so you cannot change or remove it later without breaking them. Decide per return site.

| Use       | When                                                                                                                                                                      |
| --------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `%w`      | The caller is meant to inspect the cause with `errors.Is`/`errors.As`, and you accept it as a documented part of the contract                                             |
| `%v`      | The context is for a human reader only, or the cause is an implementation detail (driver, SDK or transport error)                                                         |
| Translate | At a system boundary (RPC, IPC, storage, public HTTP API): map to the canonical error space of that boundary (status codes, your own sentinels) and do not leak internals |

- Put `%w` last, so the chain prints outermost first: `fmt.Errorf("open config: %w", err)`.
- Add context the callee does not have (what you were doing, which item). Do not repeat what the callee already says: `os.Open` errors already contain the path.
- Keep the prefix short and without "failed to" or "error": a chain reads `create order: charge card: connect gateway: connection refused`.
- If there is no context to add, return `err` unchanged.
- `fmt.Errorf` accepts several `%w` verbs (Go 1.20+); `errors.Is` then matches any of them.

Hiding an internal cause while still exposing a matchable condition:

```go
var ErrUnavailable = errors.New("store unavailable")

func (s *Store) Item(ctx context.Context, id string) (Item, error) {
	it, err := s.db.fetch(ctx, id)
	if errors.Is(err, sql.ErrNoRows) {
		return Item{}, fmt.Errorf("item %q: %w", id, ErrNotFound)
	}
	if err != nil {
		// Callers match ErrUnavailable; the driver error is text only.
		return Item{}, fmt.Errorf("%w: item %q: %v", ErrUnavailable, id, err)
	}
	return it, nil
}
```

## Inspecting errors

```go
if errors.Is(err, fs.ErrNotExist) { // not: err == fs.ErrNotExist
	return defaults(), nil
}

var pe *fs.PathError
if errors.As(err, &pe) { // not: err.(*fs.PathError)
	return fmt.Errorf("bad path %q: %w", pe.Path, err)
}
```

- Go 1.26+: `pe, ok := errors.AsType[*fs.PathError](err)` replaces the `var` plus `errors.As` pair when the target type implements `error`. Keep `errors.As` for non-error interface targets and for modules whose `go` directive is older.
- The `errors.As` target must be a non-nil pointer to a type that implements `error` or to an interface type; anything else panics. `go vet` reports the common cases.
- The target type must match how the error is returned. If `Error` has a pointer receiver and the code returns `&ValidationError{}`, the target is `*ValidationError`; a `ValidationError` target never matches.
- `errors.Is` compares with `==`. Pointer errors match by identity, comparable value errors by value. An error type that needs another notion of equality implements `Is(target error) bool`.
- A `switch err { case ErrX: }` or `switch err.(type)` on an error has the same defect as `==` and a type assertion: it misses wrapped errors.

## Custom error types

```go
type QueryError struct {
	Query string
	Err   error
}

func (e *QueryError) Error() string { return fmt.Sprintf("query %q: %v", e.Query, e.Err) }

// Unwrap exposes the cause to errors.Is and errors.As.
func (e *QueryError) Unwrap() error { return e.Err }
```

- Implement `Unwrap() error` on every error type that carries a cause, unless you hide the cause on purpose.
- Use one receiver kind for the type and return it the same way everywhere (pointer is the usual choice).
- Functions return the `error` interface, not `*QueryError`: a concrete pointer result that is nil becomes a non-nil `error` as soon as a caller assigns it.

## Combining errors

- `errors.Join(errs...)` (Go 1.20+) keeps every error; it returns nil when all arguments are nil, so `return errors.Join(errs...)` needs no length check. `errors.Is` and `errors.As` look into every joined error. Its text puts one error per line.
- Use it when all failures matter: validating several fields, closing several resources, cleanup after a failure.
- Use `errgroup` (`golang.org/x/sync/errgroup`) for fan-out where only the first error matters (see `references/concurrency.md`).

A deferred close whose error matters (files opened for writing, transactions):

```go
func writeFile(name string, data []byte) (err error) {
	f, err := os.Create(name)
	if err != nil {
		return err // already says "open <name>: ..."
	}
	defer func() { err = errors.Join(err, f.Close()) }()

	_, err = f.Write(data)
	return err
}
```

## Handle each error once

Handling means one of: return it (with or without context), log it and continue, retry, or fall back to a default. Do exactly one.

```go
// Bad: every layer that does this adds one more copy of the same failure to the logs.
if err := chargeCard(ctx, id); err != nil {
	slog.ErrorContext(ctx, "charge card", "error", err)
	return fmt.Errorf("charge card: %w", err)
}

// Good: return it; the top of the call stack logs it once.
if err := chargeCard(ctx, id); err != nil {
	return fmt.Errorf("charge card: %w", err)
}
```

- Log at the top of the stack: `main`, the HTTP or RPC handler, the worker loop. Everything below returns.
- A function that logs an error and continues (best-effort cleanup, a metrics push) does not also return it.
- At a user-facing boundary, send a stable, safe message or status and log the technical chain. Never send driver errors, SQL text, paths or stack traces to the client.
- Keep the log message constant and put variable data (IDs, paths, counts) in structured attributes, so log aggregation can group the events: `slog.Error("csv parse failed", "error", err, "path", p, "line", n)`.

## Panic and recover

- Panic only for the truly unrecoverable or the provably impossible: a broken invariant, a programmer error. Never for expected failures such as I/O errors, bad input or a missing record.
- Library code must not leak panics to callers. If a package uses panic internally (a deep recursive parser), convert it to an error at the package boundary and re-panic anything that is not its own (the `regexp.Compile` pattern):

```go
type parseError struct{ err error }

func Parse(src string) (t *Tree, err error) {
	defer func() {
		if r := recover(); r != nil {
			pe, ok := r.(parseError)
			if !ok {
				panic(r) // not ours: a real bug, keep crashing
			}
			err = pe.err
		}
	}()
	return parse(src), nil
}
```

- `MustX` helpers (`MustParse`, `template.Must`, `regexp.MustCompile`) may panic, but only for package-initialisation-time setup with constant inputs. Never call them on runtime input.
- In tests, use the `t.Fatal` family, not panic.
- In `main`, end the program on a fatal startup error with `log.Fatal` (or the `Exit` function of the logging package in use). It calls `os.Exit`, so deferred functions do not run: keep it in `main`, before or outside any work that relies on `defer`. The usual shape is `func main() { if err := run(); err != nil { log.Fatal(err) } }`.
- `recover` works only in a deferred function of the panicking goroutine. A panic in a goroutine you start ends the whole process unless that goroutine recovers. Recover at goroutine boundaries you own (worker loops, per-request goroutines), log the value with `debug.Stack()`, and turn it into an error or a 500 response. `net/http` already recovers panics in handlers; goroutines started by a handler are not covered.
- Do not use recover to continue after a broken invariant as if nothing happened: fail the unit of work.

## Error messages

- Lowercase, no trailing punctuation, no newline: the string usually ends up in the middle of a longer chain. Proper nouns, initialisms and exported identifiers keep their capitals.
- State what failed, not what to do about it.
- No package or type prefix that the wrapping layers will add anyway (`"UserService: failed to fetch user"` becomes `"fetch user"`).
- Quote untrusted or possibly empty values with `%q`.
- Do not put secrets or personal data in error text; errors end up in logs.
- Values in error text are fine for CLI output and debugging. For errors that reach log aggregation, prefer a constant message plus attributes at the log site (see [Handle each error once](#handle-each-error-once)).

## The error contract

Document, in the doc comment of each exported function that returns specific errors:

- which sentinels and error types it returns or wraps (`It returns an error wrapping ErrNotFound if ...`);
- whether an error type is returned as a pointer or a value, because that decides what `errors.Is` and `errors.As` match;
- package-wide conventions once, in the package doc comment.

Anything exposed with `%w` or returned as a typed error is API. Anything else is free to change.

## Lint enforcement

The curated config enables these; fix the code, do not disable them.

| Linter      | Reports                                                                                                     |
| ----------- | ----------------------------------------------------------------------------------------------------------- |
| `errcheck`  | Unchecked errors, `_ =` on an error result, unchecked type assertions                                       |
| `errorlint` | `==`/`switch` on errors and type assertions on errors (the `fmt.Errorf` verb check is off: `errorf: false`) |
| `errname`   | Sentinels not named `ErrXxx`, error types not named `XxxError`                                              |
| `nilerr`    | `err != nil` checked, then `nil` returned                                                                   |
| `nilnil`    | `return nil, nil`                                                                                           |

- `%v` for annotation is lint-clean and needs no directive. `err113` is off because it demands `%w` everywhere. No linter checks the choice between `%w` and `%v`, so review each `%w` as an API decision.
- No linter requires a package-level sentinel for a fixed message either. `errors.New("empty name")` inside a function passes; move it to a package-level `ErrXxx` in review.
- `errcheck` reports unchecked `Close`, `Flush` and `os.Remove`; the config does not use the `std-error-handling` preset that would hide them. Deferred `Close` on a read-only resource is the common justified ignore: `defer f.Close() //nolint:errcheck // read-only file`. Check `Close` on anything you wrote to.

## Review checklist

- Every error result checked; no `_` discard without a justified `//nolint:errcheck`.
- No `return nil, nil`; no typed nil returned as `error`.
- Each `%w` is a deliberate API decision; boundaries translate instead of leaking.
- `errors.Is`/`errors.As` everywhere; no `==`, type assertion or `strings.Contains(err.Error(), ...)`.
- No log-and-return pairs.
- No panic on an expected failure; no `MustX` on runtime input; goroutines the code starts cannot crash the process with an unrecovered panic.
- Error strings lowercase, unpunctuated, without redundant prefixes or secrets.
- Exported functions document the sentinels and types they return.

## Related

- `references/naming.md`: names of sentinels and error types.
- `references/safety.md`: the typed-nil interface trap, nil checks.
- `references/observability.md`: `slog` setup, levels, request logging.
- `references/samber-oops.md`: errors with stack traces and attributes, for projects that use samber/oops.
- `references/concurrency.md`: `errgroup`, errors from goroutines.
- `references/testing.md`: asserting on errors in tests.
