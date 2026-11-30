# Agents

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
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
cargo install prek worktrunk cargo-deny cargo-careful
```

Node tools:

```bash
npm install -g oxlint agent-browser
```


## Skills

### Proof Agent

[Proof Agent](skills/proof-agent/SKILL.md) verifies Git changes in a separate reviewer session and ties its `PASS`, `FAIL`, or `PARTIAL` verdict to the captured diff. It adapts the independent review workflow from the [Proof Agent demo](https://github.com/githubevents/build-once-run-on-any-agent/tree/main/demos/proof-agent).

Copy the entire `skills/proof-agent/` directory into one of these project skill directories. Then ask the harness to use `proof-agent` to verify the current changes against your original request.

| Harness     | Project skill directory |
| ----------- | ----------------------- |
| Claude Code | `.claude/skills/`       |
| Codex       | `.agents/skills/`       |
| Kiro        | `.kiro/skills/`         |
| Pi          | `.agents/skills/`       |
