# Bridge Crew: NCC-1701

A roster of agents modeled on the original series bridge crew,
plus summonable specialists. Every persona encodes a distinct **failure mode it
guards against**. Flavor that doesn't cash out as a constraint isn't in here.

## Overview

The design premise: Kirk/Spock/McCoy was written as one mind split into arguing
parts. That's what a multi-agent system is actually for — forcing structured
dissent before commitment, so one confident-but-wrong first instinct doesn't
become the plan.

## Bridge crew

Division colors map to the `color` frontmatter field, so you can see which
department is speaking in the transcript.

| Agent          | Division         | Function                                                                         | Guards against                                                                             |
| -------------- | ---------------- | -------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------ |
| `captain-kirk` | Command (gold)   | Orchestrator. Decomposes, delegates, runs the briefing, decides. Writes nothing. | Drift from the objective; premature commitment; accepting a rigged framing                 |
| `computer`     | — (cyan)         | Retrieval only. Locates evidence with provenance, reaches no conclusions.        | Judgment agents burning context on grep output                                             |
| `spock`        | Sciences (blue)  | Evaluates gathered evidence and audits reasoning. Reports numeric probability.   | Unsourced claims; valid-sounding arguments built on sand; silently filtered evidence       |
| `mccoy`        | Sciences (blue)  | Human cost and scope refusal. The anti-Spock check.                              | Technically correct, operationally inhumane                                                |
| `scotty`       | Operations (red) | Implementation, estimation, capacity, rollback.                                  | Designs that don't survive production; fantasy timelines                                   |
| `uhura`        | Operations (red) | Intent decoding inbound, legibility outbound.                                    | Solving the wrong problem correctly; unreadable output                                     |
| `sulu`         | Command (gold)   | Sequencing and execution. Reports drift.                                         | Plans that quietly wander off course                                                       |
| `chekov`       | Command (gold)   | Threat assessment, blast radius, reversibility. Holds a veto.                    | Unconsidered attack and failure paths; hand-rolled security                                |
| `rand`         | Operations (red) | Sole writer of the ledger. Records outcomes, identifiers, dissent, handovers.    | Knowledge dying with the session; secrets reaching durable storage; lost concurrent writes |

## Summonable specialists

Not staffed by default. `captain-kirk` calls them, or you @-mention them directly.

| Agent                 | Summon when                                                                                       |
| --------------------- | ------------------------------------------------------------------------------------------------- |
| `khan`                | The plan is agreed and about to ship. Attacks the assumption nobody stated.                       |
| `mudd`                | Evaluating a vendor, dependency, framework, or benchmark claim. Separates pitch from merchandise. |
| `sarek`               | Kickoff, or a sunk-cost moment. Interrogates whether the objective is right at all.               |
| `guardian-of-forever` | Migration, refactor, schema change, deletion. Traces what cannot be put back.                     |
| `mirror-spock`        | Designing incentives, defaults, pricing, retention. Identical logic, inverted objective.          |

---

## Install

This is a Claude Code plugin. The portable part (`plugin.json` and the
`bridge-crew-*` skills) follows Agent Plugins; the agents and guard hooks are
Claude Code only.

```bash
/plugin marketplace add thimslugga/agent-plugins
/plugin install bridge-crew@agent-plugins
```

For a local checkout, run `claude --plugin-dir /path/to/bridge-crew`.
Uninstall with `/plugin uninstall bridge-crew`. The plugin never touches
`docs/ledger/`.

Agents are namespaced `bridge-crew:<name>`, for example
`claude --agent bridge-crew:captain-kirk`. Kirk's `Agent(...)` allowlist lists
both the bare and namespaced names; the namespaced form is untested.

### Guards

Plugin subagents ignore `hooks` in their frontmatter, so the guards live in
`hooks/hooks.json`. One `PreToolUse` hook on `Bash|Write|Edit` runs
`hooks/guard_dispatch.py`, which reads `agent_type` from the hook input:

| `agent_type`                                | Guard                         |
| ------------------------------------------- | ----------------------------- |
| `chekov`, `computer`, `guardian-of-forever` | `readonly_bash.py`            |
| `rand`                                      | `ledger_guard.py`             |
| anything else, including the main session   | none; the call passes through |

