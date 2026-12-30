# Agent Plugins

Personal agent plugins

## Overview

![xkcd comic: Standards](https://imgs.xkcd.com/comics/standards.png)

## Project layout

```text
my-plugin/
  plugin.json              # $schema declares Agent Plugins 1.0 and plugin metadata and configuration
  skills/                  # Portable: agent skills
    test-runner/
      SKILL.md             # Testing skill instructions
      run-tests.sh         # Supporting script
  mcp.json                 # Portable: MCP server configuration
  scripts/
    validate-tests.sh      # Hook script
  com.github.copilot/      # Copilot-specific components
    agents/
      test-reviewer.agent.md  # Code review agent
    commands/
    rules/
    hooks/
      test-reviewer.agent.md  # Code review agent
```

## Tools

Install core tools via Homebrew:

```bash
brew install jq ripgrep fd ast-grep shellcheck shfmt \
  actionlint macos-trash node@24 pnpm uv
```

Python tools (via uv):

```bash
uv tool install ruff
uv tool install ty
uv tool install pip-audit
```

Rust toolchain:

```bash
curl --proto '=https' --tlsv1.2 -sSf -o rustup-init.sh https://sh.rustup.rs
sh rustup-init.sh
cargo install prek worktrunk cargo-deny cargo-careful
```

Node tools:

```bash
npm install -g oxlint agent-browser
```

## Third-party skills

`upstreams.toml` pins each third-party skill collection to a commit, and `scripts/sync-upstream.py` copies it into `plugins/`. Copies work in every client and record where they came from. Never edit them by hand, because the next sync replaces the whole directory. Put your own additions in a separate skill.

To update a collection, change its `sha` in `upstreams.toml`, then run:

```bash
python3 scripts/sync-upstream.py bevy
```

Review the diff before you commit it. To find copies that no longer match their pin, run `python3 scripts/sync-upstream.py --check`.

To add a collection, add an entry to `upstreams.toml`.

## Skills

### Proof Agent

[Proof Agent](plugins/builder/skills/proof-agent/SKILL.md) verifies Git changes in a separate reviewer session and ties its `PASS`, `FAIL`, or `PARTIAL` verdict to the captured diff. It adapts the independent review workflow from the [Proof Agent demo](https://github.com/githubevents/build-once-run-on-any-agent/tree/main/demos/proof-agent).

Copy the entire `plugins/builder/skills/proof-agent/` directory into one of these project skill directories. Then ask the harness to use `proof-agent` to verify the current changes against your original request.

| Harness     | Project skill directory |
| ----------- | ----------------------- |
| Claude Code | `.claude/skills/`       |
| Codex       | `.agents/skills/`       |
| Kiro        | `.kiro/skills/`         |
| Pi          | `.agents/skills/`       |
