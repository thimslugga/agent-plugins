# Continuous integration

What a Go pipeline runs, in what order, and how to release and harden it on GitHub Actions. Read it when adding CI to a project, reviewing or fixing a file under `.github/workflows/`, setting up releases or container builds, or configuring repository security settings.

## Contents

- [Pipeline order](#pipeline-order)
- [Templates](#templates)
- [Workflow rules](#workflow-rules)
- [Test job](#test-job)
- [Lint job](#lint-job)
- [Security job](#security-job)
- [Integration tests](#integration-tests)
- [Dependency updates](#dependency-updates)
- [Release with GoReleaser](#release-with-goreleaser)
- [Container builds](#container-builds)
- [Repository security settings](#repository-security-settings)
- [Review checklist for a workflow file](#review-checklist-for-a-workflow-file)
- [Related](#related)

## Pipeline order

Cheap and deterministic checks first, so that a failure costs seconds. CI runs the same commands a developer runs locally; a check that exists only in CI gets bypassed.

| Order | Step                     | Command                                                                 | Gate                  |
| ----- | ------------------------ | ----------------------------------------------------------------------- | --------------------- |
| 1     | Module integrity         | `go mod verify`                                                         | Yes                   |
| 2     | Tidy check               | `go mod tidy -diff` (Go 1.23+)                                          | Yes                   |
| 3     | Build                    | `go build ./...`                                                        | Yes                   |
| 4     | Format gate              | `gofumpt -l .` prints nothing, or `golangci-lint fmt --diff` exits 0    | Yes                   |
| 5     | Vet                      | `go vet ./...`                                                          | Yes                   |
| 6     | Lint                     | `golangci-lint run` with a pinned version and the house `.golangci.yml` | Yes                   |
| 7     | Tests                    | `go test -race -shuffle=on -coverprofile=coverage.out ./...`            | Yes                   |
| 8     | Coverage floor           | `go tool cover -func=coverage.out`, compare the total                   | Team choice           |
| 9     | Vulnerabilities          | `govulncheck ./...`                                                     | Yes                   |
| 10    | Static security analysis | gosec, CodeQL                                                           | Report only           |
| 11    | Integration tests        | `go test -race -tags=integration -count=1 ./...`                        | Yes, where they exist |
| 12    | Release                  | GoReleaser on a `v*` tag                                                | Not on pull requests  |

Steps 4 to 6 are what `scripts/check` runs locally. In the templates, steps 1 to 3 and 7 to 8 are one job, 4 to 6 a second job, and 9 to 10 a third, so they run in parallel and report separately.

## Templates

Copy a template into the project, then edit the items in the last column. The files are in `assets/ci/` of this skill.

| File                                  | Install as                                    | Purpose                                                                                                                                            | Customise                                                                                        |
| ------------------------------------- | --------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------ |
| `assets/ci/test.yml`                  | `.github/workflows/test.yml`                  | `go mod verify`, tidy check, build, race tests with shuffle, coverage floor, on a Go version matrix                                                | Matrix (lowest entry equals the `go` line in `go.mod`), `COVERAGE_MIN` (default 80), branch name |
| `assets/ci/lint.yml`                  | `.github/workflows/lint.yml`                  | `go vet`, then pinned golangci-lint, which also reports gofumpt and goimports differences                                                          | golangci-lint `version` (same as local), branch name. Needs a supported lint config at the root  |
| `assets/ci/security.yml`              | `.github/workflows/security.yml`              | govulncheck as a gate, gosec as SARIF report only, CodeQL with `security-extended`, plus a weekly run                                              | Schedule, branch name. Delete the gosec and CodeQL jobs if code scanning is unavailable          |
| `assets/ci/integration.yml`           | `.github/workflows/integration.yml`           | Tests behind the `integration` build tag against Postgres and Redis service containers                                                             | Services, image tags, environment variable names                                                 |
| `assets/ci/release.yml`               | `.github/workflows/release.yml`               | Runs tests, then GoReleaser, on a `v*` tag                                                                                                         | Uncomment `environment: release` after creating that environment                                 |
| `assets/ci/goreleaser.yml`            | `.goreleaser.yml`                             | GoReleaser v2 config for a program: static cross-compiled binaries, archives, checksums, changelog                                                 | `id`, `main`, `binary`, platforms, `-X` variables. Repeat the build entry per binary             |
| `assets/ci/docker.yml`                | `.github/workflows/docker.yml`                | Builds the image and scans it with Trivy on every change. Pushes a multi-platform image with SBOM and provenance to GHCR from `main` and tags only | Platforms, image name, registry, severity list                                                   |
| `assets/ci/dependabot.yml`            | `.github/dependabot.yml`                      | Weekly grouped update pull requests for Go modules, Actions and Docker                                                                             | Delete unused ecosystems; one `gomod` entry per module directory                                 |
| `assets/ci/dependabot-auto-merge.yml` | `.github/workflows/dependabot-auto-merge.yml` | Optional. Enables auto-merge on Dependabot patch updates                                                                                           | Use only with required status checks. Add minor updates if wanted                                |

- A new project needs `test.yml`, `lint.yml`, `security.yml` and `dependabot.yml`. Add the others when the project has integration tests, releases or an image.
- Every action in the templates is pinned to a full commit SHA with the version in a comment. The `github-actions` entry in `dependabot.yml` keeps those pins current. Keep that form when you add a step.
- When improving an existing pipeline, read its workflow files first, compare them with [Pipeline order](#pipeline-order), and add only what is missing. Do not replace a working workflow with a template.

## Workflow rules

- Set `permissions: contents: read` at the top of every workflow. Grant anything more per job, on the one job that needs it.
- Pin actions. Third-party actions always by full commit SHA; a tag can be moved to different code. `@main`, `@master` and `@latest` are never acceptable.
- Trigger on `pull_request` and on `push` to the default branch. Do not use `pull_request_target` to build or test pull request code: it runs with the base repository's secrets and a write token.
- Never interpolate untrusted event data into a `run:` script (`${{ github.event.pull_request.title }}`, branch names, comment bodies). Pass it through `env:` and quote the shell variable.
- No secrets in workflow files. No downloading and piping a script into a shell. Install tools from a pinned version.
- Use `actions/checkout` with `persist-credentials: false` unless a later step must push with the job token.
- `strategy.fail-fast: false` on a version matrix, so that one failing Go version does not cancel the others.
- Add a `concurrency` group that cancels superseded runs of the same pull request.
- `actions/setup-go` caches the module and build caches by default, keyed on `go.sum`. Do not add a second cache step for them.
- Take the Go version from one place. `go-version-file: go.mod` follows the project; `stable` follows the newest release. A `go` line with a patch number (`go 1.25.0`) selects exactly that patch, so prefer `stable` for the jobs that scan or release.

## Test job

- `-race` is required in CI. A data race is undefined behaviour and the detector only finds races that execute, so it must run with the full suite. It needs cgo, which the hosted Linux runners have.
- `-shuffle=on` randomises test order and exposes tests that depend on each other. The seed is printed on failure; reproduce with `-shuffle=<seed>`.
- Do not pass `-v` in CI unless the output goes to a formatter. It hides the failure in noise.
- The matrix has two entries: the minimum Go version the module supports (the `go` line) and `stable`. A library adds every supported minor in between; a service needs only the version it deploys with.
- `go mod tidy -diff` fails when `go.mod` or `go.sum` is not tidy, without modifying the checkout.
- A multi-module repository runs the job once per module directory (a matrix over directories with `working-directory`). `./...` does not cross module boundaries.
- Coverage: the template compares the total from `go tool cover -func` with `COVERAGE_MIN`. The number is a team choice; a floor stops decay, it does not prove quality. Count coverage from other packages' tests with `-coverpkg=./...` when tests live apart from the code. Use a hosted service (Codecov, Coveralls) only when the team wants per-line pull request annotations; it adds a third-party action and a token.
- Generated code: add a step that runs `go generate ./...` and then `git diff --exit-code`, so that stale generated files fail the build.

## Lint job

- CI uses the project's lint config. In a new project, `scripts/init-config` installs the house `.golangci.yml`. Do not pass linter selections on the command line; the config file is the single source.
- Pin the golangci-lint version (`version: v2.x.y` in the action). A new release adds and changes checks, so `latest` makes the build fail on unrelated pull requests. Upgrade it in its own pull request and keep the local version equal.
- The house config enables the `gofumpt` and `goimports` formatters, and `golangci-lint run` reports files that differ from their output. That is the format gate in CI. Without golangci-lint, the gate is `test -z "$(gofumpt -l .)"`.
- `go vet ./...` stays a separate step: it needs no extra tool and gives a result even when the linter step cannot start.
- To adopt the linter on a codebase with many existing findings, set `only-new-issues: true` on the action (or `--new-from-merge-base=origin/main` on the command line) and remove it when the backlog is cleared. Do not disable linters to get a green build.

## Security job

- `govulncheck ./...` is a gate. It fails only for vulnerabilities whose affected code the program can reach. Run it on every pull request, on the default branch, and on a schedule, because advisories are published without any change in the repository.
- A govulncheck failure is fixed by upgrading the module or the Go version. It has no per-finding suppression; do not wrap it in `|| true`.
- gosec is not in the house lint config because it is noisy as a gate. The template runs it with `-no-fail` and uploads SARIF, so its findings appear in the repository's Security tab for triage.
- CodeQL runs the `security-extended` query suite. Results also go to the Security tab.
- SARIF upload needs `security-events: write` on that job, and code scanning must be available for the repository (public repositories, or GitHub Advanced Security).
- Secret scanning and push protection are repository settings, not workflow steps. Turn them on.

## Integration tests

- Mark integration tests with `//go:build integration`, so that `go test ./...` stays fast and needs no services.
- `-count=1` disables the test cache. A cached pass says nothing about a service interaction.
- Service containers must declare a health check; the job then waits for them. Tests read addresses from environment variables, never hard-coded hosts.
- Keep `-race` on for integration tests.
- When the project already uses testcontainers, drop the `services:` block; the tests start their own containers.

## Dependency updates

- Default: Dependabot with `assets/ci/dependabot.yml`. Minor and patch Go updates arrive grouped in one pull request; each major update gets its own.
- Always include the `github-actions` ecosystem. Without it the SHA pins go stale.
- Auto-merge is opt-in. `assets/ci/dependabot-auto-merge.yml` only enables auto-merge for patch updates; the merge happens when the required checks pass. Without required status checks on the branch it merges at once, so configure branch protection first.
- The auto-merge workflow holds `contents: write` and `pull-requests: write`. It must not check out or execute pull request code, and its guard tests `github.event.pull_request.user.login`, not `github.actor`.
- Renovate is the alternative for repositories outside GitHub or when versions in Dockerfiles and Makefiles must be tracked. Set `"postUpdateOptions": ["gomodTidy"]`.

## Release with GoReleaser

- A release is a pushed tag `vX.Y.Z` on a commit that has passed CI. The release workflow triggers only on `v*` tags, so a pull request cannot start it.
- `contents: write` is granted to the release job only. For a manual approval step, create a `release` environment with required reviewers and reference it from the job.
- Check out with `fetch-depth: 0`. GoReleaser builds the changelog from the commits since the previous tag.

| Project                        | Release method                                                                      |
| ------------------------------ | ----------------------------------------------------------------------------------- |
| Library                        | No GoReleaser. Push the tag; optionally `gh release create vX.Y.Z --generate-notes` |
| One program                    | `assets/ci/goreleaser.yml` as `.goreleaser.yml`                                     |
| Several programs in one module | The same file with one `builds` entry per `cmd/<name>`, each with a unique `id`     |

- Build settings in the template: `CGO_ENABLED=0` for static binaries, `-trimpath` for reproducible paths, `-s -w` to strip symbols, and `-X main.version={{ .Version }}` to stamp the version. The `-X` target must be a package-level `string` variable; a misspelled path is silently ignored.
- Without `-X`, a binary can still report its version from `debug.ReadBuildInfo()`.
- Validate before tagging: `goreleaser check`, then `goreleaser release --snapshot --clean` builds everything locally without publishing.
- The config uses `version: 2` and the `formats:` list in `archives`, which needs GoReleaser v2.6 or newer.
- Never move or reuse a published tag. The module proxy and checksum database keep the first content they saw; fix a bad release with a new version and a `retract` directive.

## Container builds

- Use a multi-stage Dockerfile: build in a `golang` image with `CGO_ENABLED=0`, copy the binary into a minimal runtime image (distroless static or `scratch`), run as a non-root user. Copy `go.mod` and `go.sum` and run `go mod download` before copying the source, so that the dependency layer is cached.
- Pin base images by tag and digest; the `docker` entry in Dependabot updates them.
- In `assets/ci/docker.yml`, Buildx exports one multi-platform OCI archive with SBOM and provenance. Each scan job downloads that artifact by ID, extracts its assigned platform with Skopeo, and runs Trivy. A `CRITICAL` or `HIGH` finding blocks publication. After every platform passes, the push job copies the same archive to GHCR with `--all --preserve-digests`. Only that job has `packages: write`, and it runs on pushes to `main` and `v*` tags.
- The push job authenticates to GHCR with the job token. Another registry needs credentials stored as repository secrets.
- `provenance: mode=max` and `sbom: true` attach build provenance and a software bill of materials to the pushed image.
- Multi-platform builds use QEMU emulation and are slow. Remove platforms you do not ship. For a pure-Go binary, cross-compile in the build stage instead (`GOOS` and `GOARCH` from the `TARGETOS` and `TARGETARCH` build arguments, with `FROM --platform=$BUILDPLATFORM`), which avoids emulation.
- Image tags come from the git ref: `1.2.3`, `1.2` and `1` for a tag `v1.2.3`, the branch name, and the commit SHA.

## Repository security settings

Workflow files are only trustworthy when these settings are in place. All are under the repository's Settings pages (`/settings/branches`, `/settings/actions`, `/settings/secrets/actions`, `/settings/environments`).

Branch protection or ruleset for the default branch:

- Require a pull request before merging, with at least one approval.
- Dismiss stale approvals when new commits are pushed.
- Require status checks to pass, and list every CI job by name (`Test (Go stable)`, `Lint`, `govulncheck`). A job that is not listed does not block a merge.
- Require branches to be up to date before merging.
- Do not allow bypass, including for administrators.

Actions settings:

- Default workflow permissions: read repository contents and packages. Workflows then declare what they need.
- Leave "Allow GitHub Actions to create and approve pull requests" off, unless the auto-merge workflow is in use.
- Public repository: require approval before workflows run for pull requests from outside collaborators.
- Restrict allowed actions to GitHub-owned actions plus an explicit list, where the organisation supports it.

Secrets and environments:

- Store secrets in the repository or environment secret store. Rotate third-party tokens on a schedule.
- Put release and deployment secrets in an environment with required reviewers, not in repository-wide secrets.
- Pull requests from forks get no secrets and a read-only token. Do not work around that with `pull_request_target`.

| Permission               | Needed by                              | Risk                                                     |
| ------------------------ | -------------------------------------- | -------------------------------------------------------- |
| `contents: read`         | Every workflow                         | Low                                                      |
| `contents: write`        | Release, auto-merge                    | High: can change repository contents and create releases |
| `pull-requests: write`   | Auto-merge                             | High: can approve and merge pull requests                |
| `packages: write`        | Image push                             | High: can publish images                                 |
| `security-events: write` | SARIF upload (gosec, CodeQL, Trivy)    | Medium                                                   |
| `id-token: write`        | Keyless signing, cloud login with OIDC | Medium. Not needed by the templates                      |

## Review checklist for a workflow file

- [ ] Top-level `permissions` is `contents: read` or `{}`; write scopes are per job.
- [ ] Every `uses:` is pinned; third-party actions by commit SHA.
- [ ] No `pull_request_target`, or it never checks out or runs pull request code.
- [ ] No `${{ github.event.* }}` text inside a `run:` script.
- [ ] No secret printed, passed as a command-line argument, or exposed to a job that runs for fork pull requests.
- [ ] No `curl ... | sh`; no tool installed at `@latest` or `@main` in a gating step.
- [ ] Tests run with `-race`; the module tidy check exists; `fail-fast: false` on the matrix.
- [ ] golangci-lint version is pinned and uses the repository config.
- [ ] `govulncheck` runs and is not allowed to fail.
- [ ] Publishing jobs (release, image push, auto-merge) cannot be reached from a pull request event with untrusted code.
- [ ] Every gating job is a required status check on the default branch.

## Related

- `references/lint.md` for the linter config and how to handle findings.
- `references/testing.md` for test design and build tags.
- `references/security.md` for interpreting and fixing security findings.
- `references/dependency-management.md` for `govulncheck`, update policy and module hygiene.
- `references/project-layout.md` for where workflow and config files sit.
