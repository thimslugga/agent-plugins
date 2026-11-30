# Astra harness audit · 29 November 2026

**Start with the Poise execution loop.** One Rust port used 1.763 billion cumulative input tokens across its thread tree, 97.1% of all Astra-led work. Three workers accounted for 1.317 billion of those tokens. For everyday work, the clearest measured win is skill discovery. An isolated lean profile cut the rendered skill instructions from 22,160 to 7,967 bytes while retaining the 15 selected user skills.

## Baseline

I scanned 1,085 local rollout files from October 17 through November 29 and froze historical attribution at the start of this audit, 2026-11-29 11:27:14.965 UTC. I included every locally recorded prior Astra session, searched all models for comparison, and used this session only to measure the current prompt. All IDs in local input history, the session index, the thread projection, and the state database had a rollout. One extra rollout existed outside the state index. Three prior rollouts had no per-response usage record. Remote-only, ephemeral, deleted, or other-machine sessions are outside the observable corpus.

| Scope before cutoff | Threads with usage | Input | Cached input | Fresh input | Output |
|---|---:|---:|---:|---:|---:|
| Entire local corpus | 1,081 | 2,241,343,367 | 2,205,554,176 | 35,789,191 | 5,470,591 |
| Ten user-started Astra threads | 10 | 490,312,288 | 486,302,592 | 4,009,696 | 962,405 |
| All Astra model work, including two Astra workers | 12 | 494,864,302 | 490,809,728 | 4,054,574 | 967,169 |
| Full trees rooted in the ten user sessions | 28 | 1,815,898,277 | 1,805,261,440 | 10,636,837 | 2,999,820 |

Scopes overlap. Input sums all model requests, including replay of earlier context. Cached input is a subset. Fresh input is input minus cached input. Output includes reasoning. From the rollout events I counted each thread/response ID once, joined it to the turn model, and followed recorded parent IDs for the tree. Cumulative usage counters, duplicated transcript projections and the goal database's separate budget counter do not enter the sum. These figures measure model traffic. They do not establish billing, quality, or the share of work that was avoidable.

## Ten changes, in priority order

### 1. Give long goals a persistent completion test

The Poise goal was “complete the port to rust.” Its saved goal row showed `usage_limited`, an unset token budget, and 11,123,995 on the goal meter. The root recorded 17 automatic continuation prompts and 13 compactions before the cutoff. The work also produced a concrete criterion worth preserving. An observed report counted 23,322 of 30,764 Linux Codex cases handled by Rust with zero matrix mismatches. That denominator covers one matrix.

Put a short instruction in global guidance for long goals to use a repo-owned progress command. For this port, have the command report fixture-set version, covered/total by supported target, remaining fallback cases, mismatches, and the revision tested. Persist the last successful result and next failing group. If a batch makes no progress, change the approach using the failing fixture before dispatching more work. Keep the goal active until every required target and parity check passes. Honor the user's recorded preference for remaining work in measurable percentages. The existing Herdr hook can keep reporting session identity. A progress gate belongs with the tests that know what “complete” means.

**Acceptance:** Interrupt and resume a batch. It must identify the next outstanding group and reproduce the previous counts without re-mining the transcript. Changing a previously passing case must fail the gate.

### 2. Give delegated workers finite assignments and a return condition

The Poise root issued 184 `followup_task` calls. Its three busiest workers alone consumed 74.7% of tree input. The user explicitly authorized Sol and Terra. Keep that option. In an authorized parallel session, assign each worker a disjoint fixture group or file set, one verification command and one return message listing the changed paths, outcome and blocker. Start a fresh brief when ownership changes. Let the parent run cross-worker integration once per integrated batch.

Pilot one or two workers before increasing concurrency. A thread cap alone cannot bound repeated follow-ups. This CLI marks `features.multi_agent` deprecated. The current runtime already requires explicit delegation, and the local four-slot runtime may impose its own limits. Verify actual child count in the rollout before attributing a gain to `[agents].max_threads`.

**Acceptance:** Compare runs on disjoint, comparable parity batches. Score total input, fresh input, output, elapsed time and passing fixtures across the whole tree. Every child must return a change or a reproducible blocker. Reject the setting if independent verification or throughput degrades.

### 3. Wait for command completion inside the tool

On the Poise root, 236 calls had `write_stdin` as their only literal nested tool. Together their associated model responses carried 37.80 million input tokens, of which 37.68 million were cached, and 27,620 output tokens. At least 45 poll results contained a running session and an empty output field. Some polls returned failures or completed work and were necessary.

For a build or parity run with no intermediate decision, use a realistic initial wait or a bounded Code Mode loop that polls the same session and returns on completion, error, timeout or actionable output. Use short waits for interactive programs. Keep command exit status, diagnostic text, and a path to the full output. This is a global execution instruction with a repo-specific test runner where available.

**Acceptance:** On a representative check producing no intermediate diagnostics, the model receives one result in the normal case. A forced failing test still returns its name, error and nonzero status. A hung process must remain interruptible.

### 4. Select tool output before adding it to history

The ten Astra roots received 10,552,011 bytes in 3,235 tool results. Only 341 results exceeded 8 KiB, yet those held 54.1% of all result bytes. There were 964 results containing the explicit truncation warning. Simply lowering a cap on an already-truncated dump can hide the useful error.

