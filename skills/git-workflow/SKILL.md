---
name: "git-workflow"
description: "Feature-branch git workflow for agentic coding work: start from a synced trunk, branch with conventional names, write Conventional Commits, sync with rebase, run the PR lifecycle with gh, and recover safely from mistakes. Use when starting work in a repo, staging or writing commits, rebasing, opening or reviewing PRs, resolving conflicts, or undoing git operations."
license: "MIT"
compatibility: "Requires git; gh CLI for the PR sections."
---

# Git Workflow

Opinionated workflow for git work. Sources are listed in `README.md`.

**Precedence:** the repository's own conventions win. If `CONTRIBUTING.md`,
`AGENTS.md`, or a `.github/` template specifies branch names, commit format,
merge strategy, or sign-off rules, follow those. Everything here is the
default when the project is silent.

**Trunk name:** this skill writes `main`. Use the repo's actual trunk
(`master`, `mainline`, ...). Detect it with
`git symbolic-ref --short refs/remotes/origin/HEAD` (prints `origin/<trunk>`).

**Scripts:** `scripts/` paths are relative to this skill's directory, not the
repo you are working in. Resolve them before you run them.

## Critical rules

1. Commit, push, open or merge a PR, and post PR comments only when the user asks. Confirm before force-push, merge, branch deletion, or `reset --hard`.
2. Never commit to the trunk branch. Branch for everything, even one-liners. If you already edited on trunk, move the work with `git switch -c <branch>`.
3. Branch from a synced trunk: check out trunk, `git pull --ff-only`, then create the branch.
4. Commit messages follow Conventional Commits: `<type>[scope]: <description>`.
5. Sync a feature branch with rebase (`git fetch origin && git rebase origin/main`), not merge.
6. Force-push only with `--force-with-lease`. Never plain `--force`.
7. Commit (or stash) before you rebase. A dirty tree aborts the rebase.
8. One PR per branch. Push additional commits to the same branch.
9. Verify before you push: `git status` (right branch, intended files only, no secrets or `.env`) and `git log --oneline -5` (sane history).
10. State what changed, not how good it is. No editorializing in commits or PR bodies.

## Workflow

### 1. Orient

- `git status` and `git branch --show-current`: know where you are and what is dirty.
- Read the repo's workflow docs first (`CONTRIBUTING.md`, `AGENTS.md`, PR templates). They outrank this skill.
- Check for hook configs (`lefthook.yml`, `.pre-commit-config.yaml`, `.husky/`, `core.hooksPath`). If present, they define the commit gate; do not bypass them (no `--no-verify`).

### 2. Start work

```bash
git checkout main
git pull --ff-only           # fails loudly if main has stray local commits
git checkout -b <type>/<short-kebab-description>
```

Branch names: a prefix plus a kebab-case description
(`feature/oauth-refresh-token`). Prefixes and the fork-based flow:
`references/branching-strategy.md`.

### 3. Commit

- Stage deliberately: `git add <paths>`, not `git add .` unless the tree contains only intended changes.
- One commit per unit of change.
- Validate a message with `scripts/check-commit-msg` (message file, `--message`, or stdin; exit 0 is valid). Install it as a `commit-msg` hook only if the user asks and the repo has no hook manager.

Format, type table, scopes, and breaking changes: `references/conventional-commits.md`.

### 4. Sync while working

```bash
git fetch origin
git rebase origin/main
```

Agents cannot drive an editor, so do not use `git rebase -i`. Combine a messy
local history before opening the PR with the soft-reset method
(`git reset --soft $(git merge-base HEAD origin/main) && git commit`), or
`git commit --fixup <sha>` followed by
`GIT_SEQUENCE_EDITOR=true git rebase -i --autosquash origin/main`.
Resolve conflicts, `git rebase --continue`, then push with
`--force-with-lease`. Details: `references/sync-and-recovery.md`.

### 5. Open the PR

```bash
git push -u origin <branch>        # fork flow: push to your fork's remote instead
gh pr create --title "<type>: <what it does>" --body-file <file>
```

Title rule: say what the PR does, not which issue it closes; put `Fixes #123`
in the body. Write the title as a valid Conventional Commit: with squash
merge it becomes the commit on trunk. Check status with `gh pr status` and
`gh pr view`. Feedback loop, approvals, and merge: `references/pr-workflow.md`.

### 6. Merge and clean up

- Merge with the repo's configured method. When the project does not specify one, `gh pr merge --squash --delete-branch` is the common default. That command also deletes the local branch.
- After merge:

```bash
git checkout main
git pull --ff-only
git fetch --prune
```

- Squash-merged branches are not ancestors of trunk, so `git branch --merged` and `git branch -d` miss or refuse them. Find leftovers with `gh pr list --state merged --head <branch>`, then delete with `git branch -D <branch>` only after you confirm the PR merged.

## References

| Reference | Triggers |
|---|---|
| `references/conventional-commits.md` | commit message format, types, scopes, breaking changes, footers |
| `references/branching-strategy.md` | branch naming, never-commit-to-main, recognizing the repo's branching model, fork-based contributions, worktrees |
| `references/pr-workflow.md` | gh PR create/review/merge, the feedback loop, PR titles |
| `references/sync-and-recovery.md` | rebase, squash, stash, undo levels, reflog, force-with-lease |
| `references/git-config.md` | sane global git config defaults and aliases (opt-in) |
