# Benchmarking

How to measure Go code with `go test -bench`: writing benchmarks that measure what you think they measure, running them with enough samples, comparing runs with `benchstat`, and gating regressions in CI. Read it before claiming any change is faster or slower.

## Contents

- [Rules](#rules)
- [Writing benchmarks](#writing-benchmarks)
- [Running benchmarks](#running-benchmarks)
- [Reducing noise](#reducing-noise)
- [Comparing with benchstat](#comparing-with-benchstat)
- [Reporting results](#reporting-results)
- [CI regression detection](#ci-regression-detection)
- [Investigation session on a live service](#investigation-session-on-a-live-service)
- [Tools](#tools)
- [Related](#related)
- [Sources](#sources)

## Rules

- Never conclude anything from one run. Every claim needs `-count` samples and a `benchstat` comparison.
- Compare only runs taken on the same machine, same Go toolchain, same flags, same load. A toolchain upgrade changes allocator and inlining behavior, so a delta that straddles two Go versions measures the toolchain, not the code.
- Run benchmarks one at a time. Never run two benchmark processes concurrently on one machine; they share CPU and contaminate each other.
- One benchmark isolates one function or one operation. Change one thing between the "old" and "new" runs.
- `~` in `benchstat` output means no detectable difference. Do not report it as an improvement.

## Writing benchmarks

Use `b.Loop()` (Go 1.24+) for every new benchmark.

```go
func BenchmarkEncode(b *testing.B) {
	for _, size := range []int{64, 256, 4096} {
		b.Run(fmt.Sprintf("size=%d", size), func(b *testing.B) {
			data := make([]byte, size) // setup: not timed
			b.SetBytes(int64(size))    // adds MB/s to the output
			for b.Loop() {
				Encode(data)
			}
		})
	}
}
```

What `b.Loop()` does that a `b.N` loop does not:

- The timer is reset on the first call and stopped when it returns false, so setup before the loop and cleanup after it are not measured. No `b.ResetTimer()` needed.
- Arguments and results of calls written directly inside the loop braces are kept alive, so the compiler cannot delete the work. No sink variable needed. This applies only when the condition is written exactly `for b.Loop() {`.
- The benchmark function runs once per `-count`, so expensive setup is not repeated during iteration ramp-up.
- Go 1.24 and 1.25: calls inside a `b.Loop()` body are not inlined, which can add allocations and time that production code does not pay. Go 1.26+ removes that limitation. Do not compare numbers across that boundary.

Keep an existing `b.N` loop only to match surrounding code or when the module's `go` directive is below 1.24. With `b.N`:

- Call `b.ResetTimer()` after setup.
- Assign results to a package-level sink, or the call may be eliminated and you get a sub-nanosecond `ns/op`.
- Never use `b.N` as an input size or change behavior based on it.

Other rules:

- Name sub-benchmarks `key=value` (`size=4096`, `format=json`). `benchstat` can then project and filter on `/size` and `/format`.
- Benchmarks live in `_test.go` files next to the code. Move them to `<source>_bench_test.go` once measurement fixtures grow apart from the test fixtures.
- Allocation columns: pass `-benchmem`, or call `b.ReportAllocs()` when a benchmark should always report them.
- Custom metrics: `b.ReportMetric(value, "unit/op")`. After the loop, `b.N` holds the iteration count and `b.Elapsed()` the measured time.
- Per-iteration setup that must not be timed: `b.StopTimer()` and `b.StartTimer()` inside the loop. They are expensive; if the setup dominates, restructure so setup happens once outside the loop.
- Contended code paths: `b.RunParallel(func(pb *testing.PB) { for pb.Next() { ... } })` and run with `-cpu=1,2,4,8`. If `ns/op` rises with more CPUs, the code is contended or false-sharing.
- To assert an allocation budget in a normal test, use `testing.AllocsPerRun`. A benchmark does not fail on regression.
- Use realistic input. Tiny or constant inputs let the compiler fold work away and keep everything in L1 cache.
- To check complexity, run the same benchmark at sizes 100, 1k, 10k, 100k. Time growing 100x for a 10x input is O(n^2).

## Running benchmarks

```bash
go test -run='^$' -bench='^BenchmarkEncode$' -benchmem -count=10 ./pkg/codec | tee old.txt
```

| Flag                                   | Purpose                                                                                                       |
| -------------------------------------- | ------------------------------------------------------------------------------------------------------------- |
| `-run='^$'`                            | Skip unit tests so only benchmarks run                                                                        |
| `-bench=REGEXP`                        | Select benchmarks; `.` for all. Slash-separated parts match sub-benchmark levels: `-bench='Encode/size=4096'` |
| `-benchmem`                            | Report `B/op` and `allocs/op`                                                                                 |
| `-count=N`                             | Repeat N times; each repeat is one `benchstat` sample                                                         |
| `-benchtime=3s`                        | Minimum run time per benchmark (default 1s). `-benchtime=100x` runs exactly 100 iterations                    |
| `-cpu=1,2,4`                           | Run once per GOMAXPROCS value                                                                                 |
| `-timeout=30m`                         | Raise the 10 minute default; `-count=10` over many benchmarks exceeds it                                      |
| `-cpuprofile`, `-memprofile`, `-trace` | Write a profile or trace. Use a separate run for these; profiling overhead skews the timings                  |

Output line: `BenchmarkEncode/size=64-8  5000000  230.5 ns/op  128 B/op  2 allocs/op`. The `-8` suffix is GOMAXPROCS, the first number is iterations, then time, heap bytes and heap allocation count per operation.

Keep the header lines (`goos`, `goarch`, `pkg`, `cpu`) in the saved file. `benchstat` needs them to group results.

## Reducing noise

- Check stability before changing code: `benchstat old.txt` on a single file prints the median and `± %`. Above about 5% the benchmark is too noisy to compare; fix that first.
- Close other workloads, plug in a laptop, and do not benchmark on battery or in a throttled container.
- Interleave old and new runs so that thermal drift and background load hit both equally. Precompile the test binaries so compilation is not part of the run:

```bash
go test -c -o old.test ./pkg/codec # on the base commit
go test -c -o new.test ./pkg/codec # on the changed tree
for _ in $(seq 10); do
    ./old.test -test.run='^$' -test.bench=Encode -test.benchmem >>old.txt
    ./new.test -test.run='^$' -test.bench=Encode -test.benchmem >>new.txt
done
benchstat old.txt new.txt
```

- When several candidate optimizations compete, build each on its own branch or worktree, then measure them serially against the same baseline file.

## Comparing with benchstat

Install: `go install golang.org/x/perf/cmd/benchstat@latest`.

```bash
benchstat old.txt new.txt
benchstat base=old.txt pool=new1.txt arena=new2.txt # labels; first input is the base
```

```text
          │   old.txt   │              new.txt               │
          │   sec/op    │   sec/op     vs base               │
Parse-32    4.592µ ± 2%   3.041µ ± 1%  -33.78% (p=0.000 n=10)
Encode-32   4.592µ ± 8%   4.481µ ± 7%        ~ (p=0.089 n=10)
```

| Element   | Meaning                                   | Decision                                                                |
| --------- | ----------------------------------------- | ----------------------------------------------------------------------- |
| `4.592µ`  | Median across samples                     | The number to quote                                                     |
| `± 2%`    | Half-width of the 95% confidence interval | 2% or less is stable; above 5% is noisy, reduce noise or raise `-count` |
| `-33.78%` | Change from base                          | Negative is faster or smaller                                           |
| `p=0.000` | Mann-Whitney U-test p-value               | Below 0.05 is significant                                               |
| `n=10`    | Samples used                              | Must equal `-count`; if not, the files do not hold the same benchmarks  |
| `~`       | No significant difference                 | Claim nothing                                                           |
| `geomean` | Geometric mean over the rows of a table   | Overall change when many benchmarks are compared                        |

`ns/op` is displayed as `sec/op` and `MB/s` as `B/s`.

How many samples:

| Goal                                   | `-count` |
| -------------------------------------- | -------- |
| Quick local check                      | 6        |
| Pre-merge comparison, changes above 5% | 10       |
| Changes below 5%, or shared CI runner  | 20 to 30 |

- Decide `-count` before running. Rerunning until `~` disappears is p-hacking. If the result is `~`, raise the count once and accept the outcome.
- At the 0.05 threshold about 1 in 20 unchanged benchmarks shows a "significant" delta. Do not chase a lone small delta in a large table.
- Use the same `-count` for every input.

Projection and filtering (defaults: `-table .config -row .fullname -col .file`):

| Command                                                       | Result                                                                                   |
| ------------------------------------------------------------- | ---------------------------------------------------------------------------------------- |
| `benchstat -col /format bench.txt`                            | Compare sub-benchmark variants `format=json` and `format=gob` inside one file            |
| `benchstat -col /format -row .name bench.txt`                 | Same, rows reduced to the base benchmark name                                            |
| `benchstat -col '/format@(gob json)' bench.txt`               | Fix column order and keep only the listed values                                         |
| `benchstat -col /gomaxprocs bench.txt`                        | Compare `-cpu` values (reads the `-N` suffix)                                            |
| `benchstat -row .name -ignore /gomaxprocs bench.txt`          | Merge a dimension and silence the "benchmarks vary" warning                              |
| `benchstat -table pkg old.txt new.txt`                        | One table per package                                                                    |
| `benchstat -filter '.name:Parse' old.txt new.txt`             | Only benchmarks named `Parse`                                                            |
| `benchstat -filter '/size:4096 .unit:sec/op' old.txt new.txt` | Terms are ANDed; also `OR`, `-term` for NOT, parentheses, `key:/regexp/`, `key:(a OR b)` |
| `benchstat -format csv old.txt new.txt`                       | Machine-readable output                                                                  |

Keys: `.name`, `.fullname`, `.file`, `.unit`, `.config`, `/<sub-benchmark key>`, `/gomaxprocs`, and header keys `goos`, `goarch`, `pkg`, `cpu`. Sort a key with `@alpha` or `@num` (`/size@num` understands `2k`, `1Mi`).

For a metric that must not vary (binary size, generated code size), emit a line `Unit <unit> assume=exact` in the benchmark output. `benchstat` then compares single samples and warns if values differ.

## Reporting results

- Put the `benchstat` table in the commit body or PR description when a change is justified by performance. Include the `goos`/`goarch`/`cpu` lines and only the rows the change affects. Follow the repository's own commit message convention for the subject line.
- Never paste rows that show `~` as evidence.
- Next to a non-obvious optimization, leave a short comment saying why the code is shaped that way, so that it is not "simplified" back.

## CI regression detection

Default: run base and head in the same job on the same runner and compare with `benchstat`. Comparing against stored absolute numbers from earlier runs does not work on shared runners, where hardware differs between jobs.

```bash
git worktree add ../base "${BASE_SHA:?}"
(cd ../base && go test -run='^$' -bench=. -benchmem -count=10 ./...) >old.txt
go test -run='^$' -bench=. -benchmem -count=10 ./... >new.txt
benchstat old.txt new.txt >benchstat.txt
```

- `benchstat` does not exit non-zero on a regression. Post the table to the PR, or gate with a small script over `-format csv`.
- Shared cloud runners vary 5 to 10% between runs. Gate at 20% or more there; 10% is realistic only on a dedicated runner. A tight gate on a noisy runner produces false failures and gets ignored.
- Never retry a benchmark job until it passes. Fix the noise: more samples, a dedicated runner, or a wider threshold.
- Benchmark a small, named set of critical paths in CI, not `./...` with every micro-benchmark.
- Existing tooling such as `benchdiff`, `cob` or `gobenchdata` (trend dashboards): keep it when the project already uses it. Do not add it otherwise. `cob` compares single runs without statistics and resets the git tree; never run it on a tree with uncommitted work.

Dedicated self-hosted runner only (these change kernel CPU settings; never apply them to a developer machine or a shared server):

```bash
echo performance | sudo tee /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor
echo 1 | sudo tee /sys/devices/system/cpu/intel_pstate/no_turbo # Intel
echo 0 | sudo tee /sys/devices/system/cpu/cpufreq/boost         # AMD
echo off | sudo tee /sys/devices/system/cpu/smt/control
taskset -c 2,3 go test -run='^$' -bench=. -benchmem -count=10 ./...
```

## Investigation session on a live service

Use this when benchmarks look fine but production does not. Everything here is temporary: turn it on for one instance, for hours, then turn it off.

1. Pick one instance. Do not enable costly diagnostics fleet-wide.
2. Look at runtime metrics first (GC rate, heap, goroutine count, CPU against GOMAXPROCS). They show which kind of problem it is before any profile is taken. If the service is scraped by Prometheus, lower the scrape interval for that instance to 10s or less for the session, then revert.
3. Compare the same metrics before and after the suspect deploy: allocation rate and p99 latency are the two that expose a regression.
4. Check the host too. High host CPU with low process CPU is a noisy neighbor, not your code.
5. Take the profile that matches the symptom, on that instance, under real traffic.
6. Reproduce the hot path in a benchmark, fix it there, and prove the fix with `benchstat`.
7. After the deploy, confirm with the same metrics from step 2. Then disable everything that was enabled.

Design rule: every costly diagnostic (pprof listener, block and mutex profiling, debug log level, tracing) is toggled by configuration or an environment variable, so that it can be switched without a rebuild.

Cost of each instrument:

| Instrument                 | Cost                                                              | Limit                                           |
| -------------------------- | ----------------------------------------------------------------- | ----------------------------------------------- |
| CPU profile                | Noticeable during the capture window                              | 30s captures, spaced out; not back to back      |
| Heap, goroutine profile    | A brief pause per capture                                         | On demand                                       |
| Block and mutex profiling  | Overhead while enabled                                            | Sampled rates in production; disable afterwards |
| Execution trace            | Megabytes per second of output                                    | 5 to 10 seconds                                 |
| Continuous profiling agent | A few percent CPU per instance, permanently, plus backend storage | A subset of instances                           |
| Debug log level            | Large throughput loss from formatting and I/O                     | Never leave on                                  |

## Tools

| Need                                                     | Tool                                                                                                                                                             |
| -------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Measure a function                                       | `go test -bench` with `-benchmem -count`                                                                                                                         |
| Decide if two runs differ                                | `benchstat` (`golang.org/x/perf/cmd/benchstat`)                                                                                                                  |
| Find where time or memory goes                           | `go tool pprof` on `-cpuprofile` or `-memprofile` output                                                                                                         |
| Latency without CPU use, scheduling, GC pauses           | `go tool trace` on `-trace` output                                                                                                                               |
| Why a value is heap-allocated, why a call is not inlined | `go build -gcflags=-m`                                                                                                                                           |
| GC frequency and cost of a running binary                | `GODEBUG=gctrace=1`                                                                                                                                              |
| Struct padding                                           | `fieldalignment` (`golang.org/x/tools/go/analysis/passes/fieldalignment/cmd/fieldalignment`), report only; reorder by hand, and only for types allocated in bulk |
| Data races, which also invalidate any benchmark          | `go test -race`                                                                                                                                                  |
| Hardware counters (cache misses, branch mispredictions)  | Linux `perf record -g` and `perf report`, when pprof is not granular enough                                                                                      |

Do not let a tool rewrite code automatically (`-fix` flags) during performance work. Apply each change by hand and measure it.

## Related

- `references/profiling.md`: pprof, execution tracer, compiler diagnostics, runtime metrics.
- `references/performance.md`: what to change once the hotspot is known.
- `references/testing.md`: test layout and helpers shared with benchmarks.
- `references/ci.md`: pipeline structure.
- `references/observability.md`: always-on metrics and continuous profiling.

## Sources

- `testing` package, benchmarks: <https://pkg.go.dev/testing#hdr-Benchmarks>
- `benchstat`: <https://pkg.go.dev/golang.org/x/perf/cmd/benchstat>
