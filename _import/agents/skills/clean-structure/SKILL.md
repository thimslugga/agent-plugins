---
name: clean-structure
description: Keep code to one responsibility per unit, one concern per module, and one level of abstraction per function (single-responsibility principle, separation of concerns, the step-down rule). Use when writing or refactoring any function longer than about 15 lines, adding a module or class, wiring a dependency between layers, or reviewing a diff for structure. Gives tests you apply while writing, an outline-first procedure, counter-rules against over-splitting, and ready lint and layer-rule configs in assets/.
---

# Clean Structure

You already know what these three principles say. Knowing them does not make
them fire while you write. This skill replaces the principle names with tests
you can run on the code in front of you, and with mechanical gates that fail
when you forget.

**Tradeoff:** these tests bias toward smaller units. The counter-rules below
exist because over-splitting is as real a failure as under-splitting. For a
throwaway script or a one-line fix, skim the self-check and move on.

## The three tests

### 1. Single responsibility: the "who asks" test

Name the one person, team, or kind of requirement that would ask for this
unit to change. If you need two names, the unit has two responsibilities.

Secondary signals, any one of which means run the test:

- The name contains "and", or is a vague noun: `Manager`, `Handler`,
  `Processor`, `Util`, `Helper`, `Service` with no qualifier.
- The methods of a class partition into groups that touch disjoint fields.
- The test file for the unit needs fixtures from unrelated parts of the system.
- A change request for one feature forces edits in the same function as a
  change request for an unrelated feature.

Remedy: split along the line that separates the two askers. Name each half
after the single thing it is responsible for.

### 2. Separation of concerns: the import test

Concern families, in dependency order from outermost to innermost:

1. **Transport**: HTTP handlers, CLI parsing, message consumers, UI events.
2. **Presentation**: formatting, templates, serialisation to the wire shape.
3. **Application**: use cases, orchestration of steps, transactions.
4. **Domain**: business rules, invariants, calculations. Imports nothing below.
5. **Infrastructure**: database clients, file systems, clocks, network, logging.

Look at what a module imports. If it imports from more than one family, it is
a seam. Seams route and translate between families. They must not hold
business decisions. If a seam contains an `if` whose condition is about the
business rather than about routing, the decision belongs in the domain.

Direction rule: domain imports no other family. Application imports domain
and talks to infrastructure through interfaces or passed-in objects. Transport
and presentation import application. Infrastructure imports domain types only
to adapt them.

Remedy: move the decision inward to the family that owns it. Leave behind a
call. If there is no module in the right family yet, create one with a name
drawn from the business vocabulary, not from the technology.

### 3. One level of abstraction: the "read each line" test

Rungs on the ladder, highest first:

1. **Policy**: a business decision. `if order.is_eligible_for_discount():`
2. **Orchestration**: a named step. `invoice = build_invoice(order)`
3. **Transformation**: shaping data. `lines = [to_line(i) for i in items]`
4. **Mechanics**: loop indices, string building, byte handling, raw I/O
   calls, status-code checks, retries, `try/except` around a library call.

Read the function line by line and assign each statement a rung. All
statements must sit on one rung, or at most two adjacent rungs. A policy line
next to a mechanics line is a mix.

Signals that the test will fail before you run it:

- A comment that labels a block: `# build the request`, `// parse headers`.
  That comment is the name of a missing function.
- Blank lines dividing the body into paragraphs.
- A loop body that both iterates and decides.
- Error handling for a library call sitting in the same function as the
  business rule that needed the call.

Remedy: extract the lower-rung lines into a helper. Name the helper for
*what* it produces, not *how*: `fetch_rates()`, not `do_http_get()`. Place
the helper directly below its first caller so the file reads top-down, from
policy to mechanics. This is the step-down rule.

## Procedure while writing

**For any function you expect to exceed about 15 lines, write the outline
first.** Write the body as a sequence of calls to helpers that do not exist
yet, each named for the step it performs. Read it as a paragraph. If it reads
as a plan a domain expert would recognise, implement the helpers. If a helper
would itself exceed 15 lines, outline it the same way.

```python
def settle_invoice(invoice_id: InvoiceId) -> SettlementResult:
    invoice = load_invoice(invoice_id)
    if not invoice.is_payable():
        return SettlementResult.rejected(invoice, reason="not payable")
    payment = charge(invoice.customer, invoice.balance)
    record_settlement(invoice, payment)
    return SettlementResult.settled(invoice, payment)
```

