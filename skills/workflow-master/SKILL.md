---
name: workflow-master
description: >- 
  Use when designing, implement, or reviewing a harness, prompt, agent skill, agent SOP, or workflow, so the process (not the model) guarantees the result and it works the same on Opus, Sonnet, Haiku / Sol, Terra, Luna or cheaper models."
---

# Workflow Master Skill

## Core principles

**The harness decides. The model executes.**

The blueprint (the plan, broken into steps) and the inspection checklist (a pass/fail gate per step) are the product. The model is replaceable labor. If correctness depends on the model's judgment about your instructions, the design is unfinished.

**Litmus test:** the same plan, run on Opus, Sonnet and Haiku (or a cheap open model), should reach the same gated end state. The models can take different paths, but every gate must pass the same way. If a cheaper model fails, find the gate that is missing. Don't conclude you need the bigger model.

**Long is not the same as complex.** Many steps that are each "look up, do, check" is long work. Long work needs a list and gates, not intelligence. Real ambiguity is complex work, and that belongs in the planning phase.

## Two phases, kept separate

| Phase | Purpose | Model | Output |
|---|---|---|---|
| Plan / discover | Research unknowns, breaking changes, failure modes | Strongest model is fine here | A written checklist artifact (file in repo) |
| Execute | Work the checklist one step at a time | Cheapest model that passes the gates | Gated, logged state changes |

The planning phase's only deliverable is the checklist. Once it exists, execution should not need judgment. If execution keeps needing judgment, send the step back to planning.

## Plan lifecycle (definition of done first)

Decide what done looks like before any work starts, then work backwards to the steps. This is spec-driven and test-driven development applied to the whole task.

1. **Define done** as a list of commands that exit 0 when the task is finished. A sentence is not a definition of done.
2. **Run the done checks before starting. They must fail.** This proves they test something (task-level "red"). If they already pass, either there is nothing to do or the checks are too weak.
3. **Write the scope boundaries:** `out_of_scope` (what you will not touch) and `stop_if` (conditions that halt the run).
4. **Work backwards to the checklist.** Each step has `do`, `verify` and `rollback`, and moves at least one done check toward green.
5. **Execute** one step at a time. Each gate must pass before the orchestrator advances.
6. **Rerun the done checks.** All green means finished. The model saying "done" never counts.

**Re-plan, don't improvise.** If execution finds something the plan missed (an undocumented breaking change, a gate that cannot pass), the run stops. The checklist is updated in the planning phase, then the run resumes from the ledger. The executor never invents steps.

**If every step passes but done fails,** the checklist has a hole. The plan is wrong, not the model. Add the missing step in planning.

## Design rules

