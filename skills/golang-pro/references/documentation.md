# Documentation

How to write code comments, doc comments (godoc), testable examples, and the documents around the code: README, CONTRIBUTING, CHANGELOG, CLI help, configuration and API docs. Read it when adding or reviewing comments on Go code, or when creating or auditing a project's documentation.

## Contents

- [What each project needs](#what-each-project-needs)
- [Writing rules](#writing-rules)
- [Doc comments](#doc-comments)
- [What a doc comment must say](#what-a-doc-comment-must-say)
- [Godoc syntax](#godoc-syntax)
- [Package and file comments](#package-and-file-comments)
- [Deprecation and TODO](#deprecation-and-todo)
- [Comment hygiene and directives](#comment-hygiene-and-directives)
- [Testable examples](#testable-examples)
- [Previewing documentation](#previewing-documentation)
- [Library documentation](#library-documentation)
- [Application documentation](#application-documentation)
- [API documentation formats](#api-documentation-formats)
- [README](#readme)
- [CONTRIBUTING](#contributing)
- [CHANGELOG](#changelog)
- [Review checklist](#review-checklist)
- [Related](#related)
- [Sources](#sources)

## What each project needs

Decide the project type first. A library has no `main` package and is imported by others; its documentation surface is godoc. An application has `package main` (usually under `cmd/`) and ships a binary or image; its surface is the README, `--help` and configuration docs.

| Item                                          | Library                               | Application                |
| --------------------------------------------- | ------------------------------------- | -------------------------- |
| Doc comment on every exported identifier      | required                              | required                   |
| Package comment                               | required                              | required                   |
| README with install and a working example     | required                              | required                   |
| LICENSE file                                  | required                              | required                   |
| CHANGELOG or release notes                    | recommended                           | recommended                |
| CONTRIBUTING                                  | recommended                           | recommended                |
| `ExampleXxx` functions                        | recommended for the main entry points | no                         |
| `--help` text, configuration reference        | no                                    | required                   |
| API description (OpenAPI, protobuf, AsyncAPI) | no                                    | when it exposes an API     |
| Documentation site, `llms.txt`                | large public projects only            | large public projects only |

A private library still needs the first three rows in full. It skips the public artifacts: pkg.go.dev, a documentation site, registry listings.

## Writing rules

- Explain *why*, not *what*. The code shows what happens. The comment says why it exists, when to use it, what constraints apply and what can go wrong.
- Do not restate the code and do not document the obvious.
- Write the shortest version that carries the facts. Never drop a warning, a condition or a required action to make a sentence shorter.
- Keep modality exact when editing: `must`, `should` and `may` are different obligations.
- State only what the code does. No invented rationale (`designed to improve scalability`), no promises (`supports future extensibility`), no marketing words (`seamlessly`, `powerful`, `robust`, `enterprise-grade`), no filler (`it is worth noting that`, `as mentioned above`).

| Remove on sight                                               | Replace with                                       |
| ------------------------------------------------------------- | -------------------------------------------------- |
| `// GetUser gets a user.` (the name, restated)                | when to use it, its constraints, its failure modes |
| `// Returns a string and an error.` (the signature, restated) | which error, and under what condition              |
| A comment that narrates the next line                         | nothing, or the reason the line is needed          |
| A comment that contradicts the code                           | fix whichever is wrong in the same change          |

## Doc comments

- Every exported identifier gets a doc comment: functions, methods, types, interfaces, constants and variables. `revive` (`exported`) reports the gaps.
- The comment is a full sentence that begins with the identifier's name and ends with a period (`godot`): `// Compile parses a regular expression and returns, if successful, a Regexp object that can be used to match against text.`
- A type comment may start with an article: `// A Reader reads records from a CSV-encoded file.`
- The first sentence stands alone. It is what package indexes and search results show.
- Functions take a verb phrase after the name. Describe behaviour in prose; mention a parameter or result by name only when its meaning, valid range or unit is not obvious from the signature. Do not add `Parameters:` and `Returns:` sections that list what the signature already says.
- The comment sits directly above the declaration with no blank line between them. A blank line detaches it.
- Document unexported code when the logic is not obvious (an algorithm, an invariant, a workaround). A trivial getter needs one line. Test functions need none.
- A grouped `const` or `var` block may carry one comment for the group, with a short end-of-line comment per entry when the names are not self-explanatory.

```go
// Parse parses a duration string such as "300ms", "1.5h" or "2h45m".
// Valid units are "ns", "us", "ms", "s", "m" and "h"; days and longer
// units are not supported.
//
// It returns [ErrInvalidDuration] if s is empty or malformed, and
// [ErrOverflow] if the value does not fit in a [time.Duration].
func Parse(s string) (time.Duration, error) {
```

## What a doc comment must say

Document the non-obvious. The reader assumes the defaults in the second column, so say something only when the code departs from them.

| Topic                     | Default the reader assumes                                                    | Document when                                                                                                    |
| ------------------------- | ----------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| Concurrency               | read-only operations are safe for concurrent use; mutating operations are not | the type or function behaves otherwise, or the behaviour is unusual                                              |
| Cleanup                   | nothing to release                                                            | the caller must call `Close`, `Stop` or `Cancel`, and what leaks if it does not                                  |
| Context                   | cancellation stops the work and returns `ctx.Err()`                           | the function ignores cancellation, needs a deadline, or reads values from the context                            |
| Errors                    | an opaque `error`                                                             | callers are meant to test for a sentinel (`errors.Is`) or an error type (`errors.As`); name each one             |
| Error types               | none                                                                          | say whether the error is returned as a pointer or a value, because `errors.As` must be given the matching target |
| Panics                    | none                                                                          | any input or state that panics                                                                                   |
| Zero value, nil arguments | not specified                                                                 | the zero value is usable, or nil is accepted and what it means                                                   |
| Idempotence, ordering     | not specified                                                                 | calling twice is safe, or calls must happen in a set order                                                       |

- An interface comment states the contract every implementation must meet: semantics, edge cases, expected errors, concurrency safety. Each method gets its own comment.
- Document package-wide conventions once in the package comment (for example "all functions return errors that wrap `ErrInvalid` for bad input"), not on every function.

```go
// Store is a persistent key-value backend.
// Implementations must be safe for concurrent use.
type Store interface {
	// Get returns the value stored under key.
	// It returns [ErrNotFound] if the key is absent or has expired.
	Get(ctx context.Context, key string) ([]byte, error)

	// Delete removes key. Deleting an absent key is not an error.
	Delete(ctx context.Context, key string) error
}
```

## Godoc syntax

| Want                        | Write                                                                                                                                                                                     |
| --------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| New paragraph               | a blank `//` line between paragraphs                                                                                                                                                      |
| Verbatim or code block      | an indented block with a blank `//` line before and after. Two spaces are enough for godoc to treat it as preformatted; gofmt and gofumpt rewrite the indent to one tab, so write the tab |
| Heading (Go 1.19+)          | `// # Heading` on its own line, blank `//` lines around it                                                                                                                                |
| Link to a symbol (Go 1.19+) | `[Name]`, `[Type.Method]`, `[pkg.Name]`, `[*pkg.Type]`                                                                                                                                    |
| Link to a URL (Go 1.19+)    | `[text]` in the prose, and `// [text]: https://example.com` on its own line at the end of the comment                                                                                     |
| List (Go 1.19+)             | indented lines that start with `-` or `1.`; lists do not nest                                                                                                                             |
| Deprecation                 | a paragraph that starts with `Deprecated:`                                                                                                                                                |

- Do not use Markdown emphasis, backticks or tables in doc comments. Godoc renders them literally.
- A short inline code example is an indented block under a lead-in sentence. Use one when a call sequence is not obvious; move anything longer into an `ExampleXxx` function, which is compiled and tested.

```go
// Transform applies fn to each element of s and returns the results
// in a new slice. For example:
//
//	upper := Transform(names, strings.ToUpper)
func Transform[T, U any](s []T, fn func(T) U) []U {
```

## Package and file comments

- Every package gets a package comment, placed immediately before the `package` clause (`revive` `package-comments`). It starts `// Package name ...`. For `package main` it describes the program and starts with the program's name.
- Exactly one file carries it. Put it in the main source file for a small package. Use a `doc.go` that contains only the comment and the clause when the package has three or more files or the comment runs past about ten lines.
- A long package comment uses `# Heading` sections for overview, concepts, concurrency rules and package-wide error conventions.
- A comment that describes one file (an algorithm, a state machine, a protocol) goes *after* the imports, followed by a blank line, so that godoc attaches it to nothing. Above the `package` clause it would become package documentation.

| File content                                                   | File-level comment                                          |
| -------------------------------------------------------------- | ----------------------------------------------------------- |
| An algorithm, scheduler, parser or tree traversal              | yes: the approach and the design choices                    |
| A state machine or wire protocol                               | yes: states, transitions, a small ASCII diagram if it helps |
| 200 or more lines of related, non-trivial logic                | yes                                                         |
| CRUD handlers, plain data types, a file whose name says it all | no                                                          |

## Deprecation and TODO

- Deprecate with a separate paragraph that starts `Deprecated:` and names the replacement. Godoc and pkg.go.dev mark the symbol as deprecated, and `staticcheck` (SA1019) reports its uses.

```go
// SetTimeout sets the request timeout.
//
// Deprecated: Use [WithTimeout] when constructing the client.
func (c *Client) SetTimeout(d time.Duration) {
```

- Do not delete a deprecated exported symbol outside a major version.
- `TODO` comments reference a tracking issue when one exists: `// TODO(#123): drop after the v2 migration.` Without an issue, `// TODO(username): ...`.

## Comment hygiene and directives

- Non-directive comments start with a space: `// Foo`, never `//Foo`. gofumpt enforces this.
- Directives have no space and must be valid: `//go:build`, `//go:generate`, `//go:embed`. `go vet` checks them with its `directive` and `buildtag` analyzers; `gocheckcompilerdirectives` (opt-in, not in the curated config) checks the `//go:` spelling.
- A directive above a declaration is not part of its doc comment and is not rendered. It goes at the end of the doc comment, after a blank `//` line; gofmt moves it there.
- `//nolint` names the specific linter and gives a reason: `//nolint:errcheck // best-effort cleanup, error is not actionable`. A blanket `//nolint` is banned. `nolintlint` reports unused and malformed directives and ones missing the linter name or the reason.
- Delete commented-out code. Version control keeps it.
- `misspell` and `dupword` run on comments; fix what they report and do not suppress it.

## Testable examples

- A runnable example is an `ExampleXxx` function in a `_test.go` file, in the black-box `<pkg>_test` package, usually `example_test.go`. Godoc shows it next to the symbol and `go test` compiles it.
- `go test` *runs* an example and compares its standard output only when the body ends with an `// Output:` comment. Without that comment the example is compiled but never run. Use `// Unordered output:` when line order is not deterministic (map iteration, goroutines). `testableexamples` (opt-in, not in the curated config) reports examples that lack an output comment.
- The name decides where godoc attaches the example.

| Name                     | Attached to                                                             |
| ------------------------ | ----------------------------------------------------------------------- |
| `Example`                | the package                                                             |
| `ExampleParse`           | function `Parse`                                                        |
| `ExampleClient`          | type `Client`                                                           |
| `ExampleClient_Do`       | method `Client.Do`                                                      |
| `ExampleParse_withUnits` | a second example for `Parse`; the suffix starts with a lowercase letter |

```go
func ExampleParse() {
	d, err := duration.Parse("1h30m")
	if err != nil {
		log.Fatal(err)
	}
	fmt.Println(d)
	// Output: 1h30m0s
}
```

- Keep examples deterministic: no wall-clock time, no network, no random values, no map-order dependence in ordered output.
- Show the common case first, then one example per distinct way of using the API. Do not write an example for every function.

## Previewing documentation

```bash
go doc ./internal/auth              # package summary
go doc -all ./internal/auth         # everything, as godoc renders it
go doc -u ./internal/auth parse     # an unexported symbol
go doc -http ./internal/auth        # Go 1.25+: serve rendered docs and open a browser
```

pkg.go.dev renders the doc comments of public modules and is their primary documentation surface. It does not index private modules: use `go doc` locally.

## Library documentation

- Godoc is the primary documentation. The README is the front page and should not duplicate the API reference.
- Give the main entry points an `ExampleXxx`. Prefer it to a long inline example in a doc comment, because it cannot go stale.
- Show how the pieces compose in the package comment: the constructor, the typical call sequence, cleanup.
- A documentation site is worth it only for a large library or framework. Organize it by reader need: getting started, tutorials, how-to guides, reference (generated from godoc), explanation of internals.
- `llms.txt` at the repository root is optional, for public libraries that want a compact overview for AI agents: project name, a one-line description, quick start, key concepts, the core functions and types with one line each, error values, links.

## Application documentation

- `--help` is the primary documentation of a CLI. Every command has a one-line summary, a longer description, its flags with defaults, the environment variables it reads, and two or three runnable examples that start with the most common invocation.
- Document configuration in the README or `docs/configuration.md`. State the precedence order explicitly (the usual one: defaults, then configuration file, then environment variables, then flags, later sources winning), then list every setting.

```markdown
| Variable           | Description                        | Default | Required |
| ------------------ | ---------------------------------- | ------- | -------- |
| `MYTOOL_DB_URL`    | Database connection string         | none    | yes      |
| `MYTOOL_LOG_LEVEL` | `debug`, `info`, `warn` or `error` | `info`  | no       |
```

- Include an annotated sample configuration file when one is supported.
- Record significant architecture decisions as short numbered files under `docs/architecture/` (`0001-use-postgres-as-primary-store.md`), each with three sections: Context, Decision, Consequences (positive and negative).
- Document installation for each way the project is actually shipped (release binary, `go install module/cmd/name@latest`, container image, package manager). Do not list a method that is not published.

## API documentation formats

Keep the machine-readable description as the source of truth and generate from it or from the code. Do not maintain a hand-written copy.

| API style                                   | Format               | Source of truth                                                                                              |
| ------------------------------------------- | -------------------- | ------------------------------------------------------------------------------------------------------------ |
| REST or HTTP                                | OpenAPI 3.x          | annotations on handlers, or a spec-first file                                                                |
| gRPC                                        | Protobuf             | the `.proto` files; comment every service, RPC, message and field, including the status codes an RPC returns |
| gRPC with a REST gateway                    | Protobuf and OpenAPI | the `.proto` files; the gateway generator emits the OpenAPI                                                  |
| Messages and events (Kafka, NATS, RabbitMQ) | AsyncAPI             | a hand-written or generated spec                                                                             |
| GraphQL                                     | SDL schema           | the schema, with descriptions on types and fields                                                            |

## README

- A LICENSE file exists in every project.
- Section order:
  1. Title: the project name as the only `#` heading.
  2. Summary: one or two sentences on what it does and who it is for.
  3. Demo: a minimal code snippet for a library; terminal output, a GIF or a screenshot for a tool.
  4. Getting started: installation and the smallest working example.
  5. Features or specification: the long section, organized by feature area, with code.
  6. Contributing: a link to CONTRIBUTING, or the build and test commands inline when they are short.
  7. License: its name and a link to the file.
- Badges are optional and go under the title. Keep only those that report a live fact (CI status, Go Reference, release); skip decorative ones.
- Every command and code sample in the README must work when copied. Run them before you commit.
- Libraries install with `go get module/path`; tools with `go install module/path/cmd/name@latest`.

## CONTRIBUTING

- Goal: a new contributor can clone, build, change something and run the tests in under ten minutes. If that is not true, fix the tooling before lengthening the document.
- Contents: prerequisites (Go version, external tools), the exact build, test and lint commands, how to run integration tests, the pull-request process, how to report an issue (Go version, OS and architecture, steps to reproduce, expected and actual behaviour).

| Setup problem                        | Fix                                                                        |
| ------------------------------------ | -------------------------------------------------------------------------- |
| Several manual build steps           | a `Makefile` or task file with `build`, `test`, `lint` and a `help` target |
| Needs external services              | a compose file for local development                                       |
| Environments differ between machines | a dev container definition                                                 |
| Slow test suite                      | separate fast unit tests from integration tests with a build tag           |

## CHANGELOG

- Use the Keep a Changelog format, with Semantic Versioning. Newest version first, an `Unreleased` section on top, ISO dates.
- Update it in the same change that alters behaviour, not at release time.
- Categories, in this order: `Added`, `Changed`, `Deprecated`, `Removed`, `Fixed`, `Security`. Omit the empty ones.
- Each entry says what changed for the user. An internal refactor with no visible effect belongs in the commit history. A fixed edge case is described as that edge case, never as a general "reliability improvement".
- Mark breaking changes clearly and say how to migrate.
- For a small project, generated release notes on the hosting platform can replace the file. Pick one and keep it complete.

```markdown
## [1.2.0] - YYYY-MM-DD

### Added

- `WithTimeout` option for client configuration.

### Deprecated

- `Client.SetTimeout`: use the `WithTimeout` option.

### Fixed

- Race in the connection pool when `Close` ran during a dial.

[1.2.0]: https://example.com/owner/repo/compare/v1.1.0...v1.2.0
```

## Review checklist

- [ ] Every exported identifier has a doc comment that starts with its name and ends with a period.
- [ ] Every package has exactly one package comment, immediately before the `package` clause.
- [ ] No comment only restates the name or the signature.
- [ ] Sentinel errors and error types that callers should test for are named in the doc comment.
- [ ] Unusual concurrency behaviour, cleanup obligations, context demands and panics are documented.
- [ ] Interfaces state the contract implementations must meet.
- [ ] Deprecated symbols use a `Deprecated:` paragraph that names the replacement.
- [ ] Every `//nolint` names a linter and gives a reason; directives are spelled without a space.
- [ ] Examples that should run end with `// Output:`.
- [ ] README commands and samples work as written; LICENSE exists.
- [ ] The CHANGELOG has an entry for each user-visible change.
- [ ] CLI help, flags and environment variables match the code.

## Related

- `references/naming.md`: names of identifiers and of `Example` and `Test` functions.
- `references/code-style.md`: file organization and code clarity.
- `references/errors.md`: the error contract that doc comments describe.
- `references/testing.md`: tests other than examples.
- `references/cli.md`: command structure and help output.
- `references/openapi-swagger.md`, `references/grpc.md`, `references/graphql.md`: API description formats in detail.
- `references/project-layout.md`: where documentation files live.
- `references/ci.md`: release automation and changelog generation.

## Sources

- Go doc comments: <https://go.dev/doc/comment>
- Testable examples: <https://go.dev/blog/examples>
- Google Go Style Guide, documentation: <https://google.github.io/styleguide/go/decisions#documentation>
- Keep a Changelog: <https://keepachangelog.com/>
