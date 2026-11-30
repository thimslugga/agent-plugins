# Troubleshooting and debugging

How to find the root cause of a Go bug, crash, hang, race, build failure or flaky test, and the bug patterns to look for first. Read it when something is wrong with existing code, or when reviewing a diff for latent bugs.

## Contents

- [Triage by symptom](#triage-by-symptom)
- [Method](#method)
- [Panic and fatal error signatures](#panic-and-fatal-error-signatures)
- [Common bugs](#common-bugs)
- [Build and module errors](#build-and-module-errors)
- [Concurrency debugging](#concurrency-debugging)
- [Test debugging and flaky tests](#test-debugging-and-flaky-tests)
- [Runtime diagnostics: GOTRACEBACK and GODEBUG](#runtime-diagnostics-gotraceback-and-godebug)
- [Delve and core dumps](#delve-and-core-dumps)
- [Production debugging](#production-debugging)
- [Code review red flags](#code-review-red-flags)
- [Related](#related)

## Triage by symptom

| Symptom                                                   | First move                                                             | Then                                                                                                               |
| --------------------------------------------------------- | ---------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| Does not compile                                          | `go build ./... 2>&1`, then `go vet ./...`                             | [Build and module errors](#build-and-module-errors)                                                                |
| Wrong output, logic bug                                   | Write a failing test that pins the behavior                            | [Common bugs](#common-bugs)                                                                                        |
| Panic or crash                                            | Read the whole trace; rerun with `GOTRACEBACK=all`                     | [Panic and fatal error signatures](#panic-and-fatal-error-signatures)                                              |
| Works sometimes, fails sometimes                          | `go test -race -count=20 ./pkg/...`                                    | [Concurrency debugging](#concurrency-debugging), [Test debugging and flaky tests](#test-debugging-and-flaky-tests) |
| Hang, frozen process                                      | Goroutine dump: `kill -QUIT <pid>` or `/debug/pprof/goroutine?debug=2` | [Reading a goroutine dump](#reading-a-goroutine-dump)                                                              |
| Memory grows over time                                    | Goroutine count first, then two heap profiles compared with `-base`    | [Goroutine leaks](#goroutine-leaks), `references/profiling.md`                                                     |
| High CPU                                                  | 30 s CPU profile; check for a spinning `select` loop                   | `references/profiling.md`                                                                                          |
| High latency, p99 spikes, more cores do not help          | Mutex and block profiles, then an execution trace                      | `references/profiling.md`                                                                                          |
| Behavior changed after a `go` directive or toolchain bump | Check the `GODEBUG` history for the affected package                   | [Runtime diagnostics](#runtime-diagnostics-gotraceback-and-godebug)                                                |

Most Go bugs are one of: an ignored error, a nil dereference, a missing `cancel` or `Close`, a data race, or a shadowed variable. Check those before anything exotic.

## Method

Do not write a fix before you can explain why the bug happens.

1. State expected versus actual behavior, and what changed: `git log --oneline -20`, then `git bisect start; git bisect bad; git bisect good <rev>` when a known-good revision exists (`git bisect run go test -run TestX ./pkg/` automates it).
2. Get the full error: `go build ./... 2>&1`, `go vet ./...`, `go test -count=1 -v ./pkg/...`, `scripts/check`. Go errors carry file and line; go there first.
3. Reproduce in a test and make it deterministic. `-count=1` defeats the test cache; `-run 'TestName/subtest'` isolates one case.
4. Rule out the outside world before reading more code: hit the API with `curl -v`, query the database directly, check DNS, certificates (`openssl s_client -connect host:443 -brief`), credentials, environment variables, disk space, and clock skew. Schema drift, expired credentials, pool exhaustion and config differences between environments cause a large share of "code" bugs.
5. If the service has metrics, traces or an error tracker, read them before instrumenting anything. Ask the user which tools exist when the code does not show them.
6. Find similar code that works and list every difference (config, initialization order, error handling, dependency versions).
7. Form one hypothesis, change one thing, observe. If the hypothesis was wrong, revert the change before trying the next one.
8. Trace backward from where the bad value was consumed to where it was created, and fix it there. A nil check at the crash site usually hides a constructor that accepted nil.
9. Verify: the failing test passes, `go test -race ./...` passes, `scripts/check` is clean.
10. Then ask how to make the bug class impossible: validate at the constructor or API boundary, add a regression test, add a log line or metric that would have shown it.

Rules that keep the search honest:

- Check callers and upstream validation before reporting a function as broken. Code that looks wrong in isolation may be unreachable with bad input. If context only lowers the severity, still report it at the lower severity and name the guarantee it depends on.
- Temporary instrumentation is fine locally: `fmt.Fprintf(os.Stderr, "DEBUG f: v=%q\n%s\n", v, debug.Stack())` shows who called. Remove it before finishing. In production use `log/slog`, never `fmt.Println`.
- Escalate tools in order: test and print, then `-race`, then goroutine dump, then profiles, then Delve.
- Stop and restart from step 1 when: you are proposing a fix you cannot explain, each fix reveals a new failure, you changed several things at once, or you are blaming the compiler or stdlib. After three failed fixes, question the design, not the line.

## Panic and fatal error signatures

A `panic:` can be recovered in the same goroutine. A `fatal error:` cannot be recovered at all and kills the process.

| Message                                                                         | Cause                                                                                                                           | Fix                                                                               |
| ------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------- |
| `panic: runtime error: invalid memory address or nil pointer dereference`       | Nil pointer, nil map value, use of a result after an ignored error, unset struct field                                          | Find where the value should have been set; fix the constructor or the error check |
| `panic: assignment to entry in nil map`                                         | Write to a `var m map[K]V` that was never made                                                                                  | `make` it in the constructor. Reads of a nil map are fine                         |
| `panic: runtime error: index out of range [5] with length 3`                    | Unchecked index or slice bound                                                                                                  | Check `len` first; empty input is the usual trigger                               |
| `panic: interface conversion: interface {} is string, not int`                  | Type assertion without comma-ok                                                                                                 | `v, ok := x.(T)`                                                                  |
| `panic: send on closed channel` / `close of closed channel`                     | Receiver closed the channel, or two closers                                                                                     | Only the single sender closes; with several senders, close after `wg.Wait()`      |
| `panic: sync: negative WaitGroup counter`                                       | More `Done` than `Add`                                                                                                          | Pair them; prefer `wg.Go`                                                         |
| `fatal error: concurrent map writes` / `concurrent map read and map write`      | Unsynchronized map access                                                                                                       | Mutex around the map; confirm with `-race`                                        |
| `fatal error: all goroutines are asleep - deadlock!`                            | Every goroutine is blocked. The runtime reports this only when *all* are blocked, so a server with a listener never triggers it | Read the dump; see [Deadlocks](#deadlocks)                                        |
| `fatal error: sync: unlock of unlocked mutex`                                   | Double unlock, or unlocking a copied mutex                                                                                      | `defer mu.Unlock()` directly after `Lock`; pointer receivers                      |
| `fatal error: stack overflow` (`goroutine stack exceeds 1000000000-byte limit`) | Unbounded recursion, often a `String()` or `Error()` method that formats its own receiver with `%v`                             | Break the recursion; convert to a plain type before formatting                    |
| `WARNING: DATA RACE`                                                            | Race detector report                                                                                                            | See [Data races](#data-races)                                                     |

## Common bugs

The pattern, how it shows up, and the fix. Code is given only where the trap is not obvious.

### Nil and interfaces

- **Typed nil in an interface.** A nil `*MyError` stored in an `error` is not `== nil`, so `if err != nil` fires and `err.Error()` may panic. Never declare `var err *MyError` and return it as `error`; return a literal `nil`.

  ```go
  func work() error {
  	var err *MyError // nil pointer
  	return err       // non-nil error holding a nil pointer
  }
  ```

- **Using a result before checking its error.** When `err != nil`, the other results are unspecified. Check first.

- **Missing map key returns the zero value**, which for a pointer type is nil. Use `v, ok := m[k]`.

- **Pointer receivers and interface satisfaction.** With methods on `*T`, only `*T` implements the interface. `T does not implement I (method M has pointer receiver)` means pass `&v`.

### Scope and control flow

- **`:=` shadows an outer variable**, most often `err`: the inner block assigns a new variable and the outer one stays nil. Declare the other result with `var` and assign with `=`. The `shadow` vet analyzer finds these but is off in the house config because of false positives; run it ad hoc when hunting: `go run golang.org/x/tools/go/analysis/passes/shadow/cmd/shadow@latest ./...`.
- **Bare `break` inside `select` or `switch` in a `for`** leaves only the `select` or `switch`. Use a labeled break or `return`.
- **`fallthrough`** runs the next case body without testing its condition. List values instead: `case "a", "b":`.
- **Missing `return` after `http.Error`** (or after any error response). The handler keeps running, which turns a failed auth check into a bypass.
- **Loop variable capture.** With a `go` directive of 1.22 or later each iteration has its own variable. In a module whose `go.mod` still says less than 1.22 the old shared-variable behavior applies, whatever toolchain builds it.
- **`init()` order** is by dependency across packages and by file name within a package, so adding a file can reorder it. Initialize explicitly from `main`; keep `init` for self-contained registration.

### Defer, exit and recover

- **Deferred arguments are evaluated at the `defer` statement**, not at return. Wrap in a closure to read the final value.
- **`defer` in a loop** runs only when the function returns, so files, locks and rows pile up. Move the loop body into a function.
- **`os.Exit` and `log.Fatal` skip all deferred calls.** Keep `main` as `if err := run(); err != nil { ...; os.Exit(1) }` and put the defers in `run`.
- **`recover` works only in the panicking goroutine.** A panic in a child goroutine kills the process regardless of a `recover` in the parent. Each goroutine that must survive needs its own deferred recover.
- **A write error can surface at `Close`.** For files opened for writing, check the `Close` error (named result plus deferred closure, or an explicit `Close` on the success path).

### Errors

- **Discarded errors** (`v, _ := f()`, a bare `json.Unmarshal(...)`, an unchecked `http.ListenAndServe`) are the top source of "impossible" states. `errcheck` in `scripts/check` finds them.
- **`err == ErrX` fails once anything wraps the error.** Use `errors.Is` and `errors.As`.
- **`errors.Is` returns false although the cause looks right:** some layer formatted the error with `%v`. That is correct when the layer chose not to expose it. If callers must inspect it, the layer that owns that contract switches to `%w`; do not convert every `%v` to `%w` by reflex.
- **Reporting timeouts:** test `errors.Is(err, context.DeadlineExceeded)` on the returned error, or use `context.Cause(ctx)`, instead of comparing `ctx.Err()` with `==`.

### Context and resources

- **Dropped `cancel`** from `WithCancel`, `WithTimeout` or `WithDeadline` leaks the timer and child context until the parent ends. `defer cancel()` on the next line; `go vet` (`lostcancel`) reports it.
- **Request context used for work that outlives the request.** `go process(r.Context(), ...)` is canceled when the handler returns. Use `context.WithoutCancel(r.Context())` (keeps values, drops cancellation) and give the work its own timeout.
- **`context.Background()` passed mid-call-chain** detaches the work from cancellation and deadlines. Propagate the caller's `ctx`.
- **Unclosed `resp.Body`** leaks the connection; close it even when the body is not read. `bodyclose` finds it.
- **Unclosed `sql.Rows`** holds a pool connection, and the pool runs dry under load. `defer rows.Close()` right after the error check and check `rows.Err()` after the loop. Use `QueryRow` for a single row and `Exec` for statements that return no rows; `Query` for those leaks the connection.
- **`http.DefaultClient` and `http.Get` have no timeout.** One stuck peer hangs the goroutine forever. Set `Client.Timeout` or use a request context with a deadline.

### Slices, maps, strings and numbers

- **`append` on a sub-slice overwrites the parent's elements** when capacity remains. Cap it with a full slice expression: `b := a[:2:2]`.
- **Map iteration order is random.** Sort the keys (`slices.Sorted(maps.Keys(m))`) before output, comparison or hashing. A test that passes "most of the time" often depends on this.
- **`len(s)` counts bytes and `s[i]` is a byte.** Slicing can split a rune. Use `utf8.RuneCountInString`, `for _, r := range s`, or `[]rune(s)`.
- **`strings.Trim(s, "abc")` strips a set of characters from both ends,** not a substring: `strings.Trim("application/json", "application/")` is `"js"`. Use `TrimPrefix`, `TrimSuffix` or `CutPrefix`.
- **Integer conversions wrap silently:** `int8(256) == 0`, `int32(math.MaxInt64) == -1`. Range-check values from outside before narrowing.
- **JSON numbers decoded into `any` are `float64`.** Asserting `.(int)` panics, and integers above 2^53 lose precision. Decode into a typed struct, or call `dec.UseNumber()`.
- **Unexported struct fields are skipped by `encoding/json`** with no error; `Marshal` gives `{}`. `go vet` (`structtag`) reports a tag on an unexported field.
- **An `iota` enum starting at 0** makes the first constant equal to "not set". Reserve 0 for `Unknown` unless the zero value is a real default.
- **`t1 == t2` on `time.Time`** compares the monotonic reading and the location pointer too, so a value that went through JSON or a database differs from the original. Use `t1.Equal(t2)`; `t.Round(0)` strips the monotonic reading.
- **`regexp.MustCompile` inside a hot function** recompiles on every call. Compile once in a package-level `var`.
- **`filepath.Join(base, userInput)` does not confine the path:** `Join` cleans `..` and happily returns `/etc/passwd`. Use `os.Root`; see `references/security.md`.

### Goroutines, channels and sync

- **`wg.Add(1)` inside the goroutine** races with `wg.Wait()`. Use `wg.Go(func() { ... })` (Go 1.25+), or `Add` before the `go` statement. `go vet` (`waitgroup`) reports the misplaced `Add`.

- **Copied `sync` types** (value receiver, struct assignment, pass by value) lock a copy. Pointer receivers; `go vet` (`copylocks`) reports it.

- **Receive from a closed channel never blocks,** so a `select` case on it spins at 100% CPU delivering zero values. Use `v, ok := <-ch` and set `ch = nil` when `!ok`; a nil channel blocks forever and disables the case.

  ```go
  for ch != nil {
  	select {
  	case v, ok := <-ch:
  		if !ok {
  			ch = nil
  			continue
  		}
  		handle(v)
  	case <-ctx.Done():
  		return ctx.Err()
  	}
  }
  ```

- **`select` with `default` in a `for`** is a busy loop. Remove `default` and block on the channels plus `ctx.Done()`.

- **`time.After` in a hot loop** allocates a timer per iteration. For a repeating interval use `time.NewTicker` with `defer t.Stop()`.

## Build and module errors

| Error text                                                                  | Cause                                                                                                                                                              | Fix                                                                                            |
| --------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------- |
| `declared and not used`, `"x" imported and not used`                        | Go rejects unused locals and imports                                                                                                                               | Delete them, or `_ = x` while debugging; `scripts/fmt` (goimports) fixes imports               |
| `undefined: X` although X exists                                            | File excluded by a build tag or `_GOOS`/`_GOARCH` suffix, declared in a `_test.go` file, in another package and unexported, or in a cgo file while `CGO_ENABLED=0` | `go list -f '{{.GoFiles}} {{.IgnoredGoFiles}}' ./pkg` shows what the build sees                |
| `build constraints exclude all Go files in ...`                             | No file matches the current `GOOS`, `GOARCH`, tags or cgo setting                                                                                                  | Check `go env GOOS GOARCH CGO_ENABLED` and the `-tags` in use                                  |
| `T does not implement I (method M has pointer receiver)`                    | Value used where only `*T` has the method                                                                                                                          | Pass `&v`                                                                                      |
| `T does not implement I (missing method M)` or `(wrong type for method M)`  | Signature drift, often after a dependency upgrade                                                                                                                  | Compare `have` and `want` in the message                                                       |
| `import cycle not allowed`                                                  | Two packages import each other                                                                                                                                     | Move the shared type into a third package, or define an interface at the consumer              |
| `use of internal package ... not allowed`                                   | Importing `internal/` from outside its parent tree                                                                                                                 | Use the public API or move the code                                                            |
| `no required module provides package X; to add it: go get X`                | Dependency missing from `go.mod`                                                                                                                                   | Run the suggested `go get`                                                                     |
| `missing go.sum entry for module providing package X`                       | `go.sum` out of date                                                                                                                                               | `go mod tidy`                                                                                  |
| `updates to go.mod needed`                                                  | `go.mod` is stale and the build runs with `-mod=readonly` (the default)                                                                                            | `go mod tidy`, commit the result                                                               |
| `inconsistent vendoring`                                                    | `vendor/` does not match `go.mod`                                                                                                                                  | `go mod vendor`                                                                                |
| `go.mod requires go >= 1.N (running go 1.M; GOTOOLCHAIN=local)`             | Toolchain older than the `go` directive and automatic download disabled                                                                                            | Install the newer toolchain or unset `GOTOOLCHAIN=local`                                       |
| `verifying module: checksum mismatch`                                       | Module content differs from `go.sum` or the checksum database, for example a re-pushed tag                                                                         | Do not delete `go.sum` to silence it. `go clean -modcache`, retry, then investigate the module |
| `410 Gone` or `404` from `sum.golang.org` or the proxy for a private module | Private path sent to the public proxy and checksum database                                                                                                        | `go env -w GOPRIVATE=example.com/org/*`                                                        |
| `ambiguous import: found package X in multiple modules`                     | A package moved between modules and both versions are required                                                                                                     | Upgrade both modules so that only one provides the package                                     |
| `pattern X: no matching files found`                                        | `//go:embed` path does not exist relative to the source file                                                                                                       | Fix the path; embed cannot reach outside the package directory                                 |
| `cgo: C compiler "gcc" not found`, linker `undefined reference to ...`      | cgo needs a C toolchain and the C library's headers and libs                                                                                                       | Install them and check `pkg-config`; or build pure Go with `CGO_ENABLED=0`                     |

Module and build inspection:

```bash
go env                          # GOOS, GOARCH, CGO_ENABLED, GOFLAGS, GOPROXY, GOPRIVATE, GOTOOLCHAIN
go version -m ./bin/app         # toolchain, module versions and build settings baked into a binary
go list -m all                  # resolved version of every module
go mod why -m example.com/mod   # why a module is required
go mod graph                    # who requires which version (filter for the module)
go mod verify                   # module cache matches go.sum
go build -x ./...               # every compiler, linker and cgo command
go clean -cache -testcache      # rule out a stale build or test cache (rarely the cause)
```

Cross-compiling sets `CGO_ENABLED=0` by default, which silently drops every file that imports `"C"`. That is the usual reason a package builds natively and fails with `undefined` for another `GOOS`.

## Concurrency debugging

### Data races

```bash
go test -race ./...
go test -race -count=20 -run TestSuspect ./pkg/...
go build -race -o app-race ./cmd/app       # run under realistic load in staging
GORACE="halt_on_error=1 log_path=/tmp/race" ./app-race
```

- The detector reports only races on code paths that executed, so absence of a report proves nothing about untested paths. It never reports false positives: every report is a real race.
- Cost is roughly 5 to 10 times the memory and 2 to 20 times the run time. Use it in tests and staging, not as the production build.
- A report has two stacks, the conflicting accesses (`Write at ... by goroutine 7`, `Previous read at ... by goroutine 6`), plus where each goroutine was created. The fix belongs to whatever owns the shared variable, not to the line that happened to lose.
- Usual sources: a shared map or slice, a counter without `sync/atomic`, a struct published to another goroutine before it is fully initialized, closures writing captured variables, tests sharing package-level state under `t.Parallel()`.
- Do not fix a race by adding `time.Sleep`. Guard the data or pass ownership through a channel.

### Reading a goroutine dump

Get one with any of:

```bash
kill -QUIT 12345                                   # dumps all stacks to stderr and exits; Ctrl-\ in a terminal
curl -s 'localhost:6060/debug/pprof/goroutine?debug=2' > goroutines.txt   # full stacks, process keeps running
curl -s 'localhost:6060/debug/pprof/goroutine?debug=1'                    # identical stacks grouped with a count
```

In code, `pprof.Lookup("goroutine").WriteTo(os.Stderr, 2)` writes the same output. A test that hits `-timeout` prints the dump by itself.

Each goroutine starts with a header such as `goroutine 42 [chan receive, 12 minutes]:` and ends with `created by pkg.Func in goroutine 7`.

| State                                                                  | Meaning                                                                   |
| ---------------------------------------------------------------------- | ------------------------------------------------------------------------- |
| `running`, `runnable`                                                  | Working or waiting for a CPU; many `runnable` means CPU saturation        |
| `chan receive`, `chan send`, `select`                                  | Blocked on a channel; fine for an idle worker, a leak if the peer is gone |
| `chan receive (nil chan)`, `chan send (nil chan)`, `select (no cases)` | Blocked forever by construction                                           |
| `sync.Mutex.Lock`, `sync.RWMutex.RLock`, `sync.RWMutex.Lock`           | Waiting for a lock; find the goroutine that holds it                      |
| `sync.WaitGroup.Wait`, `sync.Cond.Wait`                                | Waiting for other goroutines                                              |
| `IO wait`                                                              | Parked on the network poller; normal for idle connections                 |
| `syscall`                                                              | In a blocking system call or a cgo call                                   |
| `sleep`                                                                | In `time.Sleep`                                                           |

Use the `debug=1` form to find leaks: one stack with a count in the thousands is the leak. The wait duration separates long-stuck goroutines from idle ones.

### Deadlocks

- **Lock order inversion:** goroutine A holds `mu1` and waits for `mu2` while B holds `mu2` and waits for `mu1`. In the dump both are in `sync.Mutex.Lock` and their stacks show which lock each took earlier. Fix by acquiring locks in one global order, or by not holding a lock across a call into other code.
- **Self-deadlock:** a method that holds a lock calls another method that takes the same lock. `sync.Mutex` is not reentrant, and a recursive `RLock` deadlocks as soon as a writer is waiting. Split into a locked public method and an unlocked internal one.
- **Channel with no peer:** a send on an unbuffered channel after the receiver returned early (typical on an error path), or a receive from a channel nobody closes. Give the channel a buffer sized for every sender, or `select` on `ctx.Done()` as well.
- **`wg.Wait()` that never returns:** a `Done` is missing on some path. Use `wg.Go` or `defer wg.Done()` as the first statement.
- **Lock held across blocking I/O or a channel operation** stalls everything behind it and looks like a deadlock under load. Copy what you need under the lock, release it, then block.

### Goroutine leaks

Symptoms: memory grows slowly, the goroutine count rises, CPU stays flat.

- Watch the count: `runtime.NumGoroutine()`, or the `go_goroutines` metric where Prometheus is in use.
- Compare two `goroutine?debug=1` dumps taken minutes apart; the stack whose count grows is the leak.
- Go 1.27+: the `goroutineleak` profile lists goroutines that are blocked on something unreachable: `curl 'localhost:6060/debug/pprof/goroutineleak?debug=2'`. In Go 1.26 it requires building with `GOEXPERIMENT=goroutineleakprofile`.
- In tests, `go.uber.org/goleak` (`defer goleak.VerifyNone(t)`, or `goleak.VerifyTestMain(m)` in `TestMain`) fails a test that leaves goroutines behind. Add it only when the project already uses it or the user agrees to the dependency.

Usual causes: a receive loop on a channel that is never closed and has no `ctx.Done()` case; a sender blocked because the receiver gave up; an unclosed `resp.Body`; a ticker or background worker with no stop path. Every goroutine needs a stop condition that the code can point to.

## Test debugging and flaky tests

Reproduce the bug in a test before fixing it, then widen the table with boundary cases (empty, zero, negative, overflow, whitespace, duplicate) to find the edge of the failure.

```bash
go test -run 'TestName/subcase' -v -count=1 ./pkg/...   # one case, no cache
go test -count=100 -failfast -run TestSuspect ./pkg/... # confirm flakiness
go test -race -count=20 ./pkg/...                       # races behind the flake
go test -shuffle=on ./...                               # order dependence; prints the seed
go test -shuffle=1700000000 ./pkg/...                  # replay a failing order with the printed seed
go test -parallel 1 -p 1 ./...                          # no parallel tests, one package at a time
go test -timeout 30s ./pkg/...                          # turn a hang into a goroutine dump
go test -cpu 1,4 ./pkg/...                              # vary GOMAXPROCS
```

| Cause of flakiness                                                | How to confirm                                                       | Fix                                                                                                            |
| ----------------------------------------------------------------- | -------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------- |
| Shared mutable state (package variables, singletons, environment) | Fails with `-shuffle=on` or with `t.Parallel()`, passes in isolation | Per-test state; `t.Setenv`, `t.Cleanup`                                                                        |
| Order dependence                                                  | Passes with `-run` alone, fails in the suite, or the reverse         | Each test builds its own preconditions                                                                         |
| Timing: `time.Sleep` as synchronization, real timeouts            | Fails under `-race`, `-cpu 1` or on a loaded CI runner               | Synchronize with channels or `sync.WaitGroup`; use `testing/synctest` (Go 1.25+) for code that depends on time |
| Fixed ports                                                       | `bind: address already in use`                                       | Listen on port `0` and read the address back; `httptest.NewServer`                                             |
| Shared files or directories                                       | Fails only in parallel                                               | `t.TempDir()`                                                                                                  |
| Map iteration order                                               | Output order differs between runs                                    | Sort before comparing                                                                                          |
| Goroutine that outlives the test                                  | `panic: Log in goroutine after TestX has completed`                  | Stop and wait for it in `t.Cleanup`                                                                            |
| Real clock, time zone or locale                                   | Fails at midnight, at month end, or only in CI                       | Inject the clock; fixed `time.Location`                                                                        |

`synctest.Test(t, func(t *testing.T) { ... })` runs the body in a bubble with a fake clock that advances only when every goroutine in the bubble is blocked, and `synctest.Wait()` blocks until they are. Timeouts and tickers become instant and deterministic. It does not cover real network or file I/O.

## Runtime diagnostics: GOTRACEBACK and GODEBUG

`GOTRACEBACK` controls what an unrecovered panic or fatal error prints:

| Value              | Output                                                                    |
| ------------------ | ------------------------------------------------------------------------- |
| `none`             | No stacks                                                                 |
| `single` (default) | The panicking goroutine only                                              |
| `all`              | All user goroutines                                                       |
| `system`           | All goroutines including runtime ones                                     |
| `crash`            | As `system`, then aborts with `SIGABRT` so that the OS writes a core dump |

- Run services with `GOTRACEBACK=all`: a crash from one goroutine is often explained by what the others were doing. `debug.SetTraceback("all")` sets it from code.
- `debug.SetCrashOutput(f, debug.CrashOptions{})` duplicates the fatal crash output to a file, for when stderr is lost.

Useful `GODEBUG` settings (comma-separated, read at start):

| Setting                         | Shows                                                                              |
| ------------------------------- | ---------------------------------------------------------------------------------- |
| `gctrace=1`                     | One line per GC cycle on stderr                                                    |
| `schedtrace=1000`               | Scheduler state every 1000 ms; add `scheddetail=1` for per-P and per-M detail      |
| `inittrace=1`                   | Time and allocations of each package's `init`                                      |
| `tracebackancestors=N`          | Extends goroutine tracebacks with the stacks that created them, N generations deep |
| `netdns=go+1` or `netdns=cgo+1` | Forces the pure-Go or the cgo DNS resolver and prints which one is used            |
| `http2debug=2`                  | Verbose HTTP/2 frame logging                                                       |

- Reading `gctrace`: in `gc 123 @45.67s 4%: ... 512->300->150 MB, ...` the `4%` is the share of time spent in GC since start, and the three sizes are heap at GC start, heap at GC end, and live heap. A share above about 10%, or a live heap that climbs across cycles, points to over-allocation or a leak.
- Reading `schedtrace`: a persistently long run queue with `idleprocs=0` is CPU saturation; `threads` far above `gomaxprocs` means many goroutines are in blocking syscalls or cgo.
- `GODEBUG` also holds compatibility switches that keep old behavior for modules with an older `go` directive. When behavior changes after raising the directive, look up the package in the Go GODEBUG history; a `//go:debug name=value` line in `package main` or a `godebug` block in `go.mod` pins the old behavior while the code is fixed.

## Delve and core dumps

Delve (`dlv`) is the Go debugger; gdb does not understand goroutines well. Install: `go install github.com/go-delve/delve/cmd/dlv@latest`. Reach for it when prints and tests cannot show the state, for example to inspect a hung process or a core file.

```bash
dlv debug ./cmd/app -- --flag=v             # build without optimizations and debug
dlv test ./pkg -- -test.run 'TestName$'     # debug one test
dlv exec ./bin/app -- --flag=v              # debug an existing binary
dlv attach 12345                            # attach to a running process (pauses it)
dlv core ./bin/app core.12345               # post-mortem on a core dump
dlv --headless --listen=127.0.0.1:2345 --api-version=2 exec ./bin/app   # for an editor to connect
```

| Command                                         | Use                                              |
| ----------------------------------------------- | ------------------------------------------------ |
| `break main.run`, `break file.go:42`            | Set a breakpoint                                 |
| `condition <id> i == 99`                        | Stop only when the expression is true            |
| `continue`, `next`, `step`, `stepout`           | Run, step over, step into, step out              |
| `print expr`, `locals`, `args`                  | Inspect values                                   |
| `goroutines`, `goroutine <id>`, `goroutines -t` | List goroutines, switch to one, list with stacks |
| `stack` (`bt`), `frame <n>`                     | Stack trace, select a frame                      |
| `watch -w x`                                    | Stop when the variable is written                |

- An optimized binary shows `<optimized out>` and jumps between lines. Build the debug target with `go build -gcflags='all=-N -l'`; `dlv debug` and `dlv test` do this themselves.
- Do not build with `-ldflags='-s -w'` when the binary must be debuggable or when its core dumps must be readable.
- `dlv attach` needs ptrace permission: the same user plus `kernel.yama.ptrace_scope=0`, or root; in a container, the `SYS_PTRACE` capability. Attaching stops the process, so prefer a goroutine dump and profiles on a live production service.
- Core dump of a crash: run with `GOTRACEBACK=crash` and `ulimit -c unlimited`, then `dlv core <binary> <core>` with the exact binary that crashed. Inside: `goroutines`, `goroutine <id>`, `bt`, `frame <n>`, `locals`.
- Core dump of a live or hung process without killing it: `gcore <pid>` (from gdb), then `dlv core`.

## Production debugging

1. **Capture before restarting.** A restart destroys the evidence. Take at least a goroutine dump (`?debug=2`), a heap profile, a 30 s CPU profile, and a mutex profile if contention is suspected.

2. **Check process and host state:**

   ```bash
   ls /proc/12345/fd                    # open file descriptors; compare the count with ulimit -n
   ss -s                                # socket summary
   ss -tanp                             # sockets with owning process; filter for pid=12345
   dmesg -T                             # look for oom-kill lines
   ```

3. **Analyze offline** with `go tool pprof` against the binary that produced the profiles.

Which profile for which symptom (capture and analysis are in `references/profiling.md`):

| Symptom                                | Grab                                                                                                                            |
| -------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| High CPU                               | CPU profile, `/debug/pprof/profile?seconds=30`                                                                                  |
| Memory growth                          | Two heap profiles minutes apart, diffed with `go tool pprof -base`                                                              |
| GC pressure, allocation churn          | `allocs` profile (`-sample_index=alloc_space`)                                                                                  |
| Hang, leak, deadlock                   | `goroutine` profile (`debug=1` or `debug=2`)                                                                                    |
| Slow with idle CPU, lock contention    | `mutex` and `block` profiles; they stay empty until `runtime.SetMutexProfileFraction` and `runtime.SetBlockProfileRate` are set |
| Latency spikes, scheduler or GC pauses | Execution trace, `/debug/pprof/trace?seconds=5`                                                                                 |

- Never expose `/debug/pprof` on a public listener: it leaks stacks and memory contents and lets anyone start a CPU profile. Serve it from a separate loopback or internal-only listener. The blank import `net/http/pprof` registers on `http.DefaultServeMux`, so a server that uses the default mux exposes it by accident.
- A CPU profile over HTTP needs the server's `WriteTimeout` to exceed the profile duration.
- Log at component boundaries (request in, external call out, result back) with `log/slog` and a request ID on every line, so that the failing hop is visible. Do not add entry and exit logs to every function.
- For HTTP client problems, `httputil.DumpRequestOut(req, true)` and `httputil.DumpResponse(resp, true)` show the bytes on the wire. They include credentials; use them locally only. Read the body of a 4xx or 5xx response before discarding it: it usually states the reason.

## Code review red flags

| Pattern                                                                                                                                                      | Risk                                                  |
| ------------------------------------------------------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------- |
| `v, _ := f()`; call whose error result is dropped                                                                                                            | Silent failure                                        |
| `fmt.Errorf("...: %v", err)` where callers use `errors.Is`/`errors.As` on the cause; or `%w` exposing an internal error the package does not want in its API | Broken inspection, or an accidental API contract      |
| `err == ErrX`, `err.(*T)`                                                                                                                                    | Breaks on wrapped errors                              |
| `var err *MyError ... return err`                                                                                                                            | Typed nil is a non-nil `error`                        |
| `:=` re-declaring `err` or a result in an inner block                                                                                                        | Outer variable stays unset                            |
| `go func() { ... }()` with no stop condition, context or wait                                                                                                | Goroutine leak; unrecovered panic kills the process   |
| `wg.Add(1)` inside the goroutine                                                                                                                             | `Wait` may return early                               |
| Value receiver or by-value copy of a struct holding `sync.Mutex` or `sync.WaitGroup`                                                                         | Locks a copy                                          |
| Package-level map or slice written without a mutex                                                                                                           | Data race; fatal on maps                              |
| `close(ch)` by a receiver or by one of several senders                                                                                                       | Panic on send or double close                         |
| `for { select { ... default: } }`                                                                                                                            | Busy loop                                             |
| `for { v := <-ch ... }` or a `select` receive without the `ok` check                                                                                         | Spins on zero values after close                      |
| Receive loop with no `ctx.Done()` case on a channel nobody closes                                                                                            | Goroutine leak                                        |
| `defer` inside a loop                                                                                                                                        | Resources held until the function returns             |
| `time.After` inside a hot loop                                                                                                                               | Timer allocation per iteration                        |
| `context.WithTimeout` or `WithCancel` without `defer cancel()`                                                                                               | Context and timer leak                                |
| `go work(r.Context())` from a handler                                                                                                                        | Canceled when the handler returns                     |
| `http.Get`, `http.DefaultClient`, `&http.Client{}` without `Timeout`                                                                                         | Hangs forever on a stuck peer                         |
| HTTP response without `defer resp.Body.Close()`                                                                                                              | Connection leak                                       |
| `db.Query` without `rows.Close()` and `rows.Err()`; `Query` for `INSERT`/`UPDATE`                                                                            | Pool exhaustion                                       |
| `http.Error(...)` not followed by `return`                                                                                                                   | Handler continues past the failed check               |
| `log.Fatal` or `os.Exit` in a function with defers, or outside `main`                                                                                        | Cleanup skipped                                       |
| `x.(T)` without comma-ok on outside data                                                                                                                     | Panic                                                 |
| `int32(n)`, `int(u64)` on outside values without a range check                                                                                               | Silent truncation                                     |
| `filepath.Join(base, userInput)` then open                                                                                                                   | Path traversal                                        |
| `strings.Trim(s, "prefix")`                                                                                                                                  | Strips a character set, not the prefix                |
| `t1 == t2` on `time.Time`                                                                                                                                    | False for equal instants                              |
| `iota` enum whose zero constant has meaning                                                                                                                  | Unset value indistinguishable from the first constant |
| `regexp.MustCompile` or `json.Marshal` of large values in a hot path                                                                                         | CPU and allocation cost per call                      |
| `fallthrough`                                                                                                                                                | Next case runs unconditionally                        |
| Bare `break` inside `select`/`switch` within a `for`                                                                                                         | Loop does not exit                                    |
| Output or comparison that depends on map iteration order                                                                                                     | Non-deterministic result, flaky test                  |

## Related

- `references/profiling.md`: pprof capture and analysis, execution tracer, escape analysis and compiler diagnostics.
- `references/concurrency.md`: designing goroutine lifecycles, channels and sync correctly in new code.
- `references/safety.md`: nil, slice, map and conversion safety patterns.
- `references/errors.md`: the `%w` versus `%v` rule, sentinels and error types.
- `references/context.md`: cancellation, deadlines and context values.
- `references/testing.md`: test structure, `synctest`, fuzzing.
- `references/observability.md`: logging, metrics and tracing set up before the incident.
- `references/security.md`: path traversal, pprof exposure and other exploitable variants of these bugs.
- `references/dependency-management.md`: module resolution, proxies and upgrades.

## Sources

- Go diagnostics: <https://go.dev/doc/diagnostics>
- Data race detector: <https://go.dev/doc/articles/race_detector>
- GODEBUG history: <https://go.dev/doc/godebug>
- Delve: <https://github.com/go-delve/delve>
