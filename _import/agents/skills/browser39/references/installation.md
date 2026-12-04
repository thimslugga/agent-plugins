# Installation and client setup

Use this reference to install the CLI, load this skill, or register the MCP
server. These are separate operations. Check for an existing installation with
`browser39 --version` before downloading another binary.

## Load the skill

Keep this folder intact in your agent's skill directory. `SKILL.md` links to
`references/`, `assets/`, and `scripts/`; copying only that file loses those
resources. Use your agent's skill loader to discover or invoke `browser39`.

For Claude Code, use `.claude/skills/browser39/` for a project skill or
`~/.claude/skills/browser39/` for a personal skill. Invoke it with `/browser39`.
Loading the skill does not install the executable or register an MCP server.

## Install the CLI binary

Run the bundled installer from this skill's directory:

```bash
./scripts/install-browser39 --dry-run
./scripts/install-browser39
browser39 --version
browser39 --help
```

It downloads a GitHub release into `~/.local/bin` and verifies that it runs.
Existing executables are kept unless `--force` is set. New downloads are verified
before replacement; temporary files are cleaned on exit.

| Option or environment variable | Meaning |
| --- | --- |
| `--version vX.Y.Z` / `BROWSER39_VERSION` | Pin a release; default `latest`; a missing `v` is added |
| `--dir DIR` / `BROWSER39_INSTALL_DIR` | Select the binary directory |
| `--force` | Replace an existing executable |
| `--dry-run` | Resolve the release and print the plan without installing |
| `BROWSER39_REPO` | Override the release repository; default `alejandroqh/browser39` |
| `VERBOSE=1`, `QUIET=1`, `NO_COLOR` | Debug output, suppress INFO, or disable colors |

CLI arguments override installer environment variables. Bash 3.2+, curl, and
standard system utilities are required. Add the selected directory to PATH or
use the absolute binary path. A latest-release dry run still contacts GitHub.

Supported asset names:

| Platform | Asset |
| --- | --- |
| Linux x64 / arm64 | `browser39-linux-x64` / `browser39-linux-arm64` |
| macOS x64 / arm64 | `browser39-macos-x64` / `browser39-macos-arm64` |
| Windows x64 | `browser39-windows-x64.exe` |

The script supports Windows through Bash. For native Windows, download the
`.exe` from [GitHub releases](https://github.com/alejandroqh/browser39/releases),
rename it to `browser39.exe`, and put it in a directory on PATH.

Alternative installation routes:

```bash
npm install -g @aquintanar/browser39
cargo install browser39
```

Choose one route. npm requires Node/npm; Cargo installation requires a Rust
build toolchain. A source checkout is useful when testing upstream changes:

```bash
git clone https://github.com/alejandroqh/browser39.git
cd browser39
cargo build --release
./target/release/browser39 --version
```

Copy that binary to the requested tools directory if a source build is needed.
For project-local npm installation, use `npm install @aquintanar/browser39` and
invoke the project's executable through `npx browser39`.

The upstream multi-client installer both installs browser39 and configures
clients it detects: Claude Code/Desktop, Codex, OpenCode, and OpenClaw.
Use it when that broader setup matches the request:

```bash
curl -fsSL https://raw.githubusercontent.com/alejandroqh/marketplace/main/h39.sh | bash
```

The bundled installer changes only the binary installation.

## Claude Code

For a personal registration across projects:

```bash
claude mcp add --transport stdio --scope user browser39 -- browser39 mcp
claude mcp list
```

Use `--scope project` for a shared project registration in `.mcp.json`.
Without `--scope`, current Claude Code uses local scope, private to the current
project. The upstream guide calls its unscoped command global; use the explicit
scope shown here. Replace the server command with an absolute path if needed.

For a manual project registration, merge this entry into `.mcp.json` without
replacing unrelated servers:

```json
{
  "mcpServers": {
    "browser39": {
      "command": "browser39",
      "args": ["mcp"]
    }
  }
}
```

## Claude Desktop

Merge the same `mcpServers` entry into the client configuration:

| Platform | Configuration file from the upstream Claude guide |
| --- | --- |
| macOS | `~/Library/Application Support/Claude/claude_desktop_config.json` |
| Windows | `%APPDATA%\Claude\claude_desktop_config.json` |
| Linux | `~/.config/Claude/claude_desktop_config.json` (for Linux clients that support this format) |

Use an absolute `command` path if the GUI client cannot find the executable.
Do not put `~` in a JSON command path; supply its expanded absolute path.
Restart Claude Desktop after saving. Verify that `browser39_fetch` and
`browser39_search` appear, then try a fetch. The upstream server defines 29 tools
and four resources; use the connected server's discovery result for its version.

For HTTP MCP or custom agents without MCP, read
[Transports and integrations](transports.md).

## Sources

Reviewed 2026-11-18 against browser39 `main` commit
`a0182503031a1bee83c99af8ff531cdabc670bb5` and CLI 2.0.0:

- [README: packages, releases, multi-client installer](https://github.com/alejandroqh/browser39/blob/main/README.md)
- [CLI build and agent integration](https://github.com/alejandroqh/browser39/blob/main/docs/install-cli.md)
- [Claude Desktop and Code setup](https://github.com/alejandroqh/browser39/blob/main/docs/install-claude.md)
- [Claude Code: current MCP scopes](https://code.claude.com/docs/en/mcp)
- [Claude Code: skill directories](https://code.claude.com/docs/en/skills)
