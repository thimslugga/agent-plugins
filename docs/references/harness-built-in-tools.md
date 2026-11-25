# Built-in tools by agent harness

Reference for the built-in tool names of Claude Code, Kiro, Pi, and Codex.
Use it when writing skills or agent instructions that must work across harnesses.

Written 2026-11-25. Tool sets change often, so re-check against the sources before relying on a name.

## Sources and confidence

| Harness | Source | Basis |
|---|---|---|
| Claude Code | <https://code.claude.com/docs/en/tools-reference> | Documentation only (closed source). |
| Kiro | <https://kiro.dev/docs/tools/> (page updated 2026-11-12), <https://kiro.dev/docs/reference/built-in-tools/> | Documentation only (closed source). |
| Pi | <https://github.com/earendil-works/pi>, commit `b882d08`, `packages/coding-agent/src/core/tools/` | Source code. |
| Codex | <https://github.com/openai/codex>, commit `06f334a`, `codex-rs/core/src/tools/` | Source code. |

Pi and Codex entries were read from source. Claude Code and Kiro entries come from vendor documentation, which can lag the binary.

## Quick map: common operations

| Operation | Claude Code | Kiro (CLI V3) | Pi | Codex |
|---|---|---|---|---|
| List directory | `Glob` (or `Bash`) | `list_directory` | `ls` | `exec_command` |
| Find files by glob | `Glob` | `file_search` | `find` | `exec_command` |
| Search contents | `Grep` | `grep_search` | `grep` | `exec_command` |
| Read file | `Read` | `read_file` | `read` | `exec_command` |
| Create/overwrite file | `Write` | `fs_write` | `write` | `apply_patch` |
| Edit file | `Edit` | `str_replace` | `edit` | `apply_patch` |
| Run shell command | `Bash` | `execute_bash` | `bash` | `exec_command` |
| Web search | `WebSearch` | `remote_web_search` | none | `web_search` |
| Fetch URL | `WebFetch` | `web_fetch` | none | none (use shell) |
| Spawn sub-agent | `Agent` | `invoke_sub_agent` | none | `spawn_agent` |

Names that do not exist in any of the four harnesses: `list_files`, `smart_read`. `grep_search` exists only in Kiro.

## Claude Code

Source: documentation. Tool names are the exact strings used in permission rules, subagent tool lists, and hook matchers.
`Glob` and `Grep` are absent by default on macOS, Linux, and WSL (the docs say so; `Bash` covers the same ground there).

| Group | Tools |
|---|---|
| Files | `Read`, `Write`, `Edit`, `NotebookEdit`, `Glob`, `Grep`, `LSP` |
| Shell | `Bash`, `PowerShell`, `Monitor` |
| Web | `WebFetch`, `WebSearch` |
| Agents | `Agent`, `SendMessage`, `ListAgents`, `TaskStop`, `SubagentHandback` |
| Task tracking | `TaskCreate`, `TaskGet`, `TaskList`, `TaskUpdate`, `TodoWrite` (off by default) |
| Planning and worktrees | `EnterPlanMode`, `ExitPlanMode`, `EnterWorktree`, `ExitWorktree` |
| Scheduling | `CronCreate`, `CronDelete`, `CronList`, `ScheduleWakeup`, `RemoteTrigger`, `Workflow` |
| MCP | `ListMcpResourcesTool`, `ReadMcpResourceTool`, `WaitForMcpServers`, `ToolSearch` |
| User interaction | `AskUserQuestion`, `PushNotification`, `SendUserFile`, `SendFeedback`, `EndConversation` |
| Skills and plugins | `Skill`, `ListSkills`, `SearchSkills`, `SuggestSkills`, `propose_skills`, `ListPlugins`, `SearchPlugins`, `SuggestPluginInstall`, `ShareOnboardingGuide` |
| Other | `Artifact`, `REPL` (Code Mode only), `ReportFindings` |

Permission rule format is `ToolName(specifier)`, for example `Bash(npm run *)`, `Read(~/secrets/**)`, `Edit(/src/**)`, `WebFetch(domain:example.com)`.
`TaskOutput` was removed in v2.1.277.

