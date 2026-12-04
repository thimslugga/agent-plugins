# Waypoint CSS agent skill

This directory is the `waypoint-css` skill. Use `$waypoint-css` to build or restyle pages with the bundled framework. The skill includes the CSS, vanilla JavaScript, self-hosted fonts, licenses, four HTML templates, and component references. It can install Waypoint into a project offline. [SKILL.md](SKILL.md)

## Preview the templates

Run these commands from the skill directory:

```sh
preview_dir=$(mktemp -d)
sh scripts/install.sh "$preview_dir"
cp assets/templates/*.html "$preview_dir/"
python3 -m http.server --directory "$preview_dir" 8000
```

Open `http://localhost:8000/landing.html`. [Framework guide](assets/waypoint/README.md)

## Build and test

- `npm test` runs the JavaScript tests with Node.js 20 or later.
- `npm run build` rebuilds the bundled CSS and JavaScript with esbuild via `npx`.
