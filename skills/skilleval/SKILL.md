---
name: skilleval
description: Evaluates and improves an Agent Skill with the skilleval CLI. Runs static checks, a security and licence scan, evals against a baseline, trigger and routing accuracy, and a gated loop that edits the skill, measures it, and keeps or reverts each change. Use when asked to test, evaluate, benchmark, audit, improve, optimize or fix a skill or its SKILL.md description, when a skill does not load when it should or loads when it should not, when two skills collide, or before publishing a skill, even if skilleval is not named.
compatibility: Needs the skilleval binary on PATH, jq, and for anything beyond static checks an agent CLI (claude, codex, pi, kiro-cli or fx) or Amazon Bedrock access.
---

# SkillEval Skill

`skilleval` measures a skill. Its exit code is the verdict: `0` passed, `1` a quality gate failed, `2` the command or an input file is wrong. Decide from exit codes and report files, never from how a result reads. An edit is an improvement only when a measurement says so.

## Pick the job

| The user wants | Do |
|---|---|
| A check before publishing, or "is this skill OK?" | Step 1, then report |
| Better output from the skill | Steps 1 to 5 |
| The skill to load at the right times | Steps 1 and 6 |
| Two skills to stop colliding | Steps 1 and 7 |

## Setup

```sh
SKILL=path/to/the-skill                 # the directory that holds SKILL.md
NAME=$(basename "$SKILL")
WS="${SKILL%/}-workspace"               # skilleval writes iterations here
mkdir -p "$WS/snapshots"
skilleval --version && skilleval harnesses
```

Choose the agent and the judge once, in the environment, so every later command uses the same ones:

```sh
export SKILLEVAL_HARNESS=claude         # an installed harness from 'skilleval harnesses'
export SKILLEVAL_JUDGE=claude           # grades plain-text assertions; 'none' skips them
```

Stop and ask the user when no harness is installed, when a run fails with an authentication error, or when `skilleval` is missing. Static checks (step 1) need none of these.

Runs cost tokens. One `run` starts `evals x trials x 2` agent sessions. Before the first run, tell the user that number.

## 1. Static gates

```sh
skilleval lint "$SKILL"                 # spec, links, placeholders
skilleval scan "$SKILL"                 # injection, exfiltration, secrets, risky commands
skilleval license "$SKILL"              # licence evidence
```

Fix every `lint` error and every `scan` finding at `high` or above before measuring anything; a skill that fails here is not worth a paid run. Fix a finding by changing the skill. Add a `skilleval-allow:` waiver only when the user approves that specific finding. `lint` findings marked `info` are advice: report them, but do not block on them.

## 2. Evals you can trust

```sh
test -f "$SKILL/evals/evals.json" || skilleval init "$SKILL"
skilleval validate "$SKILL"             # lists every problem in one pass
skilleval calibrate "$SKILL"            # only when evals have a "reference"
```

- No evals yet: write 3 to 5 in `evals/evals.json`, each a prompt a real user would type with assertions that pass only when the work is right. `skilleval schema` prints the format. `skilleval generate "$SKILL"` drafts a set; read the draft before using it.
- `calibrate` verdict `broken`: the assertion fails on a correct result. Fix the assertion now. `vacuous`: it passes on an empty result; replace it unless it forbids something.
- Show new or changed evals to the user before the loop starts. They define what "better" means.

Then freeze them:

```sh
cp -R "$SKILL/evals" "$WS/evals.frozen"
```

From here to the end of step 5 the evals do not change. Editing an assertion so that it passes makes the number go up while the skill stays the same.

## 3. Baseline and target

```sh
skilleval run "$SKILL" --preset smoke --min-pass-rate 0.9 --min-delta 0.1
```

This is the definition of done: with-skill pass rate of at least 0.9, and at least 0.1 above the same agent without the skill. Use the user's targets when they give any.

- Exit `0`: the skill already meets the target. Report the numbers and stop; do not edit.
- Exit `1`: there is something to improve. Continue.

Read the result:

```sh
IT=$(ls -dt "$WS"/iteration-* | head -1)   # the newest iteration
jq '.run_summary' "$IT/benchmark.json"
jq -r '.assertions[] | select(.pattern != "skill_adds_value") | "\(.pattern)\t\(.eval_name)\t\(.text)"' "$IT/benchmark.json"
```

| Pattern | Meaning | Action |
|---|---|---|
| `always_fails` | Fails with and without the skill | The skill does not teach this. Best target |
| `skill_hurts` | Passes without the skill, fails with it | An instruction misleads. Find and remove it |
| `flaky` | Passes on some trials | Make the instruction more exact; if still flaky, raise trials |
| `non_discriminating` | Passes with and without | The skill adds nothing here. Leave it |
| `neutral`, `skill_adds_value` | Working | Leave it |

Then read the notes: `jq -r '.notes[]' "$IT/benchmark.json"`. A "does not beat" note means the evals test what the agent already does; write evals from tasks the baseline fails. A `navigation:` note names skill files that no run opened, or only skimmed: say in `SKILL.md` when to read them, or add a table of contents.

