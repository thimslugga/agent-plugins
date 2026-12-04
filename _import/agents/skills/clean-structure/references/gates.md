# Mechanical gates

None of the three principles is directly checkable by a tool. Their symptoms
are. Two symptom classes are worth gating:

1. **Size and branching inside one function.** A function that mixes rungs
   or responsibilities is almost always longer and branchier than one that
   does not. Complexity, statement-count, and parameter-count rules catch the
   bulk of mixed-abstraction and multi-responsibility functions.
2. **Dependency direction between modules.** Separation of concerns is a
   statement about which module may import which. Layer-rule tools turn that
   into a failing build.

Everything below is a starting point. Copy the asset into the project, merge
it with the existing configuration, and keep only the tools the project
already uses or can install. Do not install new tooling into a project
during a review. Follow the `linters` skill for run mechanics and reporting.

## Thresholds

| Measure | Threshold | Why this value |
| --- | --- | --- |
| Cyclomatic complexity | 8 | Above 8, a function nearly always holds more than one policy decision. |
| Cognitive complexity | 15 | Nested conditionals and loops are the signature of mixed rungs. |
| Statements per function | 30 | A 30-statement function is past the point where outline-first was needed. |
| Lines per function | 40 (JS/TS), 60 (Go, Rust) | Language verbosity differs. Rust match arms and Go error checks inflate line counts without adding rungs. |
| Parameters | 5 | More than 5 usually means two responsibilities sharing a signature, or a missing value object. |
| Nesting depth | 3 | Depth 4 means a loop inside a decision inside a loop. Extract the inner body. |
| Lines per file | 400 (TS), 500 (Python) | A file past this size usually has two responsibilities. Inspection trigger, not a hard cap. |

Loosen a threshold only with a comment in the config giving the reason. Never
suppress a rule for a whole file to pass a gate.

## Python

**Complexity and size**: `assets/ruff-structure.toml`. Merge the `[lint]`
section into `pyproject.toml` under `[tool.ruff.lint]` or into `ruff.toml`.
Run with `ruff check .`.

**Layer direction**: `assets/importlinter.toml`. Copy to `.importlinter` at
the repository root or merge into `pyproject.toml` under
`[tool.importlinter]`. Replace `myproject` with the top-level package and
adjust the layer names to the project's directories. Install with
`pip install import-linter` and run `lint-imports`.

The layers contract fails when a lower layer imports a higher one. The
forbidden contract fails when the domain package imports any infrastructure
library directly, which is the most common separation-of-concerns leak.

## TypeScript and JavaScript

**Complexity and size**: `assets/eslint-structure.mjs`. Import the exported
config object into `eslint.config.mjs` and spread it into the array. These
are core ESLint rules, so no plugin is needed. If the project uses Oxlint,
the same rule names are supported under its `rules` key.

**Layer direction**: `assets/dependency-cruiser.cjs`. Copy to
`.dependency-cruiser.cjs`. Edit the path regexes to match the project's
folder names. Install with `npm i -D dependency-cruiser` and run
`npx depcruise src`. The `no-circular` rule is worth keeping even if the
layer rules do not fit the project.

## Rust

**Complexity and size**: `assets/clippy-structure.toml` sets the thresholds.
Copy to `clippy.toml` at the workspace root. `assets/cargo-lints.toml` turns
the relevant Clippy lints on. Merge it into `Cargo.toml` under
`[lints.clippy]`, or `[workspace.lints.clippy]` for a workspace. Run
`cargo clippy --all-targets`.

**Layer direction**: Rust has no direct equivalent to import-linter. Use
crate boundaries: a `domain` crate with no dependency on the `infra` crate
in its `Cargo.toml` cannot import it. Within a crate, keep modules private
and expose a narrow `pub(crate)` surface. `cargo-modules` can print the
module graph for inspection but does not enforce rules.

## Go

`assets/golangci-structure.yml` is a golangci-lint v2 configuration. Merge
it into `.golangci.yml`. The `depguard` section carries the layer rules and
must be edited to the project's import paths. Run `golangci-lint run`.

## Oxlint

`assets/oxlintrc-structure.json` carries the same size and complexity rules
as the ESLint config, plus `import/no-cycle` and a `no-restricted-imports`
pattern that stops domain and presentation modules from importing
infrastructure. Copy to `.oxlintrc.json`. Setting `plugins` replaces
Oxlint's default plugin set, so the file lists the defaults explicitly and
adds `import`. Edit the path patterns in `no-restricted-imports` and the
override that exempts application and composition-root modules. Run with
`oxlint -c .oxlintrc.json src`. Oxlint has no dependency-cruiser equivalent
for full layer graphs; keep dependency-cruiser in CI when the project needs
one.

## HTML

