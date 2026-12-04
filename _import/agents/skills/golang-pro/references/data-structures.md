# Data structures

How to choose and use built-in and standard-library data structures: slices, maps, arrays, string builders, `container/*`, generic containers and pointer kinds, with the internals that affect cost. Read it when picking a structure, sizing or preallocating one, writing a generic container, or touching `unsafe` or `weak` pointers.

## Contents

- [Choosing a structure](#choosing-a-structure)
- [Slices](#slices)
- [Maps](#maps)
- [Arrays](#arrays)
- [Building strings and bytes](#building-strings-and-bytes)
- [Container packages](#container-packages)
- [Buffered I/O](#buffered-io)
- [Generic containers](#generic-containers)
- [Pointers](#pointers)
- [Copy semantics](#copy-semantics)
- [Review checklist](#review-checklist)
- [Related](#related)

## Choosing a structure

Default to a slice or a map. Reach for anything else only for the access pattern in the right-hand column.

| Need                                                                 | Use                                                                                    |
| -------------------------------------------------------------------- | -------------------------------------------------------------------------------------- |
| Ordered sequence, stack, append-mostly list                          | `[]T`                                                                                  |
| FIFO queue of modest size                                            | `[]T` (`append` to add, `q = q[1:]` to take); a buffered channel between goroutines    |
| Lookup by key                                                        | `map[K]V`                                                                              |
| Set                                                                  | `map[T]struct{}`                                                                       |
| Lookup by key plus stable order                                      | `map[K]V` and a `[]K` of keys, or a sorted `[]T` with `slices.BinarySearch`            |
| Small collection (up to a few dozen elements) searched by value      | `[]T` with `slices.Index` or `slices.Contains`; usually faster than a map at that size |
| Priority queue, top-K, timers                                        | `container/heap` over a slice                                                          |
| O(1) removal from the middle with a held reference (LRU list)        | `container/list`                                                                       |
| Fixed-size window over recent values                                 | `[]T` with a wrapping index; `container/ring` only when a linked ring is really wanted |
| Fixed size known at compile time, value semantics, usable as map key | `[N]T`                                                                                 |
| Bit flags                                                            | An unsigned integer type with constants; `math/bits` for counting                      |
| Canonical (interned) values                                          | `unique.Make` (Go 1.23+)                                                               |
| Cache that must not keep entries alive                               | `weak.Pointer[T]` (Go 1.24+)                                                           |
| Concurrent access                                                    | A mutex around a plain map or slice by default (see `references/concurrency.md`)       |

Third-party collection libraries (ordered maps, trees, deques, thread-safe sets) only when the project already depends on one or the standard library cannot express the structure.

## Slices

A slice is a three-word header (pointer, length, capacity) over a backing array. Assigning or passing a slice copies the header; the elements are shared. Aliasing hazards are in `references/safety.md`.

### Growth and preallocation

- When `append` exceeds capacity it allocates a larger array and copies everything: O(n) per growth, amortised O(1) per append. The growth factor is about 2x for small slices and falls towards 1.25x for large ones. The exact rule has changed between Go versions; never write code that depends on when a reallocation happens.
- Preallocate whenever the size is known or can be estimated:

```go
out := make([]Result, 0, len(in)) // append in the loop
out := make([]Result, len(in))    // or assign out[i] in the loop
s = slices.Grow(s, n)             // room for n more elements before a bulk append
```

- `make([]T, n)` followed by `append` is a common bug: the slice starts with `n` zero elements and the appended ones come after them. Use length 0 with a capacity, or index assignment.
- `slices.Clip(s)` drops unused capacity from the header (the next `append` copies). To release the memory of a large slice that shrank, copy it: `s = slices.Clone(s)`.
- `s = s[:0]` reuses the array for a new round of appends. `clear(s)` (Go 1.21+) zeroes the elements and keeps the length.

### The `slices` package

Prefer these (Go 1.21+ unless marked) to hand-written loops.

| Task     | Functions                                                                                                |
| -------- | -------------------------------------------------------------------------------------------------------- |
| Sort     | `Sort`, `SortFunc`, `SortStableFunc`, `IsSorted`; `Sorted(seq)` (1.23+)                                  |
| Search   | `Contains`, `Index`, `IndexFunc`, `BinarySearch`, `BinarySearchFunc` (sorted input only)                 |
| Change   | `Insert`, `Delete`, `DeleteFunc`, `Replace`, `Compact` (adjacent duplicates only: sort first), `Reverse` |
| Capacity | `Grow`, `Clip`                                                                                           |
| Create   | `Clone`, `Concat` (1.22+), `Repeat` (1.23+), `Chunk` (1.23+), `Collect(seq)` (1.23+)                     |
| Compare  | `Equal`, `EqualFunc`, `Compare`, `Min`, `Max`                                                            |

- `SortFunc` takes a three-way comparison; build it with `cmp.Compare` and, for several keys, `cmp.Or` (Go 1.22+). `sort.Slice` and `sort.Sort` are the older forms.
- Functions that change the length return the new slice. Assign the result.
- Which copy to use: `copy(dst, src)` into existing elements (it copies `min(len(dst), len(src))`, so an empty `dst` receives nothing); `append(dst, src...)` to extend; `slices.Clone(s)` for an independent copy; `s[:len(s):len(s)]` to hand out a view that cannot be appended into.

## Maps

- A map value is a pointer to a hash table. Assigning or passing it shares the table. The zero value is nil: reads work, writes panic.
- From Go 1.24 the runtime implements maps as Swiss tables (open addressing in groups of 8 slots). Descriptions of buckets with overflow chains refer to older releases. Nothing in the language depends on the layout: do not write code that does.
- Preallocate when the size is known: `make(map[K]V, n)` avoids repeated growth and rehashing while filling. There is no `cap` for maps.
- A map does not give memory back when entries are deleted. After a large temporary peak, copy the live entries into a new map and drop the old one. `clear(m)` (Go 1.21+) empties a map and keeps its allocation for reuse.
- Reading `m[k]` copies the value, and a struct value cannot be changed in place. For large or mutable values use `map[K]*V`; for small immutable values keep `map[K]V`, which gives the garbage collector fewer pointers to trace.
- Keys must be comparable: booleans, numbers, strings, pointers, channels, interfaces, and arrays or structs made only of those. Slices, maps and funcs cannot be keys. A struct key (`type key struct{ tenant, id string }`) is better than a concatenated string key. An interface-typed key panics at run time if the dynamic value is not comparable.
- A set is `map[T]struct{}`. `map[T]bool` is acceptable when `if seen[x]` reads better and the size is small.
- A missing key returns the zero value, which makes counters and grouping work without a check: `counts[k]++`, `groups[k] = append(groups[k], v)`.

The `maps` package:

| Function                | Purpose                                                 |
| ----------------------- | ------------------------------------------------------- |
| `Clone`, `Copy`         | Shallow copy; copy entries into an existing map (1.21+) |
| `Equal`, `EqualFunc`    | Compare (1.21+)                                         |
| `DeleteFunc`            | Remove entries that match (1.21+)                       |
| `Keys`, `Values`, `All` | Iterators (1.23+); order is random                      |
| `Collect`, `Insert`     | Build or fill a map from an `iter.Seq2` (1.23+)         |

`maps.Keys` returns an iterator, not a slice. For a sorted slice of keys: `slices.Sorted(maps.Keys(m))`; unsorted: `slices.Collect(maps.Keys(m))`.

## Arrays

- An array is a value: assignment, parameter passing and `range` copy all of it. Use arrays only for sizes fixed at compile time: digests (`[32]byte`), addresses, small fixed matrices, lookup tables.
- Arrays of comparable elements are comparable, so they work with `==` and as map keys: `map[[2]int]Cell`.
- Pass a large array as a slice (`a[:]`) or by pointer.
- Convert a slice to an array with `[N]T(s)` (Go 1.20+); it panics if `len(s) < N`.

## Building strings and bytes

| Use                                                              | When                                                                                                                  |
| ---------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------- |
| `+` or `fmt.Sprintf`                                             | A few parts, not in a loop                                                                                            |
| `strings.Join`                                                   | The parts are already in a slice                                                                                      |
| `strings.Builder`                                                | Building a string piece by piece. `String()` returns the result without a copy                                        |
| `bytes.Buffer`                                                   | You need an `io.Reader` and an `io.Writer`, byte-level edits, or a buffer to reuse through `Reset`. `String()` copies |
| `strconv.AppendInt` and other `Append*` functions, `fmt.Appendf` | Appending formatted values to a `[]byte` without intermediate strings                                                 |

- Call `Grow(n)` on either when the final size is known.
- A `strings.Builder` must not be copied after first use (it panics); pass `*strings.Builder`.
- Concatenating with `+=` in a loop is O(n²).
- `string(b)` and `[]byte(s)` copy. Keep data in one form through a hot path instead of converting back and forth. The choice between `string`, `[]byte` and `[]rune` is covered in `references/design-patterns.md`.

## Container packages

The `container/*` packages store `any` and predate generics. Wrap them in a small typed API so the type assertions stay in one place.

| Package          | Structure                          | Costs                                                                               | Use for                                                                                      |
| ---------------- | ---------------------------------- | ----------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------- |
| `container/heap` | Binary heap over your slice        | `Push`, `Pop`, `Fix`, `Remove` O(log n); `Init` O(n); peek `h[0]` O(1); search O(n) | Priority queues, top-K, scheduling by time, Dijkstra and A*                                  |
| `container/list` | Doubly linked list                 | Insert, remove and move at a held `*Element` O(1); index and search O(n)            | LRU order (map of key to `*Element` plus list), queues with frequent removal from the middle |
| `container/ring` | Circular linked list of fixed size | Step O(1)                                                                           | Rarely. A slice with `i = (i + 1) % len(buf)` is simpler, typed and faster                   |

- A linked list allocates one node per element and has poor cache locality. A slice wins unless elements are removed from the middle through held references. Benchmark before choosing a list.
- `container/heap` rules that are easy to get wrong:
  - Call `heap.Push(&h, x)` and `heap.Pop(&h)`. The `Push` and `Pop` methods you write are callbacks for the package: they only append and remove the last element.
  - `Push` and `Pop` need pointer receivers because they change the length; `Len`, `Less` and `Swap` can use value receivers.
  - `Less` defines a min-heap; reverse it for a max-heap.
  - After changing the priority of an element in place, call `heap.Fix(&h, i)`. Track each element's index in `Swap` if you need that.

```go
type entry[T any] struct {
	value T
	prio  int
}

type entries[T any] []entry[T]

func (h entries[T]) Len() int           { return len(h) }
func (h entries[T]) Less(i, j int) bool { return h[i].prio < h[j].prio }
func (h entries[T]) Swap(i, j int)      { h[i], h[j] = h[j], h[i] }

func (h *entries[T]) Push(x any) {
	*h = append(*h, x.(entry[T])) //nolint:errcheck // heap passes back only what PQ.Push gave it
}

func (h *entries[T]) Pop() any {
	old := *h
	n := len(old) - 1
	e := old[n]
	old[n] = entry[T]{} // do not keep the value alive in the array
	*h = old[:n]
	return e
}

// PQ is a typed min-priority queue. The zero value is ready to use.
type PQ[T any] struct{ h entries[T] }

func (q *PQ[T]) Len() int { return len(q.h) }

func (q *PQ[T]) Push(v T, prio int) { heap.Push(&q.h, entry[T]{v, prio}) }

func (q *PQ[T]) Pop() (v T, ok bool) { //nolint:ireturn // T is a type parameter, not an interface
	if len(q.h) == 0 {
		return v, false
	}
	e, ok := heap.Pop(&q.h).(entry[T])
	return e.value, ok
}
```

## Buffered I/O

- Wrap a file or connection in `bufio.Reader` / `bufio.Writer` when the code does many small reads or writes; each unbuffered call is a system call. The default buffer is 4096 bytes; `NewReaderSize` and `NewWriterSize` set another size.
- A `bufio.Writer` holds data until the buffer fills or `Flush` is called. Call `Flush` before closing the underlying writer and check its error; a skipped or unchecked `Flush` loses data silently.
- `bufio.Scanner` stops with `bufio.ErrTooLong` on a token longer than 64 KiB. Call `Scanner.Buffer(buf, max)` before the first `Scan` for longer lines, and always check `Scanner.Err()` after the loop.
- Do not read from the underlying reader directly once a `bufio.Reader` wraps it; the buffer has already consumed data.

## Generic containers

Use the tightest constraint that the code needs.

| Constraint                                   | Allows                              | Use for                                      |
| -------------------------------------------- | ----------------------------------- | -------------------------------------------- |
| `any`                                        | Everything                          | Containers that only store and return values |
| `comparable`                                 | `==` and `!=`                       | Map keys, sets, deduplication                |
| `cmp.Ordered`                                | `<` on integers, floats and strings | Sorting, min and max, binary search          |
| An interface with methods                    | Your operations                     | Domain-specific containers                   |
| A union such as `~int \| ~int64 \| ~float64` | Operators on those types            | Numeric helpers                              |

- `~T` includes every type whose underlying type is `T`, so `~int` accepts `type UserID int`. Write constraints with `~` unless you mean exactly the predeclared type.
- For an ordering that is not the natural one, take a comparison function (`func(a, b T) int`, as `slices.SortFunc` does) instead of requiring a method.
- Methods cannot have their own type parameters. Put the operation in a package-level function (`func Map[T, U any](s Set[T], f func(T) U) Set[U]`).
- A generic type cannot return nil for `T`; return `(T, bool)` with `var zero T`.
- `ireturn` in the curated config reports every function whose result is a bare type parameter. Mark those with `//nolint:ireturn // T is a type parameter, not an interface`.
- Offer iteration as `iter.Seq[T]` or `iter.Seq2[K, V]` (Go 1.23+) so callers can use `for range` and the `slices` and `maps` collectors.

```go
// Set is a set of comparable values. Create one with make(Set[T]).
type Set[T comparable] map[T]struct{}

func (s Set[T]) Add(v T)          { s[v] = struct{}{} }
func (s Set[T]) Has(v T) bool     { _, ok := s[v]; return ok }
func (s Set[T]) All() iter.Seq[T] { return maps.Keys(s) }
```

Do not write generic code when:

- there is one concrete type today (write it concretely and generalise at the second use);
- the body would type-switch on `T` (that is an interface problem, or two functions);
- the behaviour differs per type and a method call expresses it (use an interface);
- the constraints become harder to read than the duplicated code.

## Pointers

| Kind                         | Use                                                                                             | Notes                                                               |
| ---------------------------- | ----------------------------------------------------------------------------------------------- | ------------------------------------------------------------------- |
| `*T`                         | Mutation through a call, sharing, large structs, types that must not be copied, "absent" as nil | The default. Zero value nil                                         |
| `weak.Pointer[T]` (Go 1.24+) | Caches and canonicalisation maps that must not keep their entries alive                         | `weak.Make(p)`; `Value()` returns nil after the object is collected |
| `unsafe.Pointer`             | Interop with C or system calls, reinterpreting memory in measured hot paths                     | Outside the type system; rules below                                |

- A pointer is not a free optimisation. A value that is returned by pointer or stored in an interface or a long-lived structure usually moves to the heap. Small structs are cheaper to pass and return by value. `go build -gcflags=-m ./...` prints the escape decisions; consult it only for code a profile marks as hot.
- `[]T` keeps elements contiguous and gives the collector nothing to trace when `T` has no pointers. `[]*T` costs one allocation per element. Choose `[]*T` when elements are shared, are mutated through other references, or must not be copied.
- A pointer to a slice element (`&s[i]`) goes stale when `append` reallocates the slice. Hold an index instead when the slice can grow.
- `&T{...}` to set fields; `new(T)` or `&T{}` for a zero value. Go 1.26+: `new(expr)` allocates a variable initialised to the value of `expr`, which removes the helper function for optional pointer fields (`Timeout: new(30 * time.Second)`).
- Pair a `weak.Pointer` with `runtime.AddCleanup` (Go 1.24+) to remove the map entry when the object is collected. Prefer `AddCleanup` to `runtime.SetFinalizer`: several cleanups per object are allowed, the function does not receive the object and so cannot resurrect it, and cycles do not block collection.

### `unsafe.Pointer`

Avoid it. When it is required, only the conversion patterns listed in the `unsafe` package documentation are valid, and `go vet` (`unsafeptr`) reports some misuse.

- Never keep a `uintptr` that came from a pointer in a variable. It is an integer: the collector does not see it, so the object can be freed or (for a stack object) moved before it is converted back. Arithmetic must happen in one expression, or better, with the helpers:

| Helper                                        | Since   | Replaces                                    |
| --------------------------------------------- | ------- | ------------------------------------------- |
| `unsafe.Add(p, n)`                            | Go 1.17 | `unsafe.Pointer(uintptr(p) + n)`            |
| `unsafe.Slice(p, n)`                          | Go 1.17 | Building a slice from `reflect.SliceHeader` |
| `unsafe.SliceData(s)`                         | Go 1.20 | `&s[0]` tricks, also valid for empty slices |
| `unsafe.String(p, n)`, `unsafe.StringData(s)` | Go 1.20 | `reflect.StringHeader` conversions          |

- `*(*U)(unsafe.Pointer(&t))` is valid only when `U` is no larger than `T` and the two share a memory layout. For float bits use `math.Float64bits`; for byte order use `encoding/binary`.
- A string made with `unsafe.String` from a byte slice shares its memory; changing the bytes afterwards breaks the immutability that the rest of the program assumes.
- Pass `uintptr(unsafe.Pointer(p))` to a system call only inside the call expression itself.
- Keep every `unsafe` use in one small, commented, tested file, and run those tests with `-race` and `-gcflags=all=-d=checkptr`.

## Copy semantics

| Type                      | Assignment copies                                          | Independent afterwards                                                                   |
| ------------------------- | ---------------------------------------------------------- | ---------------------------------------------------------------------------------------- |
| Numbers, `bool`, `string` | The value (strings are immutable, so sharing is invisible) | Yes                                                                                      |
| Array, struct             | Every element or field                                     | Yes, except through fields that are themselves slices, maps, pointers, channels or funcs |
| Slice                     | The header                                                 | No: `slices.Clone`                                                                       |
| Map                       | The reference                                              | No: `maps.Clone`                                                                         |
| Channel, func             | The reference                                              | No                                                                                       |
| `*T`                      | The address                                                | No                                                                                       |
| Interface                 | The (type, value) pair                                     | Depends on the dynamic type                                                              |

`Clone` is shallow: a cloned `[]*T` or `map[K][]V` still shares its elements.

## Review checklist

- Slices and maps filled in a loop of known size are preallocated; no `make([]T, n)` followed by `append`.
- `slices` and `maps` functions replace hand-written loops for sort, search, clone, equality and deletion, and their results are assigned.
- No code depends on capacity growth, map layout or map iteration order.
- A long-lived map that shrank a lot is rebuilt; a small slice kept from a large buffer is cloned.
- `container/list` and `container/ring` are justified by the access pattern, not by habit; heap callers use `heap.Push`/`heap.Pop` and `heap.Fix`.
- `bufio.Writer` is flushed and the error checked; `Scanner.Err()` is checked.
- Generic types use the tightest constraint and exist because there is more than one instantiation.
- No `uintptr` variable holds an address; `unsafe` is isolated and justified.

## Related

- `references/safety.md`: nil maps and slices, `append` aliasing, defensive copies, comparisons.
- `references/performance.md`: struct layout, allocation reduction, `sync.Pool`, when to optimise.
- `references/benchmarking.md`: measuring before choosing between structures.
- `references/concurrency.md`: channels, `sync.Map`, protecting shared structures.
- `references/structs-interfaces.md`: `any` versus type parameters, receivers, embedding.
- `references/design-patterns.md`: `string` versus `[]byte` versus `[]rune`, iterators, streaming.
- `references/modernize.md`: replacing older idioms with `slices`, `maps` and `iter`.