1. **Every step has a machine-checkable gate.** A command that exits 0 or not (`pytest`, `systemctl is-active nginx`, `curl -fsS localhost:8080/healthz`, a linter, `test -s file`). No "looks good" gates.
2. **Gate on fresh evidence.** A step can be marked done only if verification passed *after the last edit*. A green run from before more edits doesn't count. Read this from a ledger, not from the model's claim.
3. **One step per session or brief.** The brief contains: the one step, the overall goal, the completion contract and the ledger key. Nothing else.
4. **The model never picks the next step.** The orchestrator (script, chain, CI) advances. The model may mark exactly one step done.
5. **Enforce, don't persuade.** No `EXTREMELY_IMPORTANT`, no "1% rule", no tables pre-rebutting excuses. If a rule matters, make it a hook, test, linter, permission or gate. Prose instructions are hints, not guarantees.
6. **One source of truth.** No conflicting directives. A layer written to override a framework is a smell: remove the framework behavior or own it outright. Strong models silently reconcile conflicts (it looks like compliance but isn't), and cheap models fail on them visibly.
7. **Stop on failure.** A failed gate halts the chain. Escalate with the failure log to a human, or to a stronger model for a *re-plan* of that step only.
8. **State lives outside the model.** Ledger, checklist file, git. Steps are idempotent and resumable after any crash or session reset.
9. **Design for cost.** Keep the prompt prefix stable so it caches. Prefer inline execution. Use a fresh subagent only when isolation is truly needed, because a fresh context is a full-price, uncached context.
10. **Mark judgment explicitly.** If a step truly needs judgment, label it `judgment: true`, keep it small, and gate its *output* (review, diff check, test) before continuing.
11. **Define done before the steps.** Follow the plan lifecycle above. No step list is written until the done checks exist and have been seen to fail.

## Directive quality

Directive quality is not better wording. It means each instruction is precise enough for a weak model to follow and testable enough for a script to check. Persuasive phrasing ("IMPORTANT", "you MUST", "always") is a low-quality directive, because it tries to convince the model instead of constraining it.

A high-quality directive is:

1. **Atomic:** one action. Not "do X, and also make sure Y".
2. **Unambiguous:** no "appropriately", "as needed", "clean", "robust", "best practice". Name the file, the command and the expected result.
3. **Verifiable:** a command's exit code proves it was followed. A directive that cannot be checked is a hint: turn it into a gate or delete it.
4. **Single-sourced:** stated once, in one place, with nothing else in the context contradicting it.
5. **Enforced where possible:** if a hook, linter, permission or test can enforce it, the prose is documentation, not the control.
6. **Model-agnostic:** Haiku produces the same checkable result as Opus.

The blueprint is made of directives, and the inspection checklist is made of their `verify` lines. A directive without a check is where an expensive model quietly fills in its own judgment.

### Before and after

Low quality (works only if the model is smart enough to interpret it):

```markdown
IMPORTANT: Always follow TDD. Make sure tests pass and the code is clean before finishing.
```

High quality (works on any model):

```yaml
- id: add-parser-test
  do: Create tests/test_parser.py with a test for parse_line("a=1") == {"a": "1"}
  verify: "! uv run pytest tests/test_parser.py -q"   # must FAIL first (red)
- id: implement-parser
  do: Implement parse_line in src/app/parser.py
  verify: uv run pytest tests/test_parser.py -q && uv run ruff check src tests && uv run mypy src
```

"Clean" became `ruff` and `mypy`. "Follow TDD" became two steps, where the first gate requires a failing test.

### Directive lint

```bash
#!/usr/bin/env bash
# directive-lint.sh [dir]: flag vague or persuasive language in skills and SOPs
set -euo pipefail
pattern='\b(IMPORTANT|CRITICAL|MUST|NEVER|ALWAYS|ensure|appropriate(ly)?|as needed|if necessary|best practices?|clean|robust|properly|try to|should)\b'
if grep -rnEi --include='*.md' "$pattern" "${1:-.}"; then
  echo "Each hit needs a gate, a concrete value, or deletion." >&2
  exit 1
fi
echo "No vague directives found."
```

Not every hit is wrong. "NEVER force-push main" is fine when branch protection backs it up. For each hit, ask: what checks this?

## Review checklist (run against any harness, skill, SOP or prompt)

- [ ] Can every step be verified by a command's exit code?
- [ ] Is "done" decided by fresh verification, not by the model saying so?
- [ ] Does the orchestrator, not the model, choose what runs next?
- [ ] Is each brief limited to one step plus its contract?
- [ ] Are the important rules enforced by tooling rather than emphatic prose?
- [ ] Are there conflicting or overlapping instructions (framework + override)?
- [ ] Does a failed gate halt progress?
- [ ] Can the process resume from the ledger after a reset?
- [ ] Is the prompt prefix stable (cache-friendly)? Are subagents justified?
- [ ] Has it been run on at least two model tiers with identical gate results?
- [ ] Was the definition of done written as commands before the steps, and seen to fail first?
- [ ] Are `out_of_scope`, `stop_if` and per-step `rollback` written down?
- [ ] Does a plan gap trigger a stop and re-plan, rather than the executor improvising?
- [ ] Is every directive atomic, unambiguous and backed by a check (directive lint clean or each hit justified)?

For every unchecked box, name the fix (a hook, a gate, a split step, a removed directive).

## Example: checklist format

```yaml
# plans/requests-to-httpx.yaml (written in the planning phase)
goal: Replace requests with httpx in a Python project, with no behavior change

done:                       # definition of done, written FIRST; must fail before work starts
  - "! grep -rnE '^[[:space:]]*(import requests|from requests)' src tests"
  - "! grep -qE '^[[:space:]]*\"requests([<>=~! \\[]|\")' pyproject.toml"
  - uv run pytest -q
  - uv run ruff check . && uv run mypy src

out_of_scope:
  - Switching any code to async
  - Changing public function signatures
  - Upgrading other dependencies

stop_if:
  - a test that passed on the baseline now fails and the step's gate cannot fix it
  - a module cannot be migrated without going async

steps:
  - id: baseline
    do: git switch -c migrate-httpx
    verify: git rev-parse --abbrev-ref HEAD | grep -qx migrate-httpx && uv run pytest -q
    rollback: git switch - && git branch -D migrate-httpx
  - id: add-httpx
    do: uv add httpx
    verify: uv run python -c "import httpx"
    rollback: uv remove httpx
  - id: migrate-client
    do: >-
      In src/app/client.py replace requests with httpx: requests.Session -> httpx.Client,
      requests.get/post -> client.get/post, pass timeout=10 explicitly, and pass
      follow_redirects=True on every call (httpx does not follow redirects by default).
    verify: "! grep -qE '\\brequests\\b' src/app/client.py && uv run pytest tests/test_client.py -q"
    rollback: git checkout -- src/app/client.py
  # ...one step per module that imports requests
  - id: remove-requests
    do: uv remove requests
    verify: "! grep -qE '^[[:space:]]*\"requests([<>=~! \\[]|\")' pyproject.toml && uv run pytest -q"
    rollback: uv add requests
```

The `migrate-client` directive spells out the one behavior difference that would otherwise need judgment (redirects). A cheap model doesn't have to know httpx's defaults, because the plan already decided.

## Example: plan runner

Enforces the lifecycle: done must fail first, every step is gated, and the run finishes only when done passes.

```bash
#!/usr/bin/env bash
# run-plan.sh <plan.yaml>: requires yq; EXECUTOR is the command that works one step
set -euo pipefail
plan="$1"
: "${EXECUTOR:?set EXECUTOR to the command that runs one step, called as: \$EXECUTOR <plan> <step-id>}"
mkdir -p .harness

run_checks() {
  local c
  while IFS= read -r -d '' c; do
    bash -c "$c" || return 1
  done < <(yq -0 -r '.done[]' "$plan")
}

if [[ ! -s .harness/done ]] && run_checks; then
  echo "Definition of done already passes: nothing to do, or the checks are too weak" >&2
  exit 1
fi

while IFS= read -r id; do
  grep -qx "$id" .harness/done 2>/dev/null && continue        # resumable
  echo ">> $id"
  "$EXECUTOR" "$plan" "$id"
  verify=$(yq -r ".steps[] | select(.id == \"$id\") | .verify" "$plan")
  if ! bash -c "$verify"; then
    echo "GATE FAILED: $id. Stop and re-plan." >&2
    exit 1
  fi
  echo "$id" >> .harness/done
done < <(yq -r '.steps[].id' "$plan")

if run_checks; then
  echo "DONE: all definition-of-done checks pass"
else
  echo "All steps passed but done failed: the plan is missing a step" >&2
  exit 1
fi
```

## Example: fresh-evidence gate

```bash
#!/usr/bin/env bash
# gate.sh <step-id>: allow marking done only if verify passed after the last edit
set -euo pipefail
step="$1"
ledger=".harness/ledger.tsv"   # columns: epoch  step  kind(edit|verify)  exit

last_edit=$(awk -F'\t' -v s="$step" '$2==s && $3=="edit"{t=$1} END{print t+0}' "$ledger")
last_ok=$(awk -F'\t' -v s="$step" '$2==s && $3=="verify" && $4==0{t=$1} END{print t+0}' "$ledger")

if (( last_ok > 0 && last_ok >= last_edit )); then
  printf '%s\tdone\n' "$step" >> .harness/state.tsv
else
  echo "REFUSED: no passing verify for '$step' since last edit" >&2
  exit 1
fi
```

## Example: cross-model check

```bash
# Run the same step brief on each tier in separate worktrees, then compare gate results.
for m in haiku sonnet opus; do
  git worktree add -f "../wt-$m" HEAD
  (cd "../wt-$m" && claude -p --model "$m" "$(cat .harness/brief.md)" \
     && bash -c "$(yq -r '.steps[0].verify' plans/plan.yaml)"; echo "$m exit=$?")
done
```

Any tier that fails points to a missing gate, an ambiguous step, or a conflicting directive. Fix the harness, then rerun.

## Anti-patterns

- Crediting a framework for results that a strong model produced by quietly ignoring or reconciling it.
- "It works on Opus" used as acceptance criteria.
- Persuasion-engineered prompts in place of enforcement.
- Spawning subagents by default.
- Letting the model decide when it is finished.
- Mixing discovery and execution in one session.
- Writing steps before the definition of done, or using done checks that were never seen to fail.
- The executor adding unplanned steps instead of stopping for a re-plan.
- Vague or emphatic directives ("ensure it's clean", "IMPORTANT") with no check behind them.
