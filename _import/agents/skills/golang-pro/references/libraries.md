# Choosing libraries and tools

How to decide whether a task needs a dependency at all, which standard library package already covers it, which third-party module to pick when it does not, and how to look up a package's documentation, versions and vulnerabilities. Read before adding a `require` line or recommending a library.

## Contents

- [Decision procedure](#decision-procedure)
- [Vetting a module](#vetting-a-module)
- [The standard library already does this](#the-standard-library-already-does-this)
- [Official extensions (golang.org/x)](#official-extensions-golangorgx)
- [When the standard library is not enough](#when-the-standard-library-is-not-enough)
- [Choosing between overlapping libraries](#choosing-between-overlapping-libraries)
- [Developer tools](#developer-tools)
- [Looking up documentation and versions](#looking-up-documentation-and-versions)
- [Related](#related)
- [Sources](#sources)

## Decision procedure

Stop at the first step that does the job.

1. *Core language.* A loop, a map, a struct, a closure, a generic function of ten lines. Writing it is cheaper than owning a dependency.
2. *Standard library.* Check the table below; many needs that used to require a module are now in the stdlib (`slices`, `maps`, `log/slog`, `net/http` routing, `uuid`).
3. *A dependency the project already has.* Read `go.mod` first. If the module is already a direct requirement, use it and match how the project uses it. Do not introduce a second library for the same job (two loggers, two routers, two assertion styles).
4. *`golang.org/x/...`.* Maintained by the Go team, same review standards, small footprint.
5. *A new third-party module.* Only when the steps above cannot do the job. Vet it (next section), pick one, and state the reason in the changelog.

Rules:

- A library that only wraps the stdlib without adding capability is not a reason to add a dependency.
- Prefer the smallest module that solves the problem. A framework brought in for one helper is the wrong trade.
- Every dependency adds supply-chain surface, upgrade work and transitive modules. Check what comes with it before `go get`.
- Unmaintained or archived modules: do not add them without asking the user.
- When the user names a library, use it. When the project is built on a framework (Gin, Echo, Fx, testify), follow the project; do not rewrite it to stdlib uninvited.

## Vetting a module

Check all of these before adding a module. The commands are in [Looking up documentation and versions](#looking-up-documentation-and-versions).

| Signal          | What to look for                                                                                                       | Red flag                                                                             |
| --------------- | ---------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------ |
| Maintenance     | Recent tagged releases, issues answered, repository not archived                                                       | No release for years, `// Deprecated:` module comment, retracted versions            |
| Version         | `v1+` with semantic import versioning; latest major is the one you import                                              | `v0` with frequent breaking changes; importing `v1` when `/v2`+ is current           |
| Licence         | Permissive and compatible with the project (MIT, BSD, Apache-2.0); read the licence of every subdirectory you import   | Missing licence, copyleft in a proprietary product, mixed licences in one repository |
| Adoption        | "Imported by" count on pkg.go.dev. High counts mean more testing in the field and stronger pressure to stay compatible | A handful of importers for a module on a critical path                               |
| Vulnerabilities | No open entries in the Go vulnerability database for the version you pin                                               | Known vulnerability with no fixed release                                            |
| Footprint       | Short `require` list in its `go.mod`; no cgo unless needed                                                             | Pulls in a web framework, a cloud SDK or dozens of transitive modules                |
| Go version      | Its `go` directive is not newer than the project's                                                                     | Forces a toolchain bump                                                              |
| API fit         | Uses `context.Context`, returns `error`, no global state, no `init` side effects                                       | Package-level singletons, panics for ordinary failures                               |

After adding: run `go mod tidy`, review the `go.sum` diff for unexpected modules, and run `govulncheck ./...`.

## The standard library already does this

Minimum toolchain for this skill is Go 1.25; gates above that are marked.

| Need                            | Package                                       | Since | Notes                                                                                                                                                                                   |
| ------------------------------- | --------------------------------------------- | ----- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| HTTP server and routing         | `net/http`                                    | 1.22  | `ServeMux` patterns take a method and wildcards: `mux.HandleFunc("GET /users/{id}", h)`, `r.PathValue("id")`. Covers most router libraries                                              |
| HTTP client                     | `net/http`                                    |       | Set `Client.Timeout`; pass `ctx` with `http.NewRequestWithContext`                                                                                                                      |
| HTTP tests                      | `net/http/httptest`                           |       | `NewServer`, `NewRecorder`                                                                                                                                                              |
| Structured logging              | `log/slog`                                    | 1.21  | Replaces zap, zerolog, logrus for most services                                                                                                                                         |
| Slice helpers                   | `slices`                                      | 1.21  | `Contains`, `Index`, `Sort`, `SortFunc`, `BinarySearch`, `Compact`, `Clone`, `Insert`, `Delete`, `Reverse`, `Max`, `Min`; iterator forms `Collect`, `Values`, `Sorted`, `Chunk` in 1.23 |
| Map helpers                     | `maps`                                        | 1.21  | `Clone`, `Copy`, `DeleteFunc`, `Equal`; `Keys`, `Values`, `All`, `Collect`, `Insert` return or take iterators in 1.23                                                                   |
| Ordering                        | `cmp`                                         | 1.21  | `Compare`, `Or`, `Ordered`                                                                                                                                                              |
| `min`, `max`, `clear`           | builtins                                      | 1.21  |                                                                                                                                                                                         |
| Lazy sequences                  | `iter`                                        | 1.23  | `iter.Seq`, `iter.Seq2`, range-over-func                                                                                                                                                |
| Error wrapping and joining      | `errors`, `fmt`                               | 1.20  | `errors.Join`, `%w`, `errors.Is`, `errors.As`. Replaces `pkg/errors` and multi-error libraries                                                                                          |
| Random numbers                  | `math/rand/v2`                                | 1.22  | Auto-seeded, ChaCha8 and PCG sources. Security-sensitive values use `crypto/rand`                                                                                                       |
| UUIDs                           | `uuid`                                        | 1.27  | `New`, `NewV4`, `NewV7`, `Parse`, `MustParse`. Below Go 1.27, or for v3/v5 namespaced UUIDs, use `github.com/google/uuid`                                                               |
| JSON                            | `encoding/json`                               |       | `omitzero` struct tag in 1.24                                                                                                                                                           |
| JSON, stricter and faster       | `encoding/json/v2`                            | 1.27  | Experimental behind `GOEXPERIMENT=jsonv2` in 1.25. Rejects duplicate object names and invalid UTF-8 by default                                                                          |
| Interning                       | `unique`                                      | 1.23  | `unique.Make` canonicalises comparable values                                                                                                                                           |
| Weak references                 | `weak`                                        | 1.24  | For caches and observers that must not keep values alive                                                                                                                                |
| Struct layout markers           | `structs`                                     | 1.23  | `structs.HostLayout`                                                                                                                                                                    |
| Flags and simple CLIs           | `flag`                                        |       | Enough for a single command; `flag.NewFlagSet` per subcommand for a few                                                                                                                 |
| Embedded files                  | `embed`                                       |       | `//go:embed`                                                                                                                                                                            |
| SQL access                      | `database/sql`                                |       | Needs a driver module; see the next table                                                                                                                                               |
| Templates                       | `text/template`, `html/template`              |       |                                                                                                                                                                                         |
| Run once, cached result         | `sync`                                        | 1.21  | `sync.OnceFunc`, `sync.OnceValue`, `sync.OnceValues`                                                                                                                                    |
| Goroutine groups                | `sync`                                        | 1.25  | `WaitGroup.Go`. Use `errgroup` when errors or cancellation matter                                                                                                                       |
| Deterministic concurrency tests | `testing/synctest`                            | 1.25  | Fake clock and bubble; replaces sleep-based tests and clock-mocking libraries                                                                                                           |
| Assertions and mocks            | `testing`                                     |       | Table-driven tests with `t.Errorf`; hand-written fakes behind small consumer-side interfaces                                                                                            |
| Traversal-safe file access      | `os`                                          | 1.24  | `os.Root`, `os.OpenRoot`                                                                                                                                                                |
| Key derivation, SHA-3           | `crypto/pbkdf2`, `crypto/hkdf`, `crypto/sha3` | 1.24  | `bcrypt` and `argon2` remain in `golang.org/x/crypto`                                                                                                                                   |

## Official extensions (golang.org/x)

| Module                   | Use for                                                                                                                               |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------------------- |
| `golang.org/x/sync`      | `errgroup` (bounded fan-out with first-error cancellation), `singleflight` (duplicate-call suppression), `semaphore` (weighted limit) |
| `golang.org/x/time/rate` | Token-bucket rate limiter                                                                                                             |
| `golang.org/x/crypto`    | `bcrypt`, `argon2`, `scrypt`, `ssh`, `acme/autocert`                                                                                  |
| `golang.org/x/oauth2`    | OAuth 2.0 client flows                                                                                                                |
| `golang.org/x/net`       | `http2` tuning, `websocket` (legacy), `proxy`, `netutil`, `ipv4`/`ipv6`                                                               |
| `golang.org/x/text`      | Encodings, `cases`, `language` tags, collation, normalisation                                                                         |
| `golang.org/x/sys/cpu`   | CPU feature detection. Only when dispatching between measured implementations                                                         |
| `golang.org/x/tools`     | `gopls`, `goimports`, `stringer`, analysis framework                                                                                  |
| `golang.org/x/vuln`      | `govulncheck`                                                                                                                         |
| `golang.org/x/perf`      | `benchstat`                                                                                                                           |

## When the standard library is not enough

Each row names the stdlib default first, then the module to reach for and the condition that justifies it. If the project already uses one of the alternatives, stay with it.

| Category                 | Stdlib default                                               | Reach for                                                                                | When                                                                                                                                                            |
| ------------------------ | ------------------------------------------------------------ | ---------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| HTTP router              | `net/http` `ServeMux`                                        | `github.com/go-chi/chi`                                                                  | Route groups, per-group middleware, regexp parameters. Chi keeps `net/http` handler signatures                                                                  |
| HTTP framework           | `net/http`                                                   | `github.com/gin-gonic/gin`, `github.com/labstack/echo`                                   | Only when the project is already built on one. `github.com/gofiber/fiber` is built on fasthttp, not `net/http`: handlers and middleware are not interchangeable |
| HTTP client              | `net/http`                                                   | `github.com/go-resty/resty`, `github.com/imroc/req`                                      | Project already uses it. Otherwise a small wrapper around `http.Client`                                                                                         |
| PostgreSQL               | `database/sql`                                               | `github.com/jackc/pgx`                                                                   | Default PostgreSQL driver, native interface or through `database/sql`. `github.com/lib/pq` only in existing code                                                |
| MySQL                    | `database/sql`                                               | `github.com/go-sql-driver/mysql`                                                         |                                                                                                                                                                 |
| Redis, MongoDB           | none                                                         | `github.com/redis/go-redis`, `go.mongodb.org/mongo-driver`                               | Official clients                                                                                                                                                |
| SQL to Go                | `database/sql` by hand                                       | `github.com/sqlc-dev/sqlc`                                                               | Many queries; generates typed code from SQL, no runtime reflection                                                                                              |
| Scan helpers             | `database/sql`                                               | `github.com/jmoiron/sqlx`                                                                | Struct scanning and named parameters without an ORM                                                                                                             |
| ORM                      | `database/sql`                                               | `gorm.io/gorm`, `entgo.io/ent`                                                           | The user asks for an ORM or the project has one. Ent is code-generated and typed; GORM is reflection-based                                                      |
| Schema migration         | none                                                         | `github.com/pressly/goose`, `github.com/golang-migrate/migrate`                          | Any service that owns a schema                                                                                                                                  |
| Test assertions          | `testing`                                                    | `github.com/stretchr/testify`                                                            | Project already uses it                                                                                                                                         |
| Deep comparison          | `reflect.DeepEqual`                                          | `github.com/google/go-cmp`                                                               | Readable diffs, options for unexported fields and ordering                                                                                                      |
| Mocks                    | hand-written fakes                                           | `go.uber.org/mock`                                                                       | Large interfaces you do not own, call-order expectations                                                                                                        |
| SQL mocking              | fake behind an interface                                     | `github.com/DATA-DOG/go-sqlmock`                                                         | Unit tests of code bound to `*sql.DB`                                                                                                                           |
| Integration tests        | none                                                         | `github.com/testcontainers/testcontainers-go`                                            | Real database or broker in a container                                                                                                                          |
| Goroutine leak check     | none                                                         | `go.uber.org/goleak`                                                                     | Packages that start goroutines                                                                                                                                  |
| CLI                      | `flag`                                                       | `github.com/alecthomas/kong`                                                             | Preferred for new Go application parsers. Follow the existing command tree in Cobra or urfave/cli applications                                                  |
| Configuration            | `flag`, `os.LookupEnv`, `encoding/json`                      | `github.com/knadh/koanf/v2`, `github.com/caarlos0/env`                                   | Prefer Koanf v2 for multiple sources or formats. Use `env` for environment-only struct decoding. Follow Viper conventions in existing projects                  |
| Logging                  | `log/slog`                                                   | `go.uber.org/zap`, `github.com/rs/zerolog`                                               | Allocation-free logging on a measured hot path, or project already uses it. `github.com/sirupsen/logrus` is in maintenance mode: existing code only             |
| Validation               | explicit `Validate() error` methods                          | `github.com/go-playground/validator`                                                     | Many request structs with tag-driven rules. `github.com/go-ozzo/ozzo-validation` for rules in code                                                              |
| JWT                      | none                                                         | `github.com/golang-jwt/jwt`                                                              | Always pin the accepted signing methods                                                                                                                         |
| Authorisation            | explicit checks                                              | `github.com/casbin/casbin`                                                               | Policy-driven ACL, RBAC or ABAC that changes at run time                                                                                                        |
| In-memory cache          | `map` with `sync.RWMutex`; `sync.Map` for append-mostly keys | `github.com/samber/hot`, `github.com/dgraph-io/ristretto`, `github.com/allegro/bigcache` | Bounded size with eviction and TTL. BigCache for very large byte-slice caches with low GC cost                                                                  |
| Rate limiting            | none                                                         | `golang.org/x/time/rate`; `github.com/ulule/limiter`                                     | `rate` in process. `limiter` for HTTP middleware with shared stores                                                                                             |
| Retry                    | a loop with backoff, jitter and `ctx`                        | `github.com/avast/retry-go`                                                              | Project already uses it                                                                                                                                         |
| Kafka                    | none                                                         | `github.com/twmb/franz-go`                                                               |                                                                                                                                                                 |
| RabbitMQ                 | none                                                         | `github.com/rabbitmq/amqp091-go`                                                         | Official client                                                                                                                                                 |
| NATS                     | none                                                         | `github.com/nats-io/nats.go`                                                             | Official client                                                                                                                                                 |
| Event-driven messaging   | channels                                                     | `github.com/ThreeDotsLabs/watermill`                                                     | Broker-agnostic publish and subscribe, CQRS                                                                                                                     |
| Durable workflows        | none                                                         | `go.temporal.io/sdk`, `github.com/dbos-inc/dbos-transact-golang`                         | Long-running processes that must survive restarts                                                                                                               |
| WebSocket                | none                                                         | `github.com/gorilla/websocket`                                                           |                                                                                                                                                                 |
| gRPC                     | none                                                         | `google.golang.org/grpc`                                                                 |                                                                                                                                                                 |
| GraphQL server           | none                                                         | `github.com/99designs/gqlgen`                                                            | Schema-first, generated and typed. `github.com/graphql-go/graphql` only in existing code                                                                        |
| OpenAPI from code        | none                                                         | `github.com/swaggo/swag`                                                                 | Generates a spec from handler comment annotations                                                                                                               |
| Metrics                  | `expvar`                                                     | `github.com/prometheus/client_golang`                                                    | Prometheus scraping                                                                                                                                             |
| Tracing                  | none                                                         | `go.opentelemetry.io/otel`                                                               | Distributed traces, vendor-neutral metrics and logs                                                                                                             |
| File watching            | polling                                                      | `github.com/fsnotify/fsnotify`                                                           |                                                                                                                                                                 |
| Errors with stack traces | `errors`, `fmt.Errorf`                                       | `github.com/samber/oops`                                                                 | Project already uses it. `github.com/pkg/errors` is legacy: do not add it                                                                                       |
| Dependency injection     | constructors called from `main`                              | `github.com/google/wire`, `go.uber.org/fx`, `go.uber.org/dig`, `github.com/samber/do`    | Project already uses one, or the wiring graph is too large to maintain by hand                                                                                  |
| Collection helpers       | `slices`, `maps`, a loop                                     | `github.com/samber/lo`                                                                   | Project already uses it                                                                                                                                         |
| Option, Result types     | `(T, bool)`, `(T, error)`, pointers                          | `github.com/samber/mo`                                                                   | Project already uses it                                                                                                                                         |
| Reactive streams         | channels, `iter.Seq`                                         | `github.com/samber/ro`                                                                   | Project already uses it                                                                                                                                         |
| Data structures          | slices, maps, `container/heap`, `container/list`             | `github.com/emirpasic/gods`                                                              | Trees, ordered maps, sets with set algebra                                                                                                                      |
| Probabilistic sets       | none                                                         | `github.com/bits-and-blooms/bloom`                                                       | Membership tests at large scale                                                                                                                                 |
| Spreadsheets             | `encoding/csv`                                               | `github.com/qax-os/excelize`                                                             | Reading or writing XLSX                                                                                                                                         |

## Choosing between overlapping libraries

| Cluster           | Boundary                                                                                                                                                                                                                                                                   |
| ----------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `lo`, `ro`, `mo`  | `lo`: transforms over finite slices and maps, synchronous and eager. `ro`: operators over streams of events that arrive over time. `mo`: container types (`Option`, `Result`, `Either`). They rarely compete in one task                                                   |
| DI libraries      | Manual constructors: the default. `wire`: compile-time code generation, no reflection. `dig`: run-time reflection container. `fx`: application framework on top of `dig` with lifecycle hooks. `do`: generic, type-safe run-time container with health checks and shutdown |
| CLI               | `flag` for simple scripts. Kong parses application commands. Koanf v2 merges configuration sources, including explicit CLI overrides                                                                                                                                       |
| Errors            | stdlib `errors`: wrapping, sentinels, typed errors. `oops`: structured context, codes and stack traces attached to errors                                                                                                                                                  |
| Testing           | `testing`: strategy, table-driven tests, fuzzing, benchmarks. `testify`: assertion and mock helpers on top; it does not replace `testing`                                                                                                                                  |
| Cache             | `hot`: eviction policy choice, TTL, loaders. `ristretto`: cost-based admission, high concurrency. `bigcache`: bytes only, minimal GC pressure                                                                                                                              |
| Looking things up | pkg.go.dev and the module proxy describe the *published* ecosystem, including modules not yet in `go.mod`. `gopls` and `go doc` describe the *locally resolved* build, including `replace`d forks. `govulncheck` reports only vulnerabilities your code can actually reach |

## Developer tools

Pin tool versions in `go.mod` with the `tool` directive (Go 1.24+): `go get -tool golang.org/x/vuln/cmd/govulncheck@latest`, then `go tool govulncheck ./...`. This replaces the `tools.go` blank-import pattern.

| Tool                              | Module                               | Use                                                                                                         |
| --------------------------------- | ------------------------------------ | ----------------------------------------------------------------------------------------------------------- |
| `gofumpt`                         | `mvdan.cc/gofumpt`                   | Formatting (run through `scripts/fmt`)                                                                      |
| `goimports`                       | `golang.org/x/tools/cmd/goimports`   | Import grouping and pruning                                                                                 |
| `golangci-lint`                   | `github.com/golangci/golangci-lint`  | Linter runner (run through `scripts/check`). Install a pinned release binary, not with `go install` at HEAD |
| `gopls`                           | `golang.org/x/tools/gopls`           | Language server: navigation, rename, diagnostics                                                            |
| `govulncheck`                     | `golang.org/x/vuln/cmd/govulncheck`  | Reachability-based vulnerability scan                                                                       |
| `dlv`                             | `github.com/go-delve/delve/cmd/dlv`  | Debugger                                                                                                    |
| `benchstat`                       | `golang.org/x/perf/cmd/benchstat`    | Statistical comparison of benchmark runs                                                                    |
| `go test -cover`, `go tool cover` | toolchain                            | Coverage profile and HTML report                                                                            |
| `goleak`                          | `go.uber.org/goleak`                 | Goroutine leak detection in tests (a library, used from `TestMain`)                                         |
| `go-mod-outdated`                 | `github.com/psampaz/go-mod-outdated` | Table of outdated dependencies from `go list -u -m -json all`                                               |
| `goweight`                        | `github.com/jondot/goweight`         | Binary size contribution per package                                                                        |

## Looking up documentation and versions

Do not answer questions about a package's API, versions or licence from memory when a lookup is this cheap.

Local, for packages in the stdlib or in the build list of the current module:

```bash
go doc net/http                      # package overview and exported symbols
go doc net/http.Client.Do            # one symbol: signature and comment
go doc -all github.com/jackc/pgx/v5  # everything
go doc -src slices.SortFunc          # source of one symbol
go list -m all                       # resolved build list
go list -m -u all                    # same, with available upgrades
go mod why -m github.com/some/module # why a module is in the build
go mod graph                         # module requirement graph
```

`go doc` cannot see a module that is not required yet. For a candidate, query the published ecosystem:

```bash
go list -m -versions github.com/samber/lo      # all tagged versions
go list -m -json github.com/samber/lo@latest   # latest version, time, deprecation
go list -m -retracted -versions github.com/x/y # include retracted versions
```

Module proxy (plain HTTPS, no authentication). In the module path, write each uppercase letter as `!` plus its lowercase form (`github.com/!data-!d!o!g/go-sqlmock`):

| URL                                                   | Returns                                              |
| ----------------------------------------------------- | ---------------------------------------------------- |
| `https://proxy.golang.org/<module>/@v/list`           | Known versions, one per line                         |
| `https://proxy.golang.org/<module>/@latest`           | JSON: latest version and commit time                 |
| `https://proxy.golang.org/<module>/@v/<version>.info` | JSON: version and time                               |
| `https://proxy.golang.org/<module>/@v/<version>.mod`  | Its `go.mod`: `go` directive and direct requirements |
| `https://proxy.golang.org/<module>/@v/<version>.zip`  | Source archive                                       |

pkg.go.dev pages:

| URL                                               | Shows                                                                             |
| ------------------------------------------------- | --------------------------------------------------------------------------------- |
| `https://pkg.go.dev/<import-path>`                | Rendered documentation and examples, licence, latest version, "Imported by" count |
| `https://pkg.go.dev/<import-path>@<version>`      | Documentation for one version                                                     |
| `https://pkg.go.dev/<import-path>?tab=versions`   | Version history, including other major versions                                   |
| `https://pkg.go.dev/<import-path>?tab=importedby` | Importers                                                                         |
| `https://pkg.go.dev/<import-path>?tab=licenses`   | Licence text                                                                      |
| `https://pkg.go.dev/search?q=<terms>`             | Package search                                                                    |
| `https://pkg.go.dev/vuln/`                        | Go vulnerability database (data at `https://vuln.go.dev`)                         |

Vulnerabilities:

- `govulncheck ./...` checks the current module and reports only vulnerable symbols that are reachable from your code. It is the tool of record for CI.
- For a module not yet added, search the vulnerability database for the module path. A listed vulnerability is not proof your code would reach it, and a clean result is not a substitute for `govulncheck` after adding it.

Major versions: `v2+` lives at a different module path (`github.com/x/y/v2`). `go list -m -versions github.com/x/y` lists only `v0` and `v1`; check the pkg.go.dev versions tab for higher majors before pinning.

If the `godig` CLI (`github.com/samber/godig`) is already installed, it wraps the same pkg.go.dev and vulnerability data: `godig overview <path>` (metadata, versions, licences, vulnerabilities in one call), `godig versions`, `godig symbols`, `godig symbol doc <path> <symbol>`, `godig imported-by`, `godig vulns`, each with `-o md`. Do not install it only for a lookup.

## Related

`references/dependency-management.md`, `references/security.md`, `references/gopls.md`, `references/modernize.md`, `references/testing.md`, `references/cli.md`, `references/kong.md`, `references/koanf.md`, `references/cobra.md`, `references/viper.md`, `references/dependency-injection.md`, `references/samber-lo.md`, `references/samber-mo.md`, `references/samber-ro.md`, `references/samber-hot.md`, `references/samber-oops.md`

## Sources

- Go standard library: <https://pkg.go.dev/std>
- Module proxy protocol: <https://go.dev/ref/mod#goproxy-protocol>
- Go vulnerability database: <https://go.dev/doc/security/vuln/>
