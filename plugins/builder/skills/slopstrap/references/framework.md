# Slopstrap v4.2.0 integration

Copy `assets/slopstrap.css` and, for runtime effects, `assets/slopstrap.js` from the skill into the project's source or public assets. Use its usual CSS import or `<link>` and adjust the paths below to match. The runtime is a classic browser script that exposes `window.Slopstrap` and initializes when the DOM is ready. Load it on the client, after the markup exists. The CSS uses Inter, Instrument Serif Italic, and JetBrains Mono with local fallbacks. Load the web fonts through the project's font pipeline when available.

## Full-page example

```html
<!doctype html>
<html lang="en" data-slop-level="3">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Launch planner</title>
  <link rel="stylesheet" href="./slopstrap.css">
  <script defer src="./slopstrap.js"></script>
</head>
<body class="slop-body slop-grid-bg">
  <div class="slop-orb-layer" aria-hidden="true">
    <div class="slop-orb slop-orb-purple"></div>
    <div class="slop-orb slop-orb-cyan"></div>
  </div>
  <main class="slop-content-layer slop-container slop-section slop-center">
    <h1 class="slop-h1">
      <span class="slop-text-gradient">Plan your next</span>
      <span class="slop-underline"><em class="slop-serif-emphasis slop-text-gradient-hot">launch</em></span>
    </h1>
    <a class="slop-btn slop-btn-primary" href="#checklist">
      <span class="slop-dot slop-dot-green" aria-hidden="true"></span>
      View checklist
    </a>
    <section class="slop-section-sm" id="checklist">
      <h2 class="slop-h2">Launch checklist</h2>
      <div class="slop-grid-3">
        <article class="slop-card slop-card-beam slop-border-l-purple">Set a launch date</article>
        <article class="slop-card slop-border-l-cyan">Assign owners</article>
        <article class="slop-card slop-border-l-pink">Schedule the review</article>
      </div>
    </section>
  </main>
</body>
</html>
```

For one region, put `slop-scope slop-grid-bg` and `data-slop-level="3"` on that region's wrapper. The CSS intensity tokens inherit within the wrapper. Pass an integer from 1 to 4 to `Slopstrap.setLevel(level)` to change the document-wide setting. Level 4 adds a cursor sparkle trail when set on `<html>` with the runtime loaded.

Use `slop-bento` with children such as `slop-bento-4` and `slop-bento-8` for an asymmetric grid. Add `slop-card-nested` to an inner card, `slop-icon-box` to an icon, or `slop-btn-rainbow` with `slop-btn` for an animated CTA. Keep focus indicators and text legible over the effects.

## Runtime options

| Hook | Behavior |
| --- | --- |
| `data-slop-count="42"` | Animates a displayed metric as it enters the viewport. Keep the final value in the element's text for the static version. |
| `data-slop-copy="#snippet"` | Copies the selected element's text from a button. |
| `data-slop-marquee` | Fills a demo container with a scrolling logo wall. |
| `data-slop-testimonials="3"` | Fills a demo container with three fictional reviews. |
| `data-slop-prose="saas" data-slop-paragraphs="1"` | Generates sample SaaS copy. Other presets are `ai`, `fintech`, `robotics`, `devices`, and `defense`. |

Give the runtime ownership of empty widget containers it fills. Call `Slopstrap.init()` after client-rendered widgets mount if they appear after automatic initialization.

For a static parody preview, `Slopstrap.slopify('#preview', { includeTestimonials: false, includeMarquee: false })` applies styles and injects a mock eyebrow and status row. Omit the options only if the preview calls for the bundled synthetic proof. `Slopstrap.unslopify('#preview')` restores the saved HTML, so it recreates descendant elements and discards their event listeners and live state. `data-slop-auto` runs the converter on the entire body.

## Upstream sources

- [Slopstrap component showcase](https://slopstrap.mikelacher.com/)
- [Slopstrap for Agents](https://slopstrap.mikelacher.com/agents/)
- [Hacker News discussion](https://news.ycombinator.com/item?id=50576012)
