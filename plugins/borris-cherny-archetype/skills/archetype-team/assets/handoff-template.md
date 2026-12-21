---
slug: <kebab-case-name>
status: IDEA        # IDEA | SPIKED | BUILT | SWEPT | GROWING | MAINTAINED | UNSHIPPED
owner_archetype: <prototyper|builder|sweeper|grower|maintainer>
opened: <YYYY-MM-DD>
last_touched: <YYYY-MM-DD>
---

# <Title>

## The problem
One paragraph. What is true today that shouldn't be? Who feels it?

## Kill criteria
What would have to be true for us to stop working on this? Written **before** the work
starts, so it can't be rationalised away later.

---

## Stage log
Append-only. Each archetype adds a section on the way through. Never edit someone
else's entry — the archaeology is the point.

### SPIKED — <date> — prototyper
- Approaches tried and their bets:
- What we learned:
- Recommendation and why:
- Punted questions for the Builder:

### BUILT — <date> — builder
- Shipped surface (files, endpoints, config keys, CLI):
- Scale assumption built to:
- Deliberate shortcuts taken:
- Rollback procedure:

### SWEPT — <date> — sweeper
- Net diff:
- Perf before → after, and how measured:
- Left alone deliberately, and why:
- Breaking changes needing a human decision:

### GROWING — <date> — grower
- Funnel numbers at start of run:
- Hypotheses tested and outcome (kept / reverted / inconclusive):
- Metrics now being watched, and their flags:

### MAINTAINED — <date> — maintainer
- Risk register delta:
- Accepted risks, with owner and expiry date:
- Error budget remaining, cost trend, oldest unpatched CVE:

---

## Debt ledger
Carried forward across every stage. An item leaves this list only when it is fixed or
explicitly accepted with an expiry date.

| Item | Introduced by | Stage | Cost if ignored | Owner | Expires |
|------|---------------|-------|-----------------|-------|---------|
