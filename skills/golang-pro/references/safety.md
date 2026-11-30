# Safety

Defensive coding against accidental bugs: nil panics, typed-nil interfaces, slice and map aliasing, loop and `defer` pitfalls, silent numeric truncation and unsafe zero values. Read it when code panics or corrupts data without an attacker involved, and when reviewing code that handles nil, shared slices or maps, numeric conversions or resources in loops.

## Contents

- [Nil](#nil)
- [Type assertions](#type-assertions)
- [Slice aliasing](#slice-aliasing)
- [Defensive copies](#defensive-copies)
- [Loops and range](#loops-and-range)
- [Maps](#maps)
- [Comparisons](#comparisons)
- [Numeric conversions and arithmetic](#numeric-conversions-and-arithmetic)
- [Defer and resources](#defer-and-resources)
- [Initialisation](#initialisation)
- [What the linters catch](#what-the-linters-catch)
- [Review checklist](#review-checklist)
- [Related](#related)

## Nil

### Typed nil in an interface

An interface value is nil only when both its type and its value are nil. A nil pointer stored in an interface gives a non-nil interface.

```go
// Bad: returns a non-nil error even when p is nil.
func validate(s string) error {
	var p *ValidationError
	if s == "" {
		p = &ValidationError{Field: "name"}
	}
	return p
}

// Good: return the untyped nil on the success path.
func validate(s string) error {
	if s == "" {
		return &ValidationError{Field: "name"}
	}
	return nil
}
```

- Functions that return an interface (`error`, `http.Handler`, `io.Reader`) return the literal `nil` for "nothing". Never declare a typed pointer and return it through the interface.
- Declare results as `error`, not as `*MyError`: a concrete nil pointer result turns into a non-nil `error` at the first assignment in the caller.
- Before passing an optional dependency held as a pointer to a function that takes an interface, check the pointer: `if logger != nil { opts.Logger = logger }`. `opts.Logger = logger` with a nil `*Logger` defeats every later `!= nil` check.
- `errors.Is(err, nil)` does not detect a typed nil. Fix the function that produces it.

### Nil maps, slices and channels

| Nil value | Read                     | Write          | `len` | `range`        | Also                                                                                 |
| --------- | ------------------------ | -------------- | ----- | -------------- | ------------------------------------------------------------------------------------ |
| Map       | Zero value, `ok` false   | **panic**      | 0     | No iterations  | `delete` is a no-op                                                                  |
| Slice     | Index panics             | Index panics   | 0     | No iterations  | `append` works; `encoding/json` encodes it as `null`, an empty non-nil slice as `[]` |
| Channel   | Blocks forever           | Blocks forever | 0     | Blocks forever | `close` panics; a nil channel disables its `select` case                             |
| Pointer   | **panic** on dereference | **panic**      | n/a   | n/a            | Method call works until the method dereferences the receiver                         |
| Func      | **panic** on call        | n/a            | n/a   | n/a            |                                                                                      |

- Initialise a map before the first write: `make(map[K]V)`, a literal, or lazy initialisation in the method that writes.
- Prefer `var s []T` and `append`; a nil slice needs no special handling. Use `[]T{}` or `make([]T, 0)` only when the difference is visible, for example a JSON API that must send `[]`.
- Test emptiness with `len(s) == 0`, not `s == nil`.

### Nil receivers and function values

- A method on a nil pointer runs until it dereferences the receiver. Do not design callers to rely on this. Guard with `if x == nil { return }` only when nil is a documented valid state (an optional component); otherwise let it panic, because a nil receiver is a bug in the caller.
- Check pointers that come from outside the package (decoded input, lookups that can miss, optional fields) before use. Do not re-check pointers that your own constructor guarantees.
- Calling a nil `func` value panics. For an optional callback either check it at the call site or set a no-op default in the constructor (`onDone: func(string) {}`), not both.
- A map lookup that misses returns the zero value. For `map[K]*V` that is a nil pointer: use `v, ok := m[k]` before dereferencing.

### Nil and type parameters

- `v == nil` does not compile for an unconstrained `T`. Take `*T`, or compare with the zero value under `comparable` (`var zero T; v == zero`), which means nil for pointers and `0` or `""` for other types.
- A generic function that returns `T` cannot return nil; return `(T, bool)` or `(T, error)` with `var zero T`.

## Type assertions

- Use the two-result form `v, ok := x.(T)`; the one-result form panics on a mismatch. `errcheck` (`check-type-assertions: true`) reports the one-result form.
- With `reflect`, Go 1.25+: `reflect.TypeAssert[T](v)` returns `(T, bool)` and replaces `v.Interface().(T)`.
- Prefer a type parameter to `any` when the set of types is known, so the compiler finds the mismatch.

## Slice aliasing

A slice is a header (pointer, length, capacity) over a backing array. Assigning, passing or reslicing copies the header only.

`append` writes into the existing backing array when capacity allows, so two slices that came from the same array can overwrite each other:

```go
a := make([]int, 3, 5)
b := append(a, 4)
c := append(a, 5) // overwrites b[3]: b and c share the array

d := append(a[:len(a):len(a)], 5) // full slice expression: cap == len, append must copy
e := append(slices.Clone(a), 5)   // or copy first
```

- Never append to a slice you received and keep both the argument and the result alive, unless you clip it (`s[:len(s):len(s)]` or `slices.Clip(s)`) or clone it first.
- Always use the result of `append`: `s = append(s, x)`. A function that appends to a slice parameter must return the new slice; the caller's header does not change.
- A subslice keeps the whole backing array alive. When keeping a small piece of a large buffer, copy it: `slices.Clone(data[:64])`. The same holds for a substring of a large string (`strings.Clone`).
- `slices.Delete`, `DeleteFunc`, `Compact` and `Insert` return a new header: assign the result (`s = slices.DeleteFunc(s, drop)`). Other slices that alias the same array see the shifted elements; from Go 1.22 the removing functions also zero the vacated tail.
- Removing from a slice of pointers by hand (`s = s[:n]`, `append(s[:i], s[i+1:]...)`) leaves the dropped pointers in the array and keeps their targets alive. Use `slices.Delete`, or `clear` the tail.
- `bytes.Buffer.Bytes()`, `bufio.Scanner.Bytes()` and similar return views that are valid only until the next call. Clone to keep.

## Defensive copies

Copy at the boundary of a type that owns a slice or map, in both directions.

```go
type Config struct{ hosts []string }

func NewConfig(hosts []string) *Config { return &Config{hosts: slices.Clone(hosts)} }

func (c *Config) Hosts() []string { return slices.Clone(c.hosts) }
```

- An exported slice or map field, or a getter that returns the internal one, lets callers mutate your state and break invariants (and race with you).
- `slices.Clone` and `maps.Clone` (Go 1.21+) are the default. They return nil for nil input and they are shallow: elements that are pointers, slices or maps are still shared. Deep-copy by hand when the elements are mutable.
- Copying a struct value copies its slice, map and pointer fields as references. `b := a` does not give an independent `b` when `a` has such fields.
- Skip the copy only where a profile shows it matters, and then document that the caller must not modify the result. Returning an iterator (`iter.Seq[T]`, Go 1.23+) gives read access without a copy.
- Package-level slices and maps used as constants (`var validKinds = []string{...}`) are mutable by anyone in the package. Keep them unexported and never hand them out directly.

## Loops and range

- The loop variable is a copy. `for _, v := range items { v.Done = true }` changes nothing in `items`; use `items[i].Done = true`, or iterate over a slice of pointers.
- The range expression is evaluated once. Appending to the slice inside the loop does not extend the iteration. Ranging over an array (not a slice) copies the whole array first.
- Go 1.22+ creates a new loop variable for each iteration, so closures and `&v` are safe. This depends on the `go` directive in `go.mod`: a module that declares `go 1.21` or lower still shares one variable. `copyloopvar` reports the now redundant `v := v`.
- `&v` in a range loop points to the copy, not to the element. To point into the slice use `&items[i]`. That pointer becomes stale when the slice later reallocates on `append`.
- Deleting from a slice while ranging over it forwards skips elements. Use `slices.DeleteFunc(items, drop)`, or iterate backwards by index.
- `for i := range n` (Go 1.22+) replaces the three-clause counter loop; `intrange` reports the old form.

## Maps

- Iteration order is random. Never depend on it in output, tests, hashes or anything compared across runs. For a fixed order: `for _, k := range slices.Sorted(maps.Keys(m))` (Go 1.23+).
- Deleting entries during `range` is safe. Entries added during `range` may or may not be visited.
- A map must not be read and written concurrently. The runtime detects it and ends the process with a fatal error that `recover` cannot catch. Guard it with a mutex or confine it to one goroutine (see `references/concurrency.md`).
- Map elements are not addressable: `m[k].Field = v` does not compile for struct values. Read, change and store back, or use `map[K]*V`.
- A lookup that misses returns the zero value. Use `v, ok := m[k]` whenever the zero value is also a valid stored value.
- Float keys: `NaN != NaN`, so a NaN key can be inserted but never found or deleted individually. Do not use floats as keys.
- `clear(m)` (Go 1.21+) removes all entries, including NaN keys.

## Comparisons

- Slices, maps and funcs compare only with nil. Use `slices.Equal`, `maps.Equal` or the `EqualFunc` variants (Go 1.21+); `bytes.Equal` for `[]byte`.
- `==` on interface values panics at run time when the dynamic type is not comparable (a slice or map inside an `any`). The same panic occurs when such a value is used as a map key of interface type.
- Compare `time.Time` with `t.Equal(u)`, not `==`: `==` also compares the location and the monotonic clock reading.
- Struct `==` compares all fields, including pointers by address. Write an `Equal` method when identity is not what you mean.

## Numeric conversions and arithmetic

Integer conversions never fail. They truncate or reinterpret without any signal.

```go
// Bad: 3_000_000_000 becomes -1294967296.
n := int32(v)

// Good: check the range, then convert.
if v < math.MinInt32 || v > math.MaxInt32 {
	return 0, fmt.Errorf("value %d: %w", v, ErrOutOfRange)
}
n := int32(v)
```

- Check before every narrowing conversion (`int64` to `int32`, `int` to `int16`) and every signed-to-unsigned conversion (`uint32(-1)` is 4294967295). No linter in the curated config reports these; review them by hand.
- `int` and `uint` are 32 bits wide on 32-bit platforms. Use `int64` for sizes, offsets and timestamps that can exceed 2 GiB.
- Parse directly into the target width: `strconv.ParseInt(s, 10, 32)` returns a range error; `strconv.Atoi` followed by `int32(n)` does not.
- Integer arithmetic wraps on overflow without a panic. Before multiplying or adding sizes that come from input, check against `math.MaxInt`, or use `math/bits` (`bits.Mul64`, `bits.Add64`).
- Unsigned subtraction wraps: with `var n uint`, `n - 1` at zero is the maximum value, and `for i := n - 1; i >= 0; i--` never ends.
- Integer division or modulo by zero panics. Check the divisor when it is not a constant. Float division by zero gives `+Inf`, `-Inf` or `NaN` without a panic.
- A float to integer conversion truncates toward zero; for a value out of range, or NaN, the result is implementation-dependent. Check the range and `math.IsNaN` first.
- Do not compare computed floats with `==` (`0.1+0.2 != 0.3`). Compare with a tolerance chosen for the domain (`math.Abs(a-b) <= eps`). Test NaN with `math.IsNaN`.
- Money and other exact quantities: integers in the smallest unit, or `math/big`. Never `float64`.
- A bare integer used as a `time.Duration` is nanoseconds: `time.Sleep(5)` sleeps 5 ns. Write `5 * time.Second`, and `time.Duration(n) * time.Second` for a variable.

Security impact of overflow in allocation sizes and bounds is covered in `references/security.md`.

## Defer and resources

`defer` runs when the function returns, not at the end of the loop iteration or block.

```go
// Bad: every file stays open until the function returns.
for _, path := range paths {
	f, err := os.Open(path)
	if err != nil {
		return err
	}
	defer f.Close()
	// ...
}

// Good: one function call per iteration, so each defer runs in time.
for _, path := range paths {
	if err := processFile(path); err != nil {
		return err
	}
}
```

- Check the error before `defer x.Close()`. On failure the handle is nil or invalid (`resp` is nil after a failed `http.Get`; `resp.Body.Close()` then panics).
- Arguments of a deferred call are evaluated at the `defer` statement. `defer log.Println("took", time.Since(start))` records about zero; wrap it in a closure.
- A deferred closure can change the result only through a named result.
- `os.Exit`, `log.Fatal` and an unrecovered panic in another goroutine skip deferred calls. Do not rely on `defer` for work that must happen at process exit.
- For a resource that was written to, the `Close` (or `Commit`, `Flush`) error is the write error. Return it (see `references/errors.md`).
- Unlock with `defer mu.Unlock()` directly after `Lock`. An early return between a manual `Lock` and `Unlock` leaves the mutex held.
- Stop what you start: `time.NewTicker` needs `Stop`, `context.WithCancel`/`WithTimeout` need `cancel` (`go vet` `lostcancel` reports a missing call), an HTTP response body and `sql.Rows` need `Close` (`bodyclose`, `sqlclosecheck` and `rowserrcheck` report them).

## Initialisation

- Design types so that `var x T` is safe, or make the zero value unreachable for callers by requiring a constructor and saying so in the doc comment.
- A struct with a map field: initialise the map in the constructor, or lazily in each method that writes. Reading from the nil map is already safe.
- Lazy one-time initialisation that can be reached from several goroutines uses `sync.Once`, or `sync.OnceValue` / `sync.OnceValues` (Go 1.21+) when it produces a value. Keep the error; do not discard it inside the `Do` function.

```go
type Client struct {
	connect func() (*sql.DB, error)
}

func NewClient(dsn string) *Client {
	return &Client{connect: sync.OnceValues(func() (*sql.DB, error) {
		return sql.Open("pgx", dsn)
	})}
}
```

- `sync.Once` runs the function once even if it fails or panics; later callers get the stored result, not a retry. When initialisation must be retried after an error, use a mutex and a nil check.
- Do not copy a struct after first use when it contains a `sync.Mutex`, `sync.Once` or `sync.WaitGroup` (`go vet` `copylocks`).
- Avoid `init()` and mutable package-level state for anything that can fail or depends on order. Initialisation order across the files of a package follows the order in which the files are given to the compiler, which code must not rely on. Use explicit constructors called from `main`.

## What the linters catch

| Problem                                                       | Reported by                                  |
| ------------------------------------------------------------- | -------------------------------------------- |
| One-result type assertion, unchecked error, `_ =` on an error | `errcheck`                                   |
| Error checked, then nil returned                              | `nilerr`                                     |
| `return nil, nil`                                             | `nilnil`                                     |
| Lock copied by value                                          | `govet` (`copylocks`)                        |
| Missing `cancel` call                                         | `govet` (`lostcancel`)                       |
| Possible nil dereference after a nil check                    | `govet` (`nilness`), `staticcheck`           |
| Unkeyed fields, malformed struct tags, bad `Printf` verbs     | `govet`                                      |
| Unclosed response body or rows                                | `bodyclose`, `sqlclosecheck`, `rowserrcheck` |
| Data races, including concurrent map access                   | `go test -race ./...` (run time, not lint)   |

Not reported by anything in the curated config: typed nil in an interface, `append` aliasing, missing defensive copies, narrowing integer conversions, float `==`, `defer` in a loop, reliance on map order. Find these in review.

## Review checklist

- No function returns a typed nil pointer through an interface result.
- Every map is initialised before its first write; lookups that can miss use the two-result form.
- Type assertions use the two-result form.
- No `append` to a shared or received slice without clipping or cloning; results of `append` and `slices.Delete*` are assigned.
- Types that own slices or maps copy them on the way in and on the way out.
- No `defer` inside a loop body; errors are checked before the deferred `Close`.
- Narrowing and signed-to-unsigned conversions are range-checked; divisors are checked; no float `==`; no floats for money.
- No dependence on map iteration order; no map shared between goroutines without a lock.
- The zero value of each new type is either safe or documented as unusable.

## Related

- `references/errors.md`: error handling, panic and recover.
- `references/data-structures.md`: slice and map internals, growth, choosing a structure.
- `references/structs-interfaces.md`: zero values, receivers, types that must not be copied.
- `references/concurrency.md`: data races, goroutine leaks, sync primitives.
- `references/security.md`: overflow, injection and other attacker-driven failures.
- `references/troubleshooting.md`: debugging a panic or race that already happens.
- `references/modernize.md`: loop variable semantics and other version-gated changes.
