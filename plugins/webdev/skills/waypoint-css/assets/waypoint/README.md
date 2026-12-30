# Waypoint

A small CSS framework for calm, readable documentation sites, with a matching
vanilla JavaScript file and self-hosted fonts. No build step and no dependencies.

- Warm parchment in light mode, deep indigo in dark mode, one violet accent.
- Serif display headings (Fraunces), a high-legibility body face (Atkinson
  Hyperlegible), and mono uppercase labels (JetBrains Mono).
- A docs shell: sticky top bar, collapsible sidebar, "on this page" rail.
- Components: buttons, cards, callouts, code blocks, tables, forms, badges, steps.

| File | Raw | Gzip |
| --- | ---: | ---: |
| `dist/waypoint.min.css` | 19.8 KB | 5.2 KB |
| `dist/waypoint.bundle.min.css` (normalize.css + Waypoint) | 21.6 KB | 5.8 KB |
| `dist/waypoint.min.js` | 9.2 KB | 3.7 KB |
| `fonts/` (8 woff2 files, Latin) | 426 KB | n/a |

## Framework files

```text
waypoint/
├── dist/
│   ├── waypoint.css          framework, readable source
│   ├── waypoint.min.css      framework, minified
│   ├── waypoint.bundle.min.css   normalize.css + framework, minified
│   ├── waypoint.js           behaviour, readable source
│   ├── waypoint.min.js       behaviour, minified
│   └── waypoint-fonts.css    @font-face rules for the bundled fonts
├── fonts/                    woff2 files and their OFL licence texts
├── vendor/normalize/         normalize.css v8.0.1 and its MIT licence
├── LICENSE                   MIT (framework code)
└── README.md
```

## Quick start

Copy `dist/` and `fonts/` into your site and keep them side by side, because
`waypoint-fonts.css` loads the fonts from `../fonts/`. The bundle below already
contains normalize.css, so you do not need `vendor/` on the server.

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <link rel="stylesheet" href="/waypoint/dist/waypoint-fonts.css">
  <!-- normalize.css v8.0.1 + Waypoint in one file -->
  <link rel="stylesheet" href="/waypoint/dist/waypoint.bundle.min.css">
  <!-- In <head> and without defer, so the saved theme applies before first paint -->
  <script src="/waypoint/dist/waypoint.min.js"></script>
</head>
<body>
  <main class="container section stack">
    <p class="eyebrow">A free field guide</p>
    <h1>Learn it, <em>calmly</em>.</h1>
    <p class="lead measure">One sentence that says what this page is for.</p>
    <div class="btn-row">
      <a class="btn primary" href="/start">Start from zero →</a>
      <a class="btn" href="/reference">Reference</a>
    </div>
  </main>
</body>
</html>
```

## normalize.css

Waypoint ships with [normalize.css](https://necolas.github.io/normalize.css/)
v8.0.1 so that browsers start from the same defaults. The file in
`vendor/normalize/` is an unmodified copy from
[necolas/normalize.css](https://github.com/necolas/normalize.css) on GitHub
(commit `fc091cc`), with its MIT licence beside it.

Use it in one of two ways:

```html
<!-- A: one request, normalize.css and Waypoint together -->
<link rel="stylesheet" href="dist/waypoint.bundle.min.css">

