---
description: Close out the current archetype's pass and hand the work to the next one
argument-hint: [slug] [next-archetype]
allowed-tools: Read, Write, Edit, Glob, Grep, Bash(git status:*), Bash(git diff:*), Bash(git log:*)
---

Perform a handoff for: **$ARGUMENTS**

## Steps

1. Open `docs/handoffs/<slug>.md`. If it doesn't exist, create it from
   the handoff template in the `archetype-team` skill (`assets/handoff-template.md`) and reconstruct the history from git as best you can,
   marking reconstructed entries as such.

2. Summarise what actually changed in this pass — read `git diff` and `git status`,
   don't rely on what the previous agent claimed.

3. **Run the exit gate for the outgoing archetype.** Fail the handoff if it doesn't pass:

   | Outgoing   | Must be true to hand off                                                                                     |
   | ---------- | ------------------------------------------------------------------------------------------------------------ |
   | prototyper | ≥3 distinct approaches, all under `spikes/`, nothing written to production paths, explicit KILL/KEEP/PROMOTE |
   | builder    | Definition-of-done checklist filled with ✅/❌, tests pass, rollback documented, shortcuts recorded          |
   | sweeper    | Net line count negative, test suite green before and after, perf claims backed by before/after numbers       |
   | grower     | Every shipped change has a written hypothesis, a flag, and a named metric; failed hypotheses recorded        |
   | maintainer | Risk register updated, every accepted risk has an owner and an expiry date                                   |

4. Append the stage-log section to the handoff doc and bump `status` and
   `last_touched`. Advance exactly one step, or move to `UNSHIPPED`.

5. Carry the debt ledger forward. Add anything this pass introduced. Flag any accepted
   risk whose expiry date has passed.

6. Write the incoming archetype a short brief: the three things they most need to know,
   and the one trap they will otherwise walk into.

## Output

```text
## Exit gate: PASS | FAIL
(if FAIL: exactly what is missing, and stop here)

## Pass summary
(what changed, from the diff)

## Status: <old> → <new>

## Brief for the <next-archetype>
1.
2.
3.
Trap to avoid:

## Debt carried forward
| Item | Introduced by | Cost if ignored | Expires |

## Next invocation
Use the <next-archetype> subagent to <scoped task>.
```
