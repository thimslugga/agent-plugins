# Reflection and skill template

Capture a lesson in a few lines. Use these fields in the reply or proposed patch as needed.

| Field | What to capture |
| --- | --- |
| Symptom | The visible failure, unexpected result, or costly workaround. |
| Cause and evidence | The assumption or condition that caused it, plus the check that confirmed it. |
| Scope | The platforms, versions, or circumstances where the lesson applies. |
| Prevention | A concrete action and the result that shows it worked. |
| Destination | The existing skill and section, or the distinct trigger that justifies a new skill. |

For a technical error, include a recognizable symptom and a verification command when useful. For a silent error, name the invariant or expected result to check. For a simplification, name the condition under which the simpler approach works. Use minimal examples and omit credentials, personal data, and incident-specific details that add no value.

For an existing skill, put the new guidance next to the related rule or example. Change its discovery description only if the update changes when people should reach for it. If the skill was available during the incident, check whether discovery, wording, or execution was the actual problem before adding instructions.

For a new skill, use the collection's initializer if available. Otherwise, create `SKILL.md` in a directory named for the skill and use this starting structure. Replace `skill-name` and every bracketed field. Add references when they help someone apply the lesson.

```markdown
---
name: skill-name
description: >-
  [The task this skill supports and when to use it.]
---

# [Skill title]

[When this procedure applies.]

1. [Identify the relevant condition or symptom.]
2. [Apply the remedy or run the preventive check.]
3. [Verify the outcome and state what to do if the check fails.]
```
