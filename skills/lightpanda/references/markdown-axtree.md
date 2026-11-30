# Markdown and accessibility tree

Lightpanda turns a page into Markdown or an accessibility tree itself, after the page's JavaScript has run. No HTML-to-Markdown converter is needed.

Local addition, based on the guide [Markdown and AXTree](https://lightpanda.io/docs/guides/markdown-axtree). Checked against Lightpanda 1.0.6 on 2026-11-28. Where the guide and this file differ, this file shows what 1.0.6 printed.

## Contents

- [Choose a pathway](#choose-a-pathway)
- [CLI: fetch --dump](#cli-fetch---dump)
- [Semantic tree formats](#semantic-tree-formats)
- [CDP: Markdown of the live page](#cdp-markdown-of-the-live-page)
- [CDP: semantic tree and node IDs](#cdp-semantic-tree-and-node-ids)
- [CDP: standard accessibility tree](#cdp-standard-accessibility-tree)
- [Two different schemas](#two-different-schemas)

## Choose a pathway

| Need                                        | Use                                           | Why                                                 |
| ------------------------------------------- | --------------------------------------------- | --------------------------------------------------- |
| Content of a URL as it loads                | `lightpanda fetch --dump markdown URL`        | One command, no server. Loads the URL from scratch. |
| Content after clicks, form fills or waits   | `LP.dump` over CDP                            | Converts the live DOM at the moment you call it.    |
| Page structure with node IDs you can act on | `semantic_tree_text`, or `LP.getSemanticTree` | Compact; skips layout containers.                   |
| Chrome-compatible accessibility tree        | `Accessibility.getFullAXTree` over CDP        | Standard CDP; existing Chrome tooling can read it.  |
| An agent calling tools                      | MCP `markdown` and `tree` tools               | See the MCP section of `SKILL.md`.                  |

When agent-browser is the tool in use, `agent-browser snapshot -i` gives the same kind of tree with `@eN` refs. Use these Lightpanda calls when you script Lightpanda directly.

## CLI: fetch --dump

```bash
lightpanda fetch --dump markdown https://example.com
lightpanda fetch --dump markdown --strip-mode clutter https://example.com # main content only
lightpanda fetch --dump markdown --with-frames https://example.com        # include iframe content
lightpanda fetch --dump semantic_tree_text https://example.com
lightpanda fetch --dump semantic_tree https://example.com # JSON
```

`--strip-mode` values combine with commas (`js,css`). The full flag list is under "CLI Fetch" in `SKILL.md`.

## Semantic tree formats

`semantic_tree_text` prints one node per line: the node's ID, `[i]` when the node is interactive, the role, and the accessible name in quotes. Indentation shows nesting.

```text
1 RootWebArea 'Example Domain'
 2 paragraph
  3 'This domain is for use in documentation examples without needing permission. ...'
 14 [i] link 'Learn more'
```

The guide shows an older layout (`[9] link: Learn more`). Version 1.0.6 prints the layout above.

`semantic_tree` is the same tree as nested JSON. Each node has these fields:

| Field              | Meaning                                                                                         |
| ------------------ | ----------------------------------------------------------------------------------------------- |
| `nodeId`           | Node ID, as a string                                                                            |
| `backendDOMNodeId` | DOM node ID, as an integer. `LP.dump` and the `LP.*Node` commands accept it as `backendNodeId`. |
| `nodeName`         | Element name (`h1`, `a`, `text`; `root` for the document)                                       |
| `nodeType`         | 1 element, 3 text, 9 document                                                                   |
| `role`             | ARIA role, as a string                                                                          |
| `name`             | Accessible name, as a string                                                                    |
| `nodeValue`        | Text of a text node                                                                             |
| `isInteractive`    | `true` for links, buttons, inputs and similar                                                   |
| `xpath`            | XPath to the node                                                                               |
| `attributes`       | HTML attributes, as an object                                                                   |
| `children`         | Child nodes                                                                                     |

## CDP: Markdown of the live page

Start the server with `lightpanda serve --host 127.0.0.1 --port 9222`, which goes through the telemetry-off wrapper. Open a CDP session on the page, act on the page, then call `LP.dump`.

```javascript
// puppeteer-core
const client = await page.createCDPSession();
// playwright-core
const client = await page.context().newCDPSession(page);

const { format, content } = await client.send("LP.dump", {
  format: "markdown", // required: markdown, html, png or pdf
  strip: { clutter: true }, // optional: skip headers, footers and sidebars
});
console.log(content);
```

To convert one element only, pass `selector` or `backendNodeId`. All `LP.dump` parameters are under "Custom LP CDP Domain" in `SKILL.md`.

## CDP: semantic tree and node IDs

```javascript
const { semanticTree } = await client.send("LP.getSemanticTree", {
  format: "text", // omit for a JSON object with the fields above
  interactiveOnly: true, // only links, buttons, inputs and similar
});
// 1 RootWebArea 'Example Domain'
//  2 [i] link 'Learn more'
```

The number that starts each line is the node's `backendNodeId`. Pass it to `LP.dump`, `LP.clickNode` or `LP.fillNode` to act on that node:

```javascript
const { content } = await client.send("LP.dump", {
  format: "markdown",
  backendNodeId: 2,
});
// [Learn more](https://iana.org/help/example-domains)
```

Node IDs are only valid for the page they came from. Get the tree again after the page changes.

## CDP: standard accessibility tree

`Accessibility.getFullAXTree` returns a flat array of nodes in Chrome's format. Each node lists its parent and child IDs.

```javascript
const { nodes } = await client.send("Accessibility.getFullAXTree", {});
```

A link node from `https://example.com`:

```json
{
  "nodeId": "10",
  "backendDOMNodeId": 10,
  "role": {
    "type": "role",
    "value": "link"
  },
  "ignored": false,
  "name": {
    "type": "computedString",
    "value": "Learn more",
    "sources": [
      {
        "type": "contents"
      }
    ]
  },
  "properties": [
    {
      "name": "url",
      "value": {
        "type": "string",
        "value": "https://iana.org/help/example-domains"
      }
    },
    {
      "name": "focusable",
      "value": {
        "type": "booleanOrUndefined",
        "value": true
      }
    }
  ],
  "parentId": "3",
  "childIds": [
    "17"
  ]
}
```

This tree keeps layout containers (role `none`), so it is larger than the semantic tree: 17 nodes for example.com.

## Two different schemas

Do not parse the two JSON trees with the same code.

|            | CLI `semantic_tree` and `LP.getSemanticTree` | CDP `Accessibility.getFullAXTree`               |
| ---------- | -------------------------------------------- | ----------------------------------------------- |
| Shape      | Nested, `children` arrays                    | Flat array, `parentId` and `childIds`           |
| `role`     | String: `"link"`                             | Object: `{ "type": "role", "value": "link" }`   |
| `name`     | String                                       | Object with `value` and `sources`               |
| Extra data | `xpath`, `attributes`, `isInteractive`       | `properties` (url, focusable, level), `ignored` |
