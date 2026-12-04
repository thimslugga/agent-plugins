---
name: cloudscape-design
description: Build React UIs with the Cloudscape Design System (AWS's open-source design system, @cloudscape-design/* npm packages). Covers what Cloudscape is, installation and setup, global styles, fonts, dark mode and density, components and their API conventions, icons, collection hooks for tables, theming, design tokens, testing utilities, bundler setup (Webpack, Vite, Next.js) and reference links. Use when a project imports @cloudscape-design, the user mentions Cloudscape or an AWS-console-style UI, or asks for AppLayout, Table, Cards, PropertyFilter, Wizard, Flashbar or similar Cloudscape components.
---

# Cloudscape Design System

Cloudscape is an open-source design system from AWS for building web applications. AWS created it in 2016 and uses it across the AWS console. It has guidelines, design resources and a set of **React**
components. It is licensed under Apache 2.0.

- Website and docs: <https://cloudscape.design>
- Components source: <https://github.com/cloudscape-design/components>
- npm org: <https://www.npmjs.com/org/cloudscape-design>

Cloudscape supports **React only** (16.8+ for core components, 18.2+ for board, chat and code-view packages).
It supports the latest 3 major versions of desktop Chrome, Firefox and Edge, and the latest 3 minor versions of Safari for macOS. It does not support mobile browsers or Internet Explorer.

## Quick start

```bash
npm install @cloudscape-design/global-styles @cloudscape-design/components
```

```tsx
// main.tsx: import global styles ONCE, at the app entry point
import '@cloudscape-design/global-styles/index.css';
import { createRoot } from 'react-dom/client';
import App from './App';

createRoot(document.getElementById('root')!).render(<App />);
```

```tsx
// App.tsx
import Button from '@cloudscape-design/components/button';

export default function App() {
  return <Button variant="primary">Hello Cloudscape</Button>;
}
```

## Rules to follow

1. **Import global styles once.** `@cloudscape-design/global-styles/index.css` is required for components to render correctly, and must be imported once per app. It includes normalize.css and the Open
   Sans `@font-face` rules.
2. **Use per-component imports.** `import Table from '@cloudscape-design/components/table'` gives smaller bundles than `import { Table } from '@cloudscape-design/components'`.
3. **Do not style component internals.** Inner HTML and class names are not public API and change without notice. Customize with props, design tokens and theming only. Do not pass `className` or `id`
   (both deprecated); use `data-*` attributes (for example `data-testid`).
4. **Use Cloudscape layout primitives** (`SpaceBetween`, `Box`, `ColumnLayout`, `Grid`, `Container`, `Header`, `ContentLayout`, `AppLayout`) instead of custom CSS for spacing and typography.
5. **Events are `on` + PascalCase name** and the payload is in `event.detail`: `onChange={({ detail }) => setValue(detail.value)}`. Components are controlled: you hold the state.
6. **Use `@cloudscape-design/collection-hooks`** (`useCollection`) for client-side filtering, sorting, pagination and selection on `Table` and `Cards`.
7. **Do not run CSS loaders (PostCSS, Sass, style transforms) over Cloudscape CSS.** Exclude `node_modules/@cloudscape-design/` from the general CSS rule.
8. **Next.js:** add `@cloudscape-design/components` and `@cloudscape-design/component-toolkit` to `transpilePackages`.
9. **Check the docs page for a component's exact props** before writing non-trivial code: `https://cloudscape.design/components/<component-name>/`. Components ship near-daily patch releases that add
   properties.

## Reference files

Read the file that matches the task:

| File                                                                           | Read it for                                                                                        |
| ------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------- |
| [references/installation.md](references/installation.md)                       | All npm packages, install commands, Webpack, Vite, Next.js, SSR, Jest setup                        |
| [references/global-styles-and-fonts.md](references/global-styles-and-fonts.md) | Global CSS, Open Sans fonts, dark mode, compact density, motion, visual themes, typography         |
| [references/components.md](references/components.md)                           | Component catalog by category, API conventions (props, slots, events, refs)                        |
| [references/icons.md](references/icons.md)                                     | `Icon` props, full list of built-in icon names, custom SVG icons, `IconProvider`                   |
| [references/usage-patterns.md](references/usage-patterns.md)                   | Full page with AppLayout, Table + useCollection, forms and validation, modals, notifications, i18n |
| [references/theming-and-tokens.md](references/theming-and-tokens.md)           | Design tokens (JS/SCSS), runtime and build-time theming                                            |
| [references/testing.md](references/testing.md)                                 | Test utilities (`createWrapper`), DOM vs selector wrappers                                         |
| [references/links.md](references/links.md)                                     | Official documentation, repositories and npm packages                                              |

## Workflow

1. Check `package.json` for existing `@cloudscape-design/*` packages and versions. Keep all Cloudscape packages on current versions together.
2. Make sure global styles are imported once at the entry point.
3. Build pages from the outside in: `AppLayout` → `ContentLayout` + `Header` → `Container`s → content.
4. For collections, use `Table` or `Cards` with `useCollection`, `TextFilter` or `PropertyFilter`, `Pagination` and `CollectionPreferences`.
5. Wrap form controls in `FormField` and the set of fields in `Form`.
6. Give every interactive component an accessible name (`ariaLabel`, `label`, or a visible text slot) and fill all `i18nStrings` / `ariaLabels` props, or wrap the app in `I18nProvider`.
