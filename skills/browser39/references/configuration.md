# Configuration

Read this reference before changing search settings, session persistence, or
credentials. Inspect existing values first; change only the settings needed for
the task. The [template](../assets/config.toml) is optional, not an active config.

## File selection and defaults

The selected path is `--config PATH`, otherwise `BROWSER39_CONFIG`, otherwise
the OS configuration directory. These select one file, not three merged files.

| Platform | Usual default configuration path |
| --- | --- |
| Linux | `$XDG_CONFIG_HOME/browser39/config.toml`, or `~/.config/browser39/config.toml` |
| macOS | `~/Library/Application Support/browser39/config.toml` |
| Windows | `%APPDATA%\browser39\config.toml` |

The source uses `dirs::config_dir()`. The upstream configuration guide gives
only the Linux-style path. Use an explicit path for portable deployments:

```bash
browser39 --config /path/to/config.toml fetch https://example.com
```

| Section | Relevant settings and source-verified defaults |
| --- | --- |
| `[search]` | `engine`: URL template containing `{}`; default `https://html.duckduckgo.com/html/?q={}` |
| `[session]` | `start_url`: unset; `timeout_secs = 30`; `max_redirects = 10`; version-specific `user_agent` |
| `[session]` persistence | `persistence = "disk"`; optional `session_path` overrides the session file |
| `[session.defaults]` | `max_tokens`: unlimited; `strip_nav = false`; `include_links = true`; `include_images = false` |
| `[auth.<name>]` | Named credential profile with `header`, `domains`, and `value` or `value_env`; optional `value_prefix` |
| `[[cookies]]` | Preloaded cookie `name`, `domain`, `value` or `value_env`; optional `path`, `secure`, `http_only`, `sensitive` |
| `[[storage]]` | Preloaded localStorage `origin`, `key`, `value` or `value_env`; optional `sensitive` |
| `[[headers]]` | `domains` plus a `values` map; per-request headers win on conflict |
| `[security]` | Lists of sensitive cookie/header names |
| `[security.patterns]` | Label-to-regex map for redaction patterns |
| `[security.mcp]` | `redact = true`; cannot be disabled |
| `[security.jsonl]` | `redact = false` upstream; set true for redacted agent IPC |

The source's `strip_nav = false` and versioned User-Agent differ from the older
configuration table. The bundled template explicitly selects Brave, 4,000 tokens,
navigation filtering, and JSONL redaction. Do not describe them as server defaults.
Use explicit JSONL `options` when extraction behavior matters; those commands do
not necessarily inherit the same defaults as CLI/MCP calls.

## Credentials and domain rules

Prefer environment-backed auth profiles to literal tokens in configuration:

```toml
[auth.github]
header = "Authorization"
value_env = "GITHUB_TOKEN"
value_prefix = "Bearer "
domains = ["api.github.com"]
```

Supply the environment variable to the browser39 process outside the model
conversation. A missing referenced variable fails configuration loading. If both
`value` and `value_env` exist, `value` wins. Domain patterns restrict where a
profile is usable; a mismatch returns `AUTH_PROFILE_DOMAIN_MISMATCH`.
`*.example.com` matches subdomains, not the apex `example.com`; list both when
both are required.

Use the profile name in the operation:

```text
browser39_fetch url="https://api.github.com/repos/alejandroqh/browser39" auth_profile="github"
```

For session preloading, add only the entries that the task needs:

```toml
[[cookies]]
name = "session"
value_env = "SESSION_TOKEN"
domain = "app.example.com"
path = "/"
secure = true
http_only = true
sensitive = true

[[storage]]
origin = "https://app.example.com"
key = "theme"
value = "dark"

[[headers]]
domains = ["api.example.com"]
values = { "Accept" = "application/json" }
```

Use `sensitive = true` for credential-bearing cookie/storage values. Default
header rules are not credential storage and are not masked like auth profiles.
Use auth profiles for Authorization and API keys. Preserve opaque secret handles
returned by MCP instead of trying to reveal the underlying values.

