# clean-structure

Behavioral skill for coding work: one responsibility per unit, one concern per
module, one level of abstraction per function. It covers the
[single-responsibility principle](https://en.wikipedia.org/wiki/Single-responsibility_principle),
[separation of concerns](https://en.wikipedia.org/wiki/Separation_of_concerns),
and the step-down rule from
[Don't mix different levels of abstractions](https://www.sivalabs.in/blog/clean-code-dont-mix-different-levels-of-abstractions/).

An agent already knows what these principles say. Knowing them does not make
them fire while it writes code. This skill replaces the principle names with
tests the agent can run on the code in front of it, and backs them with lint
and layer-rule gates that fail when the tests are skipped.

## What it does

- **The "who asks" test** for single responsibility: name the one person or
  team that would ask for this unit to change. Two names means two units.
- **The import test** for separation of concerns: five concern families
  (transport, presentation, application, domain, infrastructure) with a
  dependency direction. A module spanning two families is a seam, and seams
  hold no business decisions.
- **The "read each line" test** for abstraction levels: a four-rung ladder
  (policy, orchestration, transformation, mechanics). Every statement in a
  function sits on one rung, or two adjacent rungs.
- **Outline-first procedure:** for any function over about 15 lines, write
  the body as calls to not-yet-written helpers, read it as a paragraph, then
  implement the helpers below their caller.
- **Counter-rules** against over-splitting: no splits on hypothetical change
  reasons, no helpers that only hide three lines, concern separation that
  scales with project size, and a preference for deleting abstractions over
  polishing them.
- **Self-check** of five questions the agent answers before reporting done.
- **Mechanical gates:** ready configs for size and complexity limits and for
  layer direction, plus a Claude Code hook that returns findings to the agent
  while the edited file is still open.

## Layout

- `SKILL.md`: the skill. Frontmatter, the three tests, the writing procedure,
  counter-rules, self-check, and a table pointing at the gate assets.
- `references/examples.md`: before-and-after pairs for each test in Python
  and TypeScript, plus one counter-example of a split that should not happen.
- `references/gates.md`: thresholds with rationale, per-language setup, and
  how to wire the gates into pre-commit, CI, and Claude Code.
- `assets/`: configs to copy into a project and merge with what is there.
- `scripts/install-hook.sh`: installs or removes the Claude Code editor hook
  in a settings file. Idempotent, backs up before writing, has `--dry-run`.

| Asset | Tool | Catches |
| --- | --- | --- |
| `ruff-structure.toml` | Ruff | Python complexity, branches, statements, arguments |
| `importlinter.toml` | import-linter | Python layer direction, domain purity |
| `eslint-structure.mjs` | ESLint 9 flat config, core rules only | JS/TS complexity, depth, function and file size, parameters |
| `dependency-cruiser.cjs` | dependency-cruiser | JS/TS cycles and layer direction |
| `clippy-structure.toml`, `cargo-lints.toml` | Clippy | Rust function size, arguments, cognitive complexity, nesting |
| `golangci-structure.yml` | golangci-lint v2 | Go complexity, function length, nesting, layer direction via depguard |
| `oxlintrc-structure.json` | Oxlint | JS/TS complexity and size, import cycles, restricted layer imports |
| `html-eslint-structure.mjs` | html-eslint | Presentation and behaviour leaking into markup, nesting depth, structural errors |
| `stylelint-structure.json` | Stylelint | CSS specificity, compound selectors, nesting, `!important` |
| `checkstyle-structure.xml`, `import-control-structure.xml` | Checkstyle | Java complexity, size, class fan-out, package layer direction |
| `detekt-structure.yml` | detekt | Kotlin complexity, method and class size, nesting |
| `rubocop-structure.yml` | RuboCop | Ruby Metrics cops |
| `clang-tidy-structure.yml` | clang-tidy | C/C++ function size and cognitive complexity |
| `dotnet-structure.editorconfig`, `dotnet-CodeMetricsConfig.txt` | .NET analyzers | C# cyclomatic complexity, class coupling, inheritance depth |
| `ast-grep-rules/` | ast-grep | Project-specific layering leaks (handler calls DB, component calls fetch) |
| `pre-commit-config.yaml` | pre-commit | Hook entries for all of the above |
| `structure-gate.sh`, `settings-hook.json` | Claude Code PostToolUse | Per-file findings fed back to the agent on every Edit or Write (Python, JS/TS via Oxlint or ESLint, HTML, CSS, Ruby, Go, Rust) |

## Installing the editor hook

The hook is not active until you install it.

```sh
scripts/install-hook.sh                  # every project: ~/.claude/settings.json
scripts/install-hook.sh --project DIR    # one project: DIR/.claude/settings.json
scripts/install-hook.sh --dry-run        # print the merged JSON, write nothing
scripts/install-hook.sh --uninstall      # remove it again (add --project to scope)
```

The installer merges a `PostToolUse` entry for `Edit|Write|MultiEdit` into the
existing settings, leaves every other key alone, writes a timestamped backup
beside the file first, and does nothing if the hook is already present.
`assets/settings-hook.json` shows the entry it adds, for merging by hand.

The hook script runs only when the matching tool is installed and the project
has a config for it, so it is safe to install globally. It runs per-file rules
only. Layer rules need whole-package context and belong in pre-commit and CI.

## Verification status

Tested locally against deliberately bad sample code: Ruff, ESLint 9,
html-eslint 0.68, Stylelint 18, Oxlint 1.94, golangci-lint config
validation, Clippy, the hook script (Python, JS via Oxlint, HTML, CSS,
clean-file silence, malformed-input handling, shellcheck clean), and the
installer (install, idempotent re-run, uninstall, project scope, dry run,
invalid JSON, unknown argument). Not yet run here because the tools were not
installed: import-linter, dependency-cruiser, ast-grep, Checkstyle, detekt,
RuboCop, clang-tidy, .NET analyzers. Those configs follow the documented
option names but should be run once before relying on them.

## Relationship to other skills

- `code-review-and-quality` carries the three tests in its architecture axis
  for reviewing a finished diff. This skill is for the writing side.
- `linters` owns tool selection and run mechanics. The assets here are
  structure-specific additions to merge into whatever that skill sets up.
- `karpathy-guidelines` and `ponytail` cover surgical changes and simplicity.
  The counter-rules here defer to them when both are loaded.
- `ast-grep` covers rule syntax for writing new layering-smell rules.
