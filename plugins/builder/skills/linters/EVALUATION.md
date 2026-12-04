# Skill Evaluation — linters

> Evaluated: 2026-11-08
> Source: `/var/home/kaminskia/.agents/skills/linters/`
> Previous evaluation: /var/home/kaminskia/.agents/skills/linters-workspace/docs/evals/20261108T200006Z-7242e997/EVALUATION.md
> Evaluator: skill-evaluator (adapted from upstream v2.1.0)
> Framework:
> [Anthropic Skill Best Practices](https://claude.com/blog/lessons-from-building-claude-code-how-we-use-skills)
> and Matt Pocock's
> [writing-great-skills](https://www.youtube.com/watch?v=UNzCG3lw6O0)

## Summary

| Metric | Value |
| --- | --- |
| Overall Score | 79.62/100 |
| Grade | B |
| Category | code-quality-and-review |
| Invocation | Model-invoked; host discovery not tested |
| Files | 6 source files, all read (this scorecard excluded) |
| Criteria scored / N/A | 17 scored, 1 N/A |
| Behavioral testing | Not requested |
| Human review | N/A (no behavioral run) |

The skill has grown from about 16 to 30+ tools. Its workflow and completion
rule are still sharp. The new weakness is breadth: commands now live in three
places, a language branch loads a 253-line file, and several newly added
tools are only partly verified. This is a rubric assessment, not proof of
runtime quality. The evaluator also edited this skill earlier in this session,
so the deletion-test and sediment scores are given extra skepticism.

## Scorecard

### Axis 1 — Trigger

| # | Criterion | Weight | Score | Notes |
| --- | --- | --- | --- | --- |
| 1 | Invocation design | 2x | 85/100 | Ordinary discoverable skill (`SKILL.md:2-3`); no restricting metadata. Fits routine lint work. Actual host loading untested. |
| 2 | Description quality | 2x | 72/100 | `SKILL.md:3` names lint, format, typing, pre-commit and CI. It omits secrets scanning, prose style, filename rules and link checks, which now have table rows (`SKILL.md:62-69`) and so may not trigger. "Validation gates" is broad. |

### Axis 2 — Structure

| # | Criterion | Weight | Score | Notes |
| --- | --- | --- | --- | --- |
| 3 | Steps vs. reference clarity | 1x | 86/100 | Workflow (`SKILL.md:12-31`) is separate from the routing table (`33-69`); commands are in references. |
| 4 | Branch-aware disclosure & pointers | 2x | 72/100 | Pointers carry anchors (`#rust`, `#c-and-c`) and a "read only the relevant reference" rule (`SKILL.md:35`). But a Rust task still loads all 253 lines of `languages.md`, and `text-and-hooks.md` (120 lines) mixes eleven text tools with pre-commit guidance (`:3`, `:78`). |
| 5 | Conciseness | 2x | 82/100 | `SKILL.md` is 83 lines. The reference files carry the weight; the 35-row table is justified by breadth. |
| 6 | Coherent scope | 1x | 78/100 | Still "run quality gates", but secrets, prose style, link checking and Renovate validation stretch the boundary. |

### Axis 3 — Steering

| # | Criterion | Weight | Score | Notes |
| --- | --- | --- | --- | --- |
| 7 | Leading words | 2x | 86/100 | "Gate", "blocked", check vs fix mode, "source diagnostics vs tool errors" are used consistently (`SKILL.md:16-27`). |
| 8 | Completion criteria & legwork | 2x | 88/100 | `SKILL.md:25-27` requires a final status of passed, failed, blocked or inapplicable for every selected gate, with commands, scope and configuration. |
| 9 | Gotchas section | 2x | 85/100 | Co-located: `gofmt -l` exit 0 (`languages.md:~78`), clang-tidy `--checks` override (`:~215`), Kingfisher live validation and exit 200/205, ryl enabling no rules, Quadlet generation. |
| 10 | Grounded in expertise | 2x | 80/100 | Much is concrete. But Kingfisher baselines and ls-lint flags were not read, the five mise backends marked `# verify` are unresolved (`mise.toml:17,42,43,52,61`), and no new command was run. |
| 11 | Avoids railroading | 1x | 90/100 | Preserve-existing-config rule (`SKILL.md:8-10`); both assets are labelled examples, not installs (`SKILL.md:74-75,80-83`). |

### Axis 4 — Pruning

| # | Criterion | Weight | Score | Notes |
| --- | --- | --- | --- | --- |
| 12 | No-ops (deletion test) | 2x | 76/100 | Candidates: `languages.md:3` (generic scope sentence repeats workflow step 2), `infrastructure.md:4` ("check installed help" with no decision it changes), `SKILL.md:10` ("Configure only tools relevant"). Specific dialect and exit-code rules change behavior. |
| 13 | Single source of truth | 1x | 60/100 | Each command is written up to three times: the reference, `assets/mise.toml` tasks, and `assets/pre-commit-config.yaml`. The routing table also restates the reference tables. Changes already drifted once this session (mise `lint` glob picked up `lint:fix`). |
| 14 | Relevance & sediment | 1x | 82/100 | Content is current. The stale prior report sits in the package directory, and `mise.toml`'s `lint:fix` unconditionally runs tools for languages the project may lack. |

### Conditional criteria

| # | Criterion | Weight | Score | Notes |
| --- | --- | --- | --- | --- |
| 15 | Setup flow | 1x | 72/100 | Applied by judgment (setup is a stated trigger). The mise template says to pin versions and commit the lock (`mise.toml:1-4`), but system-installed tools (clang, xmllint, cppcheck) have only comments. |
| 16 | Memory mechanism | 1x | N/A | A lint run needs no session memory; lockfiles and project configuration carry state. |
| 17 | Scripts & libraries | 1x | 78/100 | No wrapper scripts, which is right. The two assets are useful; only syntax was validated, not behavior. |
| 18 | On-demand hooks | 1x | 72/100 | `pre-commit-config.yaml` passes `prek validate-config`. Hook routing was tested before this session's additions; the new ls-lint, Kingfisher and Vale hooks were not. Vale needs a prior `vale sync`. |

## Trigger Eval

Skipped. The skill is not in this session's discoverable skill catalog, and no
independent session with that discovery context was available. No trigger
rates are claimed.

## Behavioral Evaluation

Not requested — written rubric assessment only.

## Failure Modes Detected

| Mode | Evidence | Root cause | Defense |
| --- | --- | --- | --- |
| Duplication | Commands in `references/*.md`, `assets/mise.toml`, `assets/pre-commit-config.yaml`; table in `SKILL.md:37-69` | Three delivery formats repeat each command. | Make references canonical; keep assets thin or mark which file wins. |
| Sprawl | `languages.md` is 253 lines across 10 sections; `text-and-hooks.md` mixes two jobs | Growth by appending tools. | Split by branch so each path loads only its tool. |
| Weak steering | `mise.toml:17,42,43,52,61`; Kingfisher/ls-lint notes in `text-and-hooks.md` | Unverified tool details enter as guidance. | Verify or remove before relying on them. |
| No-ops | `languages.md:3`, `infrastructure.md:4`, `SKILL.md:10` | Generic preparation advice. | Apply the deletion test; keep concrete constraints. |
| Premature completion | Not detected: `SKILL.md:25-27` | Sharp per-gate completion rule. | Preserve. |
| Sediment | Not detected in source; prior report was stale before replacement | Report outlived the edits. | Regenerate on major changes. |
| Buried steps | Not detected: workflow precedes the table | Reference lives behind pointers. | Preserve. |

## Prioritized Actions

1. **Split the large references by branch.** Evidence: `languages.md` (253
   lines, 10 sections), `text-and-hooks.md:3,78`. Move JVM/.NET/Ruby/Rust and C
   into their own files, and separate pre-commit from text tools, so a task
   loads one short file.
2. **Choose one source for commands.** Evidence: three copies of each command.
   State in both assets that the references win, and drop per-tool detail from
   the assets that the reference already carries.
3. **Close the verification gaps.** Evidence: `mise.toml:17,42,43,52,61`; the
   unread Kingfisher baseline and ls-lint CLI docs. Resolve the five backends,
   read those docs, and run the new hooks in an isolated fixture.
4. **Widen the description.** Evidence: `SKILL.md:3` versus rows at `62-69`. Add
   secrets, prose style, file naming and link checks so those requests trigger
   the skill.
5. **Make `lint:fix` safe for partial projects.** Evidence: `mise.toml` fix task
   runs cargo, ktlint, rubocop and dotnet unconditionally. Split it per language
   like the check tasks.

## Bonus Patterns

| Pattern | Status | Notes |
| --- | --- | --- |
| Validation loops | Present | `SKILL.md:23-24` requires diff review and rerun after repairs. |
| Output templates | N/A | The assets are configuration examples; no report format is needed. |
| Procedures over declarations | Present | Scope, check, repair, rerun, report. |
| Defaults over menus | Present | One default tool per target; alternatives named briefly (yamllint, ESLint). |
| Observable steering | Present | Required command, scope and result evidence (`SKILL.md:25-27`). Adherence untested. |

## Validation Evidence

All six files are text and were read. Checks run during this evaluation:

- `rumdl check .` — one issue, the pre-existing 110-column Quadlet command at
  `infrastructure.md:44`.
- `prek validate-config` on the pre-commit asset — passed.
- `mise tasks ls` / `mise tasks deps lint` on the mise template — parsed; `lint`
  resolves to the twelve check tasks and excludes `lint:fix`, `lint:prose`,
  `lint:links`.
- Internal Markdown links from `SKILL.md` and the references — none broken.

No linter was installed or executed, so none of the commands, flags or mise
backends is runtime-verified.

Weighted result from the bundled scorer:

```text
applicable criteria: 17  |  N/A: C16
sum(score x weight) = 2070
sum(weight) = 26
overall = 79.62  ->  grade B
```

## Grade Scale

| Grade | Range | Meaning |
| --- | --- | --- |
| A | 80–100 | Exemplary written design; runtime quality assessed separately |
| B | 60–79 | Good skill, minor improvements needed |
| C | 40–59 | Functional but significant gaps |
| D | 20–39 | Needs substantial rework |
| F | 0–19 | Skeleton only, not production-ready |

79.62 stays in B without rounding up.

---

Generated by skill-evaluator, adapted from
[skill-evaluation](https://github.com/fabricioctelles/skills) v2.1.0.