## Session lifecycle

At startup, browser39 loads configuration, resolves environment references,
restores disk state where supported, then applies preloaded cookies and storage.
Configuration entries override restored entries. Default headers are active before
an optional `start_url` fetch. In the reviewed source, a failed start-page fetch
propagates from service construction. Watch/batch startup fails; an MCP worker
can fail before serving requests. The older configuration guide's claim that
startup logs a warning and continues does not match this source. One-shot
fetch/search/browse clear `start_url` before constructing their service.

Watch and MCP stdio use configured persistence, with disk as the default.
The documented Linux session path is `~/.local/share/browser39/session.enc`;
use `session_path` to select an explicit path. Sessions are AES-256-GCM encrypted.
`browser39 --no-persist watch commands.jsonl` forces memory-only state.

CLI fetch/search/browse, batch, and HTTP MCP use in-memory stores in the reviewed
source. Reuse one watch process or stdio session when cookies/history must carry
across operations. Do not assume separate one-shot CLI commands share a session.

## MCP configuration tools

The reviewed MCP configuration handlers load/save the path from
`BROWSER39_CONFIG` or the OS default, even if startup used `--config` with another
path. Before editing settings through MCP, set `BROWSER39_CONFIG` in that server
process to the intended file and restart it. Otherwise edit the explicit file
directly and restart. A startup `--config` flag alone does not direct these writes.

Inspect a section with `browser39_config_show section="search"`; omit `section`
to inspect the full masked configuration. Supported sections include `session`,
`search`, `auth`, `cookies`, `storage`, `headers`, and `security`.

```text
browser39_config_set key="search.engine" value="https://search.brave.com/search?q={}"
browser39_config_header_set domains=["search.brave.com"] values={"Accept-Language":"en-US,en;q=0.9"}
```

Header rules use `domains` and `values`, not `domain`, `header`, and `value`.
`browser39_config_header_delete domains=["search.brave.com"]` removes a header
rule by its exact domains array, including order. Setting the same array replaces
that rule's whole values map. Preserve other values that the rule still needs.
Use the connected tool schema for typed `config_set` values.
The `config_auth_set/delete`, `config_cookie_set/delete`,
`config_storage_set/delete`, and `config_header_set/delete` pairs edit persistent
configuration. Runtime cookie/storage tools change session state instead.

Configuration tools save changes and reload the current service. Search,
timeout/fetch defaults, and header rules affect subsequent calls. User-Agent,
redirect limits, and the session-store choice require a restart. A changed
`start_url` takes effect only on startup. Deleting a configured cookie/storage
entry removes its preload rule; use runtime deletion tools to clear current state.

The reviewed loader can rewrite a configuration's version stamp on startup.
Validate example files through temporary copies when the originals must stay intact.

## Sources

Reviewed 2026-11-18 against commit `a0182503031a1bee83c99af8ff531cdabc670bb5`:

- [Configuration guide and complete schema](https://github.com/alejandroqh/browser39/blob/main/docs/config.md)
- [Configuration path selection and defaults](https://github.com/alejandroqh/browser39/blob/a0182503031a1bee83c99af8ff531cdabc670bb5/src/core/config.rs)
- [CLI transport and store selection](https://github.com/alejandroqh/browser39/blob/a0182503031a1bee83c99af8ff531cdabc670bb5/src/main.rs)
- [MCP configuration tools](https://github.com/alejandroqh/browser39/blob/main/docs/mcp.skill.md)
- [MCP configuration writes and reload](https://github.com/alejandroqh/browser39/blob/a0182503031a1bee83c99af8ff531cdabc670bb5/src/mcp/commands.rs)
- [Service reload behavior](https://github.com/alejandroqh/browser39/blob/a0182503031a1bee83c99af8ff531cdabc670bb5/src/service/service.rs)
