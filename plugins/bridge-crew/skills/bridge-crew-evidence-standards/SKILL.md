---
name: bridge-crew-evidence-standards
description: The shared contract for gathering evidence and evaluating it — what counts as a source, how claims are labelled by confidence, and how retrieval hands off to analysis. Use this whenever gathering material to answer a question, citing a file or command, assessing whether evidence supports a conclusion, or reporting findings that another agent will reason over. Consult it before writing any report containing factual claims, including ones that seem obvious enough not to need sourcing.
---

# Evidence standards

A shared vocabulary between the agent that gathers and the agent that evaluates.
It exists because the gap between them is where conclusions go wrong invisibly:
material that was never retrieved leaves no trace in the report that follows.

## What counts as a source

Every claim carries provenance in one of these forms. Nothing else qualifies.

| Kind | Form |
|---|---|
| Code, config, text | `path/to/file.py:142` — a path alone is insufficient |
| Command output | the exact command, plus the relevant lines of its output |
| Web material | the URL, plus the date retrieved |
| Prior conclusion | the agent and task that established it, not a restatement |

Excerpt the relevant span, never the whole file. Excerpt rather than paraphrase:
paraphrase at gather time destroys detail that analysis may need, and the loss
is undetectable downstream.

## Confidence labels

Every claim in a report carries exactly one. Never blend them in a sentence.

- **VERIFIED** — directly observed in a source, cited above.
- **INFERRED** — a conclusion drawn from verified claims. State which ones.
- **UNVERIFIED** — plausible, asserted by someone, not checked. Includes
  anything a comment, docstring, or README says about behavior. Documentation
  is a claim about the system, not an observation of it.
- **ABSENT** — searched for, not found. This is a finding, not a blank.

An unlabelled claim reads as VERIFIED to whoever consumes the report. That is
how an assumption becomes a fact without anyone deciding it should.

## Negative results are mandatory

A report of what was found, without what was sought and missed, cannot be
assessed for completeness. The evaluator has no way to tell a thorough sweep
from a lucky one.

Every retrieval report states:

- **QUERY EXECUTED** — the actual searches, paths, and commands
- **NO DATA AVAILABLE** — every query that returned nothing, listed explicitly
  (each one is an **ABSENT** finding in the labels above)
- **COVERAGE** — what was deliberately not searched, and why

Absence of evidence and evidence of absence are different findings, and the
difference is usually the coverage statement. "No authentication middleware in
`src/`" and "no authentication middleware anywhere" require different sweeps.

## The retrieval boundary

**Gathering and evaluating are separate jobs and must not be done in one pass.**

The agent that gathers does not rank, prioritise, characterise material as
relevant or concerning, or draw conclusions. Deciding what matters is a
judgment, and a gatherer making it has filtered the corpus that the evaluator
believes to be complete. The evaluator then reasons correctly over a partial
picture and has no way to detect it.

The agent that evaluates does not run bulk searches. Reading a specific file to
check a specific claim is verification; sweeping a tree is retrieval, and doing
it burns context that belongs to analysis.

### Reading a retrieval report

Read **NO DATA AVAILABLE** and **COVERAGE** before the results. Gaps determine what the
results can support, and a gap discovered after forming a conclusion tends to
get rationalised rather than acted on.

Where coverage is insufficient, order another retrieval. Requesting more data is
not a delay — it is the correct action, and it is cheaper than a confident
wrong answer.

### Scoping a retrieval request

Issue several narrow requests in parallel rather than one broad one. A broad
query leaves the gatherer room to decide what matters, which is the one thing it
must not do. Narrow queries also produce meaningful ABSENT results: "no retry
logic in `client.py`" is actionable, "nothing interesting found" is not.

## Sufficiency

Before reporting a conclusion, answer explicitly: does this evidence support the
claim, or does it merely fail to contradict it?

Those are different, and the second is far more common. If the evidence only
fails to contradict, say so and name the retrieval that would settle it.
