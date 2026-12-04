// Structure gates for ESLint flat config. Core rules only; no plugin needed.
//
//   import structure from "./eslint-structure.mjs";
//   export default [ ...otherConfigs, structure ];
//
// Oxlint supports the same rule names under its top-level `rules` key.

export default {
  files: ["**/*.{js,mjs,cjs,ts,mts,cts,jsx,tsx}"],
  ignores: ["**/*.test.*", "**/*.spec.*", "**/__tests__/**"],
  rules: {
    // One function, one rung. Branching is where rungs mix.
    complexity: ["error", { max: 8 }],
    "max-depth": ["error", { max: 3 }],
    "max-nested-callbacks": ["error", { max: 3 }],

    // Size. A function past 40 lines was due for outline-first.
    "max-lines-per-function": [
      "error",
      { max: 40, skipBlankLines: true, skipComments: true, IIFEs: true },
    ],
    "max-statements": ["error", { max: 25 }],

    // A file past 400 lines usually has two responsibilities.
    "max-lines": ["warn", { max: 400, skipBlankLines: true, skipComments: true }],

    // More than 4 parameters is usually two responsibilities or a missing
    // options object.
    "max-params": ["error", { max: 4 }],

    // A class with many fields and methods partitioning into disjoint groups.
    "max-classes-per-file": ["warn", 1],
  },
};