Every line here is a policy or orchestration line. Nothing about HTTP, SQL,
or JSON appears. Those live in `load_invoice`, `charge`, and
`record_settlement`, each of which belongs to one concern family.

**For a new module**, write its one-sentence responsibility as the module
docstring or header comment before any code. If the sentence needs "and",
you are writing two modules.

**For existing code**, apply the tests only to the function you are already
changing. Do not refactor neighbours. If a neighbour fails the tests, note it
in your report and leave it.

## Counter-rules: when not to split

- **Do not split on a hypothetical second reason to change.** Wait until the
  second asker actually appears. Until then, one unit with a clear name beats
  two units with a seam between them.
- **A helper that only hides three lines is indirection, not a level.**
  Extract when the name says something the body does not say, or when the
  body sits on a different rung from its caller. Otherwise leave it inline.
- **Separation of concerns scales with size.** In a 200-line script, concerns
  are sections separated by comments. In a package, they are modules. In a
  service, they are packages. Do not build five layers for one file.
- **Pass-through wrappers, one-method classes, and interfaces with a single
  implementation** are smells of over-splitting unless a test seam or a
  second implementation already exists.
- **Prefer deleting an abstraction to polishing it.** If a split left the
  concept count unchanged, undo it.

## Self-check before reporting done

Answer each for every function or module you created or materially changed:

1. Can I name the one asker for this unit in a single phrase?
2. Does this module import from one concern family, or is it a seam with no
   business decisions in it?
3. Does every statement in this function sit on one rung, or two adjacent
   rungs?
4. Did I outline before I wrote the body, for anything over 15 lines?
5. Did I avoid creating any helper, class, or layer that exists for a reason
   that has not arrived yet?

A "no" on 1 to 3 is a defect. Fix it before reporting. A "no" on 4 or 5 is a
process slip. Re-read the code with the relevant test.

## Mechanical gates

Prose does not hold without a failing command behind it. Wire the gates in
[references/gates.md](references/gates.md) into the project's pre-commit or
CI, and the editor hook into Claude Code with `scripts/install-hook.sh` so
the failure appears while the file is still open. Ready configs:

| Language | Complexity and size | Layer direction | Asset |
| --- | --- | --- | --- |
| Python | Ruff `C901`, `PLR09xx` | import-linter layers contract | `assets/ruff-structure.toml`, `assets/importlinter.toml` |
| TypeScript/JavaScript | ESLint `complexity`, `max-lines-per-function` | dependency-cruiser forbidden rules | `assets/eslint-structure.mjs`, `assets/dependency-cruiser.cjs` |
| Rust | Clippy `too_many_lines`, `cognitive_complexity` | crate and module boundaries | `assets/clippy-structure.toml`, `assets/cargo-lints.toml` |
| Go | `gocyclo`, `gocognit`, `funlen` | `depguard` | `assets/golangci-structure.yml` |
| JavaScript/TypeScript (Oxlint) | `complexity`, `max-lines-per-function` | `import/no-cycle`, `no-restricted-imports` | `assets/oxlintrc-structure.json` |
| HTML | html-eslint: no inline styles, no `on*` handlers, max depth | | `assets/html-eslint-structure.mjs` |
| CSS | Stylelint: specificity, nesting, `!important` | | `assets/stylelint-structure.json` |
| Java | Checkstyle complexity, size, fan-out | `ImportControl` | `assets/checkstyle-structure.xml`, `assets/import-control-structure.xml` |
| Kotlin | detekt `complexity` rule set | Gradle modules, Konsist | `assets/detekt-structure.yml` |
| Ruby | RuboCop `Metrics` cops | packwerk | `assets/rubocop-structure.yml` |
| C/C++ | clang-tidy function size, cognitive complexity | CMake link visibility | `assets/clang-tidy-structure.yml` |
| C# | CA1502, CA1506 analyzers | project references | `assets/dotnet-structure.editorconfig`, `assets/dotnet-CodeMetricsConfig.txt` |
| Any | ast-grep rules for project-specific smells | | `assets/ast-grep-rules/` |

Thresholds are deliberately tight. Loosen a threshold only with a written
reason in the config comment. Never add a blanket ignore to pass a gate.

For tool selection and run mechanics beyond these configs, use the `linters`
skill. For review of a finished diff, the `code-review-and-quality` skill
carries these three tests in its architecture axis.

## Examples

Before-and-after pairs for each test, in Python and TypeScript, are in
[references/examples.md](references/examples.md). Read them once; they are
short.
