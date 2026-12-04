# Branching Strategy

## Contents

- The core rule
- Recognizing the repo's model
- Starting a branch
- Naming
- Fork-based contributions
- Worktrees

## The core rule

Never commit to the trunk branch. It goes by `main`, `master`, or
`mainline` depending on the repo; use whichever name the repo uses. Every
change, however small, goes on a branch created from a synced trunk. Keeping
trunk clean keeps syncing trivial.

Exception: the repo's own docs win. Trunk-based repos may allow direct
commits, and release branches take fixes directly. Follow the repo.

## Recognizing the repo's model

This skill's default is GitHub Flow: branch per change, PR, review, merge to
trunk. Repos often use something else. Identify it, then follow it.

| Signal in the repo | Model | What changes for you |
|---|---|---|
| Only trunk plus short-lived branches, deploys from trunk | GitHub Flow / trunk-based | Default workflow applies. Keep branches short-lived. |
| `develop` branch, `release/*`, `hotfix/*` | GitFlow | Branch features from `develop`, PR into `develop`. Hotfixes branch from trunk. |
| `release/vX.Y` or `X.Y.x` branches in use | Release branching | Fixes land on trunk first, then are backported to the release branch. |
| `staging`, `production` or similar promotion branches | GitLab Flow / environment branches | Merge into trunk only. Never push to environment branches; promotion is a merge up the chain. |

When in doubt, read `CONTRIBUTING.md` or look at recent merged PRs
(`gh pr list --state merged -L 5`) and match them.

Long-lived feature branches drift and merge painfully. Sync often with
`git fetch origin && git rebase origin/main` (see
`references/sync-and-recovery.md`).

## Starting a branch

```bash
git checkout main
git pull --ff-only
git checkout -b <type>/<short-kebab-description>
```

## Naming

`<prefix>/<kebab-case-description>`.

| Prefix | Use for | Commit type |
|---|---|---|
| `feature/` | new functionality | `feat` |
| `bugfix/` | bug fixes | `fix` |
| `hotfix/` | urgent production fixes | `fix` |
| `docs/` | documentation only | `docs` |
| `refactor/`, `test/`, `ci/`, `chore/` | the matching commit type | same |

The prefix describes the branch; the commit type describes each commit. They
do not need to match exactly (a `feature/` branch holds `feat`, `test` and
`docs` commits).

```
feature/oauth-refresh-token
bugfix/null-pointer-on-empty-cart
hotfix/cve-2026-1234-patch
docs/update-readme-install-steps
```

Use the project's prefix and ticket casing, for example
`bugfix/PROJ-123-empty-cart` or `fix/123-empty-cart`. Keep the description
short and specific. Check a proposed name with `git check-ref-format --branch <name>`.

## Fork-based contributions

When you do not have push access to the upstream repo:

1. Fork and clone in one step: `gh repo fork <upstream> --clone --remote`.
   This sets `origin` to your fork and `upstream` to the original.
   Alternatively clone upstream and add your fork as a second remote.
2. Branch from the synced upstream trunk:
   `git fetch upstream && git checkout -b <branch> upstream/main`.
3. Push to the fork, not upstream: `git push -u <fork-remote> <branch>`.
4. Open the PR against upstream: `gh pr create --repo <upstream> --head <your-user>:<branch>`.

Sync with `git fetch upstream && git rebase upstream/main`. In the commands
elsewhere in this skill, read `origin` as whichever remote points at the
upstream repo.

## Worktrees

Inspect `git worktree list` for existing checkouts, then use the project's
documented directory or established layout. From the repository root, verify
the exact proposed in-repository path with
`git check-ignore -q -- .worktrees/feature-a` (substitute the selected path).
If it is visible to Git, or no local layout exists, use an available sibling
directory. This avoids changing project ignore rules.

For a new branch from a verified base:

```bash
git worktree add -b feature/example ../project-feature-a <base>
git -C ../project-feature-a status --short --branch
```

For an existing branch, use `git worktree add ../project-feature-a <branch>`.
Verify the branch and location; run the project's baseline check there if the
implementation depends on it. Record any existing failures. On requested
cleanup, inspect the worktree's status (including untracked files) and use
`git worktree remove <path>` for a clean checkout.
