# Source

This skill comes from <https://github.com/strands-agents/box>
(`.agents/skills/authoring-box-policy/`), commit
966a221dc6e5b478b56d1ca5097c4c05a6f18f25, installed 2026-12-22, under
Apache-2.0. See `../LICENSE` and `../NOTICE`.

Two docs from the same commit are bundled because the skill links to them:

- `decisions.md` is a copy of `docs/design/decisions.md`
- `getting-started.md` is a copy of `docs/user/getting-started.md`

## Local changes

- In `SKILL.md`, links to `../../../docs/...` point to `references/...`, the
  `docs/design/decisions.md` link labels match, and a note says to read
  `decisions.md` by section because of its size.
- In the two bundled docs, relative links to other upstream files point to
  GitHub at the commit above.

No other text was changed. To update, re-download the skill and both docs from
a newer commit and repeat the changes.
