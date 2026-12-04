---
name: proof-agent
description: Independently verify completed Git changes or run a work-prover loop with a separate adversarial reviewer. Use when asked for proof of work, an independent verification verdict, or an adversarial review of a patch or completed coding task.
metadata:
  triggers: proof of work, adversarial review, work prover, independent verification
  role: reviewer
  scope: review
  output-format: report
  domain: quality
  related-skills: code-review-and-quality
---

# Proof Agent

Have an independent reviewer try to falsify the work against the original request. The worker may run its own checks, but only a fresh reviewer session can issue the independent verdict.

The coordinating session needs Git and Python 3.10 or later.

## Core Workflow

1. Identify the original request, acceptance criteria, and change scope. For a build-and-prove request, record the baseline before editing. For review of existing work, use the requested commit range or working-tree scope. Keep unrelated edits and sensitive material out of the packet by scoping the paths. If the change cannot be isolated, report the scope limitation.
2. For a build-and-prove request, complete the implementation and worker checks before taking the review snapshot. For review only, leave the work as supplied.
3. [Capture the diff](#capture-the-diff) alongside the original request and any user-supplied acceptance criteria. Keep the worker's summary, test results, and prior verdicts out of the packet and reviewer brief.
4. [Start a fresh reviewer](#start-the-reviewer) with the packet.
5. [Check and act on the verdict](#check-and-act-on-the-verdict). An edit requires a new capture and a fresh reviewer.

## Capture the diff

Save the original request as `request.md` in a private temporary directory outside the checkout. Use the [request template](assets/request.md) if the request and acceptance criteria were supplied separately. From the target repo, run the bundled [proof.py](scripts/proof.py) with the absolute path to the skill. Keep the packet and eventual `verdict.json` beside the request.

```bash
: "${skill_dir:?Set the skill directory}" "${review_dir:?Set the private review directory}"
python3 "${skill_dir}/scripts/proof.py" --request "${review_dir}/request.md" >"${review_dir}/packet.md"
```

The default captures staged changes relative to `HEAD`, unstaged changes, and non-ignored untracked files. Add `--base REF` for a different baseline and repeat `--path PATH` for literal repository-relative files or directories. Add `--head REF` to review committed changes only. Use the two endpoints of the intended comparison. For a branch review, use its merge base with the target branch as `--base`.

For a request to verify dependency pins or remote Actions refs, collect [public-source fact checks](references/fact-checks.md) before sending the packet.

## Start the reviewer

Use a fresh reviewer with no worker history. Give it only the packet and, if needed, read-only access to the relevant source context. The packet includes the [review instructions](references/reviewer.md) and [verdict template](assets/verdict.json). Review is static by default. When acceptance requires runtime evidence, have the reviewer record the missing evidence unless it can independently observe an authorized check.

| Harness     | Start the reviewer                                                                         |
| ----------- | ------------------------------------------------------------------------------------------ |
| Claude Code | Use a fresh `Agent` with isolated context and no edits, or a separate Claude Code session. |
| Codex       | Use a fresh subagent without a thread fork, or a separate read-only Codex session.         |
| Kiro        | Use an isolated subagent when enabled, or a separate Kiro chat without resume.             |
| Pi          | Start a separate Pi session without resume. The workflow needs no subagent extension.      |

Use a separate session whenever delegation is unavailable or would inherit the worker's reasoning. In a separate session, paste the packet or ask the reviewer to read it. Use a neutral directory for a packet-only review. If no independent reviewer can run, report `PARTIAL` with the blocker. Leave the packet ready for a later reviewer.

### Optional reviewer profiles

To register `proof-reviewer` as a project subagent, copy the matching profile into the project directory below. Give it the packet in a fresh invocation. The coordinating session saves the returned JSON and checks the verdict.

| Harness     | Profile                                           | Project directory |
| ----------- | ------------------------------------------------- | ----------------- |
| Claude Code | [proof-reviewer.md](agents/proof-reviewer.md)     | `.claude/agents/` |
| Codex       | [proof-reviewer.toml](agents/proof-reviewer.toml) | `.codex/agents/`  |
| Kiro CLI    | [proof-reviewer.json](agents/proof-reviewer.json) | `.kiro/agents/`   |

Codex subagents inherit the parent session's sandbox. Start a separate read-only Codex session if you need the harness to enforce read-only access.

For a packet-only review with Pi, run this from the private review directory. Pi reads the packet as a prompt attachment and writes the reviewer's response to stdout.

```bash
pi --print --no-session --no-tools --no-extensions --no-mcp --no-skills --no-context-files \
    @packet.md 'Review the attached packet and return its requested JSON.' >verdict.json
```

## Check and act on the verdict

Save the reviewer's JSON unchanged. Rerun the helper from the same repository with the same scope and the report path.

```bash
: "${skill_dir:?Set the skill directory}" "${review_dir:?Set the private review directory}"
python3 "${skill_dir}/scripts/proof.py" --request "${review_dir}/request.md" --report "${review_dir}/verdict.json"
```

- `PASS` (0) means the reviewer found evidence for the criteria within the stated scope. Report the scope and strongest evidence.
- `FAIL` (1) means the reviewer found a concrete defect. Report it with its location. If remediation is in scope, send the findings to the worker, regenerate the packet after fixes, and use another fresh reviewer. Stop after three total review rounds by default, or sooner if further fixes require a scope decision.
- `PARTIAL` (3) means evidence is missing. Report the verified checks and the gaps.
- Exit 2 means capture failed or the report is malformed or stale. Resolve the capture error or obtain a new reviewer verdict for the current packet before using it.

The helper binds a report to the captured request and Git diff. Evidence and reviewer independence depend on how the review was run. Report any limits, including omitted context or runtime checks.
