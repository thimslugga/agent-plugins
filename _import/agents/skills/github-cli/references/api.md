# API and automation

Use a native subcommand when it exposes the fields and operation needed. For commands with `--json`, omitting its argument displays available fields. Use built-in `--jq` to select values and `--template` for presentation.

```sh
gh pr list -R OWNER/REPO --json number,title --jq '.[] | [.number, .title] | @tsv'
gh api --method GET --paginate repos/OWNER/REPO/pulls -f state=open -F per_page=100 --jq '.[].html_url'
```

The API command changes its default method to POST when given fields. Set GET explicitly for query parameters. REST pagination follows the server's next-page links. For one JSON array across pages, add `--slurp` and account for the outer array of pages.

For GraphQL pagination, declare `$endCursor`, pass it to the connection's `after`, and request both `pageInfo` fields. Pass user-supplied values as variables.

```sh
gh api graphql --paginate -F owner=OWNER -F name=REPO -f query='
  query($owner: String!, $name: String!, $endCursor: String) {
    repository(owner: $owner, name: $name) {
      issues(first: 100, after: $endCursor) {
        nodes { number url }
        pageInfo { hasNextPage endCursor }
      }
    }
  }' --jq '.data.repository.issues.nodes[].url'
```

For a 404 on a private object, check the host, repository, identity, and access. For a 403, inspect the response for permission or rate-limit details. Use `gh api rate_limit` for remaining API quota. Honor retry timing supplied by GitHub. In Actions, check the job's token permissions for the specific operation.

## Read one file at a revision

For a known text file, request the raw contents at the linked branch, tag, or commit. Preserve any line anchors when selecting the excerpt. For Enterprise, add `--hostname HOST`.

```sh
gh api --method GET -H 'Accept: application/vnd.github.raw+json' \
  'repos/OWNER/REPO/contents/PATH' -f ref=REV
```

The raw response can be read directly. For a moving branch or tag, resolve it to a commit SHA first when the result must be reproducible.
