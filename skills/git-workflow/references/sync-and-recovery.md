# Sync and Recovery

## Syncing a feature branch

Rebase your branch onto the latest main instead of merging main into it. The
history stays linear and the eventual merge is trivial.

```bash
git fetch origin
git rebase origin/main
```

Order of operations: add, commit, fetch, rebase, push. A dirty tree aborts
the rebase, so commit or stash first. If the branch is already pushed and the
rebase rewrote history, push with `--force-with-lease` (never plain
`--force`; the lease fails if someone else pushed since you last fetched).

```bash
git rebase --abort      # bail out of a rebase gone wrong
git rebase --continue   # after resolving conflicts
```

If you committed locally and then realized main moved:

```bash
git fetch origin
git rebase origin/main
git status
```

## Combining commits

Before opening a PR, collapse a messy local history into reviewable commits.

Soft reset (the agent default, since it needs no editor):

```bash
git reset --soft HEAD~n          # or: $(git merge-base HEAD origin/main)
git commit -m "feat: single coherent change"
```

`--soft` keeps the working tree and the index intact; you just re-commit.

Fixup commits, squashed without an editor:

```bash
git commit --fixup <sha>
GIT_SEQUENCE_EDITOR=true git rebase -i --autosquash origin/main
```

Interactive rebase (`git rebase -i HEAD~n`, change `pick` to `squash` or
`fixup`) is for a human at a terminal. Agents cannot drive the editor.

## Stash

```bash
git stash push -u -m "work in progress: oauth" # label it; -u includes untracked files
git stash list
git stash show -p stash@{0}                   # inspect before restoring
git stash pop                                 # restore and drop
git stash apply stash@{0}                     # restore without dropping
git stash branch new-branch                   # branch from a stash
git stash drop stash@{0}                      # drop one entry
```

Prefer named stashes; an unlabeled stack is a mystery a week later.

## Undo, by severity

1. Fix the last commit message or content, nothing pushed yet:
   `git commit --amend` (then `--no-edit` to keep the message).
2. Undo the last commit, keep the changes staged: `git reset --soft HEAD~1`.
3. Undo the last commit, keep the changes unstaged: `git reset --mixed HEAD~1`
   (this is `git reset HEAD~1`, the `undo` alias).
4. Undo the last commit and discard the changes: `git reset --hard HEAD~1`
   (the `nuke` alias). Destructive. The commit stays recoverable through the
   reflog, but uncommitted working-tree changes are gone for good. Confirm
   with the user first.
5. Undo a specific file to its committed state: `git checkout -- <file>`
   (or `git restore <file>` on newer git).
6. Undo a pushed commit without rewriting history: `git revert <sha>`. This is
   the only safe undo for shared branches; `git revert` writes a
   `Revert "..."` message, which `scripts/check-commit-msg` accepts as
   git-generated.
7. Recover anything: `git reflog`. Every HEAD movement is logged there (90 days
   for reachable entries, 30 days for commits left unreachable by a reset);
   find the SHA and `git reset --hard <sha>` or check out a
   branch at it.

## Merge conflicts

`merge.conflictStyle zdiff3` (in `references/git-config.md`) shows the common
ancestor alongside both sides, which makes most conflicts self-explanatory.
For repeated identical conflicts, `rerere` (reuse recorded resolution)
remembers how you resolved them and replays the resolution automatically.
