---
name: spec-skill
description: >-
  Create and maintain testable specification files for Spec Driven Development
  (SDD). Use when the user asks to write, review, approve, implement, update,
  deprecate, or supersede a SPEC; translate requirements into acceptance
  criteria; or establish an implementation contract under docs/spec.
---

# Spec Driven Development (SPEC)

Create and maintain SPECs: normative, testable descriptions of system behavior
that drive implementation and remain aligned with shipped behavior.

## RFCs, ADRs, and SPECs

Use each document for a distinct purpose:

- **RFC:** Explore a problem, alternatives, uncertainty, and consensus.
- **ADR:** Preserve a durable decision and its consequences.
- **SPEC:** Define the behavior that implementation and tests must satisfy.

An approved RFC can produce ADRs and one or more SPECs. Reference those source
documents in SPEC frontmatter when they exist. Create a SPEC directly when the
scope and decisions are already settled.

Do not use a SPEC to replay design debate or preserve historical rationale.
Link the RFC and ADR instead. Keep the SPEC focused on the current contract.

## Creating a SPEC

1. Determine the number from SPEC filenames in `docs/spec/`. Increment the
   highest four-digit prefix, or start at `0001` when none exist. SPEC, RFC, and
   ADR numbers are independent. Keep the frontmatter `id`, H1 heading, and
   filename prefix identical.

2. Name the file `NNNN-short-descriptive-title.md` and write it to
   `docs/spec/`. Use lowercase kebab case after the numeric prefix.

3. Build the document from `assets/spec-template.md`. Keep every heading at its
   template level and in order. Populate every section; write an explicit
   "None" or "No additional requirements" when a section does not apply.

4. Set `status: draft`, populate `owners`, and set `created` and `updated`.
   Add four-digit RFC and ADR IDs to `rfc` and `adr` only when matching sibling
   files exist under `docs/rfc/` and `docs/adr/`.

5. Give every requirement a stable `REQ-NNN` identifier. Write one observable
   obligation per requirement and use MUST, SHOULD, or MAY deliberately.

6. Give every acceptance criterion a stable `AC-NNN` identifier and reference
   the requirement IDs it verifies. Cover every requirement with at least one
   criterion. Make criteria independently verifiable from system behavior.

7. Add a row to `docs/spec/INDEX.md`. Create it from
   `assets/index-template.md` when absent. See
   [Maintaining the index](#maintaining-the-index).

## Lifecycle

| Status | Meaning |
|---|---|
| `draft` | Scope, requirements, or design is still changing |
| `approved` | Review is complete and implementation may begin |
| `implemented` | Shipped behavior and automated verification satisfy the SPEC |
| `deprecated` | The capability is no longer a target and has no replacement |
| `superseded` | A newer SPEC replaces this contract |

On every change, update `updated` and refresh the index. Require at least one
reviewer before moving to `approved` or `implemented`. Do not mark a SPEC
`implemented` until its acceptance criteria pass against the integrated
behavior.

An implemented SPEC is current-state documentation, not an immutable record.
Update it when compatible behavior changes within its scope. Supersede it when
a replacement materially changes the contract or system boundary.

## Driving implementation

Before changing code, identify the affected requirement and acceptance IDs.
Implement the smallest behavior that satisfies them, then add or update
automated tests that demonstrate each criterion. Prefer integration and
end-to-end verification for externally visible behavior.

When code and an implemented SPEC disagree, do not silently reinterpret either
one. Determine the intended contract, then update the implementation or move
the SPEC back to `draft` or `approved` while changing it.

## Superseding a SPEC

To replace a specification:

1. Create the replacement with the next number and set `supersedes: [NNNN]`.
2. Set the old SPEC to `status: superseded` and
   `superseded_by: [NNNN]`.
3. Update `updated` and both index rows.

Use `status: deprecated` when the capability is retired without a replacement,
leaving `superseded_by` empty.

## Maintaining the index

Rewrite only the content between the `BEGIN GENERATED INDEX` and
`END GENERATED INDEX` markers in `docs/spec/INDEX.md`. Preserve everything
outside the markers. Include exactly one row per SPEC, sorted by ascending ID.
Copy title, status, updated date, and owners from frontmatter. Join multiple
owners with `, ` and write `-` when none are present.

## Validate the SPEC set

Run the bundled validator from this skill directory, passing the project's SPEC
directory:

```shell
python scripts/validate_specs.py <project-root>/docs/spec
```

Use `--json` for machine-readable output. Exit code `0` means the documents,
source links, supersession metadata, requirement identifiers, and generated
index agree; exit code `1` means validation failed. Fix every error before
finishing.

The validator checks deterministic structure and cross-document consistency.
It does not judge technical correctness, whether requirements are sufficiently
complete, whether criteria truly prove behavior, or whether implementation
matches the SPEC. Review and test those separately.

## Where documents live

```text
docs/
|-- adr/
|   `-- 0001-use-bounded-retries.md
|-- rfc/
|   `-- 0001-retry-policy.md
`-- spec/
    |-- INDEX.md
    `-- 0001-define-retry-behavior.md
```

## Before finalizing

- [ ] Scope and non-goals define a clear system boundary.
- [ ] Requirements are atomic, observable, and carry unique `REQ-NNN` IDs.
- [ ] Every requirement maps to an independently verifiable `AC-NNN`.
- [ ] Interfaces, failure modes, security, and observability are explicit.
- [ ] The test plan names how each acceptance criterion will be verified.
- [ ] Rollout and rollback preserve a valid system state.
- [ ] Open questions are resolved before approval.
- [ ] Source RFC and ADR IDs resolve when present.
- [ ] The index row matches the SPEC metadata.
- [ ] `scripts/validate_specs.py` reports `VALID`.

## Resources

- **`assets/spec-template.md`:** skeleton for SPEC files
- **`assets/index-template.md`:** skeleton for `docs/spec/INDEX.md`
- **`scripts/validate_specs.py`:** deterministic SPEC and index validator
