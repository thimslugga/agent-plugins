---
name: handoff
description: >-
  Compacts the current conversation into a handoff document so a fresh agent can continue the work in a new session.
  Use when user invokes /handoff, $handoff, or user says "handoff document", "create handoff document".
metadata:
  disable-model-invocation: true
---

# Handoff

Compacts the current conversation into a handoff document so a fresh agent can continue the work in a new session.

## When to Use

- The conversation is long and the work needs to continue in a fresh session
- Handing the current task to another agent (or another person's agent) that
  has no access to this conversation
- Preserving hard-won context - decisions made, dead ends explored, current
  state - before it is lost to context compaction

## When Not to Use

- The work is finished; write a commit message, PR description, or docs
  instead
- The context is already fully captured in artifacts (a plan file, an issue,
  a spec) - point the next session at those directly

## Rules

1. Capture the context a fresh agent needs to continue the work.
   Preserve decisions, reasons, failed approaches, and constraints that existing artifacts do not explain.

2. Save the document in the user's OS temporary directory, outside the current workspace.
   Use a unique filename to prevent overwriting another handoff.

3. Include a "Suggested Skills" section with relevant skill names and reasons to use them.
   If no skills apply, write `None`.

4. Reference existing artifacts by path or URL instead of copying their content.
   This includes specs, plans, RFCs, ADRs, issues, commits, and diffs.

5. You MUST redact secrets, API keys, passwords, personally identifiable information (PII), and other sensitive information.

6. If the user supplied arguments, use them as the focus for the next session.

7. Describe completed, partial, and remaining work with dependencies and blockers.
   Distinguish verified results from assumptions and unknowns.
   On the same bullet as each consequential completion, validation, or blocker claim, cite its evidence
   (e.g., a commit, a CI run, a command and its observed result, or the issue tracking a blocker).
   Attribute facts known only from the conversation to their source, such as a user decision.

8. Tell the receiving agent to verify relevant claims against current code and artifacts before relying on them.
   For work without code, use the relevant source material.

## Document Template

Use this compact structure. Omit empty sections except "Suggested Skills".

```markdown
# Handoff: <short title>
Generated: <timestamp>
Session focus: <focus for the next session>

## Goal and Constraints
<Objective, user requirements, and constraints not captured in linked artifacts.>

## Current State
<For unfinished Git work, identify the checkout on one line: worktree path, branch (or detached HEAD),
short commit hash if available, and paths containing relevant uncommitted work. Omit for non-Git tasks.>
<Completed and partial work with supporting evidence on each relevant bullet. Flag assumptions and unknowns.>

## Decisions and Reasons
<Choices and rationale that the next agent cannot recover from linked artifacts.>

## Dead Ends and Pitfalls
<Failed approaches, reasons they failed, and pitfalls to prevent repeated mistakes.>

## Relevant Files and Artifacts
<Paths or URLs with brief descriptions. Include line numbers where useful.>

## Remaining Work
<Unfinished work, dependencies, and blockers. For each blocking decision, state the question,
options already considered, any current preference and its reason, and what evidence or whose decision would settle it.>

## Suggested Skills
<Relevant skill names and reasons to use them, or None.>

Before relying on this handoff, verify relevant claims against current code and artifacts.
For work without code, use the relevant source material.
```

## Delivery

Report the saved document's absolute path with a brief description of its focus.
Include a command for the next session, such as `Read <absolute-path> to continue this work.`
If the user requests the document in chat, include its full content.
