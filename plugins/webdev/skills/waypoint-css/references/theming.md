# Theming Waypoint

Every colour, font, and radius is a CSS custom property with the `--wp-`
prefix. Re-brand by overriding tokens in a stylesheet loaded after Waypoint.
Do not edit `waypoint.css`.

## Light and dark

With CSS alone, the root element controls theme selection.

| Markup | Result |
| --- | --- |
| `<html>` | Follows the operating system |
| `<html data-theme="light">` | Always light |
| `<html data-theme="dark">` | Always dark |

With JavaScript enabled, Waypoint sets `data-theme` from the saved preference or
the operating system. Use `Waypoint.theme.set()` for a programmatic preference.

## Tokens

| Token | Light | Dark | Used for |
| --- | --- | --- | --- |
| `--wp-bg` | `#f5efe2` | `#14111f` | Page background |
| `--wp-bg-deep` | `#ede4d0` | `#0f0d18` | Deeper background areas |
| `--wp-raised` | `#fdf9ee` | `#1d1830` | Cards, inputs, dialogs |
| `--wp-ink` | `#2c2318` | `#eae2d3` | Main text and headings |
| `--wp-soft` | `#6e5f4b` | `#a89c89` | Secondary text |
| `--wp-faint` | `#76684f` | `#978c7c` | Labels and captions |
| `--wp-line` | `#3c2d1829` | `#eae2d324` | Borders and dividers |
| `--wp-accent` | `#5d34c9` | `#b8a0f6` | Links, primary button, eyebrows |
| `--wp-accent-soft` | `#5d34c917` | `#b8a0f61f` | Hover and selected backgrounds |
| `--wp-on-accent` | `#fdf9ee` | `#181226` | Text on the accent colour |
| `--wp-ok`, `--wp-ok-bg` | `#2e6b40` | `#8ecf9f` | Summary callout, ok badge |
| `--wp-warn`, `--wp-warn-bg` | `#8f4e06` | `#e3a35c` | Warning callout and badge |
| `--wp-info`, `--wp-info-bg` | `#0e5e74` | `#7cc4dc` | Optional-reading callout and badge |
| `--wp-code-bg`, `--wp-code-ink` | `#2c2318`, `#f0e9da` | `#0f0d18`, `#e6decd` | Code blocks |
| `--wp-grain` | `0.5` | `0.35` | Opacity of the paper grain (0 turns it off) |

Shape, type, and size tokens (same in both themes):

| Token | Default |
| --- | --- |
| `--wp-font-display` | Fraunces, then Georgia |
| `--wp-font-body` | Atkinson Hyperlegible, then the system sans-serif |
| `--wp-font-mono` | JetBrains Mono, then the system monospace |
| `--wp-radius-sm`, `--wp-radius`, `--wp-radius-lg`, `--wp-radius-xl` | 0.25, 0.5, 0.75, 1rem |
| `--wp-sidebar` | 17.5rem |
| `--wp-measure` | 42rem |

## Re-brand example

Change the accent in both themes. Always set `--wp-on-accent` with it, and keep
the soft variant in step so hover states still match.

```css
/* site.css, loaded after waypoint */
:root {
  --wp-accent: #0e5e74;
  --wp-accent-soft: #0e5e7417;
  --wp-on-accent: #ffffff;
}
[data-theme="dark"] {
  --wp-accent: #7cc4dc;
  --wp-accent-soft: #7cc4dc1f;
  --wp-on-accent: #0f0d18;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --wp-accent: #7cc4dc;
    --wp-accent-soft: #7cc4dc1f;
    --wp-on-accent: #0f0d18;
  }
}
```

The media query block covers pages that load without the script. With the
script loaded, the `[data-theme="dark"]` block is enough.

## Rules for new colours

- Check contrast in both themes. Body text needs at least 4.5:1 against
  `--wp-bg` and `--wp-raised`; the accent is used for small text, so it needs
  4.5:1 too.
- A light-mode accent should be dark and saturated; a dark-mode accent should
  be light and soft. One hex value rarely works in both.
- Keep the warm paper and cool indigo pairing unless the user asks to change
  the backgrounds. It is the most recognisable part of the look.

## Fonts

To change a font, add your own `@font-face` rules and set the matching
`--wp-font-*` token. The accent word in headings uses Fraunces's `WONK` axis;
with another display font it falls back to that font's normal italic.

To use system fonts only, leave out `waypoint-fonts.css`.
