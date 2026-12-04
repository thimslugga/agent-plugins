# Concurrency

Goroutine lifecycle, channels and `select`, sync primitives, `errgroup`, worker pools and pipelines. Read it before starting a goroutine, choosing between a channel and a mutex, bounding parallel work, or reviewing code for leaks and races.

## Contents

- [Core rules](#core-rules)
- [Choosing a tool](#choosing-a-tool)
- [Goroutine lifecycle](#goroutine-lifecycle)
- [Channels](#channels)
- [Select and timers](#select-and-timers)
- [Sync primitives](#sync-primitives)
- [errgroup and bounded work](#errgroup-and-bounded-work)
- [Pipelines](#pipelines)
- [Leak and race detection](#leak-and-race-detection)
- [Review checklist](#review-checklist)
- [Related](#related)

## Core rules

- Share memory by communicating; do not communicate by sharing memory. A channel send transfers ownership of the value. A mutex is fine for a simple critical section.
- Never start a goroutine without knowing how it stops. Every goroutine needs a stop signal (context, closed channel) and someone who waits for it.
- Make goroutine lifetimes obvious: scope concurrency to one function that starts the goroutines and waits for all of them before it returns, with `context.Context` for the stop signal and `sync.WaitGroup` (or `errgroup`) for the wait.
- A goroutine blocked on a channel is never garbage-collected, even when nothing else references the channel. A blocked goroutine is a leak, not a cost that goes away.
- Specify channel direction in signatures (`<-chan T`, `chan<- T`). The compiler then rejects a send or close on the wrong side.
- `ctx context.Context` is the first parameter. Never store it in a struct and never put it in an option struct.
- Concurrency safety is assumed for read-only operations and not assumed for mutating ones. Document only the cases that differ: a mutating method that is safe for concurrent use, or a read-looking method that is not (it caches, or fills lazily).
- Start synchronous. Add concurrency when there is measured need or independent blocking I/O. Leave the choice to the caller where possible: export a synchronous function and let the caller run it in a goroutine.

## Choosing a tool

| Need                                                            | Use                                                                             |
| --------------------------------------------------------------- | ------------------------------------------------------------------------------- |
| Hand data or ownership from one goroutine to another            | Unbuffered channel                                                              |
| Tell goroutines to stop                                         | `context.Context`; a closed `chan struct{}` where no context exists             |
| Guard a few fields or a map                                     | `sync.Mutex`                                                                    |
| Guard read-heavy state, with lock contention shown by a profile | `sync.RWMutex`                                                                  |
| One counter or flag                                             | `sync/atomic` typed values (`atomic.Int64`, `atomic.Bool`, `atomic.Pointer[T]`) |
| Wait for goroutines that return no error                        | `sync.WaitGroup` with `wg.Go`                                                   |
| Wait, keep the first error, cancel the rest                     | `errgroup.WithContext`                                                          |
| Limit how many run at once                                      | `errgroup` with `SetLimit(n)`                                                   |
| One-time lazy initialization                                    | `sync.OnceFunc`, `sync.OnceValue`, `sync.OnceValues`                            |
| Collapse concurrent identical calls (cache stampede)            | `singleflight.Group`                                                            |
| Map with write-once keys or disjoint key sets per goroutine     | `sync.Map`; otherwise a map with a mutex                                        |
| Reuse short-lived buffers on a measured hot path                | `sync.Pool`                                                                     |

`errgroup` and `singleflight` live in `golang.org/x/sync`. Adding that module is acceptable when the stdlib version would be a hand-rolled copy of it; for a plain wait with no errors, `sync.WaitGroup` is enough.

## Goroutine lifecycle

Before each `go` statement, answer: how does it exit, who signals it, who waits for it, and does this need to be concurrent at all.

```go
// Run starts the workers and returns only after all of them have stopped.
func Run(ctx context.Context, jobs <-chan Job) {
	var wg sync.WaitGroup
	for range 4 {
		wg.Go(func() {
			for {
				select {
				case <-ctx.Done():
					return
				case j, ok := <-jobs:
					if !ok {
						return
					}
					handle(ctx, j)
				}
			}
		})
	}
	wg.Wait()
}
```

- `wg.Go` (Go 1.25+) does the `Add` and `Done`. With manual bookkeeping, call `wg.Add(1)` before the `go` statement, never inside the goroutine: `Wait` can return before `Add` runs.
- Loop variables are per-iteration (Go 1.22+ modules). Do not add `v := v` or pass the variable as a goroutine argument just for capture.
- A type that owns a background goroutine exposes a stop method (`Close`, `Stop` or `Shutdown(ctx)`) that signals the goroutine and waits for it to exit. Do not start goroutines in `init` or as a hidden side effect of a constructor without that method.
- A panic in any goroutine ends the whole process, and neither `sync.WaitGroup` nor `errgroup` turns a panic into an error. Where one failed task must not take the process down (per-request or per-job goroutines in a server), recover at the top of the goroutine and convert the panic to an error or a logged failure. Do not recover to hide bugs elsewhere.
- Never detect completion with `time.Sleep`. Wait on a `WaitGroup`, a channel or a context.

## Channels

Channel axioms:

| Operation | nil channel    | closed channel                        |
| --------- | -------------- | ------------------------------------- |
| send      | blocks forever | panics                                |
| receive   | blocks forever | returns the zero value, `ok == false` |
| close     | panics         | panics                                |

- Only the sender closes. With several senders, one coordinating goroutine closes after all senders have finished (`wg.Wait()` then `close(out)`). A receiver that wants to stop early cancels the context; it does not close the channel.
- Closing is a signal that no more values come. It is not a cleanup duty: a channel that nobody ranges over does not need to be closed.
- After sending a pointer, slice or map, the sender must not touch it again. If the sender keeps using the data, send a copy.
- A nil channel in a `select` disables that case. Set the variable to nil to switch a case off, for example after its input is drained.
- Signal channels are `chan struct{}` and signal by `close`, which wakes every receiver.

Buffer size:

| Size        | When                                                                                                                                                                     |
| ----------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| 0           | Default. The send completes only when a receiver takes the value, so backpressure is built in                                                                            |
| 1           | A goroutine sends exactly one result and the receiver may have given up (timeout, cancel). The buffer lets the sender finish and exit. Also required for `signal.Notify` |
| N known     | The number of sends is known up front (`make(chan error, len(items))`), so no sender can block                                                                           |
| N arbitrary | Only with a measurement. Add a comment that says why N and what happens when the buffer is full                                                                          |

The single-result leak, and the fix:

```go
func fetch(ctx context.Context, url string) (Result, error) {
	ch := make(chan Result, 1) // buffer 1: the goroutine can exit after ctx is done
	go func() { ch <- slowFetch(url) }()
	select {
	case r := <-ch:
		return r, nil
	case <-ctx.Done():
		return Result{}, ctx.Err()
	}
}
```

With `make(chan Result)` the goroutine blocks forever on the send whenever the context wins the race.

## Select and timers

- Every blocking send or receive in a goroutine that can be cancelled sits in a `select` with `<-ctx.Done()`. That includes the send of a result, not only the receive of the input:

```go
select {
case out <- result:
case <-ctx.Done():
	return
}
```

- `select` picks at random among ready cases. Where cancellation must win over more work, check `ctx.Err()` at the top of the loop as well.
- `select` with a `default` case does not block. In a loop it is a busy spin unless the default branch itself blocks or does real work. Use `default` for a try-send or try-receive only.
- `for v := range ch` ends only when the channel is closed. If the sender can stop without closing, use `select` with `ctx.Done()` instead.
- `time.After` in a loop allocates a new timer on every pass. In a long-running loop, create one `time.NewTimer` and call `Reset`; `defer timer.Stop()`. In modules at Go 1.23+ `Reset` needs no drain of `timer.C` first.
- Stop every `time.Ticker` you create (`defer ticker.Stop()`). Use `time.Tick` only for tickers that live as long as the process.

## Sync primitives

`sync.Mutex`:

- Keep it as an unexported field named `mu`, placed directly above the fields it guards, with a comment that names them. Do not embed `sync.Mutex` in an exported type: `Lock` and `Unlock` become part of the API.
- The zero value is ready. Never copy a struct that holds a mutex after first use: use pointer receivers and pass the struct by pointer (`go vet` copylocks reports copies).
- `mu.Lock()` then `defer mu.Unlock()` on the next line. Unlock by hand only when the critical section must end before the function does.
- Never hold a lock across I/O, a network call, a channel operation or a callback into caller code. Copy what you need under the lock, release it, then do the slow work.
- Mutexes are not reentrant. A method that takes the lock must not call another method that takes it. The convention is an unexported `fooLocked` helper that requires the caller to hold the lock.
- When more than one lock is held at once, acquire them in one fixed order everywhere.

`sync.RWMutex`:

- Use it only when reads far outnumber writes and a profile shows contention on a plain `Mutex`. It costs more per operation.
- Never upgrade: taking `Lock` while holding `RLock` deadlocks. Release `RLock`, take `Lock`, then re-check the condition, because it may have changed in between.
- Do not take `RLock` twice on the same goroutine. A writer that queues between the two calls deadlocks both.

`sync/atomic`:

- Use the typed values (`atomic.Int64`, `atomic.Bool`, `atomic.Pointer[T]`), not the function forms on raw integers. A typed value cannot be read non-atomically by mistake.
- One atomic guards one value. An invariant across two or more fields needs a mutex.
- `atomic.Pointer[T]` suits read-mostly configuration: build a new immutable value, then `Store` it. Readers `Load` and never mutate what they get.

`sync.Once`:

- Prefer `sync.OnceFunc`, `sync.OnceValue` and `sync.OnceValues` over a `sync.Once` field with separate result variables.
- Use `OnceValues` to keep an initialization error and return it to every caller. The function is not retried after a failure; if retry is needed, use a mutex and a nil check instead.
- If the function panics, `Once.Do` counts it as done and later calls do nothing. The `OnceFunc` family repeats the same panic on every call.

`sync.Map`:

- It fits two cases: keys written once and read many times, or goroutines working on disjoint key sets. For anything else, a map with a `Mutex` is faster and keeps static types.
- It has no length and stores `any`. Check-then-act across two calls is a race: use `LoadOrStore`, `LoadAndDelete` or `CompareAndSwap`.
- `LoadOrStore(key, compute())` runs `compute` even when the key exists. For expensive values, store a `sync.OnceValue` function, or use `singleflight`.
- An unsynchronized map read concurrently with a write is not a quiet race. The runtime detects it and kills the process with a fatal error that `recover` cannot catch.

`sync.Pool`:

- Use it only on a measured hot path with short-lived, same-shaped objects such as buffers and encoders. The pool may drop objects at any garbage collection, so it is not a cache and not a connection pool.
- Store pointers (`*bytes.Buffer`), not values, so that `Put` does not allocate.
- Reset the object before `Put`. Do not assume an object from `Get` is zeroed. Do not keep a reference after `Put`.
- Do not return very large buffers to the pool; one oversized request would pin that memory. Drop buffers above a size cap.

`singleflight.Group`:

- The first caller's function runs once; concurrent callers with the same key wait and receive the same result. Treat a shared pointer result as read-only.
- The shared call runs with the context that the first caller captured. If that caller is cancelled, every waiter gets the error. Give the shared call its own context (`context.WithoutCancel(ctx)` with its own timeout) and let each caller wait with `DoChan` in a `select` on its own `ctx.Done()`.
- It does not cache. Once the call returns, the next caller starts a new one.

## errgroup and bounded work

`errgroup` is the default for parallel work that can fail and for every worker pool. `Wait` returns the first non-nil error.

```go
func fetchAll(ctx context.Context, urls []string) ([]Response, error) {
	g, ctx := errgroup.WithContext(ctx)
	g.SetLimit(8)
	out := make([]Response, len(urls))
	for i, u := range urls {
		g.Go(func() error {
			resp, err := fetch(ctx, u)
			if err != nil {
				return fmt.Errorf("fetch %s: %w", u, err)
			}
			out[i] = resp // each goroutine writes only its own index
			return nil
		})
	}
	if err := g.Wait(); err != nil {
		return nil, err
	}
	return out, nil
}
```

- The context from `WithContext` is cancelled on the first error and also when `Wait` returns. Use it inside the group only; do not return it or keep using it afterwards.
- Cancellation is cooperative. The other goroutines stop only if their work honours `ctx`.
- With `SetLimit(n)`, `g.Go` blocks until a slot is free, so the submitting loop is itself throttled. `g.TryGo` reports false instead of blocking. Call `SetLimit` before the first `Go`.
- The zero `errgroup.Group` works when sibling cancellation is not wanted. To collect every error instead of the first, have each goroutine store its error at its own index and combine them with `errors.Join` after `Wait`.
- Never spawn one goroutine per item of unbounded input (requests, queue messages, rows) without a limit.
- Size the limit by the bottleneck: about `runtime.GOMAXPROCS(0)` for CPU-bound work; for I/O, what the downstream resource can take (connection pool size, rate limit).
- Write a hand-rolled pool of long-lived workers only for per-worker state (a connection, a reusable buffer), priority or custom backpressure, or a drain-on-shutdown rule that `errgroup` cannot express.

Without `x/sync`, bound work with a channel semaphore. Acquire before the `go` statement, and make the acquire cancellable:

```go
sem := make(chan struct{}, 8)
var wg sync.WaitGroup
for _, it := range items {
	select {
	case sem <- struct{}{}:
	case <-ctx.Done():
		wg.Wait()
		return ctx.Err()
	}
	wg.Go(func() {
		defer func() { <-sem }()
		process(ctx, it)
	})
}
wg.Wait()
```

## Pipelines

A stage is a function that takes a context and an input channel and returns an output channel that it owns.

```go
func square(ctx context.Context, in <-chan int) <-chan int {
	out := make(chan int)
	go func() {
		defer close(out) // the stage that created out closes it
		for n := range in {
			select {
			case out <- n * n:
			case <-ctx.Done():
				return
			}
		}
	}()
	return out
}
```

- Each stage closes its own output, on every exit path, with `defer close(out)`.
- Each stage stops on `ctx.Done()`. The consumer calls `cancel()` (normally deferred) when it stops reading early; without that, every upstream stage blocks on its send forever.
- Fan-out: start N goroutines that read the same input channel. Fan-in: all of them send to one output, and one extra goroutine runs `wg.Wait()` and then `close(out)`.
- Fan-out loses input order. To keep order, carry an index and write to a slice, as in the `errgroup` example.
- Report stage errors through `errgroup`, or send a result struct that carries the error. Do not add a separate error channel that the consumer can forget to drain.
- Keep channels between stages unbuffered unless a measurement says otherwise.
- For lazy, sequential transformation with no I/O parallelism, use iterators (`iter.Seq`, `iter.Seq2`) instead of goroutines and channels: no leak risk and no scheduling cost. Use a channel pipeline when stages do I/O, need real parallelism, or run at different speeds.

## Leak and race detection

- `go test -race ./...` on every change to concurrent code, and in CI. The detector reports only races that the run actually executes, so tests must exercise the concurrent paths. A report is a real bug; fix it, do not silence it.
- `testing/synctest` (Go 1.25+): `synctest.Test` runs the test in a bubble with a fake clock and returns only after every goroutine in the bubble has exited. If they are all blocked for good, the test fails with a deadlock report. Use it for leak checks and for timeout or ticker logic without real sleeps. `synctest.Wait` blocks until the other goroutines in the bubble are idle.
- `go.uber.org/goleak` (`goleak.VerifyTestMain(m)` in `TestMain`) only when the project already depends on it.
- In a running process: the goroutine count from `runtime.NumGoroutine()` over time, and stacks grouped by state from `/debug/pprof/goroutine?debug=2` (needs `net/http/pprof`). A leak shows as a growing group parked at the same `chan send`, `chan receive` or `select` line.
- Go 1.27+: the `goroutineleak` profile (`/debug/pprof/goroutineleak`) lists goroutines blocked on primitives that nothing can reach any more. Go 1.26 has it only when built with `GOEXPERIMENT=goroutineleakprofile`.

## Review checklist

| Finding                                                                       | Fix                                                              |
| ----------------------------------------------------------------------------- | ---------------------------------------------------------------- |
| `go` statement with no stop signal or no waiter                               | Pass `ctx`; wait with `WaitGroup` or `errgroup`                  |
| Blocking send or receive without `ctx.Done()`                                 | Wrap it in a `select`                                            |
| Result goroutine sends on an unbuffered channel and the receiver can time out | Buffer of 1                                                      |
| Receiver closes the channel, or several senders each close it                 | Only the sender closes; one coordinator closes after `wg.Wait()` |
| `wg.Add` inside the goroutine                                                 | `wg.Go`, or `Add` before `go`                                    |
| One goroutine per item with no bound                                          | `errgroup` with `SetLimit`                                       |
| Map written from several goroutines                                           | Mutex, or `sync.Map` for its two cases                           |
| Lock held across I/O, a channel operation or a callback                       | Copy under the lock, release, then do the work                   |
| Struct with a mutex copied or used with a value receiver                      | Pointer receiver; pass by pointer                                |
| Read under `RLock`, then write under `Lock`, with no re-check                 | Re-check the condition after taking `Lock`                       |
| Atomic used for one field of a multi-field invariant                          | Mutex over all the fields                                        |
| `time.After` in a long-running loop                                           | `time.NewTimer` with `Reset`                                     |
| Ticker never stopped                                                          | `defer ticker.Stop()`                                            |
| `select` with `default` spinning in a loop                                    | Remove `default` so that it blocks                               |
| `time.Sleep` used to wait for a goroutine                                     | `WaitGroup`, channel or `synctest`                               |
| Pointer sent on a channel and then mutated by the sender                      | Send a copy, or stop using it after the send                     |
| Channel parameter typed `chan T`                                              | `<-chan T` or `chan<- T`                                         |
| Context stored in a struct or an option struct                                | Pass `ctx` as the first parameter of each call                   |

## Related

- `references/context.md`: cancellation, deadlines, `WithoutCancel`, context in HTTP and database calls.
- `references/design-patterns.md`: graceful shutdown, bounded resources, retries.
- `references/safety.md`: data races on maps and slices, nil and aliasing pitfalls.
- `references/troubleshooting.md`: debugging a deadlock, leak or race in a running program.
- `references/performance.md`: `sync.Pool` on hot paths, false sharing.
- `references/testing.md`: `-race`, `synctest` and test structure.
