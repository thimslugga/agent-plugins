# Browsing, selectors, and search recovery

Read this reference for focused extraction, DOM queries, forms, or blocked search
engines. Prefer the current tool schema when running a different server version.

## Read only the needed content

Fetch a page once to discover its content sections. If a section map appears,
select the section that answers the request, then fetch it with its returned CSS
selector. Small pages can return their content directly.

```text
browser39_fetch url="https://en.wikipedia.org/wiki/Artemis_II"
browser39_fetch url="https://en.wikipedia.org/wiki/Artemis_II" selector="#Crew" max_tokens=2000 show_selectors_first=false
```

`#Crew` is illustrative; use an ID from the actual response. A heading selector
expands through its section until the next same-level or higher-level heading.
CSS containers such as `article` return that element's content. For truncated
output, continue with the returned `next_offset`; offsets count estimated tokens.
A token budget limits a response, rather than guaranteeing a complete section.

For JSONL, put extraction options under `options`:

```jsonl
{"id":"section","action":"fetch","v":1,"seq":1,"url":"https://example.com","options":{"selector":"article","max_tokens":2000,"strip_nav":true,"show_selectors_first":false}}
```

Use MCP/JSONL for CSS selector extraction. The CLI supports
`browser39 fetch URL --output json`, but has no `fetch --selector` option.
For a heading-based terminal view, use `browser39 browse URL -s heading --print`.

## Supported selectors

Selectors use CSS against the parsed page. Prefer stable IDs, field names,
`data-testid`, and ARIA attributes to generated classes or long positional paths.

| Need | Selector |
| --- | --- |
| ID or class | `#login-form`, `.price` |
| Form field | `input[name="user"]` |
| Stable test attribute | `[data-testid="checkout"]` |
| Role | `[role="button"]` |
| Attribute prefix or substring | `a[href^="https://"]`, `a[href*="login"]` |
| Descendant or direct child | `form input`, `ul > li` |
| Position | `tr:nth-of-type(3)` |
| Either tag | `h1, h2, h3` |

XPath, `xpath:...`, `text=...`, and jQuery `:contains()` are unsupported.
For link text, use `browser39_click text="Learn more"`; this is substring link
matching, not a text selector. For other text queries, use a DOM script.
Attribute values are case-sensitive; `.foo` matches a class without requiring
an exact `[class="foo bar"]` attribute value.

## DOM inspection and page state

Load a page before querying its DOM:

```text
browser39_dom_query selector="h1" attr="textContent"
browser39_dom_query script="document.querySelector('.price')?.textContent"
browser39_dom_query script="Array.from(document.querySelectorAll('button')).find(b => b.textContent.includes('Submit'))?.textContent"
```

Use `selector`/`attr` for direct extraction and `script` for calculations or
traversal. The sandbox supplies DOM traversal/mutation, events, localStorage,
cookies, console capture, and timers. It does not provide a rendered Chrome page,
run a site's SPA scripts, or expose JavaScript `fetch()`.

Selectors operate on browser39's parsed HTML. Do not assume content from delayed
page-owned JavaScript will appear after waiting. Supplied DOM mutations update
the current session HTML and affect later CSS/script queries. They do not rebuild
cached Markdown/links or preserve changed HTML across restarts. Each script gets
a fresh sandbox; JavaScript globals/listeners do not carry across executions.

Script `element.click()`/`form.submit()` can return `pending_navigation`; current
transport handlers do not execute that navigation. Use the dedicated click/submit
tools. For HTTP requests, use a browser39 fetch operation. If a task needs a full
browser runtime or screenshots, use a tool that provides those capabilities.

Links and indices belong to the current page. Read `browser39_links`, then
follow the returned index or link text with `browser39_click`. Use back/forward
and history within the same session for related work.

## Forms

Use the actual field and form selectors from the page:

```text
browser39_fill fields=[{"selector":"input[name='q']","value":"rust async traits"}]
browser39_submit selector="form"
```

Fill does not itself submit the form. Submit builds the request from the form,
including its method and encoding. Use auth profiles or secret handles for
credentials and mark sensitive fields where supported by the tool schema.
Check the result after submission; a successful tool call alone does not prove
the intended application state. Keep submissions within the requested task.

## Search and blocked pages

Use `browser39_search` or `browser39 search 'query' --output json` for the
configured engine. Inspect `browser39_config_show section="search"` before
changing it. The upstream default is DuckDuckGo; this skill's optional template
selects Brave. Preserve an engine that works for the current task.

A CAPTCHA/challenge page, access-denied response, or missing expected results
can indicate a block. A mention of "robot" in otherwise valid results is not
sufficient evidence. When blocked, move to another engine rather than sending
the same request repeatedly.

This local fallback order is a preference, not a claim about engine availability:

| Engine | URL template |
| --- | --- |
| Brave | `https://search.brave.com/search?q={}` |
| Mojeek | `https://www.mojeek.com/search?q={}` |
| Bing | `https://www.bing.com/search?q={}` |
| SearXNG | `https://searx.be/search?q={}&format=html` |
| Startpage | `https://www.startpage.com/search?q={}` |
| Ecosia | `https://www.ecosia.org/search?q={}` |
| Google | `https://www.google.com/search?q={}` |
| DuckDuckGo | `https://html.duckduckgo.com/html/?q={}` |

Track engines tried for the current query and use each at most once. Stop when
results answer the request or the candidates are exhausted; report access
limitations when no source is available. Do not present a block page as evidence.

MCP changes use `browser39_config_set key="search.engine" value="URL_TEMPLATE"`.
Read the custom-config-path caveat in [Configuration](configuration.md) first.
For JSONL, there is no `search` action: URL-encode the query and fetch the engine
URL with `show_selectors_first: false`. Engine-specific wrappers must also adapt
the result parser. Upstream language examples hard-code DuckDuckGo.

If headers are needed for the task, scope them to the relevant domains:

```text
browser39_config_header_set domains=["search.brave.com"] values={"Accept-Language":"en-US,en;q=0.9"}
```

Changing headers does not guarantee access. Select result URLs that contribute
evidence and fetch their relevant sections; do not open every result by default.

## Sources

Reviewed 2026-11-18 against browser39 2.0.0 and upstream commit
`a0182503031a1bee83c99af8ff531cdabc670bb5`:

- [README: content preselection, navigation, DOM and forms](https://github.com/alejandroqh/browser39/blob/main/README.md)
- [Canonical selector syntax and limitations](https://github.com/alejandroqh/browser39/blob/main/docs/selectors.md)
- [JSONL options and JavaScript limitations](https://github.com/alejandroqh/browser39/blob/main/docs/jsonl-protocol.md)
- [MCP tool parameters](https://github.com/alejandroqh/browser39/blob/main/docs/mcp.skill.md)
- [DOM query and script state handling](https://github.com/alejandroqh/browser39/blob/a0182503031a1bee83c99af8ff531cdabc670bb5/src/service/service.rs)
