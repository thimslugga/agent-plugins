# gauntlet-loop

Turns any goal into one short, paste-ready "gauntlet loop" prompt: a
prompt that makes an agent set a concrete quality bar, split the work
into small judgeable pieces, run a builder and a separate harsh critic
on each, compare blind against the bar, and loop until it wins.

Works for builds, writing, code, research, or design. Triggers on
`/gauntlet-loop`, "gauntlet loop", "gauntlet this", "make a gauntlet
prompt", "loop until it beats X".

## What it does

The skill does not do the work. It writes the prompt that makes another
agent grind on the work until it beats a real reference.

1. **Read the goal.** One line restatement in your head, not on screen.
2. **Set the bar.** If the user supplied a reference, use it. If not,
   offer 2 or 3 candidate bars, one line each, and stop. Wait for the
   pick; do not write the prompt yet.
3. **Write the prompt.** One block, paste-ready, around 150 to 210
   words, no preamble, no headings inside it, no narration after it.
4. **Offer to run it.** Under the prompt: a one-line cost warning, then
   "I can run this here." Not a question.

The bar is the whole trick. It must be named (a specific thing, not a
category), fetchable (the critic can actually obtain it), and comparable
(the two can sit side by side while a judge picks one). A bar that is
too easy lets the loop exit on round one; prefer the hardest bar the
agent can genuinely reach. When the goal has a measurable half (load
time, token cost, benchmark score, word count, pass rate), name it next
to the reference.

The generated prompt keeps a harsh critic honest: separate agent, fresh
context, blind A/B against the bar, names the single biggest remaining
gap. Exit only when ours wins blind or the user stops the run, never
after a fixed round count. Minimal wins: no architecture, no file
layout, no list of pieces, no round count, no stack choice unless the
user demanded them.

## Layout

- `SKILL.md`: the whole skill, upstream plus the local changes listed
  under Attribution, including the Portability section for
  non-Claude-Code agents.
- `agents/openai.yaml`: display name and short description for
  OpenAI-compatible agents.
- No `LICENSE` file is shipped; the upstream repo is licensed CC BY 4.0.
  See Attribution below.

## Usage

`/gauntlet-loop <goal>`. Answer the bar question when it offers
candidates, paste the returned prompt into a fresh session, and let it
loop. Or say "run it here" to execute the loop in the current session.

## Harness setup

| Harness | Install to |
|---|---|
| Claude Code | `~/.claude/skills/gauntlet-loop/` |
| Codex | `~/.codex/skills/gauntlet-loop/` or project `.agents/skills/gauntlet-loop/` |
| Kiro | `~/.kiro/skills/gauntlet-loop/` or project `.kiro/skills/gauntlet-loop/` |
| Muse | `~/workspace/skills/gauntlet-loop/` |
| Pi | `~/.pi/agent/skills/gauntlet-loop/` or project `.agents/skills/gauntlet-loop/` |

On Pi the command is `/skill:gauntlet-loop` (needs
`"enableSkillCommands": true` in settings.json).

The skill's Portability section names `/loop` and `ultracode` as Claude
Code features. How the loop runs elsewhere:

- Claude Code: the skill's literal template (`/loop` pacing,
  `ultracode` orchestration).
- Codex, Kiro, Muse: builder and critic pairs as parallel subagents;
  keep looping in the session until the critic picks ours blind.
- Pi: stock Pi has no built-in subagents; run sequentially or via the
  pi-submarine extension, keeping the parent session in charge.

## Testing

No tests ship with the skill; it is a single-file prompt-authoring
skill. The sanity check after any edit: generate a prompt for a
concrete goal (e.g. "landing page for my running brand") and verify
the output is one 150-to-210-word block with a baked-in,
named-and-fetchable bar, blind critic comparison, and no
over-specification.

## Attribution

- Upstream: [robonuggets/gauntlet-loop](https://github.com/robonuggets/gauntlet-loop),
  `.claude/skills/gauntlet-loop/SKILL.md` (copied 2026-10-04).
- Technique and original prompt by Matt Shumer, named while building
  Claude of Duty (mshumer/Claude-of-Duty).
- License: Creative Commons Attribution 4.0 International (CC BY 4.0).
  The user-supplied zip contained only `SKILL.md`; the license file
  lives in the upstream repo.
- Changes: added `README.md` and `agents/openai.yaml`. `SKILL.md` was
  identical to upstream `main` (checked 2026-11-09) and has since been
  modified locally (see below).

### Local changes to SKILL.md

Changes from a review of the upstream skill. Re-apply or drop them when
syncing with upstream.

- **Stronger exit.** Ours must win twice in a row with the order
  swapped, not once, and then the whole is compared against the bar, not
  only the parts. The template also tells the critic to shuffle the
  order and judge on substance.
- **Stall exit.** Three rounds with no new gap stops the run and asks
  the user. This is not a round count; the "never a round count" rule
  stands, with stall as the only other exit.
- **Cost warning.** Step 4 adds a one-line note that the loop is
  open-ended and runs many agents.
- **No-public-bar fallback.** The bar section covers goals with no
  public reference (user-supplied example, shared competitor output,
  prior work, or an agreed rubric), and warns that famous bars are
  recognisable even when labels are stripped.
- **Headless step 2.** If the skill cannot ask, it picks the hardest
  reachable bar and states it.
- **Examples match the rules.** Removed the lists of pieces that
  contradicted "no decomposition"; tool names are allowed when the bar
  needs them (a browser for visual goals). Length range is now 150 to
  210 words to fit the additions.
- **Portability fix.** The swap now names the last three lines, so the
  Claude-only `/loop` paragraph is replaced too.
- **Description.** Dropped the "loop until it beats X" trigger, which
  overlapped the built-in `loop` skill, and added a "not for" line.
- **Removed** the no-op "restate the goal in your head" step text.
