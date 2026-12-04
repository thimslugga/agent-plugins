# Performance

What to change once a measurement has named the bottleneck: the method for optimizing safely, then a catalog of fixes by area, each keyed by the profile signal that justifies it. Read it when a benchmark or profile shows a problem, or when reviewing code on a known hot path. It does not cover how to measure or how to find the hotspot.

## Contents

- [Method](#method)
- [From signal to section](#from-signal-to-section)
- [Memory and allocations](#memory-and-allocations)
- [CPU](#cpu)
- [I/O and networking](#io-and-networking)
- [Caching and work avoidance](#caching-and-work-avoidance)
- [Runtime and GC tuning](#runtime-and-gc-tuning)
- [Review checklist](#review-checklist)
- [Related](#related)
- [Sources](#sources)

## Method

- Do not optimize without a profile or benchmark that names the code. Guesses about hot spots are usually wrong, and every fix below costs readability.
- First rule out the outside world. If goroutines are parked in network reads or `database/sql` and CPU is low, the time is in a dependency. Fix the query, add a cache, or tune the pool; Go-level tuning will not help.
- Fix in this order: algorithm and data structure, then repeated work, then allocations, then CPU micro-structure, then runtime knobs. The earlier steps give the larger gains.
- Reducing allocations is the most common win. Each allocation costs at allocation time and again in GC work.

The cycle:

1. Name the metric and the target: latency, throughput, memory, or CPU.
2. Write a benchmark that isolates the one function or operation.
3. Record a baseline with `-benchmem -count=10` and keep the file.
4. Profile to find the cause. Pick the fix from the tables below by matching the signal.
5. Apply one change. Add a comment that states why the code has this shape.
6. Re-run and compare against the baseline with `benchstat`. If the result is `~`, revert the change: it added complexity for nothing.
7. Repeat from step 4 against the new baseline.

Stop when the target is met. Code off the hot path stays simple, even when a faster form exists.

## From signal to section

| Signal                                                                    | Bottleneck        | Go to                                                                       |
| ------------------------------------------------------------------------- | ----------------- | --------------------------------------------------------------------------- |
| `alloc_objects` high; `runtime.mallocgc` in CPU profile; high `allocs/op` | Allocation rate   | [Memory and allocations](#memory-and-allocations)                           |
| `inuse_space` grows between snapshots                                     | Retention or leak | [Memory and allocations](#memory-and-allocations), retention table          |
| One function dominates the CPU profile with high `flat`                   | CPU-bound code    | [CPU](#cpu)                                                                 |
| Time grows faster than input size                                         | Wrong algorithm   | [Caching and work avoidance](#caching-and-work-avoidance)                   |
| The same computation or fetch appears many times                          | Repeated work     | [Caching and work avoidance](#caching-and-work-avoidance)                   |
| Goroutines blocked on network or disk; many small syscalls                | I/O               | [I/O and networking](#io-and-networking)                                    |
| GC CPU share high, pauses in the tail, OOM kills in a container           | GC configuration  | [Runtime and GC tuning](#runtime-and-gc-tuning), after reducing allocations |
| Mutex or block profile hot                                                | Lock contention   | `references/concurrency.md`                                                 |
| Database time dominates                                                   | Queries and pool  | `references/database.md`                                                    |

## Memory and allocations

Allocation rate (signal: `alloc_objects`, `allocs/op`, `runtime.mallocgc`, `runtime.growslice`):

| Signal at the allocation site                            | Fix                                                                                                  |
| -------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- |
| `append` in a loop, `runtime.growslice`                  | `make([]T, 0, n)` when the size is known or bounded                                                  |
| Output length equals input length                        | `out := make([]T, len(in))` and assign `out[i]`; slightly faster than `append`                       |
| A scratch slice rebuilt per call or per iteration        | Reuse the backing array: `buf = buf[:0]` or `buf = append(buf[:0], x)`                               |
| Map grows while being filled                             | `make(map[K]V, n)`                                                                                   |
| `for k := range m { use(m[k]) }`                         | `for k, v := range m`; one lookup instead of two                                                     |
| String built with `+=` in a loop                         | `strings.Builder`, with `Grow(n)` when the size is known                                             |
| `runtime.stringtoslicebyte`, `runtime.slicebytetostring` | Convert once and keep the result; stay in `[]byte` with the `bytes` package, which mirrors `strings` |
| `fmt.Sprintf` for simple conversions                     | `strconv.Itoa`, `strconv.AppendInt`, concatenation                                                   |
| `fmt.Errorf` for a fixed error on a hot path             | A package-level sentinel `ErrXxx`; keep `fmt.Errorf` where dynamic context is needed                 |
| `runtime.convT*`: values boxed into `any`                | Typed parameters or generics instead of `any` and `[]any` on the hot path                            |
| A small value returned by pointer escapes                | Return by value when the type is small; confirm with escape analysis                                 |
| The same short-lived object type allocated per request   | `sync.Pool`, rules below                                                                             |
| Log calls on the hot path                                | See logging below                                                                                    |

Logging on a hot path:

- `logger.Debug(fmt.Sprintf(...))` formats before the level check. Pass attributes instead.
- `slog.LogAttrs(ctx, slog.LevelDebug, "msg", slog.Int("id", id))` with typed attributes (`slog.Int`, `slog.String`, `slog.Bool`) does not allocate when the level is disabled. `slog.Any` and loose key-value arguments can.
- For expensive values, guard with `logger.Enabled(ctx, level)`.

`sync.Pool`: only for objects allocated at a high rate on a hot path, shown by the profile. It is not a general cache; the GC may empty it at any cycle.

```go
var bufPool = sync.Pool{
	New: func() any { return new(bytes.Buffer) },
}

func render(w io.Writer, v Value) error {
	buf := bufPool.Get().(*bytes.Buffer)
	buf.Reset()
	defer func() {
		if buf.Cap() <= 64<<10 { // do not keep rare oversized buffers alive
			bufPool.Put(buf)
		}
	}()
	encode(buf, v)
	_, err := w.Write(buf.Bytes())
	return err
}
```

- Store pointers (`*bytes.Buffer`, `*[]byte`). Putting a slice value in the pool allocates on every `Put`.
- Reset on `Get` or before `Put`, and clear references to large object graphs.
- Nothing may hold the pooled memory after `Put`. Copy out anything the caller keeps.
- Measure. For rarely allocated or tiny objects the pool costs more than it saves.

Retention (signal: `inuse_space` high or rising while the data in use is small):

| Cause                                                                        | Fix                                                                             |
| ---------------------------------------------------------------------------- | ------------------------------------------------------------------------------- |
| A small subslice keeps a large backing array alive                           | Copy it: `slices.Clone(b[:n])` or `bytes.Clone`                                 |
| A substring keeps a large string alive                                       | `strings.Clone(s[:n])`                                                          |
| A map that was once large; maps do not shrink on delete                      | Rebuild into a new map when it has shrunk for good, or assign a new map         |
| Elements removed from a slice of pointers still referenced by the array tail | `clear(s[n:])` before truncating, or use `slices.Delete`, which zeroes the tail |
| Unbounded cache or registry                                                  | Bound it and evict; see caching below                                           |
| Goroutines that never exit hold their stacks and everything they reference   | Give each goroutine a stop condition                                            |
| Whole payload buffered                                                       | Stream; see I/O below                                                           |

Layout (signal: millions of instances of one struct type, or `runtime.scanobject` high):

- Order fields from largest to smallest alignment to remove padding. `struct{ a bool; b int64; c bool; d int32 }` is 24 bytes; `struct{ b int64; d int32; a, c bool }` is 16. Check with `unsafe.Sizeof`. Do this only for types allocated in bulk; elsewhere keep fields in logical order.
- A zero-size field (`struct{}`, `[0]T`) placed last adds a word of padding. Put it first.
- GC mark cost follows the number of pointers in the live heap. In large long-lived collections prefer values over pointers (`[]T`, `map[K]V`), integer indexes over pointers between nodes, and fixed-size arrays or numeric IDs over `string` fields.
- `map[K]*V` allows in-place updates of large values but adds one allocation and one pointer per entry. Use `map[K]V` for small or read-mostly values.

## CPU

| Signal                                                                                           | Fix                                                                                                                                |
| ------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------- |
| A small helper shows as its own frame in a hot loop; `cannot inline` in compiler output          | Reduce it to an inlinable fast path; move `defer`, logging, error formatting, and rare branches into a separate slow-path function |
| `reflect.*` in the profile                                                                       | Typed code or generics. Reflection is one to two orders of magnitude slower                                                        |
| `reflect.DeepEqual` outside tests                                                                | `slices.Equal`, `maps.Equal`, `bytes.Equal`, or `==` on comparable types                                                           |
| A chain of `if x, ok := v.(T)` assertions                                                        | One `switch v := v.(type)`                                                                                                         |
| `runtime.gopanic` on a normal path                                                               | Return errors. Do not use panic and recover for control flow                                                                       |
| Interface method call inside the innermost loop                                                  | Hoist the type switch outside the loop, or use a concrete or generic type; PGO can also devirtualize it                            |
| Helper built on closures (`Map`, `Filter`, iterator chains) in a hot loop                        | A direct `for` loop with early return                                                                                              |
| Bounds checks in a tight loop, seen in disassembly                                               | Range over the slice, or hoist one access so that the compiler can prove the rest                                                  |
| Nested slice-of-slices traversed column-first                                                    | Iterate in memory order: the outer loop over rows, the inner loop over columns                                                     |
| `[][]T` matrix with one allocation per row                                                       | One backing `[]T` of `rows*cols`, indexed `i*cols+j` or sliced into rows                                                           |
| Loop reads one field of a large struct across a big slice                                        | Split hot fields into their own slice (struct of arrays)                                                                           |
| Pointer-linked tree or list walked hot                                                           | Store nodes in one slice and link by index                                                                                         |
| Parallel code gets slower as goroutines are added; per-goroutine counters sit next to each other | False sharing: separate the fields by a cache line, or use per-goroutine locals merged at the end                                  |
| Tight arithmetic reduction is the proven bottleneck                                              | Several independent accumulators unrolled by 4; `math/bits` functions compile to single instructions                               |
| `runtime.cgocall` hot                                                                            | See cgo in the I/O section                                                                                                         |

```go
type counters struct {
	hits   atomic.Int64
	_      [56]byte // keep hits and misses on separate 64-byte cache lines
	misses atomic.Int64
}
```

- Apply cache-line padding, loop unrolling, struct-of-arrays, and `unsafe` only with a benchmark that shows the gain, and keep the benchmark in the repository.
- The compiler does not vectorize loops. Explicit SIMD needs assembly or the `simd/archsimd` package, which is experimental (Go 1.26+, `GOEXPERIMENT=simd`), outside the compatibility promise, and must not appear in a public API. Consider it only when a numeric inner loop is above roughly 20% of CPU. Keep a pure Go fallback behind a build tag or a CPU feature check.

## I/O and networking

| Signal                                                                                    | Fix                                                                                                    |
| ----------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------ |
| Goroutines waiting for an HTTP client connection; many new connections and TLS handshakes | One shared `http.Client`; raise `MaxIdleConnsPerHost` (default 2) to the expected concurrency per host |
| Connections not reused                                                                    | Read the response body to the end and close it                                                         |
| Calls that hang forever                                                                   | Timeouts on client, transport, and server; a context deadline per request                              |
| `io.ReadAll`, `bytes.Buffer.Grow`, or `json.Unmarshal` large in `inuse_space`             | Stream: `io.Copy`, `bufio.Scanner`, `json.NewDecoder`                                                  |
| Many small `read` or `write` syscalls                                                     | `bufio.Reader` and `bufio.Writer`; `Flush` before closing and check its error                          |
| N round trips for N items                                                                 | Batch: multi-row statements, bulk endpoints, pipelining                                                |
| `encoding/json` reflection dominates CPU                                                  | Options below                                                                                          |
| `runtime.cgocall` per element                                                             | Cross into C once per batch, or use the pure Go equivalent                                             |
| Stages each saturating a different resource (CPU, disk, network) run one after another    | Run the stages concurrently, connected by bounded channels                                             |

HTTP client for service-to-service calls. Create it once and share it; it is safe for concurrent use:

```go
var apiClient = &http.Client{
	Timeout: 30 * time.Second,
	Transport: &http.Transport{
		Proxy:                 http.ProxyFromEnvironment,
		MaxIdleConns:          100,
		MaxIdleConnsPerHost:   20, // default is 2
		MaxConnsPerHost:       50, // 0 means unlimited
		IdleConnTimeout:       90 * time.Second,
		TLSHandshakeTimeout:   5 * time.Second,
		ResponseHeaderTimeout: 10 * time.Second,
	},
}
```

A hand-built `http.Transport` starts from zero values, so it drops the defaults of `http.DefaultTransport` (proxy from environment, dial timeouts, HTTP/2). Either set what you need as above, or start from `http.DefaultTransport.(*http.Transport).Clone()` and change the pool fields.

```go
defer func() {
	_, _ = io.Copy(io.Discard, resp.Body) // drain so that the connection returns to the pool
	_ = resp.Body.Close()
}()
```

Cap the drain with `io.LimitReader` when the peer is untrusted.

- `http.Server` has no timeouts by default. Set `ReadHeaderTimeout`, `ReadTimeout`, `WriteTimeout`, and `IdleTimeout`.
- `io.ReadAll` is fine for payloads with a small, known bound. Enforce the bound with `io.LimitReader` or `http.MaxBytesReader`.
- Streaming a JSON array: read the opening token with `dec.Token()`, then loop `for dec.More() { dec.Decode(&item) }`.
- Batching from a channel: collect up to N items or until a ticker fires, flush, reuse the slice with `batch[:0]`, and flush the remainder when the channel closes or the context ends.
- Concurrent pipeline stages pay off only when the stages saturate different resources and ordering does not matter. Otherwise a sequential loop with batching is simpler and as fast.
- Each cgo call costs on the order of 50 to 100 ns, pins the goroutine to an OS thread for its duration, and blocks inlining at the boundary.

JSON, in order of preference:

1. Avoid the work: decode once, do not re-marshal per request, cache encoded responses that do not change.
2. Stream with `json.NewDecoder` and `json.NewEncoder` instead of building the whole document in memory.
3. Hand-written `MarshalJSON` and `UnmarshalJSON`, or `AppendXxx` encoders, for the few types on the hot path.
4. `encoding/json/v2` (enabled by default in Go 1.27+; behind `GOEXPERIMENT=jsonv2` in Go 1.25 and 1.26). It is stricter than v1: it rejects duplicate object names and invalid UTF-8, so run the tests against real payloads before switching.
5. A third-party encoder or code generator only when the project already uses one or the user asks for it, and a benchmark on real payloads shows the gain.

## Caching and work avoidance

| Signal                                                                    | Fix                                                                                                                                     |
| ------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| `regexp.MustCompile` or `regexp.Compile` in a hot function                | Compile once in a package-level `var`; a `*regexp.Regexp` is safe for concurrent use. Use `regexp.Compile` for patterns from user input |
| `template.Parse*` per request                                             | Parse once at startup with `template.Must`                                                                                              |
| `slices.Contains` or `slices.Index` inside a loop over another collection | Build a `map[T]struct{}` once, then look up                                                                                             |
| Nested loops matching two collections                                     | Index one side in a map, or sort once and use `slices.BinarySearch`                                                                     |
| Repeated min, max, or rank queries over the same data                     | Sort once, or keep a heap                                                                                                               |
| Loop keeps running after the answer is known                              | Return or `break` on the first match                                                                                                    |
| Pure function over a small input domain, hot                              | Precomputed lookup table in a package-level array                                                                                       |
| The same value recomputed on every call                                   | Compute once: a package-level `var`, `sync.Once`, `sync.OnceValue`, or a struct field set in the constructor                            |
| Many goroutines fetch the same key at the same moment after a cache miss  | `singleflight.Group` from `golang.org/x/sync/singleflight`                                                                              |
| The same slow fetch repeated across requests                              | A bounded cache with expiry                                                                                                             |

Cache rules:

- Default to the smallest thing that works: a map guarded by `sync.RWMutex`, or `sync.Map` for keys written once and read many times. Add a size bound and an eviction rule before it ships; an unbounded cache is a memory leak.
- For LRU eviction, a map plus `container/list` is enough at moderate size and rate.
- Use a third-party cache library only when the project already depends on one or the user asks for it, or when a profile shows the simple cache itself is the bottleneck (lock contention or GC cost at millions of entries).
- Decide the invalidation rule and the staleness the caller can accept before writing the cache. State both in a comment.
- Never cache errors or per-user data under a shared key without deciding that on purpose.

Cache with duplicate suppression:

```go
type Loader struct {
	mu    sync.RWMutex
	items map[string]Item // bounded and evicted elsewhere
	group singleflight.Group
}

func (l *Loader) Load(ctx context.Context, key string) (Item, error) {
	l.mu.RLock()
	it, ok := l.items[key]
	l.mu.RUnlock()
	if ok {
		return it, nil
	}
	v, err, _ := l.group.Do(key, func() (any, error) {
		it, err := fetch(ctx, key)
		if err != nil {
			return nil, err
		}
		l.mu.Lock()
		l.items[key] = it
		l.mu.Unlock()
		return it, nil
	})
	if err != nil {
		return Item{}, fmt.Errorf("load %q: %w", key, err)
	}
	return v.(Item), nil
}
```

The shared call runs with the first caller's context. If that caller cancels, every waiter gets the cancellation error. Use `DoChan` with a `select` on each caller's `ctx.Done()`, and run the fetch on a context that is not tied to one request, when that matters.

## Runtime and GC tuning

Tune the runtime after reducing allocations. Knobs manage the symptom; fewer allocations remove the cause. The defaults are right for most programs.

| Signal                                                                       | Setting                                                                                                  |
| ---------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------- |
| Container OOM-killed although the live heap is well under the limit          | `GOMEMLIMIT` at 80 to 90% of the container memory limit, leaving room for non-heap memory                |
| GC CPU share high and memory to spare                                        | Raise `GOGC` (for example 200); with `GOMEMLIMIT` set as a ceiling                                       |
| Memory footprint matters more than CPU                                       | Lower `GOGC` (for example 50)                                                                            |
| Small live heap with a high allocation rate causes many GC cycles per second | `GOMEMLIMIT` plus a high `GOGC`, or `GOGC=off` with `GOMEMLIMIT` so that the GC runs only near the limit |
| Scheduler latency or CPU throttling in a container                           | Check `runtime.GOMAXPROCS(0)` against the CPU limit                                                      |

- `GOGC` (default 100) starts a cycle when the heap has grown by that percentage over the live heap left by the previous cycle. Higher means fewer cycles and more memory.
- `GOMEMLIMIT` (Go 1.19+) is a soft limit on memory managed by the Go runtime, with a unit suffix: `GOMEMLIMIT=450MiB`. It does not include cgo allocations or memory mapped outside the runtime.
- A limit set close to the live heap makes the GC run continuously (a death spiral in CPU). If the live heap approaches the limit, the fix is more memory or less retention, not a tighter limit.
- In code: `debug.SetGCPercent` and `debug.SetMemoryLimit`. Prefer the environment variables so that operators can change them without a rebuild.
- Do not use a heap ballast; `GOMEMLIMIT` replaces it. Do not call `runtime.GC()` or `debug.FreeOSMemory()` on a schedule.
- GOMAXPROCS: with Go 1.25+ and a `go` directive of 1.25 or later in `go.mod`, the runtime sets it from the cgroup CPU limit on Linux and updates it when the limit changes. No dependency is needed for container awareness. Override with the `GOMAXPROCS` environment variable; `GODEBUG=containermaxprocs=0` disables the cgroup-based default and `GODEBUG=updatemaxprocs=0` disables the periodic updates. A fractional limit is rounded up, so some throttling under a tight quota remains possible.
- Profile-guided optimization is the cheapest CPU gain for a deployed service with a representative profile: commit `default.pgo` in the main package.

## Review checklist

Apply these to code on a hot path or in a service under load. They are not style rules for all code.

- [ ] Is there a benchmark or profile behind each optimization, and a `benchstat` result for the change?
- [ ] Slices and maps sized up front where the size is known.
- [ ] No per-call `regexp.MustCompile`, `template.Parse`, or other compile-once work.
- [ ] No `fmt.Sprintf`, reflection, or `any` boxing in the innermost loop.
- [ ] No formatting done before a log level check.
- [ ] HTTP clients shared, with tuned transport and timeouts; response bodies drained and closed.
- [ ] Large payloads streamed, not buffered whole; unbounded `io.ReadAll` absent.
- [ ] File and network writes buffered and flushed.
- [ ] N+1 round trips replaced by batches.
- [ ] Caches bounded, with a stated invalidation rule; concurrent misses collapsed.
- [ ] Subslices and substrings of large buffers copied before being retained.
- [ ] No panic and recover as control flow.
- [ ] `GOMEMLIMIT` set for containerized services.
- [ ] Each optimization that hurts readability has a comment that says why.

## Related

- `references/benchmarking.md`: measuring before and after.
- `references/profiling.md`: finding the hotspot; escape analysis, inlining, PGO workflow.
- `references/data-structures.md`: slices, maps, strings.
- `references/concurrency.md`: worker pools, lock contention, `sync` primitives.
- `references/database.md`: connection pool and batch statements.
- `references/safety.md`: slice aliasing and other hazards of buffer reuse.
- `references/observability.md`: production metrics and continuous profiling.

## Sources

- GC guide: <https://go.dev/doc/gc-guide>
- Profile-guided optimization: <https://go.dev/doc/pgo>
- Container-aware GOMAXPROCS: <https://go.dev/blog/container-aware-gomaxprocs>
