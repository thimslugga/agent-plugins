# golang-pro

An agent skill for writing, editing, and reviewing Go code to a consistent,
strict, opinionated standard: **gofumpt**-formatted, `go vet` clean,
**golangci-lint** clean under a curated v2 config — grounded in Effective Go
and the Google Go Style Guide.

## Layout

- `SKILL.md`: the workflow, the always-on core rules, and a table of contents that links every reference file with the task it is for.
- `references/`: one file per topic, each linked directly from `SKILL.md` and read only when a task needs it. Files over 100 lines open with a contents list. Reference files do not link to each other.
  - Language and API design: `naming`, `code-style`, `documentation`, `errors`, `structs-interfaces`, `data-structures`, `safety`, `design-patterns`, `modernize`.
  - Concurrency: `concurrency`, `context`.
  - Testing and maintenance: `testing`, `refactoring`, `troubleshooting`, `lint`, `gopls`.
  - Performance: `benchmarking`, `profiling`, `performance`.
  - Security and operations: `security`, `observability`.
  - Services and data: `database`, `grpc`, `graphql`, `openapi-swagger`.
  - Command-line programs: `cli`, `kong` (preferred parser), `koanf` (preferred layered configuration), `cobra`, `viper`.
  - Project, dependencies and CI: `project-layout`, `dependency-management`, `libraries`, `ci`.
  - Dependency injection: `dependency-injection`, `wire`, `dig-fx`, `samber-do`.
  - samber libraries: `samber-lo`, `samber-mo`, `samber-ro`, `samber-hot`, `samber-oops`, `samber-slog`.
- `assets/`: shared configuration.
  - `.golangci.yml`: curated strict golangci-lint v2 config for modules.
  - `.golangci-script.yml`: relaxed profile for one-off programs.
  - `.editorconfig`: editor whitespace and indent defaults (Go: tabs).
  - `ci/`: GitHub Actions, Dependabot and GoReleaser templates, described in `references/ci.md`. Actions are pinned to commit SHAs.
- `scripts/`: the executable workflow.
  - `new-script`: scaffold a one-shot `package main` program plus a script-profile `.golangci.yml`, unless a config is already discoverable upward or `--no-config` is given.
  - `init-config`: install the shared config into a module, preserving local and inherited lint settings unless given `--force`.
  - `check`: `gofumpt -l` gate, `go vet`, `golangci-lint run` (`--script` skips golangci-lint for ad-hoc checks).
  - `fmt`: `gofumpt -w`, plus `goimports -w` when available.
- `agents/openai.toml`: provider-specific adaptation notes.

## Adding a reference

1. Write `references/<topic>.md`: a title, one or two sentences on when to read it, and a `## Contents` list if it is over 100 lines.
2. Add one row to the matching table in `SKILL.md`. Do not link it from another reference file.
3. Run `rumdl check` on the skill directory.

## Usage

```bash
# New module: install the shared config
scripts/init-config

# One-off program: scaffold + script-profile config
scripts/new-script hello

# Lint (format gate + vet + golangci-lint)
scripts/check

# Format
scripts/fmt
```

Requires the Go toolchain on PATH (go >= 1.25), `gofumpt`, and
`golangci-lint` for the full profile:

```bash
go install mvdan.cc/gofumpt@latest
# golangci-lint: pin a release per https://golangci-lint.run/docs/installation/
```

## Design decisions

- **gofumpt, not gofmt**: strict superset; running `gofmt` after `gofumpt`
  produces no changes.
- **One complexity family** (`cyclop`, max 15): `funlen`/`gocognit`/`nestif`
  are never stacked on top.
- **gofumpt owns whitespace**: `wsl`, `nlreturn`, `lll` are banned from the
  config — no formatter-vs-linter fights.
- **No `wrapcheck`**: it conflicts with the Go 1.13 doctrine against
  wrapping implementation details into your API.
- **No `gochecknoglobals`**: it fights idiomatic globals (sentinel errors,
  `template.Must`).
- **`govet` runs `enable-all` minus `shadow` and `fieldalignment`**: shadow
  is false-positive-prone; fieldalignment suggests churny reordering.
- **`revive` is curated to doc-comment rules** (`exported`,
  `package-comments`) plus `indent-error-flow` (guard clauses); staticcheck
  already covers identifier style, so nothing double-reports.

## Testing

Run `bash tests/workflow.sh` from the skill directory to check file selection,
inherited lint configs and the standalone CLI with the real Go tools.

- `bash -n` on all scripts; `--help` / argument-validation paths.
- `new-script` scaffold verified gofumpt-clean and `go vet`-clean with the
  real toolchain; `check`/`fmt` exercised end to end.
- `init-config` tested in a temp dir (fresh install, skip-without-`--force`,
  `--force` overwrite).
- Both `.golangci*.yml` assets validated as YAML; every settings key used
  was verified against the golangci-lint v2 reference config.
