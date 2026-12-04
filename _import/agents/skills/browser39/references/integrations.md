# Bundled agent integrations

Use these complete upstream examples to add `web_search` and `visit_website`
tools to an agent. Each manages a reusable `browser39 watch` subprocess, emits
JSONL commands, polls results, and supplies LLM tool schemas and dispatch functions.
These wrappers require the installed executable; the Rust wrapper does not embed
the browser39 library. For embedding, read [Rust library](rust-library.md).

## Local files and provenance

| Language | Complete bundled source | Requirements and API |
| --- | --- | --- |
| Python | [browser39_tools.py](../assets/integrations/browser39_tools.py) | Python 3; standard library; `TOOL_DEFINITIONS`, `web_search`, `visit_website`, `dispatch_tool`, `BrowserClient` |
| TypeScript | [browser39_tools.ts](../assets/integrations/browser39_tools.ts) | Node.js and a TypeScript runner/compiler; `TOOL_DEFINITIONS`, `webSearch`, `visitWebsite`, `dispatchTool` |
| Rust | [browser39_tools.rs](../assets/integrations/browser39_tools.rs) | Rust 1.88+ with edition 2024, `serde_json = "1"`; `tool_definitions`, `web_search`, `visit_website`, `dispatch_tool` |

The files are unmodified copies from upstream commit
`a0182503031a1bee83c99af8ff531cdabc670bb5`. Their
[manifest](../assets/integrations/UPSTREAM.json) records source URLs, Git blob IDs,
byte sizes, and SHA-256 hashes. Their [Apache-2.0 license](../assets/integrations/LICENSE)
applies to these files; the skill's MIT metadata does not relicense them.
Preserve upstream attribution and mark modifications when adapting copies.

## Run the demonstrations

From this skill's directory, with `browser39` on PATH:

```bash
python3 assets/integrations/browser39_tools.py
npx tsx assets/integrations/browser39_tools.ts
```

These demonstrations search DuckDuckGo and fetch `https://example.com`.
`npx tsx` needs the TypeScript runner even though the example calls itself
"zero dependencies". The TypeScript example also invokes the shell `sleep`
command, which needs replacement when targeting native Windows.

For the Rust demonstration, create a separate Cargo project. Copy
`browser39_tools.rs` into that project's `src/main.rs`, then use this manifest:

```toml
[package]
name = "browser39-watch-demo"
version = "0.1.0"
edition = "2024"
rust-version = "1.88"

[dependencies]
serde_json = "1"
```

Run `cargo run` from that project. It also starts the executable and contacts the
same demo sites. It needs no `browser39` crate dependency; that is the separate
[library integration](rust-library.md).

## Connect an agent

Copy the selected file into the agent project and import its tool definitions
and dispatcher. Pass each model-selected tool name and parsed arguments to that
dispatcher. The visit function accepts a URL and an optional CSS selector.
Without a selector, inspect the section map before selecting the next fetch.

The schemas use `input_schema`. Convert them if the model API expects another
format; the upstream comment calling them Anthropic/OpenAI format does not make
them interchangeable. Preserve typed arguments rather than constructing shell
commands from model output.

The upstream entrypoints demonstrate startup and cleanup. For imported use, make
lifecycle ownership explicit: Python has `BrowserClient.quit()` and an internal
module singleton; TypeScript's client and Rust's singleton are private. Expose an
application-owned shutdown function when adapting those modules.

## Adaptation checklist

The copies preserve upstream behavior and limitations. Before using them for
concurrent or persistent agent work:

- Replace the shared `browser39_agent` temporary directory with a unique directory
  per process. The wrappers truncate their files on startup, which can disrupt
  another wrapper using the same directory.
- Replace fixed startup sleeps with a matching successful `info` response. Check
  child exit and retain stderr so startup errors do not become opaque timeouts.
- Serialize calls or assign and correlate both `id` and `seq` under one owner.
  The examples match `seq` and inspect only the final two result lines.
- Read results incrementally, handle incomplete lines, and retain unread results
  across output rotation. Do not use those final-two-line readers for a busy queue.
- Wait for `quit` acknowledgement and bounded process exit. The TypeScript
  example sends `quit` then kills immediately; Rust's shutdown wait is unbounded.
- Select an isolated configuration/session for each independent agent when state
  must not be shared. The wrappers inherit browser39's default persistence.
- Replace the DuckDuckGo URL and result parser together when using another engine.
  Changing `search.engine` does not affect these hard-coded search functions.
- Preserve failures as structured errors in the agent adapter. The example search
  functions can turn fetch errors into empty results; text errors are not page data.
- Replace byte-index string slicing in the Rust demo before printing arbitrary
  Unicode; its demo previews can panic on a UTF-8 boundary.

Use [Watch](watch.md) as the lifecycle and retry contract when adapting a wrapper.
Retain the bundled originals as references and modify application copies.

## Sources

- [Upstream examples directory](https://github.com/alejandroqh/browser39/tree/main/examples)
- [Python source](https://github.com/alejandroqh/browser39/blob/a0182503031a1bee83c99af8ff531cdabc670bb5/examples/browser39_tools.py)
- [TypeScript source](https://github.com/alejandroqh/browser39/blob/a0182503031a1bee83c99af8ff531cdabc670bb5/examples/browser39_tools.ts)
- [Rust watch wrapper](https://github.com/alejandroqh/browser39/blob/a0182503031a1bee83c99af8ff531cdabc670bb5/examples/browser39_tools.rs)
