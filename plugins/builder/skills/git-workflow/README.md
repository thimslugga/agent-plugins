# git-workflow

Use the [task guide](SKILL.md) for drafting messages, local commits, worktrees,
history investigation, recovery, and the GitHub PR lifecycle.

Enforce commit format in a repo (opt-in; skip if the repo uses husky,
lefthook, pre-commit or `core.hooksPath`):

```bash
ln -s "$(realpath scripts/check-commit-msg)" .git/hooks/commit-msg
```

Validate a message directly:

```bash
scripts/check-commit-msg --message "feat(auth): add refresh token rotation"
git log -1 --format=%B | scripts/check-commit-msg
```

## Harness setup

| Harness | Install to |
|---|---|
| Claude Code | `~/.claude/skills/git-workflow/` |
| Codex | `~/.codex/skills/git-workflow/` or project `.agents/skills/git-workflow/` |
| Kiro | `~/.kiro/skills/git-workflow/` or project `.kiro/skills/git-workflow/` |
| Muse | `~/workspace/skills/git-workflow/` |
| Pi | `~/.pi/agent/skills/git-workflow/` or project `.agents/skills/git-workflow/` |

The `gh` sections assume `gh` is installed and authenticated. Without
it, the git-only workflow (branching, commits, rebase, recovery) still
applies and the PR steps move to the web UI.

## Testing

- `python3 -m unittest discover -s scripts/tests`: 21 tests, all green.
- End-to-end hook check in a scratch repo: a valid conventional commit is
  accepted, a non-conforming message is rejected with a spec violation.
- `SKILL.md` frontmatter parses as YAML (`name`, `description`, `license`
  present; name matches the directory).
- No em dashes; no invented tooling references.
- Validator accepts `Revert "..."`, merge and `fixup!` subjects, and ignores
  the diff below git's scissors line.

## Attribution

Synthesized from four sources:

- The user's git cheatsheet gist (aliases, global config defaults, commit types).
- The asmeurer fork-contribution guide.
- The netresearch git-workflow skill.
- [Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/) (CC BY 3.0).

`SKILL.md` is licensed `MIT` per its frontmatter.
