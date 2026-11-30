# samber/hot

Use `github.com/samber/hot` only when the project already imports it or the user asks for it; otherwise prefer the standard library (a `map` guarded by `sync.RWMutex`, `sync.Map`, `sync.OnceValue`, or `golang.org/x/sync/singleflight`). This file covers the in-memory cache builder API, how to choose an eviction algorithm, TTL, jitter, stale-while-revalidate and loaders, production patterns and metrics.

## Contents

- [Do you need a cache library](#do-you-need-a-cache-library)
- [Building a cache](#building-a-cache)
- [Builder options](#builder-options)
- [Choosing an eviction algorithm](#choosing-an-eviction-algorithm)
- [Capacity](#capacity)
- [Reading and writing](#reading-and-writing)
- [Loaders](#loaders)
- [TTL, jitter and stale-while-revalidate](#ttl-jitter-and-stale-while-revalidate)
- [Negative caching](#negative-caching)
- [Mutable values](#mutable-values)
- [Sharding and locking](#sharding-and-locking)
- [Metrics](#metrics)
- [Pitfalls](#pitfalls)
- [Review checklist](#review-checklist)
- [Related](#related)
- [Sources](#sources)

## Do you need a cache library

| Need                                                                                                | Use                                                                              |
| --------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------- |
| Compute a value once                                                                                | `sync.OnceValue`, `sync.OnceValues`                                              |
| Small, fixed or slowly growing key set, no expiry                                                   | `map` with `sync.RWMutex`                                                        |
| Collapse concurrent identical calls, no storage                                                     | `golang.org/x/sync/singleflight`                                                 |
| Bounded size with eviction, per-entry TTL, read-through loading, negative caching, hit-rate metrics | A cache library. `hot` when the project has it                                   |
| Shared across processes or must survive restarts                                                    | An external store (Redis, Memcached), possibly with an in-process cache in front |

A cache is a correctness risk (stale data, invalidation) and a memory commitment. Add one only for a measured cost: a slow or rate-limited dependency on a hot path.

Vetting notes: `hot`'s `go.mod` declares Go 1.22 and requires `github.com/prometheus/client_golang` whether or not metrics are enabled, plus a size-estimation and a singleflight module.

## Building a cache

```go
cache := hot.NewHotCache[string, *User](hot.WTinyLFU, 10_000).
	WithTTL(5*time.Minute).
	WithJitter(0.1, 30*time.Second).
	WithLoaders(loadUsers).
	WithJanitor().
	Build()
defer cache.StopJanitor()

user, found, err := cache.Get("user:123")
```

`NewHotCache[K, V](algorithm, capacity)` returns a `HotCacheConfig[K, V]` value; every `With...` method returns a modified copy, and `Build()` returns `*HotCache[K, V]`. Invalid options panic at build time, so construct caches during start-up, not per request.

## Builder options

| Option                                                    | Effect                                                                                                    | Constraint                                                                               |
| --------------------------------------------------------- | --------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------- |
| `WithTTL(d)`                                              | Default lifetime of an entry                                                                              | `d > 0`                                                                                  |
| `WithJitter(lambda, upperBound)`                          | Randomises each entry's TTL (exponential distribution) so entries written together do not expire together | Both must be non-zero to take effect                                                     |
| `WithJanitor()`                                           | Background goroutine that removes expired entries; it ticks once per TTL                                  | Needs `WithTTL`. Not with `WithoutLocking()`. Stop it with `StopJanitor()`               |
| `WithLoaders(loaders...)`                                 | Read-through loading on a miss                                                                            | See [Loaders](#loaders)                                                                  |
| `WithRevalidation(stale, loaders...)`                     | Serve expired entries for a further `stale` period while refreshing in the background                     | Loaders optional; without them the default loaders are used                              |
| `WithRevalidationErrorPolicy(p)`                          | `hot.DropOnError` (default) or `hot.KeepOnError`                                                          |                                                                                          |
| `WithMissingCache(algorithm, capacity)`                   | Separate cache of keys known not to exist                                                                 |                                                                                          |
| `WithMissingSharedCache()`                                | Store missing keys in the main cache                                                                      | Uses main capacity                                                                       |
| `WithSharding(n, hasher)`                                 | `n` independent shards chosen by `hasher(key) uint64`                                                     | `n > 1`                                                                                  |
| `WithCopyOnRead(func(V) V)`, `WithCopyOnWrite(func(V) V)` | Clone values leaving or entering the cache                                                                |                                                                                          |
| `WithEvictionCallback(fn)`                                | `fn(reason, key, value)`; reason is `capacity`, `ttl`, `manual` or `stale`                                | Runs synchronously under cache operations: keep it fast, do not call back into the cache |
| `WithWarmUp(fn)`, `WithWarmUpWithTimeout(d, fn)`          | Preload at `Build()`; `fn` returns `(values map[K]V, missing []K, err error)`                             | The error is discarded by `Build()`                                                      |
| `WithPrometheusMetrics(name)`                             | Collect metrics labelled with the cache name                                                              | Name must be non-empty; register the cache                                               |
| `WithoutLocking()`                                        | No mutex                                                                                                  | Single-goroutine use only                                                                |

## Choosing an eviction algorithm

Default to `hot.WTinyLFU`. Change it only when the measured hit rate misses the target and the access pattern clearly matches another row.

| Constant       | Keeps                                                                    | Best for                                                          | Avoid when                                                  |
| -------------- | ------------------------------------------------------------------------ | ----------------------------------------------------------------- | ----------------------------------------------------------- |
| `hot.WTinyLFU` | Mix of recent and frequent, with frequency decay and an admission window | Unknown or mixed workloads                                        | Eviction order must be easy to explain                      |
| `hot.LRU`      | Most recently used                                                       | Recency-driven data: sessions, recent queries, short-lived tokens | Batch scans touch many cold keys and push out hot ones      |
| `hot.LFU`      | Most frequently used, no decay                                           | Stable popularity: reference data, DNS-like lookups               | Popularity shifts; yesterday's hot keys never leave         |
| `hot.TinyLFU`  | Frequent, with decay, admission filter                                   | Read-heavy with frequency bias and shifting popularity            | Write-heavy; admission adds work per write                  |
| `hot.ARC`      | Self-tunes between recency and frequency                                 | Patterns that alternate between the two                           | Memory is tight: ghost lists roughly double the bookkeeping |
| `hot.TwoQueue` | Promotes on second access                                                | Clear hot and cold split, many one-hit keys                       | Uniform access                                              |
| `hot.SIEVE`    | One visited bit per entry                                                | Scan resistance with very low overhead                            | Strongly skewed access, where the LFU family does better    |
| `hot.FIFO`     | Insertion order only                                                     | TTL-driven caches where eviction order does not matter            | Hit rate matters                                            |

|           | Scan resistance | Frequency awareness | Memory overhead | Throughput |
| --------- | --------------- | ------------------- | --------------- | ---------- |
| LRU       | None            | None                | Low             | High       |
| LFU       | None            | High, no decay      | Medium          | Medium     |
| TinyLFU   | Medium          | High, with decay    | Low             | Medium     |
| W-TinyLFU | High            | High, with decay    | Low             | Medium     |
| ARC       | High            | Medium              | High            | Medium     |
| TwoQueue  | Medium          | Medium              | Medium          | Medium     |
| SIEVE     | Medium          | None                | Very low        | High       |
| FIFO      | None            | None                | Very low        | Very high  |

Switching algorithm is a one-argument change, so measure with the default first. If the hit rate is low, raise capacity before changing algorithm.

## Capacity

Capacity is a number of entries, not bytes.

1. Estimate bytes per entry: key, value struct, everything the value points to (strings, slices, maps), plus about 100 bytes of bookkeeping.
2. Get the memory budget for this cache from the service's memory limit. Ask the user if it is not stated.
3. `capacity = budget / bytesPerEntry`, rounded down.

Example: 500-byte value + 50-byte key + 100 bytes overhead is about 650 bytes; a 256 MB budget gives about 390 000 entries.

- If the entry size is unknown, measure it: allocate N entries in a test and compare `runtime.ReadMemStats` before and after. Do not guess.
- Size for the working set, not the whole data set. A cache that holds everything is a map with overhead.
- Confirm with the hit rate and eviction metrics after deployment.

## Reading and writing

| Method                                                  | Returns                       | Behaviour                                                                  |
| ------------------------------------------------------- | ----------------------------- | -------------------------------------------------------------------------- |
| `Get(key)`                                              | `(V, bool, error)`            | Runs loaders on a miss. On loader failure: zero value, `false`, the error  |
| `GetWithLoaders(key, loaders...)`                       | `(V, bool, error)`            | Loaders for this call instead of the defaults                              |
| `GetMany(keys)`, `GetManyWithLoaders`                   | `(map[K]V, []K, error)`       | Found values, keys still missing, error                                    |
| `MustGet`, `MustGetMany`, `MustGet...WithLoaders`       | Without the error             | Panic on loader failure. Tests only                                        |
| `Peek(key)`, `PeekMany(keys)`                           | `(V, bool)`, `(map[K]V, []K)` | No loaders, no revalidation, no expiry check: may return an expired value  |
| `Has(key)`, `HasMany(keys)`                             | `bool`, `map[K]bool`          | No loaders                                                                 |
| `Set(key, v)`, `SetMany(map)`                           |                               | Default TTL                                                                |
| `SetWithTTL(key, v, ttl)`, `SetManyWithTTL(map, ttl)`   |                               | Per-call TTL                                                               |
| `SetMissing(key)`, `SetMissingMany(keys)`, `...WithTTL` |                               | Record that keys do not exist. Panics unless a missing cache is configured |
| `Delete(key)`, `DeleteMany(keys)`                       | `bool`, `map[K]bool`          |                                                                            |
| `Purge()`                                               |                               | Remove everything                                                          |
| `Keys()`, `Values()`, `All()`, `Range(func(K, V) bool)` |                               | Real values only; missing-key markers are excluded                         |
| `Len()`, `Capacity()`, `Algorithm()`                    |                               | `Capacity` and `Algorithm` return a pair: main cache, missing cache        |
| `WarmUp(fn)`                                            | `error`                       | Preload at run time                                                        |
| `Janitor()`, `StopJanitor()`                            |                               | Start and stop the cleanup goroutine                                       |

Always check all three results of `Get`. `found == false` with `err == nil` means the key does not exist; `err != nil` means the source failed and says nothing about existence.

```go
user, found, err := cache.Get(id)
if err != nil {
	return nil, fmt.Errorf("load user %d: %w", id, err)
}
if !found {
	return nil, ErrUserNotFound
}
```

## Loaders

```go
type Loader[K comparable, V any] func(keys []K) (found map[K]V, err error)
```

- A loader receives a batch of keys and returns only the keys it found. Omit keys that do not exist; do not return an error for "not found".
- Several loaders form a chain run in order. Each receives only the keys earlier loaders did not return (for example a remote cache, then the database). If two loaders return the same key, the later value wins.
- Any loader error aborts the chain and discards partial results.
- Concurrent `Get` calls for the same missing key share one loader call (built-in singleflight).
- The loader signature has no `context.Context`. A loader given to `WithLoaders` cannot see the caller's deadline or cancellation, so give the underlying call its own timeout. When the request context must apply, build the loader per call and pass it to `GetWithLoaders`:

```go
func (s *Store) User(ctx context.Context, id int64) (*User, error) {
	u, found, err := s.cache.GetWithLoaders(id, func(ids []int64) (map[int64]*User, error) {
		return s.db.UsersByID(ctx, ids)
	})
	if err != nil {
		return nil, fmt.Errorf("load user %d: %w", id, err)
	}
	if !found {
		return nil, ErrUserNotFound
	}
	return u, nil
}
```

  Because of singleflight, callers waiting on the same key share the first caller's context: if it is cancelled, they all receive its error.

- Use `GetMany` for batches so the loader issues one query instead of N.

## TTL, jitter and stale-while-revalidate

- Always set a TTL. Without one, entries leave only by eviction and stale data is served indefinitely.
- Without `WithJanitor()`, expired entries stay in memory until they are read or evicted. With it, call `StopJanitor()` on shutdown: the goroutine has no other stop condition.
- Entries written together expire together and stampede the loader. `WithJitter` spreads the expiry times.
- `WithRevalidation(stale, loaders...)` adds a second window after the TTL:

| Entry age            | `Get` behaviour                                   |
| -------------------- | ------------------------------------------------- |
| Up to TTL            | Fresh: returned directly                          |
| TTL to TTL + `stale` | Returned immediately; a background refresh starts |
| Beyond TTL + `stale` | Gone: `Get` blocks on the loader                  |

- Revalidation error policy: `hot.DropOnError` (the default) removes the entry when the refresh fails; `hot.KeepOnError` keeps serving the stale value until the hard expiry. Choose `KeepOnError` when stale data is better than none (configuration, catalogues); keep the default when correctness matters more than availability.
- Background refresh failures are not returned to any caller. Count them inside the loader.

## Negative caching

Without it, every lookup of a non-existent key reaches the source.

- `WithMissingCache(algorithm, capacity)`: a separate cache for missing keys with its own size. Preferred: a flood of unknown keys cannot evict real values.
- `WithMissingSharedCache()`: missing keys share the main cache and its capacity.
- With either enabled, keys the loaders did not return are remembered as missing, and `Get` returns `found == false` without calling the loaders again until the marker expires.
- When the key is created later, call `Set` (or `Delete`) for it, otherwise it stays "missing" until the marker expires. Give missing markers a shorter TTL with `SetMissingWithTTL` where that matters.

## Mutable values

The cache stores what it is given. With pointer, slice or map values, callers share one object: mutating a value read from the cache changes it for everyone, and is a data race.

- Prefer immutable values: store structs by value, or treat cached pointers as read-only by convention and document it.
- Otherwise clone at the boundary:

```go
cache := hot.NewHotCache[string, *User](hot.WTinyLFU, 10_000).
	WithTTL(5 * time.Minute).
	WithCopyOnRead(func(u *User) *User {
		c := *u
		return &c
	}).
	Build()
```

- `WithCopyOnRead` protects the cache from callers; `WithCopyOnWrite` protects it from the writer mutating the original after `Set`. A shallow copy does not protect nested slices and maps: clone those too.

## Sharding and locking

- A single cache uses one mutex. Add `WithSharding(n, hasher)` only when a mutex profile shows contention on it.
- Use a power of two near the number of cores (8, 16, 32); far more shards add overhead without benefit.
- The hasher must spread keys uniformly, for example FNV-1a over the key bytes via `hash/fnv`, or `hash/maphash`.
- Each shard is created with the full `capacity` argument, so total capacity is `n × capacity`. Divide the entry budget by `n` when passing it to `NewHotCache`, and confirm with `cache.Capacity()`.
- Eviction decisions are per shard, so the hit rate can drop slightly against one large cache.
- `WithoutLocking()` removes the mutex entirely. It is safe only when a single goroutine owns the cache and no janitor runs.

## Metrics

```go
cache := hot.NewHotCache[string, *User](hot.WTinyLFU, 10_000).
	WithTTL(5 * time.Minute).
	WithPrometheusMetrics("users_by_id").
	Build()

if err := registry.Register(cache); err != nil {
	return fmt.Errorf("register cache metrics: %w", err)
}
```

`*HotCache` implements `prometheus.Collector`. Series carry the labels `name` (the cache name), `mode` (main or missing cache) and, when sharded, `shard`.

| Metric                                                                                                                                                                                                                | Meaning                                          |
| --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------ |
| `hot_hit_total`, `hot_miss_total`                                                                                                                                                                                     | Lookups                                          |
| `hot_insertion_total`                                                                                                                                                                                                 | Writes                                           |
| `hot_eviction_total{reason}`                                                                                                                                                                                          | Removals by `capacity`, `ttl`, `manual`, `stale` |
| `hot_length`                                                                                                                                                                                                          | Current entry count                              |
| `hot_size_bytes`                                                                                                                                                                                                      | Estimated size of keys and values                |
| `hot_settings_capacity`, `hot_settings_ttl_seconds`, `hot_settings_stale_seconds`, `hot_settings_jitter_lambda`, `hot_settings_jitter_upper_bound_seconds`, `hot_settings_missing_capacity`, `hot_settings_algorithm` | Configuration, for dashboards                    |

```promql
# hit ratio
sum by (name) (rate(hot_hit_total[5m]))
  / (sum by (name) (rate(hot_hit_total[5m])) + sum by (name) (rate(hot_miss_total[5m])))

# evictions caused by lack of space
sum by (name) (rate(hot_eviction_total{reason="capacity"}[5m]))

# fill level
sum by (name) (hot_length) / sum by (name) (hot_settings_capacity)
```

| Signal                                                | Likely cause                                                      | Action                                               |
| ----------------------------------------------------- | ----------------------------------------------------------------- | ---------------------------------------------------- |
| Hit ratio low (below about 80% on a read-heavy cache) | Capacity under the working set, TTL too short, or wrong algorithm | Raise capacity, then TTL, then try another algorithm |
| High `capacity` eviction rate while full              | Working set exceeds capacity                                      | Raise capacity or narrow what is cached              |
| High `ttl` eviction rate with low hit ratio           | Entries expire before reuse                                       | Longer TTL or revalidation                           |
| Length far below capacity                             | Oversized                                                         | Reduce capacity                                      |

## Pitfalls

| Mistake                                                                   | Consequence                                                    | Fix                                                                     |
| ------------------------------------------------------------------------- | -------------------------------------------------------------- | ----------------------------------------------------------------------- |
| No TTL                                                                    | Stale data served until evicted                                | `WithTTL` on every cache                                                |
| `WithJanitor()` without `WithTTL`                                         | The janitor's ticker interval is the TTL: `Build()` panics     | Set the TTL first                                                       |
| Janitor never stopped                                                     | Goroutine leak, visible in tests                               | `defer cache.StopJanitor()` or stop it in the shutdown sequence         |
| `WithoutLocking()` with `WithJanitor()`                                   | Panic at `Build()`                                             | Choose one                                                              |
| `SetMissing...` without a missing cache                                   | Panic                                                          | `WithMissingCache` or `WithMissingSharedCache`                          |
| Checking only `found` from `Get`                                          | Loader failure treated as "does not exist"                     | Check `err` first                                                       |
| Loader returns an error for unknown keys                                  | Whole batch fails; nothing is negatively cached                | Omit unknown keys from the map                                          |
| Loader captures a request `ctx` at construction                           | Later calls use a cancelled context                            | Per-call loader with `GetWithLoaders`, or a loader with its own timeout |
| Relying on `WithWarmUp` success                                           | Its error is discarded at build time                           | Call `cache.WarmUp(fn)` after `Build()` and handle the error            |
| Sharding without dividing capacity                                        | Memory use is `n` times the intended budget                    | `capacity / n` per shard                                                |
| Mutating a value returned by `Get`                                        | Corrupts the cached object; data race                          | Immutable values, or `WithCopyOnRead`                                   |
| `Peek` used as a cheap `Get`                                              | Returns expired entries; never loads                           | `Get`                                                                   |
| Slow eviction callback                                                    | Blocks cache operations                                        | Hand work to a channel or goroutine with a stop condition               |
| Caching per-user or unbounded-key data with a large capacity "to be safe" | Memory growth up to capacity × entry size                      | Size from the budget                                                    |
| Caching errors or partial results as values                               | Failures persist for a full TTL                                | Cache only successful, complete values                                  |
| Building a cache inside a handler                                         | New empty cache per request, and a janitor goroutine each time | Build once at start-up and inject it                                    |
| Package-level cache variable                                              | Hidden shared state, hard to test                              | Field on the struct that uses it, passed in from `main`                 |

## Review checklist

- TTL set; janitor started and stopped; jitter set when many entries are written together.
- Capacity derived from a memory budget and entry size, and divided by the shard count.
- `Get` callers check `err`, then `found`.
- Loaders batch, omit unknown keys, and have a timeout or a per-call context.
- Negative caching enabled where unknown keys are common, with invalidation on create.
- Cached values are immutable or copied.
- Metrics registered; hit ratio and eviction reason are on a dashboard.
- Invalidation path exists for writes (`Delete` or `Set` after the source is updated).

## Related

`references/performance.md`, `references/concurrency.md`, `references/context.md`, `references/observability.md`, `references/database.md`, `references/data-structures.md`, `references/libraries.md`, `references/samber-ro.md`

## Sources

- <https://github.com/samber/hot>
- <https://pkg.go.dev/github.com/samber/hot>
