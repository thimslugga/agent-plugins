# Testing

How to write, structure and run Go tests: table-driven tests, helpers, HTTP handlers and clients, integration tests, fakes, concurrency checks, fuzzing, examples and coverage. Read it when writing or reviewing `_test.go` files or debugging a flaky or slow test.

## Contents

- [Defaults](#defaults)
- [Commands](#commands)
- [Files and names](#files-and-names)
- [Table-driven tests](#table-driven-tests)
- [Helpers and fixtures](#helpers-and-fixtures)
- [Parallel tests](#parallel-tests)
- [HTTP testing](#http-testing)
- [Integration tests and build tags](#integration-tests-and-build-tags)
- [Fakes and mocks](#fakes-and-mocks)
- [Concurrency: race detector, leaks, synctest](#concurrency-race-detector-leaks-synctest)
- [Fuzzing](#fuzzing)
- [Examples](#examples)
- [Coverage](#coverage)
- [Benchmarks](#benchmarks)
- [testify (only when the project already uses testify)](#testify-only-when-the-project-already-uses-testify)
- [Review checklist](#review-checklist)
- [Related](#related)

## Defaults

- Use stdlib `testing`. Add no assertion, mock or clock library unless the project already imports it or the user asks for it.
- Table-driven tests with a `name` field, each case run through `t.Run`.
- New packages get black-box tests (`package foo_test`). Use the internal package (`package foo`) only to reach unexported identifiers.
- Assert observable behavior and the public contract, not internals. A test coupled to internals must be rewritten on every refactor and proves nothing about the contract.
- Every test passes when run alone and in any order: no shared mutable state, no dependence on another test's side effects. Check with `go test -shuffle=on`.
- Unit tests do no network, disk (beyond `t.TempDir`) or sleep-based waiting. Anything that needs a real service is an integration test behind a build tag.
- Failure messages follow `Func(input) = got, want want`, with got before want.
- `t.Fatal` when continuing would panic or mislead (failed setup, nil result); `t.Error` otherwise, so one run reports every broken case.
- Compare errors with `errors.Is`/`errors.As` (`errors.AsType[T]`, Go 1.26+), never by `==` on a possibly wrapped error or by matching the message text.
- Run with `-race` in CI.

## Commands

```bash
go test ./...                              # all tests (also runs a vet subset)
go test -run 'TestName' ./pkg/...          # -run is an unanchored regexp
go test -run 'TestName/case_name' ./...    # one subtest; spaces in names become _
go test -run 'Test(Add|Sub)$' ./...        # several tests
go test -skip 'TestSlow' ./...             # exclude by regexp
go test -race ./...                        # race detector
go test -count=1 ./...                     # bypass the test cache
go test -shuffle=on ./...                  # random order; prints the seed to replay
go test -failfast -v ./...                 # stop at first failure, verbose
go test -timeout 60s ./...                 # whole-binary timeout (default 10m), dumps all stacks
go test -tags=integration ./...            # include integration tests
go test -fuzz=FuzzName -fuzztime=30s ./pkg # fuzz one target in one package
go test -bench=. -benchmem -run '^$' ./... # benchmarks only
go test -cover ./...                       # coverage summary
```

- `-count=N` with `-race` is the first tool for a flaky test: `go test -race -count=100 -run 'TestName$' ./pkg`.
- Go 1.27+: `go test` runs the `stdversion` vet check, which fails on stdlib APIs newer than the `go` directive in `go.mod`. Raise the directive or stop using the API; do not silence it.

## Files and names

- One test file per source file: `foo.go` is tested by `foo_test.go`. Never name a test file after a function. Split a very large test file only by concern, keeping the source file name as prefix (`foo_edgecases_test.go`).
- Order test functions like the functions they test appear in the source file.
- `TestAdd` (function), `TestStore_Get` (method), `BenchmarkAdd`, `FuzzAdd`, `ExampleAdd`.
- To test an unexported identifier from a black-box package, re-export it in `export_test.go` (`package foo`, compiled only for tests) instead of switching the whole test file to the internal package.
- Test inputs live in `testdata/` (ignored by the go tool, resolved relative to the package directory, which is the test's working directory).

## Table-driven tests

```go
func TestParseSize(t *testing.T) {
	t.Parallel()

	tests := []struct {
		name    string
		in      string
		want    int64
		wantErr error
	}{
		{name: "bytes", in: "42", want: 42},
		{name: "kibibytes", in: "2KiB", want: 2048},
		{name: "empty", in: "", wantErr: size.ErrSyntax},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			t.Parallel()

			got, err := size.Parse(tt.in)
			if !errors.Is(err, tt.wantErr) {
				t.Fatalf("Parse(%q) error = %v, want %v", tt.in, err, tt.wantErr)
			}
			if got != tt.want {
				t.Errorf("Parse(%q) = %d, want %d", tt.in, got, tt.want)
			}
		})
	}
}
```

- Name every case; the name is what `-run` selects and what the failure prints. Use keyed fields once a case has more than two or three fields.
- `errors.Is(err, nil)` is true only for a nil error, so one `wantErr` field covers both the success and failure rows.
- Compare composite values with `slices.Equal`, `maps.Equal` or `reflect.DeepEqual`. Use `github.com/google/go-cmp` for readable diffs only when the project already depends on it.
- Do not put branching logic in the table (`if tt.setupX`); when cases need different setup or assertions, write separate test functions, or give the case a `setup func(t *testing.T)` field.
- A `map[string]struct{...}` table gives random case order for free; a slice keeps failures in a stable order. Either is fine, stay consistent within a package.
- No `tt := tt` copy: loop variables are per-iteration (Go 1.22+).

## Helpers and fixtures

- `t.Helper()` is the first statement of every helper, so failures point at the caller.
- Helpers take `t testing.TB` first, fail with `t.Fatalf` themselves and return only the value; do not return an error for the test to check.
- Register teardown with `t.Cleanup` inside the helper that created the resource, not `defer` in the test. Cleanups run after all parallel subtests finish; a `defer` in the parent runs before them.
- `t.TempDir()` for scratch directories (removed automatically). `t.Setenv` and `t.Chdir` (Go 1.24+) restore on cleanup.
- `t.Context()` (Go 1.24+) replaces `context.Background()` in tests; it is cancelled just before cleanups run.
- Go 1.26+: write files that should survive for inspection to `t.ArtifactDir()` and run with `-artifacts`; without the flag the directory is temporary.
- Use fixed timestamps (`time.Date(...)`) and fixed IDs in fixtures. Build fixtures with a small constructor per test file (`newUser(t, opts)`) rather than shared package-level pointers that tests can mutate.
- Golden files: compare output with `testdata/<name>.golden` and rewrite them under a package-level `-update` flag (`var update = flag.Bool("update", false, "rewrite golden files")`, run with `go test ./pkg -update`). Review the golden diff like code.
- `TestMain(m *testing.M)` only for process-wide setup (one container, one leak check). It must call `m.Run()`; from Go 1.15 the exit code is propagated without an explicit `os.Exit`.
- A hanging test: rely on `-timeout` (it dumps every goroutine stack) and bound the operation under test with `context.WithTimeout(t.Context(), d)`. Do not add a watchdog goroutine that panics.

## Parallel tests

- Call `t.Parallel()` first in the test and in each subtest when cases are independent. A parallel subtest pauses until its parent function returns, then runs with its siblings.
- `t.Setenv` and `t.Chdir` panic in a parallel test or one with a parallel ancestor: process-wide state and parallelism do not mix.
- Do not `t.Parallel()` tests that share a database, a port, a package-level variable or a golden file being updated.
- With `-race`, parallel tests are the cheapest way to surface data races in the code under test.

## HTTP testing

| Under test                                           | Use                                                                                                  |
| ---------------------------------------------------- | ---------------------------------------------------------------------------------------------------- |
| A handler or middleware                              | `httptest.NewRequest` + `httptest.NewRecorder`, call `ServeHTTP` directly                            |
| Routing, path values, middleware chain               | Send the request through the real `http.Handler` (the mux), not the bare handler function            |
| An HTTP client of yours                              | `httptest.NewServer(handler)` with a stub handler; point the client at `srv.URL`, use `srv.Client()` |
| Client or server with timeouts, retries, keep-alives | Go 1.27+: `httptest.NewTestServer(t, handler)` inside a `synctest.Test` bubble                       |

```go
func TestCreateUser(t *testing.T) {
	tests := []struct {
		name string
		body string
		want int
	}{
		{name: "valid", body: `{"name":"alice"}`, want: http.StatusCreated},
		{name: "bad json", body: `{`, want: http.StatusBadRequest},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			req := httptest.NewRequest(http.MethodPost, "/users", strings.NewReader(tt.body))
			req.Header.Set("Content-Type", "application/json")
			rec := httptest.NewRecorder()

			api.NewRouter(fakeStore{}).ServeHTTP(rec, req)

			if rec.Code != tt.want {
				t.Errorf("POST /users status = %d, want %d; body: %s", rec.Code, tt.want, rec.Body)
			}
		})
	}
}
```

- `httptest.NewRequest` is for server-side tests (it panics on a bad request line and sets `RequestURI`); it is not valid for `http.Client.Do`. For client-side requests use `http.NewRequestWithContext`.
- `r.PathValue("id")` is populated only when the request goes through the `http.ServeMux`. Calling the handler function directly leaves it empty unless the test calls `req.SetPathValue`.
- Assert status, the headers that matter and the decoded body. Decode JSON into a struct and compare values; do not compare raw JSON strings.
- `defer srv.Close()` (or `t.Cleanup(srv.Close)`) for `httptest.NewServer`; `NewTestServer` registers its own cleanup. Close `resp.Body` in client tests.
- `httptest.NewTestServer` (Go 1.27+) uses an in-memory network, so it works inside a synctest bubble where a real socket would not. Send requests with `srv.Client()`.

## Integration tests and build tags

```go
//go:build integration

package store_test
```

- Tag every file that needs an external service with `//go:build integration` and run them with `go test -tags=integration ./...`. Plain `go test ./...` then stays fast and hermetic.
- `go vet` and golangci-lint do not see tagged files by default. Pass the tag too (`go vet -tags=integration ./...`, `golangci-lint run --build-tags integration`), otherwise the files rot uncompiled.
- Take connection details from the environment and skip, do not fail, when they are absent: `dsn := os.Getenv("TEST_DATABASE_URL"); if dsn == "" { t.Skip("TEST_DATABASE_URL not set") }`.
- Start shared services once (in `TestMain` or outside the test binary, for example a compose file under `testdata/`). Wait for readiness by polling the service with a deadline, never with a fixed `time.Sleep`.
- Isolate each test: run it in a transaction that is rolled back in `t.Cleanup`, or truncate and reseed before each test. Tests sharing one database must not use `t.Parallel()` unless each gets its own schema or database.
- Keep schema and seed SQL in `testdata/` and load them with `//go:embed` or `os.ReadFile`; check every error from the load (a silently ignored read gives an empty schema and confusing failures).
- `testing.Short()` with `go test -short` is the lighter alternative for tests that are merely slow, not dependent on external services.
- Coverage from integration tests appears only when the tag is passed to the coverage run.

## Fakes and mocks

- The seam is a small interface (1 to 3 methods) declared in the consuming package, with the dependency passed to the constructor. Substitute interfaces, not concrete types. Do not add an interface to production code only to mock it when a real implementation (in-memory store, `httptest` server, `t.TempDir`) is cheap.
- Default to a hand-written fake in the `_test.go` file. Function fields let each test case set behavior without a framework:

```go
type fakeStore struct {
	getUser func(ctx context.Context, id string) (*user.User, error)
}

func (f fakeStore) GetUser(ctx context.Context, id string) (*user.User, error) {
	return f.getUser(ctx, id)
}
```

- Prefer asserting on the result and on state the fake recorded (a slice of calls) over asserting exact call sequences; call-order assertions pin the implementation.
- An in-memory fake shared by several packages lives in a sibling test-support package (for example `storetest`), kept honest by running the same test suite against the fake and the real implementation.
- Time: inject `now func() time.Time` (or a tiny clock interface) for code that reads the clock; use `testing/synctest` for code that sleeps, uses timers or context deadlines. A fake-clock library such as `clockwork` only when the project already uses it.
- Randomness: inject the source (`*rand.Rand` from `math/rand/v2` with a fixed seed) rather than using the global functions.
- Mock libraries (testify `mock`, generated mocks) only when the project already uses them; see the testify section.

## Concurrency: race detector, leaks, synctest

- `go test -race ./...` in CI for every package; it finds only races that the tests actually execute, so concurrent code needs tests that run it concurrently.
- Goroutine leaks, in order of preference:
  - Run the test in a `synctest.Test` bubble: it waits for every goroutine started in the bubble and fails if they are deadlocked when the test function returns.
  - Go 1.27+: the `goroutineleak` profile in `runtime/pprof` (also `/debug/pprof/goroutineleak`) reports goroutines blocked on a primitive that can never be unblocked. Go 1.26 has it behind `GOEXPERIMENT=goroutineleakprofile`.
  - `go.uber.org/goleak` when the project already uses it: `goleak.VerifyTestMain(m)` in `TestMain` for a whole package, or `defer goleak.VerifyNone(t)` per test (not combinable with `t.Parallel()`). Pass `goleak.IgnoreCurrent()` to ignore goroutines that already existed.

`testing/synctest` (Go 1.25+) runs a test in a bubble with a fake clock. Time advances only when every goroutine in the bubble is durably blocked, so timeouts, tickers and retries are tested instantly and deterministically.

```go
func TestFetchTimeout(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		ctx, cancel := context.WithTimeout(t.Context(), 5*time.Second)
		defer cancel()

		time.Sleep(5*time.Second - time.Nanosecond)
		synctest.Wait()
		if err := ctx.Err(); err != nil {
			t.Fatalf("before deadline: ctx.Err() = %v, want nil", err)
		}

		time.Sleep(time.Nanosecond)
		synctest.Wait()
		if err := ctx.Err(); !errors.Is(err, context.DeadlineExceeded) {
			t.Fatalf("after deadline: ctx.Err() = %v, want DeadlineExceeded", err)
		}
	})
}
```

- `synctest.Wait()` blocks until every other goroutine in the bubble is durably blocked. Call it before asserting on state that background goroutines produce, instead of sleeping or polling.
- Go 1.27+: `synctest.Sleep(d)` is `time.Sleep(d)` followed by `synctest.Wait()`.
- Durably blocked means blocked on something only the bubble can release: channels created in the bubble, `time.Sleep`, timers, `sync.WaitGroup.Wait`, `sync.Cond.Wait`. Blocking on a mutex, on network or file I/O, or on a system call is not durable, so the clock will not advance. Replace real sockets with `net.Pipe` or `httptest.NewTestServer` (Go 1.27+).
- Inside the bubble function, `t.Run`, `t.Parallel` and `t.Deadline` must not be called. Put the table loop and `t.Run` outside and call `synctest.Test` inside each subtest.
- Every goroutine started in the bubble must exit before the function returns; cancel contexts and close channels at the end of the test.
- `synctest.Test` is the stable API. Never use the Go 1.24 experimental `synctest.Run`.

## Fuzzing

```go
func FuzzParseSize(f *testing.F) {
	for _, seed := range []string{"", "42", "2KiB", "-1"} {
		f.Add(seed)
	}
	f.Fuzz(func(t *testing.T, in string) {
		n, err := size.Parse(in)
		if err != nil {
			return
		}
		out := size.Format(n)
		if back, err := size.Parse(out); err != nil || back != n {
			t.Errorf("round trip of %q: Parse(Format(%d) = %q) = %d, %v", in, n, out, back, err)
		}
	})
}
```

- Fuzz parsers, decoders and anything that takes untrusted bytes or strings. Assert properties (round trip, no panic, output invariants, agreement with a reference implementation), not specific outputs.
- Fuzz arguments are limited to `string`, `[]byte`, `bool`, `byte`, `rune`, the sized and unsized integer types, and `float32`/`float64`. Decode structured input from `[]byte` inside the target.
- `go test` without `-fuzz` runs the seed corpus (`f.Add` values plus `testdata/fuzz/FuzzXxx/*`) as ordinary tests. `-fuzz` accepts exactly one target in one package, and runs until failure unless `-fuzztime` is set.
- A failing input is written to `testdata/fuzz/FuzzXxx/`. Commit it: it is the regression test. Reproduce with `go test -run 'FuzzXxx/<file name>'`.
- The fuzz target must be deterministic and fast, with no shared state between calls.

## Examples

`ExampleXxx` functions in `_test.go` files are compiled, run by `go test` and rendered by `go doc` and pkg.go.dev. Put them in the black-box `foo_test` package so they prove the exported API is usable.

| Function name               | Attached to                                                    |
| --------------------------- | -------------------------------------------------------------- |
| `Example()`                 | the package                                                    |
| `ExampleParse()`            | function `Parse`                                               |
| `ExampleStore_Get()`        | method `Get` of `Store`                                        |
| `ExampleStore_Get_cached()` | a named variant; the suffix must start with a lowercase letter |

- `// Output:` as the last comment makes the example a test; stdout must match (leading and trailing whitespace trimmed).
- `// Unordered output:` when line order is not stable (map iteration, concurrency).
- With no output comment the example is compiled but never run, so it verifies nothing beyond the build.
- A misspelled identifier in the name is reported by `go vet` (the `tests` analyzer).

## Coverage

```bash
go test -coverprofile=cover.out ./...
go tool cover -func=cover.out # per function, total on the last line
go tool cover -html=cover.out # uncovered lines in red
go test -race -covermode=atomic -coverpkg=./... -coverprofile=cover.out ./...
```

| Mode     | Records                       | Use                                                      |
| -------- | ----------------------------- | -------------------------------------------------------- |
| `set`    | statement ran (default)       | normal runs                                              |
| `count`  | executions per statement      | finding rarely taken paths                               |
| `atomic` | count, safe under concurrency | default whenever `-race` is set; use with parallel tests |

- Coverage finds untested code; it does not measure assertion quality. A test that calls a function and ignores the result still counts. Read the uncovered lines, do not chase a percentage.
- Go reports statement coverage, not branch coverage: a fully covered function can still have an untested branch outcome.
- Without `-coverpkg=./...`, each package counts only its own tests, so code exercised from another package's tests looks uncovered.
- Exclude generated code before applying any threshold.

## Benchmarks

```go
func BenchmarkParseSize(b *testing.B) {
	for _, in := range []string{"42", "2KiB", "1048576MiB"} {
		b.Run(in, func(b *testing.B) {
			b.ReportAllocs()
			for b.Loop() {
				size.Parse(in)
			}
		})
	}
}
```

- Use `for b.Loop()` (Go 1.24+), not a `b.N` loop: setup before the loop is excluded from timing and the loop body is not optimized away.
- One `b.Run` sub-benchmark per variant or input size; the sub-benchmark name is what comparison tooling keys on.
- Measurement method (`-count`, `benchstat`, noise control, profiling, regression gates) is in `references/benchmarking.md`.

## testify (only when the project already uses testify)

Apply this section only when `go.mod` already requires `github.com/stretchr/testify` or the user asks for it. Do not introduce testify into a stdlib-only test suite, and do not mix styles within a package. testify wraps `*testing.T`; everything above still applies.

- `require` stops the test (`t.FailNow`); `assert` records the failure and continues. Use `require` for preconditions whose failure would make later lines panic or mislead (setup errors, nil checks), `assert` for the verifications.
- Argument order is always `(expected, actual)`. Swapping it produces a backwards diff.
- Errors: `ErrorIs`/`ErrorAs` for wrapped errors, never `Equal(ErrNotFound, err)`. `NoError` before using the result, with `require`.
- `Equal` is `reflect.DeepEqual` plus exact type match (`int32(1)` is not equal to `1`), so two pointers are equal when their pointees are; `EqualValues` converts to a common type first; `Same` checks pointer identity.
- Useful beyond the basics: `ElementsMatch` (order-insensitive), `InDelta` (floats), `JSONEq`, `WithinDuration`, `Len`, `Contains`, `Eventually` and `EventuallyWithT` (polling; prefer synctest for time-driven code).
- Build `assert.New(t)`/`require.New(t)` inside each subtest from that subtest's `t`. An instance created in the parent and used inside `t.Run` attributes failures to the parent while the broken subtest reports `PASS`.
- `require` must be called from the test goroutine (it calls `t.FailNow`); use `assert` inside goroutines the test starts.
- Enable the `testifylint` linter in the project's golangci-lint config for a testify code base.

Mocks (`github.com/stretchr/testify/mock`):

```go
type mockSender struct{ mock.Mock }

func (m *mockSender) Send(ctx context.Context, to string, msg Message) error {
	return m.Called(ctx, to, msg).Error(0)
}

func (m *mockSender) Lookup(ctx context.Context, id string) (*User, error) {
	args := m.Called(ctx, id)
	u, _ := args.Get(0).(*User) // nil-safe: Return(nil, err) must not panic
	return u, args.Error(1)
}

func TestPlace(t *testing.T) {
	m := new(mockSender)
	m.On("Send", mock.Anything, "buyer@example.com", mock.AnythingOfType("Message")).Return(nil).Once()

	err := NewOrderService(m).Place(t.Context(), order)

	require.NoError(t, err)
	m.AssertExpectations(t)
}
```

| Need                                   | API                                                                                             |
| -------------------------------------- | ----------------------------------------------------------------------------------------------- |
| Match any value, by type, by predicate | `mock.Anything`, `mock.AnythingOfType("string")`, `mock.MatchedBy(func(to string) bool {...})`  |
| Call count                             | `.Once()`, `.Twice()`, `.Times(n)`; `.Maybe()` makes the call optional                          |
| Side effect                            | `.Run(func(args mock.Arguments) {...})` before `.Return(...)`                                   |
| Different result per call              | chain separate `On(...).Return(...).Once()` expectations; they are consumed in order            |
| Replace an expectation                 | keep the `*mock.Call` and call `.Unset()`, then register the new one                            |
| Verify                                 | `AssertExpectations(t)`, `AssertCalled`, `AssertNotCalled`, `AssertNumberOfCalls(t, "Send", 2)` |

- Always call `AssertExpectations(t)` (or register it with `t.Cleanup`); without it, expectations that were never met pass silently.
- A call with no matching expectation fails the test or panics. Typed accessors (`args.Int(0)`, `args.Error(1)`, `args.String(0)`) panic on a type mismatch.
- Define the mock in the `_test.go` file of the consumer, against the consumer's interface.

Suites (`github.com/stretchr/testify/suite`): keep existing suites working, do not add new ones; plain test functions with helpers and `t.Cleanup` cover the same need.

- Order: `SetupSuite`, then per test `SetupTest`, `TestXxx`, `TearDownTest`, then `TearDownSuite`.
- A suite runs only through a launcher `func TestXxxSuite(t *testing.T) { suite.Run(t, new(XxxSuite)) }`; without it no test in the suite runs and nothing reports that.
- `s.Equal(...)` behaves like `assert`; use `s.Require()` for stopping checks. Suite tests share the suite struct, so they do not support `t.Parallel()`.

## Review checklist

- Every table case has a name and runs under `t.Run`; failures print input, got and want.
- No test depends on order, wall-clock sleeps, real network, or an uncleaned global.
- Helpers call `t.Helper()` first; resources are released with `t.Cleanup`.
- Errors are checked with `errors.Is`/`errors.As`; no error from setup is discarded.
- Parallel tests do not use `t.Setenv`/`t.Chdir` or shared state.
- Integration tests carry the build tag and skip when their service is not configured.
- Concurrent code is tested under `-race`; time-dependent code uses `synctest`, not `time.Sleep`.
- No new test dependency was added to a project that did not already have it.
- New exported API has at least one `Example` when its use is not obvious.

## Related

- `references/benchmarking.md` for benchmark methodology and `benchstat`.
- `references/concurrency.md` for goroutine lifecycle rules the tests should enforce.
- `references/database.md` for database test patterns.
- `references/ci.md` for wiring tests, race detection and coverage into pipelines.
- `references/lint.md` for test-related linters (`thelper`).
- `references/errors.md` for the error contracts tests assert on.
