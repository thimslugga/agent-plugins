# Design tokens and theming

## Design tokens

Use tokens when you build a custom component that must match Cloudscape (colors, spacing, typography, borders, shadows, motion). Tokens resolve to CSS custom properties, so they follow dark mode,
compact density and themes automatically.

```bash
npm install @cloudscape-design/design-tokens
```

The package ships the Visual Refresh tokens as JS (`index.js` + `index.d.ts`), SCSS (`index.scss`) and JSON (`index-visual-refresh.json`, plus a JSON schema).

JavaScript / CSS-in-JS:

```tsx
import * as awsui from '@cloudscape-design/design-tokens';

const style = {
  color: awsui.colorTextBodyDefault,
  background: awsui.colorBackgroundContainerContent,
  padding: awsui.spaceScaledM,
  borderRadius: awsui.borderRadiusContainer,
  fontFamily: awsui.fontFamilyBase,
};
```

SCSS:

```scss
@use '@cloudscape-design/design-tokens/index' as awsui;  // resolves index.scss

.custom-panel {
  color: awsui.$color-text-body-default;
  background: awsui.$color-background-container-content;
  padding: awsui.$space-scaled-m;
  border-radius: awsui.$border-radius-container;
}
```

Each token value is a `var(--name-hash, fallback)` string, for example
`fontFamilyBase = "var(--font-family-base-c9u5cr, 'Open Sans', 'Helvetica Neue', Roboto, Arial, sans-serif)"`.
Do not copy the hashed custom property names into your CSS. They change between releases. Import the token.

Token names and values: <https://cloudscape.design/foundation/visual-foundation/design-tokens/>

## Theming

Theming changes the values of **themeable** tokens for the whole app or a sub-tree. You can theme:

- typography: `fontFamilyBase`, `fontFamilyHeading`, `fontFamilyDisplay`, `fontFamilyMonospace` (provide the font assets yourself),
- border radius: `borderRadiusButton`, `borderRadiusContainer`, and others,
- colors, globally or per visual context (`top-navigation`, `header`, `flashbar`, `alert`), with separate `light` and `dark` values.

Limits: you cannot create new tokens, change non-themeable tokens, or theme a single component instance. A value set explicitly for a visual context is not overridden by a global change; set the
context too.

### Runtime theming

```ts
import { applyTheme, Theme } from '@cloudscape-design/components/theming';

const theme: Theme = {
  tokens: {
    fontFamilyBase: "'Inter', 'Helvetica Neue', Arial, sans-serif",
    borderRadiusButton: '4px',
    colorBackgroundButtonPrimaryDefault: { light: '#0f62fe', dark: '#78a9ff' },
  },
  contexts: {
    'top-navigation': {
      tokens: { colorBackgroundContainerContent: '#161616' },
    },
  },
};

const { reset } = applyTheme({ theme });   // optional: selector (scope to a sub-tree), baseThemeId
// later: reset();
```

`applyTheme` injects an inline `<style>` element. Alternatively, `generateThemeStylesheet({ theme })` returns a CSS string you can adopt yourself:

```ts
import { generateThemeStylesheet } from '@cloudscape-design/components/theming';

const sheet = new CSSStyleSheet();
sheet.replaceSync(generateThemeStylesheet({ theme }));
document.adoptedStyleSheets.push(sheet);
```

Costs of runtime theming:

- It bundles a large default theme definition and generating styles is CPU-heavy, which can block the main thread.
- With SSR/SSG, the theme applies only after hydration, so users see the unthemed app first.
- `applyTheme` needs inline styles. A CSP must allow `style-src 'self' 'unsafe-inline'`.

Use runtime theming only when themes are chosen dynamically on the client (for example per customer).

### Build-time theming

Build-time theming generates a themed copy of the components and tokens during your build, from `@cloudscape-design/components-themeable`. It is faster at runtime and works with SSR/SSG. The theming
API (`Theme`, tokens, contexts) is the same. Follow the build-time steps on the theming page: <https://cloudscape.design/foundation/visual-foundation/theming/>

## Do not

- Override Cloudscape class names (`.awsui_*`) or inner DOM structure. They are not public API.
- Use `!important` to restyle components.
- Confuse `applyTheme` from `@cloudscape-design/components/theming` (token theming) with the deprecated `applyTheme` from `@cloudscape-design/global-styles` (visual theme class, now `setThemeClass`).
