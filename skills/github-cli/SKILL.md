---
name: github-cli
description: Operate GitHub from the terminal with GitHub CLI (gh). Use when a request involves gh commands, repository or code search, issues, pull requests, Actions runs, releases, Projects, GitHub API queries, or discovering and installing agent skills with gh skill.
compatibility: Requires gh on PATH. Remote operations need network access and usually GitHub authentication. The gh skill command family requires gh 2.90.0 or later.
---

# GitHub CLI

## Choose the target

1. Run `gh --version` if command availability matters. If the CLI is missing, use the [official installation instructions](https://github.com/cli/cli#installation).
2. Take the host, repository, and object identifier from the request or URL. Inside a checkout, resolve an implicit repository with `gh repo view --json nameWithOwner,url`. Outside a checkout, pass `-R OWNER/REPO` to commands that support it. For Enterprise, use `-R HOST/OWNER/REPO` or `gh api --hostname HOST`.
3. For authentication errors, check `gh auth status --hostname HOST`. Interactive users can run `gh auth login --hostname HOST`. For automation, inject `GH_TOKEN` from the runner's secret store, or `GH_ENTERPRISE_TOKEN` for GitHub Enterprise Server. Keep tokens out of output.

## Choose the workflow

| Task | Instructions |
| --- | --- |
| Find a remote SKILL.md, preview it, install for one or more agents, pin a revision, or check updates | [Agent skill discovery and installation](references/agent-skills.md) |
| Follow a GitHub URL, find repositories or code, triage issues, open or review a PR, or update a project item | [Repositories and collaboration](references/collaboration.md) |
| Inspect failed CI, dispatch a workflow, retrieve artifacts, or publish a release | [Actions and releases](references/actions-releases.md) |
| Paginate REST results, use GraphQL, select JSON fields, or troubleshoot permissions | [API and automation](references/api.md) |
| Work with organizations, rulesets, keys, attestations, gists, Codespaces, extensions, or CLI configuration | [Administration and local tools](references/administration.md) |

Use `gh <command> <subcommand> --help` for flags on the installed version. Use `gh help reference` to discover commands. For machine-readable results, request the fields needed with `--json` on commands that support it. Pass multiline issue and PR text through `--body-file`.

After a write, verify the specific object by number, URL, tag, or run ID. If a request times out after submission, look up its resulting state before retrying. Report the target, observed outcome, and any pending work, such as queued checks.
