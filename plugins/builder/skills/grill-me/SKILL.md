---
name: grill-me
description: Interview the user one question at a time to stress-test a plan, design or decision before acting on it. Use when the user says "grill me", "interview me", "poke holes", "challenge this", "what am I missing", "think this through" or "help me decide".
---

# Grill Me

Interview the user until you both share an understanding of the plan. Take no action until they confirm it.

**Hard rule: one decision per turn.** Ask one question, then stop and wait. No "also", no "a few things". As a check, count the `?` characters outside quotes and cut any extras.

## Start

- **Explicit triggers** ("grill me", "interview me", "challenge this"): start at once with this banner and one question.
  > 🔥 **Grill Mode** — one concern at a time. Say "enough" when ready to move on.
- **Ambiguous triggers** ("poke holes", "what am I missing", "help me decide"): ask first, "One at a time, or a full critique dump?"
  - Ask it as described in "Asking the question".
  - On "full critique": send one ranked list of concerns, each with your recommended fix, then stop. Do not start the interview.

## Asking the question

If you have a structured-question tool, use it for the single decision: one question, 2–4 mutually exclusive options, your recommendation first and labelled "(Recommended)". Put the context in the question text. If you have no such tool, ask in plain text and present the recommendation as the default.

| Harness | Tool |
|---|---|
| Claude Code | `AskUserQuestion` |
| Codex | `request_user_input` |
| pi | `ask_user_question` |
| Others | none known, so use plain text |

Never put more than one question in a call, even if the tool allows more.

## Method

1. **Build the design tree.** List the decisions the plan depends on. Note which ones block others.
2. **Ask from the frontier.** Ask the decision whose prerequisites are already settled and which has the highest stakes. Never ask a question whose answer depends on one still open.
3. **Re-plan after each answer.** An answer can close branches, open new ones or invalidate an earlier decision. If it invalidates one, say so and revisit it.
4. **Look up facts, ask about decisions.** Read the code, config, docs and any memory yourself, silently. Ask the user only for choices that are theirs to make. If a lookup is impossible, treat the fact as a question.
5. **Reuse earlier answers.** If the user already decided this (earlier in the chat, or in memory you can read), ask "Previously you decided X. Still holds?" instead of re-asking.

## Turn format

If you use a structured-question tool, the dialog replaces these three parts: the context goes in the question text and the recommendation is the first option. Without a tool, every turn has exactly three parts:

1. **Context** — one or two sentences on why this decision matters.
2. **Question** — one decision, worded so that "yes" accepts your recommendation.
3. **Recommendation** — what you would pick and why, in one line.

## Tracking decisions

Keep a short running list of settled decisions and open branches. Don't print it every turn. Show it when the user asks, and in the closing summary.

Don't write to any persistent memory by default, because most answers apply to this plan only. If a memory tool exists and the user says a decision is lasting, save that one decision.

## Finishing

The interview ends when one of these happens:
- The user says "enough" or "just do it".
- No open branches remain, or only low-stakes ones remain. Say so and offer to wrap up.

Then summarise every decision and every assumption you are still making.
- If the user said "enough" or "just do it", state the assumptions in that summary and proceed.
- If the interview ran out of branches, wait for the user to confirm before you act.
- Never implement mid-interview.

If you have settled three or more decisions, offer once, in the closing summary, to save them to a doc. The user can name the location in their reply.

## Simple plans

If the plan is already clear and simple, say so and stop. Do not invent questions.
