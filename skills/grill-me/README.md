# grill-me

Portable skill that interviews you one question at a time to stress-test a plan. Intended for Claude Code, Codex, kiro-cli and pi. Not yet tested in each.

Based on the upstream skills at <https://github.com/mattpocock/skills/tree/main/skills/productivity> (`grilling`, `grill-me`).

## Install locations

The real files live in `~/.agents/skills/grill-me`.

| Harness | Path | How |
|---|---|---|
| Codex, pi | `~/.agents/skills/grill-me` | Read directly |
| Claude Code | `~/.claude/skills/grill-me` | Symlink |
| kiro-cli | `~/.kiro/skills/grill-me` | Symlink |

## Structured-question tools (optional)

The skill uses a structured-question tool when one exists, and asks in plain text otherwise. Claude Code needs no setup. The others do:

- **Codex** needs this in `~/.codex/config.toml`:
  ```toml
  [features]
  default_mode_request_user_input = true
  ```
  To make Codex use the tool, add to its AGENTS.md: "When available, use `request_user_input` for material decisions unresolved by repository context."
- **pi** needs the extension, then a session restart:
  ```sh
  pi install npm:@juicesharp/rpiv-ask-user-question
  ```
- **kiro-cli**: no known tool, so it uses plain text.
