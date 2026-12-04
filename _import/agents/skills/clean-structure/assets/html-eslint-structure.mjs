// Separation-of-concerns gates for HTML via html-eslint (https://html-eslint.org).
// ESLint 9 flat config. Install: npm i -D eslint @html-eslint/eslint-plugin @html-eslint/parser
//
//   import htmlStructure from "./html-eslint-structure.mjs";
//   export default [ ...otherConfigs, ...htmlStructure ];
//
// HTML has three concerns: structure (markup), presentation (CSS), behaviour
// (JS). These rules fail when presentation or behaviour leaks into markup, and
// when nesting depth shows the markup itself has lost its structure.
// Only structure rules are enabled. The plugin's recommended preset adds
// indentation and newline rules that belong to the formatter, not here.
// For ESLint 10, replace the `@html-eslint/` prefix with `html/`, register the
// plugin as `plugins: { html }`, and set `language: "html/html"` instead of
// `languageOptions.parser`.

import html from "@html-eslint/eslint-plugin";
import htmlParser from "@html-eslint/parser";

const structureRules = {
  // Presentation leaking into structure.
  "@html-eslint/no-inline-styles": "error",
  "@html-eslint/no-restricted-tags": [
    "warn",
    {
      tagPatterns: ["^style$"],
      message: "Styles belong in a stylesheet. Keep <style> only for critical CSS in <head>, with a comment saying so.",
    },
  ],

  // Behaviour leaking into structure.
  "@html-eslint/no-restricted-attrs": [
    "error",
    {
      tagPatterns: [".*"],
      attrPatterns: ["^on[a-z]+$"],
      message: "Inline event handlers put behaviour in markup. Attach listeners from a script module instead.",
    },
  ],
  "@html-eslint/no-restricted-attr-values": [
    "error",
    {
      attrPatterns: ["^href$", "^src$", "^action$"],
      attrValuePatterns: ["^\\s*javascript:"],
      message: "javascript: URLs put behaviour in markup.",
    },
  ],

  // Structure that has lost its own structure.
  "@html-eslint/max-element-depth": ["error", { max: 12 }],
  "@html-eslint/no-nested-interactive": "error",
  "@html-eslint/require-li-container": "error",
  "@html-eslint/no-duplicate-id": "error",
  "@html-eslint/no-duplicate-class": "error",
  "@html-eslint/no-obsolete-tags": "error",
  "@html-eslint/no-obsolete-attrs": "error",
  "@html-eslint/no-script-style-type": "error",
  "@html-eslint/no-whitespace-only-children": "warn",
};

export default [
  {
    files: ["**/*.html"],
    plugins: { "@html-eslint": html },
    languageOptions: { parser: htmlParser },
    rules: structureRules,
  },
  // Same rules inside html`` template literals (Lit, htm, plain tagged templates).
  {
    files: ["**/*.{js,mjs,ts,mts,jsx,tsx}"],
    plugins: { "@html-eslint": html },
    rules: {
      "@html-eslint/no-inline-styles": "error",
      "@html-eslint/no-restricted-attrs": structureRules["@html-eslint/no-restricted-attrs"],
      "@html-eslint/max-element-depth": ["error", { max: 12 }],
      "@html-eslint/no-duplicate-id": "error",
    },
  },
];