HTML has three concerns: structure in markup, presentation in CSS, and
behaviour in script. `assets/html-eslint-structure.mjs` uses
[html-eslint](https://html-eslint.org) to fail when presentation or
behaviour leaks into markup: inline `style` attributes, `on*` event handler
attributes, `javascript:` URLs, and `<style>` blocks outside critical CSS.
It also fails when the markup has lost its own structure: nesting deeper
than 12 elements, nested interactive elements, orphan `<li>`, duplicate
ids. The same rules run inside `html\`\`` template literals in JS and TS.

Only structure rules are enabled. The plugin's recommended preset adds
indentation and newline rules that belong to the formatter. Install with
`npm i -D eslint @html-eslint/eslint-plugin @html-eslint/parser`, spread the
exported array into `eslint.config.mjs`, and run `eslint`. The file carries
notes for ESLint 10, where the rule prefix and parser wiring change.

## CSS

`assets/stylelint-structure.json` limits selector specificity, compound
selector count, nesting depth, id selectors, qualifying type selectors, and
`!important`. Each of those is CSS reaching into document structure it
should not know about, or one rule fighting another instead of owning its
concern. Merge the `rules` block into `.stylelintrc.json` and run
`stylelint "**/*.css"`. Stylelint prints its report on stderr.

## Java

`assets/checkstyle-structure.xml` holds the Checkstyle modules: cyclomatic
and NPath complexity, nesting depth for `if`, `for`, and `try`, method and
class size, parameter count, return count, and two single-responsibility
proxies, `ClassFanOutComplexity` and `ClassDataAbstractionCoupling`. Merge
the modules into the project's `TreeWalker`.

Layer direction uses the `ImportControl` module with
`assets/import-control-structure.xml`. Replace the base package and
subpackage names. Rules are evaluated innermost-first, so a subpackage with
`strategyOnMismatch="disallowed"` permits only what it lists. ArchUnit does
the same job as a test; use `ImportControl` when the build must fail without
running tests.

## Kotlin

`assets/detekt-structure.yml` configures detekt's `complexity` rule set.
detekt reports when a value reaches `threshold`, so each threshold is the
limit plus one. Merge into `detekt.yml`. ktlint is formatting only and has
no structure rules. Layer direction has no detekt rule; assert it in tests
with Konsist or ArchUnit, or make layers separate Gradle modules so the
dependency graph enforces it.

## Ruby

`assets/rubocop-structure.yml` sets the `Metrics` cops: ABC size,
cyclomatic and perceived complexity, method, block, class, and module
length, parameter count, and block nesting. Merge into `.rubocop.yml`. Run
`rubocop --only Metrics` to see just these. Layer direction in Ruby is
enforced with packwerk or rubocop-packs, neither of which is a plain cop.

## C and C++

`assets/clang-tidy-structure.yml` enables `readability-function-size` with
line, statement, branch, parameter, nesting, and variable thresholds, and
`readability-function-cognitive-complexity`. Copy to `.clang-tidy`. Needs a
`compile_commands.json`. Layer direction is enforced by the build system:
in CMake, give the domain library no link dependency on infrastructure
targets, and use `PRIVATE` for dependencies that must not leak.

## C#

`assets/dotnet-structure.editorconfig` turns on the CA1501, CA1502, CA1505,
and CA1506 analyzers, which are off by default. Their thresholds live in
`assets/dotnet-CodeMetricsConfig.txt`, which the project must reference as
an `AdditionalFiles` item. Layer direction is enforced by project
references: the Domain project references no Infrastructure or Web project.

## Shell

ShellCheck and shfmt have no function-size or complexity rules. For shell,
the self-check in SKILL.md is the gate. The `shell-script-pro` skill owns
shell conventions.

## ast-grep: project-specific smells

Size rules miss a short function that sits in the wrong layer. ast-grep
rules can name those directly. `assets/ast-grep-rules/` holds two templates:

- `py-transport-touches-db.yml`: a function in an `api/` or `handlers/`
  directory that calls a database session directly.
- `ts-component-fetches.yml`: a `.tsx` file calling `fetch` directly, which
  means a presentation component holds transport.

Copy `sgconfig.yml` and the `rules/` directory to the project, edit the
`files:` globs, and run `ast-grep scan`. Write a new rule whenever a review
finds a layering leak twice. The `ast-grep` skill covers rule syntax.

## Wiring the gates so the agent sees them

**Pre-commit**: `assets/pre-commit-config.yaml` has hook entries for each
tool. Merge the ones the project uses into `.pre-commit-config.yaml`.

**Claude Code editor hook**: `assets/structure-gate.sh` is a `PostToolUse`
hook for `Edit` and `Write`. It reads the edited file's path from the hook
payload, runs the project's own complexity gate for that one file, and
returns the diagnostics to the agent with exit code 2 so they appear in the
conversation while the file is still open. It runs nothing if the tool is
not installed or the project has no config for it.

Install it with `scripts/install-hook.sh`. With no arguments it merges the
entry into `~/.claude/settings.json` for all projects. `--project DIR`
targets `DIR/.claude/settings.json` instead. `--dry-run` prints the merged
result without writing, and `--uninstall` removes the entry. The script
backs up the settings file before writing and is idempotent.
`assets/settings-hook.json` shows the entry it adds, for merging by hand.

The hook covers Python, JavaScript and TypeScript (Oxlint when the project
has an `.oxlintrc.json`, otherwise ESLint), HTML through ESLint, CSS through
Stylelint, Ruby through RuboCop's Metrics cops, Go, and Rust. It runs only
per-file rules. Layer rules need the whole package and belong in pre-commit
and CI. Java, Kotlin, C, C++, and C# need a build context and are left to
pre-commit and CI as well.