## Kiro

Source: documentation. CLI V3 and the IDE share one tool catalog. CLI 2.x used older names.

### Catalog (V3)

| Tool | Category | Description | CLI 2.x name |
|---|---|---|---|
| `read_file` | read | Read one file (text or image). One call per file. | `read`, alias `fs_read` |
| `list_directory` | read | List directory contents in long format. | none |
| `file_search` | read | Fuzzy file-path search (glob patterns). | `glob` |
| `grep_search` | read | Regex content search. | `grep` |
| `code` | read, write | AST code analysis: signatures, symbols, fuzzy search. Tree-sitter, optional LSP. CLI only. | none |
| `fs_write` | write | Create or overwrite a file. | `write` |
| `fs_append` | write | Append to an existing file. | none |
| `str_replace` | write | Exact-text replacement. | none |
| `delete_file` | write | Delete a file. | none |
| `execute_bash` (`execute_pwsh` on Windows) | shell | Run a shell command. Supports `run_in_background`. | `shell`, `execute_cmd` |
| `remote_web_search` | web | Web search (shown as `web_search`). | none |
| `web_fetch` | web | Fetch a URL as text. Limits: 10 MB, 30 s, text/HTML only. | none |
| `invoke_sub_agent` | subagent | Delegate a task to an agent in isolated context. | `delegate` |
| `disclose_context` | context | Activate skills or steering files. | none |
| `introspect` | context | Search the indexed Kiro docs. | none |
| `knowledge` | context | Search knowledge bases (experimental, CLI). | none |
| `createHook` | session | Create agent hooks from chat (IDE, CLI). | none |
| `kiro_powers` | session | List, activate, and use powers (IDE, Web, Mobile). | none |

IDE only: `control_bash_process` / `control_pwsh_process`, `get_process_output`, `list_processes`, plus editor-native `read_code` and semantic rename.
CLI 2.x only, not in V3: `session`, `tool_search`, `thinking`, `use_aws` (alias `aws`), `delegate`, `task` (aliases `todo`, `todo_list`), `goal`. V3 has no task-list tool.
Kiro CLI 2.31+ loads MCP tools on demand (`tool_load` appears before `tool_call`).

### Configuration

The `tools` field of a custom agent takes category tags (`read`, `write`, `shell`, `web`, `subagent`) or tool IDs. Special values: `@builtin`, `@mcp`, `*`. Use `excludedTools` to remove categories.
`knowledge` and `invoke_sub_agent` have no category tag. Select them by ID, `@builtin`, or `*`.
CLI 2.x per-tool settings live under `toolsSettings` (`allowedPaths`, `deniedPaths`, `allowedCommands`, `deniedCommands`, `autoAllowReadonly`, `denyByDefault`).
`.kiroignore` blocks direct reads in V3 and filters `file_search` and `grep_search` results.

## Pi

Source: `packages/coding-agent/src/core/tools/` at commit `b882d08`. Pi ships eight tools and no sub-agents or plan mode.

| Tool | Parameters | Behaviour |
|---|---|---|
| `read` | `path`, `offset?` (1-indexed line), `limit?` | Text or image (jpg, png, gif, webp, bmp). Output truncated by lines and bytes. |
| `write` | `path`, `content` | Create or overwrite a file. |
| `edit` | `path`, `edits[]` of `{oldText, newText}` | Targeted replacements. Each `oldText` must be unique in the original file, and edits must not overlap. |
| `bash` | `command`, `timeout?` (seconds, none by default) | Returns combined output, `truncated`, `full_output_path`, `exit_code`, `wall_time_seconds`. |
| `powershell` | same shape as `bash` | Windows PowerShell variant. |
| `grep` | `pattern`, `path?`, `glob?`, `ignoreCase?`, `literal?`, `context?`, `limit?` | Respects `.gitignore`. Truncates matches, bytes, and long lines. |
| `find` | `pattern`, `path?`, `limit?` (default 1000) | Glob search, relative paths, respects `.gitignore`. |
| `ls` | `path?`, `limit?` (default 500) | Alphabetical, `/` suffix on directories, includes dotfiles. |