<!-- B: separate files, normalize.css first -->
<link rel="stylesheet" href="vendor/normalize/normalize.css">
<link rel="stylesheet" href="dist/waypoint.min.css">
```

The order matters: Waypoint must load after normalize.css, because it overrides
some of the same properties (heading sizes, `pre`, form controls). Waypoint also
works without normalize.css if your site already has a reset.

## Theming

The stylesheet supports light and dark modes on its own.

| Markup | Result |
| --- | --- |
| `<html>` | Follows the operating system |
| `<html data-theme="light">` | Always light |
| `<html data-theme="dark">` | Always dark |

With JavaScript enabled, Waypoint sets `data-theme` from the saved preference or
the operating system. Use `Waypoint.theme.set('light')` or
`Waypoint.theme.set('dark')` to set and save a preference through the script.

Every colour, font, and radius is a custom property with the `--wp-` prefix.
Override them after the stylesheet to re-brand:

```css
:root {
  --wp-accent: #0e5e74;      /* links, primary buttons, eyebrows */
  --wp-on-accent: #ffffff;   /* text on the accent colour */
  --wp-radius-xl: 0.5rem;    /* cards and dialogs */
  --wp-grain: 0;             /* turn the paper grain off */
  --wp-sidebar: 16rem;       /* sidebar width */
}
[data-theme="dark"] { --wp-accent: #7cc4dc; --wp-on-accent: #0f0d18; }
```

Main tokens: `--wp-bg`, `--wp-bg-deep`, `--wp-raised`, `--wp-ink`, `--wp-soft`,
`--wp-faint`, `--wp-line`, `--wp-accent`, `--wp-accent-soft`, `--wp-ok`,
`--wp-warn`, `--wp-info`, `--wp-code-bg`, `--wp-code-ink`, `--wp-font-display`,
`--wp-font-body`, `--wp-font-mono`, `--wp-measure`.

## Classes

| Area | Classes |
| --- | --- |
| Shell | `.shell`, `.shell-main`, `.topbar`, `.topbar-end`, `.brand`, `.sidebar`, `.sidebar-head`, `.sidebar-body`, `.sidebar-foot`, `.sidebar-backdrop`, `.footer`, `.footer-cols` |
| Layout | `.container` (`.narrow`), `.section`, `.section-head`, `.grid` (`.wide`, `.tight`), `.split`, `.stack` (`.sm`, `.lg`), `.cluster`, `.with-rail`, `.rail` |
| Type | `h1` to `h4`, `.display`, `.eyebrow`, `.lead`, `.flow`, `.prose`, `.soft`, `.faint`, `.accent` |
| Navigation | `.nav-link`, `details.nav-group`, `.toc-link` (`.sub`), `.link-row`, `.link`, `.pager`, `.skip-link` |
| Buttons | `.btn` (`.primary`, `.ghost`, `.sm`, `.icon`), `.btn-row`, `.search-trigger` |
| Surfaces | `.card` (`.flat`, `.lift`), `.card-title`, `.card-text`, `.callout` (`.ok`, `.warn`, `.info`), `.callout-title`, `dialog.modal` |
| Data | `.table-wrap`, `td.num`, `.badge` (`.ok`, `.warn`, `.info`), `ol.steps`, `pre`, `code`, `kbd` |
| Forms | `.input`, `.select`, `.textarea`, `.hint`, `.check` |
| Helpers | `.only-mobile`, `.only-desktop`, `.when-light`, `.when-dark`, `.measure`, `.mono`, `.serif`, `.center`, `.mt-0` to `.mt-4`, `.sr-only`, `.hidden`, `.no-print`, `.reveal` (`.d1`, `.d2`, `.d3`) |

Two details that give the look its character:

```html
<!-- An italic accent word inside a heading -->
<h1>Learn tide pools, <em>calmly</em>.</h1>

<!-- A mono label above a heading -->
<p class="eyebrow">Start here · 6 minute read</p>
```

## JavaScript

`waypoint.js` is optional. Without it the CSS still works; you lose the theme
toggle, the mobile drawer, search, the generated table of contents, scroll
highlighting, the progress bar, and copy buttons.

Everything is wired through markup:

| Markup | What it does |
| --- | --- |
| `<button data-wp-theme-toggle>` | Switches light and dark, and saves the choice in `localStorage` under `wp-theme` |
| `<button data-wp-sidebar-open>` | Opens the `.sidebar` drawer on small screens. Escape, the backdrop, or a link closes it |
| `<button data-wp-sidebar-close>` | Closes the drawer |
| `<nav data-wp-nav-auto>` | Marks the `.nav-link` for the current URL with `aria-current="page"` and opens its group |
| `<button data-wp-search>` | Opens search. `Ctrl K`, `Cmd K`, and `/` also open it |
| `<button data-wp-search="/search.json">` | Same, with the index loaded from a JSON file |
| `<aside data-wp-toc="#article">` | Fills the element with links to each `h2` and `h3` inside `#article` (default `.prose`) |
| `.toc-link` | Gets `aria-current="true"` for the section being read |
| `<div class="progress-bar">` | Becomes a reading-progress bar |
| `<pre>` | Gets a Copy button. Add `data-wp-no-copy` to skip one |

Search needs no setup: by default it indexes the `.nav-link` items in the
sidebar. For better results, give it your own index:

```json
[
  { "title": "Reading a tide table", "url": "/start/tide-table/", "group": "Start here", "text": "Times and heights of low tide" }
]
```

Script API:

```js
Waypoint.theme.set('dark');        // 'light' | 'dark' | 'auto'
Waypoint.theme.toggle();
Waypoint.theme.get();              // { theme: 'dark', pref: 'auto' }
Waypoint.sidebar.open();
Waypoint.sidebar.close();
Waypoint.search.open();
Waypoint.search.setIndex([{ title: 'Zones', url: '/zones/', group: 'Concepts' }]);

document.addEventListener('wp:theme', (e) => console.log(e.detail.theme));
```

To control start-up yourself, add `data-wp-manual` to `<html>` and call
`Waypoint.init()` when your markup is ready.

## Fonts

The `fonts/` folder holds the Latin subset of three families as woff2. They
were copied unmodified from the
[fontsource/font-files](https://github.com/fontsource/font-files) repository on
GitHub (commit `5a72889`, package version 5.3.0).

| Family | Files | Upstream project | Licence |
| --- | --- | --- | --- |
| Fraunces (variable: weight, optical size, SOFT, WONK) | 2 | github.com/undercasetype/Fraunces | SIL OFL 1.1 |
| Atkinson Hyperlegible (400 and 700, upright and italic) | 4 | Braille Institute of America | SIL OFL 1.1 |
| JetBrains Mono (variable weight, upright and italic) | 2 | github.com/JetBrains/JetBrainsMono | SIL OFL 1.1 |

The licence text for each family is in `fonts/LICENSE-*.txt`. Keep those files
with the fonts when you redistribute them.

Notes:

- The Latin subset has no arrow glyphs such as `→`. Browsers draw those from a
  system font, which is normal.
- For other scripts, take the `latin-ext` or `vietnamese` files from the same
  repository and add matching `@font-face` rules.
- To skip the fonts, leave out `waypoint-fonts.css`. The framework then uses
  Georgia, the system sans-serif, and the system monospace font.

## Browser support

Current Chrome, Edge, Firefox, and Safari. The CSS uses `color-mix()`, `:is()`,
`inset`, and `text-wrap: balance`; the script uses `<dialog>`.

## Licence and credit

- Framework CSS and JavaScript (`dist/`): MIT, see `LICENSE`.
- normalize.css: MIT, © Nicolas Gallagher and Jonathan Neal, see
  `vendor/normalize/LICENSE.md`. The licence banner is kept in the bundle.
- Fonts: SIL Open Font License 1.1, see `fonts/`.
- The visual direction (palette, type pairing, layout) follows the look of
  kirotutorial.com. The CSS and JavaScript here were written from scratch and
  contain no code from that site.
