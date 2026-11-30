---
name: golang-pro
description: Writes, reviews, tests, debugs, and optimizes Go code. Use when creating or editing Go files, reviewing a Go change, troubleshooting a build, or configuring go.mod, lint, and other Go project tooling.
compatibility: Requires Go 1.25 or later on PATH, gofumpt, and golangci-lint v2 for full linting.
metadata:
  triggers: Go development, Go code review, go.mod, go vet, golangci-lint
  role: Go developer
  scope: implementation
  output-format: analysis-and-code
  domain: language
  related-skills: code-review-and-quality
---

# Golang Pro

## Choose the operating mode

Work from the target module root or standalone program directory. In the commands below, set `skill_dir` to the absolute path of the directory containing this `SKILL.md`. The bundled scripts find their assets there and operate on the current working directory.

| Request | How to start | How to finish |
| --- | --- | --- |
| Edit a Go module | Use the project's lint configuration. When configuration is needed, run `"$skill_dir/scripts/init-config"` to install the curated lint config and EditorConfig. It preserves inherited lint configs and existing files. Use `--force` only for an intended overwrite. | Format and check, then run `go build ./...` and `go test ./...`. Run `go test -race ./...` for changes to goroutines or shared state. |
| Create or edit a standalone program | For a **new** program, run `"$skill_dir/scripts/new-script" <name>`. It scaffolds a main package and installs the script lint config unless one is discoverable or you pass `--no-config`. For an existing program, work on its files directly. | Format and check. Build and test by filename, e.g. `go build hello.go` and `go test hello.go hello_test.go`. With no test file, run `go test hello.go` and report zero tests. Add `-race` to the test command for concurrency changes. |
| Review only | Run `"$skill_dir/scripts/check"` and read the references for the code under review. Preserve the files, dependencies, and configuration. Skip vendored and generated code and report the exclusions. | Order findings by correctness, API design, then style. Give a `file:line` and a concrete fix for each. |

## Core Workflow

Follow the review row above for read-only work. For edits:

1. Read the matching references in full. Project conventions take precedence, followed by this entry, then the references. Use the module's `go` directive to select language features and modernization advice.
2. Apply the core rules below. Match existing style. Restyle a whole file only on request.
3. Format the edited targets with `"$skill_dir/scripts/fmt"` (accepts files or directories). It runs `gofumpt -w` and uses `goimports -w` when available.
4. Run `"$skill_dir/scripts/check"` for the gofumpt check, `go vet`, and `golangci-lint run`. Exit `0` means clean or no matching Go files, `1` means findings, and `2` means a tooling, target-selection, usage, or parsing error. Read the diagnostic. Fix findings and rerun. Each suppression requires a linter-specific `//nolint` and a reason. For a quick standalone check, `--script` runs only gofumpt and vet. Plain `check` runs full lint with the applicable config.
5. Run the build and tests for the selected mode. Report changed paths, a short changelog, the reason for each new dependency, formatting changes, vet and lint results, and any justified suppressions. Give the build/test commands and results, including whether tests actually ran.

## Core rules

- Use MixedCaps, consistent initialisms, one- or two-letter receivers, and names that read well with their package. Avoid getter prefixes and `this` or `self` receivers. Start doc comments for packages and exported identifiers with their names and write full sentences.
- Use guard clauses and omit `else` after `return`. Group standard-library imports first. Let gofumpt own whitespace. The curated lint config uses `cyclop` with a limit of 15. Keep `funlen`, `gocognit`, `nestif`, `wsl`, `nlreturn`, and `lll` out of that config.
- Check every error. Use `%w` to expose a cause and `%v` to keep it private. Inspect errors with `errors.Is` or `errors.As`. Name package-level sentinels `ErrXxx`. Avoid `nil, nil` returns and duplicate logging of returned errors.
- Define small interfaces (one to three methods) at the consumer. Accept interfaces and return concrete types. Pass `ctx context.Context` first and keep it out of structs. Give each goroutine a stop condition and synchronize shared state.
- Use table-driven tests with the standard `testing` package, external `_test` packages for new packages, and `t.Helper()` as the first call in helpers.
- Prefer language features, then the standard library. For application command parsing prefer Kong, and for layered configuration prefer Koanf v2. Use a library marked *conditional* only when the project already uses it or the user requests it.

## Reference index

Read the topics your task touches. For a common task, start with the combinations below. Keep new detail in the matching reference, linked directly from this entry.

### Language, APIs, and concurrency

| Read | When the task involves |
| --- | --- |
| [naming](references/naming.md) | Naming a package, file, type, function, method, variable, error or test double |
| [code-style](references/code-style.md) | Style choices the formatter does not make: declarations, control flow, function shape, line breaks |
| [documentation](references/documentation.md) | Doc comments, godoc, examples, README, CHANGELOG, library or application docs |
| [errors](references/errors.md) | Creating, wrapping, inspecting, joining or logging errors; panic and recover |
| [structs-interfaces](references/structs-interfaces.md) | Struct design, embedding, receivers, interfaces, type assertions, function signatures |
| [data-structures](references/data-structures.md) | Slices, maps, pointers, generics, container types; choosing a data structure |
| [safety](references/safety.md) | Nil traps, slice and map aliasing, numeric conversion, defensive coding |
| [design-patterns](references/design-patterns.md) | Constructors, functional options, resource lifecycle, package boundaries, architecture choices |
| [modernize](references/modernize.md) | Replacing old idioms with current ones; what each Go version added |
| [concurrency](references/concurrency.md) | Goroutines, channels, `select`, `sync`, `errgroup`, worker pools, pipelines, leaks |
| [context](references/context.md) | Cancellation, deadlines, timeouts, context values, propagation through HTTP and RPC |

