# Userscript Development

Create userscripts for browser automation, page modification, and web enhancement with AI agents.

## What's Included

### Skills (1)

- **userscript** - Userscript development guide with API reference for Tampermonkey, Violentmonkey and Greasemonkey. Claude picks it up from the request itself ("write a userscript…"), and also whenever it works on a `*.user.js` or `*.user.ts` file. You can invoke it directly with `/userscript`.

## Installation

```bash
/plugin install userscript@agent-plugins
```

## Coverage

- **Userscript headers** - @match, @grant, @require, @resource
- **GM APIs** - Storage, XHR, styling, notifications, with the managers each one runs in
- **DOM manipulation** - Page modification patterns
- **Cross-origin requests** - GM.xmlHttpRequest usage
- **Value storage** - GM.setValue/GM.getValue persistence
- **UI injection** - Adding custom interfaces to pages

## Usage Examples

```bash
# Page enhancement
"Write a userscript to add dark mode to a website"

# Automation
"Create a script that auto-fills forms on a specific site"

# Data extraction
"Build a userscript to scrape and export data from a web page"
```

## Reference Materials

The skill includes 19 reference files covering:

- All Tampermonkey APIs and their usage
- Greasemonkey and Violentmonkey compatibility
- Security best practices
- Cross-browser considerations, including the Chrome/Edge "Allow User Scripts" permission that Manifest V3 requires before any script runs

The references are Tampermonkey-first. `SKILL.md` marks which APIs are Tampermonkey-only and gives the fallback for the other managers.
