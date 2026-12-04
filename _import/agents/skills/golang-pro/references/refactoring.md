# Refactoring

How to restructure existing Go code without changing its behavior: the working loop, the test safety net, which tool performs which transform, how to move code across packages, and how to stage a large refactor. Read it before renaming at scale, extracting or moving code, breaking an import cycle, or planning a multi-step refactor.

## Contents

- [When not to refactor](#when-not-to-refactor)
- [Core loop and hard rules](#core-loop-and-hard-rules)
- [Risk tiers](#risk-tiers)
- [Safety net](#safety-net)
- [gopls transforms](#gopls-transforms)
- [Bulk rewrite tools](#bulk-rewrite-tools)
- [Smell to refactoring](#smell-to-refactoring)
- [Catalog notes](#catalog-notes)
- [Breaking import cycles](#breaking-import-cycles)
- [Moving a type across packages](#moving-a-type-across-packages)
- [Changing exported API](#changing-exported-api)
- [Global state and generics](#global-state-and-generics)
- [Staging a multi-step refactor](#staging-a-multi-step-refactor)
- [Common mistakes](#common-mistakes)
- [Related](#related)

## When not to refactor

- The code works and no planned change will touch it. A refactor pays off only through an easier next change.
- There is no stated purpose (an upcoming feature, a bug class to close, a smell a review flagged). Ask for one.
- It is critical code with no tests: build the safety net first, and get the user's agreement before touching it.
- The user is working on something else: make the minimal change the task needs and report the refactoring opportunity instead of doing it.

## Core loop and hard rules

Loop: understand the blast radius, confirm the safety net, take one small tool-driven step, verify, commit. Repeat.

- A commit or PR is either structural (shape changes, behavior does not) or behavioral, never both. A rename and a bug fix in the same function are two commits.
- A move and an optimization of the same code are also two sequential changes: the move is proven by the build and tests, the optimization needs benchmarks and a correctness read.
- Prefer a tool-performed transform over hand edits. gopls Rename and Inline are behavior-preserving by construction and refuse when they cannot be; hand edits across many call sites miss cases.
- When gopls refuses a Rename or Inline, that is a real hazard (shadowing, a broken interface satisfaction, code that does not type-check). Investigate it; do not work around it by hand.
- When the same change recurs at many sites, write a rewrite rule rather than editing each site. Escalate `gofmt -r`, then `eg`, then `gopatch`, then a `go/analysis` fixer.
- After any rename, search for references the compiler cannot see: struct tags (`json`, `db`, `yaml`), `text/template` and `html/template` field references, reflection by name, SQL column lists, log and metric keys, documentation.
- Never use `sed` or `perl` for a structural Go change; they match inside strings and comments.
- Start each step from a clean committed state. If a step leaves the tests red, revert to the last green commit and retry rather than patching forward. Commit as soon as a step is green.
- Verify after every step with `go build ./... && go test ./...` and `scripts/check`. Add `-race` when the step touches concurrency, and a before/after benchmark when it touches a hot path; any statistically significant change there means the step was not behavior-preserving in the way that matters.
- Do not let lint findings accumulate during a refactor; fix them in the step that introduced them.
- Keep each change reviewable in one sitting (roughly 100 to 500 changed lines). A larger step is two steps.
- Get the user's explicit agreement before: a cross-package move or package split, any exported API change or deprecation, any deletion of exported code, a new major version, or refactoring code that has no tests.
- A step that changes logic rather than shape needs a correctness and security review, not just a green build.

## Risk tiers

| Risk   | Transforms                                                                                                                                                                           | Required before landing                    |
| ------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------ |
| Low    | gopls Rename, Extract Variable/Constant, Inline Variable, Inline Call within a package, invert `if`, organize imports, guard clauses                                                 | Build, vet and tests after the step        |
| Medium | Extract Function/Method, Inline Call across packages, adding or removing one parameter, introducing a parameter struct, introducing generics, replacing a `switch` with an interface | Targeted tests over the blast radius first |
| High   | Signature change across many callers, moving types or functions across packages, splitting or merging packages, breaking import cycles, exported API or major version changes        | Full safety net and the user's agreement   |

## Safety net

Gate the approach on the test coverage of the code being changed, not on the project's overall number.

```bash
go test -covermode=atomic -coverpkg=./... -coverprofile=cover.out ./...
go tool cover -func=cover.out # find the functions about to change
go tool cover -html=cover.out # check the exact lines and branches
```

| Coverage of the touched code                                      | Approach                                                                                                                                                                           | Allowed transforms                                                                                                         |
| ----------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------- |
| High (about 80% or more)                                          | Refactor, verify after each step                                                                                                                                                   | All tool-driven transforms and bulk rewrites                                                                               |
| Medium (about 40 to 80%)                                          | Add table-driven or golden tests for the touched paths, confirm they pass on the current code, confirm with `-coverprofile` that they reach the lines to be changed, then refactor | Same as high, once those tests exist                                                                                       |
| Low or none (under about 40%, or the touched lines are uncovered) | Write characterization tests first, add a seam, refactor last                                                                                                                      | gopls Rename and Inline only; add new behavior with Sprout or Wrap; no Extract and no cross-package move until tests exist |

- A characterization (pinning, golden) test records what the code does today, bugs included. It is not a correctness test; it exists so the refactor can be compared against it.
- Coverage is statement coverage. A fully covered function can still have an untested branch outcome; read the branches of the code being changed.
- A test that imports the package but never reaches the edited branch gives false confidence. Check the profile after adding tests.
- Before testing untested code, run `deadcode -test ./...`. Exported code that nothing calls is a candidate for deletion, not for tests.
- A seam is a place where behavior can be substituted without editing that spot. In Go the cheap seam is a one-method interface declared at the consumer and injected through the constructor; the existing concrete type satisfies it without any change to the producer package.

```go
// Before: NewReport opens its own connection, so tests need a real database.
func NewReport(dsn string) (*Report, error) {
	db, err := sql.Open("postgres", dsn)
	if err != nil {
		return nil, fmt.Errorf("open report database: %w", err)
	}
	return &Report{db: db}, nil
}

// After: *sql.DB satisfies rowQuerier as it is; a test passes a fake.
type rowQuerier interface {
	QueryRowContext(ctx context.Context, query string, args ...any) *sql.Row
}

func NewReport(db rowQuerier) *Report {
	return &Report{db: db}
}
```

- A build-tag seam (`//go:build` selecting an implementation file) is the rare alternative, for platform or environment substitution where an interface is overkill.

## gopls transforms

Positions are `file.go:line:col` (1-based) or `file.go:#offset` (byte offset); a range is `start-end`, for example `file.go:12:3-18:4` or `file.go:#210-#388`. Without `-w` both commands print the result; `-d` prints a diff, `-w` writes the files.

```bash
gopls rename -d file.go:8:6 NewName               # preview
gopls rename -w file.go:8:6 NewName               # apply
gopls codeaction -kind=refactor file.go:12:3-18:4 # list available actions
gopls codeaction -exec -w -kind=refactor.extract.function file.go:12:3-18:4
```

| Refactoring                                   | Code action kind (or command)                                                                                | Risk   | Notes                                                                                                                                                                                      |
| --------------------------------------------- | ------------------------------------------------------------------------------------------------------------ | ------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Rename                                        | `gopls rename`                                                                                               | Low    | Workspace-wide and type-checked. Refuses on shadowing, broken interface satisfaction, or code that does not type-check                                                                     |
| Extract function / method                     | `refactor.extract.function`, `refactor.extract.method`                                                       | Medium | Best effort, not guaranteed. Can drop comments attached to the extracted statements. Read the diff                                                                                         |
| Extract variable / constant                   | `refactor.extract.variable`, `refactor.extract.variable-all` (every occurrence), `refactor.extract.constant` | Low    |                                                                                                                                                                                            |
| Inline call                                   | `refactor.inline.call`                                                                                       | Low    | Hoists side-effecting arguments into temporaries, makes conversions explicit, wraps a body with `defer` in a function literal. Cannot inline through an interface method or function value |
| Inline variable                               | `refactor.inline.variable`                                                                                   | Low    |                                                                                                                                                                                            |
| Remove unused parameter                       | `refactor.rewrite.removeUnusedParam`                                                                         | Medium | Updates callers                                                                                                                                                                            |
| Reorder parameters                            | `refactor.rewrite.moveParamLeft`, `refactor.rewrite.moveParamRight`                                          | Medium | One adjacent swap per action                                                                                                                                                               |
| Invert `if`                                   | `refactor.rewrite.invertIf`                                                                                  | Low    | One condition at a time; building block for guard clauses                                                                                                                                  |
| Move declarations to a new file, same package | `refactor.extract.toNewFile`                                                                                 | Low    | Does not change the import graph                                                                                                                                                           |
| Propose a package split                       | `source.splitPackage`                                                                                        | High   | Interactive and experimental. Treat its acyclic grouping as a draft; it cannot see domain or ownership boundaries                                                                          |

Rename special cases:

- Renaming the name in a `package p` clause moves the package directory and rewrites every import path.
- Renaming a receiver at its declaration renames it in every method of the type; renaming a use inside one method body affects only that method.
- An exported rename is an API change for other modules; gopls only sees the current workspace.

There is no gopls action for moving a symbol to another package, adding a parameter at every call site, or extracting a parameter struct. Use the staged recipes below.

## Bulk rewrite tools

Choose the least powerful tool that can express the change.

| Tool                                                         | Matches                                                       | Use when                                                                    | Limits                                                                                                                                               |
| ------------------------------------------------------------ | ------------------------------------------------------------- | --------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| `gofmt -r 'pattern -> replacement'`                          | Expression syntax; single lowercase identifiers are wildcards | A simple expression rewrite where shape alone identifies the target         | No type information: also rewrites look-alikes from other packages. One expression only                                                              |
| `eg -t template.go -w ./...` (`golang.org/x/tools/cmd/eg`)   | Typed expressions, by example                                 | The target must be identified by type                                       | Expressions only, cannot change the expression's type, adds imports but never removes them, a wildcard used twice in `after` duplicates side effects |
| `gopatch -p rule.patch ./...` (`github.com/uber-go/gopatch`) | Statements, with import handling                              | Statement-level rewrites, or code that does not fully compile mid-migration | Beta; expect to finish some sites by hand. `-d` shows the diff only                                                                                  |
| `go/analysis` analyzer with `SuggestedFixes`                 | Anything on the type-checked AST                              | A rewrite too specific for the tools above, or one worth keeping as a lint  | Code to write and test (`analysistest.RunWithSuggestedFixes`); run with `go fix -fixtool=prog` or `go vet -vettool=prog`                             |
| `go fix ./...`                                               | The toolchain's fixers                                        | Idiom updates and `//go:fix inline` migrations                              | Go 1.26+ for the analysis-based fixers; see `references/modernize.md`                                                                                |

```bash
gofmt -r 'bytes.Compare(a, b) == 0 -> bytes.Equal(a, b)' -l . # list files that would change
gofmt -r 'bytes.Compare(a, b) == 0 -> bytes.Equal(a, b)' -w .
```

```go
// template.go for eg: before and after have identical signatures and a single-expression body.
package template

import (
	"errors"
	"fmt"
)

func before(s string) error { return fmt.Errorf("%s", s) }
func after(s string) error  { return errors.New(s) }
```

```text
@@
var x expression
@@
-errors.New(fmt.Sprintf(x))
+fmt.Errorf(x)
```

- `//go:fix inline` on a function or constant makes `go fix` (Go 1.26+) replace every use with its body or value. To finish a deprecation: reimplement the old function as a one-line call to the new one, add the directive, and callers (including downstream modules that run `go fix`) are rewritten mechanically.

```go
// Deprecated: use Publish.
//
//go:fix inline
func (c *Client) Send(ctx context.Context, m Message) error { return c.Publish(ctx, m) }
```

- A hand-written AST rewrite with `go/ast` detaches comments when nodes are moved or deleted. `github.com/dave/dst` keeps comments attached to nodes; use it only when a bespoke rewrite must preserve them.
- After any bulk rewrite run `scripts/fmt` (gofumpt and goimports; fixes imports the rewrite added or orphaned), then `scripts/check` and the tests.
- After a removal-heavy refactor run `deadcode ./...` (`golang.org/x/tools/cmd/deadcode`). `deadcode -whylive=pkg.Func ./...` shows why a function is still reachable. It reasons from `main` and `init` and cannot see reflection, assembly or `go:linkname`, so a "dead" verdict there is a hint, not proof.
- Blast-radius mapping before choosing a tool: gopls references and call hierarchy for one symbol, `go mod graph` and `go list -deps` for module and package edges.

## Smell to refactoring

| Smell                                                           | Go fix                                                      |
| --------------------------------------------------------------- | ----------------------------------------------------------- |
| Long function, or a comment introducing a block                 | Extract Function/Method                                     |
| Deep `if`/`else` nesting where most branches are preconditions  | Guard clauses: early `return`/`continue` per precondition   |
| Long parameter list, or the same parameters travelling together | Parameter struct (or an options struct for configuration)   |
| Bare `string`/`int` carrying domain meaning                     | Named type                                                  |
| The same `switch` on a kind or state in several places          | Small interface with one implementation per case            |
| `a.B().C().D()` chains                                          | Hide the delegate: a method on the outer type, or embedding |
| A method that only forwards                                     | Inline Call at its call sites, then delete it               |
| One package changing for many unrelated reasons                 | Split the package                                           |
| One conceptual change touching many packages                    | Move the pieces into one package                            |
| A function that mostly uses another package's data              | Move the function to that package                           |
| New behavior needed in untested code                            | Sprout or Wrap                                              |

The last two package-level smells have opposite fixes: one package with many reasons to change is split; one reason spread over many packages is consolidated.

## Catalog notes

- Change a signature at many call sites: add the new function next to the old one, migrate callers mechanically (make the old one a wrapper marked `//go:fix inline`, or use an `eg` template), verify, then delete the old function. Do not hand-edit the call sites.
- Parameter struct: define the struct, add a function taking it, migrate as above. Prefer it once a function has more than three or four related parameters or several of the same type in a row.
- Replace conditional with polymorphism: only when the same `switch` recurs. A single `switch` is clearer than an interface with one caller. Declare the interface at the consumer and keep it to the methods that vary.
- Sprout: write the new behavior as a new, fully tested function and call it from the one place that needs it, leaving the untested code otherwise untouched.
- Wrap: rename the original method (`Save` to `saveRecord`) with gopls, then add a new `Save` that calls it and adds the behavior around it.
- Hide delegate through embedding promotes every method of the embedded type into the outer type's API. Embed only when the whole method set belongs there; otherwise write the forwarding method.
- Replace Temp with Query (a small unexported function instead of a derived local) is a readability call only; it recomputes on each use.

## Breaking import cycles

Go rejects import cycles at build time (`import cycle not allowed`). Fix in this order of preference:

| #   | Strategy                                                      | Call-site cost                          | Use when                                                            |
| --- | ------------------------------------------------------------- | --------------------------------------- | ------------------------------------------------------------------- |
| 1   | Consumer-side interface                                       | None                                    | The consumer only calls a method or two on the other package's type |
| 2   | Move shared types to a leaf package that imports neither side | Import path changes on both sides       | Both packages need the same concrete type, not just behavior        |
| 3   | Put the shared code under `internal/`                         | Import path changes for the shared code | The shared code must not become public API                          |
| 4   | Mediator package both sides delegate to                       | New package                             | None of the above fits                                              |

```go
// package x (consumer): no import of package y; *y.Store satisfies Storer as it is.
type Storer interface {
	Store(ctx context.Context, key string, val []byte) error
}

func Process(ctx context.Context, s Storer) error { return s.Store(ctx, "k", nil) }
```

- Moving the producer's concrete type into the consumer's package usually relocates the cycle to whatever that type depends on. Define the interface instead.
- Strategy 2 can cascade: tracing every shared type may pull in several packages. Size it before starting.
- Before splitting a package to make it navigable, try `refactor.extract.toNewFile`; a file split within the package is often enough.

## Moving a type across packages

Type identity includes the package path, so `newpkg.T` and `oldpkg.T` are different types even with identical definitions. A type alias (`type A = B`) makes both names the same type, which allows a gradual move:

1. Define the type, with its methods, in the new package.

2. Replace the old declaration with a deprecated alias:

   ```go
   // Deprecated: use newpkg.Invoice.
   type Invoice = newpkg.Invoice
   ```

3. Migrate callers one package or one commit at a time. Both names are interchangeable throughout.

4. Delete the alias when nothing references it.

- `type Old New` (no `=`) declares a distinct type with no methods and breaks every assignment; the `=` is the whole point.
- Generic types can be aliased with their type parameters (Go 1.24+).
- Functions move the same way with a forwarding wrapper (add `//go:fix inline` so callers can be migrated by `go fix`); constants and variables are redeclared pointing at the new location. A package-level variable that callers assign to cannot be moved this way.
- If the new package would import the old one while the old one aliases the new, that is a cycle. Break it first.

## Changing exported API

- Prefer additive changes (a new function, method or optional field). They never break a caller.
- Deprecate before deleting: a doc comment paragraph starting `Deprecated:` that names the replacement. Tooling and editors flag every use. Delete in a later release, not in the change that deprecates.
- A change that must break callers is a new major version. From v2, the major version is part of the module path and every import path (`example.com/mod/v2`). Without the `/v2` suffix the go command rejects the version tag.
- v1 and v2 can coexist in one build, so one can be a thin wrapper over the other during the transition instead of two diverging copies.
- A defective published version is withdrawn with `retract` in `go.mod`, not by deleting the tag:

```text
retract (
    v1.2.0           // data loss in Flush
    [v1.2.1, v1.2.3] // same bug
)
```

- Adding a method to an exported interface breaks every implementation outside the module. Add a new interface, or detect the new method with a type assertion.

## Global state and generics

- `init()` side effects and mutable package-level variables are dependencies that do not appear in any signature, which makes code unsafe to move and hard to test. Refactor toward a constructor that returns a struct and takes its dependencies as parameters. This is the same seam characterization tests need.
- Introduce a type parameter only when the logic is identical across types. If behavior differs by type, even in one branch, that is an interface; a generic function with a type switch inside is the wrong tool.
- Good signs for a generic: it removes type assertions that exist today, and the constraint stays narrow (`comparable`, `cmp.Ordered`, a one-method interface).
- Write the concrete version first. Generalize when identical logic already exists in two or more places, not for a caller that may never arrive.
- Methods can declare their own type parameters only with Go 1.27+. Below that, a helper that needs an extra type parameter must be a package-level function. Interface methods cannot have type parameters, and a generic method does not satisfy an interface.

## Staging a multi-step refactor

Plan before editing: list every atomic change as one row and show the list to the user before starting.

| Transform                                                         | Files and callers                  | Risk   | Kind       |
| ----------------------------------------------------------------- | ---------------------------------- | ------ | ---------- |
| Extract `validateOrder` from `ProcessOrder`                       | `internal/orders/process.go`       | Low    | structural |
| Rename `Client.Send` to `Client.Publish`                          | 14 call sites in 3 packages        | Low    | structural |
| Break cycle `billing` and `orders` with a consumer-side interface | 2 files                            | High   | structural |
| Move `Invoice` to `pkg/billing` with an alias                     | about 9 call sites                 | High   | structural |
| Compute `Invoice.Total` with a decimal type                       | `pkg/billing/invoice.go` and tests | Medium | behavioral |

Order the rows by these rules together:

- Structural before behavioral within a chain, so reviewers judge one kind of change at a time and `git blame` on a line points at the meaningful change.
- Groundwork first: a cycle break, an extracted package or an alias lands before anything that depends on it.
- Rows that touch the same file, the same symbol or overlapping callers land one after another. Only rows that are disjoint on all three may proceed in parallel branches.
- A workspace-wide rename touches unpredictable files. Land it alone, with no other change in flight.

Landing:

- Small, independently reviewable changes, each green on its own. Where the intermediate states should not reach `main` (aliases and shims still in place), collect them on a `refactor/<topic>` integration branch and merge that once at the end.
- Mark every deliberate temporary state and every pending step in the code, so the plan survives across sessions and reviewers can tell intent from oversight:

```go
// REFACTOR(step 3): remove this alias once pkg/foo uses billing.Invoice.
```

- The refactor is finished only when `grep -rn 'REFACTOR(' .` returns nothing. Skip the markers for a single-change refactor.
- A single mechanical sweep (one `gofmt -r` rule, one `eg` template, one `go fix` run) needs no staging: apply it tree-wide in one commit that contains nothing else.

## Common mistakes

| Mistake                                                                                                                   | Fix                                                                                               |
| ------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------- |
| `type Old New` when moving a type                                                                                         | `type Old = New`                                                                                  |
| Renaming a struct field and leaving its `json`/`db` tag or template reference behind, or changing the tag unintentionally | Grep tags, templates and reflection uses after every rename; the wire name is a separate decision |
| Hand-editing around a gopls refusal                                                                                       | Resolve the conflict gopls reported                                                               |
| Deleting an exported symbol in the change that deprecates it                                                              | Deprecate, release, delete later                                                                  |
| Releasing v2 without `/v2` in the module path                                                                             | Add the suffix to the `module` line and every import                                              |
| Extracting an interface for every struct "for testability"                                                                | Add an interface only at a consumer that needs to substitute the dependency                       |
| Returning an interface from a constructor for future flexibility                                                          | Return the concrete type                                                                          |
| A generic introduced at the second look-alike function                                                                    | Wait for identical logic, or an assertion the type parameter removes                              |
| A refactor that makes a benchmark slower or allocate more                                                                 | Treat it as a behavior change: revert or fix before landing                                       |
| Mixing a rename with a fix "while here"                                                                                   | Two commits                                                                                       |

## Related

- `references/gopls.md` for gopls setup, navigation and the full code action reference.
- `references/modernize.md` for version-driven idiom updates and the `go fix` fixer list.
- `references/naming.md` for what to rename identifiers to.
- `references/project-layout.md` for target package layout.
- `references/structs-interfaces.md` and `references/design-patterns.md` for target shapes (consumer-side interfaces, options structs, constructors).
- `references/testing.md` for writing the safety net; `references/benchmarking.md` for before/after comparisons.
- `references/dependency-management.md` for major versions and `retract`.
