# Project layout

Where files and packages go in a Go repository, by project type. Read it when starting a module, adding a second binary, splitting a package, deciding between `internal/` and a public package, placing tests and fixtures, or setting up a multi-module repository.

## Contents

- [Rules](#rules)
- [Pick a layout](#pick-a-layout)
- [Single program](#single-program)
- [Library](#library)
- [Service or multi-binary repository](#service-or-multi-binary-repository)
- [The cmd directory](#the-cmd-directory)
- [The internal directory](#the-internal-directory)
- [Package boundaries](#package-boundaries)
- [Where configuration lives](#where-configuration-lives)
- [Where tests live](#where-tests-live)
- [Monorepo and workspaces](#monorepo-and-workspaces)
- [Root files](#root-files)
- [What not to create up front](#what-not-to-create-up-front)
- [New-project checklist](#new-project-checklist)
- [Related](#related)

## Rules

- Start flat. Add a directory when a second thing needs it, not before. A layout is a response to the code that exists.
- When editing an existing project, follow its layout. Propose a restructure only when asked, and move code in small steps that each build and pass tests.
- For a new project where the type or architecture is unclear, ask the user one question (program, library, or service) before creating directories. Do not ask about architecture styles or dependency-injection frameworks for a small tool; use plain constructors.
- A directory is a package and an import path. Every directory you create is a name that callers must type and that you must keep.
- The only directory names with meaning to the toolchain are `internal/`, `testdata/`, `vendor/`, and names that start with `.` or `_` (ignored). `cmd/` is a strong convention. `pkg/`, `src/`, `api/`, `configs/`, `scripts/` have no special meaning.

## Pick a layout

| Project                         | Layout                                                                       | Notes                                                                        |
| ------------------------------- | ---------------------------------------------------------------------------- | ---------------------------------------------------------------------------- |
| One-off script                  | One `main.go` in its own directory                                           | No module needed for `go run`; use `scripts/new-script`                      |
| Small program, one binary       | `main.go` and a few files at the module root, all `package main`             | Move logic to `internal/` when it needs its own tests or a second file group |
| Program with real logic         | `main.go` at the root or `cmd/<name>/main.go`, logic in `internal/<domain>/` | Use `cmd/` as soon as there is a second binary                               |
| Library                         | Public package at the module root, helpers in `internal/`                    | No `cmd/` except for an optional companion tool; no `pkg/`                   |
| Service                         | `cmd/<service>/main.go`, `internal/<domain>/` per business area              | API definitions in `api/`, migrations in `migrations/`, only when they exist |
| Several binaries, one module    | `cmd/<name>/` per binary, shared code in `internal/`                         | One `go.mod`, one version                                                    |
| Several modules, one repository | One directory and one `go.mod` per module, `go.work` at the root             | Only when modules need separate versions or dependency sets                  |

## Single program

```text
mytool/
├── go.mod
├── main.go            # flag parsing, wiring, call run()
├── run.go             # package main, the actual work
└── run_test.go
```

- `main()` only parses input, builds dependencies, calls `run(ctx, args, stdout) error`, and maps the error to an exit code. Everything testable is in `run` or below.
- When the logic outgrows `package main`, move it:

```text
mytool/
├── go.mod
├── main.go                    # or cmd/mytool/main.go
└── internal/
    ├── fetch/
    │   ├── fetch.go
    │   └── fetch_test.go
    └── report/
        └── report.go
```

- `main.go` at the module root is correct for a single binary: `go install example.com/mytool@latest` works and the binary is named after the module. Move it to `cmd/mytool/` when a second binary appears or when the root must become an importable library package.

## Library

```text
mylib/
├── go.mod                 # module github.com/you/mylib
├── doc.go                 # package comment, when it is long
├── mylib.go               # package mylib, the public API
├── mylib_test.go
├── example_test.go        # runnable examples shown in the documentation
├── internal/
│   └── wire/              # implementation detail, not importable by users
└── subfeature/            # second public package, only when it is separable
    └── subfeature.go
```

- Put the main package at the module root so that the import path is the module path. Do not hide it under `pkg/mylib/`.
- Every exported identifier and every non-internal package is public API that you must keep compatible. Put anything you are not ready to support in `internal/`.
- Keep dependencies minimal: a library's requirements become every user's requirements.
- Never commit a `replace` directive and never call `os.Exit`, `log.Fatal` or read environment variables from library code.
- A standalone demo program goes in `examples/<name>/main.go`. If the examples need extra dependencies, give `examples/` its own `go.mod` so that they do not leak into the library's requirements.

## Service or multi-binary repository

```text
shop/
├── go.mod
├── cmd/
│   ├── api/
│   │   └── main.go        # HTTP server
│   ├── worker/
│   │   └── main.go        # queue consumer
│   └── migrate/
│       └── main.go        # one-off admin task
├── internal/
│   ├── order/             # one package per business area
│   │   ├── order.go       # types and logic
│   │   ├── store.go       # persistence for orders
│   │   ├── http.go        # handlers for orders
│   │   └── order_test.go
│   ├── payment/
│   └── platform/          # shared technical code, named by what it does
│       ├── postgres/
│       └── httpserver/
├── api/
│   └── openapi.yaml       # only if an API definition exists
└── migrations/            # only if SQL migrations exist
```

- Group by business area (`order`, `payment`), not by technical layer (`handlers`, `services`, `models`, `repositories`). Layer packages force every feature to touch every package and produce import cycles.
- Shared types that several areas need go in the area that owns them. Create a shared package only after two areas really use the same code.
- An interface is declared in the package that consumes it, not next to the implementation. Do not create an `interfaces` or `ports` package up front.
- A service follows twelve-factor conventions: configuration from the environment, logs to stdout or stderr, no local state, graceful shutdown on `SIGTERM`, admin tasks as separate commands under `cmd/`.
- If the user asks for a named architecture (hexagonal, clean, domain-driven), apply it inside `internal/` and keep the rules above for `cmd/`.

## The cmd directory

- One subdirectory per binary. The directory name is the binary name: `cmd/api/` builds `api`.
- Each contains `package main`. Keep it thin: read configuration, construct dependencies, start, wait for a signal, shut down. No business logic, nothing that another package would want to import.
- `main` is the only place that calls `os.Exit` or `log.Fatal`, reads `os.Args` and `os.Environ`, and creates the root `context.Context`.
- A larger CLI may split `package main` over several files in the same directory (`main.go`, `serve.go`, `config.go`). Do not create sub-packages under `cmd/<name>/` for logic; that belongs in `internal/`.

```bash
go build ./cmd/...         # compile every binary (discards the output)
go build -o bin/ ./cmd/... # write every binary into bin/
go run ./cmd/api           # run one
go install example.com/shop/cmd/api@latest
```

## The internal directory

- The compiler enforces it: a package under `.../internal/...` can be imported only by code rooted at the parent of that `internal` directory.
- Default for a program or service: everything except `main` goes under `internal/`. Nothing is public until someone outside needs it.
- `internal/` can exist at any depth. `order/internal/pricing` is visible only inside `order/...`. Use this to hide helpers of one area from the others.
- Moving a package out of `internal/` later is easy. Moving a public package into `internal/` breaks its importers. When unsure, start internal.
- Do not use `pkg/`. It adds a path element and no meaning. Keep it only in a project that already has it.

## Package boundaries

- A package name is short, lowercase, one word, and says what the package provides: `order`, `postgres`, `retry`. The directory has the same name.
- Never `util`, `utils`, `common`, `helpers`, `misc`, `shared`, `base`, `types`, `models`, `interfaces`. If no better name exists, the code belongs in the package that uses it.
- Split a package when it has two groups of files that do not use each other's unexported identifiers, or when a caller needs half of it without the other half's dependencies. Do not split to reduce file count.
- Merge packages that always change together or that need each other's internals. An import cycle is a sign of a wrong boundary: move the shared type down to the package both depend on, or declare an interface at the consumer.
- Many files in one package is normal. One type per file is not a Go convention. Name files after what they contain: `order.go`, `store.go`, `http.go`.
- Dependencies point inwards: `cmd` imports `internal/<area>`, areas import `internal/platform/...`, and platform packages import no business area.

## Where configuration lives

- Default mechanism: the standard library. Flags with `flag`, environment with `os.Getenv` or `os.LookupEnv`, one `Config` struct. Use a configuration library only if the project already has one or the user asks.
- Read configuration once, in `main` (or a `config.go` beside it, or `internal/config` when several binaries share it). Validate it there and fail at startup with a clear message.
- Pass values down as constructor parameters or small option structs. Packages under `internal/` never read the environment, flags or files themselves, and there is no global `Config` variable.
- Precedence when several sources exist: flag, then environment variable, then configuration file, then built-in default.
- Secrets come from the environment or a secret manager, never from a committed file. Commit only an example file (`config.example.yaml`, `.env.example`) and add the real names to `.gitignore`.
- Static files the binary needs (templates, SQL, default configuration) are embedded with `//go:embed` from the package that uses them, not read from a path relative to the working directory.

## Where tests live

| What                                   | Where                                                                        | Package clause                                                                                                      |
| -------------------------------------- | ---------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| Unit tests                             | `x_test.go` beside `x.go`                                                    | `package x_test` (black-box) by default for a new package                                                           |
| Tests that need unexported identifiers | Same directory                                                               | `package x`; or export the hook for tests only in `export_test.go` (`package x`)                                    |
| Examples                               | `example_test.go`                                                            | `package x_test`; functions `Example`, `ExampleT`, `ExampleT_Method` with an `// Output:` comment                   |
| Benchmarks                             | The `_test.go` file of the code they measure, or `bench_test.go`             | Either                                                                                                              |
| Fixtures and golden files              | `testdata/` beside the test                                                  | Not compiled; tests run with the package directory as working directory, so `os.ReadFile("testdata/in.json")` works |
| Shared test helpers                    | `internal/testutil/`, or `internal/<area>/<area>test/` for fakes of one area | A normal package; helpers take `testing.TB` and call `t.Helper()` first                                             |
| Integration tests                      | Beside the code, in files with `//go:build integration`                      | Run with `go test -tags=integration ./...`                                                                          |
| End-to-end tests across binaries       | `test/e2e/` at the root                                                      | Own package; only when such tests exist                                                                             |

- Only the `_test.go` suffix matters to the toolchain. Names such as `x_bench_test.go` or `x_example_test.go` are a habit, not a requirement.
- A Go file inside `testdata/` is ignored by the build and by `./...` patterns. That makes it the place for source files that are test input.
- A helper file used only by tests must itself end in `_test.go`, or it is compiled into the production package.
- Do not create a top-level `test/` or `tests/` directory for unit tests. Tests far from their code are not run by `go test ./pkg` and go stale.

## Monorepo and workspaces

- One module is the default, also for a repository with many binaries. One `go.mod` means one dependency set, one `go test ./...`, one version.
- Split into several modules only when parts need independent version tags, when a part has heavy dependencies that the rest must not inherit, or when parts are released to different consumers.

```text
platform/
├── go.work                # use ./libs/auth ./services/api ./services/worker
├── libs/
│   └── auth/
│       ├── go.mod         # module github.com/org/platform/libs/auth
│       └── auth.go
└── services/
    ├── api/
    │   ├── go.mod         # module github.com/org/platform/services/api
    │   ├── main.go
    │   └── internal/
    └── worker/
        ├── go.mod
        └── main.go
```

- The module path of a nested module is the repository path plus the directory. Its release tags carry the directory prefix: `libs/auth/v1.4.0`.
- Each `go.mod` must require a real version of its sibling modules; `go.work` only overrides where they are loaded from during local work.
- `go build ./...` and `go test ./...` cover only the module in the current directory. CI must loop over the module directories.

## Root files

| File                                                  | When                                                                                         |
| ----------------------------------------------------- | -------------------------------------------------------------------------------------------- |
| `go.mod`, `go.sum`                                    | Always (`go.sum` appears with the first dependency)                                          |
| `.golangci.yml`, `.editorconfig`                      | Always for a module; install with `scripts/init-config`                                      |
| `.gitignore`                                          | Always in a git repository                                                                   |
| `README.md`, `LICENSE`                                | Anything published or shared                                                                 |
| `.goreleaser.yml`, `Dockerfile`, `.github/workflows/` | When the project is released, containerised, or has CI                                       |
| `Makefile`                                            | Only when the project has multi-step commands that `go` and the skill's scripts do not cover |

A minimal `.gitignore`:

```text
/bin/
/dist/
*.test
*.out
coverage.html
.env
.env.*
!.env.example
```

Add `/vendor/` only when the project does not vendor, and `go.work` plus `go.work.sum` only when the workspace file is a local convenience.

## What not to create up front

- `pkg/`, `src/`, `lib/`: no meaning in Go. `src/` is a habit from other languages.
- `internal/handler`, `internal/service`, `internal/repository`, `internal/model`: layer packages. Group by business area.
- `util`, `common`, `helpers`, `shared`: no stated purpose, so everything lands there.
- `interfaces/`, `ports/`, `mocks/` before a second implementation or a consumer exists.
- `api/`, `configs/`, `scripts/`, `deployments/`, `docs/`, `web/`, `build/`, `test/`: create each when the first real file for it exists.
- A `cmd/` directory, a `Makefile`, a dependency-injection container or a configuration library for a single small binary.
- A second module or a `go.work` file before there is a versioning reason.
- Empty directories with `.gitkeep`, placeholder packages, or a `doc.go` with nothing to say.

## New-project checklist

1. Decide the type from [Pick a layout](#pick-a-layout). Ask the user if it is unclear.
2. `go mod init github.com/<owner>/<repo>`: lowercase, hyphens between words, equal to the repository URL. Set `go 1.25` or newer.
3. Write `main.go` (program) or the root package file (library) first. Create `internal/<area>/` when the first non-main code needs a home.
4. `scripts/init-config` to install `.golangci.yml` and `.editorconfig`.
5. Add `.gitignore`. Add `README.md` and `LICENSE` for anything shared.
6. Write the first test beside the first package.
7. `scripts/fmt`, then `scripts/check`, then `go test ./...`.

## Related

- `references/naming.md` for package and file names.
- `references/structs-interfaces.md` for consumer-side interfaces.
- `references/design-patterns.md` for architecture styles inside `internal/`.
- `references/dependency-management.md` for `go.mod`, `go.work` and tool dependencies.
- `references/dependency-injection.md` for wiring in `main`.
- `references/cli.md` for command structure and configuration precedence in CLIs.
- `references/testing.md` for test design.
- `references/refactoring.md` for moving packages safely.
- `references/ci.md` for workflow files.
