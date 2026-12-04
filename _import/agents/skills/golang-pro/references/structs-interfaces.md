# Structs and interfaces

Rules for designing types: interface size and placement, type assertions, embedding, receivers, function signatures, zero values, struct tags and copy protection. Read it when adding or changing a type, an interface, a constructor or an exported signature.

## Contents

- [Interfaces](#interfaces)
- [Standard method signatures](#standard-method-signatures)
- [Type assertions and type switches](#type-assertions-and-type-switches)
- [Embedding](#embedding)
- [Zero values and constructors](#zero-values-and-constructors)
- [Receivers](#receivers)
- [Signatures and parameters](#signatures-and-parameters)
- [Declarations and control flow](#declarations-and-control-flow)
- [Struct field tags](#struct-field-tags)
- [Types that must not be copied](#types-that-must-not-be-copied)
- [Review checklist](#review-checklist)
- [Related](#related)

## Interfaces

- Keep them small: 1 to 3 methods. `interfacebloat` fails at more than 10; treat that as a fire alarm, not a target. Build a larger contract by embedding small ones (`io.ReadWriteCloser`).
- Design the interface for its consumer and declare it in the consuming package. The implementing package exports a concrete type and does not need to know the interface. Keep the interface unexported when only that package uses it.
- Do not invent an interface until a real need exists: a second implementation, or a consumer that must not depend on the concrete type. Up-front "service" and "repository" interfaces with one implementation are a smell. Start concrete and extract the interface when the need appears.
- Do not wrap an RPC or SDK client in a hand-rolled interface only to mock it in tests. Test against the real client with a fake server or the test double the library provides. When a consumer does need a seam, declare the one or two methods it calls at the consumer.
- Accept interfaces, return concrete types (`ireturn` enforces the second half). The caller keeps the full method set and can still assign the result to its own interface.
- Exceptions to "return concrete":
  - `error`.
  - A type that exists only to implement the interface: export the interface, keep the type unexported, and let the constructor return the interface (`hash.Hash32` from `crc32.NewIEEE`).
- Document the contract on the interface: semantics of each method, edge cases, the errors implementations are expected to return, and whether implementations must be safe for concurrent use.
- Prefer a type parameter to `any` when the set of types is known at compile time. Keep `any` for real boundaries where the type is unknown (decoding, reflection, `fmt`-style variadics).

```go
// Package notify declares only what it needs from a mail client.
package notify

type sender interface {
	Send(ctx context.Context, to, body string) error
}

type Service struct{ mail sender }

func NewService(mail sender) *Service { return &Service{mail: mail} }
```

Compile-time check that a type satisfies an interface, placed next to the type. Use it when nothing else in the package assigns the type to that interface (a plugin type, a type that implements `json.Marshaler` or `http.Handler` for callers elsewhere); it is noise when a constructor or call site already proves it.

```go
var _ http.Handler = (*Server)(nil)
```

## Standard method signatures

A method with a well-known name must have the well-known signature, or the type silently fails to satisfy the interface. `go vet` (`stdmethods`) reports the common mismatches. Use the canonical names; do not invent `ToString()` or `ReadData()`.

| Interface                  | Method                                           |
| -------------------------- | ------------------------------------------------ |
| `io.Reader`                | `Read(p []byte) (n int, err error)`              |
| `io.Writer`                | `Write(p []byte) (n int, err error)`             |
| `io.Closer`                | `Close() error`                                  |
| `fmt.Stringer`             | `String() string`                                |
| `error`                    | `Error() string`                                 |
| `http.Handler`             | `ServeHTTP(http.ResponseWriter, *http.Request)`  |
| `json.Marshaler`           | `MarshalJSON() ([]byte, error)`                  |
| `json.Unmarshaler`         | `UnmarshalJSON([]byte) error` (pointer receiver) |
| `encoding.TextMarshaler`   | `MarshalText() ([]byte, error)`                  |
| `encoding.TextUnmarshaler` | `UnmarshalText([]byte) error` (pointer receiver) |
| `slog.LogValuer`           | `LogValue() slog.Value`                          |

A `String`, `Error` or `MarshalJSON` method with a pointer receiver is not in the method set of the value: `fmt.Println(v)` and `json.Marshal(v)` on a non-pointer `v` skip it without any diagnostic.

## Type assertions and type switches

- Always use the two-result form `v, ok := x.(T)`. The one-result form panics on a mismatch. `errcheck` runs with `check-type-assertions: true` and reports it.
- For errors, use `errors.As`, never an assertion: an assertion does not look through wrapping.
- Assert to the smallest interface that carries the behaviour, not to a concrete type: `x.(interface{ Sync() error })` accepts every implementation, `x.(*os.File)` accepts one.
- Optional behaviour: keep the parameter type minimal and upgrade at run time, as the standard library does with `http.Flusher`, `io.ReaderFrom` and `io.WriterTo`.

```go
func writeAll(w io.Writer, data []byte) error {
	if _, err := w.Write(data); err != nil {
		return err
	}
	if f, ok := w.(interface{ Flush() error }); ok {
		return f.Flush()
	}
	return nil
}
```

A wrapper type hides the optional interfaces of the value it wraps. A middleware that wraps `http.ResponseWriter` must forward them (implement `Unwrap() http.ResponseWriter` so that `http.ResponseController` can reach the original).

Type switch rules:

- Cases are tried in order. Put concrete types before the interfaces they satisfy, or the concrete case is unreachable.
- A nil interface value matches `case nil`, not a type case. Add `case nil` when nil is a valid input; otherwise it lands in `default` and is reported as an unexpected type.
- In a multi-type case (`case int, int64:`) the bound variable keeps the interface type of the switched value.
- Always write a `default` that returns an error or handles the unknown type; do not let new types fall through silently.

## Embedding

Embedding promotes the fields and methods of the inner type. It is composition: the receiver of a promoted method is the inner value, so the inner type never calls methods the outer type "overrides".

| Use         | When                                                                                                                       |
| ----------- | -------------------------------------------------------------------------------------------------------------------------- |
| Embed       | The outer type should expose the whole API of the inner type, and you accept that as part of the outer type's exported API |
| Named field | The outer type only uses the inner type internally. This is the default                                                    |

- An embedded exported type adds its whole method set to your API, including methods added to it later. Embedding `sync.Mutex` in an exported struct exports `Lock` and `Unlock`; use a named field `mu sync.Mutex`.
- Promoted methods count for interface satisfaction. Embedding a type with `MarshalJSON`, `String` or `Error` makes the outer type use that method, which usually drops the outer fields from the output.
- An embedded pointer (`*slog.Logger`) is nil in the zero value; a promoted method call then panics. Set it in the constructor or embed a value.
- Embedding an interface in a struct satisfies the interface at compile time, but each method that is not overridden panics on a nil embedded value. Use it on purpose only: a partial fake in a test, or a wrapper that overrides one method.
- Two embedded types that have the same method or field name at the same depth make the selector ambiguous; the compile error appears only at the use site.
- `encoding/json` flattens the fields of an embedded struct into the outer object unless the embedded field has its own name tag.

## Zero values and constructors

- Make the zero value useful when it is cheap to do so: `var buf bytes.Buffer` and `var mu sync.Mutex` need no constructor. A zero value that works removes a class of "forgot to initialise" bugs.
- A struct with a map field is not usable at its zero value unless the methods that write to it initialise it lazily (`if r.items == nil { r.items = make(...) }`).
- When the type needs required dependencies or cannot have a safe zero value, provide `NewX(...) *X` that returns a fully usable value, and say in the doc comment that the zero value is not usable.
- The constructor returns the concrete type and takes its dependencies as parameters (interfaces declared in this package where a seam is needed).
- Field names are part of the API of an exported struct. Callers outside the package must use keyed literals (`T{Name: "x"}`); `go vet` (`composites`) reports unkeyed literals of imported struct types.

## Receivers

| Pointer receiver `(s *Server)`                                                         | Value receiver `(p Point)`                                                                         |
| -------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------- |
| The method mutates the receiver                                                        | The receiver is small and never mutated                                                            |
| The struct contains a lock, a `noCopy` marker or anything else that must not be copied | The type is a basic type, a small struct of plain values, or already a reference (map, func, chan) |
| The struct is large or will grow                                                       | Value semantics are wanted (`time.Time`)                                                           |
| Any other method of the type already uses a pointer receiver                           |                                                                                                    |

- Keep the receiver kind consistent per type: if one method needs a pointer receiver, all methods use one.
- When unsure, use a pointer receiver.
- The method set of `T` holds only value-receiver methods; `*T` holds both. A type with pointer-receiver methods satisfies an interface only as `*T`, and a value stored in a map (`m[k].Method()`) is not addressable, so pointer methods cannot be called on it.
- Receiver names are 1 to 2 letters, the same in every method, never `this` or `self` (see `references/naming.md`).

## Signatures and parameters

- Keep parameter lists short. Past about 3 or 4 parameters, group the optional ones:
  - An option struct, for most cases. Export it if and only if it appears in an exported API. Its zero value means "defaults".
  - Functional options (`WithX(...)`), when options must be extensible across packages or most callers pass none. Apply them in order; on a conflict the last one wins.
- `ctx context.Context` stays a separate first parameter; never put it in an option struct or a struct field.
- Pass small arguments by value: `string`, slices, maps, interfaces, small structs. Never pass a pointer to an interface (`*io.Reader`) and do not pass `*string` or `*[]T` only to "save a copy".
- Pass a pointer when the callee mutates the argument, when the type must not be copied, or when the struct is large.
- Do not use a pointer parameter only to make an argument optional; use the option struct.
- Adjacent parameters of the same type are easy to swap at the call site (`Copy(dst, src string)`). Give them distinct types or an option struct when a swap would be a silent bug.
- A `bool` parameter that selects behaviour hides the meaning at the call site; prefer two functions or a named option.
- Named results only when they document same-typed results or a deferred function must set them. No naked `return` in functions longer than a few lines.

## Declarations and control flow

- Use `:=` when initialising to a non-zero value: `n := len(items)`.
- Use `var` for a zero value that is ready to use: `var buf bytes.Buffer`, `var mu sync.Mutex`, `var ids []string`.
- For a pointer to a zero value use `new(T)` or `&T{}`; use `&T{Field: v}` when setting fields.
- Guard clauses: handle the error or the special case first and return. No `else` after `return`, `break`, `continue` or `goto`; the normal path stays at the left margin. `revive` (`indent-error-flow`) enforces this.

```go
// Bad
if err == nil {
	use(v)
} else {
	return err
}

// Good
if err != nil {
	return err
}
use(v)
```

## Struct field tags

Tag every exported field of a struct that is serialised. Without a tag the encoder uses the Go field name, so renaming the field changes the wire format with no compile error.

```go
type Order struct {
	ID        string    `json:"id"                   db:"id"`
	Total     int64     `json:"total"                db:"total"`
	Note      string    `json:"note,omitempty"       db:"note"`
	ShippedAt time.Time `json:"shipped_at,omitzero"  db:"shipped_at"`
	internal  string
}
```

| `encoding/json` tag     | Meaning                                                                                                                                   |
| ----------------------- | ----------------------------------------------------------------------------------------------------------------------------------------- |
| `json:"name"`           | Key name                                                                                                                                  |
| `json:"name,omitempty"` | Omit when false, 0, nil, or a zero-length string, slice or map. Never omits a struct value                                                |
| `json:"name,omitzero"`  | Go 1.24+. Omit when the value is the zero value, or when its `IsZero() bool` method returns true. Works for `time.Time` and other structs |
| `json:"-"`              | Never encode or decode                                                                                                                    |
| `json:"-,"`             | Key literally named `-`                                                                                                                   |
| `json:",string"`        | Encode a number or bool as a JSON string                                                                                                  |

- Unexported fields are never serialised, tagged or not.
- `omitempty` makes an explicit `0`, `""` or `false` indistinguishable from "absent". When the difference matters, use a pointer field or `omitzero` with a type that has a meaningful zero.
- Tag syntax is not checked by the compiler. `json: "id"` (with a space) or a missing quote is ignored without error. `go vet` (`structtag`) reports malformed and duplicate tags; `tagalign` in the curated config keeps them aligned.
- Other tag keys (`db`, `yaml`, `xml`, `validate`) belong to the library that reads them; follow that library's documentation.
- Decoding ignores unknown keys and matches keys case-insensitively by default. Call `Decoder.DisallowUnknownFields` when strict input is required.
- Add a round-trip test (marshal, unmarshal, compare) for every wire type; it catches drift that the compiler cannot see.
- Keep wire types separate from domain types when the two would otherwise change for different reasons.

## Types that must not be copied

A struct that holds a mutex, a `sync.WaitGroup`, a `strings.Builder` in use, or a pointer to its own fields breaks when copied: the copy has its own lock state, so two goroutines guard different mutexes.

- Pass and store such structs by pointer; give them pointer receivers only; return `*T` from the constructor.
- `go vet` (`copylocks`) reports a value copy (assignment, by-value parameter or result, range variable) of any type that contains a `sync.Locker` implemented on a pointer receiver.
- To protect a type that holds no standard lock, add a marker field so that `copylocks` treats it the same way:

```go
// noCopy makes go vet report copies of any struct that contains it.
type noCopy struct{}

func (*noCopy) Lock()   {}
func (*noCopy) Unlock() {}

type ConnPool struct {
	_     noCopy
	conns []*Conn
}
```

- `go test -race ./...` shows the data races that a silent copy introduces.

## Review checklist

- Interfaces have 1 to 3 methods, live in the consuming package and are unexported unless other packages need them.
- No interface with a single implementation and no second consumer; no interface added only to mock a client.
- Constructors and functions return concrete types (exceptions: `error`, interface-only implementations).
- Exported interfaces document semantics, edge cases, expected errors and concurrency safety.
- Type assertions use the two-result form; type switches have a `default` and, where needed, `case nil`.
- Embedding is deliberate: no accidental export of `Lock`/`Unlock` or of a promoted `MarshalJSON`.
- Receiver kind is consistent per type; lock-bearing structs are never copied.
- More than 3 or 4 parameters replaced by an option struct or functional options; no `*io.Reader`-style pointers to interfaces.
- No `else` after a terminating statement.
- Serialised structs have tags on all exported fields; `omitempty` is not used where zero is a meaningful value.

## Related

- `references/naming.md`: interface, receiver and constructor names.
- `references/errors.md`: error types, `errors.As`.
- `references/safety.md`: nil interfaces, nil receivers, defensive copies.
- `references/data-structures.md`: generics and constraints, pointers, copy semantics.
- `references/design-patterns.md`: functional options, constructors and builders in detail.
- `references/dependency-injection.md`: wiring dependencies through constructors.
- `references/context.md`: `context.Context` placement.
- `references/gopls.md`: safe rename and "implement interface" code actions.
