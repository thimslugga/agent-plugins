# Claude Code agent skills frontmatter

Use these extensions when authoring a skill for Claude Code. For a shared skill, keep its purpose and trigger in the standard `description` so other clients can discover it. The reference validator checks the portable format and reports unexpected top-level keys. Check a Claude-specific variant in Claude Code itself.

| Authoring decision | Claude Code fields |
| --- | --- |
| Add example requests to the skill listing | `when_to_use` appends trigger text to the description. |
| Require manual invocation | `disable-model-invocation: true` disables automatic selection. It also prevents preloading the skill into a subagent. |
| Offer background knowledge only | `user-invocable: false` hides the slash command and disables direct invocation while leaving model selection available. |
| Scope discovery to relevant files | `paths` accepts globs, for example `paths: ["**/*.sql"]`. |
| Document or bind command arguments | `argument-hint` displays usage in autocomplete. `arguments` names positional inputs for substitution in the body. |
| Select execution settings | `model` can select the model for direct invocation or a fork. `effort` sets reasoning effort subject to model support. |
| Run a task in isolation | `context: fork` starts a subagent. `agent` selects its type. With a fork, `background: false` waits for its result. |
| Configure runtime behavior | `hooks` registers lifecycle actions. `disallowed-tools` removes named tools while the skill is active. |

**Tool permissions.** The standard form of the experimental field is a space-separated string, for example `allowed-tools: Read Grep`. In Claude Code this pre-approves listed tools. Other tools remain subject to the harness permission policy. A read-only workflow needs enforcement from the target environment.

**Subagent preloading.** To supply skill content at startup, put a `skills` list in the Claude Code *subagent definition*, for example `.claude/agents/report-agent.md`. This is a separate file from the skill's own `SKILL.md`.

Consult the vendor references for the full field list and invocation semantics. [Claude Code skill frontmatter](https://code.claude.com/docs/en/skills#frontmatter-reference) · [Subagent skill preloading](https://code.claude.com/docs/en/sub-agents#preload-skills-into-subagents)
