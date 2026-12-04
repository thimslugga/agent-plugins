# Naming

How to name packages, files, identifiers, functions, types, constants, errors and tests. Read it when you introduce or review any name, or choose between alternatives (`New` vs `NewClient`, `ErrNotFound` vs `NotFoundError`, `connected` vs `isConnected`).

## Contents

- [Quick reference](#quick-reference)
- [Packages](#packages)
- [Files, directories and imports](#files-directories-and-imports)
- [MixedCaps and initialisms](#mixedcaps-and-initialisms)
- [Repetition](#repetition)
- [Variables and parameters](#variables-and-parameters)
- [Booleans](#booleans)
- [Receivers](#receivers)
- [Functions and methods](#functions-and-methods)
- [Interfaces and structs](#interfaces-and-structs)
- [Constants and enums](#constants-and-enums)
- [Errors](#errors)
- [Tests](#tests)
- [Enforcement](#enforcement)
- [Review checklist](#review-checklist)
- [Related](#related)

## Quick reference

| Element                | Convention                                           | Example                             |
| ---------------------- | ---------------------------------------------------- | ----------------------------------- |
| Package                | lowercase, one word, no underscores                  | `tabwriter`, `base64`, `oauth2`     |
| Black-box test package | `<pkg>_test`                                         | `linkedlist_test`                   |
| Test-double package    | `<pkg>test`                                          | `creditcardtest`                    |
| File                   | lowercase, underscores allowed                       | `user_handler.go`                   |
| Exported / unexported  | `MixedCaps` / `mixedCaps`                            | `ReadAll`, `parseToken`             |
| Initialism             | one case throughout                                  | `ID`, `URL`, `xmlAPI`, `HTTPServer` |
| Constant               | MixedCaps, named for its role                        | `MaxRetries`, `defaultTimeout`      |
| Enum value             | type name prefix, zero value is not a real state     | `StatusUnknown`, `StatusReady`      |
| Receiver               | 1 to 2 letter abbreviation of the type               | `func (s *Server)`                  |
| Getter / setter        | field name / `Set` + field name                      | `Owner()`, `SetOwner()`             |
| Boolean                | reads as a question                                  | `isReady`, `IsConnected()`          |
| Constructor            | `New` for the one primary type, else `NewType`       | `ring.New`, `http.NewRequest`       |
| One-method interface   | method name + `-er`                                  | `Reader`, `CloseNotifier`           |
| Sentinel error         | `Err` prefix                                         | `ErrNotFound`                       |
| Error type             | `Error` suffix                                       | `PathError`                         |
| Error string           | lowercase, no trailing punctuation, names its origin | `"image: unknown format"`           |
| Panics on failure      | `Must` prefix                                        | `MustParse`, `template.Must`        |
| Takes a format string  | `f` suffix                                           | `Errorf`, `Logf`                    |
| Functional option      | `With` + field name                                  | `WithPort`, `WithLogger`            |
| Import alias           | only on collision                                    | `mrand "math/rand"`                 |
| Test                   | `Test` + name, `_` before a method or case           | `TestServer_Handle`                 |

## Packages

- Lowercase, single word, no underscores or MixedCaps: `tabwriter`, `base64`. Digits are fine (`oauth2`).
- The name is the base name of the source directory (`encoding/base64` is `package base64`).
- Never use an uninformative name: `util`, `utility`, `common`, `helper`, `helpers`, `base`, `model`. If you reach for one, the code belongs in a package named for what it does.
- Prefer singular (`net/url`, `go/token`). Use a plural when the singular collides with a builtin or a name callers use constantly (`strings`, `bytes`, `errors`).
- Avoid names that callers are likely to shadow with a local variable (a package named `user` forces every caller to rename its `user` variable).
- Test doubles live in a helper package named `<pkg>test` (`creditcardtest`). A single double is `Stub`. Doubles named for behaviour read as sentences (`AlwaysCharges`, `AlwaysDeclines`). Doubles for several types take the type name: `StubService`, `StubStoredValue`.
- Black-box tests use `<pkg>_test` (`linkedlist_test`). This is the only place an underscore appears in a package name.

## Files, directories and imports

- File names are lowercase; separate words with underscores (`user_handler.go`).
- Suffixes carry meaning to the toolchain: `_test.go` is test-only, `_linux.go` and `_amd64.go` (any `GOOS` or `GOARCH`) are build constraints. Never end an ordinary file name with one by accident: `config_windows.go` is compiled only on Windows.
- A directory has the same name as its package. Keep hyphens for the module root and for binaries under `cmd/` (every `cmd/<name>/` is `package main`); do not use underscores or capitals in directory names.
- Alias an import only to resolve a collision, and rename the more local or project-specific import: `mrand "math/rand"` next to `crypto/rand`. Generated protobuf packages conventionally take a short `pb` alias. Never alias for brevity (`f "fmt"`).

## MixedCaps and initialisms

- MixedCaps everywhere, no underscores: `MaxLength`, `maxLength`. Never `MAX_LENGTH`, `max_length` or `kMaxBufferSize`, including for constants.
- Underscores are allowed only in test, benchmark and example function names (`TestFoo_InvalidInput`), in generated code, and in names that must match an OS or cgo symbol.
- Each initialism keeps one case throughout. Different initialisms in the same name need not match each other.

| Write                                      | Never                  |
| ------------------------------------------ | ---------------------- |
| `ID`, `id`, `userID`                       | `Id`, `userId`         |
| `URL`, `url`, `DB`, `db`                   | `Url`, `Db`            |
| `HTTPServer`, `xmlAPI`, `newHTTPSURL`      | `HttpServer`, `XmlApi` |
| `IOS` exported, `iOS` unexported           | `Ios`                  |
| `GRPC` exported, `gRPC` unexported         | `Grpc`                 |
| `Txn` (an abbreviation, not an initialism) | `TXN`                  |

## Repetition

- Never stutter. An exported name must not repeat its package name, because the call site already shows it: `bufio.Reader` not `bufio.BufReader`, `ring.New` not `ring.NewRing`, `http.Client` not `http.HTTPClient`.
- This applies to every exported name in the package, not only the primary type: in `package dbpool` write `Pool`, `Status` and `Option`, not `DBPool`, `PoolStatus` and `PoolOption`.
- Do not repeat the receiver, a parameter name, or the package in a function name: `Parse`, not `ParseYAMLConfig`, in `package yamlconfig`; `func (s *UserService) Create(name string)`, not `CreateUser(userName string)`.
- Do not put the type in a variable name: `users`, not `userSlice`. Exception: two values of the same concept in one scope (`ageString` and `age`).
- Do not suffix types with `Struct`, `Object` or `Data`.

## Variables and parameters

- Name length is proportional to scope. One or two characters suit a scope of about five lines. A scope past about 25 lines, or a package-level name, wants a multi-word name.
- Conventional short names: `i`, `j` for indices; `k`, `v` for map key and value; `n` for a count; `r` and `w` for a reader and a writer; `b` for bytes or a buffer; `s` for a string; `t` for `*testing.T`; `ctx` for `context.Context`; `err` for an error.
- No invented abbreviations: `Sandbox`, not `Sbx`.
- One name per domain concept across the codebase. If it is `user` in one function, it is not `account`, `acct` or `person` in the next. The same holds for verbs (`Delete` everywhere, not `Delete` here and `Remove` there) and for ID spellings (`userID`, not also `uid`).
- A parameter name is documentation at the call site. A descriptive type allows a short name (`d time.Duration`, `w io.Writer`). An ambiguous type needs a name that says what it means: `func Unix(sec, nsec int64)`, `func HasPrefix(s, prefix string)`.
- Do not name a variable after a package used in the same scope, or after a builtin (`len`, `new`, `error`, `any`); `predeclared` reports the builtins.

## Booleans

- Boolean variables, fields and methods read as true or false questions. Use an `is`, `has`, `can`, `should` or `allow` prefix: `isReady`, `hasPermission`, `IsValid()`, `CanRetry()`.
- A bare adjective or noun is ambiguous as a field (`connected` could be a connection object). Write `isConnected`; its accessor is `IsConnected()`.
- The no-`Get` rule does not remove `Is`, `Has` or `Can`. `IsHealthy() bool` is correct. A bare `Healthy()` fits a richer result such as `(HealthStatus, error)`.

## Receivers

- One or two letters, an abbreviation of the type: `func (t Tray)`, `func (s *Scanner)`.
- The same name on every method of the type. Never `s` on one method and `srv` on another.
- Never `this` or `self`.
- Omit the name when the method does not use the receiver: `func (*Noop) Close() error`.

## Functions and methods

- A function that returns something is named like a noun (`JobName`, `DefaultConfig`). A function that does something is named like a verb (`WriteDetail`, `SendNotification`).
- Getters take no `Get` prefix: field `owner` has getter `Owner()` and setter `SetOwner()`. Exception: the concept itself is called "get" (HTTP GET).
- A call that is expensive, blocking or remote signals its cost in the name: `Compute`, `Fetch`. A reader assumes a bare noun is a cheap accessor.
- Constructors: `New` when the package exports one primary type (`ring.New`, `apiclient.New`). `NewTypeName` when it exports several constructible types (`http.NewRequest`, `http.NewServeMux`).
- Siblings that differ only by type take the type as a suffix (`ParseInt`, `ParseInt64`). The primary form stays unadorned (`Marshal`, `MarshalText`).
- A function that panics instead of returning an error is `MustXxx` (`MustParse`, `regexp.MustCompile`). An unexported test helper that panics on failure is `mustXxx` (`mustLoadFixture`).
- A function that takes a format string and variadic arguments ends in `f` (`Errorf`, `Wrapf`, `Logf`), so callers know the first string is a format.
- Functional options: the option type is `Option` (`ServerOption` only when one package configures several types), and each option function is `WithXxx`, named for the field it sets. Do not mix `With`, `Set` and `Use` for the same job.
- New APIs take `ctx` as the first parameter and need no name variant. When you add a context-taking form next to an existing function that must stay, suffix it `Context` (`QueryContext`, `CommandContext`, `DialContext`).

## Interfaces and structs

- A one-method interface is the method name plus `-er`: `Reader`, `Writer`, `Formatter`, `CloseNotifier`.
- A multi-method interface is a descriptive noun (`Handler`), or a composition named for its parts (`ReadWriteCloser`).
- Never reuse a canonical method name unless both the signature and the meaning match exactly. Conversely, if your method means the same as a well-known one, use that name: `String`, not `ToString`; `Read`, not `ReadData`.

| Method                         | Contract it implies                                  |
| ------------------------------ | ---------------------------------------------------- |
| `Read`, `Write`, `Close`       | `io.Reader`, `io.Writer`, `io.Closer`                |
| `Flush`                        | writes buffered data out, as `bufio.Writer.Flush`    |
| `String`                       | `fmt.Stringer`                                       |
| `Error`                        | `error`                                              |
| `Unwrap`, `Is`, `As`           | the `errors` package protocols                       |
| `Len`, `Less`, `Swap`          | `sort.Interface`                                     |
| `ServeHTTP`                    | `http.Handler`                                       |
| `MarshalJSON`, `UnmarshalJSON` | `json.Marshaler`, `json.Unmarshaler`                 |
| `MarshalText`, `UnmarshalText` | `encoding.TextMarshaler`, `encoding.TextUnmarshaler` |

- Structs are MixedCaps nouns for the entity: `Request`, `FileHeader`.

## Constants and enums

- MixedCaps like everything else. Name the role, not the value: `DefaultPort`, not `Port8080`; `MaxRetries`, not `Three`.
- Prefix each enum value with its type name: `StatusReady`, `ColorRed`.
- Protect the zero value. `var s Status` is 0, and if 0 means a real state the code behaves as if someone chose it. Either name position 0 `Unknown` or `Invalid`, or start real values at `iota + 1`.

```go
type Status int

const (
	StatusUnknown Status = iota // zero value: not set
	StatusReady
	StatusRunning
)
```

## Errors

- Sentinels are package-level variables with the `Err` prefix: `var ErrNotFound = errors.New("apiclient: not found")`. Document what each sentinel means.
- Error types take the `Error` suffix: `PathError`, `SyntaxError`. `errname` enforces both the prefix and the suffix.
- Error strings are lowercase, have no trailing punctuation, and identify their origin, normally with the package name as a prefix: `"image: unknown format"`. They are printed after other context, so a capital letter or full stop lands mid-sentence.
- Never tell errors apart by matching their strings. Callers use `errors.Is` and `errors.As`.

## Tests

- `TestXxx` names the thing under test. An underscore separates a method or a case: `TestServer_Handle`, `TestParseToken_InvalidInput`.
- Examples follow the godoc lookup rules: `ExampleFunc`, `ExampleType`, `ExampleType_Method`, and a lowercase suffix for a variant (`ExampleFunc_withTimeout`).
- Subtest names are short lowercase phrases that describe the case: `"empty input"`, `"expired token"`. `go test -run` matches them with spaces replaced by underscores.
- Table fields say what they hold: `name`, the inputs by their real names, and `want` or `wantErr` for the expectation, compared against `got`.

## Enforcement

| Linter                  | Catches                                                     |
| ----------------------- | ----------------------------------------------------------- |
| `revive` (`var-naming`) | underscores and initialism case in identifiers              |
| `revive` (`exported`)   | stuttering exported names, alongside its doc-comment checks |
| `errname`               | sentinels without `Err`, error types without `Error`        |
| `predeclared`           | identifiers that shadow builtins                            |
| `inamedparam`           | unnamed parameters in interface methods                     |
| `misspell`              | commonly misspelled English words                           |

Rename with gopls, not search and replace: it updates every reference and refuses a rename that would break interface satisfaction.

## Review checklist

- [ ] No `util`, `common`, `helper`, `base` or `model` packages; package names are lowercase single words.
- [ ] No stutter between a package and its exported names, including constructors (`user.New`, not `user.NewUser`).
- [ ] No underscores or ALL_CAPS; initialisms are one case (`ID`, `URL`, never `Id`, `Url`).
- [ ] No `Get` prefix on getters; boolean predicates keep `Is`, `Has` or `Can`.
- [ ] Receivers are 1 to 2 letters, the same on every method, never `this` or `self`.
- [ ] Sentinels are `ErrXxx`, error types are `XxxError`, error strings are lowercase with no trailing punctuation.
- [ ] Enum zero value is `Unknown` or `Invalid`, or real values start at `iota + 1`.
- [ ] Constants are named for their role, not their value.
- [ ] One name per concept across the change; no invented abbreviations; no type in variable names.
- [ ] Name length fits scope: no `userIndex` in a three-line loop, no `x` at package level.
- [ ] `Must` prefix on anything that panics, `f` suffix on anything that takes a format string.
- [ ] Import aliases only where two imports collide.

## Related

- `references/code-style.md`: declarations, control flow and file organisation.
- `references/documentation.md`: doc comments for the names chosen here.
- `references/errors.md`: sentinel and error-type design, wrapping, inspection.
- `references/structs-interfaces.md`: interface and receiver design.
- `references/testing.md`: test structure and helpers.
- `references/gopls.md`: safe rename.
