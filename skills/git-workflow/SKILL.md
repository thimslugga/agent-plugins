---
name: git-workflow
description: Draft Git commit messages, commit staged or selected changes, name branches, create isolated worktrees, inspect file history and churn, bisect regressions, cherry-pick fixes, rebase, recover lost commits, and manage GitHub pull requests.
license: MIT
compatibility: Requires Git. GitHub PR commands use authenticated gh. The optional commit-message validator uses Python 3.
---

# Git workflow

Choose the row that matches the requested result. For repository operations, inspect
`git status --short --branch` and follow the repository's contributing guide,
hook configuration and branch policy. Use the actual base branch and remote in
place of `main` and `origin` in examples.

| Requested result | Procedure and stopping point |
| --- | --- |
| Draft a commit message | Inspect the requested diff and return the proposed message. [Message and commit procedure](references/commit.md) |
| Commit staged or selected changes | Verify the intended index or paths, commit locally, and report the hash and remaining changes. [Message and commit procedure](references/commit.md) |
| Format or validate a Conventional Commit | Use the project's conventions and [message examples](references/conventional-commits.md). |
| Name or start a branch, isolate work in a worktree | Use the project base, ticket convention and directory layout. [Branching and worktrees](references/branching-strategy.md) |
| Investigate a file, find churn hotspots or bisect a regression | Start with read-only history. Run a bisect when the request calls for locating the first bad commit. [History investigation](references/history.md) |
| Sync, rebase, backport, resolve conflicts or recover a lost commit | Identify the affected ref and preserve local work. [Sync and recovery](references/sync-and-recovery.md) |
| Open, review or merge a GitHub PR | Verify the head, base, diff and destination before publishing. [PR workflow](references/pr-workflow.md) |
| Configure Git or aliases | Apply requested settings at the intended scope. [Git configuration](references/git-config.md) |

A draft or history question ends with an answer. A local commit ends before
publication. Push, post reviews or comments, and merge within the user's
requested scope. Confirm destructive resets, forced updates and branch deletion
unless already authorized. Use `--force-with-lease` for an authorized forced push.

Resolve bundled script paths relative to this skill. Run
`scripts/check-commit-msg` with a message file when the project's convention
matches its rules. Install a hook only on request and respect existing hooks.
