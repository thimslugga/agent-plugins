# samber/ro

Use `github.com/samber/ro` only when the project already imports it or the user asks for it; otherwise use channels, `errgroup`, `context` and `iter.Seq`. This file covers the reactive stream model, the operator catalogue, subjects, plugins, error and completion semantics, and the leak and backpressure mistakes the library invites.

## Contents

- [When channels or iter.Seq are simpler](#when-channels-or-iterseq-are-simpler)
- [Model](#model)
- [Building and consuming a pipeline](#building-and-consuming-a-pipeline)
- [Operators](#operators)
- [Error and completion semantics](#error-and-completion-semantics)
- [Context and cancellation](#context-and-cancellation)
- [Hot observables and subjects](#hot-observables-and-subjects)
- [Backpressure and concurrency](#backpressure-and-concurrency)
- [Custom observables](#custom-observables)
- [Plugins](#plugins)
- [Pitfalls](#pitfalls)
- [Related](#related)
- [Sources](#sources)

## When channels or iter.Seq are simpler

| Need                                                                                                                                                          | Use                                                     |
| ------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------- |
| Transform a finite slice                                                                                                                                      | A loop, `slices`, or `samber/lo` if present. Never `ro` |
| Lazy pull-based sequence, single consumer                                                                                                                     | `iter.Seq[T]` with range-over-func                      |
| Fan-out N tasks, collect results or first error                                                                                                               | `errgroup.Group` with `SetLimit`                        |
| Producer and consumer with bounded buffering                                                                                                                  | A buffered channel and `select` on `ctx.Done()`         |
| One periodic job                                                                                                                                              | `time.Ticker` in a `for`/`select` loop                  |
| Retry one call with a timeout                                                                                                                                 | A loop with `context.WithTimeout` and backoff           |
| Several event sources combined over time (merge, zip, combine-latest), with buffering by time or count, throttling, sharing one upstream among many consumers | `ro`, in a project that already uses it                 |

Introducing `ro` commits every reader of the code to the ReactiveX vocabulary. A pipeline of two operators is not a reason.

The core module is Apache-2.0 and its `go.mod` declares Go 1.18; it requires `github.com/samber/lo`. The repository's `ee/` directory (including the OpenTelemetry and Prometheus plugins under `ee/plugins/`) is under a separate commercial licence: check before importing anything from it.

## Model

| Concept         | Meaning                                                                                                                 |
| --------------- | ----------------------------------------------------------------------------------------------------------------------- |
| `Observable[T]` | A source. *Cold* by default: each `Subscribe` runs the source again from the start                                      |
| `Observer[T]`   | A consumer with `Next(T)`, `Error(error)`, `Complete()` (each also has a `...WithContext` form)                         |
| Operator        | `func(Observable[A]) Observable[B]`, composed with `Pipe`                                                               |
| `Subscription`  | Returned by `Subscribe`. `Unsubscribe()` cancels and runs teardown; `IsClosed()`; `Wait()` blocks until the stream ends |
| `Subject[T]`    | Both observable and observer: push values in with `Next`, fan out to subscribers. *Hot*                                 |

Nothing runs until `Subscribe` (or `Collect`) is called. Building a pipeline has no side effects.

## Building and consuming a pipeline

```go
evens := ro.Pipe2(
	ro.FromSlice(ids),
	ro.Filter(func(id int) bool { return id%2 == 0 }),
	ro.Map(func(id int) string { return strconv.Itoa(id) }),
)

out, err := ro.Collect(evens) // blocks; finite streams only
```

- `Pipe1`..`Pipe25` are typed: each operator's input type is checked against the previous output. The untyped `Pipe[First, Last](source, ops ...any)` checks nothing until run time; avoid it.
- `PipeOp2`..`PipeOp25` compose operators into one reusable operator without a source.
- Operators whose type parameters cannot be inferred need them spelled out: `ro.Take[int](3)`, `ro.Timeout[User](time.Second)`, `ro.Share[Event]()`.
- `ro.Collect(obs) ([]T, error)` and `ro.CollectWithContext(ctx, obs)` subscribe, block until completion and return what was emitted; on error they return the values collected so far together with the error. On an infinite stream they never return.
- To consume incrementally, subscribe with all three callbacks:

```go
sub := obs.SubscribeWithContext(ctx, ro.NewObserver(
	func(v Event) { handle(v) },
	func(err error) { slog.Error("stream failed", "err", err) },
	func() { slog.Info("stream completed") },
))
defer sub.Unsubscribe()
```

- `ro.OnNext(f)`, `ro.OnError(f)`, `ro.OnComplete(f)` build observers with one callback. `ro.OnNext` gives errors nowhere to go: use it only where another operator already handles errors.
- `ro.PrintObserver[T]()` and `ro.NoopObserver[T]()` are for debugging and for draining.

## Operators

Check exact signatures with `go doc github.com/samber/ro.<Name>`. Most operators that take a callback have `I` (with `int64` index), `WithContext` and `IWithContext` variants.

| Category     | Operators                                                                                                                                                                                                                                                                                                      |
| ------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Create       | `Just` / `Of`, `FromSlice`, `FromChannel`, `Range(start, end int64)`, `RangeWithStep`, `RangeWithInterval`, `Interval`, `IntervalWithInitial`, `Timer`, `Repeat`, `RepeatWithInterval`, `Defer`, `Future(func() (T, error))`, `Start`, `Empty`, `Never`, `Throw`, `NewObservable`                              |
| Transform    | `Map`, `MapErr` (callback returns `(R, error)`), `MapTo`, `FlatMap` / `MergeMap`, `Scan` (emits each intermediate), `Reduce` (emits the final value), `GroupBy` (emits one `Observable[T]` per key), `Flatten` (`[]T` to `T`), `Cast`, `Materialize`, `Dematerialize`, `Timestamp`, `TimeInterval`, `Pairwise` |
| Filter       | `Filter`, `Distinct`, `DistinctBy`, `Take`, `TakeLast`, `TakeWhile`, `TakeUntil(signal)`, `Skip`, `SkipLast`, `SkipWhile`, `SkipUntil(signal)`, `Head`, `Tail`, `First(pred)`, `Last(pred)`, `Find`, `ElementAt`, `ElementAtOrDefault`                                                                         |
| Combine      | `Merge`, `MergeWith`, `MergeAll`, `Concat`, `ConcatWith`, `ConcatAll`, `Zip2`..`Zip6`, `ZipWith`, `CombineLatest2`..`CombineLatest5`, `CombineLatestWith`, `Race` / `Amb`, `StartWith`, `EndWith`                                                                                                              |
| Aggregate    | `Count`, `Sum`, `Average`, `Min`, `Max`, `Clamp`, `Abs`, `Ceil`, `Floor`, `Round`, `Trunc`                                                                                                                                                                                                                     |
| Conditional  | `All`, `Contains`, `SequenceEqual`, `DefaultIfEmpty`, `ThrowIfEmpty`, `Iif`, `While`, `DoWhile`                                                                                                                                                                                                                |
| Errors       | `Catch(func(error) Observable[T])`, `OnErrorReturn(value)`, `OnErrorResumeNextWith(obs...)`, `Retry`, `RetryWithConfig`                                                                                                                                                                                        |
| Time         | `Delay`, `DelayEach`, `Timeout`, `ThrottleTime`, `ThrottleWhen`, `SampleTime`, `SampleWhen`                                                                                                                                                                                                                    |
| Buffer       | `BufferWithCount`, `BufferWithTime`, `BufferWithTimeOrCount(size, d)`, `BufferWhen(boundary)`, `WindowWhen(boundary)`                                                                                                                                                                                          |
| Side effects | `Tap(onNext, onError, onComplete)`, `TapOnNext`, `TapOnError`, `TapOnComplete`, `TapOnSubscribe`, `TapOnFinalize`; `Do...` are aliases                                                                                                                                                                         |
| Share        | `Share`, `ShareWithConfig`, `ShareReplay(n)`, `ShareReplayWithConfig`, `Connectable`, `Serialize`                                                                                                                                                                                                              |
| Context      | `ContextReset(ctx)`, `ContextWithValue`, `ContextWithTimeout`, `ContextWithDeadline`, `ContextMap`, `ThrowOnContextCancel`                                                                                                                                                                                     |
| Scheduling   | `SubscribeOn(bufferSize)`, `ObserveOn(bufferSize)`                                                                                                                                                                                                                                                             |
| Sinks        | `Collect`, `CollectWithContext` (functions); `ToSlice`, `ToMap`, `ToChannel(size)` (operators)                                                                                                                                                                                                                 |

Choosing a combining operator:

| Operator              | Emits                                                                                            | Use when                                                                                 |
| --------------------- | ------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------- |
| `Merge`               | Each value from any source as it arrives                                                         | Independent sources, order irrelevant                                                    |
| `Concat`              | All of the first source, then the next                                                           | Order matters; fallback chains                                                           |
| `Zip2`..`Zip6`        | One `lo.Tuple` per set of values, one from each source, by position                              | Correlated one-to-one data. The slowest source sets the pace and the others are buffered |
| `CombineLatest2`..`5` | A `lo.Tuple` of the latest values whenever any source emits, after every source has emitted once | Derived state from several changing inputs                                               |
| `Race`                | Only the source that emits first                                                                 | Redundant sources                                                                        |

`Zip` and `CombineLatest` emit `lo.Tuple2`..: read fields `.A`, `.B`.

## Error and completion semantics

- A stream emits zero or more `Next`, then at most one of `Error` or `Complete`. After either, the subscription is closed and later values are dropped silently.
- An error is terminal for that subscription. It skips all downstream `Next` operators until a recovery operator (`Catch`, `OnErrorReturn`, `OnErrorResumeNextWith`, `Retry`) or the observer.
- `MapErr` returning an error ends the whole stream, not just that element. To keep the stream alive per element, map to a value that carries the failure (a struct with an `Err` field), or wrap the fallible step in `FlatMap` with an inner `Catch`.
- A panic in the subscribe function is recovered and delivered as an error to the observer.
- `Retry` resubscribes to the source: a cold source runs again from the start (side effects repeat, already-emitted values are emitted again). `Retry[T]()` retries without limit.
- `RetryWithConfig(ro.RetryConfig{MaxRetries: 3, Delay: time.Second, ResetOnSuccess: true})`: fixed delay only. There is no built-in exponential backoff or jitter.
- Order of recovery operators matters. Put `Timeout` before `Retry` so each attempt is bounded, `Retry` before `Catch` so the fallback runs only after retries are exhausted, and `OnErrorReturn` last.

```go
user := ro.Pipe3(
	fetchUser(id), // cold ro.Observable[User]
	ro.Timeout[User](2*time.Second),
	ro.RetryWithConfig[User](ro.RetryConfig{MaxRetries: 2, Delay: 200 * time.Millisecond}),
	ro.Catch(func(err error) ro.Observable[User] { return cachedUser(id) }),
)
```

- Errors that reach the observer follow the house rules from there: handle once, log or return, never drop. `ro.Collect` returns the error as a normal `error` value.

## Context and cancellation

- `Subscribe(observer)` uses `context.Background()`. Prefer `SubscribeWithContext(ctx, observer)` so the caller's context reaches every `...WithContext` callback.
- Cancelling that context does not by itself stop every source. Time-based sources such as `Interval` watch it; `FromChannel` and many custom sources do not. Add `ro.ThrowOnContextCancel[T]()` to turn cancellation into a stream error, and always keep the `Subscription` and call `Unsubscribe`.
- `ContextWithTimeout` and `ContextWithDeadline` replace the context seen downstream; follow them with `ThrowOnContextCancel` or nothing enforces the deadline.
- `TakeUntil(signal)` completes the stream when another observable emits: use it for shutdown signals.
- `Timeout(d)` errors when no value arrives within `d`.

## Hot observables and subjects

| Tool                                         | Behaviour                                                                                                                                                 |
| -------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `ro.Share[T]()`                              | Cold to hot with reference counting: subscribes upstream on the first subscriber, unsubscribes when the last leaves. Late subscribers miss earlier values |
| `ro.ShareReplay[T](n)`                       | Same, and replays the last `n` values to late subscribers                                                                                                 |
| `ro.ShareWithConfig(ro.ShareConfig[T]{...})` | Fields `Connector`, `ResetOnError`, `ResetOnComplete`, `ResetOnRefCountZero`                                                                              |
| `ro.Connectable(source)`                     | Subscribers attach first; upstream starts on `Connect()` or `ConnectWithContext(ctx)`, which return a `Subscription`                                      |

| Subject  | Constructor                           | Late subscriber receives                                                                              |
| -------- | ------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| Publish  | `ro.NewPublishSubject[T]()`           | Only later values                                                                                     |
| Behavior | `ro.NewBehaviorSubject[T](initial)`   | The latest value (or the initial one), then later values                                              |
| Replay   | `ro.NewReplaySubject[T](bufferSize)`  | The last `bufferSize` values, then later values                                                       |
| Async    | `ro.NewAsyncSubject[T]()`             | Only the final value, and only when the subject completes; nothing on error                           |
| Unicast  | `ro.NewUnicastSubject[T](bufferSize)` | Buffered values, then later ones. One subscriber only: a second gets `ro.ErrUnicastSubjectConcurrent` |

- Push with `subject.Next(v)`, `subject.Error(err)`, `subject.Complete()`. Inspect with `HasObserver()`, `CountObservers()`, `IsClosed()`, `HasThrown()`, `IsCompleted()`.
- Expose `subject.AsObservable()` to consumers so they cannot push.
- Use a subject to bridge callback or imperative code into a pipeline. For sharing an existing observable, prefer `Share` or `ShareReplay`.
- Stay cold unless several consumers must see the same events or the source is expensive to start.

## Backpressure and concurrency

- Delivery is push-based and synchronous by default: `Next` returns after the downstream chain has processed the value. A slow observer therefore slows the producer (blocking backpressure). There is no request-N protocol.
- Whether `Subscribe` returns immediately depends on the source. Synchronous sources (`Just`, `FromSlice`, `Range`, `Timer`) run on the calling goroutine and `Subscribe` returns only when they finish. Sources such as `Interval` and `FromChannel` start a goroutine and return at once.
- `ObserveOn(bufferSize)` and `SubscribeOn(bufferSize)` insert a buffered queue and a goroutine boundary. When the buffer is full, upstream blocks. They do not drop.
- Lossy strategies are explicit operators: `ThrottleTime`, `SampleTime`, `BufferWithTimeOrCount`, `TakeLast`. Choose one deliberately when the producer cannot be slowed (tickers, network pushes).
- Unbounded buffering hides in `Zip` (fast side queued), `ReplaySubject` and `ShareReplay` with a large size, `NewUnicastSubject` with `ro.UnicastSubjectUnlimitedBufferSize`, `TakeLast`, `ToSlice`, `Collect`, `Distinct` (remembers every value seen), and `BufferWhen` with a boundary that never fires.
- Concurrency modes of `NewObservable`: the default is safe (emissions serialised with a lock). `NewUnsafeObservable` takes no lock: the source must emit from a single goroutine. `NewEventuallySafeObservable` *drops* concurrent emissions instead of blocking. `ro.Serialize[T]()` makes an existing observable safe.
- Callbacks may run on any goroutine. State captured by `Map`, `Tap` or observer closures needs the same synchronisation as any shared state.

## Custom observables

The subscribe function receives the observer and returns a teardown (`nil` if there is nothing to release). Every goroutine it starts must stop when teardown runs.

```go
func lines(r io.Reader) ro.Observable[string] {
	return ro.NewObservableWithContext(func(ctx context.Context, dst ro.Observer[string]) ro.Teardown {
		done := make(chan struct{})

		go func() {
			sc := bufio.NewScanner(r)
			for sc.Scan() {
				select {
				case <-done:
					return
				case <-ctx.Done():
					dst.ErrorWithContext(ctx, ctx.Err())
					return
				default:
					dst.NextWithContext(ctx, sc.Text())
				}
			}

			if err := sc.Err(); err != nil {
				dst.ErrorWithContext(ctx, err)
				return
			}

			dst.CompleteWithContext(ctx)
		}()

		return func() { close(done) }
	})
}
```

- Always end with `Error` or `Complete`; a source that just returns leaves `Collect` and `Wait` blocked.
- For a single fallible call, `ro.Future(func() (T, error))` or `ro.Defer` is enough.
- `ro.FromChannel(ch)` completes when `ch` is closed. It does not close `ch` on unsubscribe: the producer goroutine writing to `ch` needs its own stop condition.

## Plugins

Each plugin is a separate Go module under `github.com/samber/ro/plugins/...`, added with `go get` individually. Some declare a newer Go version than the core. Look up their operators with `go doc` after adding; do not guess names.

| Area                   | Module path suffix                                                                                                                      |
| ---------------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| Encoding               | `encoding/json`, `encoding/csv`, `encoding/base64`, `encoding/gob`                                                                      |
| Data                   | `bytes`, `strings`, `strconv`, `sort`, `regexp`, `template`, `iter`, `time`                                                             |
| Network and I/O        | `http/client`, `websocket/client`, `stdio`, `fsnotify`                                                                                  |
| Scheduling             | `cron`, `ics`                                                                                                                           |
| Logging                | `observability/slog`, `observability/log`, `observability/zap`, `observability/zerolog`, `observability/logrus`, `observability/sentry` |
| Rate limiting          | `ratelimit/native`, `ratelimit/ulule`                                                                                                   |
| System                 | `signal`, `proc`                                                                                                                        |
| Validation and testing | `ozzo/ozzo-validation`, `testify`                                                                                                       |
| Other samber libraries | `samber/oops`, `samber/hot`, `samber/psi`                                                                                               |
| Estimation             | `hyperloglog`                                                                                                                           |

House defaults still apply inside a pipeline: log with `log/slog` (the `observability/slog` plugin, or a `Tap` that calls `slog`), and test with the stdlib by collecting output with `ro.Collect` and comparing slices.

## Pitfalls

| Mistake                                                                                    | Consequence                                                                | Fix                                                                                      |
| ------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------- |
| Subscribing to an infinite stream and dropping the `Subscription`                          | Goroutine and ticker leak for the life of the process                      | Keep it; `defer sub.Unsubscribe()`; bound with `Take`, `TakeUntil`, `Timeout` or context |
| `ro.OnNext(...)` as the only observer                                                      | Errors vanish                                                              | `ro.NewObserver` with all three callbacks                                                |
| `ro.Collect` on a stream that never completes                                              | Blocks forever                                                             | Add `Take(n)` or `TakeUntil`, or subscribe instead                                       |
| Subscribing twice to a cold observable that does I/O                                       | The request, query or connection happens twice                             | `Share` or `ShareReplay(1)`                                                              |
| `Share` with a subscriber that attaches late                                               | Misses earlier values, or restarts the source if the count dropped to zero | `ShareReplay(n)`, or `Connectable` and connect after all subscribers attach              |
| Subject never completed                                                                    | Subscribers and anything blocked in `Wait` or `Collect` hang               | `Complete()` or `Error()` on every shutdown path                                         |
| `subject.Next` after `Complete` or `Error`                                                 | Dropped silently                                                           | Track lifecycle; create a new subject                                                    |
| Passing a context without `ThrowOnContextCancel`                                           | Cancellation does not end the stream                                       | Add it after `ContextWithTimeout` / `ContextReset`, and unsubscribe                      |
| `MapErr` for per-item failures                                                             | First failure terminates the stream                                        | Carry the error in the value, or inner `Catch`                                           |
| `Retry[T]()` on a source with side effects                                                 | Unbounded repeats of the side effect, hot loop on a permanent failure      | `RetryWithConfig` with `MaxRetries` and `Delay`                                          |
| Blocking or slow work inside `Map`/`Tap` on a ticker-driven stream                         | Producer stalls; ticks pile up or are skipped                              | `ObserveOn(n)` plus an explicit lossy operator, or move the work to a worker pool        |
| Mutating captured variables from operator callbacks                                        | Data race when sources emit from several goroutines                        | Keep callbacks pure; accumulate with `Scan`/`Reduce`                                     |
| Untyped `Pipe`                                                                             | Type mismatch panics at run time                                           | `Pipe1`..`Pipe25`                                                                        |
| `sub.Wait()` as the main control flow                                                      | The library itself marks `Wait` as not recommended                         | Completion callback plus `context`, or `Collect` for finite streams                      |
| `ro` for a finite, synchronous transform                                                   | Indirection and allocation for no benefit                                  | A loop                                                                                   |
| Returning `ro.Observable[T]` from an exported API of a package that is not stream-oriented | Forces the dependency on callers                                           | Return `iter.Seq[T]`, a channel, or `([]T, error)`                                       |

## Related

`references/concurrency.md`, `references/context.md`, `references/errors.md`, `references/samber-lo.md`, `references/samber-mo.md`, `references/samber-hot.md`, `references/observability.md`, `references/libraries.md`

## Sources

- <https://github.com/samber/ro>
- <https://pkg.go.dev/github.com/samber/ro>
- <https://ro.samber.dev>
