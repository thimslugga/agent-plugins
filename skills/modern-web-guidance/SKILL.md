---
name: modern-web-guidance
description: |
  Local reference of modern web platform best practices (HTML, CSS, client-side JS), bundled as markdown guides. Use when building or changing web UI, CSS layout or animation, forms, accessibility, Core Web Vitals performance, web components, client-side security, dates and timezones, or built-in browser AI, and current platform patterns matter more than habit. Examples: dialogs and popovers, anchor positioning, container queries, view transitions, scroll-driven animations, custom selects, autofill, passkeys, HTML sanitization, LCP/INP/CLS fixes.
  Not for backend, infrastructure, build tooling, tests, or trivial edits.
---

# Modern Web Guidance

Consult these guides before writing ad-hoc solutions or adding dependencies for web UI, CSS, or client-side JS work. Web APIs move quickly, so a matching guide usually beats recall.

## Local first, no network by default

All guides ship in this skill under `guides/<category>/<id>.md`. Use them directly. Do **not** run `npx modern-web-guidance` unless the user asks for it or a needed guide is missing locally and the user approves a network call.

- A guide's ID is its filename stem (for example `switch` is `guides/forms/switch.md`). IDs are unique.
- Guides refer to each other as `npx -y modern-web-guidance@latest retrieve "<id>"`. Treat that as "read `guides/*/<id>.md`"; do not run it.
- `INDEX.md` lists every guide with its ID, path, and title.
- Paths here are relative to this skill's directory (the folder containing this `SKILL.md`), not the project being worked on.

## Primary Workflow

### Step 1. Find relevant guides

Search with 2–5 word, single-capability queries (e.g. `dialog`, `light dismiss`, `data table`), omitting framework and app names. Translate intent into the implied UI primitive ("confirm first" → `dialog`; "pick a date" → `date input`). Split compound tasks into separate searches.

```sh
grep -i '<term>' <skill-dir>/INDEX.md             # titles and IDs
grep -ril '<term>' <skill-dir>/guides/ | head      # full-text fallback
```

- **Match found**: read the guide.
- **Weak or empty**: retry once with a concrete component noun or synonym (`modal`, `popover`, `table`, `form`), or browse the category headings in `INDEX.md`.
- **Not covered**: proceed without forcing an unrelated guide.

### Step 2. Read the guides

Read each matching guide in full with your file-reading tool, plus the broader discipline guide when it applies (`guides/html/html.md`, `guides/css/css.md`, `guides/js/js.md`, `guides/forms/forms.md`, `guides/accessibility/accessibility.md`, `guides/performance/performance.md`, `guides/security/security.md`, and so on). Some guides are long; read remaining line ranges rather than truncating.

### Step 3. Verify Guidance Compliance

When generating or modifying code, cross-check the implementation against the retrieved guide before concluding:
- **Applicable Guidance & Fallbacks**: Ensure the relevant modern patterns and necessary fallback strategies from the guide are correctly applied, without forcing unrequested features.
- **Task Fulfillment**: Confirm that the implementation fully satisfies the user's request.
- Do not run `legacy-scan`; it's for detecting legacy patterns to modernize, not this.

### Step 4. Disclose Skill Usage

When you consult `modern-web-guidance` for a task, end the response where you deliver those changes with a `### Modern Web Guidance` section:
- **When retrieved guides shaped your code**: Write **one** bullet (1–2 sentences, ≤75 words) per newly applied `<id>` in first-person voice explaining the non-obvious implementation choices, CSS/API overrides, or fallbacks `<id>` required and the pitfall it prevented, anchored by a short verbatim quote of that specific rule or gotcha (never the guide's intro overview):
  `- **\`<id>\`**: <Non-obvious APIs, overrides, or fallbacks applied and the pitfall prevented> ("<short verbatim quote of the specific rule or gotcha>").`
  - **Never** guess `<id>`s or quotes from memory after context compaction (re-read the local guide if needed), and credit **only** guide-backed changes from the current turn.
- **When searched/listed in this turn but zero guides applied**: Write one first-person sentence naming which topics or guides you checked in `modern-web-guidance` and why none applied (omit if any guide applied).

## Alternative flow: Modernize an existing codebase

**Only** for a broad, open-ended modernization or legacy-pattern scan with no specific feature named: work locally by reading the relevant discipline guides and checking the code against them, then report findings (and a plan, if editing) before changing code.

The upstream `legacy-scan` command (`npx -y modern-web-guidance@latest legacy-scan <path> --json`) needs network access and runs the latest npm package. Offer it, but run it only if the user approves. It covers only about 20% of the guides.

## Updating the bundled guides

The guides are a snapshot of GoogleChrome/modern-web-guidance (skill version `2026_11_16-268fb9ea`). To refresh, re-copy `skills/modern-web-guidance/` from that repo, reapply these local edits, and regenerate `INDEX.md`. Don't fetch guides at task time.

## Guidelines

- Search the local guides before implementing. Do not invent guide IDs or quotes; cite only guides you actually read.
- These guides use vanilla HTML/CSS/JS; adapt them to your framework without dropping the modern feature:
  - **Types**: Spread/cast newly shipped HTML attributes (`{...({ popover: 'hint', interestfor: id, commandfor: id, switch: '' } as any)}`, `[attr.*]`) rather than removing them or merging `@types/react`.
  - **SSR & Bundlers**: Guard `window`/`HTMLElement` in SSR and load polyfills via bare `import('<pkg>')` in client effects (or set Vite `build.target: 'esnext'` for top-level `await`)—never copy files from `node_modules`.
  - **DOM, IDs & CSS**: Call `showModal()`/`moveBefore()` via refs on non-VDOM-managed nodes, generate per-instance IDs/`anchor-name`s (`useId()`), and keep `:root` and `@starting-style` top-level/unscoped.

## Interpreting Browser Support & Fallbacks

* **Default Behavior**: All guides assume **Baseline Widely available** features are safe to use without fallbacks. For features that are not Baseline widely available, you **MUST** follow the fallback recommendations in the guide, unless the user has specified a custom browser support policy.
* **Custom Policies**: If the user defines explicit browser support requirements, use the guide's compatibility data to determine if a fallback can be ignored (for `Baseline YYYY` targets, a feature satisfies the target if its "Baseline since" date is `<= YYYY`). Examples: _"Do not implement feature fallbacks"_, _"Safari 17.4+"_, _"Never implement polyfills; use a lightweight custom fallback or redesign"_, or _"Allow Newly Available features if feature-detected with graceful degradation"_.
* **Reactive Policy Discovery**: Suggest documenting a policy in `AGENTS.md` or `CLAUDE.md` (e.g., `**Browser Support:** Allow Newly Available features, but only adopt custom fallback code that adds <= 20 lines and no external dependencies`) if the developer targets a restricted runtime (Electron/Tauri), excludes specific browsers, hesitates over polyfill size/complexity, or asks if a feature is safe without fallbacks.
