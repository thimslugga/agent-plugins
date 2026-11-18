# Embed browser39 as a Rust library

Use this reference when a Rust application needs browser39 in its own process.
The library needs no `browser39` executable or JSONL files. For a subprocess
integration, use the bundled Rust watch wrapper described in
[Agent integrations](integrations.md).

Checked against upstream commit `a0182503031a1bee83c99af8ff531cdabc670bb5`
(browser39 2.0.0). The crate embeds V8 through `deno_core`. Building a Rust
application compiles that dependency graph, unlike installing the prebuilt CLI.
Use a current Rust toolchain that supports the upstream Rust 2024 edition.

## Minimal application

Add these dependencies to the application's `Cargo.toml`:

```toml
[dependencies]
browser39 = "2.0"
tokio = { version = "1", features = ["full"] }
anyhow = "1"
```

Place this complete example in `src/main.rs`:

```rust
use std::collections::HashMap;

use browser39::{BrowserService, Config, HttpMethod, InMemoryStore, SessionStore};

#[tokio::main(flavor = "current_thread")]
async fn main() -> anyhow::Result<()> {
    let mut config = Config::default();
    config.security.jsonl.redact = true;
    let store: Box<dyn SessionStore> = Box::new(InMemoryStore);
    let mut service = BrowserService::new(config, store).await?;

    let mut options = service.default_fetch_options();
    options.max_tokens = Some(4_000);
    let mut page = service
        .fetch(
            "https://example.com",
            &HttpMethod::Get,
            &HashMap::new(),
            None,
            None,
            &options,
        )
        .await?;

    service.redact_page(&mut page);
    println!("{}", page.markdown);
    Ok(())
}
```

Run the application with `cargo run`. On a large page, the first response can
contain a section map. Inspect `page.content_selectors` to choose a section.
The current-thread runtime also avoids requiring the service's DOM work to run
inside a `Send` task. Keep the same service for related browsing operations.

`BrowserService::new` uses JSONL transport policy. A direct `fetch` result is not
redacted automatically. The example enables that policy and calls `redact_page`
before printing. Apply the corresponding redaction helpers to cookies/storage
before exposing their results to a model. MCP transport guarantees do not apply
automatically to a direct library caller.

## Load configuration and choose persistence

`Config::default()` uses built-in defaults without reading a configuration file.
For an existing file and its environment-backed credentials, load it explicitly:

```rust
use browser39::{BrowserService, Config, create_session_store};

let mut config = Config::load(None)?;
config.security.jsonl.redact = true;
let store = create_session_store(
    &config.session.persistence,
    config.session.session_path.as_deref(),
)?;
let mut service = BrowserService::new(config, store).await?;
```

This fragment belongs inside an async function returning `anyhow::Result`.
`Config::load(None)` selects `BROWSER39_CONFIG` or the native OS configuration
path. An explicit file uses `Config::load(Some(std::path::Path::new("config.toml")))`.
See [Configuration](configuration.md) for path selection and credential fields.

The factory signature is
`create_session_store(&PersistenceMode, Option<&str>) -> anyhow::Result<Box<dyn SessionStore>>`.
It selects memory or encrypted disk storage from `config.session.persistence`.
The optional path overrides the session file. The encryption key remains under
the OS data directory's `browser39` folder.

`InMemoryStore` saves nothing across service instances, even when the
configuration's persistence field says disk. The chosen store controls behavior.
Disk snapshots preserve cookies, localStorage, and lightweight history metadata,
not full page HTML or Markdown. Refetch a restored URL before querying its DOM.
Snapshot-save failures are warnings in the reviewed service implementation.

A configured `start_url` is fetched during service construction. In the reviewed
source, a failed fetch propagates from `BrowserService::new`. The older config
guide's warning-and-continue statement does not match this constructor.
See the [startup fetch](https://github.com/alejandroqh/browser39/blob/a0182503031a1bee83c99af8ff531cdabc670bb5/src/service/service.rs#L217).

## Focused extraction and request parameters

Start from `service.default_fetch_options()` so the operation uses the service's
current fetch defaults. To render an already fetched section without another
HTTP request, choose a returned selector and change the options:

```rust
let mut options = service.default_fetch_options();
options.selector = Some("#section-id".to_owned());
options.show_selectors_first = false;
options.max_tokens = Some(2_000);
let section = service.render_current(&options)?;
let mut output = service.current_page_result()?.clone();
output.markdown = section.markdown;
service.redact_page(&mut output);
println!("{}", output.markdown);
```

Replace `#section-id` with a selector from the page. `render_current` returns a
`ConvertResult` with Markdown; it does not merge configuration defaults itself
or apply transport redaction. The fragment reuses the page redaction helper.
Alternatively pass those options to `fetch` to request the page again.

The async fetch arguments are, in order: URL, `&HttpMethod`,
`&HashMap<String, String>` headers, `Option<String>` body,
`Option<&str>` auth-profile name, and `&FetchOptions`.
For credentialed requests, load a named auth profile and pass `Some("profile")`.
Do not duplicate its secret into the headers map. Check `page.status`,
`page.truncated`, and `page.next_offset` before treating the output as complete.

Other public operations include `search_url`, `links`, `fetch_by_index`,
`fetch_by_text`, `back`, `forward`, `history`, `dom_query`, `dom_script`,
`fill`, `submit`, cookie methods, and storage methods. CSS selectors and supplied
scripts share the current parsed HTML. This is not a rendered Chrome runtime.
A script's `pending_navigation` is a request for the caller to handle; use the
service's navigation or submit methods to perform it.

The crate root exports `BrowserService`, `Config`, `PersistenceMode`,
`FetchOptions`, `HttpMethod`, `SessionStore`, `InMemoryStore`, and
`create_session_store`. Less common result/error types live in public modules
such as `browser39::core::page` and `browser39::service::service`.

## Sources

- [Current README: Rust library](https://github.com/alejandroqh/browser39/tree/main#rust-library)
- [Upstream library quick start](https://github.com/alejandroqh/browser39/blob/a0182503031a1bee83c99af8ff531cdabc670bb5/README.md#rust-library)
- [Public exports](https://github.com/alejandroqh/browser39/blob/a0182503031a1bee83c99af8ff531cdabc670bb5/src/lib.rs)
- [Service signatures, extraction, and redaction helpers](https://github.com/alejandroqh/browser39/blob/a0182503031a1bee83c99af8ff531cdabc670bb5/src/service/service.rs)
- [Default JSONL policy](https://github.com/alejandroqh/browser39/blob/a0182503031a1bee83c99af8ff531cdabc670bb5/src/service/service.rs#L108)
- [Raw fetch result](https://github.com/alejandroqh/browser39/blob/a0182503031a1bee83c99af8ff531cdabc670bb5/src/service/service.rs#L355) and [explicit page redaction](https://github.com/alejandroqh/browser39/blob/a0182503031a1bee83c99af8ff531cdabc670bb5/src/service/service.rs#L965)
- [Session store factory and snapshot contents](https://github.com/alejandroqh/browser39/blob/a0182503031a1bee83c99af8ff531cdabc670bb5/src/core/session_store.rs)
- [Fetch options and result types](https://github.com/alejandroqh/browser39/blob/a0182503031a1bee83c99af8ff531cdabc670bb5/src/core/page.rs)
