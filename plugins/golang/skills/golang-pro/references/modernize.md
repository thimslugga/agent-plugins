# Modernize

Which language and standard library features replace which older patterns, per Go version, and the tools that apply the replacements. Read it when updating old-style code, handling a deprecation, raising the `go` directive, or checking whether an API may be used in a module.

## Contents

- [Rules](#rules)
- [Tooling](#tooling)
- [go fix fixers](#go-fix-fixers)
- [Baseline replacements (Go 1.25 and earlier)](#baseline-replacements-go-125-and-earlier)
- [Go 1.26](#go-126)
- [Go 1.27](#go-127)
- [Deprecated and superseded APIs](#deprecated-and-superseded-apis)
- [Raising the go directive](#raising-the-go-directive)
- [Priority](#priority)
- [Checking what a Go version provides](#checking-what-a-go-version-provides)
- [Related](#related)

## Rules

- The `go` directive in `go.mod` (or `go.work`) decides what may be used. Read it first. Never use a language feature or stdlib API newer than it, whatever toolchain is installed.
- The house minimum is Go 1.25. Everything under "Baseline replacements" is available in every house module and is the expected form in new code. Features from Go 1.26 and Go 1.27 are gated: use them only when the directive is at least that version.
- Do not raise the `go` directive just to use a newer API in passing. Raising it is its own change, with the user's agreement (it raises the minimum toolchain for every consumer of a library and can change runtime behavior, see below).
- Modernizing is a structural change. Keep it out of behavior commits: one mechanical sweep per commit, verified by `scripts/check` and `go test ./...`.
- While working on another task, modernize only the code being touched. Report other opportunities instead of rewriting unrelated files.
- Stdlib first: when a release moves a capability into the standard library, prefer it for new code, and replace an existing dependency only when the stdlib version covers what the project actually uses.
- Vendored and generated code is not modernized by hand; regenerate it.

## Tooling

```bash
go list -m -f '{{.GoVersion}}' # the module's go directive
go fix -diff ./...             # preview the fixes (non-zero exit if any)
go fix ./...                   # apply them
go tool fix help               # fixers in the installed toolchain
go tool fix help rangeint      # what one fixer does
go fix -rangeint ./...         # run only the named fixer; -rangeint=false excludes it
go vet ./...                   # includes stdversion: stdlib symbols too new for the go directive
golangci-lint run --enable-only modernize ./...
```

| Tool                                          | Role                                                                                                                                                                                           |
| --------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `go fix` (Go 1.26+ toolchain)                 | Applies the `modernize` analyzers and `//go:fix inline` directives. Each fixer applies a rewrite only where the file's Go version allows it, so the result never exceeds the `go` directive    |
| `modernize` linter in golangci-lint (v2.6.0+) | Same analyzers as diagnostics. Enabled in `assets/.golangci.yml`, so `scripts/check` reports old patterns; `golangci-lint run --fix` applies the fixes on a toolchain without the new `go fix` |
| gopls                                         | Shows the same diagnostics with quick fixes in the editor                                                                                                                                      |
| `stdversion` vet check                        | Reports stdlib symbols newer than the file's Go version. Go 1.27+ runs it as part of `go test`                                                                                                 |

- Run `go fix ./...` after every toolchain upgrade and after raising the `go` directive; then `scripts/fmt`, `scripts/check`, tests. Some fixes enable others, so repeat until `go fix -diff` is empty.
- `go fix` processes one build configuration. Files behind build tags or other `GOOS`/`GOARCH` need extra runs (`go fix -tags=integration ./...`, `GOOS=windows go fix ./...`).
- Review the diff. Fixers are designed to be safe, but a fix can remove the last use of an import or a helper; `scripts/fmt` and `deadcode` clean up.
- Renames of deprecated identifiers go through `gopls rename` or a `//go:fix inline` wrapper, not search and replace.

## go fix fixers

Fixers in the Go 1.27 toolchain (`go tool fix help` is authoritative for the installed one; the set changes between releases).

| Fixer                            | Rewrite                                                                           |
| -------------------------------- | --------------------------------------------------------------------------------- |
| `any`                            | `interface{}` to `any`                                                            |
| `forvar`                         | remove `x := x` loop variable copies                                              |
| `rangeint`                       | 3-clause `for` to `for i := range n`                                              |
| `minmax`                         | `if`/`else` assignments to `min`/`max`                                            |
| `mapsloop`                       | map copy loops to `maps.Copy`, `maps.Clone`, `maps.Insert`, `maps.Collect`        |
| `slicescontains`                 | search loops to `slices.Contains`/`slices.ContainsFunc`                           |
| `slicessort`                     | `sort.Slice` on basic types to `slices.Sort`                                      |
| `slicesbackward`                 | backward index loops to `slices.Backward`                                         |
| `stringscut`, `stringscutprefix` | `strings.Index` slicing to `strings.Cut`; `HasPrefix`+`TrimPrefix` to `CutPrefix` |
| `stringsseq`                     | ranging over `Split`/`Fields` to `SplitSeq`/`FieldsSeq`                           |
| `stringsbuilder`                 | `+=` in loops to `strings.Builder`                                                |
| `stditerators`                   | `Len`/`At`-style loops to stdlib iterators                                        |
| `omitzero`                       | suggests `omitzero` where `omitempty` has no effect on a struct field             |
| `reflecttypefor`                 | `reflect.TypeOf(x)` to `reflect.TypeFor[T]()`                                     |
| `testingcontext`                 | `context.WithCancel` in tests to `t.Context()`                                    |
| `waitgroupgo`                    | `wg.Add(1)`/`go`/`wg.Done()` to `wg.Go`                                           |
| `atomictypes`                    | `sync/atomic` functions on plain integers to `atomic.Int64` and friends           |
| `errorsastype`                   | `errors.As` to `errors.AsType[T]` (Go 1.26+)                                      |
| `newexpr`                        | pointer helper functions to `new(expr)` (Go 1.26+)                                |
| `embedlit`                       | simplify embedded-field references in composite literals                          |
| `unsafefuncs`                    | unsafe pointer arithmetic to `unsafe.Add` and related functions                   |
| `inline`                         | apply `//go:fix inline` directives                                                |
| `buildtag`, `plusbuild`          | check `//go:build` lines; remove obsolete `// +build` lines                       |
| `hostport`                       | `fmt.Sprintf("%s:%d", host, port)` addresses to `net.JoinHostPort`                |

## Baseline replacements (Go 1.25 and earlier)

All of these are available at the house minimum. The Since column matters only when working in a module whose directive is below 1.25.

### Language and builtins

| Old pattern                                                      | Replacement                                                                                  | Since |
| ---------------------------------------------------------------- | -------------------------------------------------------------------------------------------- | ----- |
| `interface{}`                                                    | `any`                                                                                        | 1.18  |
| `[]interface{}` plus type assertions for a homogeneous container | type parameters                                                                              | 1.18  |
| hand-written `minInt`/`maxInt`, `if a < b` assignments           | `min(a, b, ...)`, `max(...)`                                                                 | 1.21  |
| `for k := range m { delete(m, k) }`                              | `clear(m)` (on a slice it zeroes the elements, length unchanged)                             | 1.21  |
| `for i := 0; i < n; i++`                                         | `for i := range n`; `for range n` when the index is unused                                   | 1.22  |
| `v := v` before a closure or goroutine in a loop                 | delete it; loop variables are per-iteration                                                  | 1.22  |
| callback-style or slice-returning traversal APIs                 | `iter.Seq[V]`/`iter.Seq2[K, V]` and `for x := range seq`, where laziness or early exit helps | 1.23  |
| workaround wrappers for generic type aliases                     | `type Set[T comparable] = map[T]struct{}`                                                    | 1.24  |

### Slices, maps, strings

| Old pattern                                        | Replacement                                                                                                        | Since |
| -------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------ | ----- |
| `sort.Strings`, `sort.Ints`, `sort.Slice(s, less)` | `slices.Sort(s)`, `slices.SortFunc(s, func(a, b T) int { return cmp.Compare(a.K, b.K) })`, `slices.SortStableFunc` | 1.21  |
| search loops                                       | `slices.Contains`, `slices.Index`, `slices.IndexFunc`, `slices.ContainsFunc`                                       | 1.21  |
| `append([]T(nil), s...)`                           | `slices.Clone(s)`                                                                                                  | 1.21  |
| manual insert, delete, dedupe, reverse, compare    | `slices.Insert`, `slices.Delete`, `slices.Compact`, `slices.Reverse`, `slices.Equal`                               | 1.21  |
| map copy and compare loops                         | `maps.Clone`, `maps.Copy`, `maps.Equal`, `maps.DeleteFunc`                                                         | 1.21  |
| collect keys into a slice, then sort               | `slices.Sorted(maps.Keys(m))`; unsorted: `slices.Collect(maps.Keys(m))`                                            | 1.23  |
| batching by index arithmetic                       | `for chunk := range slices.Chunk(s, n)`                                                                            | 1.23  |
| multi-key comparison with nested `if`              | `cmp.Or(cmp.Compare(a.X, b.X), cmp.Compare(a.Y, b.Y))`                                                             | 1.22  |
| `if v == "" { v = def }`                           | `v := cmp.Or(os.Getenv("ADDR"), ":8080")` (first non-zero value; all arguments are evaluated)                      | 1.22  |
| `strings.Index` plus slicing                       | `strings.Cut`                                                                                                      | 1.18  |
| `HasPrefix` then `TrimPrefix`                      | `rest, ok := strings.CutPrefix(s, p)`; `CutSuffix`                                                                 | 1.20  |
| `for _, p := range strings.Split(s, ",")`          | `for p := range strings.SplitSeq(s, ",")`; `FieldsSeq`; `strings.Lines` (lines keep their `\n`)                    | 1.24  |
| `append(buf, fmt.Sprintf(...)...)`                 | `fmt.Appendf(buf, ...)`                                                                                            | 1.19  |
| manual string interning map                        | `unique.Make(s)` (a comparable `unique.Handle[T]`)                                                                 | 1.23  |

- `maps.Keys` and `maps.Values` return iterators, not slices (unlike the old `golang.org/x/exp/maps`). `slices.Sorted` returns a slice, so range over it with `for _, k := range`.
- `slices.Delete`, `Compact` and `Insert` return the updated slice; assign the result. `Delete` and `Compact` zero the vacated tail (Go 1.22+).
- `slices.SortFunc` takes a three-way `cmp` function, not a `less` function; a boolean-style comparison silently sorts wrongly if converted carelessly.

### Errors, context, sync, runtime

| Old pattern                                          | Replacement                                                                                                     | Since |
| ---------------------------------------------------- | --------------------------------------------------------------------------------------------------------------- | ----- |
| `err == ErrX`, `err.(*T)`                            | `errors.Is`, `errors.As`                                                                                        | 1.13  |
| multi-error libraries                                | `errors.Join(errs...)`; `fmt.Errorf` with several `%w`                                                          | 1.20  |
| `sync.Once` plus package variable plus getter        | `var load = sync.OnceValue(func() *T {...})`; `OnceValues` for `(T, error)`; `OnceFunc`                         | 1.21  |
| `atomic.AddInt64(&n, 1)` on a plain field            | `atomic.Int64`, `atomic.Bool`, `atomic.Pointer[T]`                                                              | 1.19  |
| `wg.Add(1); go func() { defer wg.Done(); f() }()`    | `wg.Go(f)`                                                                                                      | 1.25  |
| new context to outlive a request but keep its values | `context.WithoutCancel(ctx)`                                                                                    | 1.21  |
| goroutine that waits on `ctx.Done()` to run cleanup  | `stop := context.AfterFunc(ctx, cleanup)`                                                                       | 1.21  |
| cancellation with no reason attached                 | `context.WithCancelCause` (1.20), `WithTimeoutCause`/`WithDeadlineCause` (1.21), read with `context.Cause(ctx)` | 1.20  |
| `runtime.SetFinalizer`                               | `runtime.AddCleanup(obj, fn, arg)`; `arg` must not reference `obj` or the cleanup never runs                    | 1.24  |
| hand-rolled weak maps and caches                     | `weak.Make(p)`, `wp.Value()` returns nil once collected                                                         | 1.24  |
| `go.uber.org/automaxprocs` import                    | delete it; `GOMAXPROCS` follows the cgroup CPU limit on Linux                                                   | 1.25  |
| ad-hoc "dump a trace on error" machinery             | `trace.NewFlightRecorder(cfg)`, `Start`, then `WriteTo` when the event happens                                  | 1.25  |

### Standard library packages

| Old pattern                                                             | Replacement                                                                                                             | Since |
| ----------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- | ----- |
| `math/rand` global functions, `rand.Seed`                               | `math/rand/v2`: no seeding, `IntN`/`Int64N`/`N` naming, generic `rand.N(n)`; random bytes come from `crypto/rand`       | 1.22  |
| third-party router only for methods and path parameters                 | `mux.HandleFunc("GET /users/{id}", h)` and `r.PathValue("id")`                                                          | 1.22  |
| third-party structured logger in new code                               | `log/slog`; `slog.DiscardHandler` for a silent logger (1.24)                                                            | 1.21  |
| `reflect.TypeOf((*T)(nil)).Elem()`                                      | `reflect.TypeFor[T]()`                                                                                                  | 1.22  |
| `v.Interface().(T)` in reflection code                                  | `reflect.TypeAssert[T](v)`                                                                                              | 1.25  |
| `sql.NullString`, `sql.NullInt64`, ...                                  | `sql.Null[T]`                                                                                                           | 1.22  |
| `filepath.Join(base, userInput)` with manual prefix checks              | `root, err := os.OpenRoot(base)`, then `root.Open(name)`; cannot escape via `..` or symlinks                            | 1.24  |
| `json:",omitempty"` on `time.Time` or a struct (never omitted)          | `json:",omitzero"`; honors an `IsZero() bool` method                                                                    | 1.24  |
| `golang.org/x/crypto/sha3`, `/hkdf`, `/pbkdf2`                          | `crypto/sha3`, `crypto/hkdf`, `crypto/pbkdf2`                                                                           | 1.24  |
| `tools.go` with blank imports                                           | `tool` directives: `go get -tool pkg@version`, run with `go tool name`, `go install tool`, update with `go get -u tool` | 1.24  |
| hand-written cross-origin or CSRF token middleware for browser requests | `http.CrossOriginProtection`                                                                                            | 1.25  |
| `fmt.Sprintf("%s:%d", host, port)`                                      | `net.JoinHostPort(host, strconv.Itoa(port))` (correct for IPv6)                                                         | any   |

- Existing code on `zap`, `logrus`, `zerolog`, `chi` or `gorilla/mux` is not migrated as a drive-by. The table sets the default for new code and for dependencies that are used only for what the stdlib now does.
- `math/rand` itself is not deprecated (only `rand.Seed` and `rand.Read` are). Moving to `v2` changes the generated sequence for a given seed; code that relies on reproducing old sequences stays on v1.

### Tests

| Old pattern                                                            | Replacement                                          | Since |
| ---------------------------------------------------------------------- | ---------------------------------------------------- | ----- |
| `context.Background()` or `WithCancel` plus `defer cancel()` in a test | `t.Context()`                                        | 1.24  |
| `for i := 0; i < b.N; i++`                                             | `for b.Loop()`                                       | 1.24  |
| `os.Chdir` with manual restore                                         | `t.Chdir(dir)`                                       | 1.24  |
| `time.Sleep` and polling in tests of concurrent or timed code          | `testing/synctest`: `synctest.Test`, `synctest.Wait` | 1.25  |
| experimental `synctest.Run`                                            | `synctest.Test`                                      | 1.25  |

## Go 1.26

Use only when the `go` directive is 1.26 or later.

| Old pattern                                                  | Replacement                                                                                                                                          |
| ------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| `var t *T; if errors.As(err, &t)`                            | `if t, ok := errors.AsType[*T](err); ok`                                                                                                             |
| `func ptr[T any](v T) *T` helpers, temp variable plus `&tmp` | `new(expr)`, for example `Timeout: new(30 * time.Second)`                                                                                            |
| third-party fan-out slog handler                             | `slog.NewMultiHandler(h1, h2)`                                                                                                                       |
| ad-hoc test output paths                                     | `t.ArtifactDir()` (also on `B` and `F`), kept when run with `-artifacts`                                                                             |
| `NumField`/`Field(i)` and `NumMethod`/`Method(i)` loops      | `reflect.Type.Fields()`, `Methods()`, `Ins()`, `Outs()`; `reflect.Value.Fields()`, `Methods()`                                                       |
| `Read` then unread to inspect a buffer                       | `bytes.Buffer.Peek(n)`                                                                                                                               |
| `httputil.ReverseProxy{Director: ...}`                       | `Rewrite: func(pr *httputil.ProxyRequest) { pr.SetURL(target); pr.SetXForwarded() }` (`Rewrite` exists since 1.20; `Director` is deprecated in 1.26) |
| `rsa.EncryptPKCS1v15`/`DecryptPKCS1v15` for new encryption   | `rsa.EncryptOAEP` or `rsa.EncryptOAEPWithOptions`, or `crypto/hpke`                                                                                  |
| third-party HPKE (RFC 9180)                                  | `crypto/hpke`                                                                                                                                        |
| seeding crypto randomness in tests through injected readers  | `cryptotest.SetGlobalRandom(t, seed)` from `testing/cryptotest`                                                                                      |

- Toolchain changes that apply regardless of the directive: `go fix` runs the modernize analyzers; `go tool doc` is gone, use `go doc`; `go mod init` writes a `go` directive older than the toolchain, so set it deliberately with `go mod edit -go=1.N`; the Green Tea garbage collector is the default, so re-measure any hand-tuned `GOGC` before keeping it (keep `GOMEMLIMIT` where it reflects a real memory ceiling).
- The goroutine leak profile exists in 1.26 only behind `GOEXPERIMENT=goroutineleakprofile`.

## Go 1.27

Use only when the `go` directive is 1.27 or later.

| Old pattern                                                          | Replacement                                                                                                                             |
| -------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| package-level generic helper that belongs to one type                | generic method: `func (s Set[T]) Map[U comparable](f func(T) U) Set[U]`                                                                 |
| `strings.LastIndex` plus slicing                                     | `before, after, ok := strings.CutLast(s, sep)`; `bytes.CutLast`                                                                         |
| `github.com/google/uuid`, `gofrs/uuid` for generate, parse, print    | stdlib `uuid`: `uuid.New()`, `uuid.NewV4()`, `uuid.NewV7()`, `uuid.Parse`, `u.String()`                                                 |
| manual deep copy of `url.Values` or `*url.URL`                       | `vals.Clone()`, `u.Clone()`                                                                                                             |
| sign-correction after `big.Int.QuoRem` for floor or ceiling division | `q, r := new(big.Int).Divide(x, y, new(big.Int), big.Floor)` (`big.Trunc`, `big.Floor`, `big.Round`, `big.Ceil`)                        |
| `time.Sleep(d)` followed by `synctest.Wait()` in a bubble            | `synctest.Sleep(d)`                                                                                                                     |
| `httptest.NewServer` in tests that need fake time or no real socket  | `httptest.NewTestServer(t, handler)` (in-memory network, works in a synctest bubble, cleans itself up)                                  |
| `GOEXPERIMENT=goroutineleakprofile`                                  | the `goroutineleak` profile is always available in `runtime/pprof` and at `/debug/pprof/goroutineleak`                                  |
| `encoding/json` in new code that wants strictness or streaming       | `encoding/json/v2` with `encoding/json/jsontext`: `json.MarshalWrite(w, v)`, `json.UnmarshalRead(r, &v)`, options as trailing arguments |

- Generic methods: interface methods still cannot declare type parameters, and a generic method never satisfies an interface method. Keep a package-level function when the operation is part of an interface contract.
- Stdlib `uuid` has no namespace UUIDs (v3, v5) and does not implement `sql.Scanner` or `driver.Valuer`; it does implement text marshaling and `Compare`. Check what the project uses (`go mod why -m github.com/google/uuid`) before replacing the dependency. Prefer `NewV7` for database keys where index locality matters.
- `encoding/json/v2` is not a drop-in import swap. It rejects duplicate object names and invalid UTF-8, matches field names case-sensitively, and marshals nil slices and maps as `[]` and `{}` instead of `null`; `omitempty` is redefined in terms of the encoded JSON value. v1 behavior for each is available through options. Migrate one package at a time and test against real payloads. Existing `encoding/json` callers do not need to move.
- Toolchain changes: `go test` runs `stdversion`; `go fix` gained `atomictypes`, `embedlit`, `slicesbackward`, `unsafefuncs`, renamed `waitgroup` to `waitgroupgo` and dropped `fmtappendf`; `go mod tidy` in a `go 1.27` module merges `require` blocks into the two-block layout (direct, indirect).

## Deprecated and superseded APIs

| Deprecated or superseded                              | Use instead                                                                                          | Since |
| ----------------------------------------------------- | ---------------------------------------------------------------------------------------------------- | ----- |
| `io/ioutil`                                           | `io.ReadAll`, `os.ReadFile`, `os.WriteFile`, `os.MkdirTemp`, `os.CreateTemp`, `io.Discard`           | 1.16  |
| `rand.Seed`, `rand.Read` (`math/rand`)                | nothing (auto-seeded), `crypto/rand.Read`                                                            | 1.20  |
| `reflect.SliceHeader`, `reflect.StringHeader`         | `unsafe.Slice`, `unsafe.String`, `unsafe.SliceData`, `unsafe.StringData`                             | 1.21  |
| `crypto/elliptic` curve arithmetic                    | `crypto/ecdh` for key exchange, `crypto/ecdsa` for signatures                                        | 1.21  |
| `reflect.PtrTo`                                       | `reflect.PointerTo`                                                                                  | 1.22  |
| `runtime.GOROOT()`                                    | `go env GOROOT` from the go command in `PATH`                                                        | 1.24  |
| `cipher.NewOFB`, `NewCFBEncrypter`, `NewCFBDecrypter` | an AEAD mode (`cipher.NewGCM`), or `cipher.NewCTR` when unauthenticated streaming is really required | 1.24  |
| `golang.org/x/crypto/sha3`, `hkdf`, `pbkdf2`          | the `crypto/...` packages                                                                            | 1.24  |
| `synctest.Run`                                        | `synctest.Test`                                                                                      | 1.25  |
| `ReverseProxy.Director`                               | `ReverseProxy.Rewrite`                                                                               | 1.26  |
| `rsa.EncryptPKCS1v15`, `DecryptPKCS1v15`              | RSA-OAEP or HPKE                                                                                     | 1.26  |
| `tls.Config.Rand`                                     | default randomness; in tests `cryptotest.SetGlobalRandom(t, seed)`                                   | 1.27  |

`staticcheck` (SA1019, part of the curated lint config) reports uses of anything marked `Deprecated:`, including in dependencies.

## Raising the go directive

```bash
go mod edit -go=1.27   # then: go mod tidy
go get toolchain@patch # only if the module pins a toolchain line: latest patch of that toolchain
go fix ./... && go test -race ./...
```

Raising the directive changes behavior, not just what compiles. Default `GODEBUG` settings follow the `go` line of the main module. Check before the change ships:

| Directive reaches | Check                                                                                                                                                                                                                                                                                                                                       |
| ----------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1.22              | Loop variables become per-iteration. Code that relied on sharing one variable across iterations changes meaning (rare, almost always a bug fix)                                                                                                                                                                                             |
| 1.23              | `time.Timer`/`time.Ticker` channels become synchronous: no stale value after `Stop` or `Reset`, and `len(t.C)`/`cap(t.C)` are 0. Remove `if !t.Stop() { <-t.C }` drains and any code that polls the channel length. Unreferenced timers are collected without `Stop`                                                                        |
| 1.27              | Removed `GODEBUG` settings: a `godebug` line in `go.mod` or a `//go:debug` comment that still sets `asynctimerchan`, `tlsunsafeekm`, `tlsrsakex`, `tls3des`, `tls10server`, `x509keypairleaf` or `gotypesalias` to its old value fails the build. Find them with `grep -rn -e 'go:debug' -e '^godebug' --include='*.go' --include=go.mod .` |
| 1.27              | Tracebacks include `runtime/pprof` goroutine labels. If labels can carry sensitive values, set `GODEBUG=tracebacklabels=0`                                                                                                                                                                                                                  |

- A library's `go` directive is a minimum imposed on every importer. Keep it as low as the code needs, and never below what the code uses (`stdversion` enforces the second half).
- An application should track a supported release: only the two most recent major releases get security fixes.
- After the change: run `go fix ./...`, the full tests with `-race`, and benchmarks for hot paths. Runtime and compiler changes can shift performance in either direction.
- `GODEBUG` pins in `go.mod` (`godebug name=value`) are a temporary bridge; each one has a removal release listed in the GODEBUG history.

## Priority

When a code base is far behind, apply in this order.

1. Correctness and security: `errors.Is`/`errors.As`; removal of loop variable copies only after confirming the directive is 1.22+; `os.Root` for user-supplied paths; deprecated crypto (`CFB`/`OFB`, PKCS#1 v1.5 encryption, `x/crypto` packages now in stdlib); `net.JoinHostPort`; resolving removed `GODEBUG` settings before a 1.27 bump.
2. Mechanical readability, all applied by `go fix`: `any`, `min`/`max`, range over int, `slices`/`maps`, `strings.Cut*`, `wg.Go`, `t.Context()`, `b.Loop()`, `omitzero`.
3. Dependency removal, one dependency per change: multi-error libraries, `automaxprocs`, `tools.go`, `x/exp/slices` and `x/exp/maps`, UUID and router libraries where the stdlib covers the use.
4. Larger migrations, only on request: logger to `slog`, `math/rand` to `v2`, iterators in public APIs, `encoding/json/v2`.

## Checking what a Go version provides

- Release notes, one page per release: `https://go.dev/doc/go1.N` (for example `https://go.dev/doc/go1.26`). Authoritative for language, toolchain, runtime and library changes.
- Release history, minor (security) releases and the support policy: `https://go.dev/doc/devel/release`. Releases ship twice a year, in February and August.
- `GODEBUG` settings and the release that removes each: `https://go.dev/doc/godebug`.
- The exact API added in a release, offline: `$(go env GOROOT)/api/go1.N.txt`. To find when a symbol appeared: `grep -l 'func CutLast' "$(go env GOROOT)"/api/go1.*.txt`.
- `go doc pkg.Symbol` shows the documentation of the installed toolchain, including `Deprecated:` notes; pkg.go.dev marks each stdlib symbol with the release that added it.
- Security announcements: the `golang-announce` mailing list; known vulnerabilities per module at `https://pkg.go.dev/vuln/`, checked with `govulncheck ./...`.
- Design background for a feature: the Go blog, `https://go.dev/blog/`.

Do not state from memory that an API exists in a given release when the toolchain is at hand; check with `go doc` or the `api/` files.

## Related

- `references/refactoring.md` for staging a large sweep and for `//go:fix inline` migrations.
- `references/lint.md` for the `modernize` linter and golangci-lint configuration.
- `references/gopls.md` for editor quick fixes and safe renames.
- `references/dependency-management.md` for the `go` and `toolchain` directives, `tool` directives and dependency updates.
- `references/testing.md` for `synctest`, `t.Context()` and test artifacts.
- `references/security.md` for `os.Root`, crypto choices and `govulncheck`.
- `references/performance.md` for PGO and garbage collector tuning.
