# Global styles, fonts, modes and typography

## The global styles package

`@cloudscape-design/global-styles` provides:

- foundational page CSS (normalize.css as the base reset),
- the **Open Sans** font (self-hosted `.woff2` files with `@font-face` rules),
- dark mode support CSS,
- JavaScript helpers for color mode, density, motion and visual theme.

```bash
npm install @cloudscape-design/global-styles
```

### CSS entry points

| Import | Contents | Use when |
| --- | --- | --- |
| `@cloudscape-design/global-styles/index.css` | normalize.css + Open Sans `@font-face` + dark mode CSS | Default. Use this. |
| `@cloudscape-design/global-styles/index-base.css` | normalize.css + dark mode CSS, **no fonts** | You self-host or replace the font (for example a theme with a custom `fontFamilyBase`) |
| `@cloudscape-design/global-styles/dark-mode-utils.css` | `awsui-util-show-in-dark-mode` and `awsui-util-hide-in-dark-mode` classes | You need to show different content (for example images) in light and dark mode |

Import exactly one of `index.css` or `index-base.css`, and import it **once** in the app. Duplicate imports duplicate the font assets.

## Fonts

- **Base, heading and display font:** Open Sans. Default stack: `'Open Sans', 'Helvetica Neue', Roboto, Arial, sans-serif`.
- **Monospace font** (code, pre): `Monaco, Menlo, Consolas, 'Courier Prime', Courier, 'Courier New', monospace`.
- **Bundled weights:** 300 (light), 400 (regular), 700 (bold), 800 (heavy), each with italic. Latin subset only. Other scripts fall back to the next font in the stack.
- **Loading:** fonts load from the package through the bundler (relative `url('../fonts/...woff2')`). There is no CDN call. Your bundler must handle `.woff2` assets (Vite, Next.js and Webpack 5 asset
  modules do by default).
- **Licence:** Open Sans is Apache 2.0.

To use a different font:

1. Import `index-base.css` instead of `index.css`.
2. Load your font with your own `@font-face` rules.
3. Set the themeable tokens `fontFamilyBase` (and optionally `fontFamilyHeading`, `fontFamilyDisplay`, `fontFamilyMonospace`) with theming. See [theming-and-tokens.md](theming-and-tokens.md).

## Typography scale

| Style           | Size / line height (px) | Weight        | HTML  |
| --------------- | ----------------------- | ------------- | ----- |
| Heading x-large | 24 / 30                 | Bold          | h1    |
| Heading large   | 20 / 24                 | Bold          | h2    |
| Heading medium  | 18 / 22                 | Bold          | h3    |
| Heading small   | 16 / 20                 | Bold          | h4    |
| Heading x-small | 14 / 18                 | Bold          | h5    |
| Body medium     | 14 / 20                 | Normal        | p     |
| Body small      | 12 / 16                 | Normal        | small |
| Code            | 12 / 16                 | Normal        | code  |
| Preformatted    | 14 / 20                 | Normal        | pre   |
| Display large   | 42 / 48                 | Bold or Light | —     |

Guidelines: no font size below 12px, sentence case for all text, monospace only for values such as IDs, code and ARNs.

Use components, not raw HTML, for text:

```tsx
import Box from '@cloudscape-design/components/box';
import TextContent from '@cloudscape-design/components/text-content';

<Box variant="h2">Section title</Box>
<Box variant="p" color="text-body-secondary">Secondary text</Box>
<Box variant="code">i-0abc123</Box>
<Box variant="awsui-key-label">Label</Box>

<TextContent>
  <p>Long-form content with <a href="#">links</a> and lists:</p>
  <ul><li>One</li><li>Two</li></ul>
</TextContent>
```

## Color mode, density and motion

```ts
import {
  applyMode, applyDensity, disableMotion, Mode, Density,
} from '@cloudscape-design/global-styles';

applyMode(Mode.Dark);              // Mode.Light (default) | Mode.Dark | null
applyDensity(Density.Compact);     // Density.Comfortable (default) | Density.Compact | null
disableMotion(true);               // default false
```

- Each function takes an optional second argument `target: Element` (default `document.body`). It adds or removes a class on that element: `awsui-dark-mode`, `awsui-compact-mode`,
  `awsui-motion-disabled`. Apply to a sub-tree to scope the mode.
- Call these in the browser only (in `useEffect` for SSR apps).

### Follow the OS color scheme

```tsx
import { useEffect } from 'react';
import { applyMode, Mode } from '@cloudscape-design/global-styles';

export function useSystemColorMode() {
  useEffect(() => {
    const mq = window.matchMedia('(prefers-color-scheme: dark)');
    const update = () => applyMode(mq.matches ? Mode.Dark : Mode.Light);
    update();
    mq.addEventListener('change', update);
    return () => mq.removeEventListener('change', update);
  }, []);
}
```

Respect reduced motion in the same way: `disableMotion(window.matchMedia('(prefers-reduced-motion: reduce)').matches)`.

### Dark-mode-only content

```tsx
import '@cloudscape-design/global-styles/dark-mode-utils.css';

<img className="awsui-util-hide-in-dark-mode" src="/logo-light.svg" alt="Logo" />
<img className="awsui-util-show-in-dark-mode" src="/logo-dark.svg" alt="Logo" />
```

## Visual themes

The package exports a `Theme` enum and `setThemeClass(theme, target?)`:

- `Theme.Default` (no class),
- `Theme.VisualRefresh` (`awsui-visual-refresh` class),
- `Theme.OneTheme` (`awsui-one-theme` class).

`applyTheme` in global-styles is a **deprecated alias** of `setThemeClass`. It is not the same as `applyTheme` from `@cloudscape-design/components/theming` (token theming). Do not mix them up.

The components package already renders the Visual Refresh look by default. You normally do not call `setThemeClass`.

## Contexts that change colors

Some regions use a different color context automatically, for example `TopNavigation`, the high-contrast `ContentLayout` header (`headerVariant="high-contrast"`), `Flashbar` and `Alert`. Token values
change inside these contexts. You can theme each context separately. See [theming-and-tokens.md](theming-and-tokens.md).
