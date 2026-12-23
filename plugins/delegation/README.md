# Delegation Agent Plugin

Orchestrator and worker delegation for coding agents: when to hand work to a subagent, how to brief it, and how to verify what comes back. The plugin ships a runtime-agnostic policy plus Kiro agents, steering, and hooks that implement it.

## Installation

Claude Code:

```text
/plugin install delegation@agent-plugins
```

On Claude Code 2.1.275 or later, in one step: `/plugin install delegation --marketplace thimslugga/agent-plugins`

Kiro IDE: Powers > Add Custom Power > Import power from GitHub > `https://github.com/thimslugga/agent-plugins/tree/main/plugins/delegation`

## Contents

| Path                              | Purpose                                                                                                                             |
| --------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------- |
| `skills/delegation/`              | When to delegate (the working-set rule), the worker brief format, and result verification.                                          |
| `dev.kiro/steering/delegation.md` | The always-loaded delegation policy. Runtime mechanics live in `dev.kiro/steering/adapters/`.                                       |
| `dev.kiro/agents/`                | Agent specs: `challenger`, `reviewer`, and the `worker-builder`, `worker-cheap`, `worker-researcher` and `worker-standard` workers. |
| `dev.kiro/context/`               | Plan template and the plan-challenger and reviewer checklists.                                                                      |
| `dev.kiro/hooks/`                 | Guardrail, lint-and-format, and locale hooks.                                                                                       |
| `dev.kiro/steering/`              | Shared steering: code conventions, security, structure, tech, and product.                                                          |
| `mcp.json`                        | Remote MCP servers: github, context7, aws-knowledge, exa.                                                                           |