### Testing, maintenance, and performance

| Read | When the task involves |
| --- | --- |
| [testing](references/testing.md) | Writing or fixing tests: tables, helpers, HTTP tests, integration tests, fakes, fuzzing, coverage; testify (*conditional* section) |
| [refactoring](references/refactoring.md) | Restructuring existing code safely: workflow, safety net, catalog, tooling |
| [troubleshooting](references/troubleshooting.md) | Debugging a panic, wrong result, build error, race, deadlock, leak or flaky test |
| [lint](references/lint.md) | A golangci-lint finding, what each enabled linter wants, `//nolint` rules |
| [gopls](references/gopls.md) | Code navigation and rename with gopls, editor settings, gopls CLI and MCP |
| [benchmarking](references/benchmarking.md) | Writing and running benchmarks, `benchstat`, regression checks in CI |
| [profiling](references/profiling.md) | Finding the hotspot: pprof, execution tracer, escape analysis, runtime metrics |
| [performance](references/performance.md) | Fixing the hotspot: allocations, CPU, I/O, caching, GC and runtime tuning |

### Services, security, and operations

| Read | When the task involves |
| --- | --- |
| [security](references/security.md) | Input handling, injection, crypto, secrets, TLS, filesystem, `unsafe`, security review |
| [observability](references/observability.md) | Logging with `log/slog`, metrics, tracing, alerting, dashboards |
| [database](references/database.md) | `database/sql`, pools, transactions, scanning, NULLs, query performance, DB tests |
| [grpc](references/grpc.md) | *Conditional.* gRPC services and clients, protobuf codegen, interceptors, status codes |
| [graphql](references/graphql.md) | *Conditional.* GraphQL APIs with gqlgen or graphql-go |
| [openapi-swagger](references/openapi-swagger.md) | *Conditional.* OpenAPI docs generated with swaggo/swag |

### Command-line programs

| Read | When the task involves |
| --- | --- |
| [cli](references/cli.md) | Any CLI: `main` structure, exit codes, flags, signals, config precedence, output |
| [kong](references/kong.md) | Preferred command-line parser for Go applications: typed commands, flags, dispatch and tests |
| [koanf](references/koanf.md) | Preferred for layered configuration with Koanf v2: providers, parsers and precedence |
| [cobra](references/cobra.md) | *Conditional.* spf13/cobra command trees, flags, completions |
| [viper](references/viper.md) | *Conditional.* spf13/viper layered configuration |

### Project, dependencies and CI

| Read | When the task involves |
| --- | --- |
| [project-layout](references/project-layout.md) | Starting a project or moving packages: directory layout, `cmd/`, `internal/` |
| [dependency-management](references/dependency-management.md) | `go.mod`, upgrades, `replace`, version conflicts, `go.work`, auditing |
| [libraries](references/libraries.md) | Choosing between stdlib and a third-party module; looking up package docs |
| [ci](references/ci.md) | CI pipelines, releases, repository security; uses the templates in `assets/ci/` |

### Dependency injection and optional libraries

| Read | When the task involves |
| --- | --- |
| [dependency-injection](references/dependency-injection.md) | Wiring an application; manual constructor injection (the default); choosing a container |
| [wire](references/wire.md) | *Conditional.* google/wire compile-time injection |
| [dig-fx](references/dig-fx.md) | *Conditional.* uber-go/dig and uber-go/fx |
| [samber-do](references/samber-do.md) | *Conditional.* samber/do |
| [lo](references/samber-lo.md), [mo](references/samber-mo.md), [ro](references/samber-ro.md) | *Conditional.* samber collection helpers, Option/Result/Either, and reactive streams, respectively |
| [hot](references/samber-hot.md), [oops](references/samber-oops.md), [slog](references/samber-slog.md) | *Conditional.* samber in-memory cache, structured errors, and slog handlers or middleware, respectively |

### Common combinations

| Task | Read together |
| --- | --- |
| New HTTP or RPC handler | `errors`, `context`, `observability`, `security` |
| Worker pool or background job | `concurrency`, `context`, `errors` |
| Data access layer | `database`, `errors`, `security`, `testing` |
| "Make it faster" | `benchmarking`, then `profiling`, then `performance` |
| Panic or wrong behaviour | `troubleshooting`, `safety` |
| New CLI tool | `cli`, `project-layout`, plus `kong` for application commands and `koanf` for layered configuration |
| New module from scratch | `project-layout`, `dependency-management`, `ci`, `lint` |
| Review an existing Cobra CLI | `cli`, `cobra`; add `viper` if the code uses it for configuration |
| Security review | `security`, `safety`, `dependency-management` |

To locate a rule by name, search from the skill directory, e.g. `grep -rn -i "errgroup" references/`.

## Tooling

Install gofumpt with `go install mvdan.cc/gofumpt@latest`. Pin a golangci-lint v2 release in CI. Read the CI reference before copying a template from `assets/ci/`.

## Sources

[Effective Go](https://go.dev/doc/effective_go), [Google Go Style Guide](https://google.github.io/styleguide/go/), [golangci-lint](https://golangci-lint.run/) and [gofumpt](https://github.com/mvdan/gofumpt).
