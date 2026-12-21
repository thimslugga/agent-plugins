# The Archetype Team

Five Claude Code subagents built from Boris Cherny's observation that as engineering,
product, design and data science melt into one kind of role, what's left to distinguish
people isn't their function — it's the **phase of the work**.

> 1. **Prototyper** — comes up with brand new ideas; churns out many ideas, most of which don't ship
> 2. **Builder** — quickly turns a prototype/idea into production-grade product/infra
> 3. **Sweeper** — cleans up the UI, simplifies the code and system, unships, optimizes performance
> 4. **Grower** — takes a product that has been built and iterates on it to improve product-market fit
> 5. **Maintainer** — owns a mature system to make it secure, reliable, fast, and efficient as it scales
>
> — [@bcherny](https://x.com/bcherny/status/2071379474277613732), June 2026

## Install

```bash
/plugin marketplace add thimslugga/agent-plugins
/plugin install borris-cherny-archetype@agent-plugins
```

Verify inside Claude Code with `/agents` - you should see all five.

## Layout

```text
plugin.json                      portable Agent Plugins manifest
.claude-plugin/plugin.json       identical copy for Claude Code
agents/                          prototyper, builder, sweeper, grower, maintainer (Claude Code)
commands/                        /lifecycle, /handoff, /roundtable (Claude Code)
skills/archetype-team/           charter, routing, handoff protocol, handoff template (portable)
```

Per project, the agents write `docs/handoffs/<slug>.md` (one append-only file per
work item) and the Prototyper writes disposable output under `spikes/`
(gitignore it).

## Usage

```text
/lifecycle the export pipeline
  → reads the repo, diagnoses the stage, names the archetype to invoke

Use the prototyper subagent to explore three ways to do incremental sync
  → three disposable spikes under spikes/, plus a KILL/KEEP/PROMOTE call

/handoff incremental-sync builder
  → runs the prototyper's exit gate, advances status, briefs the builder

/roundtable should we add a plugin system?
  → all five weigh in in parallel, then the conflicts get reconciled
```

Or just describe the work and let the lead session route it — that's what the
`description` field in each agent is for.

## The three design decisions worth knowing about

**The Sweeper has no `Write` tool.** It can read, edit and delete, but it cannot create
files. Its unit of progress is the negative diff, and the cheapest way to enforce that
is at the tool boundary rather than in the prompt. If a Sweeper run ends with a positive
line count, something went wrong.

**Every archetype has an exit gate.** `/handoff` refuses to advance the status until the
outgoing archetype's gate passes — three genuinely distinct spikes for the Prototyper, a
filled-in definition-of-done for the Builder, before/after numbers for the Sweeper, a
written hypothesis per change for the Grower, an owner and expiry on every accepted risk
for the Maintainer. Agents are agreeable by default; the gate is what stops "done"
from meaning "I stopped."

**Handoff docs are append-only and carry a debt ledger.** Each archetype inherits the
previous one's shortcuts explicitly rather than discovering them. The stage log is
never edited, only appended — the archaeology is the point.

## Where the archetypes should disagree

The team is only useful if the tensions stay live. The four that matter most:

| Tension               | The argument                                       |
| --------------------- | -------------------------------------------------- |
| Prototyper vs Builder | learn more first, or commit now?                   |
| Builder vs Sweeper    | build the abstraction, or wait for the third case? |
| Grower vs Maintainer  | ship the experiment, or protect the error budget?  |
| Sweeper vs Grower     | delete the underused feature, or grow it?          |

`/roundtable` exists to surface these rather than average them away. The Maintainer has
a standing right to block; the Grower has a standing right to demand a measurement.

## Team composition by stage

Weight your invocations by where the product actually is:

| Stage       | Weight toward               |
| ----------- | --------------------------- |
| Pre-PMF     | Prototyper ×3, Builder ×1   |
| Finding fit | Prototyper, Grower, Builder |
| Post-PMF    | Grower, Builder, Sweeper    |
| Scaling     | Maintainer, Sweeper, Grower |
| Mature      | Maintainer ×2, Sweeper      |

## Customising

The agents assume a house stack (Fedora / Amazon Linux 2023, Python, Go, Rust, Bash,
Ansible, Flask/FastAPI, vanilla JS with Bootstrap/Vue/chart.js, `vi` over `nano`, no
Django, no React). That lives in one place — the **House stack** section of `skills/archetype-team/references/charter.md`
— plus a short *Stack constraints* block in `prototyper.md` and `builder.md`. Edit those
three spots and the whole team follows.

All five agents are pinned to `model: opus`. Drop the Sweeper and Maintainer to
`model: sonnet` if you want to cut cost on the mechanical passes, or set
`model: inherit` to follow the lead session.
