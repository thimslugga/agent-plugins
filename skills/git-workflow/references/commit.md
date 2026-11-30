# Draft or commit changes

1. Read `git status --short --branch`, `git diff --cached` and, when needed,
   `git diff`. The cached diff includes staged additions even before the first
   commit. Inspect requested untracked files separately. For a draft, use the
   staged changes by default when present. Return the message and finish.
2. For a commit, check the branch. On detached HEAD or on trunk in a
   feature-branch project, create a new branch at the current HEAD with
   `git switch -c <branch>` so existing staged and unstaged work stays in place.
3. Select the procedure that matches the request.

   - **Staged changes.** Treat the index as the complete input. If empty,
     report that there is nothing staged. Otherwise inspect the cached diff
     immediately before running `git commit -F <message-file>`. Re-adding a
     partially staged file would include later working-tree edits.
   - **Named whole files.** Inspect both diffs for each named path. Stage
     intended new files by name. When unrelated changes are already staged,
     `git commit --only -F <message-file> -- <paths>` commits the working-tree
     versions of the named paths and preserves unrelated index entries. Use
     this form only when the whole contents of each named path are requested.
   - **General commit request.** Prefer an existing staged set. Otherwise
     group the requested changes by purpose, stage explicit paths with
     `git add -- <paths>`, inspect the cached diff and commit. Honor explicit
     exclusions, including caller-supplied `exclude:<paths>`. If an exclusion
     is already staged, avoid a whole-index commit. If the request combines
     staged hunks and exclusions and the intended subset is unclear, clarify
     before changing the index.

4. Use the requested type or scope and the repository's conventions. Check
   recent subjects if history exists. Default to [Conventional
   Commits](conventional-commits.md) when the project gives no guidance. Name
   the outcome in the subject and explain motivation or migration in the body.
   Follow project subject-length limits. Include a known implementation unit
   such as `(U3)` when the caller uses that convention. When porting someone
   else's work, preserve authors and existing co-author credits from the
   originating commits or patch. Copy recorded identities for
   `Co-authored-by: Name <email>`; credit a name in prose if email is unknown.
5. Write the message literally to a temporary file outside the repository.
   Check the intended diff once more and run the selected commit command with
   normal hooks. After success, inspect `git show --stat -1` and
   `git status --short`. Report the hash, subject and outstanding changes.
