# samber/mo

Use `github.com/samber/mo` only when the project already imports it or the user asks for it; otherwise use plain Go: `(T, error)`, `(T, bool)`, pointers and small sum-like interfaces. This file covers the `mo` types, where they fit Go and where they fight it, converting at boundaries, and pipelines.

## Contents

- [Where mo fits and where it fights Go](#where-mo-fits-and-where-it-fights-go)
- [Types](#types)
- [Option](#option)
- [Result](#result)
- [Either](#either)
- [Converting to and from idiomatic Go](#converting-to-and-from-idiomatic-go)
- [Type-changing transforms and pipelines](#type-changing-transforms-and-pipelines)
- [Do notation](#do-notation)
- [Future, IO, Task, State](#future-io-task-state)
- [Pitfalls](#pitfalls)
- [Related](#related)
- [Sources](#sources)

## Where mo fits and where it fights Go

House rules take precedence over the library's style:

- Exported functions return `(T, error)`. Do not return `mo.Result[T]` from a public API unless the project already does so consistently. `Result` hides the error from `errcheck`, from `if err != nil` readers and from callers who do not use `mo`.
- Exported functions that look something up return `(T, bool)` or `(T, error)` with a sentinel. `mo.Option[T]` in a signature is acceptable only where the project already uses it.
- Never `return nil, nil`; `Option` is one way to avoid it, `(T, bool)` is the default way.
- Errors keep the house conventions inside `Result`: wrap with `%w` only to expose, sentinels named `ErrXxx`, checks with `errors.Is` and `errors.As` on the error taken out of the `Result`.

| Situation                                                     | Plain Go                                                                | `mo` (project already uses it)                                                  |
| ------------------------------------------------------------- | ----------------------------------------------------------------------- | ------------------------------------------------------------------------------- |
| Function can fail                                             | `(T, error)`                                                            | `Result[T]` only inside a pipeline; convert at the function boundary            |
| Lookup may find nothing                                       | `(T, bool)`                                                             | `Option[T]`                                                                     |
| Nullable JSON or SQL field where the zero value is also valid | `*T`, `sql.Null[T]` (Go 1.22+)                                          | `Option[T]` field: no nil dereference, implements the JSON and SQL interfaces   |
| Optional field where the zero value means "unset"             | Plain `T` with `omitzero`                                               | Do not wrap                                                                     |
| One of two valid shapes                                       | Small interface with two implementations, or a struct with a kind field | `Either[L, R]`                                                                  |
| Several fallible steps in sequence                            | `if err != nil { return ... }` after each                               | `mo.Do` or `result.PipeN`; only when each step needs no per-step error handling |
| Each step annotates, logs, retries or branches on the error   | Plain Go                                                                | Do not use `Result` chaining; the explicit form is clearer                      |
| Async value                                                   | Goroutine with a channel, `errgroup`, `sync.OnceValue`                  | Not `mo.Future`; it has no `context`                                            |
| Hot path                                                      | Plain Go                                                                | Avoid: closures and wrapper values add calls and can allocate                   |

`mo` has no third-party dependencies and its `go.mod` declares Go 1.18.

## Types

| Type                            | Represents                                                 | Constructors                                                               |
| ------------------------------- | ---------------------------------------------------------- | -------------------------------------------------------------------------- |
| `Option[T]`                     | Present or absent value                                    | `Some`, `None[T]`, `TupleToOption`, `EmptyableToOption`, `PointerToOption` |
| `Result[T]`                     | Value or `error`; equivalent to `Either[error, T]`         | `Ok`, `Err[T]`, `Errf[T]`, `TupleToResult`, `Try`, `Do`                    |
| `Either[L, R]`                  | One of two types, neither implying failure                 | `Left[L, R]`, `Right[L, R]`                                                |
| `Either3`, `Either4`, `Either5` | One of three to five types                                 | `NewEither3Arg1[T1, T2, T3]` ... `NewEither5Arg5`                          |
| `Future[T]`                     | Value computed in a goroutine                              | `NewFuture`                                                                |
| `IO[T]`, `IO1`..`IO5`           | Deferred synchronous function, cannot fail                 | `NewIO`, `NewIO1`..                                                        |
| `IOEither[T]`, `IOEither1`..`5` | Deferred synchronous function returning `Either[error, T]` | `NewIOEither`..                                                            |
| `Task[T]`, `Task1`..`5`         | Deferred function returning `*Future[T]`                   | `NewTask`, `NewTaskFromIO`..                                               |
| `TaskEither[T]`                 | `Task` with error-handling methods                         | `NewTaskEither`, `NewTaskEitherFromIO`                                     |
| `State[S, A]`                   | Function `S -> (A, S)`                                     | `NewState`, `ReturnState`                                                  |

In practice only `Option`, `Result` and `Either` are worth using in Go.

## Option

| Method                                                | Returns     | Notes                                            |
| ----------------------------------------------------- | ----------- | ------------------------------------------------ |
| `IsPresent()` / `IsSome()`, `IsAbsent()` / `IsNone()` | `bool`      |                                                  |
| `Get()`                                               | `(T, bool)` | The idiomatic exit                               |
| `OrElse(fallback)`, `OrEmpty()`                       | `T`         | `OrEmpty` gives the zero value                   |
| `MustGet()`                                           | `T`         | Panics when absent. Only inside `mo.Do` or tests |
| `ToPointer()`                                         | `*T`        | `nil` when absent                                |
| `Map(func(T) (T, bool))`                              | `Option[T]` | Returning `false` turns it into `None`           |
| `MapValue(func(T) T)`                                 | `Option[T]` | Cannot turn into `None`                          |
| `MapNone(func() (T, bool))`                           | `Option[T]` | Supplies a value when absent                     |
| `FlatMap(func(T) Option[T])`                          | `Option[T]` |                                                  |
| `Match(onValue, onNone)`                              | `Option[T]` | Both callbacks return `(T, bool)`                |
| `ForEach(func(T))`                                    |             | Runs only when present                           |
| `Equal(other)`, `Size()`, `IsZero()`                  |             | `IsZero` is true for `None`                      |

Serialisation:

- JSON: `Some(v)` marshals as `v`, `None` as `null`. On unmarshal, `null` becomes `None`; a missing key leaves the field as its zero value, which is also `None`. `Option` therefore cannot distinguish "key absent" from "key null".
- To omit a `None` field from output use `json:"name,omitzero"` (Go 1.24+). `omitempty` does not omit it.
- Also implements `encoding.TextMarshaler`, `encoding.BinaryMarshaler`, gob, `sql.Scanner` and `driver.Valuer`, so it works directly as a struct field for nullable columns: `row.Scan(&u.ID, &u.Phone)`.

```go
type User struct {
	ID       int64             `json:"id"`
	Nickname mo.Option[string] `json:"nickname,omitzero"`
}
```

`Option[T]` distinguishes absent from the zero value. If the empty string or `0` already means "not set" in the domain, use the plain type.

## Result

| Method                           | Returns            | Notes                                                                       |
| -------------------------------- | ------------------ | --------------------------------------------------------------------------- |
| `IsOk()`, `IsError()`            | `bool`             |                                                                             |
| `Get()`                          | `(T, error)`       | The idiomatic exit                                                          |
| `Error()`                        | `error`            | `nil` when ok. `Result` is not itself an `error`                            |
| `OrElse(fallback)`, `OrEmpty()`  | `T`                | Discards the error: see pitfalls                                            |
| `MustGet()`                      | `T`                | Panics with the contained error                                             |
| `Map(func(T) (T, error))`        | `Result[T]`        | Skipped when already an error; a returned error switches to the error state |
| `MapValue(func(T) T)`            | `Result[T]`        |                                                                             |
| `MapErr(func(error) (T, error))` | `Result[T]`        | Runs only on the error state: wrap it or recover from it                    |
| `FlatMap(func(T) Result[T])`     | `Result[T]`        |                                                                             |
| `Match(onSuccess, onError)`      | `Result[T]`        | Both return `(T, error)`                                                    |
| `ForEach(func(T))`               |                    | Runs only when ok                                                           |
| `ToEither()`                     | `Either[error, T]` | Error on the left                                                           |

JSON: `Ok(v)` marshals as `{"result": v}` and an error as `{"error": {"message": "..."}}`. Unmarshalling rebuilds the error from the message only, so its type and wrap chain are lost: `errors.Is` and `errors.As` no longer match after a round trip.

## Either

| Method                                                            | Returns                                               |
| ----------------------------------------------------------------- | ----------------------------------------------------- |
| `IsLeft()`, `IsRight()`                                           | `bool`                                                |
| `Left()`, `Right()`                                               | `(L, bool)`, `(R, bool)`                              |
| `MustLeft()`, `MustRight()`                                       | Value, or panic                                       |
| `LeftOrElse`, `RightOrElse`, `LeftOrEmpty`, `RightOrEmpty`        | Value or fallback                                     |
| `Unpack()`                                                        | `(L, R)`; the unused side is the zero value           |
| `Swap()`                                                          | `Either[R, L]`                                        |
| `MapLeft(func(L) Either[L, R])`, `MapRight(func(R) Either[L, R])` | `Either[L, R]`; the callback returns a whole `Either` |
| `Match(onLeft, onRight)`                                          | `Either[L, R]`; both callbacks return an `Either`     |
| `ForEach(leftCb, rightCb)`                                        |                                                       |

- Use `Result` when one side is an error; use `Either` when both sides are valid outcomes.
- `Left` and `Right` need both type arguments: `mo.Left[Cached, Fresh](c)`.
- `Either` has no JSON marshalling (binary and gob only).
- `Either3`..`Either5` follow the same shape with `IsArgN`, `ArgN()`, `MustArgN`, `ArgNOrElse`, `ArgNOrEmpty`, `MapArgN`, `Match`, `Unpack`. A named interface with one implementation per case is usually clearer and can be checked with an exhaustive type switch.

## Converting to and from idiomatic Go

Keep `mo` types inside the package and convert at the edges.

| From                                             | To                 | Use                                                                              |
| ------------------------------------------------ | ------------------ | -------------------------------------------------------------------------------- |
| `(T, error)`                                     | `Result[T]`        | `mo.TupleToResult(f())`, or `mo.Try(func() (T, error) { ... })`                  |
| `Result[T]`                                      | `(T, error)`       | `r.Get()`                                                                        |
| `(T, bool)` (map lookup, type assertion, `Find`) | `Option[T]`        | `mo.TupleToOption(v, ok)`                                                        |
| `Option[T]`                                      | `(T, bool)`        | `o.Get()`                                                                        |
| `*T`                                             | `Option[T]`        | `mo.PointerToOption(p)`                                                          |
| `Option[T]`                                      | `*T`               | `o.ToPointer()`                                                                  |
| Zero value means absent                          | `Option[T]`        | `mo.EmptyableToOption(v)`                                                        |
| `Option[T]`                                      | `(T, error)`       | `v, ok := o.Get()` then return a sentinel such as `ErrNotFound` when `!ok`       |
| `Result[T]`                                      | `Either[error, T]` | `r.ToEither()`                                                                   |
| `Option`, `Result` or `Either`                   | Any `R`            | `mo.Fold(x, onSuccess, onFailure)`; for `Option` the failure value is an `error` |

A public function that uses `Result` internally still presents the standard signature:

```go
func LoadConfig(path string) (Config, error) {
	return result.Pipe2(
		mo.TupleToResult(os.ReadFile(path)),
		result.FlatMap(parse),    // func([]byte) mo.Result[Config]
		result.FlatMap(validate), // func(Config) mo.Result[Config]
	).Get()
}
```

## Type-changing transforms and pipelines

Go methods cannot introduce type parameters, so the methods on `Option`, `Result` and `Either` keep the same `T`. To change the type, use the curried functions in the sub-packages, each of which returns `func(input) output`:

| Package                                              | Functions                                                                                                                                         |
| ---------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------- |
| `github.com/samber/mo/option`                        | `Map(func(I) O)`, `FlatMap(func(I) mo.Option[O])`, `Match(onValue func(I) (O, bool), onNone func() (O, bool))`, `FlatMatch`, `Pipe1`..`Pipe10`    |
| `github.com/samber/mo/result`                        | `Map(func(I) O)`, `FlatMap(func(I) mo.Result[O])`, `Match(onValue func(I) (O, error), onError func() (O, error))`, `FlatMatch`, `Pipe1`..`Pipe10` |
| `github.com/samber/mo/either`                        | `MapLeft`, `MapRight`, `FlatMapLeft`, `FlatMapRight`, `Match`, `Swap()`, `Pipe1`..`Pipe10`                                                        |
| `github.com/samber/mo/either3`, `either4`, `either5` | `Match`, `MapArgN`, `Pipe1`..`Pipe10`                                                                                                             |

```go
email := option.Pipe2(
	findUser(id), // mo.Option[User]
	option.Map(func(u User) string { return u.Email }),
	option.FlatMap(func(s string) mo.Option[Address] {
		return mo.TupleToOption(parseAddress(s)) // (Address, bool)
	}),
)
```

| Case                                       | Use                                                                                                         |
| ------------------------------------------ | ----------------------------------------------------------------------------------------------------------- |
| Same type in and out                       | The method (`.Map`, `.FlatMap`)                                                                             |
| One type change                            | The sub-package function applied directly: `option.Map(f)(opt)`                                             |
| Two or more type changes                   | `PipeN`, where N is the number of steps                                                                     |
| A step returns `(T, error)` or `(T, bool)` | Wrap it in `FlatMap` with `TupleToResult` / `TupleToOption`. `result.Map` takes a function that cannot fail |

Notes:

- `result.Match` and `result.FlatMatch` call `onError` with no argument: the original error is not passed in. Use the `Result.MapErr` method when the error is needed.
- The package names `option`, `result` and `either` collide with common local variable names. Name variables `opt`, `res`, `e`.
- A pipeline longer than three or four steps is harder to debug than the sequential `if err != nil` form: there is no line to break on between steps.

## Do notation

`mo.Do(func() T)` runs the function and returns `Ok(value)`; if the function panics it returns the panic value as an error. Inside it, `MustGet()` on a `Result` or `Option` acts as an early return.

```go
res := mo.Do(func() Config {
	data := mo.TupleToResult(os.ReadFile(path)).MustGet()
	cfg := parse(data).MustGet()
	return validate(cfg).MustGet()
})
cfg, err := res.Get()
```

- `Result.MustGet` panics with the contained error, so `errors.Is` and `errors.As` still work on the error that `Do` returns.
- `Option.MustGet` panics with an unexported "no such element" error; it cannot be matched. Convert the `Option` to an error yourself when the caller needs to distinguish it.
- `Do` recovers *every* panic in the closure, including nil dereferences and index errors, and reports them as ordinary errors. Keep the closure small and free of code that can panic for other reasons.
- Panic and recover is slower than returning errors. Do not use `Do` in loops or hot paths.
- `MustGet` outside `Do` is a crash waiting for input. Outside `Do` and tests, use `Get`, `OrElse` or `Match`.

## Future, IO, Task, State

| Type            | API                                                                                                                                                   | Reason to avoid in Go                                                                         |
| --------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------- |
| `Future[T]`     | `NewFuture(func(resolve func(T), reject func(error)))`, `.Then`, `.Catch`, `.Finally`, `.Collect() (T, error)`, `.Result()`, `.Either()`, `.Cancel()` | Starts a goroutine without a `context`; `Then` cannot change `T`. Use `errgroup` or a channel |
| `IO[T]`         | `NewIO(f).Run()`; `IO1`..`IO5` take arguments                                                                                                         | A named function value does the same                                                          |
| `IOEither[T]`   | Callback returns `mo.Either[error, T]`, not `(T, error)`; `.Run()`                                                                                    | Same; `func() (T, error)` is the Go form                                                      |
| `Task[T]`       | `NewTask(func() *mo.Future[T]).Run()`, `NewTaskFromIO`                                                                                                | Lazy `Future`                                                                                 |
| `TaskEither[T]` | `.OrElse`, `.Match`, `.TryCatch`, `.ToEither`, `.ToTask(fallback)`; these block                                                                       | Same                                                                                          |
| `State[S, A]`   | `NewState(func(S) (A, S))`, `ReturnState`, `.Run(s)`, `.Get()`, `.Put(s)`, `.Modify(f)`                                                               | A struct with methods, or a loop variable                                                     |

Leave these in place in code that already uses them. Do not introduce them.

## Pitfalls

| Mistake                                                                                 | Consequence                                                           | Fix                                                             |
| --------------------------------------------------------------------------------------- | --------------------------------------------------------------------- | --------------------------------------------------------------- |
| `Result[T]` or `Option[T]` in an exported signature of a project that does not use `mo` | Forces the dependency and the style on every caller                   | Return `(T, error)` / `(T, bool)`; convert with `.Get()`        |
| `res.OrElse(x)` or `res.OrEmpty()`                                                      | The error is discarded silently                                       | Call `Get()` and handle the error, or log it first              |
| A `Result` value that is never inspected                                                | Unchecked error that no linter reports                                | Every `Result` ends in `Get`, `Match`, `MapErr` or `Error()`    |
| `MustGet()` outside `mo.Do`                                                             | Panic on absent value or error                                        | `Get()`                                                         |
| `opt.Map(func(v T) (T, bool) { return f(v), false })`                                   | Result is `None`                                                      | Return `true`, or use `MapValue`                                |
| Expecting `.Map` to change the type                                                     | Does not compile                                                      | `option.Map`, `result.Map`, or `mo.Do`                          |
| `Option[*T]`                                                                            | Two kinds of absence: `None` and `Some(nil)`                          | `Option[T]`, or just `*T`                                       |
| `Option[T]` field with `omitempty`                                                      | `null` is still emitted                                               | `omitzero` (Go 1.24+)                                           |
| Using `Option` to tell a missing JSON key from `null`                                   | Both decode to `None`                                                 | A custom type, or `json.RawMessage`                             |
| Round-tripping `Result` through JSON                                                    | Error identity lost                                                   | Send an error code field and rebuild the error                  |
| Comparing `Option` or `Result` values with `==`                                         | Fails to compile for non-comparable `T`; compares internals otherwise | `opt.Equal(other)`; for `Result` compare the outputs of `Get()` |
| `Either[error, T]`                                                                      | Reimplements `Result` with the sides easy to swap                     | `Result[T]`                                                     |
| Wrapping every `if err != nil` in a pipeline                                            | Loses per-step context (`fmt.Errorf("read config: %v", err)`)         | Add context in `MapErr`, or keep plain Go                       |

## Related

`references/errors.md`, `references/safety.md`, `references/structs-interfaces.md`, `references/database.md`, `references/samber-lo.md`, `references/samber-ro.md`, `references/libraries.md`

## Sources

- <https://github.com/samber/mo>
- <https://pkg.go.dev/github.com/samber/mo>
