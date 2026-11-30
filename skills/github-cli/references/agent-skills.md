# Discover and manage agent skills

Check `gh --version` and `gh skill --help`. GitHub introduced this command family in 2.90.0 as a preview. Check the installed subcommand's help for supported agents and flags. [Release notes](https://github.com/cli/cli/releases/tag/v2.90.0)

## Find and inspect a candidate

Use a short topic or skill name. Search repositories for candidate collections and code for the skill definition when a registry search misses a result.

```sh
gh skill search linux-kernel-oops
gh search repos "claude code skill kernel" --limit 10 --sort stars
gh search code "linux-kernel-oops" --filename SKILL.md --limit 10
gh skill preview intel/linux-kernel-oops linux-kernel-oops
```

Record the owner, repository, skill name or exact path, and revision. Check the instructions and bundled scripts at the revision you intend to install. For an exact revision, append `@TAG` or `@SHA` to the skill argument for preview.

## Select the destination and version

For a Copilot installation available across projects for the current user, specify both flags. Replace the example repository and skill with the selected candidate.

```sh
gh skill install intel/linux-kernel-oops linux-kernel-oops --agent github-copilot --scope user
gh skill list --agent github-copilot --scope user
```

For project scope, run inside the target checkout and use `--scope project`. In noninteractive use, the defaults are Copilot and project scope. For user-wide installation across multiple agents, repeat the command with each intended agent identifier from `gh skill install --help`. The `--all` install flag selects every skill in the source repository.

For a reproducible install, choose an existing tag or commit SHA and pass it as the pin. For example, if the selected repository publishes tag `v1.0.0`:

```sh
gh skill install intel/linux-kernel-oops linux-kernel-oops --agent github-copilot --scope user --pin v1.0.0
```

## Check and apply updates

```sh
gh skill update linux-kernel-oops --dry-run
gh skill update linux-kernel-oops
```

Update scans installed copies across known agents and scopes. Review the destinations in the dry run. Pinned installations are skipped. To move to another fixed revision, select and install the new pin explicitly. Use `--unpin` only when the user wants to resume tracking updates. [Install manual](https://cli.github.com/manual/gh_skill_install) · [Update manual](https://cli.github.com/manual/gh_skill_update)
