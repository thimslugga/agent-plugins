# Profiling

How to find the hotspot: which profile to take for which symptom, how to collect and read it with `go tool pprof`, when to switch to the execution tracer, how to ask the compiler why code allocates or is not inlined, and which runtime metrics to watch. Read it when something is slow, memory grows, or goroutines pile up, and before changing any code for performance.

## Contents

- [Pick the instrument](#pick-the-instrument)
- [Collecting profiles](#collecting-profiles)
- [Reading a profile with pprof](#reading-a-profile-with-pprof)
- [Profile signatures](#profile-signatures)
- [Execution tracer](#execution-tracer)
- [Compiler analysis](#compiler-analysis)
- [Profile-guided optimization](#profile-guided-optimization)
- [Runtime diagnostics and metrics](#runtime-diagnostics-and-metrics)
- [Related](#related)
- [Sources](#sources)

## Pick the instrument

| Symptom                                              | Instrument                                         | How                                                      |
| ---------------------------------------------------- | -------------------------------------------------- | -------------------------------------------------------- |
| High CPU, slow function                              | CPU profile                                        | `-cpuprofile`, or `/debug/pprof/profile?seconds=30`      |
| GC pressure, high `allocs/op`                        | Heap profile, `alloc_objects`                      | `-memprofile`, or `/debug/pprof/allocs`                  |
| Large allocations, memory spikes                     | Heap profile, `alloc_space`                        | same data, `-sample_index=alloc_space`                   |
| Memory grows over time                               | Heap profile, `inuse_space`, two snapshots         | `/debug/pprof/heap`, compare with `-base`                |
| Leak of many small objects                           | Heap profile, `inuse_objects`                      | same data                                                |
| Goroutine count grows, requests hang                 | Goroutine profile                                  | `/debug/pprof/goroutine`; `?debug=2` for a readable dump |
| Leaked goroutines specifically                       | Goroutine leak profile (Go 1.27+)                  | `/debug/pprof/goroutineleak`                             |
| CPU high but throughput flat, more cores do not help | Mutex profile                                      | `/debug/pprof/mutex`, enable first                       |
| Goroutines waiting on channels, locks, `select`      | Block profile                                      | `/debug/pprof/block`, enable first                       |
| Latency high but CPU low                             | Goroutine and block profiles, then execution trace | Shows waiting, which a CPU profile cannot                |
| Tail latency from GC pauses, scheduling delay        | Execution trace                                    | `-trace`, or `/debug/pprof/trace?seconds=5`              |
| Many OS threads                                      | `threadcreate` profile                             | Usually cgo or blocking syscalls                         |
| Unexpected allocation in a known function            | Escape analysis                                    | `go build -gcflags=-m`                                   |

A CPU profile samples on-CPU stacks at 100 Hz. It does not see time spent blocked on I/O, locks, or sleeping. If CPU use is low and the service is slow, a CPU profile is the wrong instrument.

Start with pprof (cheap, aggregate). Go to the tracer when pprof does not explain the latency or a timeline is needed.

## Collecting profiles

From a benchmark or test (no server needed):

```bash
go test -run='^$' -bench='^BenchmarkParse$' -cpuprofile=cpu.prof ./pkg/parser
go test -run='^$' -bench='^BenchmarkParse$' -memprofile=mem.prof ./pkg/parser
go test -run='^$' -bench='^BenchmarkParse$' -blockprofile=block.prof -mutexprofile=mutex.prof ./pkg/parser
```

Take CPU and memory profiles in separate runs. Profiled runs are not valid timing samples.

From a running service, over `net/http/pprof`:

```bash
go tool pprof 'http://localhost:6060/debug/pprof/profile?seconds=30' # CPU
curl -o heap.prof http://localhost:6060/debug/pprof/heap             # save for later or for -base
curl -o goroutines.txt 'http://localhost:6060/debug/pprof/goroutine?debug=2'
curl -o trace.out 'http://localhost:6060/debug/pprof/trace?seconds=5'
```

- CPU profiles need load during the capture and about 30 seconds to be representative. Any server or proxy write timeout in front of the endpoint must exceed the capture duration.
- Save profiles to files. A file can be diffed, shared, and reopened; a URL capture cannot.

Exposing the endpoints:

- `import _ "net/http/pprof"` registers handlers on `http.DefaultServeMux`. If the public server uses the default mux, the profiles are public. They leak stack traces and memory contents and allow CPU-burning requests.
- Serve pprof from a separate listener bound to localhost or an admin network, on its own mux, enabled by configuration. Put authentication in front of it if it is reachable beyond localhost.

```go
func debugMux() *http.ServeMux {
	mux := http.NewServeMux()
	mux.HandleFunc("/debug/pprof/", pprof.Index) // also serves heap, allocs, goroutine, block, mutex
	mux.HandleFunc("/debug/pprof/cmdline", pprof.Cmdline)
	mux.HandleFunc("/debug/pprof/profile", pprof.Profile)
	mux.HandleFunc("/debug/pprof/symbol", pprof.Symbol)
	mux.HandleFunc("/debug/pprof/trace", pprof.Trace)
	return mux
}
```

Serve it with an `http.Server` on `127.0.0.1:6060` that is shut down with the rest of the program.

From code, for a CLI or batch job: `pprof.StartCPUProfile(f)` with a deferred `pprof.StopCPUProfile()`; `pprof.WriteHeapProfile(f)`, or `pprof.Lookup("goroutine").WriteTo(f, 0)` for a named profile. Call `runtime.GC()` before a heap snapshot when exact live-heap numbers matter.

Block and mutex profiles are off by default:

```go
runtime.SetMutexProfileFraction(5) // record about 1 in 5 contention events; 0 disables
runtime.SetBlockProfileRate(1)     // 1 records every blocking event; n samples one event per n ns blocked; 0 disables
```

Use `SetBlockProfileRate(1)` only while debugging. In production use a sampled rate such as `1_000_000` (one event per millisecond blocked) and disable both after the investigation.

## Reading a profile with pprof

```bash
go tool pprof cpu.prof                         # interactive
go tool pprof -http=:8080 cpu.prof             # web UI: flame graph, graph, top, source, disassembly
go tool pprof -top -cum -nodecount=20 cpu.prof # one-shot report, good for scripts and agents
```

Every interactive command is also a flag: `top` is `-top`, `list Parse` is `-list=Parse`, `peek X` is `-peek=X`. Prefer the one-shot form when no human is at the prompt.

Order of work:

| Step | Command                    | What it answers                                                     |
| ---- | -------------------------- | ------------------------------------------------------------------- |
| 1    | `top`                      | Which functions spend the most themselves (`flat`)                  |
| 2    | `top -cum`                 | Which application functions the cost flows through                  |
| 3    | `list <regexp>`            | Which source line; left column flat, right column cumulative        |
| 4    | `peek <regexp>`            | Who calls it and what it calls; too many calls or expensive callees |
| 5    | `-http=:8080`, flame graph | Whole picture when the call graph is unfamiliar                     |

Columns: `flat` is time or bytes in the function body itself; `cum` includes everything it calls; `sum%` is the running total of `flat%`.

- When `top` is dominated by `runtime.*` functions (`mallocgc`, `memmove`, `scanobject`, `gcBgMarkWorker`), those are symptoms. Run `top -cum` or `peek runtime.mallocgc` to find the application code that causes them.
- `list` needs the source tree at the paths recorded in the binary. Run it from the checkout the binary was built from.

Other commands worth knowing:

| Command or flag                                                                   | Use                                                                            |
| --------------------------------------------------------------------------------- | ------------------------------------------------------------------------------ |
| `tree`                                                                            | Call tree with cost per level, more context than `peek`                        |
| `traces`                                                                          | Raw sampled stacks; finds unexpected call paths                                |
| `disasm <regexp>`, `weblist <regexp>`                                             | Per-instruction cost; confirm bounds checks, calls to `runtime.growslice`      |
| `granularity=lines`                                                               | Rank source lines instead of functions                                         |
| `sample_index=alloc_objects` (also `alloc_space`, `inuse_objects`, `inuse_space`) | Switch the heap metric without reloading; as flags: `-alloc_objects` and so on |
| `focus=<regexp>`                                                                  | Keep only samples whose stack contains a match                                 |
| `ignore=<regexp>`                                                                 | Drop samples whose stack contains a match                                      |
| `show=<regexp>`, `hide=<regexp>`                                                  | Keep or remove matching frames from the display; samples are kept              |
| `show_from=<regexp>`                                                              | Cut every frame above the first match (drops router and middleware frames)     |
| `noinlines`                                                                       | Attribute inlined functions to their caller                                    |
| `tagfocus=key=value`, `tagignore=`, `tagroot=key`, `tagleaf=key`, `tags`          | Filter or group by profiler labels                                             |
| `-nodecount=N`, `-nodefraction=`, `-edgefraction=`                                | Trim reports and graphs                                                        |
| `-svg`, `-png`, `-dot`, `-proto`, `-callgrind`                                    | Export; image formats need Graphviz                                            |
| `reset`                                                                           | Clear filters in interactive mode                                              |

Heap sample types:

| Sample type     | Counts                            | Use for                                  |
| --------------- | --------------------------------- | ---------------------------------------- |
| `alloc_objects` | Allocations since start, by count | GC churn; start here for allocation work |
| `alloc_space`   | Allocations since start, by bytes | Big buffers, memory spikes               |
| `inuse_space`   | Live heap, by bytes               | Leaks, steady-state footprint            |
| `inuse_objects` | Live heap, by count               | Leaks of small objects                   |

`/debug/pprof/heap` and `/debug/pprof/allocs` carry the same data; they differ only in the default sample type (`inuse_space` and `alloc_space`). The heap profile is sampled (one sample per 512 KiB allocated on average) and reflects the state as of the last completed GC.

Comparing two profiles:

```bash
go tool pprof -top -base heap1.prof heap2.prof                # values are deltas: what grew
go tool pprof -top -diff_base cpu-old.prof cpu-new.prof       # percentages relative to the base
go tool pprof -normalize -top -base cpu-old.prof cpu-new.prof # scale base when durations differ
```

Leak hunt: snapshot the heap, wait for growth under load, snapshot again, then `-base` with `-sample_index=inuse_space`. The same works for goroutine profiles.

Labels attribute cost to a request type or tenant without changing the call graph. Labels are inherited by goroutines started inside the function:

```go
pprof.Do(ctx, pprof.Labels("endpoint", "/users"), func(ctx context.Context) {
	handle(ctx)
})
```

Then `go tool pprof -tagroot=endpoint -top cpu.prof` breaks the profile down per endpoint.

Symbolization: when analyzing a profile on another machine, pass the binary (`go tool pprof ./app cpu.prof`) or set `PPROF_BINARY_PATH`.

## Profile signatures

| What the profile shows                                                            | What it means                                                                               | Next step                                                                    |
| --------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------- |
| High `flat` and high `cum` on one function                                        | Its own code is the cost                                                                    | `list` it; fix the algorithm or loop                                         |
| Low `flat`, high `cum`                                                            | A coordinator calling expensive things                                                      | `peek`; fix the callee or call it less                                       |
| `runtime.mallocgc` high in CPU profile                                            | Allocation rate is the bottleneck                                                           | `alloc_objects` profile                                                      |
| `runtime.scanobject`, `gcBgMarkWorker`, `gcAssistAlloc` high                      | GC marking; large pointer-rich live heap or high allocation rate                            | Reduce allocations and pointer density; check GC settings                    |
| `runtime.memmove`, `runtime.growslice` high                                       | Copying; slices growing, large values copied, `string` and `[]byte` conversions             | Preallocate, reuse buffers                                                   |
| `runtime.mapassign`, `runtime.mapaccess*` high                                    | Map-heavy hot loop                                                                          | Size hint, cheaper key, or a slice index                                     |
| `runtime.convT*`, `fmt.*`, `reflect.*` in a hot path                              | Interface boxing, formatting, reflection                                                    | Typed code                                                                   |
| `syscall.*`, `runtime.cgocall` high                                               | Many small syscalls or cgo crossings                                                        | Buffer and batch                                                             |
| `runtime.futex`, `runtime.lock2`, `sync.(*Mutex).lockSlow` high                   | Lock contention                                                                             | Mutex profile                                                                |
| `runtime.schedule`, `runtime.findRunnable` high                                   | Scheduler churn: too many short-lived goroutines or wrong GOMAXPROCS                        | Trace; check GOMAXPROCS against the CPU limit                                |
| `alloc_objects` high, `inuse_space` flat                                          | Short-lived garbage                                                                         | Remove per-call allocations                                                  |
| `inuse_space` rising between snapshots                                            | Leak: unbounded cache or map, retained backing arrays, leaked goroutines holding references | `-base` diff, then `list` the growing site                                   |
| Goroutine profile: thousands at the same stack                                    | Leak or a serialization point; all work funnels through one channel or lock                 | Read where they block; fix the missing stop condition or the shared resource |
| Goroutines blocked in `net/http.(*Transport)` dialing or waiting for a connection | Client connection pool exhausted                                                            | Transport limits; undrained or unclosed response bodies                      |
| Goroutines blocked in `database/sql.(*DB).conn`                                   | DB pool exhausted                                                                           | Pool size, unclosed rows, slow queries                                       |
| Many goroutines in network reads with low CPU                                     | The bottleneck is an upstream dependency                                                    | Fix or cache the dependency, not the Go code                                 |

Goroutine dump formats: `?debug=1` groups identical stacks with counts (best for spotting pile-ups); `?debug=2` prints every goroutine with state, wait duration (`[chan receive, 12 minutes]`), and creation site. A long wait duration on a growing group marks the leak. On a process without the endpoint, `SIGQUIT` prints all stacks and exits; `GOTRACEBACK=all` includes all goroutines in a panic traceback.

## Execution tracer

The tracer records every scheduling, GC, syscall, and blocking event with timestamps. Use it for questions pprof cannot answer: why a goroutine was not running, how long it waited for a P, what GC did during a slow request.

```bash
go test -run='^$' -bench='^BenchmarkParse$' -trace=trace.out ./pkg/parser
curl -o trace.out 'http://localhost:6060/debug/pprof/trace?seconds=5'
go tool trace trace.out # web UI
go tool trace -http=:8081 trace.out
```

In code: `trace.Start(f)` and `trace.Stop()` from `runtime/trace`.

Without a browser, turn the trace into pprof profiles and read them with the usual commands:

```bash
go tool trace -pprof=sched trace.out >sched.prof     # runnable but not running: scheduler latency
go tool trace -pprof=sync trace.out >sync.prof       # blocked on mutexes, channels, WaitGroups
go tool trace -pprof=net trace.out >net.prof         # blocked on network I/O
go tool trace -pprof=syscall trace.out >syscall.prof # blocked in syscalls
go tool pprof -top -cum sync.prof
```

What to look for:

| Observation                                                        | Meaning                                                                |
| ------------------------------------------------------------------ | ---------------------------------------------------------------------- |
| Goroutines runnable for long before running; many runnable at once | CPU saturation, GOMAXPROCS too low, or CPU throttling by the container |
| Work concentrated on one P while others idle                       | Serialization: one goroutine or lock feeds everything                  |
| Goroutines spending time in GC assist                              | Allocation rate too high; the allocator is taxed to help the collector |
| Stop-the-world phases lining up with slow requests                 | GC pause sensitivity; large or pointer-rich heap                       |
| GC cycles clustering after one operation                           | That operation allocates heavily                                       |
| Long blocked periods on network or sync                            | External dependency or contention; click the event for the stack       |
| Many very short-lived goroutines                                   | Creation and scheduling overhead; batch or use a bounded pool          |
| Goroutines created and never ending                                | Leak                                                                   |

The goroutine analysis page groups goroutines by start function with execution, scheduler wait, and block time per group. It is the fastest route from "this handler is slow" to "it waits on X".

Annotations make application operations visible in the trace. They cost almost nothing when tracing is off:

```go
ctx, task := trace.NewTask(ctx, "processOrder")
defer task.End()

trace.WithRegion(ctx, "validate", func() { validate(ctx, order) })
trace.Log(ctx, "orderID", order.ID)
```

Flight recorder (Go 1.25+): keeps the most recent trace data in a ring buffer so that a snapshot can be written after the problem occurred. Use it for intermittent latency spikes that cannot be captured on demand.

```go
fr := trace.NewFlightRecorder(trace.FlightRecorderConfig{
	MinAge:   10 * time.Second, // about twice the window you need to see
	MaxBytes: 8 << 20,          // takes precedence over MinAge
})
if err := fr.Start(); err != nil {
	return err
}
defer fr.Stop()
```

On the trigger (a request over its latency budget, a failed health check, an admin endpoint), call `fr.WriteTo(w)`. Constraints: one flight recorder per process; one `WriteTo` at a time, so guard the trigger (for example with `sync.Once` or an atomic flag); it may run alongside `trace.Start`.

Limits: about 1 to 2% CPU while tracing; megabytes per second of output on a busy service; `go tool trace` loads the whole file into memory. Capture 5 to 10 seconds on one instance, never continuously.

## Compiler analysis

Compile-time diagnostics explain why a function allocates or is slow at the instruction level. Use them on functions a profile already identified; most escapes and missed inlines are irrelevant.

Escape analysis:

```bash
go build -gcflags='-m' ./pkg/parser 2>&1 | grep -E 'escapes to heap|moved to heap'
go build -gcflags='-m -m' ./pkg/parser 2>&1 | grep -A4 'parse.go:42' # with the reason chain
```

- `-gcflags` applies to the packages named on the command line. Use `-gcflags='all=-m'` to include dependencies (very noisy).
- A cached build prints nothing. Touch the file or add `-a` if the output is empty.
- `-m -m` prints the flow that forces the escape (`flow: ~r0 = &result`), which tells you what to change.

| Cause of a heap allocation                                      | Example                                                                   |
| --------------------------------------------------------------- | ------------------------------------------------------------------------- |
| Pointer to a local is returned or stored somewhere longer-lived | `return &v`, `obj.field = &v`, `ch <- &v`                                 |
| Value converted to an interface                                 | `any(v)`, arguments to `fmt.*`, `slog` `any` values, `error` construction |
| Closure captures a variable and outlives the frame              | `go func() { use(v) }()`                                                  |
| Pointer passed to a call the compiler cannot see through        | Interface method calls, reflection-based encoders                         |
| Size unknown at compile time or too large for the stack         | `make([]T, n)` with variable `n`, very large arrays                       |
| Slice grows past its capacity                                   | `append` without a preallocated capacity                                  |

Inlining:

```bash
go build -gcflags='-m' ./pkg/parser 2>&1 | grep -E 'can inline|cannot inline|inlining call to'
go build -gcflags='-m -m' ./pkg/parser 2>&1 | grep 'cannot inline' # prints cost against the budget
```

- A function is inlined when its cost is within the budget of 80 nodes. `cannot inline Parse: function too complex: cost 120 exceeds budget 80` tells you by how much.
- `defer`, `go`, and `recover` make a function non-inlinable. Split a hot function into a small inlinable fast path and an outlined slow path that holds the rest.
- Inlining matters mostly because it lets escape analysis see through the call. A constructor that is inlined can keep its result on the caller's stack.
- Verify with the compiler output, not by rule of thumb. Receiver kind, generics, and interface calls all change the result, and the heuristics change between Go releases.

Bounds-check elimination:

```bash
go build -gcflags='-d=ssa/check_bce/debug=1' ./pkg/parser # prints "Found IsInBounds" per remaining check
```

Remove a check in a hot loop by giving the compiler a proof: range over the slice, hoist one early access (`_ = s[n-1]`), or reslice to a known length (`s = s[:n]`) before the loop.

Assembly and SSA, for the last few percent:

```bash
go build -gcflags='-S' ./pkg/parser 2>asm.txt # compiler assembly listing
go tool objdump -S -s 'parser\.Parse' ./app   # disassembly of a built binary with source
GOSSAFUNC=Parse go build ./pkg/parser         # writes ssa.html: the function after each pass
```

In the listing, `CALL runtime.newobject`, `runtime.makeslice`, `runtime.growslice`, and `runtime.convT*` are heap allocations; `runtime.panicIndex` targets are bounds checks. Save the listing before and after a change and diff it.

## Profile-guided optimization

PGO (Go 1.21+) feeds a CPU profile to the compiler, which then inlines hot calls more aggressively and devirtualizes hot interface calls. Typical gain is 2 to 7% CPU with no code change. It helps interface-heavy, call-heavy code most and allocation-bound or I/O-bound code least.

1. Collect a CPU profile from production under representative load: `curl -o cpu.pprof 'http://localhost:6060/debug/pprof/profile?seconds=60'`. Merge several with `go tool pprof -proto a.pprof b.pprof >merged.pprof`.
2. Commit it as `default.pgo` in the main package directory. `go build` picks it up automatically (`-pgo=auto` is the default); `-pgo=off` disables it.
3. Refresh the profile periodically from a PGO-built binary. A stale profile loses benefit gradually; it does not break the build.

`default.pgo` is applied only when building a main package. To measure its effect on a library benchmark, pass the profile explicitly: `go test -pgo=<file> -bench=...`, and compare against a run with `-pgo=off`.

## Runtime diagnostics and metrics

No rebuild needed:

```bash
GODEBUG=gctrace=1 ./app       # one line per GC cycle on stderr
GODEBUG=schedtrace=1000 ./app # scheduler summary every 1000 ms; add scheddetail=1 for per-P detail
GODEBUG=gcpacertrace=1 ./app  # why the GC started when it did
```

```text
gc 123 @45.67s 4%: 0.8+10+0.3 ms clock, 6+5/10/0+2 ms cpu, 512->530->150 MB, 600 MB goal, 2 MB stacks, 1 MB globals, 8 P
```

| Field                 | Meaning                                                                            | Signal                                                                          |
| --------------------- | ---------------------------------------------------------------------------------- | ------------------------------------------------------------------------------- |
| `4%`                  | Share of CPU spent in GC since start                                               | Above about 5 to 10%: allocation rate too high, or the heap target is too tight |
| `0.8+10+0.3 ms clock` | Stop-the-world sweep termination, concurrent mark, stop-the-world mark termination | The first and third numbers are the pauses                                      |
| `512->530->150 MB`    | Heap at GC start, heap at GC end, live heap                                        | Live heap rising cycle after cycle is a leak                                    |
| `600 MB goal`         | Heap size that triggers the next cycle                                             | Set by GOGC and the memory limit                                                |
| Cycle rate            | Lines per second                                                                   | Several cycles per second sustained means too much garbage                      |

`schedtrace` lines: `runqueue` high with `idleprocs=0` means CPU saturation; `threads` far above `gomaxprocs` means goroutines blocked in syscalls or cgo.

In-process, use `runtime/metrics`. It is the stable API, cheap, and does not stop the world. `runtime.ReadMemStats` stops the world; do not call it on a hot path or a tight timer.

```go
samples := []metrics.Sample{
	{Name: "/gc/heap/live:bytes"},
	{Name: "/sched/latencies:seconds"},
}
metrics.Read(samples)
live := samples[0].Value.Uint64()
latency := samples[1].Value.Float64Histogram()
```

| `runtime/metrics` name                                                       | Watch for                                                             |
| ---------------------------------------------------------------------------- | --------------------------------------------------------------------- |
| `/gc/heap/live:bytes`                                                        | Live heap after the last GC; steady growth is a leak                  |
| `/gc/heap/allocs:bytes`, `/gc/heap/allocs:objects`                           | Allocation rate; compare before and after a deploy                    |
| `/gc/cycles/total:gc-cycles`                                                 | GC frequency                                                          |
| `/cpu/classes/gc/total:cpu-seconds` against `/cpu/classes/total:cpu-seconds` | Share of CPU spent in GC                                              |
| `/sched/pauses/total/gc:seconds`                                             | Stop-the-world pause distribution                                     |
| `/sched/latencies:seconds`                                                   | Time goroutines wait to run; a high tail means CPU saturation         |
| `/sched/goroutines:goroutines`                                               | Goroutine count; growth unrelated to load is a leak                   |
| `/sync/mutex/wait/total:seconds`                                             | Total time blocked on mutexes; a rising rate is contention            |
| `/memory/classes/total:bytes`                                                | Memory the runtime has mapped; compare with RSS to find non-Go memory |

The set of metrics depends on the Go version; list them with `metrics.All()`. For a dependency-free endpoint, `expvar` publishes JSON at `/debug/vars`.

When the service already exports the standard Go and process collectors to Prometheus, the same questions in PromQL:

| Query                                                   | Reading                                                                                |
| ------------------------------------------------------- | -------------------------------------------------------------------------------------- |
| `rate(go_gc_duration_seconds_count[5m])`                | GC cycles per second; sustained above about 2 means excessive allocation               |
| `go_gc_duration_seconds{quantile="1"}`                  | Worst GC pause; spikes show up as tail latency                                         |
| `rate(go_memstats_alloc_bytes_total[5m])`               | Allocation rate in bytes per second; a jump after a deploy is a new allocation pattern |
| `go_memstats_alloc_bytes`                               | Heap in use; should be flat under constant load                                        |
| `process_resident_memory_bytes - go_memstats_sys_bytes` | Memory outside the Go runtime (cgo, mmap); a growing gap is a non-Go leak              |
| `go_goroutines`, `delta(go_goroutines[1h])`             | Goroutine count and its drift; growth without load is a leak                           |
| `rate(process_cpu_seconds_total[5m])`                   | Cores in use; sustained above 80% of GOMAXPROCS is saturation                          |
| `process_open_fds / process_max_fds`                    | File descriptor exhaustion; rising count is a leaked connection or file                |

Thresholds depend on the workload. A batch pipeline and an API server have different baselines; alert on change from the service's own baseline.

Seeing off-CPU and on-CPU time in one profile needs a wall-clock profiler such as `github.com/felixge/fgprof`. The goroutine and block profiles plus `go tool trace -pprof` answer the same question with the standard toolchain; add fgprof only when the project already uses it or the user asks.

## Related

- `references/benchmarking.md`: `go test -bench`, `benchstat`, cost of each instrument in production.
- `references/performance.md`: the fix for each signal.
- `references/troubleshooting.md`: debugging method, Delve, crashes and deadlocks.
- `references/concurrency.md`: goroutine lifecycle and lock design.
- `references/observability.md`: metrics pipelines, continuous profiling, distributed tracing.
- `references/security.md`: protecting debug endpoints.

## Sources

- Diagnostics overview: <https://go.dev/doc/diagnostics>
- pprof documentation: <https://github.com/google/pprof/blob/main/doc/README.md>
- GC guide: <https://go.dev/doc/gc-guide>
- PGO: <https://go.dev/doc/pgo>
- `runtime/metrics`: <https://pkg.go.dev/runtime/metrics>
