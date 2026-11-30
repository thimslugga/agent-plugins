# Dependency management

How to add, upgrade, remove, pin and audit Go module dependencies. Read it before running `go get` for a new module, when a version conflict or a `replace` shows up, when auditing for vulnerabilities or licences, or when setting up `go.work` or the `tool` directive.

## Contents

- [Before adding a dependency](#before-adding-a-dependency)
- [go.mod and go.sum hygiene](#gomod-and-gosum-hygiene)
- [Add, upgrade, remove](#add-upgrade-remove)
- [Versions and major-version paths](#versions-and-major-version-paths)
- [Minimal version selection](#minimal-version-selection)
- [Resolving conflicts: replace, exclude, retract](#resolving-conflicts-replace-exclude-retract)
- [The go and toolchain directives](#the-go-and-toolchain-directives)
- [Tool dependencies](#tool-dependencies)
- [Auditing](#auditing)
- [Automated updates](#automated-updates)
- [Workspaces](#workspaces)
- [Vendoring and private modules](#vendoring-and-private-modules)
- [Inspecting the dependency graph](#inspecting-the-dependency-graph)
- [Related](#related)

## Before adding a dependency

Least mechanism applies: core language, then the standard library, then a dependency.

- Do not run `go get` for a module that is new to `go.mod` without the user's agreement. State what it does, why the standard library cannot do the job, and the licence. Upgrading a module that is already required needs no such confirmation.
- Check, in this order: does the standard library or `golang.org/x/...` cover it; does the project already depend on something that does; is the module maintained (recent releases, a tagged `v1+`); is the licence compatible; how many transitive modules does it bring (`go mod graph` after a trial `go get` in a scratch copy).
- A small function is cheaper to copy than a module is to maintain. Copy it, with attribution if the licence requires it.
- Record the reason for every new dependency in the changelog or commit message.

## go.mod and go.sum hygiene

- Commit `go.mod` and `go.sum` together. `go.sum` is not a lock file; it holds the checksums that let the toolchain detect a module whose content changed.
- Run `go mod tidy` after every change to imports or requirements, before committing. In CI, fail when it would change anything: `go mod tidy -diff` (Go 1.23+) prints the diff and exits non-zero without writing.
- `go mod verify` checks that the module cache still matches `go.sum`. Run it in CI before the build.
- Never edit `go.sum` by hand. If it conflicts in a merge, take either side and run `go mod tidy`.
- Keep `// indirect` comments as `go mod tidy` writes them. A direct import marked indirect, or the reverse, means tidy has not been run.
- Do not leave a `replace` with a filesystem path in a committed `go.mod`. Use a workspace instead.
- The module path equals the repository URL, in lowercase: `github.com/org/project-name`.

| Command                         | Use                                                                            |
| ------------------------------- | ------------------------------------------------------------------------------ |
| `go mod tidy`                   | Add missing requirements, drop unused ones                                     |
| `go mod tidy -diff`             | CI gate: show what tidy would change (Go 1.23+)                                |
| `go mod download`               | Fill the module cache (Docker layer, offline build)                            |
| `go mod verify`                 | Check cached modules against `go.sum`                                          |
| `go mod why -m <module>`        | Shortest import chain that needs a module                                      |
| `go mod graph`                  | Full requirement graph, one edge per line                                      |
| `go mod edit`                   | Scripted edits: `-go=`, `-replace=`, `-dropreplace=`, `-exclude=`, `-retract=` |
| `go list -m all`                | The build list: every module with its selected version                         |
| `go list -m -versions <module>` | Versions the proxy knows                                                       |

## Add, upgrade, remove

```bash
go get example.com/mod@v1.6.0    # add or move to an exact version (preferred)
go get example.com/mod@latest    # newest release
go get example.com/mod@abc1234   # untagged commit, recorded as a pseudo-version
go get -u=patch ./...            # routine upgrade: patch releases only
go get -u ./...                  # minor and patch upgrades of everything the packages need
go get -u -t ./...               # the same, including test-only dependencies
go get example.com/mod@none      # remove the requirement, then run go mod tidy
```

- Default to an explicit version when adding and to `-u=patch` for routine upgrades. Use `-u` (minor) deliberately, one concern at a time.
- `go get` no longer installs binaries. Use `go install pkg@version` for a one-off tool, or the `tool` directive for a project tool.
- After every change to requirements, run this sequence and do not commit until it is clean:

```bash
go mod tidy
go build ./...
go test ./...
go vet ./...
govulncheck ./...
```

- Read the release notes before upgrading a module that touches persistence, serialisation, networking, authentication, authorisation, cryptography or your public API. A minor release of a `v0` module may break anything.
- A major upgrade is an import-path change (`/v2` to `/v3`), so it is a code change, not a `go get -u`. Both majors can coexist in one build, which allows a package-by-package migration.

## Versions and major-version paths

- Versions are `vMAJOR.MINOR.PATCH`. The `v` prefix is required in tags and in `go.mod`.
- `v0.x.y` and pre-releases (`v1.5.0-beta.1`) carry no compatibility promise. `v1+` promises compatibility within the major.
- From `v2` on, the module path ends in `/vN`, in `go.mod` and in every import. Different majors are different modules.

```go
import "github.com/example/pkg/v2/subpkg"
```

- When you release your own `v2`: change the `module` line to `.../v2`, update every internal import, and tag `v2.0.0`. Forgetting the internal imports makes the module import its own `v1`.
- A multi-module repository tags each nested module with its directory prefix: `tools/cli/v1.2.0`.
- Pseudo-version: `v0.0.0-20210101120000-abcdef123456` (base version, UTC commit time, 12-character commit hash). It marks an untagged commit; replace it with a tagged release when one exists.
- `+incompatible` marks a `v2+` tag from a repository without the `/vN` path. Treat the module as having no compatibility promise.
- `gopkg.in` paths carry the major as a dotted suffix: `gopkg.in/yaml.v3`.

## Minimal version selection

- For each module, the build uses the highest version that any `go.mod` in the graph requires. It never uses a newer version only because one exists. If A requires `pkg v1.2.0` and B requires `pkg v1.3.0`, the build uses `v1.3.0`, even when `v1.9.0` is published.
- The result depends only on the `go.mod` files, so builds are reproducible without a lock file.
- Consequences:
  - Nothing upgrades until you, or a dependency you upgrade, asks for it. Security fixes need an explicit `go get`.
  - You cannot hold a module below the version another dependency requires. To get below it, downgrade or replace the dependency that requires it.
  - `go get pkg@v1.2.0` on a module that is currently higher is a downgrade. It also downgrades every module that needs a newer `pkg`. Read the `go get` output.
  - To raise a transitive dependency (for example to pick up a vulnerability fix), require it directly: `go get example.com/transitive@v1.5.0`. It appears in `go.mod` as `// indirect`.

## Resolving conflicts: replace, exclude, retract

Diagnose first:

```bash
go mod why -m example.com/mod                 # why is it in the build
go list -m example.com/mod                    # which version was selected
go mod graph | grep ' example.com/mod@'       # who requires which version
```

| Situation                                                     | Fix, in order of preference                                                                                              |
| ------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------ |
| A transitive version is too old or vulnerable                 | Upgrade the direct dependency that brings it. If that is not enough, `go get` the transitive module at the fixed version |
| Two dependencies need incompatible versions of the same major | Upgrade the one that lags. As a last resort, `replace` to a version both tolerate, with a comment and an issue link      |
| One published version is broken                               | `go mod edit -exclude=example.com/mod@v1.3.0`. Requirements on it move to the next higher version                        |
| You need a fix that is not released                           | `replace example.com/mod => github.com/you/fork v1.2.4-0.<pseudo-version>`. Remove it when upstream releases             |
| You are developing two local modules together                 | A workspace, not `replace`                                                                                               |
| You published a bad version of your own module                | `retract` in a new release                                                                                               |

```go
// go.mod
replace example.com/mod v1.2.0 => example.com/mod v1.3.1 // only when v1.2.0 is selected
replace example.com/mod => ../mod                         // every version; local only, never commit

retract v1.0.0           // critical bug in auth
retract [v1.1.0, v1.2.0] // published by mistake
```

- `replace` and `exclude` apply only in the main module's `go.mod`. They are ignored when your module is a dependency, so a library that needs a `replace` to build is broken for its users. Remove every `replace` before tagging a library.
- A binary installed with `go install pkg@version` refuses to build when its `go.mod` contains `replace` directives.
- Every `replace` and `exclude` that stays in `go.mod` carries a comment with the reason and the condition for removing it.
- A retracted version stays downloadable. `go get` stops selecting it, and `go list -m -u` reports it.

## The go and toolchain directives

- The `go` line is a hard minimum (Go 1.21+): an older toolchain refuses to build the module, or downloads a newer one, depending on `GOTOOLCHAIN`. It also sets the language version, and it limits what `modernize` suggests.
- House minimum is `go 1.25`. Do not use an API newer than the `go` line. Raise the line deliberately, in its own commit: `go get go@1.26` or `go mod edit -go=1.26`, then `go mod tidy`.
- Do not raise the `go` line only to add a tool or a dependency. If a dependency requires a newer Go, `go get` raises the line for you; treat that as a decision to review, and for a library prefer a dependency version that does not force it.
- A library keeps its `go` line as low as its code allows, because the line becomes the minimum for every consumer.
- `toolchain` names the toolchain to use when it is newer than the `go` line. Leave it out unless the project needs a specific patch release; `go mod tidy` and `go get` manage it.

## Tool dependencies

Go 1.24+ tracks executable tools in `go.mod` with `tool` directives. Do not create a `tools.go` blank-import file.

```bash
go get -tool golang.org/x/vuln/cmd/govulncheck@latest   # add
go tool govulncheck ./...                                # run the pinned version
go get -u tool                                           # upgrade all tools, then review go.mod
go install tool                                          # install every tool into GOBIN
go get -tool golang.org/x/vuln/cmd/govulncheck@none      # remove
```

- `go tool <name>` builds the tool on first use and caches it. It runs the version in `go.mod`, so local and CI runs agree.
- Tool requirements share the module graph with your code. A tool with heavy dependencies can raise the versions your program builds with. Keep such tools in a separate module file:

```bash
go mod init -modfile=tools.mod example.com/project/tools
go get -modfile=tools.mod -tool golang.org/x/perf/cmd/benchstat@latest
go tool -modfile=tools.mod benchstat old.txt new.txt
```

- Do not manage `golangci-lint` as a `tool` directive. Install a pinned release binary; the linter's result depends on the exact build, and its dependency graph is large. `gofumpt`, `govulncheck`, `benchstat` and code generators (`stringer`, `mockgen`, `sqlc`) are good candidates.
- Invoke generators from `//go:generate go tool <name> ...` so that `go generate` uses the pinned version.

## Auditing

### Vulnerabilities

`govulncheck` reports only the vulnerabilities whose affected symbols your code can reach, with the call path. It covers the standard library of the toolchain that runs it.

```bash
govulncheck ./...                     # source scan, the default
govulncheck -test ./...               # include test code
govulncheck -show verbose ./...       # also list vulnerabilities in modules you import but do not call
govulncheck -mode=binary ./bin/app    # scan a built binary
govulncheck -format json ./...        # machine-readable
```

- Run it before every release, after every dependency change, and on a schedule in CI (new advisories appear without any change in your code).
- Exit status is 3 when a reachable vulnerability is found in the default text output. With `-format json` or `-format sarif` it exits 0 whether or not it finds anything, so a CI gate must use text output or parse the result.
- Fix by upgrading to the "Fixed in" version: `go get example.com/mod@vX.Y.Z` for a module, a newer Go patch release for the standard library. If no fix exists, remove the call path or replace the dependency, and record the decision.
- A finding in a module you import but never call (shown only with `-show verbose`) is not an emergency, but upgrade at the next routine update.

### Outdated modules

```bash
go list -m -u all    # every module; "[v1.2.3]" after a line is the newer version
go list -m -u -f '{{if and .Update (not .Indirect)}}{{.Path}}: {{.Version}} -> {{.Update.Version}}{{end}}' all
```

The second form lists direct dependencies only. `go-mod-outdated` (`go list -u -m -json all | go-mod-outdated -update -direct`) gives the same data as a table; use it only if the project already has it.

### Licences

- Check the licence of each new direct dependency on its pkg.go.dev page before adding it.
- For a full report across the build, use `go-licenses` (`github.com/google/go-licenses`): `go-licenses report ./...` lists package, licence URL and licence type; `go-licenses check ./... --disallowed_types=forbidden,restricted` fails on the listed categories. Add it as a CI step for software that is distributed to others.
- A binary that links a module must meet that module's licence terms even when the dependency is indirect.

### What is linked into the binary

- `go.mod` does not separate test-only from production requirements. A module listed there is not always in the binary.
- `go version -m ./bin/app` prints the modules that were linked. `go list -deps ./cmd/app` prints the packages.
- `go mod why -m <module>` names the importer. A chain that passes only through `_test.go` files means test-only.
- For size per package, use `go tool nm -size -sort size ./bin/app`, or `gsa` (`github.com/Zxilly/go-size-analyzer`) for a visual breakdown.

## Automated updates

- Default: Dependabot on GitHub, with weekly grouped minor and patch updates for `gomod` and a second entry for `github-actions`. A template is in `assets/ci/dependabot.yml`.
- Use Renovate instead when the repository is not on GitHub, when versions in Dockerfiles or Makefiles must also be updated (regex managers), or when the repository is a multi-module workspace. Set `"postUpdateOptions": ["gomodTidy"]`; Renovate does not run `go mod tidy` without it.
- Auto-merge policy: a patch update may merge automatically when the required checks (tests, lint, `govulncheck`) pass. Minor updates need a look at the release notes. Major updates always need a human, because they change import paths.
- Automated updates are only as safe as the test suite. Do not enable auto-merge on a repository without required status checks.
- When reviewing an update pull request, read the changelog of the new version, not only the diff of `go.mod`.

## Workspaces

`go.work` lets several modules on disk build against each other without `replace` directives.

| Situation                                                             | Use                                            |
| --------------------------------------------------------------------- | ---------------------------------------------- |
| One module                                                            | `go.mod` only                                  |
| Editing a library and its consumer together, in separate repositories | A local `go.work`, not committed               |
| Monorepo where every module is in the repository                      | A committed `go.work`                          |
| A published library                                                   | `go.mod` must be correct without the workspace |

```bash
go work init ./api ./worker    # create go.work
go work use ./shared           # add a module
go work use -r .               # add every module under the current directory
go work sync                   # push the workspace build list back into each go.mod
```

- A workspace changes only local builds. Consumers of a module never see it, so each `go.mod` must still require a real, published version of its siblings.
- Verify a module without the workspace before tagging it: `GOWORK=off go build ./... && GOWORK=off go test ./...`.
- `./...` matches only the module in the current directory, not the whole workspace. To test every module, loop over the directories.
- `go mod tidy` works per module and ignores the workspace. It fails when a sibling module has no published version that satisfies the requirement.
- When `go.work` is not committed, add `go.work` and `go.work.sum` to `.gitignore`. When it is committed, commit `go.work.sum` with it.

## Vendoring and private modules

- Do not vendor by default. The module proxy and `go.sum` already give reproducible builds.
- Vendor when the build has no network or proxy access, or when policy requires the source of every dependency in the repository. Run `go mod vendor` after every dependency change and commit `vendor/`. When `vendor/` exists, the `go` command builds from it by default.
- CI gate for a vendored repository: `go mod vendor && git diff --exit-code -- vendor`.
- Private modules: set `GOPRIVATE` to the path prefixes (`go env -w GOPRIVATE=github.com/yourorg/*`). The `go` command then skips the public proxy and checksum database for them. Authentication is the job of git (`.netrc`, a credential helper, or an SSH `insteadOf` rule). Never put a token in `go.mod`, in a `replace`, or in a committed file.

## Inspecting the dependency graph

```bash
go mod graph                                       # "requirer requirement" pairs, path@version
go mod graph | grep ' example.com/mod@'            # every requirer of a module
go mod why -m example.com/mod                      # one import chain from your code
go list -m -json all                               # build list with Replace, Indirect, GoVersion fields
go list -deps -f '{{if not .Standard}}{{.ImportPath}}{{end}}' ./cmd/app   # packages one binary needs
```

- For a picture, pipe into `modgraphviz` (needs Graphviz `dot`): `go mod graph | go run golang.org/x/exp/cmd/modgraphviz@latest | dot -Tsvg -o deps.svg`. Green nodes are the versions that minimal version selection chose; grey nodes are required but not selected.
- For graph queries, use `digraph` (`golang.org/x/tools/cmd/digraph`): `go mod graph | digraph reverse example.com/mod@v1.2.3` lists everything that depends on that node, and `digraph somepath <from> <to>` prints one path. Node names must match the `path@version` text in the graph exactly.

## Related

- `references/ci.md` for the workflow files that run `go mod tidy -diff`, `govulncheck`, Dependabot and auto-merge.
- `references/security.md` for fixing vulnerable code paths.
- `references/libraries.md` for vetted library choices.
- `references/project-layout.md` for where `go.mod` and `go.work` sit in a repository.