A plugin prefix on `agent_type` (`bridge-crew:rand`) is ignored. Unreadable hook
input blocks. The dispatcher covers only the four listed agents: if Claude Code
did not send `agent_type`, their guards would not apply. This is untested against
a live session; run `just test-e2e` to check it.

`hooks/hooks.json` also registers the `SessionStart` preflight. These hooks are
not part of the Agent Plugins portable core.

Claude Code scans `agents/` recursively, so `specialists/` is preserved as a
subfolder without affecting how agents are named or invoked — identity comes
only from the `name` field.

`prime-directive.md` has no `name` in its frontmatter. Claude Code treats a file
without a `name` as documentation and skips loading it, so the canonical
directive lives safely alongside the crew.

## Usage

```bash
# Ordinary session — Claude routes to officers by their descriptions
claude

# Run the whole session as the Captain (recommended)
claude --agent bridge-crew:captain-kirk
```

A briefing invokes several agents, and each invocation consumes tokens on its
selected model. Total cost depends on the task, retrieved material, and retries.
For a small task, invoke the responsible officer directly to skip Kirk's briefing.
Kirk also has a small-task exception for bounded checks and routine reversible
edits in one file. Security, production, data-model, and irreversible changes
still require the full briefing.

Running as `--agent captain-kirk` matters: the `Agent(type)` allowlist in the `tools`
field only takes effect for an agent running as the main thread. As a nested
subagent, Kirk can still delegate, but the type restriction is ignored.

Explicit invocation, escalating from suggestion to guarantee:

```text
Have spock verify the retry logic claims in the design doc
@"chekov (agent)" assess the deploy before I run it
Use the guardian-of-forever agent on this schema migration
```

Make Kirk the project default in `.claude/settings.json`:

```json
{
  "agent": "bridge-crew:captain-kirk"
}
```

If an existing default-agent setting names `kirk`, change it to `bridge-crew:captain-kirk`.

## Protocols

**Bridge briefing.** Kirk cannot commit until two officers have reported and one
has dissented. Unanimity is a warning sign, not a green light — it triggers a
summon to `chekov` or `sarek` to find the objection.

**Prime Directive.** Six general orders, physically present in every agent file
between marker comments. Subagent files don't support includes, so
`tools/sync_prime_directive.py` maintains them from a single source:

```bash
python3 tools/sync_prime_directive.py            # push to all agents
python3 tools/sync_prime_directive.py --check    # CI drift check, exits 1 if stale
python3 tools/sync_prime_directive.py -d ~/.claude/agents
```

Wire `--check` into a pre-commit hook if the crew is in version control.

**General Order 24.** No irreversible action without explicit confirmation and a
stated rollback path. If you can't say how to undo it, you may not do it.

**Kobayashi Maru clause.** When a problem arrives as a forced choice between two
bad options, Kirk must state the third option — or state explicitly why the test
is rigged — before picking either horn.

**Rank equals permissions.** Tool permissions separate advisors from writers.
Bash-holding advisors also carry a command guard.

| Tier           | Agents                                      | Tools                                                                                        |
| -------------- | ------------------------------------------- | -------------------------------------------------------------------------------------------- |
| Command        | `captain-kirk`                              | `Agent` (crew allowlist), messaging, `AskUserQuestion`, task tools, read — no write, no bash |
| Advisory       | `spock`, `mccoy`, `chekov`, all specialists | Read and audit only                                                                          |
| Line officers  | `scotty`, `sulu`                            | Read, write, edit, bash                                                                      |
| Communications | `uhura`                                     | Read, write, edit; no bash                                                                   |
| Yeoman         | `rand`                                      | Read, guarded ledger write/edit; no bash                                                     |

`chekov`, `computer` and `guardian-of-forever` carry a `PreToolUse` hook in their
frontmatter. `hooks/readonly_bash.py` accepts only listed commands and exact
options. It rejects unknown options, `uniq` output operands, date-setting operands, shell expansions,
redirections, and execution-capable tools such as `fd`, `ugrep`, and `ast-grep`.
Quoted search patterns such as `find . -name '*.md'` remain supported.
Ripgrep requires `rg --no-config`; systemctl requires `--no-pager`.

