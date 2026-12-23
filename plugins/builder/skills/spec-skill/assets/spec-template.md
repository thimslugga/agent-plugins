---
id: "<NNNN>"
title: "<descriptive behavior or capability>"
status: <draft | approved | implemented | deprecated | superseded>
created: "<YYYY-MM-DD>"
updated: "<YYYY-MM-DD>"
owners: [<name>]
reviewers: [<name>, <name>]
rfc: []
adr: []
tags: [<area>]
supersedes: []
superseded_by: []
---

# SPEC-<NNNN>: <title>

## Summary

Describe the capability and the outcome it provides in one short paragraph.
State what will be true when this specification is implemented.

## Scope

Define the system boundary, affected users or callers, and explicit non-goals.
Include enough context to prevent adjacent behavior from being inferred as part
of this specification.

## Requirements

List atomic, testable requirements with stable identifiers. Use MUST, SHOULD,
or MAY deliberately and define measurable limits instead of subjective terms.

- REQ-001: The system MUST <observable behavior under stated conditions>.

## Design

Describe the implementation structure, control flow, state transitions, and
constraints needed to satisfy the requirements. Include diagrams or pseudocode
when they clarify behavior.

## Interfaces and Data

Define public APIs, commands, events, schemas, storage, compatibility, and
validation rules. State when no interface or persisted data changes.

## Failure Modes

Define invalid inputs, dependency failures, timeouts, retries, concurrency
behavior, and the specific errors exposed to callers and operators.

## Security and Privacy

Define authorization, trust boundaries, sensitive data handling, retention,
and abuse controls. Write "No additional requirements" when none apply.

## Observability

Define the structured logs, metrics, traces, and alarms that prove the
capability is operating correctly without exposing sensitive data.

## Acceptance Criteria

Map every requirement to one or more independently verifiable criteria. Use
Given/When/Then when it makes the conditions and outcome clearer.

- AC-001 (REQ-001): Given <precondition>, when <action>, then <observable result>.

## Test Plan

Name the automated test level and scenarios that verify each acceptance
criterion. Include real integration boundaries where practical.

## Rollout and Rollback

Define migration, compatibility, release sequencing, feature controls, data
backfills, rollback conditions, and how rollback restores a valid state.

## Open Questions

List unresolved questions that block approval, with an owner when known. Write
"None" when the specification is ready for approval.

## References

Link related source, documentation, RFCs, ADRs, incidents, and external
standards. Write "None" when there are no additional references.
