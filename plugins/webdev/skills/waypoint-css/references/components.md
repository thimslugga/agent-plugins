# Waypoint components

Markup for every component. Copy the snippet, then change the text.

Contents: Shell · Typography · Buttons · Cards and grid · Callouts · Code ·
Tables · Forms · Badges and keys · Steps · Table of contents rail · Pager ·
Footer · Dialog · Helpers

## Shell

| Class | Purpose |
| --- | --- |
| `.shell` | Flex wrapper for sidebar and main column |
| `.sidebar` | 17.5rem column. Sticky on wide screens, a drawer below 64rem |
| `.sidebar-head`, `.sidebar-body`, `.sidebar-foot` | Brand area, scrolling link list, small footer note |
| `.sidebar-backdrop` | Dim layer for the open drawer. Must directly follow `.sidebar` |
| `.shell-main` | The column that holds `.topbar` and `<main>` |
| `.topbar` | Sticky, blurred bar. `.topbar-end` pushes its children to the right |
| `.brand` | Serif site name. An `<i>` inside takes the accent colour |
| `.container` | Centred column, 68rem wide. `.narrow` for a text-width page |
| `.section` | Vertical padding. Adjacent sections get a divider line |
| `.section-head` | Heading plus one line of context above a grid |

Sidebar navigation:

```html
<nav class="sidebar-body" data-wp-nav-auto>
  <a class="nav-link" href="index.html">Home</a>
  <details class="nav-group" open>
    <summary>Concepts <span class="count">(3)</span></summary>
    <a class="nav-link" href="zones.html">Zones</a>
    <a class="nav-link" href="anemones.html" aria-current="page">Anemones</a>
  </details>
</nav>
```

`data-wp-nav-auto` sets `aria-current="page"` for you. Set it by hand only when
the script is not loaded.

## Typography

```html
<p class="eyebrow">Mono uppercase label</p>
<h1>Display heading with an <em>accent</em> word.</h1>
<h2>Section heading</h2>
<h3>Sub heading</h3>
<p class="lead measure"><strong>Opening sentence.</strong> Supporting sentence.</p>
<p class="flow">idea <b>→</b> plan <b>→</b> result</p>
<p>Tones: <span class="soft">soft</span>, <span class="faint">faint</span>, <span class="accent">accent</span>.</p>
```

- `.display` gives any element the `h1` style.
- `.measure-tight` limits a heading to about 17 characters per line.
- `.prose` styles long-form content: spacing between blocks, underlined accent
  links, list markers, and `blockquote` as a serif italic pull quote.

## Buttons

```html
<div class="btn-row">
  <a class="btn primary" href="#">Primary →</a>
  <a class="btn" href="#">Secondary</a>
  <button class="btn ghost">Ghost</button>
  <button class="btn sm">Small</button>
  <button class="btn icon" aria-label="Favourite">★</button>
</div>
<a class="link" href="#">Bold accent text link →</a>
<button class="search-trigger" data-wp-search>Search <kbd>Ctrl K</kbd></button>
```

Use one `.btn.primary` per view. `.btn` works on `<a>` and `<button>`.

## Cards and grid

```html
<div class="grid">                      <!-- columns of at least 15rem -->
  <a class="card" href="#">             <!-- link cards lift on hover -->
    <p class="card-title">Title <span class="badge ok">Easy</span></p>
    <p class="card-text">One sentence.</p>
  </a>
  <div class="card flat">…</div>        <!-- border only -->
</div>
<div class="grid wide">…</div>          <!-- columns of at least 20rem -->
<div class="grid tight">…</div>         <!-- columns of at least 11rem, for stats -->
<div class="split">left · right</div>   <!-- two columns from 56rem up -->
```

Stat tile: `<div class="card"><p class="eyebrow faint">Species</p><p class="card-title">87</p></div>`

Set `--wp-col` on a `.grid` for a custom minimum column width.

## Callouts

```html
<div class="callout">     <p class="callout-title">Note</p><p>…</p></div>
<div class="callout ok">  <p class="callout-title">Summary</p><p>…</p></div>
<div class="callout warn"><p class="callout-title">Watch out</p><p>…</p></div>
<div class="callout info"><p class="callout-title">Skip if</p><p>…</p></div>
```

## Code