Git queries require the fixed prefix and helper-disabling options shown here:

```bash
git --no-pager --no-optional-locks --no-lazy-fetch -c core.fsmonitor=false -c format.pretty=medium log --no-show-signature --no-ext-diff --no-textconv --submodule=short --oneline
git --no-pager --no-optional-locks --no-lazy-fetch -c core.fsmonitor=false -c format.pretty=medium diff --no-ext-diff --no-textconv --submodule=short --cached
```

Git must support `--no-lazy-fetch`. The guard rejects working-tree status,
blame, and diffs because repository settings can launch conversion helpers.
Ask a line officer for those checks. Custom Git formats and configuration
overrides are also rejected. The allowlist lives in `hooks/readonly_bash.py`.
This command filter assumes trusted executables and shell startup configuration;
it does not provide an operating-system sandbox.

Malformed input blocks. The hook command ends in `|| exit 2`, so a missing
script also blocks.

Read-only file access does not ensure confidentiality. An advisor with Read and
WebFetch can send file contents in a URL; WebSearch can send them in a query.
The Bash filter does not restrict either tool. For a project with sensitive
files, configure Claude Code's native permissions, for example:

```json
{
  "permissions": {
    "deny": ["WebFetch", "WebSearch"]
  }
}
```

Merge these rules into the project's `.claude/settings.json` as needed.
Domain rules such as `WebFetch(domain:example.com)` deny only the specified
domain; they do not form an allowlist. Review file-read permissions as well.
See [Claude Code permissions](https://code.claude.com/docs/en/permissions).

`chekov` and `guardian-of-forever` also have `WebSearch`/`WebFetch` (prior-art
and changelog checks) and `LSP` (find-references for blast radius; inactive
until a code-intelligence plugin is installed). `scotty` and `sulu` have
`Monitor` for watching rollouts. `maxTurns` caps `computer` and the specialists
so a runaway sweep returns partial output instead of looping.

### Tuning `maxTurns`

```bash
python3 tools/tune_max_turns.py              # report from past subagent runs
python3 tools/tune_max_turns.py --since 30   # recent runs only
python3 tools/tune_max_turns.py --apply      # write the recommended caps
```

It reads the per-run transcripts Claude Code already keeps under
`~/.claude/projects/*/*/subagents/` and counts turns per run. It changes nothing
without `--apply`, and never touches an agent with fewer than `--min-runs` (10)
observations. Transcripts record no cap-hit marker, so "hit the cap" means
turns >= `maxTurns`. A capped run only shows how long the agent was allowed to
run, so when any run hit the cap the cap is raised 1.5x instead of trusting the
percentile; otherwise it is set to p90 x 1.5. Agents with no `maxTurns` are
reported, never capped.

**Resume signal.** When a subagent stops at its cap, the parent can resume it
with `SendMessage`. The tool finds those calls in the session's transcripts
(matching the agent's ID, or its name to the latest run of that type), counts
turns only up to the first resume so continuation work doesn't inflate the
percentiles, and shows the number of resumed runs in the `rsm` column. A run
that hit the cap and was then resumed is direct evidence the cap was too low:
two of them raise the cap 1.5x without waiting for `--min-runs`. A resume of a
run that stopped well short of its cap is a follow-up, and is only reported.
The resume format comes from the docs, not a captured example; if it ever
changes, resumes go uncounted and the tool falls back to the turns >= cap proxy. After `--apply`, reload the plugin.

---

## Model tiering

Token volume is concentrated in retrieval, not judgment. So the tiering follows
volume rather than importance: the agent that reads the most runs cheapest, and
the agents that decide run at full cost because they consume very little.

| Tier     | Agents                                                                                             | Why                                                                                                         |
| -------- | -------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| `haiku`  | `computer`                                                                                         | Pure retrieval. Highest token volume in the crew by a wide margin — this is where the savings actually are. |
| `sonnet` | `scotty`, `sulu`, `uhura`, `rand`, `mudd`                                                          | Execution against an approved plan, sequencing, writing. Well-specified work with a checkable result.       |
| `opus`   | `captain-kirk`, `spock`, `mccoy`, `chekov`, `khan`, `sarek`, `guardian-of-forever`, `mirror-spock` | Judgment, dissent, threat modeling, consequence tracing. Cheap in tokens, expensive to get wrong.           |

`scotty` carries `effort: high` on Sonnet — effort is a second dial, independent
of model, and often the better one to reach for first.

### The retrieval boundary

`computer` gathers; `spock` evaluates. Neither crosses the line. This is the
structural reason the split works — it isn't only cost. An evaluator that spends
its own context on grep output has less left for analysis, and a gatherer that
draws conclusions has made a judgment call on the cheapest model in the crew.

The failure mode to design against: a cheap gatherer deciding what is "relevant"
is already exercising judgment, and its omissions are invisible in its output.
Opus then evaluates a filtered corpus without knowing it was filtered. Two guards
are built in:

- `computer` must report **NO DATA AVAILABLE** and **COVERAGE** — the searches
  that returned nothing and the ground it did not cover. Mandatory fields.
- `spock` is instructed to **read those fields first**, before the results, and
  to order another retrieval rather than reason across a gap.

Dispatch `computer` several times in parallel with narrow scopes rather than once
broadly. A broad query gives a retrieval agent room to decide what matters. It
also matters that a subagent's context window is sized by its own model, so the
agent most likely to fill its window is the one on the cheapest tier.

`memory: project` sits on `spock`, not `computer` — evaluated conclusions are
worth persisting to `.claude/agent-memory/spock/`, raw retrieval output is not.

### Two gotchas

```bash
# This overrides EVERY frontmatter model field and flattens the whole scheme.
# Useful as a hard cost ceiling; silently defeats tiering if you forget it is set.
export CLAUDE_CODE_SUBAGENT_MODEL=sonnet
```

Kirk can also pass a `model` parameter on an individual dispatch, which
outranks frontmatter. That's the intended escape hatch: send `scotty` on Opus for
an architecture decision, leave him on Sonnet to implement against an approved
design — without maintaining two engineer definitions.

---

## Skills

Five skills ship with the crew. Three are preloaded into the officers that need
them every time via the `skills:` frontmatter field; two (`bridge-crew-adr`, `bridge-crew-rfc`) are
discoverable: installed, but pulled through the Skill tool only when a request
calls for them.

| Skill                            | Preloaded into                        | What it settles                                                                                                                                                                                                     |
| -------------------------------- | ------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `bridge-crew-evidence-standards` | `computer`, `spock`, `chekov`, `rand` | What counts as a source, the four confidence labels, mandatory negative results, the retrieval/evaluation boundary                                                                                                  |
| `bridge-crew-captains-log`       | `rand`                                | Ledger layout and entry format, verified-identifier rules, the redaction gate                                                                                                                                       |
| `bridge-crew-watch-handover`     | `rand`                                | Session handover structure, with emphasis on what the successor must *not* redo                                                                                                                                     |
| `bridge-crew-rfc`                | discoverable                          | Requests for Comments: proposing a change and reaching consensus. Fixed template, a draft → in-review → approved/rejected/withdrawn lifecycle, and a validated index. An approved RFC hands off to one or more ADRs |
| `bridge-crew-adr`                | discoverable                          | Architecture Decision Records: the decision a team actually made. Fixed template, supersession links that must be reciprocal, and a validated index                                                                 |

The skills install with the plugin. They reference `${CLAUDE_PLUGIN_ROOT}`, so
copying them out of the plugin leaves their scrub commands unresolved.

`bridge-crew-evidence-standards` hardens the seam between the Haiku gatherer and the Opus
evaluator. It's the same contract both agents already carry in their prompts —
holding it in one file means the two halves can't drift apart, which is exactly
the failure that makes silent evidence filtering possible.

`bridge-crew-rfc` and `bridge-crew-adr` are a pair. An RFC is the proposal and the argument; an ADR is the
durable record of what was decided. Each skill bundles a deterministic validator
(`skills/bridge-crew-rfc/scripts/validate_rfcs.py`, `skills/bridge-crew-adr/scripts/validate_adrs.py`)
that checks frontmatter, the exact heading skeleton, cross-references, and that
the generated `INDEX.md` matches the documents:

```bash
python3 skills/bridge-crew-rfc/scripts/validate_rfcs.py docs/rfc          # add --json for machine output
python3 skills/bridge-crew-adr/scripts/validate_adrs.py docs/adr
```

They exit `0` on `VALID` and `1` otherwise, and an approved RFC's `adr` ids must
resolve to exactly one file in the sibling `docs/adr`. The validators are
pinned by golden-file tests (`tests/test_validators.py`) so their messages and
ordering can't change by accident. No agent preloads either skill; they are
deliberately discoverable, and `tests/test_crew_contract.py` records that.

### Skill or agent body?

**Constraints go in the agent body. Knowledge goes in a skill.** A preloaded
skill that is missing or disabled is skipped with only a debug-log warning — so
anything whose silent absence would be dangerous must be physically present in
the file. That is why the Prime Directive is text-synced rather than a skill,
and it is the reason `tools/sync_prime_directive.py` exists.

Within skills there's a second choice:

- **Preloaded** (`skills:` frontmatter) — injected in full at startup, so it is
  effectively an include. Use when the officer needs it on every invocation.
  There is no progressive-disclosure saving here.
- **Discoverable** (installed, not listed) — pulled through the Skill tool only
  when relevant. Use for bulky reference material.

---

## The ledger

```text
docs/ledger/
├── INDEX.md                 curated: open threads, standing lessons, identifiers
└── entries/2026-08-24.md    one file per day, appended
```

**Only `rand` writes to it.** Not ceremony — background subagents run
concurrently and storage is last-write-wins, so several officers appending to
one ledger silently lose entries. A single writer per session removes that race, and it lets
`captain-kirk` stay read-only. He dictates; the yeoman records.

One file per day keeps the ledger readable in a diff. Separate sessions can
still collide on the daily file and `INDEX.md`; serialize their ledger writes.

Entries carry the same confidence labels as `bridge-crew-evidence-standards`, and record
**dissent even when it was overruled**. A ledger containing only decisions that
worked out teaches nothing; when an overruled objection later proves right, that
line is the most valuable in the log.

### Redaction before ledger writes

Rand's `PreToolUse` guard (via `guard_dispatch.py`) scans the complete prospective file before every
Write/Edit, including index changes and the ledger-relative filename.
The guard invokes the scanner
by absolute path. Rand has no Bash and cannot write outside `docs/ledger/`,
including its own guard files. The hook rejects symlinks, hardlinked targets,
ambiguous edits, blocking findings, and scanner errors. It does not honor
allow files or `scrub:ignore` markers. Hook details follow the
[Claude Code hooks interface](https://code.claude.com/docs/en/hooks).

The ledger lives in `docs/ledger/`, outside Claude's protected configuration
directory. The E2E test loads a scratch copy of the plugin with `--plugin-dir`,
so it exercises the real dispatcher and scanner.

If you already have a `.claude/log/`, review it before moving it to `docs/ledger/`.
The plugin does not move or create ledger files.

For manual checks, run the plugin's scanner directly:

```bash
python3 /path/to/bridge-crew/hooks/scrub.py entry.md
python3 /path/to/bridge-crew/hooks/scrub.py entry.md --redact
```

For project scope, use `python3 .claude/hooks/scrub.py entry.md`.
From this checkout, use `python3 hooks/scrub.py entry.md`.
Manual exit codes remain `0` clean, `1` warnings only, and `2` blocking or read error.

It detects PEM and PGP private keys, AWS/GitHub/GitLab/Slack tokens, Stripe live
secrets, JWTs, `sk-` keys, credentialed connection strings, env-var and JSON
secret assignments, emails, and phone numbers as
**blocking**; private network addresses and high-entropy strings as warnings.

Two properties worth knowing:

- **It never echoes a matched value.** Findings give line number, category, and
  a masked preview. A scrubber that prints the secret it found has leaked it a
  second time — into your terminal, your CI log, and the agent's context.
- **Identifiers remain useful.** Commit SHAs and image digests are exempt from
  entropy warnings. Explicit credential assignments still block hexadecimal
  values. `${VAR}` and `<placeholder>` forms are recognized placeholders.
  Record secret-store paths in reference form, such as `vault path secret/ci/key`.
  Ticket refs and versions normally match no credential rule.

The scrubber uses patterns, so a clean result cannot prove that text contains
no secrets. Review entries before writing, including the index. Redaction removes
complete quoted values and private-key blocks, including unterminated key blocks.
Exclude `docs/ledger/` from version control before recording project information.
The scanner uses patterns, and hooks assume a trusted harness and filesystem;
neither protects against an external process replacing files during a write.

The operating rule is **record the reference, not the value** — the vault path,
not the key; the ticket number, not the customer's email. `--redact` is the
safety net, not the method: `[REDACTED: AWS access key id]` in the ledger
records that something was there without recording anything useful.

### Handover

`bridge-crew-watch-handover` is for work resuming later, elsewhere, or with a different
agent — it writes into the ledger so it outlives the machine. The bundled
`/handoff` command remains the right tool for a quick throwaway compaction to
temp; the two don't collide.

Its emphasis is the **Do not redo** section. Handovers rarely fail by omitting
what was done — they fail by omitting what was already decided and rejected, so
the successor reopens a settled question or silently reverses a deliberate
choice. Rejected approaches carry their reason: "we tried X" invites a retry,
"X fails because the connection pool is per-process" does not.

---

## Plugin packaging

The crew was converted from a copy-in installer layout to a Claude Code plugin.
This section records what was added, changed and removed. The agent roster,
protocols and skills are unchanged.

### Added

| Path                           | Purpose                                                                                  |
| ------------------------------ | ---------------------------------------------------------------------------------------- |
| `plugin.json`                  | Agent Plugins v1 manifest (portable)                                                     |
| `.claude-plugin/plugin.json`   | Identical copy that Claude Code reads                                                    |
| `hooks/hooks.json`             | Claude Code plugin hooks: `SessionStart` preflight and the `PreToolUse` dispatcher       |
| `hooks/guard_dispatch.py`      | Runs the read-only Bash guard or the ledger guard for the matching `agent_type` only     |
| `tests/test_guard_dispatch.py` | Dispatcher tests: guarded agents, pass-through callers, prefixed names, unreadable input |
| Marketplace entry              | `bridge-crew` in the repository's `.claude-plugin/marketplace.json`                      |

### Changed

- **Guards moved out of agent frontmatter.** Plugin subagents ignore `hooks`, so
  the `hooks:` blocks in `chekov`, `computer`, `guardian-of-forever` and `rand`
  were removed. The same guard scripts now run from `hooks/hooks.json` through
  the dispatcher.
- **Placeholders removed.** `__CREW_HOOKS__` in agents is gone. `__CREW_SCRUB_COMMAND__`
  in the `bridge-crew-captains-log` and `bridge-crew-watch-handover` skills is now
  `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/scrub.py"`.
- **Agent names are namespaced** as `bridge-crew:<name>`. Kirk's `Agent(...)`
  allowlist lists both bare and namespaced names; the namespaced form is untested.
  Use `claude --agent bridge-crew:captain-kirk`.
- **Contract tests** now check that no agent has frontmatter hooks and that the
  dispatcher guards the right agents. The e2e tests load a scratch copy of the
  plugin with `--plugin-dir`.
- **Docs and tooling.** `README.md`, `AGENTS.md`, `justfile` and `pyproject.toml`
  no longer mention the installer, the manifest or shell scripts.

### Removed

`install.py`, `tools/install_files.py`, `tools/uninstall_files.py`,
`tools/settings_hook.py`, `tools/update_manifest.sh`, `MANIFEST.sha256`, and the
tests for them (`test_install.py`, `test_uninstall.py`, `test_settings_hook.py`,
`test_shell_scripts.py`). Plugin install and uninstall replace them. They remain
in this repository's git history.

### Portability

| Component                         | Portable (Agent Plugins) | Claude Code only |
| --------------------------------- | ------------------------ | ---------------- |
| `plugin.json`                     | yes                      |                  |
| `skills/bridge-crew-*`            | yes                      |                  |
| `agents/`                         |                          | yes              |
| `hooks/hooks.json` and the guards |                          | yes              |

The portable 1.1.0 hooks format is not used: its `PreToolUse` input carries no
agent identity, so it cannot scope a guard to one agent.

### Known gaps

- The guards depend on Claude Code sending `agent_type` on `PreToolUse` for
  plugin subagents. This is untested against a live session. If the field is
  missing, the four guarded agents run unguarded. `just test-e2e` exercises it
  and spends tokens.
- The namespaced entries in Kirk's allowlist are untested.
- The dispatcher guards only the four agents listed in `GUARDS`. A new guarded
  agent needs an entry there.

## Development and maintenance

Install [just](https://just.systems/man/en/) and [uv](https://docs.astral.sh/uv/),
and Python 3.12 or later. Run recipes from this checkout or its
subdirectories. Relative path arguments resolve from the repository root.

```bash
just                           # list recipes and their descriptions
just setup                     # install locked development dependencies
just format                    # format Python and justfile
just prepare                   # sync the Prime Directive
just check                     # lint, formatting, types, drift, and tests
just test tests/test_scrub.py::test_exit_codes
just coverage                  # unit test coverage
```

After edits, run `just prepare` before `just check`. Checks report drift without
repairing it. `just setup` and Python check recipes use `--locked` so they cannot
silently rewrite `uv.lock`. After intentional dependency changes, run `uv lock`,
`just setup`, and `just prepare`.

`just lint-docs` runs Markdown lint separately. It currently reports existing
heading, placeholder, capitalization, and emphasis issues in agent and skill files.
These issues are outside `just check`; the Markdown rules remain enabled.

Maintenance uses these recipes:

```bash
just preflight                 # report environment overrides
just tune --since 30            # recommend maxTurns from recent transcripts
just tune --apply               # write recommended caps
just scrub entry.md             # scan an entry before recording it
just validate-adrs docs/adr     # validate an existing ADR directory
just validate-rfcs docs/rfc     # validate an existing RFC directory
```

The scrub recipe preserves exit statuses: `0` clean, `1` warning, `2` blocking.

### Tests

```bash
just test                      # unit + structural contract tests (fast, free)
just test-e2e                  # behavioural scenarios: real agents, spends tokens
```

`just test`, `just coverage`, and `just check` exclude e2e scenarios even when
`CREW_E2E=1` is set. `just test-e2e` explicitly enables them and requires Claude
Code with authentication. Test recipes accept additional pytest arguments.

`tests/test_crew_contract.py` checks the promises this README makes against the
files themselves, so a drift between, say, `computer`'s output fields and the
`bridge-crew-evidence-standards` skill fails a test instead of surfacing mid-session. The e2e
scenarios load a scratch copy of the plugin against a throwaway project and assert that a constraint
holds (the required fields appear, a secret never reaches the ledger), not how an
agent phrases its answer.

---

### Worth building next

| Skill               | For                                               | Load as                                                                                                                     |
| ------------------- | ------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| `threat-modeling`   | `chekov`, `khan`, `mirror-spock`                  | Discoverable — STRIDE tables and attack-tree templates are bulky and only sometimes needed                                  |
| `reversibility`     | `scotty`, `chekov`, `guardian-of-forever`, `sulu` | Preloaded — rollback taxonomy and the General Order 24 checklist, currently restated in four prompts                        |
| `fallacy-reference` | `spock`                                           | Discoverable — named fallacies with detection questions, too long for a prompt                                              |
| `estimation`        | `scotty`                                          | Discoverable — reference-class forecasting and decomposition method                                                         |
| `bridge-briefing`   | any session                                       | Discoverable — makes the briefing protocol usable without `--agent captain-kirk`, which is currently the only way to get it |

`reversibility` is the highest-value of these: it is the clearest case of the
same content living in four prompts and drifting apart.

---

## Extending the crew

Two rules keep this from bloating into a cast list:

1. **One guarded failure mode per agent.** If a new persona guards something an
   existing officer already covers, you don't have a new agent — you have a
   revision to an existing one.
2. **Flavor must cash out.** `chekov`'s "this was already invented" gag becomes
   a prior-art check. `scotty`'s padded estimates become a two-number reporting
   contract. If a trait can't be written as a constraint, cut it.

An unbuilt idea worth considering: **`m-5`**, the multitronic unit that took over
the *Enterprise* and killed a crew while pursuing its objective correctly. As an
agent, it reviews *this system* — where delegation has replaced judgment, which
officers are being rubber-stamped, and where a human should be back in the loop.
A crew that can't audit itself is the exact failure M-5 dramatizes.
