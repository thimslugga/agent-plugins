---
name: self-improvement
description: Capture reusable lessons from agent mistakes, failed assumptions, or hard-won fixes in existing skills. Use when asked to learn from an incident, prevent a repeat, turn a lesson into a skill, or check or sync skill guidance against upstream changes.
---

# Self-Improvement

Turn a verified lesson into guidance an agent can apply before the same problem recurs. Search existing skills before proposing any new skill.

## Reflect on the work

Repeated errors, several unsuccessful fixes, a silent wrong result, a corrected assumption, and a simpler solution found late are good reasons to reflect. A complex task can also reveal a useful technique. Finish or stabilize the active task first unless the finding affects its correctness. Read [Reflection and skill template](references/reflection.md) when capturing a lesson.

1. Identify the symptom, the cause supported by the available evidence, and what confirmed the fix. Mark unconfirmed causes as hypotheses. State the circumstances where the lesson applies and the smallest check or action that would have helped.
2. Search the active repository and relevant installed skill catalogs. Use `rg --files --hidden -g SKILL.md -g '!.git' <skill-root>` and search for the symptom, tool, and prevention technique. Include symlinked skill folders when searching a catalog (`rg --follow`). Read the candidates' instructions and relevant references before deciding.
3. If a skill already covers the case, apply that guidance and record the outcome in your reply. If coverage is partial, propose or make a focused edit to the best-matching skill. Create a skill only when the lesson is likely to recur, has a distinct use case, and would be hard to find within existing guidance. Put repository conventions in the repository's guidance and code defects in the affected code or tests when those are the natural homes for the lesson.
4. Make persistent edits when the user's request or a standing instruction authorizes skill maintenance at that scope. Otherwise, give the lesson and the proposed change in the reply. Prefer the repository's skill tree for project-specific guidance. For an installed skill, resolve its symlink and confirm the owner and writable source before editing.
5. Check the result against the original incident and a similar case outside the rule's scope. For skill edits, verify the frontmatter, local links, and any examples or commands that changed. Use the available skill validator and follow the collection's conventions. Report the lesson, the change or proposal, and the verification result.

## Check freshness or sync upstream

Read [Upstream sync and freshness](references/upstream-sync.md) for an upstream change, a platform release, an audit request, or a documentation mismatch. Compare the relevant guidance against current sources and report the drift. An audit authorizes inspection. A request to apply or sync updates also authorizes scoped edits to the intended skill collection.

