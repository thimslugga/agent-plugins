---
name: rewrite-fidelity
description: >-
  Check whether a rewrite or simplification preserves the original meaning in
  English. Compare numbers, code, conditions, exceptions, requirement
  strength, hedges, negations, scope, bounds, comparison direction, and claim
  strength. Use after a rewrite or when asked to check fidelity, verify nothing
  was lost, or audit an edit. Does not judge style or check translations.
metadata:
  version: "0.1.2"
---

# Rewrite Fidelity

Compare the original with its rewrite to find meaning changes. A cleaner sentence can still lose a condition or turn a possibility into a fact.

Use this after a rewrite, including simplified-language edits. Apply it before delivering rewritten tool descriptions, errors, system prompts, or procedures. It works with any rewrite workflow and does not require another skill.

Both texts must be in English. Do not use this skill to translate or judge readability, tone, or style.

## Pass 1: Mechanical check

Save the original and rewrite as UTF-8 files. Run the bundled script from the skill directory, or use its absolute path:

```bash
python3 scripts/rewrite-fidelity.py original.txt rewrite.txt
```

The script uses only the standard library and requires Python 3.8+. It checks exact literals, numbers, modality, conditions, negations, scope, bounds, comparison direction, and claim strength.

Read [references/checks.md](references/checks.md) when interpreting findings or reviewing checker limitations. It lists each category's severity and known limitations.

Useful options:

- `--json`: Return structured findings and a `result` verdict.
- `--strict`: Fail on warnings as well as errors.
- `--ignore scope,negation`: Skip checks by name prefix.
- `--selftest`: Run the built-in cases.

Errors cause exit code 1. Text output ends with `RESULT: FAIL`, `RESULT: PASS WITH WARNINGS`, or `RESULT: PASS`. Quote that line when handing the check to another skill or person.

A script PASS means no mechanical differences were found. It does not prove equivalent meaning. Always run Pass 2.

## Pass 2: Claim check

Matching counts can hide a changed relationship. "Retry unless the job is running" and "Run the job unless you retry" contain the same markers.

For each sentence in the original:

1. List its atomic claims as short lines. Each claim has one actor, one action or state, and its condition, scope, strength, and certainty.
2. Find each claim in the rewrite. Check that each condition attaches to the same action, each negation to the same verb, and each scope word to the same noun.

Then check the rewrite for claims without a source in the original. A new cause, frequency, actor, or mechanism is an added fact, even when it is probably true.

Review every finding from Pass 1. Decide whether it represents a real meaning change or harmless restructuring, and give a reason for each decision. Do not dismiss a hedge as noise: "may have failed" and "failed" make different claims.

## Report the result

When the user wants only a verdict, use:

```text
Fidelity: <PASS | CHANGES FOUND>
- <check>: <original phrase> → <rewrite phrase>. <one-sentence consequence>.
```

List only real changes. Do not list harmless restructuring unless the user requests a full audit. When describing a script PASS, say "no mechanical differences found", then report Pass 2's result.

If you find changes, offer a corrected rewrite that restores the meaning and keeps the improved style. Do not revert to the original wording without a reason.

For a full audit, add one row for each original claim, using columns `claim | found in rewrite | status (kept / changed / lost / added)`. Include added claims and all lost or added numbers, literals, modals, conditions, negations, and scope markers.

## Resources

- [scripts/rewrite-fidelity.py](scripts/rewrite-fidelity.py): Mechanical checker with built-in self-tests.
- [references/checks.md](references/checks.md): Check categories, severity rules, and limitations.
- [assets/README.md](assets/README.md): Original/rewrite examples and expected findings. Run all pairs with `sh assets/run-examples.sh`.
- [references/integration.md](references/integration.md): Optional integration with other rewrite skills, CI, or Python code.
