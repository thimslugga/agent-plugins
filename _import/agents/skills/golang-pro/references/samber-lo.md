# samber/lo

Use `github.com/samber/lo` only when the project already imports it or the user asks for it; otherwise prefer the standard library (`slices`, `maps`, `iter`) or a plain loop. This file covers when `lo` earns its place, a map of its API, its sub-packages and the mistakes it invites.

## Contents

- [When lo is worth it](#when-lo-is-worth-it)
- [Standard library equivalents](#standard-library-equivalents)
- [Packages](#packages)
- [API map](#api-map)
- [Callback signatures](#callback-signatures)
- [Performance](#performance)
- [Pitfalls](#pitfalls)
- [Review checklist](#review-checklist)
- [Related](#related)
- [Sources](#sources)

## When lo is worth it

| Situation                                                                                                                         | Use                                                               |
| --------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------- |
| The stdlib has the operation (`Contains`, `Index`, `Sort`, `Max`, `Clone`, `Compact`, `Reverse`, keys of a map)                   | `slices` / `maps`                                                 |
| One transform, one filter, or a short accumulate                                                                                  | A `for` loop. It is as short as the closure and has no dependency |
| Project already uses `lo` and the operation is `GroupBy`, `KeyBy`, `Chunk`, `Uniq`, `Partition`, `FilterMap`, set algebra, tuples | `lo`                                                              |
| Lazy chain over a large or unbounded sequence                                                                                     | `iter.Seq` with range-over-func; `lo/it` if the project uses `lo` |
| Fan-out over I/O (HTTP, SQL)                                                                                                      | `golang.org/x/sync/errgroup` with a limit. Not `lo/parallel`      |
| Events arriving over time                                                                                                         | Channels, or `samber/ro` if the project uses it                   |
| Optional and result container types                                                                                               | Not `lo`; that is `samber/mo`                                     |

In a project that uses `lo`, follow its conventions, but still take the stdlib function when one exists. Do not add `lo` to a module for `Map` and `Filter` alone.

`lo` has no third-party dependencies and its `go.mod` declares Go 1.18.

## Standard library equivalents

Prefer the left column. The right column is what `lo` adds beyond it.

| Need                       | stdlib                                                                     | `lo` adds                                                    |
| -------------------------- | -------------------------------------------------------------------------- | ------------------------------------------------------------ |
| Membership                 | `slices.Contains`, `slices.ContainsFunc`                                   | `lo.Every`, `lo.Some`, `lo.None` (subset tests)              |
| Search                     | `slices.Index`, `slices.IndexFunc`, `slices.BinarySearch`                  | `lo.Find` returns `(T, bool)`; `lo.FindOrElse`               |
| Sort                       | `slices.Sort`, `slices.SortFunc`, `slices.SortStableFunc`, `slices.Sorted` | Nothing: `lo` has no sort                                    |
| Min, max                   | `min`, `max`, `slices.Min`, `slices.MaxFunc`                               | `lo.MinBy`, `lo.MaxBy`, `lo.MinIndex`                        |
| Copy                       | `slices.Clone`, `maps.Clone`                                               |                                                              |
| Remove adjacent duplicates | `slices.Compact` (after sorting)                                           | `lo.Uniq`, `lo.UniqBy` keep first occurrence without sorting |
| Reverse in place           | `slices.Reverse`                                                           |                                                              |
| Batches                    | `slices.Chunk` (iterator, Go 1.23+)                                        | `lo.Chunk` returns `[][]T`                                   |
| Concatenate                | `slices.Concat` (Go 1.22+)                                                 |                                                              |
| Map keys and values        | `slices.Collect(maps.Keys(m))`, `slices.Sorted(maps.Keys(m))`              | `lo.Keys(m...)` takes several maps                           |
| Delete map entries         | `maps.DeleteFunc` (in place)                                               | `lo.PickBy`, `lo.OmitBy` return a new map                    |
| First non-zero value       | `cmp.Or`                                                                   | `lo.Coalesce` returns `(T, bool)`                            |
| Conditional value          | `if` statement                                                             | `lo.Ternary` (see pitfalls)                                  |
| Pointer to a value         | `new(T)` then assign; `&v`                                                 | `lo.ToPtr(v)` for literals and call results                  |
| Generic `errors.As`        | `errors.AsType[T]` (Go 1.26+)                                              | `lo.ErrorsAs[T]`                                             |

`lo.Compact` is not `slices.Compact`: `lo.Compact` removes zero values; `slices.Compact` removes consecutive duplicates.

## Packages

| Import                          | Alias | Go    | Behaviour                                                                                              |
| ------------------------------- | ----- | ----- | ------------------------------------------------------------------------------------------------------ |
| `github.com/samber/lo`          | `lo`  | 1.18+ | Core. Returns new slices and maps; inputs are not modified (exceptions in pitfalls)                    |
| `github.com/samber/lo/parallel` | `lop` | 1.18+ | `Map`, `ForEach`, `Times`, `GroupBy`, `PartitionBy`. One goroutine per element, results in input order |
| `github.com/samber/lo/mutable`  | `lom` | 1.18+ | `Filter`, `FilterI`, `Map`, `MapI`, `Shuffle`, `Reverse`, `Fill`. Modify the argument in place         |
| `github.com/samber/lo/it`       | `loi` | 1.23+ | The core API over `iter.Seq` and `iter.Seq2`: lazy, no intermediate slices                             |

Start with `lo`. Move a call to another package only on evidence:

| Evidence                                                                                                                                                           | Move to                         |
| ------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------- |
| `go tool pprof -sample_index=alloc_objects` shows a `lo.Filter` or `lo.Map` call as a top allocator on a hot path, and the original slice is not needed afterwards | `lom`                           |
| CPU profile dominated by an expensive, pure, CPU-bound callback over a large slice (about 1000+ elements)                                                          | `lop`, or a bounded worker pool |
| Three or more chained transforms over a large input, or only the first few results are needed                                                                      | `loi`, or plain `iter.Seq`      |

## API map

Names only; check signatures with `go doc github.com/samber/lo.<Name>`. Most slice and map transforms also have an `Err` variant (`MapErr`, `FilterErr`, `ReduceErr`, `FlatMapErr`, `GroupByErr`, `UniqByErr`, `KeyByErr`, `MapValuesErr`, ...) whose callback returns an extra `error` and which stops at the first error.

| Category                 | Functions                                                                                                                                                                                                                                                                                                                        |
| ------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Transform                | `Map`, `FilterMap`, `FlatMap`, `UniqMap`, `Reduce`, `ReduceRight`, `ForEach`, `ForEachWhile`, `Times`, `Flatten`, `Concat`, `Interleave`, `Repeat`, `RepeatBy`, `Splice`, `Clone`                                                                                                                                                |
| Filter                   | `Filter`, `Reject`, `RejectMap`, `FilterReject` (both halves), `Compact`, `Without`, `WithoutBy`, `WithoutNth`                                                                                                                                                                                                                   |
| Group and index          | `GroupBy`, `GroupByMap`, `PartitionBy`, `KeyBy`, `SliceToMap` (alias `Associate`), `FilterSliceToMap`, `Keyify` (slice to `map[T]struct{}`), `CountValues`, `CountValuesBy`                                                                                                                                                      |
| Windows and slices       | `Chunk`, `Window`, `Sliding`, `Take`, `TakeWhile`, `TakeFilter`, `Drop`, `DropRight`, `DropWhile`, `DropRightWhile`, `DropByIndex`, `Subset`, `Slice` (bounds-safe), `Cut`, `CutPrefix`, `CutSuffix`, `Trim`, `TrimPrefix`, `TrimSuffix`                                                                                         |
| Search                   | `Find`, `FindOrElse`, `FindIndexOf`, `FindLastIndexOf`, `IndexOf`, `LastIndexOf`, `First`, `FirstOr`, `FirstOrEmpty`, `Last`, `LastOr`, `Nth`, `NthOr`, `Sample`, `Samples`                                                                                                                                                      |
| Predicates               | `Contains`, `ContainsBy`, `Every`, `EveryBy`, `Some`, `SomeBy`, `None`, `NoneBy`, `Count`, `CountBy`, `IsSorted`, `IsSortedBy`, `HasPrefix`, `HasSuffix`, `ElementsMatch`                                                                                                                                                        |
| Sets                     | `Uniq`, `UniqBy`, `Union`, `Intersect`, `IntersectBy`, `Difference` (returns both sides), `FindDuplicates`, `FindUniques`, `Replace`, `ReplaceAll`                                                                                                                                                                               |
| Maps                     | `Keys`, `UniqKeys`, `Values`, `UniqValues`, `HasKey`, `ValueOr`, `PickBy`, `PickByKeys`, `PickByValues`, `OmitBy`, `OmitByKeys`, `OmitByValues`, `MapKeys`, `MapValues`, `MapEntries`, `MapToSlice`, `FilterMapToSlice`, `Entries`, `FromEntries`, `Invert`, `Assign` (merge, last wins), `ChunkEntries`, `FindKey`, `FindKeyBy` |
| Math                     | `Range`, `RangeFrom`, `RangeWithSteps`, `Clamp`, `Sum`, `SumBy`, `Product`, `Mean`, `MeanBy`, `Mode`, `Min`, `MinBy`, `Max`, `MaxBy`, `MinIndex`, `MaxIndex`, `Earliest`, `Latest`                                                                                                                                               |
| Strings                  | `Substring` (rune-aware), `ChunkString`, `RuneLength`, `PascalCase`, `CamelCase`, `KebabCase`, `SnakeCase`, `Words`, `Capitalize`, `Ellipsis`, `RandomString`                                                                                                                                                                    |
| Tuples                   | `T2`..`T9`, `Unpack2`..`Unpack9`, `Zip2`..`Zip9`, `ZipBy2`.., `Unzip2`.., `CrossJoin2`.., `CrossJoinBy2`..                                                                                                                                                                                                                       |
| Conditionals             | `Ternary`, `TernaryF`, `If(...).ElseIf(...).Else(...)`, `IfF`, `Switch[T, R](v).Case(...).Default(...)`                                                                                                                                                                                                                          |
| Pointers and zero values | `ToPtr`, `FromPtr`, `FromPtrOr`, `EmptyableToPtr` (zero value becomes `nil`), `ToSlicePtr`, `FromSlicePtr`, `ToAnySlice`, `FromAnySlice`, `Empty[T]()`, `IsEmpty`, `IsNotEmpty`, `IsNil` (true for a typed nil inside an interface), `Coalesce`, `CoalesceOrEmpty`                                                               |
| Errors and panics        | `Must`, `Must0`..`Must6`, `Try`, `Try0`..`Try6`, `TryOr`, `TryCatch`, `TryWithErrorValue`, `Validate(ok, format, args...)`, `ErrorsAs[T]`                                                                                                                                                                                        |
| Retry and timing         | `Attempt`, `AttemptWithDelay`, `AttemptWhile`, `AttemptWhileWithDelay`, `NewDebounce`, `NewDebounceBy`, `NewThrottle`, `NewThrottleWithCount`, `NewThrottleBy`, `WaitFor`, `WaitForWithContext`, `Duration`, `Duration0`..`Duration10`                                                                                           |
| Concurrency              | `Async`, `Async0`..`Async6` (run in a goroutine, result on a channel), `Synchronize`, `NewTransaction`                                                                                                                                                                                                                           |
| Channels                 | `ChannelDispatcher`, `SliceToChannel`, `ChannelToSlice`, `Buffer`, `BufferWithContext`, `BufferWithTimeout`, `FanIn`, `FanOut`; `Generator` is deprecated in favour of `iter`                                                                                                                                                    |
| Functions                | `Partial`, `Partial1`..`Partial5`                                                                                                                                                                                                                                                                                                |

Patterns that are easy to get wrong by hand and read well with `lo`:

```go
byID := lo.KeyBy(users, func(u User) int { return u.ID })

activeByID := lo.FilterSliceToMap(users, func(u User) (int, User, bool) {
	return u.ID, u, u.Active
})

emails := lo.FilterMap(users, func(u User, _ int) (string, bool) {
	return u.Email, u.Email != ""
})

for _, batch := range lo.Chunk(ids, 500) {
	if err := insert(ctx, batch); err != nil {
		return err
	}
}
```

## Callback signatures

The shapes are not uniform; the compiler error on a mismatch is long and unhelpful.

| Function family                                                                                                                                    | Callback                                                                                              |
| -------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| `Map`, `Filter`, `Reject`, `FilterMap`, `FlatMap`, `ForEach`, `Reduce`                                                                             | Takes the item *and index*: `func(item T, index int) R`. `Reduce`: `func(agg R, item T, index int) R` |
| `Find`, `ContainsBy`, `EveryBy`, `SomeBy`, `GroupBy`, `KeyBy`, `UniqBy`, `PartitionBy`, `SliceToMap`, `CountBy`, `SumBy`, `TakeWhile`, `DropWhile` | Item only: `func(item T) K`                                                                           |
| `MapKeys`, `MapValues`                                                                                                                             | Value first: `func(value V, key K) R`                                                                 |
| `PickBy`, `OmitBy`, `MapEntries`, `MapToSlice`, `FilterKeys`, `FilterValues`                                                                       | Key first: `func(key K, value V) ...`                                                                 |
| `MinBy`, `MaxBy`                                                                                                                                   | Comparison `func(a, b T) bool`, not a key extractor                                                   |
| `lom.Filter`, `lom.Map`                                                                                                                            | Item only; `FilterI`, `MapI` add the index                                                            |
| `loi.Map`, `loi.Filter`                                                                                                                            | Item only, source is `iter.Seq[T]`; the `I` variants add the index                                    |
| `lop.Map`, `lop.ForEach`                                                                                                                           | Item and index, as in core                                                                            |

`loi` takes iterators, not slices. Wrap a slice with `slices.Values`:

```go
names := loi.Map(
	loi.Filter(slices.Values(users), func(u User) bool { return u.Active }),
	func(u User) string { return u.Name },
)
for name := range loi.Take(names, 10) {
	fmt.Println(name)
}
```

## Performance

- Each core call allocates its result. `lo.Map(lo.Filter(xs, f), g)` allocates twice and walks twice; a single loop or `lo.FilterMap` does it once.
- `lop` starts one goroutine per element with no limit. For 10 elements the overhead exceeds the work; for a million it creates a million goroutines. Use it only for CPU-bound callbacks on mid-sized inputs; otherwise use a worker pool or `errgroup.SetLimit`.
- `lop` callbacks run concurrently: they must not write shared state without synchronisation, and a panic in one crashes the process.
- `lom.Filter` reuses the backing array and returns the shortened slice: assign the result (`xs = lom.Filter(xs, keep)`). `lom.Map`, `lom.Shuffle`, `lom.Reverse` return nothing.
- `Uniq`, `GroupBy`, `Intersect` and `Difference` build a map internally: O(n) time and memory, and element types must be `comparable`.
- Measure before switching packages. Do not replace readable code with `lom` or `lop` on a guess.

## Pitfalls

| Mistake                                                        | Consequence                                                                                                               | Fix                                                                                 |
| -------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------- |
| Assuming every core function is non-mutating                   | `lo.Shuffle` and `lo.Reverse` mutate their argument (deprecated; they call `lom`). `lo.Fill` requires `Clonable` elements | Use `slices.Reverse` or `lom` explicitly; clone first if the original is needed     |
| `lo.Ternary(p != nil, p.Name, "")`                             | Both arguments are evaluated before the call: nil dereference                                                             | `if` statement, or `lo.TernaryF` with closures                                      |
| `lo.Must` in request or library code                           | Panics on error or `false`                                                                                                | Handle the error. `Must` is for tests, `init` and `main` setup with constant inputs |
| `lo.Try` around ordinary code                                  | Recovers every panic, including real bugs, and reduces it to a `bool`                                                     | Return errors; recover only at a goroutine or request boundary                      |
| `lo.Keys(m)` or `lo.Values(m)` used as ordered                 | Order is map iteration order, random per run                                                                              | `slices.Sorted(maps.Keys(m))`                                                       |
| `lo.Contains` on a large slice inside a loop                   | O(n·m)                                                                                                                    | Build a set once (`lo.Keyify` or a `map[T]struct{}`)                                |
| `lo.Find` result used without the `bool`                       | Zero value mistaken for a match                                                                                           | Check the second return value                                                       |
| `lo.Nth` with an out-of-range index                            | Returns an error, not a panic; easy to discard                                                                            | Check it, or use `NthOr`                                                            |
| `lo.Difference(a, b)` assigned to one variable                 | It returns two slices: in `a` not `b`, and in `b` not `a`                                                                 | Take both, or use `lo.Without(a, b...)`                                             |
| `lo.Subset(s, offset, length)` with an `int` length            | `length` is `uint`; negative `offset` counts from the end                                                                 | Convert explicitly                                                                  |
| `lo.Async` for work that can fail or be cancelled              | No context, no error path, goroutine has no stop condition                                                                | `errgroup` with `ctx`                                                               |
| `lo.Attempt` for network retries                               | No backoff growth, no jitter, no context                                                                                  | A loop with backoff, jitter and `ctx.Done()`                                        |
| `lo.NewDebounce`, `lo.NewThrottle` created and dropped         | Timers and state stay alive                                                                                               | Keep and call the returned cancel or reset function                                 |
| `lo.FanIn`, `lo.FanOut`, `lo.ChannelDispatcher`                | Start goroutines that end only when the upstream channel closes                                                           | Close the upstream on every exit path                                               |
| Deeply nested `lo` calls                                       | Reads inside-out                                                                                                          | Named intermediate variables, or a loop                                             |
| `MapErr` callback doing I/O per element                        | Sequential, and partial results are discarded on error                                                                    | Batch the I/O, or `errgroup`                                                        |
| `lo` helper in an exported signature (`lo.Tuple2`, `lo.Entry`) | Leaks the dependency into the package's API                                                                               | Return named struct types                                                           |

## Review checklist

- Is each `lo` call something the stdlib cannot do in one call? If not, replace it.
- Would a three-line loop be clearer than the closure? If yes, write the loop.
- Any `lo.Must`, `lo.Try` or `lo.Ternary` with a dereference in non-test code?
- Any `lop` call on I/O, on a tiny slice, or with a callback that touches shared state?
- Any `lom` call where the caller still uses the original slice?
- Are results that depend on map order sorted before use or comparison?

## Related

`references/data-structures.md`, `references/modernize.md`, `references/performance.md`, `references/concurrency.md`, `references/libraries.md`, `references/samber-mo.md`, `references/samber-ro.md`

## Sources

- <https://github.com/samber/lo>
- <https://pkg.go.dev/github.com/samber/lo>
