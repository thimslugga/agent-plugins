# Investigate repository history

Use the relevant branch, time window and path. Report the revisions and window
examined so someone can reproduce the result.

| Question | Command |
| --- | --- |
| Which commits touched this file, including renames? | `git log --follow --oneline -- <file>` |
| When did the number of occurrences of a string change? | `git log -p -S '<text>' -- <path>` |
| Who authored commits in this directory recently? | `git shortlog -sn --no-merges --since="6 months ago" HEAD -- <directory>` |
| Which commits mention a fix in this area? | `git log -i -E --grep=fix --grep=bug --grep=regression --oneline -- <path>` |

For a first reading list, count file appearances in recent non-merge commits:

```sh
git log --since="1 year ago" --no-merges --format= --name-only HEAD |
  awk 'NF' | sort | uniq -c | sort -nr | head -20
```

Inspect representative diffs and separate generated files from source. Commit
counts, message keywords and author credits can guide investigation. Claims
about defect rates, ownership or team health require additional evidence.

## Find the first bad commit

Use a clean worktree, a known good ancestor, a known bad revision, and a
reproducible check. Verify that the check distinguishes those endpoints.
Start with `git bisect start <bad> <good>`. At each revision run the check,
then use `git bisect good`, `git bisect bad`, or `git bisect skip` for an
untestable revision. Alternatively use `git bisect run <test-command>` with
exit 0 for good, 125 for skip, and 1–127 except 125 for bad. Ensure the check
can run across revisions. Record the first bad commit or remaining candidates
and finish with `git bisect reset` to return to the starting revision.
