---
description: Get all five archetypes' perspectives on one decision, then reconcile the disagreements
argument-hint: [the decision, proposal, or diff under review]
---

Convene a roundtable on: **$ARGUMENTS**

Delegate to all five subagents **in parallel** (one message, five Task calls), each in
read-only advisory mode — nobody changes code during a roundtable.

Give each the same question and ask for at most 150 words:

- **prototyper** — is there a cheaper way to learn this before committing? What's the
  spike that would make this decision obvious?
- **builder** — what does making this real actually cost, and what breaks at 10x?
- **sweeper** — what does this add that we'll later have to delete? What could we
  remove instead of adding?
- **grower** — what user-visible number does this move, and how would we know?
- **maintainer** — what does this cost forever? What's the failure mode at 3am and the
  rollback path?

## Then reconcile — this is the part that matters

Do not just concatenate the five answers.

```text
## The decision
(restated in one sentence)

## Where they agree
(consensus is weak evidence — note it, don't lean on it)

## Where they conflict
| Tension | Archetype A says | Archetype B says | What resolves it |
```

The productive conflicts are usually:

- **Prototyper vs Builder** — learn more first, or commit now?
- **Builder vs Sweeper** — build the abstraction, or wait for the third case?
- **Grower vs Maintainer** — ship the experiment, or protect the error budget?
- **Sweeper vs Grower** — delete the underused feature, or grow it?

For each conflict, state **what evidence would settle it**, not who is right.

```text
## Recommendation
Do / Don't / Do a smaller version first — one sentence of reasoning

## The one thing that would change this recommendation
```

Deadlock is an acceptable outcome. If the archetypes genuinely disagree and no cheap
evidence resolves it, say so and name the smallest experiment that would.
