---
name: bridge-crew-captains-log
description: The ship's central ledger — a chronological record of sessions, findings, decisions and dissent, lessons learned, verified identifiers, and completed work, with mandatory redaction of secrets and PII. Use this whenever recording what happened in a session, closing out a task, noting a lesson or a gotcha, recording a verified identifier such as a commit or ticket reference, or reading back what was previously established. Consult it at the start of substantial work to check what is already known, and at the end to record what was learned — do not rely on the conversation alone to carry knowledge forward.
---

# Captain's log

The durable record of what this crew has done, learned, and decided. The
conversation is lost at the end of the session; this is not.

## Who writes

**Only the yeoman writes to the log.** Officers report; the yeoman records.

This is not ceremony. Background subagents run concurrently and storage is
last-write-wins, so multiple officers appending to one ledger silently lose
entries. A single writer per session removes that race. Separate sessions must
serialize ledger writes; a shared agent name does not provide a file lock.

If you are not the yeoman, do not edit ledger files. Produce your findings in
your own output contract and let them be recorded.

## Layout

```text
docs/ledger/
├── INDEX.md                 curated rollup: open threads, standing lessons, identifiers
└── entries/
    └── 2026-08-24.md        one file per day, appended
```

One file per day keeps the ledger readable in a diff. It does not isolate
concurrent sessions: both the daily file and `INDEX.md` can collide.

**`INDEX.md` is curated, not appended.** Update it on every write: promote
lessons that recur, close threads that resolved, and remove identifiers that
have gone stale. An index that only grows stops being read.

## Entry format

Multiple sessions in one day become separate `##` sections in that day's file.

```markdown
## 14:20 — Session <id> — <objective in one line>

### Completed
- <what was actually finished, not what was attempted>

### Findings
- [VERIFIED] <claim> — `path/to/file.py:142`
- [INFERRED] <claim> — from the two findings above
- [UNVERIFIED] <claim> — asserted in the README, not checked
- [ABSENT] <what was searched for and not found, and where>

### Decisions and dissent
- DECIDED: <what> — reversible by <how>
- DISSENT (chekov): <the objection, at full strength> — overruled because <why>

### Verified identifiers
| Kind | Value | Verified how | When |
|---|---|---|---|
| commit | `4f3a9c1` | `git log` on main | 2026-08-24 |
| ticket | OPS-1193 | linked in PR #482 | 2026-08-24 |

### Lessons
- <what would have saved time if known at the start>

### Open threads
- <what is unresolved, and what the next step would be>
```

Confidence labels follow `bridge-crew-evidence-standards`. An unlabelled finding reads as
VERIFIED to whoever comes next, which is how an assumption becomes a fact.

**Record dissent even when it was overruled** — especially then. A log that
contains only decisions that worked out is a log nobody can learn from, and when
an overruled objection turns out to have been right, that entry is the most
valuable thing in the ledger.

## Verified identifiers

An identifier is recorded only with **how it was verified**. An identifier
without that is a rumour with a table row.

Permitted: commit SHAs, image digests, PR and issue numbers, ticket references,
package versions, file paths, service and unit names, config *key names*,
secret-store *paths*, public endpoint hostnames.

## Redaction

**Never record a value that grants access or identifies a person.**

The rule that resolves nearly every case: **record the reference, not the
value.**

| Do not record | Record instead |
|---|---|
| The API key | Where it lives: `vault path secret/ci/deploy-key` |
| The customer's name or email | The ticket reference |
| A connection string with a password | The service name and the config key |
| The contents of a leaked credential | That it was rotated, and which one |
| An employee's details | Their role, or nothing |

This holds even when the secret is already compromised, already rotated, or
seems harmless. The ledger is durable, shared, and frequently committed to
version control — it is the worst place in the system for a secret to come to
rest.

### The gate

Rand's Write/Edit hook scans the complete prospective entry and index before
each write. Rand has no Bash and can write only inside `docs/ledger/`.
The hook rejects aliases, ambiguous edits, and scanner failures. It uses no
allow file and does not honor `scrub:ignore` markers.

For a manual check, the installer resolves this command to the installed scanner:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/hooks/scrub.py" draft-entry.md           # exit 2 = do not write
python3 "${CLAUDE_PLUGIN_ROOT}/hooks/scrub.py" draft.md --redact        # emit a redacted version
```

Exit codes: `0` clean, `1` warnings only, `2` blocking — credentials or PII
present, do not write. Read and decode errors also return `2`.
Only exits `0` and `1` permit a write after reviewing warnings. If the command
is missing or returns another status, stop without writing unscanned text.

On a blocking finding, **rewrite the entry to reference rather than reproduce**.
Do not simply run `--redact` and move on: `[REDACTED: AWS access key id]` in the
ledger records that something was there without recording anything useful.
Redaction is the safety net, not the method.

The scrubber never echoes a matched value — findings report line number,
category, and a masked preview only. A scrubber that prints the secret it found
has leaked it a second time.

False positives go in an allow file rather than being worked around:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/hooks/scrub.py" entry.md --allow .scrubignore
```

Manual checks can skip a line with `scrub:ignore` or allow specific literals.
Those exceptions do not apply to Rand's enforced write gate.

## Reading the log

Consult `INDEX.md` before starting substantial work. Check open threads for
work already in flight, standing lessons for known traps, and the identifier
table for references already established. Re-deriving something the ledger
already records is the specific waste this exists to prevent.
