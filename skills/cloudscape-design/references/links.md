# References

## Official documentation

| Topic                          | URL                                                                                    |
| ------------------------------ | -------------------------------------------------------------------------------------- |
| Website                        | <https://cloudscape.design>                                                            |
| Get started for developers     | <https://cloudscape.design/get-started/for-developers/using-cloudscape-components/>    |
| Global styles                  | <https://cloudscape.design/get-started/for-developers/global-styles/>                  |
| Components (all)               | <https://cloudscape.design/components/>                                                |
| One component                  | `https://cloudscape.design/components/<directory>/` (for example `/components/table/`) |
| Patterns (page layouts, flows) | <https://cloudscape.design/patterns/>                                                  |
| Demos and examples             | <https://cloudscape.design/demos/overview/>                                            |
| Collection hooks               | <https://cloudscape.design/get-started/dev-guides/collection-hooks/>                   |
| Testing                        | <https://cloudscape.design/get-started/testing/introduction/>                          |
| Typography                     | <https://cloudscape.design/foundation/visual-foundation/typography/>                   |
| Iconography                    | <https://cloudscape.design/foundation/visual-foundation/iconography/>                  |
| Design tokens                  | <https://cloudscape.design/foundation/visual-foundation/design-tokens/>                |
| Theming                        | <https://cloudscape.design/foundation/visual-foundation/theming/>                      |
| Visual modes (dark, compact)   | <https://cloudscape.design/foundation/visual-foundation/visual-modes/>                 |

## Source repositories (GitHub, Apache 2.0)

| Repository                                                    | Contents                                                                                           |
| ------------------------------------------------------------- | -------------------------------------------------------------------------------------------------- |
| <https://github.com/cloudscape-design/components>             | Core React components. `docs/GENERAL_GUIDE.md` lists supported frameworks, browsers and versioning |
| <https://github.com/cloudscape-design/global-styles>          | Global CSS, fonts, mode helpers                                                                    |
| <https://github.com/cloudscape-design/collection-hooks>       | `useCollection`                                                                                    |
| <https://github.com/cloudscape-design/board-components>       | Dashboards                                                                                         |
| <https://github.com/cloudscape-design/chat-components>        | Gen-AI chat components                                                                             |
| <https://github.com/cloudscape-design/code-view>              | Code view                                                                                          |
| <https://github.com/cloudscape-design/chart-components>       | Highcharts-based charts                                                                            |
| <https://github.com/cloudscape-design/demos>                  | Demo applications                                                                                  |
| <https://github.com/cloudscape-design/components/discussions> | Questions and discussions                                                                          |

## npm

- Org: <https://www.npmjs.com/org/cloudscape-design>
- Check the latest version: `npm view @cloudscape-design/components version`
- Inspect exports of an installed package: `ls node_modules/@cloudscape-design/components`

## Support facts

- React 16.8+ (core), React 18.2+ (board, chat, code-view). Jest 25+.
- Desktop browsers only: latest 3 major versions of Chrome, Firefox, Edge; latest 3 minor versions of Safari on macOS.
- Patch releases ship almost daily and contain no breaking changes.
- Public API: component props, slots, events and functions; test utilities; design tokens. Class names and inner HTML are not public API.
- Code contributions are accepted for bug fixes only.
