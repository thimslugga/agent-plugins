# browser39 skill

Agent guidance for installing, configuring, and using browser39 through MCP,
CLI, and JSONL. It covers focused Markdown extraction, search recovery, DOM/forms,
sessions, and Python/TypeScript/Rust agent integrations.

## Start here

Load [SKILL.md](SKILL.md) through your agent's skill loader. Its task table routes
to the detailed references:

- [Installation](references/installation.md): skill loading, binary installation,
  npm/Cargo/source alternatives, and Claude Code/Desktop registration.
- [Configuration](references/configuration.md): file selection, search, sessions,
  auth, cookies, localStorage, headers, redaction, and MCP configuration tools.
- [Browsing](references/browsing.md): section extraction, selectors, DOM queries,
  forms, and search-engine fallback.
- [Transports](references/transports.md): mode selection and MCP tools/resources.
- [Watch](references/watch.md): JSONL startup, append-only files, protocol,
  readiness, retries, rotation, and shutdown.
- [Integrations](references/integrations.md): complete bundled
  [Python](assets/integrations/browser39_tools.py),
  [TypeScript](assets/integrations/browser39_tools.ts), and
  [Rust](assets/integrations/browser39_tools.rs) watch wrappers and adaptation notes.
- [Rust library](references/rust-library.md): direct embedding with a complete
  application example, dependencies, configuration, persistence, and redaction.

Run `./scripts/install-browser39` from this folder to install the binary.
It does not register an MCP server. See the installation reference for setup.
[assets/config.toml](assets/config.toml) is an optional starting template; it does
not change an active configuration until selected or copied into place.

## Validation

The skill targets upstream commit `a0182503031a1bee83c99af8ff531cdabc670bb5` and
CLI 2.0.0. The references identify source-verified behavior where upstream docs
conflict. Inspect the installed CLI and tool schemas for other releases.

```bash
uv run --with pyyaml python /path/to/skill-creator/scripts/quick_validate.py .
bash -n scripts/install-browser39 tests/fixtures/mock-command
shellcheck -x -S style -o all scripts/install-browser39 tests/fixtures/mock-command tests/install-browser39.bats
shfmt -i 2 -ci -bn -s -d scripts/install-browser39 tests/fixtures/mock-command tests/install-browser39.bats
bats tests/install-browser39.bats
./scripts/install-browser39 --dry-run
```

The Bats suite requires bats-core 1.7+ and uses isolated directories and mock
downloads. The installer requires Bash 3.2+, curl, and standard system utilities.
A latest-release dry run contacts GitHub without installing a binary.

## Sources and attribution

The user-facing instructions cite the upstream README, installation guides,
configuration and selector references, transport skill docs, and language
examples. Browser39 source is [Apache-2.0 licensed](https://github.com/alejandroqh/browser39/blob/main/LICENSE).
The bundled integration sources retain that
[license](assets/integrations/LICENSE); their
[manifest](assets/integrations/UPSTREAM.json) records exact source hashes.
They are unmodified vendor examples, excluded from local style formatting.
This local skill's instructions retain their MIT frontmatter license.
