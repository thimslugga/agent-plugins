# MCP and JSONL integrations

Read this reference when connecting an agent, adding browser39 tool wrappers, or
diagnosing state and protocol errors. Checked against upstream `main` commit
`a0182503031a1bee83c99af8ff531cdabc670bb5` on 2026-11-18.

## Choose a transport

| Need | Command | State and lifecycle |
| --- | --- | --- |
| Local MCP client | `browser39 mcp` | Client starts the process and owns its stdio connection |
| HTTP MCP client | `browser39 mcp --transport sse --port 8039` | Streamable HTTP despite the `sse` option name; per-session memory state |
| Custom agent with ongoing work | `browser39 watch commands.jsonl --output results.jsonl` | Processes existing complete lines, then new appended lines until `quit` |
| One script with known operations | `browser39 batch commands.jsonl --output results.jsonl` | Processes the file and exits at EOF or `quit` |

Use one transport for each browser process. MCP uses MCP messages; watch and
batch use action envelopes. A JSONL action is not an MCP request.

## MCP

Register `browser39` with arguments `["mcp"]` in the client's MCP configuration.
Use an absolute binary path if the client's PATH differs from the terminal.
Installation and client-specific registration belong in the installation guide
linked from [SKILL.md](../SKILL.md).

Let an MCP client handle `initialize`, `notifications/initialized`, discovery, and
tool calls. Discover the installed server's tool schemas before constructing
calls. A pre-initialization `server/discover` probe can return `-32601 Method not
found`; clients can then fall back to `initialize`.

The source defines 29 tools, grouped by purpose:

| Purpose | Tools |
| --- | --- |
| Search and navigation | `browser39_search`, `browser39_fetch`, `browser39_click`, `browser39_links`, `browser39_back`, `browser39_forward` |
| State and history | `browser39_info`, `browser39_history` |
| DOM and forms | `browser39_dom_query`, `browser39_fill`, `browser39_submit` |
| Session cookies | `browser39_cookies`, `browser39_set_cookie`, `browser39_delete_cookie` |
| Session localStorage | `browser39_storage_get`, `browser39_storage_set`, `browser39_storage_delete`, `browser39_storage_list`, `browser39_storage_clear` |
| Configuration inspection | `browser39_config_show`, `browser39_config_set` |
| Persistent configuration entries | `browser39_config_auth_set`, `browser39_config_auth_delete`, `browser39_config_cookie_set`, `browser39_config_cookie_delete`, `browser39_config_storage_set`, `browser39_config_storage_delete`, `browser39_config_header_set`, `browser39_config_header_delete` |

`browser39_links` reads the current page without another HTTP request. Follow
its returned link indices with `browser39_click`; indices belong to that page.
`browser39_history` finds past URLs. `browser39_info` reports the current URL,
history position, cookie count, and uptime.

MCP fetch options are top-level parameters, including `selector`, `max_tokens`,
`offset`, and `show_selectors_first`. In JSONL, those fields belong under
`options`. Use `next_offset` from a truncated response to request the next chunk;
offsets count estimated tokens, not bytes.

For DOM extraction, pass `selector` and optional `attr` such as `textContent` or
`href`. Use `script` for JavaScript expressions against the current parsed DOM.
This sandbox does not run page-owned SPA scripts or expose JavaScript `fetch()`.
Use a browser39 fetch action for HTTP requests.

For forms, fill either `selector` plus `value`, or a `fields` array of objects.
Pass the form's CSS selector to `browser39_submit`. Form submission and
POST/PUT/PATCH/DELETE requests can change the remote application.

Read-only MCP resources expose current state:

| URI | Content |
| --- | --- |
| `browser39://page` | Current page Markdown |
| `browser39://page/links` | Current links as JSON |
| `browser39://page/meta` | Current page metadata as JSON |
| `browser39://cookies` | Current-domain cookies as JSON |

Stdio sessions use configured persistence; disk persistence is the default.
`browser39 --no-persist mcp` keeps session state in memory. HTTP MCP sessions
always use separate in-memory stores. HTTP mode binds `0.0.0.0`, so use it when
the requested deployment needs a network listener.

MCP redaction is enabled. Reference existing auth profiles or opaque secret
handles instead of placing credentials in the conversation. Runtime cookie and
storage tools affect session state; `config_*` tools edit persistent configuration.

Sources: [MCP guide](https://github.com/alejandroqh/browser39/blob/main/docs/mcp.skill.md),
[server startup](https://github.com/alejandroqh/browser39/blob/a0182503031a1bee83c99af8ff531cdabc670bb5/src/mcp/mod.rs),
[handshake compatibility](https://github.com/alejandroqh/browser39/blob/a0182503031a1bee83c99af8ff531cdabc670bb5/src/mcp/pre_init.rs).

## Watch, wrappers, and Rust embedding

For file-based IPC, read [Watch mode](watch.md). It covers startup, append-only
files, complete-line framing, actions, result correlation, sequence ordering,
rotation, errors, retries, state persistence, and shutdown. Batch uses the same
JSONL action envelopes but exits at EOF or `quit` with an in-memory store.

Use [Bundled integrations](integrations.md) for the complete local Python,
TypeScript, and Rust watch wrappers, their public tool APIs, runnable demos,
source/license provenance, and adaptation checklist.

For a Rust application that embeds the engine without subprocesses or file IPC,
read [Rust library](rust-library.md). It includes a complete async application,
Cargo dependencies, configuration, session-store selection, selectors, and
explicit redaction before exposing fetched content to a model.
