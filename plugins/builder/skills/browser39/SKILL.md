---
name: browser39
description: >-
  Install, configure, and use browser39 for web search, page extraction, DOM
  queries, forms, and stateful agent browsing through MCP, CLI, or JSONL.
  Use when working with browser39 tools, setting up its CLI or Claude MCP
  integration, or embedding it in an agent. Includes focused section retrieval
  and recovery from blocked search engines.
license: MIT
metadata:
  version: 1.3.0
---

# browser39

Use browser39 to search the web, extract Markdown, inspect a page, follow links,
and interact with forms. It is one Rust binary with embedded V8 and no external
Chrome installation. This skill covers setup and operation across its transports.

## When to use

- Use connected `browser39_*` MCP tools when they are available.
- Use the CLI for one-shot fetches, searches, or terminal reading.
- Use JSONL watch for a persistent agent subprocess without MCP. Use batch for a
  finite command file. Complete Python, TypeScript, and Rust wrappers are bundled.
- Use the Rust library to embed the engine directly without a subprocess or IPC.
- Use another browser when the task requires screenshots, browser rendering, or
  a site's full SPA runtime. The current pipeline parses HTML and runs supplied
  DOM scripts; it does not run a page's application scripts like Chrome.

## Setup and reference routing

First check `browser39 --version` and `browser39 --help` if using the executable.
Installing the binary, loading this skill, and registering an MCP server are
separate steps. Run bundled paths from this skill's directory.

| Task | Read |
| --- | --- |
| Install the binary, build it, or connect Claude Code/Desktop | [Installation](references/installation.md) |
| Configure search, sessions, auth, cookies, storage, headers, or redaction | [Configuration](references/configuration.md) |
| Choose selectors, extract sections, query the DOM, or recover blocked searches | [Browsing](references/browsing.md) |
| Choose MCP/JSONL or discover MCP tools | [Transports](references/transports.md) |
| Implement a persistent JSONL subprocess and handle its lifecycle | [Watch mode](references/watch.md) |
| Use the complete bundled Python, TypeScript, or Rust watch wrappers | [Agent integrations](references/integrations.md) |
| Embed browser39 in a Rust application without IPC | [Rust library](references/rust-library.md) |

## Install and CLI quick start

The bundled installer supports Linux/macOS x64 and arm64, plus Windows x64 from
Bash. It installs the CLI binary; it does not change MCP client settings.

```bash
./scripts/install-browser39
browser39 --version
browser39 fetch https://example.com
browser39 search 'rust async traits' --output json
browser39 browse https://en.wikipedia.org/wiki/Artemis_II -s crew --print
```

Use `--version vX.Y.Z`, `--dir DIR`, `--force`, or `--dry-run` with the installer.
For npm, Cargo, source builds, native Windows downloads, Claude setup, and the
upstream multi-client installer, read [Installation](references/installation.md).
CLI `fetch` has no `--selector` flag; use MCP or JSONL for CSS section extraction.

## Features

| Capability | Operation |
| --- | --- |
| Focused reading | Content-section map, token estimates, CSS selectors, heading auto-expansion, token budgets |
| Markdown output | Navigation filtering, compact link references in JSON, URL shortening, link deduplication |
| Navigation | Fetch, click, links, back, forward, history, current-page information |
| DOM and forms | CSS extraction or supplied JavaScript; fill fields and submit forms |
| Session state | Cookies, localStorage, history; encrypted persistence where the transport supports it |
| Credentials | Named auth profiles, domain restrictions, sensitive-field redaction, opaque secret handles |
| Configuration | TOML plus MCP tools for settings, auth profiles, cookies, storage, and headers |
| Integration | MCP stdio/HTTP, CLI fetch/search/browse, JSONL watch/batch, Rust library |

## How to browse

1. Search with `browser39_search query="..."` when a search is needed. Examine the
   returned page for a block or CAPTCHA before using its links.
2. Fetch a relevant URL with `browser39_fetch url="..."`. If it returns a section
   map, choose the section that answers the request.
3. Fetch that section with `browser39_fetch url="..." selector="#section-id"`.
   Use a selector from the returned map; heading IDs expand to their section.
4. For a single value on the current page, use `browser39_dom_query` with a CSS
   `selector` or a supplied `script`. Check the returned result and any error.
5. Reuse the current session for follow-up operations. Read
   [Browsing](references/browsing.md) before forms, selector troubleshooting, or
   search-engine rotation. Submit only actions within the user's requested scope.

Small pages can return content directly. Selectors apply to the parsed HTML;
XPath, `text=...`, and jQuery `:contains()` are not supported. Browser DOM scripts
and CSS extraction have different state behavior; see the browsing reference.

## Configuration quick start

Select a configuration file explicitly when reproducibility matters:

```bash
browser39 --config /path/to/config.toml fetch https://example.com
```

Path selection: `--config` > `BROWSER39_CONFIG` > the OS configuration directory.
On Linux the usual default is `~/.config/browser39/config.toml`. Other platforms
use their native configuration directory; see the configuration reference.

[assets/config.toml](assets/config.toml) is an optional starting template. It
selects Brave, strips navigation, sets a 4,000-token fetch default, and enables JSONL
redaction. These are this skill's choices, not all upstream defaults. Its auth,
cookie, storage, and start-page examples are commented out.

Inspect existing MCP settings before changing them. Read the custom-config-path
caveat in [Configuration](references/configuration.md) before MCP settings edits:

```text
browser39_config_show section="search"
browser39_config_set key="search.engine" value="https://search.brave.com/search?q={}"
```

Change only settings needed for the task. Prefer named auth profiles with
`value_env` and restricted domains. Default headers are not credential storage.
MCP always redacts secrets; JSONL redaction is off by default upstream. Read
[Configuration](references/configuration.md) before handling credentials or
changing persistent session behavior.

## Compatibility and sources

Reviewed against upstream `main` at
`a0182503031a1bee83c99af8ff531cdabc670bb5` and the installed `browser39 2.0.0` CLI.
Use the installed tool schemas and `--help` when a different release disagrees.
The references cite upstream docs and source where those docs conflict. Start at
[the upstream README](https://github.com/alejandroqh/browser39/blob/main/README.md).