When the skill must work on several models, run `skilleval run "$SKILL" --models <a>,<b>` once and read `"$WS/models/comparison.md"`. An eval that passes on one model and fails on another needs more explicit instructions for the weaker model.

## 4. The loop

Repeat at most 5 times. Stop early after 2 rejected edits in a row. `N` is the iteration number, starting at 1.

**a. Snapshot** the last accepted version. It is the rollback point and the baseline to beat. The copy keeps the directory name, because a skill's directory has to match its `name`.

```sh
SNAP="$WS/snapshots/v$N/$NAME" && mkdir -p "$WS/snapshots/v$N" && cp -R "$SKILL" "$SNAP"
```

**b. Diagnose one failure.** Take the first `skill_hurts` row, else the first `always_fails`, else the first `flaky`. Open a run where it failed and read what the agent did:

```sh
RUN="$IT/eval-<eval_name>/with_skill/run-1"
jq '.assertion_results[] | select(.passed == false)' "$RUN/grading.json"
less "$RUN/transcript.jsonl"            # what it read, ran and wrote
```

Write one line in `$WS/loop-log.md`: the assertion, what the agent did instead, and the instruction you will change.

**c. Make one edit** to `SKILL.md` (or one file it references) that addresses that line. State the rule the failure shows, not the eval's own wording: an instruction that only fits the test prompt overfits. One edit per iteration, so the measurement belongs to it.

**d. Re-check the gates** that the edit could have broken:

```sh
diff -r "$SKILL/evals" "$WS/evals.frozen" && skilleval lint "$SKILL" && skilleval scan "$SKILL"
```

**e. Measure** the edit against the snapshot, in the same run, on the same evals:

```sh
skilleval run "$SKILL" --baseline "$SNAP" --preset smoke --min-delta 0.05 \
  && IT=$(ls -dt "$WS"/iteration-* | head -1) \
  && jq -e '[.assertions[] | select(.pattern == "skill_hurts")] | length == 0' "$IT/benchmark.json"
```

Here "baseline" is the previous version, so `skill_hurts` means the edit broke something that worked.

**f. Keep or revert**, by the exit code of (d) and (e) alone:

- Both `0`: keep the edit. Append `accepted` and the delta to the log line.
- Anything else: revert, and append `rejected` and the reason.

```sh
cp -R "$SNAP/." "$SKILL/"               # revert; also delete any file the edit added
```

**g. Check done** after each accepted edit: run the step 3 command again. Exit `0` ends the loop.

## 5. Confirm

Five trials is a quick signal, not proof. Confirm the final version against the original once, with more trials:

```sh
skilleval run "$SKILL" --baseline "$WS/snapshots/v1/$NAME" --preset reliable --min-delta 0.05
```

Exit `1` means the gain did not hold. Say so in the report and ask the user whether to keep the changes; `snapshots/v1` holds the untouched original.

## 6. Triggering

```sh
skilleval trigger "$SKILL" --min-f1 0.8
```

It needs `evals/triggers.json` with queries that should load the skill and near-miss queries that should not. On exit `1`, ask for a rewrite of the description:

```sh
skilleval optimize "$SKILL"             # writes a proposal; changes nothing in the skill
```

Show the user the original, the proposal and the held-out scores. Add `--apply` only when the user asked for automatic edits; it keeps `SKILL.md.bak`. Then run the `trigger` gate again.

## 7. Collisions

```sh
skilleval overlap path/to/skills                        # free: shared description vocabulary
skilleval route path/to/skills --cases routing.json --max-collisions 0
```

`routing.json` is a list of `{"query": "...", "expected": "skill-name"}`; `null` means no skill, a list means a handoff in that order. For each collision, sharpen the description of the skill that should have won by naming what it is for, then repeat the gate. To rewrite with the neighbours installed: `skilleval optimize "$SKILL" --competitor path/to/skills`.

## Stop instead of improvising

- The evals look wrong or too easy in the middle of the loop: stop, tell the user, and restart from step 2 with new evals and a new baseline.
- A gate cannot pass after 2 attempts: revert to the snapshot and report what you tried.
- Not part of this job: editing other skills, loosening assertions, adding scan waivers, or passing flags that widen what the agent under test may do.

## Report

```
Skill: <name>   Target: pass rate >= 0.9, delta >= 0.1
                 before    after
With skill       0.55      0.90
Without skill    0.40      0.40
Trigger F1       0.67      0.86      (if measured)
Accepted edits:  <n> of <tried>      one line each: what changed, which assertion it fixed
Rejected edits:  one line each, with the reason
Confirmed with:  <trials> trials against the original (exit 0 | 1)
Not measured:    <for example: assertions skipped without a judge, routing>
Files:           <workspace>/iteration-<n>/report.html, <workspace>/loop-log.md
```

Give the numbers from `benchmark.json`, not an impression. When the target was not met, say that first.