```html
<p>Inline <code>code</code> and a key: <kbd>Esc</kbd></p>
<pre><code><span class="c"># comments use .c</span>
tide --next low</code></pre>
<pre data-wp-no-copy><code>no copy button on this one</code></pre>
```

Code blocks are dark in both themes. There is no syntax highlighter; `.c` dims
comments.

## Tables

```html
<div class="table-wrap">
  <table>
    <thead><tr><th>Zone</th><th class="num">Species</th></tr></thead>
    <tbody><tr><td>Low</td><td class="num">87</td></tr></tbody>
  </table>
</div>
```

## Forms

```html
<form class="stack measure">
  <div>
    <label for="name">Trip name</label>
    <input class="input" id="name" placeholder="Saturday at the point">
    <p class="hint">Shown at the top of your notes.</p>
  </div>
  <div><label for="zone">Zone</label><select class="select" id="zone"><option>Low</option></select></div>
  <div><label for="notes">Notes</label><textarea class="textarea" id="notes"></textarea></div>
  <label class="check"><input type="checkbox"> Remind me</label>
  <div class="btn-row"><button class="btn primary">Save</button><button class="btn ghost" type="reset">Clear</button></div>
</form>
```

## Badges and keys

```html
<span class="badge">New</span> <span class="badge ok">Safe</span>
<span class="badge warn">Slippery</span> <span class="badge info">Optional</span>
```

## Steps

A numbered list with mono counters, used for learning paths:

```html
<div class="card">
  <p class="eyebrow">Path 1 · First visit</p>
  <ol class="steps">
    <li><a href="a.html">Reading a tide table</a></li>
    <li><a href="b.html">What to bring</a></li>
  </ol>
</div>
```

## Table of contents rail

```html
<div class="section with-rail">
  <article>
    <div class="prose" id="article">…h2 and h3 headings…</div>
  </article>
  <aside class="rail" data-wp-toc="#article"></aside>
</div>
```

The script fills the rail and highlights the current section. The rail shows
from 80rem up. To write it by hand, use `<a class="toc-link" href="#id">` and
`<a class="toc-link sub" href="#id">`.

Reading progress: `<div class="progress-bar" aria-hidden="true"></div>` as the
first element in `<body>`.

## Pager

```html
<nav class="pager" aria-label="Chapter navigation">
  <a class="card" href="prev.html"><p class="eyebrow faint">← Previous</p><p class="card-title">Home</p></a>
  <a class="card next" href="next.html"><p class="eyebrow faint">Next →</p><p class="card-title">Zones</p></a>
</nav>
```

## Footer

```html
<footer class="footer">
  <div class="footer-cols">
    <div><p class="eyebrow faint">Learn</p><ul><li><a href="#">Start here</a></li></ul></div>
    <div><p class="eyebrow faint">Site</p><ul><li><a href="#">About</a></li></ul></div>
  </div>
  <p>Last reviewed 2026-11-11.</p>
</footer>
```

`.link-row` is a wrapping row of quiet links for a "quick links" strip.

## Dialog

```html
<dialog class="modal" id="confirm">
  <div class="stack">
    <h3>Title</h3>
    <p class="soft">Body text.</p>
    <form method="dialog" class="btn-row"><button class="btn primary">Close</button></form>
  </div>
</dialog>
```

Open it with `document.getElementById('confirm').showModal()`.

## Helpers

| Class | Effect |
| --- | --- |
| `.stack`, `.stack.sm`, `.stack.lg` | Vertical gap between children (1rem, 0.5rem, 1.75rem) |
| `.cluster` | Inline items that wrap, with a small gap |
| `.only-mobile`, `.only-desktop` | Show below or from 64rem |
| `.when-light`, `.when-dark` | Show in one theme only (used inside the theme button) |
| `.measure`, `.measure-tight` | Cap width at 42rem or 17ch |
| `.mono`, `.serif`, `.center` | Font family and alignment |
| `.mt-0` to `.mt-4` | Top margin: 0, 0.5, 1, 1.5, 2.5rem |
| `.reveal`, `.d1` `.d2` `.d3` | Fade-and-rise on load, with staggered delays. Hero only |
| `.sr-only`, `.hidden`, `.no-print` | Accessibility and print helpers |
| `body.no-grain` | Turns the paper grain off |
