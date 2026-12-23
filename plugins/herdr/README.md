# Herdr

Plugin for [Herdr](https://herdr.dev), a terminal multiplexer for coding agents.

## Installation

```text
/plugin install herdr@agent-plugins
```

On Claude Code 2.1.275 or later, in one step: `/plugin install herdr --marketplace thimslugga/agent-plugins`

## Contents

| Path                                     | Purpose                                                                                                                                                                                                                                                                                |
| ---------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `skills/herdr/`                          | Skill for controlling Herdr panes, tabs, workspaces, and agents through the `herdr` CLI. Fires only when Herdr is named and `HERDR_ENV=1`.                                                                                                                                             |
| `skills/herdr/references/agent-guide.md` | Guide for helping a person set up and use Herdr.                                                                                                                                                                                                                                       |
| `skills/herdr-core/`                     | Skill for herdr-core (the `hc` CLI): sub-agents, background tasks, terminals, remote machines, and the Herdr window. Vendored unchanged from [herdrdev/herdr-core](https://github.com/herdrdev/herdr-core/tree/master/skills/herdr-core) at `cd34039` (Apache-2.0, see `LICENSE.txt`). |
| `scripts/setup-herdr-tui.sh`             | Sets the release channel, updates Herdr, writes `~/.config/herdr/config.toml` if it does not exist, and installs a `herdr.service` systemd user unit.                                                                                                                                  |
| `hooks/herdr-agent-state.sh`             | Claude Code agent-state hook, as installed by Herdr.                                                                                                                                                                                                                                   |
| `hooks/herdr-agent-state-codex.sh`       | Codex agent-state hook, as installed by Herdr.                                                                                                                                                                                                                                         |

## Hooks

The hook scripts are copies of the integration files that Herdr installs and manages. The plugin does not register them (there is no `hooks/hooks.json`), so they do not run twice next to the Herdr-installed copies. To install or update the live integration, use Herdr itself.

## Install Herdr

```sh
mise use -g aqua:herdrdev/herdr
```

Or follow the [quick start](https://herdr.dev/tui/docs/quick-start/).

Then run `plugins/herdr/scripts/setup-herdr-tui.sh`.
