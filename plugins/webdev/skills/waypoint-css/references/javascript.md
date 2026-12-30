# waypoint.js

Vanilla JavaScript, no dependencies, about ~3.7 KB gzipped. It starts itself on
`DOMContentLoaded`. Without it the CSS still works.

## Markup hooks

| Markup | What it does |
| --- | --- |
| `<button data-wp-theme-toggle>` | Switches light and dark. Saves the choice in `localStorage` under `wp-theme` and sets `aria-pressed` |
| `<button data-wp-sidebar-open>` | Opens the `.sidebar` drawer on small screens and sets `aria-expanded` |
| `<button data-wp-sidebar-close>` | Closes the drawer. Escape, the backdrop, and a `.nav-link` click also close it |
| `<nav data-wp-nav-auto>` | Sets `aria-current="page"` on the `.nav-link` whose path matches the URL, and opens its `<details>` group |
| `<button data-wp-search>` | Opens the search dialog. `Ctrl K`, `Cmd K`, and `/` also open it |
| `<button data-wp-search="/search.json">` | Same, with the index fetched from that URL on first open |
| `<aside data-wp-toc="#article">` | Builds "On this page" links from `h2` and `h3` inside the selector (default `.prose`). Adds missing heading ids. Hides itself when there are fewer than two headings |
| `data-wp-toc-title="In this chapter"` | Changes the rail's label |
| `.toc-link[href^="#"]` | Gets `aria-current="true"` for the section being read |
| `.progress-bar` | Gets `--wp-progress` from 0 to 1 as the page scrolls |
| `<pre>` | Gets a Copy button inside a `.code-block` wrapper. `data-wp-no-copy` opts out |
| `<html data-wp-manual>` | Stops auto-start. Call `Waypoint.init()` yourself |

The theme button shows the right icon through CSS:

```html
<button class="btn icon" data-wp-theme-toggle aria-label="Switch theme">
  <span class="when-dark">☼</span><span class="when-light">☾</span>
</button>
```

## Search index

With no setup, search indexes the `.nav-link` items in `.sidebar`, using each
link's text as the title and its group's `<summary>` as the group.

For descriptions and pages that are not in the sidebar, supply an index:

```json
[
  { "title": "Reading a tide table", "url": "/start/tide-table/", "group": "Start here", "text": "Times and heights of low tide" },
  { "title": "Zones", "url": "/concepts/zones/", "group": "Concepts" }
]
```

`title` and `url` are required; `group` and `text` are optional. Every word in
the query must match somewhere in title, group, or text. Title matches rank
first. Up to eight results are shown.

Provide it by URL (`data-wp-search="/search.json"`) or in code
(`Waypoint.search.setIndex(items)`). If the fetch fails, search falls back to
the sidebar links.

## Script API

```js
Waypoint.version;                  // '0.3.0'
Waypoint.init();                   // only needed with data-wp-manual

Waypoint.theme.get();              // { theme: 'dark', pref: 'auto' }
Waypoint.theme.set('dark');        // 'light' | 'dark' | 'auto' ('auto' forgets the saved choice)
Waypoint.theme.toggle();

Waypoint.sidebar.open();
Waypoint.sidebar.close();

Waypoint.search.open();
Waypoint.search.close();
Waypoint.search.setIndex([{ title: 'Zones', url: '/zones/' }]);

Waypoint.util.slugify('Reading a Tide Table');   // 'reading-a-tide-table'
```

Event:

```js
document.addEventListener('wp:theme', (e) => {
  // e.detail = { theme: 'light' | 'dark', pref: 'light' | 'dark' | 'auto' }
});
```

## Notes

- Load the script in `<head>` without `defer` or `async`, so the saved theme is
  applied before the first paint.
- The Copy button needs a secure context (https or localhost). On `file://`
  pages it selects the code and shows "Press Ctrl+C" instead.
- Content added after start-up (for example by a client-side router) is not
  wired automatically. Build the page markup before the script starts, or use
  `data-wp-manual` and call `Waypoint.init()` once when the markup is ready.
  `init()` runs only once per page load.
- The file also loads in Node.js, where it exports the same object without
  touching the DOM.
