---
description: Diagnose what lifecycle stage a piece of work is in and route it to the right archetype
argument-hint: [feature, directory, or description of the work]
allowed-tools: Read, Glob, Grep, Bash(git log:*), Bash(git diff:*), Bash(ls:*)
---

Diagnose the lifecycle stage of: **$ARGUMENTS**

Do not start the work. Route it.

## 1. Gather evidence

- Does it exist in the codebase at all? (`Glob`, `Grep`)
- Age and churn: `git log --follow --format='%ad %s' --date=short -- <path> | head -30`
- Is it tested? Is it instrumented? Is it monitored?
- Is there an existing `docs/handoffs/<slug>.md`, and what status does it claim?
- Any TODO/FIXME/deprecated markers, or dead-looking code paths?

## 2. Answer these five questions with evidence, not vibes

1. Does anyone know whether this should exist? → if no, **prototyper**
2. Does it exist properly, or only as a spike? → if spike, **builder**
3. Is it heavier, more cluttered, or slower than the value it delivers? → **sweeper**
4. Does it work but go unloved or unused? → **grower**
5. Does real traffic depend on it not falling over? → **maintainer**

More than one can be true. Rank them.

## 3. Output

```text
## Evidence
(what the repo actually told you)

## Stage: <IDEA | SPIKED | BUILT | SWEPT | GROWING | MAINTAINED>
Confidence: high | medium | low — and what would raise it

## Route
Primary:   <archetype> — because …
Secondary: <archetype> — after the primary, because …
Not now:   <archetype> — because …

## Suggested invocation
Use the <archetype> subagent to <specific, scoped task>.

## Handoff doc
<path — or "needs creating from the archetype-team handoff template">
```

If the honest answer is that the work should be unshipped rather than advanced, say so.
