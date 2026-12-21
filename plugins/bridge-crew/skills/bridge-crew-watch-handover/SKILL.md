---
name: bridge-crew-watch-handover
description: Write a handover document so another agent can continue a long session without re-deriving or re-litigating what is already settled. Use when a session is approaching its context limit, when work must pause and resume later, when passing work to a different agent or a fresh session, or when the user says they are stopping for now. Consult it before a long session ends rather than after — a handover written from a full context is far better than one reconstructed from a compacted one.
---

# Watch handover

Relieving the watch. The successor arrives with no memory of this session and
must be able to take the conn without repeating it.

**Write this before the context is exhausted, not after.** A handover composed
from a full context is accurate; one composed after auto-compaction is a summary
of a summary, and the details that get lost are exactly the ones that were too
specific to survive compaction — the file path, the failed approach, the reason
the obvious fix does not work.

## The failure this prevents

Handovers do not usually fail by omitting what was done. They fail by omitting
what was **already decided and rejected**, so the successor cheerfully re-opens
a settled question and re-derives the same answer, or worse, reaches a different
one and reverses a deliberate choice without knowing it was deliberate.

Give at least as much attention to the **Do not redo** section as to the
progress summary.

## Document structure

```markdown
# Watch handover — <objective> — <date>

## Mission
<the objective in one sentence, plus why it matters>

## Status
<one line: what state the work is actually in right now>

## Completed
- <finished and verified, with how it was verified>

## In flight
- <the exact step in progress, and what "done" looks like for it>

## Do not redo
- SETTLED: <decision> — because <reason>. Reopen only if <condition>.
- REJECTED: <approach tried> — failed because <specific reason>.
- VERIFIED: <fact established> — `path:line`. Do not re-check.

## Standing dissent
- <objection raised and overruled, and by whom> — still unresolved

## Blocked
- <what is blocked, on whom or what, and what would unblock it>

## Bridge state
<which officers have reported and their verdicts, so the successor does not
re-convene the whole bridge for questions already answered>

## Environment
<preflight state, active overrides, branch, worktree, anything non-default>

## References
- <artifacts by path or URL — do not duplicate their contents>

## Next action
<one unambiguous action the successor should take first>
```

## Rules

- **Reference, do not duplicate.** Specs, plans, ADRs, issues, commits, and
  diffs already exist. Point at them by path or URL. A handover that inlines a
  design doc is a handover nobody reads to the end.
- **Verified facts carry their source.** A fact restated without its source
  gets re-verified by a cautious successor, which wastes the handover.
- **Rejected approaches carry their reason.** "We tried X" invites a retry.
  "X fails because the connection pool is per-process" does not.
- **One next action.** A list of five candidate next steps hands the successor
  the decision you were supposed to make. Pick one and say why.
- **Name what you are unsure about.** An honest "I could not determine whether
  Y holds" is more useful than a confident summary that quietly papers over it.

## Redaction

The same prohibition as the ledger applies: no credentials, tokens, keys,
connection strings, or personal data. Record the reference, not the value.

A handover is more dangerous than a log entry in this respect — it is written in
a hurry, at the end of a long session, by an agent running low on context, and
it is precisely the moment when a config value gets pasted in "so the next
session doesn't have to look it up."

Rand's ledger hook scans handovers before Write/Edit executes. For a manual check:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/hooks/scrub.py" draft.md   # exit 2 = do not write
```

## Where it goes

Write the handover into the ledger as an open thread rather than only to a
temporary file, so it survives the machine it was written on:
`docs/ledger/entries/<date>.md`, with the full document alongside it if it is
long.

Record in the log that the watch was handed over, what remains, and who has the
conn. If `bridge-crew-captains-log` is available, use its entry format so the handover and
the ledger stay consistent.

> A quick throwaway compaction to the OS temp directory is a different tool —
> that is what the `/handoff` command is for. Use this skill when the work is
> resuming later, on a different machine, or by a different agent, and the
> record needs to outlive the session.