Prefer a named function, bounded source range, focused diff, or failed test output. For large matrices, log locally and return counts plus the first differing case. For nested tools, print the needed fields once and set the individual `max_output_tokens` where appropriate. Pilot root-level `tool_output_token_limit = 1500` as a history backstop in the lean profile. The installed CLI accepted that setting. Grant larger reads when the task needs full content. [Codex configuration reference](https://developers.openai.com/codex/config-reference)

**Acceptance:** Exercise passing, failing and oversized outputs. The exact actionable error survives, the full log is retrievable, and total output bytes and repeated reads both fall.

### 5. Start a fresh thread at a genuine change of subject

The code-examples session moved through skill authoring, feedback capture, study materials and Impeccable. It consumed 32.59 million root input tokens. The first request used 23,917 input tokens and the last used 231,464. By comparison, nine of the ten roots started with zero cached input, so restarting also has a measurable cost.

At an independent change of deliverable, use the existing explicit `$handoff` skill if context must transfer. Carry relevant paths, user decisions, last passing check and outstanding work. Keep related fixes in the same thread. For example, preserve the local-only requirement when continuing Impeccable and leave prior skill-authoring research behind. Use the same small record after compaction on a continuous goal.

**Acceptance:** A new thread can continue from the handoff without asking again about adopted decisions. Compare fresh input, total input and redundant reads for the entire task including the handoff.

### 6. Put the global skill catalog on a measured budget

The live prompt advertised 129 skills, 87 from the user's skill tree. The catalog was 22,208 UTF-8 bytes. The host logged `budget_limit=5440 total_skills=129 included_skills=129 omitted_skills=0` and 127 truncated descriptions. Five installed user skills already demonstrate an effective explicit-only pattern, including `handoff` and `caveman`.

Start with the 15 user skills marked “core trial” in the inventory. Use `policy.allow_implicit_invocation: false` in author-owned `agents/openai.yaml` for specialized skills that should stay explicitly invocable. For Codex-only trials, use a named profile with path-specific `[[skills.config]]` exclusions and retain the ordinary profile for full discovery. Set `[skills].max_context_tokens = 2000` as a trial ceiling after choosing the core. Preserve the existing system skill-creator exclusion when layering a skills array. Versioned plugin cache paths can change on upgrade. [Codex configuration reference](https://developers.openai.com/codex/config-reference)

**Measured offline:** With the same isolated Codex home and the same prompt, `codex debug prompt-input ping` rendered 91 entries and 22,160 bytes. `codex -p lean debug prompt-input ping` rendered 19 entries and 7,967 bytes after disabling 72 user entries. This exercised local discovery without the authenticated cloud catalog. The live session's 129-entry count is a separate measurement. The reduction was 64.0% of the isolated skill block. It is not a 64% reduction in total tokens.

**Acceptance:** Render both profiles after each catalog change. Verify that representative Git, Python, skill-authoring and troubleshooting tasks select the intended core skill. Explicitly invoke an occasional skill in its supported profile and verify that the full workflow remains available.

### 7. Shorten the skills that actually enter working context

All 129 current entry files together occupy 1,439,225 bytes on disk. The host advertises metadata at startup and loads bodies on demand. Target high-use bodies first. `golang-pro/SKILL.md` is 20,003 bytes despite already having 44 reference entries. `workflow-master/SKILL.md` is 13,747 bytes, including full sample scripts. The historical GitHub CLI refactor is a working local example. Its current entry is 2,617 bytes with five task-specific references.

Keep triggers, required decisions, commands and completion criteria in the entry. Move long examples, platform variants and worked plans into named references. Move general prose/style guidance out of the coding path unless invoked. Distinguish reading a skill to *edit it* from invoking it to perform a task. Many of these Astra conversations were skill maintenance.

**Acceptance:** For each refactored skill, run one ordinary task, one edge case and one explicit-invocation test against the old and new versions. Require equivalent deliverables, the required validation, correct reference selection and fewer bytes read.

### 8. Use medium reasoning for bounded execution and high for judgment

The global model and plan reasoning settings are both `high`. Of 3,462 measured Astra responses, 3,393 used high and 69 used medium. The model catalog lists low as Astra's default. The earlier medium GitHub CLI session completed a substantive refactor. That is enough to justify a controlled trial. The historical tasks differ too much to infer a causal quality or cost advantage.

Set `model_reasoning_effort = "medium"` in the lean profile. Keep `plan_mode_reasoning_effort = "high"`, and use high for architecture decisions, ambiguous failures and final review of risky changes. Retain `model_verbosity = "low"`. Making final messages shorter has little leverage on a 24,000-token opening request.

**Acceptance:** Compare the same starting snapshots and acceptance checks at both efforts. Count rework, regressions and missing requirements along with reasoning tokens and total generated output.

### 9. Route MCP by task and fix the server that fails startup

The live prompt advertised 22 deferred namespaces. Their instruction block used 3,382 bytes. Context7 appears both as a direct server and an app. Across the full corpus, literal nested calls showed 53 direct Context7 lookups and six app lookups. Browser39 was used in prior Astra work. The retained local logs recorded 21 REA initialization failures before the cutoff. Its plugin skill still appeared while its MCP namespace was absent from the current list.

Choose one Context7 route for routine coding. Retain Browser39 for pages needing a browser, official docs for OpenAI work, and live search for time-sensitive facts. Load Rust migration and REA in the profiles that exercise them. For REA, verify startup and one benign tool-list operation before treating it as available. Leave managed connectors under their existing policy. Deferred schemas and cached plugin files have different costs from eagerly injected text.

**Acceptance:** In the coding profile there is one usable docs route. In each specialist profile the required namespace appears and passes a read-only smoke test. Compare startup warnings and rendered descriptions. An app with no literal historical calls may still be valuable on demand.

### 10. Repair the unrecognized approval setting and validate configuration strictly

On the installed `codex-cli 0.172.0`, strict validation of the real configuration returned this error:

```text
/var/home/kaminskia/.codex/config.toml:146:1: unknown configuration field `auto_review.extra_policy`
```

A copy of the full config passed after removal of that stanza. **Remove the obsolete stanza to use the default reviewer policy.** The recognized `auto_review.policy` field replaces the default policy in full. A mechanical rename would change the meaning of the four short paragraphs. The eleven reviewer threads in the Astra trees used 710,128 input tokens and 3,931 output tokens. Permission checks are a smaller optimization target than worker orchestration. Keep the two existing narrow execution rules scoped to their operations. [Codex configuration reference](https://developers.openai.com/codex/config-reference)

**Acceptance:** Run `codex app-server --strict-config --print-startup-config` against the proposed config after edits and CLI upgrades. Verify a routine repo test, a legitimate approval request, and an out-of-scope operation with harmless fixtures. For a named profile use `codex -p lean debug prompt-input ping` to verify the resolved prompt. The app-server validator itself does not accept `-p`.

## Other harness surfaces checked

- **Guidance.** The user-authored developer block is four short lines at [config.toml](/var/home/kaminskia/.codex/config.toml:40). This checkout's [AGENTS.md](/var/home/kaminskia/.local/agents/AGENTS.md) is empty. Global `~/.codex/AGENTS.md` and `AGENTS.override.md` were absent. Much of the visible guidance is supplied by the runtime. The 32,768-byte project-doc setting is a ceiling. Global fallbacks include `CLAUDE.md`, `GEMINI.md` and `AmazonQ.md`. The inspected Astra states showed no injected project-doc entries. Scope fallback imports per repository if they introduce conflicting guidance elsewhere.
- **Hooks and CLI customizations.** One global trusted `SessionStart` hook invokes the Herdr integration. It checks the Herdr environment, reports session identity over a Unix socket, and emits no model-facing context in its normal script path. Preserve it. The global hooks, prompts and scripts directories are empty. There is no global custom-agent directory. [Hook registration](/var/home/kaminskia/.codex/hooks.json) · [Hook script](/var/home/kaminskia/.codex/herdr-agent-state.sh)
- **Permissions.** The active sandbox is `workspace-write` with network access, configured writable roots, on-request approvals and automatic review. The named custom permission profile containing file denials is inactive. The environment block is 5,096 characters in this session. Do not broaden permissions to shorten it. The configured roots include package caches used by actual development workflows. [Sandbox configuration](/var/home/kaminskia/.codex/config.toml:167) · [Execution rules](/var/home/kaminskia/.codex/rules/default.rules)
- **Features and storage.** Memories are disabled, shell snapshots and unified exec are enabled, and request compression is enabled. Network compression and model-token counts measure different things. There is no evidence here for shortening the compaction threshold globally. TUI appearance, comments, backup TOML, database size and dormant marketplace checkouts did not explain the measured usage.
- **Skill discovery on disk.** `~/.codex/skills` contains bundled system skills. Most user skills resolve from `~/.agents/skills` to `~/.local/agents/skills`, including nested Intent entries. The five installed explicit-only entries absent from the advertised list are `caveman`, `handoff`, `i-have-adhd`, `slopstrap` and `teach`. Five installation symlinks are broken: `cloudscape-design`, `poka-yoke`, `rumdl`, `wally-reflector` and `ryl`. Repair the intended links as maintenance. None contributes an advertised catalog row. Bundled `create-statusline`, `review-agent` and `skill-creator` also exist on disk and were absent from this prompt. The last has an explicit disable rule.
- **Plugin and MCP ownership.** Four direct MCP servers are configured active, and direct Linear is disabled. The Linear app is separately advertised. REA is enabled as a plugin. Connected-app tools supplied by the host can coexist with `config.toml` entries. Scope recommendations by the effective prompt and startup log instead of counting cache directories. [MCP configuration](/var/home/kaminskia/.codex/config.toml:228)

## How to judge the rollout

Use these historical task shapes as paired fixtures: a GitHub CLI skill refactor, a Starship diagnosis, and a fixed Poise parity batch. Start from the same snapshot for each pair. Keep model build, working directory, task, fixtures and permitted capabilities constant. Record cold and warm results separately. First compare the lean catalog alone, then quiet output and completion waits, then effort and worker limits. Use a failing fixture in each pair to catch missing diagnostics or false completion.

Track fresh input, cached input, generated output, tool-result bytes, model requests, worker totals and elapsed time **per accepted deliverable**. Require every relevant check to pass after the last change and independently inspect requirement coverage. A reasonable trial target is 30% fewer total input tokens per accepted routine task and 50% fewer model requests for a long parity batch, with no increase in fresh input plus output, missed requirements or rework. These are acceptance targets. Only prompt rendering and config parsing were experimentally compared in this audit. No production settings were changed and no quality improvement is claimed as measured.

## Session ledger

Each link opens the local source transcript. Root input and output exclude children. Tree input includes all recorded descendants. The current audit contributes only the live configuration snapshot.

| User-started session | Root requests | Root input | Root output | Tree threads | Tree input |
|---|---:|---:|---:|---:|---:|
| [Portable skill authoring](/var/home/kaminskia/.codex/sessions/2026/11/27/rollout-2026-11-27T12-20-34-01a21e05-ec4b-7950-ae3b-f47b0324782c.jsonl) | 53 | 4,374,027 | 14,910 | 4 | 4,601,326 |
| [GitHub CLI refactor](/var/home/kaminskia/.codex/sessions/2026/11/27/rollout-2026-11-27T14-02-18-01a21e63-0f66-71f3-92cf-3c18c8b658ab.jsonl) | 11 | 516,893 | 4,990 | 1 | 516,893 |
| [Git consolidation](/var/home/kaminskia/.codex/sessions/2026/11/27/rollout-2026-11-27T14-03-48-01a21e64-7039-76e1-a608-48a411c17b5e.jsonl) | 18 | 846,148 | 6,113 | 2 | 885,607 |
| [GitHub Actions skill review](/var/home/kaminskia/.codex/sessions/2026/11/27/rollout-2026-11-27T14-11-58-01a21e6b-e8f7-75b2-9535-48ef033fa44f.jsonl) | 11 | 562,397 | 2,961 | 1 | 562,397 |
| [Code examples through Impeccable](/var/home/kaminskia/.codex/sessions/2026/11/27/rollout-2026-11-27T14-16-32-01a21e70-1a11-78b2-94b8-7318ec4a4bbb.jsonl) | 219 | 32,589,078 | 86,807 | 3 | 32,674,636 |
| [Starship diagnosis](/var/home/kaminskia/.codex/sessions/2026/11/28/rollout-2026-11-28T10-39-12-01a222cf-7c72-7741-b94e-d29542899e4b.jsonl) | 12 | 392,992 | 2,006 | 2 | 546,877 |
| [Go skill review](/var/home/kaminskia/.codex/sessions/2026/11/28/rollout-2026-11-28T12-32-52-01a22337-8a27-7bf3-95d7-64c904176e82.jsonl) | 56 | 5,851,644 | 29,218 | 1 | 5,851,644 |
| [Quadlet through Python tooling](/var/home/kaminskia/.codex/sessions/2026/11/28/rollout-2026-11-28T13-10-20-01a22359-d790-7f71-a29b-00c749ea3672.jsonl) | 53 | 5,856,637 | 31,715 | 1 | 5,856,637 |
| [Pi extension naming and implementation](/var/home/kaminskia/.codex/sessions/2026/11/28/rollout-2026-11-28T14-53-21-01a223b8-2865-7d03-b6f3-6fd45f4c3080.jsonl) | 35 | 1,687,431 | 7,096 | 1 | 1,687,431 |
| [Poise Rust port](/var/home/kaminskia/.codex/sessions/2026/11/28/rollout-2026-11-28T15-53-58-01a223ef-aa41-72e0-a203-151edf257355.jsonl) | 2,973 | 437,635,041 | 776,589 | 12 | 1,762,714,829 |

The 18 descendants comprise two Astra workers, three Sol workers, two Terra workers and eleven automatic reviewers.

## Effective skill inventory

Every advertised path resolved and its entry file was read for this inventory. Bytes measure the current file. The two historical columns count distinct threads with a literal matching directory name followed by `/SKILL.md` in tool-call source. This can include edits, examples and review targets. Indirect reads, older names and dynamically assembled paths can be missed. The scope column is a proposed trial disposition. Product-managed and specialist skills remain available for their intended workflows.

| Advertised skill | Entry bytes | Astra threads | All prior metered threads | Proposed scope |
|---|---:|---:|---:|---|
| [imagegen](/var/home/kaminskia/.codex/skills/.system/imagegen/SKILL.md) | 19,201 | 0 | 0 | Bundled, on demand |
| [openai-docs](/var/home/kaminskia/.codex/skills/.system/openai-docs/SKILL.md) | 3,064 | 1 | 7 | Bundled, on demand |
| [skill-installer](/var/home/kaminskia/.codex/skills/.system/skill-installer/SKILL.md) | 3,367 | 0 | 7 | Bundled, on demand |
| [agent-plugins:adr](/var/home/kaminskia/.agents/skills/adr/SKILL.md) | 4,636 | 0 | 5 | Explicit or task profile |
| [agent-plugins:agent-skills-creator](/var/home/kaminskia/.agents/skills/agent-skills-creator/SKILL.md) | 8,268 | 3 | 3 | Core trial |
| [agent-plugins:agent-sops](/var/home/kaminskia/.agents/skills/agent-sops/SKILL.md) | 14,333 | 0 | 1 | Explicit or task profile |
| [agent-plugins:articulate](/var/home/kaminskia/.agents/skills/intent/skills/articulate/SKILL.md) | 22,981 | 0 | 1 | Explicit or task profile |
| [agent-plugins:asd-ste100](/var/home/kaminskia/.agents/skills/asd-ste100/SKILL.md) | 16,431 | 0 | 3 | Explicit or task profile |
| [agent-plugins:ast-grep](/var/home/kaminskia/.agents/skills/ast-grep/SKILL.md) | 11,043 | 0 | 0 | Explicit or task profile |
| [agent-plugins:ast-grep-outline](/var/home/kaminskia/.agents/skills/ast-grep-outline/SKILL.md) | 3,223 | 0 | 7 | Core trial |
| [agent-plugins:automate-this](/var/home/kaminskia/.agents/skills/automate-this/SKILL.md) | 14,389 | 0 | 1 | Explicit or task profile |
| [agent-plugins:autoresearch](/var/home/kaminskia/.agents/skills/autoresearch/SKILL.md) | 11,033 | 0 | 0 | Explicit or task profile |
| [agent-plugins:blueprint](/var/home/kaminskia/.agents/skills/intent/skills/blueprint/SKILL.md) | 29,268 | 0 | 0 | Explicit or task profile |
| [agent-plugins:browser39](/var/home/kaminskia/.agents/skills/browser39/SKILL.md) | 6,807 | 2 | 4 | Explicit or task profile |
| [agent-plugins:bubblewrap](/var/home/kaminskia/.agents/skills/bubblewrap/SKILL.md) | 11,840 | 0 | 0 | Explicit or task profile |
| [agent-plugins:capture-feedback](/var/home/kaminskia/.agents/skills/capture-feedback/SKILL.md) | 2,613 | 1 | 1 | Explicit or task profile |
| [agent-plugins:clean-structure](/var/home/kaminskia/.agents/skills/clean-structure/SKILL.md) | 9,863 | 0 | 2 | Explicit or task profile |
| [agent-plugins:cli-guidelines](/var/home/kaminskia/.agents/skills/cli-guidelines/SKILL.md) | 6,540 | 0 | 6 | Explicit or task profile |
| [agent-plugins:code-review-and-quality](/var/home/kaminskia/.agents/skills/code-review-and-quality/SKILL.md) | 23,611 | 0 | 20 | Core trial |
| [agent-plugins:debugging-wizard](/var/home/kaminskia/.agents/skills/debugging-wizard/SKILL.md) | 3,216 | 0 | 0 | Core trial |
| [agent-plugins:dependabot](/var/home/kaminskia/.agents/skills/dependabot/SKILL.md) | 13,768 | 0 | 0 | Explicit or task profile |
| [agent-plugins:diagram-design](/var/home/kaminskia/.agents/skills/diagram-design/SKILL.md) | 30,098 | 0 | 0 | Explicit or task profile |
| [agent-plugins:distrobox](/var/home/kaminskia/.agents/skills/distrobox/SKILL.md) | 8,424 | 0 | 0 | Explicit or task profile |
| [agent-plugins:dropbox-headless](/var/home/kaminskia/.agents/skills/dropbox-headless/SKILL.md) | 10,107 | 0 | 0 | Explicit or task profile |
| [agent-plugins:economist-style](/var/home/kaminskia/.agents/skills/economist-style/SKILL.md) | 6,275 | 0 | 0 | Explicit or task profile |
| [agent-plugins:evaluate](/var/home/kaminskia/.agents/skills/intent/skills/evaluate/SKILL.md) | 27,890 | 0 | 0 | Explicit or task profile |
| [agent-plugins:fedora-iot](/var/home/kaminskia/.agents/skills/fedora-iot/SKILL.md) | 4,957 | 0 | 2 | Explicit or task profile |
| [agent-plugins:fedora-toolbox](/var/home/kaminskia/.agents/skills/fedora-toolbox/SKILL.md) | 5,962 | 0 | 0 | Explicit or task profile |
| [agent-plugins:fhs-xdg-dirs](/var/home/kaminskia/.agents/skills/fhs-xdg-dirs/SKILL.md) | 13,997 | 0 | 1 | Explicit or task profile |
| [agent-plugins:find-code-examples](/var/home/kaminskia/.agents/skills/find-code-examples/SKILL.md) | 4,347 | 1 | 2 | Core trial |
| [agent-plugins:fortify](/var/home/kaminskia/.agents/skills/intent/skills/fortify/SKILL.md) | 22,642 | 0 | 0 | Explicit or task profile |
| [agent-plugins:gauntlet-loop](/var/home/kaminskia/.agents/skills/gauntlet-loop/SKILL.md) | 9,841 | 0 | 1 | Explicit or task profile |
| [agent-plugins:gh-release-download](/var/home/kaminskia/.agents/skills/gh-release-download/SKILL.md) | 5,043 | 0 | 3 | Explicit or task profile |
| [agent-plugins:gh-resolve-pr-feedback](/var/home/kaminskia/.agents/skills/gh-resolve-pr-feedback/SKILL.md) | 7,154 | 0 | 0 | Explicit or task profile |
| [agent-plugins:ghidra-decompile](/var/home/kaminskia/.agents/skills/ghidra-decompile/SKILL.md) | 16,629 | 0 | 0 | Explicit or task profile |
| [agent-plugins:git-workflow](/var/home/kaminskia/.agents/skills/git-workflow/SKILL.md) | 2,617 | 2 | 42 | Core trial |
| [agent-plugins:github-cli](/var/home/kaminskia/.agents/skills/github-cli/SKILL.md) | 2,617 | 4 | 4 | Core trial |
| [agent-plugins:golang-pro](/var/home/kaminskia/.agents/skills/golang-pro/SKILL.md) | 20,003 | 1 | 1 | Core trial |
| [agent-plugins:greet](/var/home/kaminskia/.agents/skills/migrate-agent-plugin/assets/SKILL.md) | 96 | 0 | 0 | Explicit or task profile |
| [agent-plugins:grill-me](/var/home/kaminskia/.agents/skills/grill-me/SKILL.md) | 4,087 | 0 | 2 | Explicit or task profile |
| [agent-plugins:herdr](/var/home/kaminskia/.agents/skills/herdr/SKILL.md) | 10,216 | 0 | 0 | Explicit or task profile |
| [agent-plugins:humanizer](/var/home/kaminskia/.agents/skills/humanizer/SKILL.md) | 32,395 | 0 | 101 | Explicit or task profile |
| [agent-plugins:impeccable](/var/home/kaminskia/.agents/skills/impeccable/SKILL.md) | 6,695 | 1 | 4 | Explicit or task profile |
| [agent-plugins:include](/var/home/kaminskia/.agents/skills/intent/skills/include/SKILL.md) | 31,916 | 0 | 0 | Explicit or task profile |
| [agent-plugins:intent](/var/home/kaminskia/.agents/skills/intent/SKILL.md) | 51,295 | 0 | 1 | Explicit or task profile |
| [agent-plugins:investigate](/var/home/kaminskia/.agents/skills/intent/skills/investigate/SKILL.md) | 29,429 | 0 | 0 | Explicit or task profile |
| [agent-plugins:journey](/var/home/kaminskia/.agents/skills/intent/skills/journey/SKILL.md) | 30,894 | 0 | 0 | Explicit or task profile |
| [agent-plugins:karpathy-guidelines](/var/home/kaminskia/.agents/skills/karpathy-guidelines/SKILL.md) | 4,075 | 0 | 88 | Explicit or task profile |
| [agent-plugins:last30days](/var/home/kaminskia/.agents/skills/last30days/SKILL.md) | 30,331 | 0 | 1 | Explicit or task profile |
| [agent-plugins:learn-from-resources](/var/home/kaminskia/.agents/skills/learn-from-resources/SKILL.md) | 2,984 | 1 | 1 | Explicit or task profile |
| [agent-plugins:linters](/var/home/kaminskia/.agents/skills/linters/SKILL.md) | 5,537 | 0 | 3 | Core trial |
| [agent-plugins:localize](/var/home/kaminskia/.agents/skills/intent/skills/localize/SKILL.md) | 18,359 | 0 | 0 | Explicit or task profile |
| [agent-plugins:measure](/var/home/kaminskia/.agents/skills/intent/skills/measure/SKILL.md) | 20,777 | 0 | 0 | Explicit or task profile |
| [agent-plugins:mermaid-architecture-diagrams](/var/home/kaminskia/.agents/skills/mermaid-architecture-diagrams/SKILL.md) | 4,765 | 0 | 0 | Explicit or task profile |
| [agent-plugins:mermaid-diagrams](/var/home/kaminskia/.agents/skills/mermaid-diagrams/SKILL.md) | 7,476 | 0 | 1 | Explicit or task profile |
| [agent-plugins:migrate-agent-plugin](/var/home/kaminskia/.agents/skills/migrate-agent-plugin/SKILL.md) | 4,058 | 0 | 0 | Explicit or task profile |
| [agent-plugins:mise](/var/home/kaminskia/.agents/skills/mise/SKILL.md) | 11,493 | 0 | 0 | Explicit or task profile |
| [agent-plugins:no-slop](/var/home/kaminskia/.agents/skills/no-slop/SKILL.md) | 4,046 | 0 | 0 | Explicit or task profile |
| [agent-plugins:nodejs-cli-best-practices](/var/home/kaminskia/.agents/skills/nodejs-cli-best-practices/SKILL.md) | 8,154 | 0 | 0 | Explicit or task profile |
| [agent-plugins:organize](/var/home/kaminskia/.agents/skills/intent/skills/organize/SKILL.md) | 32,820 | 0 | 0 | Explicit or task profile |
| [agent-plugins:philosopher](/var/home/kaminskia/.agents/skills/intent/skills/philosopher/SKILL.md) | 18,581 | 0 | 0 | Explicit or task profile |
| [agent-plugins:podman-quadlet](/var/home/kaminskia/.agents/skills/podman-quadlet/SKILL.md) | 10,113 | 1 | 1 | Core trial |
| [agent-plugins:ponytail](/var/home/kaminskia/.agents/skills/ponytail/SKILL.md) | 3,497 | 0 | 79 | Explicit or task profile |
| [agent-plugins:proof-agent](/var/home/kaminskia/.agents/skills/proof-agent/SKILL.md) | 6,793 | 0 | 1 | Core trial |
| [agent-plugins:python-code-pro](/var/home/kaminskia/.agents/skills/python-code-pro/SKILL.md) | 9,085 | 1 | 23 | Core trial |
| [agent-plugins:python-zipapp](/var/home/kaminskia/.agents/skills/python-zipapp/SKILL.md) | 4,531 | 0 | 0 | Explicit or task profile |
| [agent-plugins:research](/var/home/kaminskia/.agents/skills/research/SKILL.md) | 939 | 1 | 16 | Explicit or task profile |
| [agent-plugins:review-project](/var/home/kaminskia/.agents/skills/review-project/SKILL.md) | 2,356 | 0 | 0 | Explicit or task profile |
| [agent-plugins:rewrite-fidelity](/var/home/kaminskia/.agents/skills/rewrite-fidelity/SKILL.md) | 4,256 | 0 | 17 | Explicit or task profile |
| [agent-plugins:rfc](/var/home/kaminskia/.agents/skills/rfc/SKILL.md) | 6,076 | 0 | 1 | Explicit or task profile |
| [agent-plugins:rust-anything](/var/home/kaminskia/.agents/skills/rust-anything/SKILL.md) | 12,770 | 3 | 3 | Explicit or task profile |
| [agent-plugins:s3-files](/var/home/kaminskia/.agents/skills/s3-files/SKILL.md) | 5,333 | 0 | 0 | Explicit or task profile |
| [agent-plugins:self-improvement](/var/home/kaminskia/.agents/skills/self-improvement/SKILL.md) | 3,007 | 1 | 2 | Explicit or task profile |
| [agent-plugins:sem](/var/home/kaminskia/.agents/skills/sem/SKILL.md) | 6,147 | 0 | 10 | Explicit or task profile |
| [agent-plugins:shell-script-pro](/var/home/kaminskia/.agents/skills/shell-script-pro/SKILL.md) | 12,503 | 0 | 24 | Core trial |
| [agent-plugins:shell-startup-files](/var/home/kaminskia/.agents/skills/shell-startup-files/SKILL.md) | 7,571 | 1 | 1 | Core trial |
| [agent-plugins:simple-english](/var/home/kaminskia/.agents/skills/simple-english/SKILL.md) | 21,585 | 0 | 36 | Explicit or task profile |
| [agent-plugins:skill-distill](/var/home/kaminskia/.agents/skills/skill-distill/SKILL.md) | 10,634 | 1 | 2 | Explicit or task profile |
| [agent-plugins:skilleval](/var/home/kaminskia/.agents/skills/skilleval/SKILL.md) | 10,227 | 1 | 2 | Explicit or task profile |
| [agent-plugins:specify](/var/home/kaminskia/.agents/skills/intent/skills/specify/SKILL.md) | 15,762 | 0 | 0 | Explicit or task profile |
| [agent-plugins:storytelling](/var/home/kaminskia/.agents/skills/intent/skills/storytelling/SKILL.md) | 13,698 | 0 | 0 | Explicit or task profile |
| [agent-plugins:strands-decider](/var/home/kaminskia/.agents/skills/strands-decider/SKILL.md) | 3,039 | 0 | 1 | Explicit or task profile |
| [agent-plugins:strategize](/var/home/kaminskia/.agents/skills/intent/skills/strategize/SKILL.md) | 24,832 | 0 | 0 | Explicit or task profile |
| [agent-plugins:taste-interviewer](/var/home/kaminskia/.agents/skills/taste-interviewer/SKILL.md) | 4,510 | 0 | 0 | Explicit or task profile |
| [agent-plugins:transpose](/var/home/kaminskia/.agents/skills/intent/skills/transpose/SKILL.md) | 15,811 | 0 | 0 | Explicit or task profile |
| [agent-plugins:unslop-ui](/var/home/kaminskia/.agents/skills/unslop-ui/SKILL.md) | 7,612 | 0 | 2 | Explicit or task profile |
| [agent-plugins:waypoint-css](/var/home/kaminskia/.agents/skills/waypoint-css/SKILL.md) | 3,373 | 0 | 1 | Explicit or task profile |
| [agent-plugins:webmcp](/var/home/kaminskia/.agents/skills/webmcp/SKILL.md) | 4,490 | 0 | 2 | Explicit or task profile |
| [agent-plugins:wireframe](/var/home/kaminskia/.agents/skills/intent/skills/wireframe/SKILL.md) | 44,804 | 0 | 0 | Explicit or task profile |
| [agent-plugins:workflow-master](/var/home/kaminskia/.agents/skills/workflow-master/SKILL.md) | 13,747 | 0 | 15 | Core trial |
| [app-69b31dc2110c8191b8b47dc98fe5a052:clean-up-dropbox-content](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/app-69b31dc2110c8191b8b47dc98fe5a052/6.1.0/skills/clean-up-dropbox-content/SKILL.md) | 2,887 | 0 | 0 | Product workflow |
| [app-69b31dc2110c8191b8b47dc98fe5a052:collect-files-with-request](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/app-69b31dc2110c8191b8b47dc98fe5a052/6.1.0/skills/collect-files-with-request/SKILL.md) | 3,294 | 0 | 0 | Product workflow |
| [app-69b31dc2110c8191b8b47dc98fe5a052:find-dropbox-content](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/app-69b31dc2110c8191b8b47dc98fe5a052/6.1.0/skills/find-dropbox-content/SKILL.md) | 2,263 | 0 | 0 | Product workflow |
| [app-69b31dc2110c8191b8b47dc98fe5a052:inspect-dropbox-file](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/app-69b31dc2110c8191b8b47dc98fe5a052/6.1.0/skills/inspect-dropbox-file/SKILL.md) | 2,620 | 0 | 0 | Product workflow |
| [app-69b31dc2110c8191b8b47dc98fe5a052:organize-dropbox-folder](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/app-69b31dc2110c8191b8b47dc98fe5a052/6.1.0/skills/organize-dropbox-folder/SKILL.md) | 2,581 | 0 | 0 | Product workflow |
| [app-69b31dc2110c8191b8b47dc98fe5a052:share-dropbox-content](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/app-69b31dc2110c8191b8b47dc98fe5a052/6.1.0/skills/share-dropbox-content/SKILL.md) | 2,849 | 0 | 0 | Product workflow |
| [app-69b31dc2110c8191b8b47dc98fe5a052:upload-to-dropbox](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/app-69b31dc2110c8191b8b47dc98fe5a052/6.1.0/skills/upload-to-dropbox/SKILL.md) | 3,543 | 0 | 0 | Product workflow |
| [app-69ea4ed2cf7c8191b742ef3622479ddd:Search](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/app-69ea4ed2cf7c8191b742ef3622479ddd/4.0.1/skills/Search/SKILL.md) | 13,920 | 0 | 0 | Product workflow |
| [codex-security:assess-patch-risk](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/codex-security/0.1.33/skills/assess-patch-risk/SKILL.md) | 8,299 | 0 | 0 | Specialist plugin |
| [codex-security:attack-path-analysis](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/codex-security/0.1.33/skills/attack-path-analysis/SKILL.md) | 5,355 | 0 | 0 | Specialist plugin |
| [codex-security:check-skills](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/codex-security/0.1.33/skills/check-skills/SKILL.md) | 5,844 | 0 | 2 | Specialist plugin |
| [codex-security:cloud-findings](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/codex-security/0.1.33/skills/cloud-findings/SKILL.md) | 10,563 | 0 | 0 | Specialist plugin |
| [codex-security:deep-security-scan](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/codex-security/0.1.33/skills/deep-security-scan/SKILL.md) | 3,127 | 0 | 0 | Specialist plugin |
| [codex-security:define-security-policy](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/codex-security/0.1.33/skills/define-security-policy/SKILL.md) | 5,982 | 0 | 0 | Specialist plugin |
| [codex-security:finding-discovery](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/codex-security/0.1.33/skills/finding-discovery/SKILL.md) | 5,076 | 0 | 0 | Specialist plugin |
| [codex-security:fix-finding](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/codex-security/0.1.33/skills/fix-finding/SKILL.md) | 18,461 | 0 | 1 | Specialist plugin |
| [codex-security:propose-security-hardening](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/codex-security/0.1.33/skills/propose-security-hardening/SKILL.md) | 5,026 | 0 | 0 | Specialist plugin |
| [codex-security:publish-findings](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/codex-security/0.1.33/skills/publish-findings/SKILL.md) | 11,118 | 0 | 0 | Specialist plugin |
| [codex-security:resolve-dependency-alert](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/codex-security/0.1.33/skills/resolve-dependency-alert/SKILL.md) | 2,548 | 0 | 0 | Specialist plugin |
| [codex-security:security-diff-scan](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/codex-security/0.1.33/skills/security-diff-scan/SKILL.md) | 5,405 | 0 | 0 | Specialist plugin |
| [codex-security:security-scan](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/codex-security/0.1.33/skills/security-scan/SKILL.md) | 2,972 | 0 | 0 | Specialist plugin |
| [codex-security:threat-model](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/codex-security/0.1.33/skills/threat-model/SKILL.md) | 2,986 | 0 | 0 | Specialist plugin |
| [codex-security:threat-model-visualize](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/codex-security/0.1.33/skills/threat-model-visualize/SKILL.md) | 19,102 | 0 | 0 | Specialist plugin |
| [codex-security:track-findings](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/codex-security/0.1.33/skills/track-findings/SKILL.md) | 13,459 | 0 | 0 | Specialist plugin |
| [codex-security:triage-finding](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/codex-security/0.1.33/skills/triage-finding/SKILL.md) | 8,394 | 0 | 0 | Specialist plugin |
| [codex-security:validation](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/codex-security/0.1.33/skills/validation/SKILL.md) | 4,619 | 0 | 0 | Specialist plugin |
| [codex-security:verify-fix](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/codex-security/0.1.33/skills/verify-fix/SKILL.md) | 4,193 | 0 | 0 | Specialist plugin |
| [codex-security:vulnerability-writeup](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/codex-security/0.1.33/skills/vulnerability-writeup/SKILL.md) | 5,571 | 0 | 0 | Specialist plugin |
| [pages:maintain-space](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/pages/0.1.26/skills/maintain-space/SKILL.md) | 6,600 | 0 | 0 | Product workflow |
| [pages:manage-schedules](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/pages/0.1.26/skills/manage-schedules/SKILL.md) | 7,719 | 0 | 0 | Product workflow |
| [pages:organize-space](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/pages/0.1.26/skills/organize-space/SKILL.md) | 8,959 | 0 | 0 | Product workflow |
| [pages:write-page](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/pages/0.1.26/skills/write-page/SKILL.md) | 10,721 | 0 | 0 | Product workflow |
| [rea:reverse-engineer-anything](/var/home/kaminskia/.codex/plugins/cache/rea/rea/6.10.1/skills/reverse-engineer-anything/SKILL.md) | 48,164 | 0 | 2 | Specialist plugin |
| [sites:sites](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/sites/1.1.7/skills/sites/SKILL.md) | 13,743 | 0 | 6 | Product workflow |
| [sites:sites-remix](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/sites/1.1.7/skills/sites-remix/SKILL.md) | 7,348 | 0 | 0 | Product workflow |
| [visualize:visualize](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/visualize/1.0.89/skills/visualize/SKILL.md) | 31,059 | 0 | 0 | Product workflow |
| [work-pets:create-pet](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/work-pets/0.1.6/skills/create-pet/SKILL.md) | 17,353 | 0 | 0 | Product workflow |
| [work-pets:pets](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/work-pets/0.1.6/skills/pets/SKILL.md) | 3,552 | 0 | 0 | Product workflow |
| [work-pets:update-pet](/var/home/kaminskia/.codex/plugins/cache/openai-curated-remote/work-pets/0.1.6/skills/update-pet/SKILL.md) | 4,272 | 0 | 0 | Product workflow |

## Effective MCP and app inventory

Direct, literal nested tool invocations in recorded Code Mode calls. Counts exclude listing, searching and dynamically selected tool names. A zero means no literal dispatch detected. The current prompt defers these namespaces.

| Namespace | Astra invocations | All prior invocations | Proposed treatment |
|---|---:|---:|---|
| `mcp__browser39` | 8 | 9 | Browser-backed research |
| `mcp__codex_apps__atlassian` | 0 | 0 | Managed, task-specific |
| `mcp__codex_apps__chatgpt_space` | 0 | 0 | Managed, task-specific |
| `mcp__codex_apps__codex_document_control` | 0 | 0 | Managed, task-specific |
| `mcp__codex_apps__context7` | 0 | 6 | Alternate docs route |
| `mcp__codex_apps__dropbox` | 0 | 0 | Managed, task-specific |
| `mcp__codex_apps__exa` | 0 | 1 | Managed, task-specific |
| `mcp__codex_apps__github` | 0 | 220 | Managed, task-specific |
| `mcp__codex_apps__hotline` | 0 | 0 | Managed, task-specific |
| `mcp__codex_apps__linear` | 0 | 0 | Managed, task-specific |
| `mcp__codex_apps__pets` | 0 | 0 | Managed, task-specific |
| `mcp__codex_apps__plugin_management` | 0 | 0 | Managed, task-specific |
| `mcp__codex_apps__safety_settings` | 0 | 0 | Managed, task-specific |
| `mcp__codex_apps__search_service` | 0 | 0 | Managed, task-specific |
| `mcp__codex_apps__sites` | 0 | 8 | Managed, task-specific |
| `mcp__codex_apps__wallet` | 0 | 0 | Managed, task-specific |
| `mcp__codex_apps__wolfram` | 0 | 0 | Managed, task-specific |
| `mcp__codex_security` | 0 | 0 | Security workflow |
| `mcp__codex_tui` | 2 | 2 | Local session operations |
| `mcp__context7` | 2 | 53 | Primary library-docs route |
| `mcp__openaiDeveloperDocs` | 0 | 1 | OpenAI product docs |
| `mcp__rust_anything` | 0 | 0 | Rust migration profile |

Direct `linear` is disabled. Plugin-provided `rea` failed startup and was absent from the current deferred list. Neither has a row in the advertised inventory.
