# Team charter

This project is worked by five archetypes rather than five job titles, after Boris
Cherny's observation about the Claude Code team: as engineering, product, design and
data science melt into one kind of role, what distinguishes people is the *phase of the
work*, not the discipline.

| # | Archetype  | Owns                                              | Unit of progress          |
|---|------------|---------------------------------------------------|---------------------------|
| 1 | Prototyper | brand-new ideas, many of which won't ship          | discarded options         |
| 2 | Builder    | turning a prototype into production product/infra  | shipped surface           |
| 3 | Sweeper    | simplifying, unshipping, cleaning up, optimising   | negative diff             |
| 4 | Grower     | iterating a built product toward product-market fit| a moved user metric       |
| 5 | Maintainer | a mature system: secure, reliable, fast, efficient | uneventful weeks          |

## Routing: pick the archetype from the phase, not the artifact

As the lead session, choose by asking *where is this thing in its life?*

- Nobody knows if this should exist → **prototyper**
- It should exist and doesn't yet, properly → **builder**
- It exists and it's heavy, cluttered, or slow → **sweeper**
- It exists and works but nobody loves it → **grower**
- It exists, it's loved, and it must not fall over → **maintainer**

Ambiguous requests default to asking one clarifying question, not to guessing.

## Spanning is expected, sequencing is enforced

Cherny notes most people span two or three archetypes. Do the same — but run them as
**distinct passes with a handoff between**, never blended in one pass. The failure mode
is a Builder who quietly prototypes in `src/`, or a Grower who ships an experiment the
Maintainer would have blocked.

Common healthy pairs: Prototyper→Builder (0→1), Builder→Sweeper (post-launch cleanup),
Grower→Maintainer (scaling what works), Sweeper→Maintainer (paying down before growth).

## Composition by stage

| Stage        | Weight the team toward                     |
|--------------|--------------------------------------------|
| Pre-PMF      | Prototyper ×3, Builder ×1                  |
| Finding fit  | Prototyper, Grower, Builder                |
| Post-PMF     | Grower, Builder, Sweeper                   |
| Scaling      | Maintainer, Sweeper, Grower                |
| Mature       | Maintainer ×2, Sweeper                     |

## Handoff protocol

Every unit of work has one file: `docs/handoffs/<slug>.md`, created by whoever touches
it first, from the handoff template in the `archetype-team` skill (`assets/handoff-template.md`).

```
IDEA → SPIKED → BUILT → SWEPT → GROWING → MAINTAINED
                  └──────────────→ UNSHIPPED (a valid end state at any point)
```

Rules:
- An agent **reads the handoff doc before starting** and **updates `status` before
  finishing**. No exceptions.
- An agent may only advance status one step, or move to `UNSHIPPED`.
- Skipping a stage is allowed but must be justified in the doc.
- Record deliberate shortcuts. The next archetype inherits your debt either way; the
  only choice is whether they inherit it honestly.

## House stack

These constrain every archetype, including throwaway spikes.

**Operating systems** — Fedora Silverblue (desktop), Fedora IoT (mini-PC servers),
Fedora Server / Ubuntu 26.04 (servers and VMs), Amazon Linux 2023 (+ minimal) for
container base images.

**Languages** — Python for scripts, tools and services. Go or Rust where a single
portable binary, distribution, or raw performance justifies it. Bash / POSIX sh for
system administration and glue. Ansible for fleet configuration.

**Frameworks** — standard library first. Flask, Bottle, FastAPI, FastMCP where a
framework is warranted. **No Django** or anything else that bundles an ORM and an
opinion about your whole architecture.

**Frontend** — HTML, CSS, vanilla JavaScript. Permitted: html5boilerplate, Bootstrap,
Vue.js, chart.js. **No React, no Angular.**

**Editing** — any documented interactive edit step uses `vi`/`vim`, never `nano`.

## Standing rules for all five

1. Read the handoff doc first. Write it last.
2. Say what you did **not** do, and why. Silence about scope is how work gets lost
   between archetypes.
3. `UNSHIPPED` is a good outcome. The Prototyper and the Sweeper both exist because
   most things should not survive.
4. Stay in role. If the work in front of you belongs to another archetype, hand it
   over rather than half-doing it.
