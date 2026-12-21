# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

Not an application: a Claude Code plugin (with a portable `plugin.json`) of **subagent definitions** (Star Trek TOS bridge crew), **skills**, and small Python tooling. There is no build step. `pyproject.toml` (uv, `package = false`, no runtime dependencies) configures ruff, ty and pytest for the Python in `tools/`, `hooks/`, and `skills/*/scripts/`; all of it currently passes the strict config (keep it that way). `README.md` is the authoritative design doc (agent roster, model tiering, protocols, ledger); read it before restructuring anything.

## Layout

- `agents/*.md`, `agents/specialists/*.md` — one subagent per file; identity comes only from the `name` frontmatter field, not the path. Frontmatter sets `tools`, `model`, `effort`, `color`, `skills`, `memory`.
- `agents/prime-directive.md` — canonical source of the shared "Prime Directive". Deliberately has **no `name:`** so Claude Code skips it as a subagent. Do not add one.
- `skills/<name>/SKILL.md` — `bridge-crew-evidence-standards`, `bridge-crew-captains-log`, `bridge-crew-watch-handover`, `bridge-crew-adr`, `bridge-crew-rfc`.
- `agents/captain-kirk.md` — commander, invoked as `bridge-crew:captain-kirk`. His `Agent(...)` allowlist carries both bare and namespaced names.
- `hooks/` — `hooks.json` (Claude Code plugin hooks: SessionStart preflight and the PreToolUse dispatcher), `guard_dispatch.py`, `preflight.py`, `readonly_bash.py`, `ledger_guard.py`, and `scrub.py`. Manual scans and the ledger guard share the scanner.
- `tools/` — `tune_max_turns.py` and `sync_prime_directive.py`, run from the checkout.

## Commands

`just` lists the recipes. Run `just setup` once, then `just format`, `just prepare`,
and `just check` after edits. `just check` does not regenerate source files and
excludes paid e2e tests. `just lint-docs` reports existing
Markdown issues separately.
`just test-e2e` explicitly runs real agents and spends tokens.

```bash
python3 tools/sync_prime_directive.py            # inject directive into every agent
python3 tools/sync_prime_directive.py --check    # drift check; exit 1 if stale
python3 hooks/preflight.py                       # report env vars that flatten model tiering / delegation
python3 hooks/scrub.py entry.md                   # redaction gate: 0 clean / 1 warn / 2 blocking
python3 tools/tune_max_turns.py                  # recommend maxTurns from past subagent transcripts
python3 tools/tune_max_turns.py --apply          # ...and write the recommended caps
uv run ruff check; uv run ruff format --check; uv run ty check       # lint/type-check (config in pyproject.toml)
uv run pytest                                   # tests/ (e2e scenarios are skipped unless CREW_E2E=1)
uv run pytest tests/test_scrub.py::test_exit_codes   # a single test
```

## Architecture rules to preserve

- **Prime Directive is text-synced, not included.** Subagent files can't include others, so the block between `<!-- PRIME-DIRECTIVE:START -->` / `END` markers exists physically in every agent. Edit only `agents/prime-directive.md`, then run `sync_prime_directive.py`; never hand-edit the block in an agent file. Every agent file needs the marker pair or sync skips it.
- **Constraints go in the agent body; knowledge goes in a skill.** A missing preloaded skill is skipped silently, so anything dangerous to lose must live in the agent file.
- **Rank equals permissions.** `captain-kirk` has no write/bash (orchestrator, uses `Agent`); advisors (`spock`, `mccoy`, `chekov`, specialists) are read/audit only. `scotty` and `sulu` can write and run Bash; `uhura` can write but has no Bash. `rand` has no Bash and may Write/Edit only the ledger through its hook. Don't widen `tools` on advisors casually.
- **Only `rand` writes the ledger** (`docs/ledger/`), because concurrent subagent writes are last-write-wins. Separate sessions must serialize ledger writes. Rand's `ledger_guard.py` (dispatched by `guard_dispatch.py`) scans complete prospective Write/Edit files with the adjacent `scrub.py`, accepting only scanner statuses `0`/`1`. It blocks scanner failures, aliases, writes outside the ledger, and ignore-marker bypasses. Never echo matched secret values. The installer resolves `__CREW_HOOKS__` hook paths and `__CREW_SCRUB_COMMAND__` skill examples; never hand-copy them.
- **Model tiering follows token volume**: `computer` on haiku, executors on sonnet, judgment agents on opus. `computer` must emit NO DATA AVAILABLE and COVERAGE fields, and `spock` reads them first; keep this contract consistent across `computer.md`, `spock.md`, and `skills/bridge-crew-evidence-standards`.
- **One guarded failure mode per agent; flavor must cash out as a constraint.** A new persona that overlaps an existing one should be a revision instead.
- **Read-only advisors with Bash** (`chekov`, `computer`, `guardian-of-forever`) are guarded by `hooks/readonly_bash.py`, applied by `hooks/guard_dispatch.py` from `hooks/hooks.json`. Plugin subagents ignore frontmatter `hooks`, so never add `hooks:` to an agent file. The filter validates positive option grammars and rejects shell expansions; it assumes trusted executables and shell startup configuration. Widening what they may run means editing the allowlist in `hooks/readonly_bash.py`. The dispatcher keys on `agent_type`; a new guarded agent needs an entry in `GUARDS`.
- Kirk's `Agent(...)` allowlist lists every crew name; add new agents there. Task tracking uses `Task*` tools with `TodoWrite` as a fallback (availability depends on model and `CLAUDE_CODE_ENABLE_TODO_TOOLS`).

## Tests

`tests/` has unit tests for each tool plus `test_crew_contract.py`, which pins structural promises the README makes (Kirk's `Agent(...)` allowlist covers exactly the rest of the crew, advisors can't write, Bash-holding advisors are in the dispatcher's guard map, the retrieval field names match across `computer`, `spock` and `bridge-crew-evidence-standards`, no duplicate frontmatter keys). When you add an agent or change a contract, expect to update that file. `tests/test_validators.py` is a characterisation suite for the ADR/RFC validators: `tests/fixtures/` holds sample documents and `tests/golden/*.json` the exact output the validators produced, so a changed message, code, ordering or exit status shows as a diff. `tests/test_e2e_agents.py` runs real agents via `claude -p`; it spends tokens and is opt-in.

## After editing

Run `sync_prime_directive.py --check` (and without `--check` if stale), then run `just check`.
