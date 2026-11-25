# Source

These four skills come from https://github.com/dogwood-policy/dogwood
(`.claude/skills/`), commit c7124710a8ba6dc748b11c00ed3b662c4438161a,
installed 2026-11-25:

- `authoring-action-schema`
- `authoring-service-schema`
- `autoformalize-policies`
- `dogwood`

`guide/` and `examples/` are copies of `dogwood-docs/guide/` and
`dogwood-docs/examples/` from the same commit.

## Local change

Upstream links to the docs as `../../../dogwood-docs/...`, which only resolves
inside a clone of the repo. Those links were rewritten to point here:

- In `dogwood/SKILL.md`: `references/...`
- In the other three skills: `../dogwood/references/...`

No other text was changed. To update, re-download the skills and docs from a
newer commit and repeat the rewrite.
