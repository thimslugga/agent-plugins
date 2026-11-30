# Repositories and collaboration

Examples use `OWNER/REPO` and illustrative object numbers. Substitute the target before running them.

## Follow a GitHub URL

Keep the host and object from the link. Pass the full URL where supported. For commands using `-R`, use `HOST/OWNER/REPO` for an Enterprise host.

| URL and intent | Command |
| --- | --- |
| Pull request conversation or patch | `gh pr view URL --comments` for the conversation, `gh pr diff URL` for the patch |
| Issue and its discussion | `gh issue view URL --comments` |
| Download a named release asset | `gh release download TAG -R OWNER/REPO --pattern 'ASSET_NAME'` |
| Gist, optionally one file | `gh gist view URL` or `gh gist view URL --filename FILE` |
| File (`/blob/`) or directory (`/tree/`) | Preserve the linked revision and path. For one file use the [raw contents API](api.md#read-one-file-at-a-revision). For a directory review, use a checkout. |

For a directory review, reuse a checkout at the requested revision or clone into a unique temporary directory. For a branch or tag, use `gh repo clone OWNER/REPO DIR -- --branch REF --depth 1`. For a commit, run `git -C DIR fetch --depth 1 origin SHA` in a clone whose origin points to the linked repository, then use `git -C DIR switch --detach FETCH_HEAD`. Record `git -C DIR rev-parse HEAD` and inspect the linked path there. Branch names can contain slashes. If the boundary between ref and path is ambiguous, resolve the ref against the repository before reading.

## Find a repository or source file

```sh
gh search repos "topic:cli language:go" --sort stars --limit 10
gh search code "Retry-After" --repo OWNER/REPO --extension go
gh repo view OWNER/REPO --json nameWithOwner,defaultBranchRef,url
gh repo clone OWNER/REPO -- --branch develop
```

Use `gh repo fork` for a contributor fork and `gh repo sync` to bring it up to date with upstream. Check the destination before syncing.

## Triage issues and pull requests

```sh
gh issue list -R OWNER/REPO --state open --label bug --json number,title,url
gh issue view 42 -R OWNER/REPO --comments
gh pr list -R OWNER/REPO --search 'is:open review:required' --json number,title,url
gh pr view 17 -R OWNER/REPO --json baseRefName,headRefName,reviewDecision,url
gh pr diff 17 -R OWNER/REPO
gh pr checks 17 -R OWNER/REPO
```

Issue and PR numbers are repository-local. Use the returned URL when passing an item to another repository or project. Use `gh label list` before applying a label by name.

## Create an issue or PR

Prepare the body in a file. For a PR, check the base and pushed head branch first. For a cross-fork head, use `USER:BRANCH` where supported.

```sh
gh issue create -R OWNER/REPO --title "Fix retry handling" --body-file issue.md
gh pr create -R OWNER/REPO --base main --head fix-retry --title "Fix retry handling" --body-file pr.md
```

Capture the returned URL. For review, inspect the diff and checks before submitting a requested decision with `gh pr review`. For merging, check the repository's merge policy and re-read the PR state afterward. A merge queue can accept the request before the PR merges.

## Change a project field

```sh
gh project list --owner OWNER --format json
gh project item-add 3 --owner OWNER --url https://github.com/OWNER/REPO/issues/42 --format json
gh project field-list 3 --owner OWNER --format json
gh project view 3 --owner OWNER --format json
```

For a single-select field, collect the project node ID, item ID, field ID, and option ID from those results. For an existing item, use `gh project item-list` to find its ID. Write the field and check the item again.

```sh
gh project item-edit --project-id PROJECT_ID --id ITEM_ID --field-id FIELD_ID --single-select-option-id OPTION_ID
```
