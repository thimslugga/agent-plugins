---
name: five-whys
description: 'Find the root cause of a problem by asking "why?" repeatedly, each answer becoming the next question, until the cause is one you can act on. Use when the user asks for a root cause, a postmortem or incident review, "why does this keep happening", "five whys", "5 whys", or "dig into the cause", and when a bug, outage, failed build or process defect has been patched but the underlying cause is unknown. Enforces evidence-backed answers, branching when a step has several causes, and a fix aimed at the process rather than the symptom.'
license: MIT
metadata:
  version: '1.0'
  source: https://en.wikipedia.org/wiki/Five_whys
---

# Five Whys

Iterative questioning to reach the root cause of a problem. State the problem, ask why it
happened, then ask why about that answer, and repeat. Sakichi Toyoda developed it; Taiichi
Ohno popularized it in the Toyota Production System. It is part of Kaizen, lean and Six Sigma.

## Procedure

1. **Define the problem.** One observable, specific statement of what went wrong, where and
   when. "Builds are flaky" is vague. "`ci/test-api` failed on 4 of the last 20 main builds
   with a connection timeout" is usable.
2. **Ask "Why did this happen?"** Answer from evidence: logs, code, config, data, or something
   the user told you. If you cannot back an answer, mark it as a hypothesis and say how to
   verify it. Do not guess and continue as if it were fact.
3. **Ask why about that answer.** Each answer becomes the subject of the next question.
4. **Stop at an actionable root cause.** Five is a guideline. Stop sooner if the cause is
   already something you can fix and that would prevent recurrence. Go deeper if the answer
   is still a symptom. Good stopping signs: the cause is a missing or broken process, a design
   gap, or a decision, not a person or a one-off event.
5. **Fix the root cause, not only the symptom.** Name the immediate fix and the preventive
   fix separately. Then check the fix: if it had been in place, would the original problem
   have been avoided?

## Output format

Use a table, one row per step, with the evidence for each answer:

| # | Why? | Answer | Evidence |
|---|---|---|---|
| 1 | Why did X fail? | ... | log line, file:line, command output |

Then give:

- **Root cause**: one sentence.
- **Immediate fix**: contains the damage now.
- **Preventive fix**: changes the process or system so it cannot recur.
- **Unverified links**: any step still a hypothesis, and the check that would confirm it.

## Known weaknesses, and how to work around them

The technique is simple, and that causes predictable failures. Guard against each:

- **Stopping at a symptom.** Investigators often halt at the first plausible answer. Ask
  whether the answer is itself something that has a cause.
- **Limited by what you know.** The chain cannot go past the investigator's knowledge. Read
  logs and code, and ask the user, rather than reasoning from memory.
- **Arbitrary depth.** The fifth why is not magic. Judge by actionability, not by count.
- **Single-chain bias.** Each answer may have several causes. When one does, branch: run a
  separate chain per cause (a tree, or a fishbone diagram) and report each root cause.
- **Blaming people.** "Someone forgot" ends the inquiry without predicting or preventing
  anything. Ask why the system allowed the mistake.
- **Different people, different answers.** Show the evidence so the chain can be checked and
  challenged.

If a problem is complex, has many interacting causes, or the chain keeps branching, say that
Five Whys is too blunt and suggest a fuller root cause analysis: a fishbone (Ishikawa)
diagram, 8D, or why-because analysis.

## Example

Problem: bolts are cross-threading in engine blocks.

1. Why? The threads are not cut cleanly.
2. Why? The lathe's cutting tool was not changed that day.
3. Why? The replacement tool bin was empty.
4. Why? The bin's contents fell under the shelves.
5. Why? A shelf foot rusted through and the shelves became unstable.

Replacing the shelf foot fixes the instance. The root cause is that no process inspects the
shelving. Fixing that process prevents the recurrence.

## Related

Fishbone diagram, 8D, issue tree, Socratic questioning. To close the class of mistake once the
root cause is found, pair with the `poka-yoke` skill.
