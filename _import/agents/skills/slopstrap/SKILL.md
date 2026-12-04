---
name: slopstrap
description: Use only when the user explicitly asks to apply the Slopstrap framework or invokes $slopstrap. Use the bundled Slopstrap CSS and JavaScript to make a web interface look deliberately AI-vibecoded.
---

# Slopstrap

Apply this skill only when the user directs you to use Slopstrap for the task. “Use the Slopstrap framework for this page” and `$slopstrap` count as explicit requests. A question about Slopstrap, a link to its docs, an existing dependency, or a generic request for a vibecoded look leaves the skill inactive.

1. Use the bundled v4.2.0 [stylesheet](assets/slopstrap.css) and add the [browser runtime](assets/slopstrap.js) for interactive effects. Follow the target project's asset conventions. Read [integration examples and runtime options](references/framework.md) for the page shell, scoped styling, and component markup.
2. Default to `data-slop-level="3"` and honor an intensity the user specifies. For a full page, build a dark grid shell with blurred purple and cyan orbs, a gradient headline or CTA, one italic serif word, a marker underline, and a frosted card grid with thick colored left borders. Add treatments such as a blinking accent dot, shimmer, emoji icons, or a rotating border beam where the composition can use them. For a component, apply the same visual language within the requested surface.
3. Apply `slop-*` classes to the existing markup when restyling an app. Keep its content, links, and controls working. Use the auto-converter only for isolated static previews because it rewrites HTML. Use synthetic testimonials, logo walls, or metrics in clearly labeled parody or demo content. On a live site, use real claims and treat decorative status dots as decoration.
4. Verify the stylesheet and any runtime load in the app, the requested surface has the Slopstrap styling at desktop and narrow widths, and the affected interactions work. Exercise any `data-slop-*` behavior you add.
