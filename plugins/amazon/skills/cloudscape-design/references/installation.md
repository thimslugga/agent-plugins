# Installation and setup

## Packages

All packages are published under the `@cloudscape-design` npm scope.

### Packages for applications

| Package                                   | Purpose                                                                                  | React peer             |
| ----------------------------------------- | ---------------------------------------------------------------------------------------- | ---------------------- |
| `@cloudscape-design/components`           | Core React components (also exposes `/test-utils`, `/theming`, `/i18n`, `/contexts/*`)   | `>=16.8.0`             |
| `@cloudscape-design/global-styles`        | Global CSS (normalize.css, Open Sans), dark mode, density and motion helpers             | none                   |
| `@cloudscape-design/collection-hooks`     | `useCollection` hook for filtering, sorting, pagination and selection                    | `>=16.8.0`             |
| `@cloudscape-design/design-tokens`        | Design tokens as JS, SCSS and JSON, for custom components                                | none                   |
| `@cloudscape-design/board-components`     | Configurable dashboards (`Board`, `BoardItem`, `ItemsPalette`)                           | `>=18.2.0`             |
| `@cloudscape-design/chat-components`      | Generative AI chat patterns (`ChatBubble`, `Avatar`, `LoadingBar`, `SupportPromptGroup`) | `>=18.2.0`             |
| `@cloudscape-design/chart-components`     | Highcharts-based charts (`CartesianChart`, `PieChart`). Needs `highcharts` ^12 as a peer | `>=16.0.0`             |
| `@cloudscape-design/code-view`            | Read-only code view with syntax highlighting rules                                       | `>=18.2.0`             |
| `@cloudscape-design/components-themeable` | Themeable build of the components, for build-time theming                                | —                      |
| `@cloudscape-design/jest-preset`          | Jest preset for projects that test Cloudscape components                                 | jest/babel-jest `>=24` |

### Supporting and internal packages

You do not normally install these directly: `component-toolkit` (needed in Next.js `transpilePackages`), `test-utils-core`, `theming-runtime`, `theming-build`, `browser-test-tools`, `build-tools`,
`documenter`.

Package versions change almost daily. Look up the current version with `npm view @cloudscape-design/<name> version`. Patch releases do not contain breaking changes.

## Install

Minimum:

```bash
npm install @cloudscape-design/global-styles @cloudscape-design/components
```

Typical application with tables:

```bash
npm install @cloudscape-design/global-styles @cloudscape-design/components @cloudscape-design/collection-hooks
```

Optional extras:

```bash
npm install @cloudscape-design/design-tokens        # custom components that match Cloudscape
npm install @cloudscape-design/board-components     # dashboards
npm install @cloudscape-design/chat-components      # gen-AI chat UIs
npm install @cloudscape-design/code-view            # code snippets
npm install @cloudscape-design/chart-components highcharts
```

pnpm and yarn work the same way (`pnpm add ...`, `yarn add ...`).

## Entry point setup

```tsx
import '@cloudscape-design/global-styles/index.css'; // once, before other app CSS
import { applyMode, applyDensity, Mode, Density } from '@cloudscape-design/global-styles';

applyMode(Mode.Light);                // optional, default is light
applyDensity(Density.Comfortable);    // optional, default is comfortable
```

## Import patterns

```tsx
// Recommended: one module per component (smaller bundles)
import Button from '@cloudscape-design/components/button';
import Table, { TableProps } from '@cloudscape-design/components/table';

// Works, but pulls more code into the bundle
import { Button, Table } from '@cloudscape-design/components';
```

Every component directory exports its props type as a namespace (`ButtonProps`, `TableProps`, `SelectProps`, ...). Use those types instead of writing your own.

## Vite

Vite works without extra configuration. Create the app and add the packages:

```bash
npm create vite@latest my-app -- --template react-ts
cd my-app
npm install @cloudscape-design/global-styles @cloudscape-design/components @cloudscape-design/collection-hooks
```

Do not add PostCSS plugins that rewrite Cloudscape CSS (for example Tailwind preflight running over it). If you use Tailwind next to Cloudscape, turn off preflight so it does not fight normalize.css.

## Webpack

- Set `mode: 'production'` for production builds.
- Cloudscape CSS is not minified. Add a CSS minimizer (`css-minimizer-webpack-plugin` for Webpack 5) to strip documentation comments.
- Do not run your own loaders on Cloudscape CSS. Exclude it from the general rule, and give it only `MiniCssExtractPlugin.loader` + `css-loader`:

```js
module.exports = {
  module: {
    rules: [
      {
        test: /\.css$/,
        exclude: /node_modules\/@cloudscape-design\//,
        use: [MiniCssExtractPlugin.loader, 'css-loader', 'postcss-loader'],
      },
      {
        test: /\.css$/,
        include: /node_modules\/@cloudscape-design\//,
        use: [MiniCssExtractPlugin.loader, 'css-loader'],
      },
    ],
  },
  plugins: [new MiniCssExtractPlugin({ ignoreOrder: true })], // chunk-order warnings are harmless
};
```

## Next.js

Next.js 13 and later:

```js
// next.config.js
/** @type {import('next').NextConfig} */
const nextConfig = {
  transpilePackages: ['@cloudscape-design/components', '@cloudscape-design/component-toolkit'],
};
module.exports = nextConfig;
```

Older Next.js versions need `next-transpile-modules` instead.

- Import `@cloudscape-design/global-styles/index.css` in the root layout (`app/layout.tsx`) or `pages/_app.tsx`.
- Component modules are marked `'use client'`. You can render them from Server Components, but event handler props need a Client Component (`'use client'` at the top of your file).
- `applyMode`, `applyDensity` and `applyTheme` touch `document`. Call them in a `useEffect` or a client-only module, not during server rendering.
- Runtime theming only applies after hydration. Use build-time theming if the first paint must be themed.

## Jest

Components ship as ES modules with CSS imports. Use the preset so Jest can transform them:

```bash
npm install --save-dev @cloudscape-design/jest-preset babel-jest   # babel-jest at the same version as jest
```

```json
// jest.config.json
{
  "preset": "@cloudscape-design/jest-preset",
  "testEnvironment": "jsdom"
}
```

If you already use another preset, merge them:

```js
// jest.config.js
const mergePresets = require('@cloudscape-design/jest-preset/merge');
const tsPreset = require('ts-jest/jest-preset');
const cloudscapePreset = require('@cloudscape-design/jest-preset');

module.exports = mergePresets(tsPreset, cloudscapePreset, { testEnvironment: 'jsdom' });
```

If both presets set `transformIgnorePatterns`, merge them by hand so `@cloudscape-design` modules stay transformed. Vitest does not need the preset. See [testing.md](testing.md).