Defaults (`settings-manager.ts`, `DEFAULT_TOOL_NAMES`): only `read`, `bash`, `edit`, `write` are active.
`createReadOnlyToolDefinitions` gives `read`, `grep`, `find`, `ls`.
Pass `--tools`/`-t` for an allowlist, `--exclude-tools`/`-xt`, `--no-tools`/`-nt`, or `--no-builtin-tools`/`-nbt`.
Extensions can register more tools. Pi has no built-in permission system: tools run with the process's OS permissions. Sandbox it if you need limits.

## Codex

Source: `codex-rs/core/src/tools/` (`spec_plan.rs`, `handlers/`) at commit `06f334a`.
Codex has no dedicated read, list, or search tools. Exploration goes through the shell tool, and edits go through `apply_patch`.
Most tools are gated by feature flags, model metadata, or config, so a given session exposes only a subset.

### Core tools

| Tool | Gate | Description |
|---|---|---|
| `exec_command` | `ShellTool` feature and a shell-capable model | "Runs a command in a PTY, returning output or a session ID for ongoing interaction." Parameters include `cmd` (required), `workdir`, `shell`, `tty`, `login`, `yield_time_ms`, `max_output_tokens`. |
| `write_stdin` | `UnifiedExec` feature | Write to, or poll, a running `exec_command` session. Parameters: `session_id`, `chars`, `yield_time_ms`, `max_output_tokens`. |
| `apply_patch` | model sets `apply_patch_tool_type` | Freeform tool: the patch text is the argument, not JSON. The main edit and create mechanism. |
| `update_plan` | `update_plan_enabled` config | Update the task plan (`plan`, `explanation`). |
| `view_image` | `ViewImage` feature | View a local image file from disk. |
| `web_search` | hosted tool, web-search mode | Live or cached web search, run on the model provider side. |
| `tool_search` | tool-search enabled | Find deferred tools, including MCP tools. |

### MCP and plugin tools

| Tool | Description |
|---|---|
| `list_mcp_resources`, `list_mcp_resource_templates`, `read_mcp_resource` | Present when MCP servers are configured. |
| `request_plugin_install`, `list_available_plugins_to_install` | Tool-suggest flow, when candidates exist. |
| MCP tools | Named `mcp__<server>__<tool>`, loaded from configured servers. |

### Multi-agent tools

Present when collaboration tools are enabled. Two generations exist.

| Version | Tools |
|---|---|
| v1 | `spawn_agent`, `send_input`, `resume_agent`, `wait_agent`, `close_agent` |
| v2 | `spawn_agent`, `send_message`, `followup_task`, `wait_agent`, `interrupt_agent`, `list_agents` |

### Conditional and experimental tools

| Tool | Gate |
|---|---|
| `request_user_input` | `experimental_request_user_input_enabled` |
| `request_user_input_async`, `send_message_to_user_async` | Model lists them in `experimental_supported_tools`, or the `SendMessageToUserAsync` feature |
| `request_permissions` | `RequestPermissionsTool` feature |
| `new_context`, `get_context_remaining` | `TokenBudget` feature |
| `curr_time`, `sleep` | `CurrentTimeReminder` / `SleepTool` features, or the model lists `clock` |
| `wait_for_environment` | `DeferredExecutor` feature |
| `exec`, `wait` | Code mode (`code-mode-protocol`): a JavaScript execution tool and its wait tool |
| `imagegen` | `ImageGeneration` feature |
| `test_sync_tool` | Test-only, via `experimental_supported_tools` |

Codex runs shell commands under a sandbox (`--sandbox read-only | workspace-write | danger-full-access`) and an approval policy (`--ask-for-approval`).

## Verifying a name

- Pi: `grep -rn 'name: "' packages/coding-agent/src/core/tools/*.ts`
- Codex: `grep -rn 'ToolName::plain\|TOOL_NAME' codex-rs/core/src/tools codex-rs/tools`
- Kiro, Claude Code: re-read the linked docs.
