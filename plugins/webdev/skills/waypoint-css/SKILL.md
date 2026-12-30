---
name: waypoint-css
description: >-
  Build or restyle docs, tutorials, landing pages, and other web pages with the bundled Waypoint CSS framework. Use when the user names waypoint or waypoint.css, or when the target project already uses waypoint styles, --wp-* tokens, or data-wp-* hooks.
---

# Waypoint CSS

Waypoint provides a documentation shell, responsive layout and components, light and dark themes, self-hosted fonts, and optional vanilla JavaScript. The skill bundles the framework in `assets/waypoint/` and ready-to-copy pages in `assets/templates/`. Resolve skill files relative to this `SKILL.md`.

## Use Waypoint in a project

1. Reuse any existing Waypoint installation and asset-loading conventions. For a new installation, use the directory containing `SKILL.md` as `skill_dir` and the project's static asset root as `site_root`. The installer copies the framework, fonts, normalize.css, and their licenses into `waypoint/` without fetching anything.

   ```sh
   sh "$skill_dir/scripts/install.sh" "$site_root"
   ```

2. For a new page, copy the closest [template](assets/templates/). Use `blank.html` for a standalone page, `landing.html` for a landing page with a sidebar, or `docs-page.html` for a documentation article with a table of contents. Use `components.html` as a markup reference. Replace sample content and navigation with the project's own.
3. The template asset URLs assume the page is served beside `waypoint/`. Adjust the URLs for nested routes or a different static asset root. Keep `waypoint/dist/` and `waypoint/fonts/` side by side so the font URLs resolve.

```html
<link rel="stylesheet" href="waypoint/dist/waypoint-fonts.css">
<link rel="stylesheet" href="waypoint/dist/waypoint.bundle.min.css">
<script src="waypoint/dist/waypoint.min.js"></script>
```

The CSS bundle includes normalize.css. Use `waypoint.min.css` when the project already supplies a reset. When using Waypoint's JavaScript, load it in `<head>` without `defer` or `async` so it applies the reader's saved theme before first paint. Omit `waypoint-fonts.css` if the project uses system fonts.

## Compose pages

- Use `.container`, `.section`, `.stack`, and `.grid` for layout. Use `.prose` for articles and `.table-wrap` around wide tables. See the [component reference](references/components.md) for markup and modifiers.
- For the documentation shell, start from the article template. Keep `.sidebar-backdrop` immediately after `.sidebar`, and point the menu button's `aria-controls` at the sidebar ID. Use the [JavaScript reference](references/javascript.md) for theme, drawer, search, table of contents, and copy hooks.
- For custom branding, load a site stylesheet after Waypoint and override `--wp-*` tokens for both themes. See the [theming reference](references/theming.md) for token values and examples.
- Keep prose readable with `.measure` and use `.eyebrow` for labels that add context. In the default theme, `<em>` gives an accent word its italic display style. Pick callout variants by meaning (`.ok` for summaries, `.warn` for cautions, `.info` for supplementary notes).

Check that the installed CSS, JavaScript, and font paths resolve from the finished page. Check the layout at phone width and in both themes. Keep the skip link pointed at `<main id="main">`, label icon-only buttons, and exercise the page's controls with the keyboard.
