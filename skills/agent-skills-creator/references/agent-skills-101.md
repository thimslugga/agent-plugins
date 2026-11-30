# Agent Skills 101: a practical guide for engineers

2026-02-19 (Updated: 2026-09-06)

91 minute read

> Build once, deploy everywhere. Skills are the universal way to teach AI agents _how_ to do your team’s work.

___

## What problem do skills solve?[#](https://blog.serghei.pl/posts/agent-skills-101/#what-problem-do-skills-solve)

AI agents are increasingly capable, but they lack the context they need to do _your_ work reliably. They do not know your team’s conventions, your internal tools, your deployment process, or your testing strategy. Every time someone types a long prompt explaining how to “run our specific linting pipeline” or “generate a migration for our ORM setup”, that knowledge evaporates when the session ends.

Skills solve this by packaging procedural knowledge - the kind of step-by-step expertise that lives in a senior engineer’s head - into portable, version-controlled files that agents load on demand. Think of a skill as an onboarding guide for a new hire, except the new hire is an AI agent that can read and follow instructions instantly.

Here is the key insight: a skill is not a configuration file. It is not a prompt template. It is a _procedure_ - a set of instructions that tells an agent how to accomplish a specific task the way your team does it.

## The open standard: `SKILL.md`[#](https://blog.serghei.pl/posts/agent-skills-101/#the-open-standard-skill-md)

Agent Skills follow an [open specification](https://agentskills.io/) built around one simple idea: a directory containing a `SKILL.md` file. That single format is read by Claude Code, GitHub Copilot, Cursor, Gemini CLI, OpenAI Codex, Google Antigravity, Windsurf, Roo Code, Cline, Zed, Goose, Warp, Amp, Devin, JetBrains Junie, and many others. You build a skill once, and it runs everywhere your engineers work.

The `SKILL.md` file has two parts:

1.  YAML frontmatter (metadata)
2.  Markdown body (instructions)

Here is the simplest possible skill:

```objectivec
my-skill/
  SKILL.md
```

```yaml
---
name: commit-message-generator
description: >
  Use when generating commit messages or reviewing staged changes.
  Handles conventional commits format, scope detection, and breaking change notation.
---

# Commit Message Generator

## Workflow

1. Run `git diff --cached`. If empty, ask the user to stage changes.
2. Pick a type: `feat`, `fix`, `refactor`, `docs`, `test`, `chore`.
3. Pick a scope from the touched paths. `src/auth/**` -> `auth`.
4. Write the subject line: `<type>(<scope>): <description>`. Imperative mood, no period, <= 72 chars.
5. If the diff touches `src/api/public/**`, append a `BREAKING CHANGE:` footer that names the broken contract.
6. Reference issue numbers in the footer when applicable: `Refs: #123`.

## Examples

| Diff                                          | Message                                          |
| --------------------------------------------- | ------------------------------------------------ |
| New file `src/auth/login.ts`                  | `feat(auth): add login endpoint`                 |
| Removed required field from `src/api/public/` | `feat(api): remove deprecated email field`<br>`BREAKING CHANGE: email is no longer accepted in /users` |
| Fix in `src/db/migrations.ts`                 | `fix(db): handle null timestamps in migrations`  |
```

That is a complete, functional skill. An agent can discover it, understand when to use it, load the full instructions, and follow the procedure. Notice the format: flat numbered steps, imperative form, no decorative blockquotes, no “## Format” section duplicating “## Rules” - dense for the model, not pretty for a screen.

## How skills work: progressive disclosure[#](https://blog.serghei.pl/posts/agent-skills-101/#how-skills-work-progressive-disclosure)

This is the single most important concept to understand about skills, and the one most often misunderstood. Skills _do not_ dump their entire content into the agent’s context window at startup. They use a layered loading model called [Progressive Disclosure](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices#progressive-disclosure-patterns) :

**Level 1 - Metadata (always loaded).** When a session starts, the agent reads only the `name` and `description` from the frontmatter of every available skill. The specification budgets this at “~100 tokens” per skill - cheap enough to have dozens of skills installed without bloating context.

**Level 2 - Instructions (loaded on activation).** When the agent decides a skill is relevant to the current task (based on the description matching the user’s request), it loads the full body of the `SKILL.md` file. The specification recommends keeping this under 5,000 tokens, and says plainly: “Keep your main `SKILL.md` under 500 lines.”

**Level 3 and beyond - Resources (loaded on demand).** If the skill references additional files (scripts, templates, reference documentation), those are only loaded when the agent needs them. A skill directory can include `scripts/`, `references/`, and `assets/` subdirectories, but their contents stay untouched until explicitly accessed. Scripts are a special case worth noting: they run through bash, so only their _output_ enters the context window, never their source.

Call these levels rather than phases. Anthropic’s docs label the third row “Level 3+”, and the original announcement describes “the third level (and beyond) of detail”. The model is three named tiers with an open tail, not a closed three-step pipeline.

This architecture matters because context windows are a finite, expensive resource. Every token spent on irrelevant skill instructions is a token unavailable for understanding the user’s code. Progressive disclosure ensures skills scale: you can install fifty skills and the agent only pays the full cost for the ones it activates. Another problem - attention window pollution - is also mitigated. The agent’s attention is focused on the relevant instructions, not distracted by dozens of other skill bodies.

**The flat “100 tokens per skill” figure is now a simplification.** Two major implementations have replaced it with a proportional budget that degrades under pressure. Claude Code sizes the skill listing at 1% of the model’s context window by default (tunable via `skillListingBudgetFraction`), caps each entry’s combined text at 1,536 characters, and when the listing overflows it “drops descriptions starting with the skills you invoke least, so the skills you use most keep their full text”. Codex applies “at most 2% of the model’s context window, or 8,000 characters when the context window is unknown”, shortens descriptions first, and “may omit some skills from the initial list and show a warning”.

The practical consequence deserves emphasis, because it inverts a common assumption. Installing more skills does not merely cost more tokens; past a threshold it starts _silently deleting the descriptions that make your skills discoverable_. A skill whose description gets truncated still appears by name but loses the keywords the model matches against, so it quietly stops triggering. If a skill that used to activate reliably has gone quiet, suspect listing pressure before you suspect your description.

Here is a more complete directory structure for a skill with supporting files:

```graphql
code-reviewer/
  SKILL.md                    # Required: metadata + instructions
  scripts/
    lint-check.sh             # Loaded only when the skill references it
  references/
    style-guide.md            # Loaded only when needed for deep review
  assets/
    review-template.md        # Template for review comments
```

## The description field: your skill’s discovery trigger[#](https://blog.serghei.pl/posts/agent-skills-101/#the-description-field)

The `description` field in the frontmatter is far more important than it appears. For a skill the agent can invoke autonomously, it is not documentation, not a summary for humans - it is a **trigger**, the mechanism by which the agent decides whether to activate your skill.

That framing has one important exception, covered at the end of this section: skills explicitly marked as user-invoked-only never get auto-loaded, so their descriptions stop being triggers and revert to being human-readable labels. Until you reach that subsection, assume the skill is model-invocable - this is the default on every platform.

This is the number one mistake skill authors make, and understanding why it fails requires understanding the progressive disclosure model from the inside.

When a user asks an agent to “review the PR for the payments service”, the agent scans all available skill descriptions looking for a match. If your description already explains the workflow (“Analyzes git diff, identifies issues, generates review comments in conventional format”), the agent may conclude it already understands what to do and _skip loading the full skill body entirely_. The model is optimizing for token efficiency - if the description told it the procedure, why would it spend tokens reading the detailed instructions?

This is not a bug. It is rational behavior from the model’s perspective. But it means your carefully crafted workflow inside the skill body never gets read.

**A real failure case.** Consider a skill with this description:

```vbnet
description: "Code review between tasks - analyzes diff, checks for issues, generates review"
```

When activated, the agent performed a single cursory review instead of following the skill’s detailed flowchart that included separate passes for logic errors, style violations, security concerns, and test coverage. The description had already told the agent _what to do_, so it skipped the _how_.

The fix was changing the description to a trigger:

```vbnet
description: >
  Use when reviewing code changes, pull requests, or diffs.
  Handles multi-pass review with security, style, and test coverage checks.
```

Now the description tells the agent _when_ to activate (the trigger conditions) and _what capabilities_ are available (so it knows the skill is worth loading), without revealing the procedure itself. The agent must load the full skill body to learn the workflow.

**Principles for writing effective descriptions:**

The description is injected into the agent’s system prompt at session startup, so write it in third person. Phrases like “I can help you” or “You should use this” break the system prompt context. Instead, use declarative forms: “Handles…”, “Use when…”, “Generates…”.

Include the specific keywords users type. Not “Python testing” but “pytest”. Not “Word documents” but “.docx files”. Not “database queries” but “BigQuery SQL” or “PostgreSQL migrations”. The model matches on concrete terms, not abstractions.

Include synonyms and related terms to catch variant phrasings. If your skill handles PDF creation, mention “PDF”, “pdf”, “.pdf files”, “portable document format” - because different engineers phrase the same request differently.

To verify your description works, ask the agent: “When would you use the \[skill-name\] skill?” Compare the response to your intended trigger conditions and adjust until they align.

Keep descriptions under 1,024 characters (the specification limit). Aim for 2-4 sentences. Every extra word costs tokens across every session, even when the skill is never activated. On implementations that truncate the skill listing under budget pressure, front-load the trigger keywords: the tail of a long description is what gets cut.

### Controlling over-triggering with negative triggers[#](https://blog.serghei.pl/posts/agent-skills-101/#controlling-over-triggering-with-negative-triggers)

Pushy descriptions solve under-triggering, but sometimes a description is _too_ effective. Your data analysis skill keeps loading when users ask for basic spreadsheet formatting. Your code review skill activates during regular coding sessions.

The fix is adding negative triggers, explicit statements about what the skill should NOT handle:

```rust
description: >
  Advanced statistical analysis for CSV and Parquet files.
  Use for regression modeling, clustering, hypothesis testing,
  and time-series forecasting. Do NOT use for basic data
  exploration, formatting, or simple aggregation.
```

Negative triggers act as a filter. The agent reads “Do NOT use for basic data exploration” and excludes the skill from those requests. Without this, a broadly worded description pulls the skill into conversations where it adds overhead without value.

### When the description stops being a trigger[#](https://blog.serghei.pl/posts/agent-skills-101/#when-description-stops-being-a-trigger)

The whole “Use when…” discipline only matters when the agent is the one deciding whether to load your skill. If you explicitly remove that decision from the agent, every piece of advice above becomes obsolete for that skill.

Claude Code, VS Code GitHub Copilot, and Cursor all support `disable-model-invocation: true` in the frontmatter. The [Claude Code skills docs](https://code.claude.com/docs/en/skills) describe the effect plainly: “Description not in context, full skill loads when you invoke”. The skill is invokable only by the user typing `/skill-name`. The model never sees the description and never auto-loads the body.

(An earlier version of this article dated Copilot’s support to December 2025. That was wrong. The December 2025 release shipped experimental support for reading Claude skills and mentioned neither field; `disable-model-invocation` and `user-invocable` arrived in the January 2026 release, the same one that took Agent Skills to general availability.)

For these skills, “Use when reviewing code changes…” is dead weight. The description becomes a label that surfaces in skill catalogs, the slash-command picker, and team documentation - it speaks to humans, not to the model. Write it accordingly:

```yaml
---
name: release-checklist
description: Walks the user through the production release checklist for the payments service.
disable-model-invocation: true
---
```

Compare with the model-invocable version, which spends tokens on trigger phrases the model needs to match against:

```yaml
---
name: release-checklist
description: >
  Use when preparing a production release, cutting a release branch,
  or running pre-deploy checks for the payments service.
  Handles changelog generation, version bumps, and staging verification.
---
```

Both descriptions are correct - for different skills. Picking the right one means deciding up front who triggers the skill: the model, the user, or both. Anthropic’s docs make the distinction explicit in the [skill content guide](https://code.claude.com/docs/en/skills) : “Task content gives Claude step-by-step instructions… These are often actions you want to invoke directly with `/skill-name` rather than letting Claude decide when to run them. Add `disable-model-invocation: true` to prevent Claude from triggering it automatically.”

Two cautions before you reach for the field reflexively:

-   **It is not a portable spec field.** `disable-model-invocation` is honored by Claude Code, VS Code Copilot, Cursor, and Zed, but it is not in the [agentskills.io spec](https://agentskills.io/specification) . On a platform that ignores the field, your skill becomes model-invocable again, and a description like “Walks the user through…” will trigger badly. Gemini CLI is the sharpest example: it parses exactly two frontmatter fields, `name` and `description`, and silently discards everything else.
-   **It interacts with other vendor-specific fields.** Codex enforces manual-only invocation through a separate `agents/openai.yaml` with `policy.allow_implicit_invocation: false`, not through SKILL.md frontmatter. The default is `true`, and turning it off still leaves explicit `$skill` invocation working. If you target Codex too, you need to set both. That file is covered in full in [Codex puts vendor configuration in a sidecar file](https://blog.serghei.pl/posts/agent-skills-101/#codex-sidecar-file) .

If the skill is genuinely Claude-Code-only (or Claude Code plus VS Code Copilot), use the field, drop the trigger language, and move on. The portability section below covers when that single-vendor target is the right call.

## Frontmatter: beyond name and description[#](https://blog.serghei.pl/posts/agent-skills-101/#frontmatter-beyond-name-and-description)

The frontmatter supports several optional fields beyond `name` and `description`. Some are part of the [agentskills.io spec](https://agentskills.io/specification) and run anywhere; others are vendor-specific extensions that real platforms have shipped because the spec is too narrow for what authors actually need. Decide your portability target before you decide which fields to use.

### Pick a portability target before you write frontmatter[#](https://blog.serghei.pl/posts/agent-skills-101/#pick-a-portability-target)

There is a recurring error in skill-writing tutorials (this guide included, until this revision): treat cross-platform portability as a virtue and stick to the spec’s small surface area. That is correct advice for one specific situation - skills you intend to publish for arbitrary teams on arbitrary tools - and wrong advice for everything else.

Three honest portability targets, with the tradeoffs each makes:

**Single vendor (e.g., Claude Code only).** Choose this when the skill is for your team, your team uses Claude Code, and there is no realistic plan to migrate. You get the full Claude Code frontmatter table - `disable-model-invocation`, `user-invocable`, `allowed-tools`, `model`, `agent`, `argument-hint`, `hooks` - and you should use whatever genuinely fits the workflow. Anthropic’s own [skill-creator skill](https://github.com/anthropics/skills/blob/main/skills/skill-creator/SKILL.md) ships with only `name` + `description`, but other Anthropic-published skills lean on Claude Code extensions when the workflow demands it. Targeting one vendor is not a failure mode; it is a deliberate scope decision.

**A small set of vendors you control (e.g., Claude Code + VS Code Copilot).** Some fields work on multiple non-spec platforms. `disable-model-invocation` and `user-invocable` work on Claude Code and VS Code GitHub Copilot (per the [VS Code skills docs](https://code.visualstudio.com/docs/agent-customization/agent-skills) ), and Cursor and Zed honor `disable-model-invocation` too. `allowed-tools` works on Claude Code and on Copilot outside the VS Code client, is rejected by VS Code, and is ignored entirely by Gemini CLI. When you target a small set, write frontmatter that satisfies the intersection, and document the assumption in the skill body.

**Spec-level portability (anywhere agentskills.io runs).** Choose this for skills you publish to public registries, share across organizations, or expect to outlive any single tool. Stick to `name`, `description`, `license`, `compatibility`, `metadata`. Anything else is best-effort and will be silently ignored by some platform.

The mistake to avoid is the implicit fourth option - “spec-level portability by default, even though I only use Claude Code”. That choice trades real ergonomics (manual invocation, tool restrictions, model selection) for a portability promise no one is collecting on. Write down which target you picked at the top of the skill body or in the project’s skill catalog, so future maintainers do not bend the skill back toward universalism for no reason.

### Spec fields (work on every spec-conformant platform)[#](https://blog.serghei.pl/posts/agent-skills-101/#spec-fields-work-on-every-spec-conformant-platform)

The specification defines exactly six fields. Not five, not ten: six. Three independent implementations agree on the set, which is a useful thing to know when a platform rejects your frontmatter. The reference validator, Anthropic’s packaging validator, and the spec’s own table all enumerate the same six.

-   **`name`** (required) - 1 to 64 characters, lowercase letters, digits, and hyphens only. Must not start or end with a hyphen, and must not contain consecutive hyphens. Must match the parent directory name. If your directory is `skills/code-reviewer/`, the name must be `code-reviewer`. A mismatch silently prevents the skill from loading on several platforms. Two implementations relax this: Claude Code treats `name` as optional and purely a display label (the command comes from the directory name), and Antigravity defaults it to the folder name. Write it anyway, because the spec requires it and portable skills depend on it.
-   **`description`** (required) - 1 to 1,024 characters. The discovery trigger for model-invocable skills, covered in detail above. For skills set to manual-only invocation, becomes a human-readable catalog label.
-   **`license`** (optional) - Keep it short: either the name of a standard license or a reference to a bundled LICENSE file.
-   **`compatibility`** (optional) - Maximum 500 characters. Only include this if the skill has genuine environment requirements beyond basic agent capabilities, such as “Requires Python 3.14+ and uv”. Most skills do not need this field.
-   **`metadata`** (optional) - A map from string keys to string values, for properties the specification does not define. The spec recommends “making your key names reasonably unique to avoid accidental conflicts”. Note that this is a genuine spec field, not a convention; an earlier version of this article filed it under tooling conventions.
-   **`allowed-tools`** (optional, marked Experimental in the spec) - A **pre-approval list**, not a restriction. See the correction below; this is the field the previous revision of this article described wrongly. The spec text itself warns: “Support for this field may vary between agent implementations.”

### The `allowed-tools` correction[#](https://blog.serghei.pl/posts/agent-skills-101/#the-allowed-tools-correction)

Two errors in earlier versions of this guide are worth stating outright, because both produce skills that silently do the opposite of what the author intended.

**It grants permission, it does not withhold it.** The specification defines `allowed-tools` as a “space-separated string of pre-approved tools the skill may use”. Claude Code’s field reference is unambiguous about the direction: “Tools Claude can use without asking permission during the turn that invokes this skill. The grant clears when you send your next message.” GitHub Copilot documents the same semantic: “the tools Copilot may use without asking for confirmation each time. If a tool is not listed in the `allowed-tools` field, Copilot will prompt you for permission before using it.”

So a read-only review skill declaring `allowed-tools: Read Grep Glob` does not prevent the agent from writing files. It waives the confirmation prompt for three tools and leaves every other tool available, merely prompted. The earlier claim that this “prevents accidental modifications during analysis tasks” was backwards: the field’s only effect is to remove friction, and a careless value removes safety rather than adding it. Copilot’s documentation attaches an explicit warning to exactly this hazard: “Only pre-approve the `shell` or `bash` tools if you have reviewed this skill.”

If you want genuine restriction, you need a vendor field. Claude Code provides `disallowed-tools`, described as “Tools removed from Claude’s available pool while this skill is active”. That is the one that actually takes capability away, and it is not in the open specification.

**The type is a string, not a list.** The spec’s own example is `allowed-tools: Bash(git:*) Bash(jq:*) Read`, and the reference validator types the field as `Optional[str]`. YAML array syntax (`allowed-tools: [Read, Grep, Glob]`), which earlier versions of this article used throughout, is the wrong type.

Support is narrower than previously stated. It is honored on Claude Code and on GitHub Copilot outside the VS Code client. VS Code itself rejects it: the editor’s prompt validator omits the field from the list of attributes valid for skills and surfaces “Attribute ‘{0}’ is not supported by VS Code skills”. Gemini CLI has **no** support at all, rather than the partial support claimed earlier: its frontmatter parser returns only `name` and `description` and discards every other key. Codex expresses tool needs through `dependencies.tools` in `agents/openai.yaml`, which declares an MCP dependency rather than restricting anything.

### Invocation-control fields (Claude Code, VS Code Copilot, Cursor)[#](https://blog.serghei.pl/posts/agent-skills-101/#invocation-control-fields)

These two fields together let you decide who can trigger a skill. They are documented in [Claude Code’s skills reference](https://code.claude.com/docs/en/skills) and [VS Code’s agent skills docs](https://code.visualstudio.com/docs/agent-customization/agent-skills) . They are not in the open spec.

-   **`disable-model-invocation`** (optional, default `false`) - When `true`, the model never auto-loads the skill. The description is dropped from context. Invocation is manual only, via `/skill-name`. Use for procedures the user should consciously decide to start: production deploys, destructive cleanups, end-of-sprint checklists.
-   **`user-invocable`** (optional, default `true`) - When `false`, the user cannot invoke the skill from the slash-command picker. Use for background-knowledge skills the model should pull in autonomously but users have no reason to trigger directly.

The four corners of this matrix:

| `disable-model-invocation` | `user-invocable` | Who invokes | Description visibility |
|--------------------------|----------------|------------------|---------------------------|
| `false` (default) | `true` (default) | Model and user | Loaded into system prompt |
| `true` | `true` (default) | User only | Not loaded |
| `false` (default) | `false` | Model only | Loaded into system prompt |
| `true` | `false` | Nobody (invalid) | - |

Cursor honors `disable-model-invocation` with the same meaning (“the skill is only included when explicitly invoked via `/skill-name`”), and its Cursor CLI documents `user-invocable: false` to “hide it from `/` autocomplete and typed `/skill-name` resolution while keeping it available to the model”. Note a discrepancy worth knowing before you rely on it: `user-invocable` appears in the Cursor CLI changelog but not in the frontmatter table on Cursor’s main skills page.

OpenAI Codex reaches the same outcome through `policy.allow_implicit_invocation: false` in a per-skill `agents/openai.yaml`, rather than through SKILL.md frontmatter. Despite the difference in spelling the effect matches `disable-model-invocation` closely, including dropping the description from the model’s context. If you ship the same skill to Codex and Claude Code, you set both. See [the sidecar section](https://blog.serghei.pl/posts/agent-skills-101/#codex-sidecar-file) for the file’s full contents.

### Other Claude Code extensions (Claude Code only)[#](https://blog.serghei.pl/posts/agent-skills-101/#other-claude-code-extensions)

Claude Code’s frontmatter table has grown to twenty fields, and its preamble now states that “All fields are optional. Only `description` is recommended so Claude knows when to use the skill.” Alongside the invocation-control fields above it accepts `model`, `effort` (`low` through `max`), `context`, `agent`, `background`, `hooks`, `paths`, `shell`, `argument-hint`, `arguments`, `when_to_use`, `disallowed-tools`, and `metadata`. None of these are in the open spec. Use them when you have explicitly chosen single-vendor as your portability target. Consult the [Claude Code reference](https://code.claude.com/docs/en/skills) for current semantics; the surface evolves.

Three of these deserve a note because they change how a skill executes rather than how it is described.

**`context: fork`** runs the skill in an isolated subagent instead of inline. The docs are direct about the consequence: “The skill content becomes the prompt that drives the subagent. It won’t have access to your conversation history.” Since v2.1.218 the fork runs in the background by default and its result arrives when it completes; `background: false` reverts to blocking the turn. The documented failure mode is worth internalizing, because it is easy to hit: “`context: fork` only makes sense for skills with explicit instructions. If your skill contains guidelines like ‘use these API conventions’ without a task, the subagent receives the guidelines but no actionable prompt, and returns without meaningful output.” VS Code has shipped the same field, gated behind a setting.

**`when_to_use`** is appended to the description in the skill listing and counts against the same 1,536-character cap, so it competes for the budget discussed earlier rather than adding free space.

**`disallowed-tools`** is the actual restriction mechanism, as covered above.

A portability trap sits inside this list. Claude Code accepts all twenty fields at every level, but claude.ai uploads, the Skills API, and Anthropic’s own `package_skill.py` accept only the spec’s six, and they fail loudly: “Unexpected key(s) in SKILL.md frontmatter: argument-hint. Allowed properties are: allowed-tools, compatibility, description, license, metadata, name”. A skill that works perfectly in your editor can be rejected on upload. Anthropic’s guidance is the obvious one: “Restricting frontmatter to the spec’s six fields avoids the unexpected-key error above.”

### The other answer: Codex puts vendor configuration in a sidecar file[#](https://blog.serghei.pl/posts/agent-skills-101/#codex-sidecar-file)

Every platform faces the same question: the specification defines six frontmatter fields, and real products need more than six. Claude Code answered by growing the frontmatter to twenty. OpenAI answered differently, and the contrast is the most instructive thing in this section.

Codex leaves `SKILL.md` alone. Its parser reads exactly three things from the frontmatter: `name`, `description`, and `metadata.short-description`. It does not read `license`, `compatibility`, or `allowed-tools` at all. Everything vendor-specific goes into a separate YAML file inside the skill directory:

```perl
my-skill/
  SKILL.md
  agents/
    openai.yaml
  assets/
    my-skill-small.svg
```

The documentation states the purpose in one sentence: “Add `agents/openai.yaml` to configure UI metadata in the ChatGPT desktop app, to set invocation policy, and to declare tool dependencies.”

**Why a separate file rather than more frontmatter.** The specification’s `metadata` field is defined as “a map from string keys to string values”. A flat string-to-string map cannot express an icon path nested under a presentation object, nor a list of MCP server declarations each with a transport and a URL. Extending frontmatter to carry that structure means either changing the specification or writing keys the specification forbids. A sidecar file sidesteps both.

The practical consequence favors portability, and it is worth weighing when you choose a target. A Codex skill stays spec-clean: carry it to Claude Code, Cursor, or Zed and the `SKILL.md` loads normally while the unknown `agents/` directory is ignored. The reverse is not true, as noted above: a Claude Code skill using the full frontmatter table is rejected outright by Anthropic’s own Skills API. Vendor extensions in a sidecar degrade quietly; vendor extensions in frontmatter can fail loudly.

Some details are easy to get wrong and fail silently, so they are worth stating exactly. The directory is `agents`, **without a leading dot**, which is not the same as the `.agents/skills/` storage convention discussed later. Its name is matched case-insensitively. The filename is `openai.yaml`; no `.yml` spelling exists in the loader.

#### What goes in the file[#](https://blog.serghei.pl/posts/agent-skills-101/#what-goes-in-openai-yaml)

Three top-level sections are accepted: `interface`, `policy`, and `dependencies`. A minimal real example, from the `skill-installer` skill that Codex bundles:

```go
interface:
  display_name: "Skill Installer"
  short_description: "Install curated skills from openai/skills or other repos"
  icon_small: "./assets/skill-installer-small.svg"
  icon_large: "./assets/skill-installer.png"
```

And one that uses all three ideas, from the bundled `openai-docs` skill:

```yaml
interface:
  display_name: "OpenAI Docs"
  short_description: "Reference OpenAI docs, Codex self-knowledge, and model migration guidance"
  icon_small: "./assets/openai-small.svg"
  icon_large: "./assets/openai.png"
  default_prompt: "Use OpenAI Docs for official docs lookup, questions about Codex itself or Codex surfaces, model selection, model migration, and prompt-upgrade work."

dependencies:
  tools:
    - type: "mcp"
      value: "openaiDeveloperDocs"
      description: "OpenAI Developer Docs MCP server"
      transport: "streamable_http"
      url: "https://developers.openai.com/mcp"
```

The `interface` section, which is the one you will actually write:

| Key | Constraint | What it controls |
|-------------------|-----------------------------------------------------------------|-------------------------------------------------------------------|
| `display_name` | Up to 64 characters; required in a plugin | Name in the skill picker, **and the string the CLI fuzzy-matches on** |
| `short_description` | Up to 1,024 characters; required in a plugin; 25-64 recommended | Description line in the picker |
| `icon_small` | Relative path; first component must be `assets` | Small icon in the ChatGPT desktop app |
| `icon_large` | Same | Large logo in the ChatGPT desktop app |
| `brand_color` | Exactly `#RRGGBB`, six hex digits | Accent color in the app |
| `default_prompt` | Up to 1,024 characters; should name the skill as `$skill-name` | Prompt snippet inserted when the skill is invoked |

Two cautions on the icons. Paths are relative to the skill directory and must start with `assets`, and absolute paths are rejected. But no image format or pixel size is documented or enforced anywhere, and the loader never checks that the file exists, so a typo in an icon path produces no error at all. Real bundled skills use both `.svg` and `.png` in either slot.

`short_description` sits at the head of a precedence chain worth knowing when a description looks wrong in the picker: `interface.short_description` wins over the frontmatter’s `metadata.short-description`, which wins over `description`. That chain is the picker’s alone. The listing the model sees renders `description` and nothing else, so on Codex CLI 0.153.4 a `metadata.short-description` cannot buy back an entry that [the listing budget](https://blog.serghei.pl/posts/agent-skills-101/#how-skills-work-progressive-disclosure) is truncating - it changes what you read, not what the model reads.

#### Who reads it, and whether you should bother[#](https://blog.serghei.pl/posts/agent-skills-101/#who-reads-openai-yaml)

This determines whether the file is worth writing at all, and the honest answer splits by audience.

The ChatGPT desktop app is the documented target for the presentation fields. But `interface` is not only presentation: the Codex CLI resolves a skill’s display name from `interface.display_name`, and its picker fuzzy-matches your keystrokes against that name before anything else. Setting it changes what a CLI user can **type** to find your skill, not merely what they read.

So, for a team-internal skill used only through the CLI, `display_name` and `short_description` earn their place, while `icon_small`, `icon_large`, and `brand_color` are dead weight. For a skill you publish in a plugin, `interface` is mandatory and both name fields must be non-empty.

Two surfaces where I would not assert more than the evidence supports: the IDE extension is grouped with the app and CLI in the documentation and served by the same internal catalog, but no source names `interface` for it specifically; and for Codex cloud the documentation says nothing either way.

#### Invocation policy, and a documentation gap[#](https://blog.serghei.pl/posts/agent-skills-101/#openai-yaml-policy)

The `policy` section is where manual-only invocation is configured:

```yaml
policy:
  allow_implicit_invocation: false
```

The documented effect is narrow: “When `false`, Codex won’t implicitly invoke the skill based on user prompt; explicit `$skill` invocation still works.” The default is `true`.

The implementation does more than that sentence promises, and the difference matters for anyone counting tokens. A skill with implicit invocation disabled is marked hidden from the prompt and filtered out of the rendered skill catalog entirely, so **its description never reaches the model**. Explicit invocation still works because reading a skill by name checks only whether it is enabled. That is the same behavior as Claude Code’s `disable-model-invocation`, not merely a similar intent.

This is worth flagging because OpenAI’s own migration guide, shipped in the `openai/skills` repository, says the opposite: it lists `disable-model-invocation` as having “No direct equivalent” and calls `allow_implicit_invocation` “Similar intent, not equivalent semantics”. Two of Codex’s own bundled documents agree with the code rather than with that guide, one of them stating the skill is “not injected into the model context by default”. Treat the migration guide as stale on this point.

#### Declaring MCP dependencies[#](https://blog.serghei.pl/posts/agent-skills-101/#openai-yaml-dependencies)

`dependencies.tools` lets a skill declare the MCP servers it needs. This is a declaration, not a restriction: nothing here limits what the agent may do, and it is the reason the article’s `allowed-tools` discussion does not apply to Codex.

Each entry takes a `type` (matched case-insensitively against `mcp`; other types are skipped), a `value` that becomes the MCP server name, an optional `description`, and a `transport`. Transport defaults to `streamable_http`, which requires `url`; `stdio` requires `command` instead. An unrecognized transport is warned about and skipped rather than failing the load.

The install prompt fires at **invocation** time rather than at discovery, gated behind the `features.skill_mcp_dependency_install` setting, which is on by default. The user sees an “Install MCP servers?” prompt with “Install” and “Continue anyway” as the options, so a missing dependency degrades rather than blocking.

This is the same convergence noted in the plugins section: the skill carries both the procedure and a declaration of the connectivity it assumes.

#### Practical guidance[#](https://blog.serghei.pl/posts/agent-skills-101/#openai-yaml-guidance)

The file is not exotic. It ships beside all 44 skills in `openai/skills` and 512 of the 535 skills in `openai/plugins`, and every one of those 556 files has an `interface` section. Only 19 declare dependencies. In practice this is a presentation file that occasionally does more.

-   **Write it when your skill has an audience beyond yourself.** OpenAI’s bundled `skill-creator` is conservative: “Include optional interface fields only when the user provides or requests them.” For a private skill invoked by one person, the file is optional.
-   **Leave implicit invocation alone by default.** Same source: “Automatic skill selection is allowed by default. Change that default only when the user explicitly requests an explicit-only skill.”
-   **Expect degradation, not errors.** The loader is explicitly fail-open, carrying the comment “Fail open: optional metadata should not block loading SKILL.md.” Malformed YAML drops the whole sidecar with a warning while `SKILL.md` still loads; one bad field drops only that field. The upside is resilience, the downside is that mistakes here are quiet, so validate rather than assuming a working skill means a working sidecar.
-   **Validate against the plugin validator**, which Codex ships inside `plugin-creator`. It is stricter than the runtime: it permits only those three top-level keys, only the six `interface` keys, and only `allow_implicit_invocation` under `policy`, and it requires `brand_color` to match `^#[0-9A-F]{6}$`, so a shorthand `#fff` fails.
-   **Avoid undocumented keys.** The runtime parses a `policy.products` field gating a skill to `chatgpt`, `codex`, or `atlas`, but it is absent from the documentation, the plugin validator rejects it, and the source carries a developer’s own note that it is currently parsed and stored without being enforced. One shipped plugin in OpenAI’s repository uses it anyway, so the two official tools disagree with each other.

Full documentation lives at [learn.chatgpt.com/docs/build-skills](https://learn.chatgpt.com/docs/build-skills) , which is where `developers.openai.com/codex/skills` now redirects.

### Convention fields (for tooling, ignored by agents)[#](https://blog.serghei.pl/posts/agent-skills-101/#convention-fields-for-tooling-ignored-by-agents)

These fields are not part of any specification. Agents do not read them. They exist for human organization, skill catalogs, and external tooling. Prefer nesting them under the spec’s `metadata` map, which _is_ standard and which strict implementations will not reject.

-   **`tags`** (optional) - A list of keywords for categorization and discovery. Tags help when maintaining a skill catalog or building tooling that filters skills by domain. Example: `tags: [security, compliance, audit]`.
-   **`triggers`** (optional) - Explicit activation phrases for skill catalogs and documentation. Some community tools use this field to generate searchable indexes. Agents do not use this field for activation - they use only the `description` field. If you want specific phrases to trigger your skill, put them in the description.
-   **`version`** (optional) - Not a spec field, and not a Claude Code field either. The spec shows version only as an example key _inside_ `metadata`, which is where it belongs: `metadata: {version: "1.0"}`.

### Frontmatter examples by portability target[#](https://blog.serghei.pl/posts/agent-skills-101/#frontmatter-examples-by-portability-target)

Spec-level portability, model-invocable skill:

```yaml
---
name: security-audit
description: >
  Use when performing security reviews, vulnerability assessments, or compliance checks.
  Handles OWASP Top 10, dependency scanning, secrets detection, and access control review.
license: MIT
---
```

Claude Code single-vendor, manual-only release checklist. The `allowed-tools` value is a space-separated string, and it waives confirmation prompts rather than restricting anything:

```yaml
---
name: release-checklist
description: Walks the user through the production release checklist for the payments service.
disable-model-invocation: true
allowed-tools: Read Bash(npm run deploy:*)
---
```

Claude Code single-vendor, genuine read-only enforcement. Note that this requires `disallowed-tools`, which no other platform implements:

```yaml
---
name: architecture-review
description: >
  Use when reviewing system architecture, evaluating design patterns,
  or auditing module boundaries.
license: MIT
allowed-tools: Read Grep Glob
disallowed-tools: Write Edit
metadata:
  team: platform
  domain: architecture
---
```

## Designing for success[#](https://blog.serghei.pl/posts/agent-skills-101/#designing-for-success)

Before writing a single line of SKILL.md, two design decisions shape everything that follows: what kind of skill you’re building, and how you’ll know it works.

### Problem-first vs. tool-first design[#](https://blog.serghei.pl/posts/agent-skills-101/#problem-first-vs-tool-first-design)

Skills emerge from two directions, and recognizing which one you’re starting from prevents wasted effort.

**Problem-first:** You start with a user’s goal. “I need to set up a project workspace.” The skill orchestrates whatever tools are needed to accomplish that outcome. The user describes what they want; the skill handles _how_.

**Tool-first:** You start with an available capability. “We have a Jira MCP server connected.” The skill teaches the agent your team’s conventions for using Jira effectively. The user has access; the skill provides expertise.

Most skills lean one direction. A project onboarding skill is problem-first: the user describes an outcome, and the skill coordinates multiple tools. A Jira workflow skill is tool-first: the user already has Jira access, and the skill adds procedural knowledge.

Knowing which framing fits your use case helps you choose the right structure. Problem-first skills tend toward sequential workflows with clear phases. Tool-first skills tend toward reference patterns with decision trees.

### Three categories of skills[#](https://blog.serghei.pl/posts/agent-skills-101/#three-categories-of-skills)

In practice, skills fall into three broad categories. Understanding which category your skill belongs to focuses the design process.

**Document and asset creation.** Skills that produce consistent, high-quality output: documents, code, presentations, designs. These skills embed style guides, templates, and quality checklists. They primarily use the agent’s built-in capabilities (code execution, file creation) rather than external tools. Example: a frontend design skill that generates polished UI components following brand guidelines.

**Workflow automation.** Skills that guide multi-step processes requiring consistent methodology. These skills provide step-by-step workflows with validation gates, templates for common structures, and iterative refinement loops. Example: a sprint planning skill that analyzes team velocity, suggests task prioritization, and creates tickets.

**MCP enhancement.** Skills that add procedural knowledge on top of MCP tool access. Without a skill, users connect an MCP server and don’t know the optimal usage patterns. With a skill, proven approaches activate automatically. Example: a code review skill that coordinates Sentry error data with GitHub PR analysis to produce actionable fix recommendations.

These categories aren’t rigid. Some skills span two categories, and that’s fine. The value of the categories is helping you decide _what kind of instructions_ your skill needs. Creation skills need templates and style guides. Automation skills need workflow steps and validation gates. Enhancement skills need domain expertise and error handling for common tool failures.

### Defining success before you start[#](https://blog.serghei.pl/posts/agent-skills-101/#defining-success-before-you-start)

Before writing the skill body, define what success looks like. Without criteria, you can’t tell whether iteration is improving the skill or changing it sideways.

**Quantitative signals you can track:**

-   _Trigger accuracy:_ Run 10-20 test queries that should trigger your skill. Track how many times it loads automatically vs. requires explicit invocation. Target: 80-90% correct activation.
-   _Workflow efficiency:_ Compare the same task with and without the skill enabled. Count tool calls, messages exchanged, and total tokens consumed.
-   _Error rate:_ Monitor tool call failures during test runs. A well-designed skill should handle common error cases without user intervention.

**Qualitative signals to watch for:**

-   _Self-sufficiency:_ Does the user need to redirect or clarify mid-task? During testing, note how often you intervene. A good skill reduces interventions to near zero.
-   _Consistency:_ Run the same request 3-5 times. Do the outputs have consistent structure and quality? Inconsistency reveals ambiguous instructions.
-   _First-try success:_ Can someone unfamiliar with the skill accomplish the task on the first attempt? This tests whether the description triggers correctly and the instructions are self-contained.

These are aspirational targets, not pass/fail thresholds. The goal is to have _something_ to measure against, so each iteration moves in a clear direction.

## Writing the skill body: procedures, not documentation[#](https://blog.serghei.pl/posts/agent-skills-101/#writing-the-skill-body)

The body of `SKILL.md` is where your instructions live. This is what the agent reads after deciding to activate the skill. The specification places no format restrictions on the body, but the way you write it dramatically affects how well agents follow your instructions.

The most common mistake is writing documentation instead of procedures. A skill _is not_ a README. It _is not_ a tutorial. It is a set of actionable steps that an agent should execute.

**❌ Documentation style (weak):**

```sql
# Database Migration Skill

This skill helps with database migrations. Our project uses Drizzle ORM
with SQLite. Migrations are important for keeping the schema in sync
across environments. The migrations directory contains all historical
migration files.
```

**✅ Procedural style (strong):**

```markdown
# Database Migration

## Workflow

1. Read the current schema from `src/db/schema.ts`
2. Compare against the latest migration in `drizzle/migrations/`
3. Generate a new migration:
   ```bash
   npx drizzle-kit generate
   ```
4. Review the generated SQL for destructive operations (DROP, ALTER column type)
5. If destructive operations are found, add a data migration step before the schema change
6. Run the migration against the local database:
   ```bash
   npx drizzle-kit migrate
   ```
7. Verify by running the test suite: `npm test`

## Rules

- Never generate migrations that drop columns without explicit user confirmation
- Always create a backup script before destructive migrations
- Migration file names use the format: `NNNN_description.sql`
```

Notice the difference. The first version explains what things are. The second version tells the agent what to do, in what order, with specific commands and verification steps. Agents are execution engines - give them executable procedures.

**Structure recommendations:**

Start with a workflow section that outlines the main steps. Follow with rules or constraints that apply across all steps. Add specific sections for edge cases, error handling, or conditional logic. Reference external files for lengthy reference material rather than inlining everything.

Use conditional logic when appropriate. Agents handle branching well:

```markdown
## Step 3: Determine Test Strategy

- If the change modifies a public API endpoint:
  - Run the full integration test suite
  - Update the API contract tests
- If the change is internal refactoring only:
  - Run unit tests for affected modules
  - Skip integration tests unless dependencies changed
- If the change touches database models:
  - Run migration tests first
  - Then run the full test suite
```

Include verification steps. Do not assume the agent will check its own work:

```markdown
## Step 5: Validate Output

1. Run the linter: `npm run lint`
2. If linting fails, fix the issues before proceeding
3. Run type checking: `npx tsc --noEmit`
4. Run the relevant test file: `npm test -- --grep ""`
5. If any check fails, diagnose and fix before marking the task complete
```

## Format SKILL.md for the model, not for humans[#](https://blog.serghei.pl/posts/agent-skills-101/#format-skill-md-for-the-model)

Most skill-authoring guides - including earlier versions of this one - format SKILL.md like a README: hard-wrapped paragraphs, blockquotes for examples, ladders of indented bullets, decorative section dividers. That formatting makes a document readable on a screen. Skills are not read on screens.

When a skill activates, the body lands in the model’s context window. The reader is a language model. Anthropic’s [skills overview](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview) describes this directly: “When a Skill is triggered, Claude uses bash to read SKILL.md from the filesystem, bringing its instructions into the context window.” GitHub Copilot, OpenAI Codex, and Gemini CLI describe their loading model the same way. No human is in the loop at activation time. Optimize for the actual reader.

This blog post is formatted for humans because humans read it. Do not propagate that formatting into the SKILL.md files this post teaches you to write. The two artifacts have opposite audiences.

The cost framing comes straight from Anthropic’s [best-practices guide](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices) : “The context window is a public good. Your Skill shares the context window with everything else Claude needs to know… once Claude loads it, every token competes with conversation history and other context.” Decorative formatting is not free. It costs tokens that could have been your conversation history, and it dilutes the model’s attention across less informative surface area.

### What to drop from SKILL.md[#](https://blog.serghei.pl/posts/agent-skills-101/#what-to-drop-from-skill-md)

-   **Hard-wrapped prose.** A sentence wrapped at 80 characters costs more tokens than the same sentence on one line and does not help the model parse anything. Let lines be as long as your sentences need.
-   **Blockquotes and “Note:” boxes.** The model treats `> Note: ...` as ordinary prose with extra punctuation. Either the note matters - in which case promote it to a top-level instruction - or it does not, in which case delete it.
-   **Three-deep bullet ladders.** Indented sub-sub-bullets look organized in a Markdown viewer and dilute attention in a context window. Prefer flat numbered steps with terse phrasing, or a small table when you have genuinely parallel rows of data.
-   **Decorative dividers.** Horizontal rules, emoji-prefixed headers, ASCII boxes. The model reads them as text and assigns them weight. Skip them.
-   **Explanations the model does not need.** Anthropic’s best-practices guide gives a direct test: “Does Claude really need this explanation? Can I assume Claude knows this? Does this paragraph justify its token cost?” If the answer is “the model already knows what zod is”, delete the zod tutorial.
-   **Walls of MUST/ALWAYS/NEVER.** Anthropic’s bundled [skill-creator](https://github.com/anthropics/skills/blob/main/skills/skill-creator/SKILL.md) flags rigid all-caps imperatives as a yellow flag: “Try to explain to the model why things are important in lieu of heavy-handed musty MUSTs.”

### What to keep[#](https://blog.serghei.pl/posts/agent-skills-101/#what-to-keep-in-skill-md)

-   **Imperative form.** Same skill-creator: “Prefer using the imperative form in instructions.” “Run the linter” beats “You should run the linter.”
-   **Numbered steps with concrete commands.** Numbers encode order; commands encode exact behavior. This is the format the model follows most reliably.
-   **Tables for parallel structured data.** A two- or three-column table costs few tokens and communicates structure unambiguously. Use them for decision matrices, file/role mappings, error-code lookups.
-   **Code fences for everything mechanical.** Inline backticks for paths, flags, identifiers. Fenced blocks for multi-line code or commands. Keep the language tag accurate; some tools depend on it.
-   **Examples as input/output pairs.** Anthropic notes that examples in SKILL.md work the same way they do in prompting: “provide input/output pairs just like in regular prompting.” One concrete pair beats a paragraph describing the format.

### A worked comparison[#](https://blog.serghei.pl/posts/agent-skills-101/#a-worked-comparison)

Decorative version - the kind a human-readable guide naturally produces:

```markdown
> **Note:** Before generating a migration, you should always verify
> that the schema file is up to date.

When generating a migration, please follow these steps carefully:

1. First, take a look at the current schema, which lives in
   `src/db/schema.ts`. You may need to compare it against the
   latest migration file in the `drizzle/migrations/` directory.
   - Pay special attention to column type changes
   - Also check for any renamed columns
2. Next, run the migration generator (this can take a moment):
   ```bash
   npx drizzle-kit generate
   ```
```

Dense version - same instruction, written for the model:

```markdown
1. Read `src/db/schema.ts`. Compare against the latest file in `drizzle/migrations/`. Flag column-type changes and renames.
2. Run `npx drizzle-kit generate`.
```

The dense version is roughly a third of the tokens, communicates the same procedure, and drops the visual scaffolding the model was paying for and ignoring. Compress every step that drifts into polite prose.

### The honest exception[#](https://blog.serghei.pl/posts/agent-skills-101/#the-honest-exception)

Two cases soften the rule:

-   **`references/` files** load on demand only, when the body explicitly directs the agent to read them. They can afford length and discursive prose because the cost is paid only when the content is actually needed.
-   **User-invoked-only skills (`disable-model-invocation: true`)** load less frequently overall, and their description never enters context at all - so the description specifically is freed from the trigger discipline. The body still ends up in context every time the user invokes the skill, so the dense-format rule still applies there.

The principle is not “be decorative when you can get away with it”. It is “decoration is paid for in tokens, charged on every load - reduce loads or reduce decoration.” Frequently-loaded SKILL.md bodies should be ruthlessly dense.

## Where skills live: storage across platforms[#](https://blog.serghei.pl/posts/agent-skills-101/#where-skills-live-storage-across-platforms)

Skills are stored at several levels, and the storage location determines their scope and sharing model. The specification deliberately says nothing about any of this. It defines what goes _inside_ a skill directory, never where that directory lives, so every path below is vendor convention rather than standard.

**Project skills** are stored inside your repository and shared via version control. Every team member gets them automatically. This is the primary way teams share skills.

| Platform | Primary directory | Also read |
|-------------------|------------------------------|--------------------------------------------------|
| Claude Code | `.claude/skills/<skill-name>/` | nested dirs below cwd, parents up to repo root |
| VS Code / Copilot | `.github/skills/<skill-name>/` | `.claude/skills/`, `.agents/skills/` |
| Cursor | `.cursor/skills/<skill-name>/` | `.agents/skills/`, `.claude/skills/`, `.codex/skills/` |
| Gemini CLI | `.gemini/skills/<skill-name>/` | `.agents/skills/` (wins within the tier) |
| OpenAI Codex | `.agents/skills/<skill-name>/` | scanned from cwd up to repo root |
| Antigravity | `.agents/skills/<skill-name>/` | `.agent/skills/` (legacy, singular) |
| Generic | `.agents/skills/<skill-name>/` |  |

**Personal skills** are stored in your home directory and available across all your workspaces. Use these for personal workflows that are not team-specific.

| Platform | Primary directory | Also read |
|-------------------|--------------------------------|-----------------------------------------|
| Claude Code | `~/.claude/skills/<skill-name>/` | `~/.claude/skills/synced/` |
| VS Code / Copilot | `~/.copilot/skills/<skill-name>/` | `~/.agents/skills/`, `~/.claude/skills/` |
| Cursor | `~/.cursor/skills/<skill-name>/` | `~/.agents/skills/` |
| Gemini CLI | `~/.gemini/skills/<skill-name>/` | `~/.agents/skills/` (wins within the tier) |
| OpenAI Codex | `~/.agents/skills/<skill-name>/` |  |

**Administrator and bundled skills** are a tier the earlier version of this article missed entirely, and it matters for anyone deploying skills across an organization. Claude Code reads an enterprise location from its managed settings directory (for example `/etc/claude-code/.claude/skills/` on Linux). Codex documents both an `ADMIN` tier at `/etc/codex/skills` and a `SYSTEM` tier “bundled with Codex by OpenAI”. Windsurf ships read-only system paths per operating system. Gemini CLI has built-in and extension tiers beneath the user and workspace ones.

**Plugin skills** are bundled with agent plugins and distributed through marketplaces. This has become the dominant distribution mechanism during 2026, and it is covered separately below.

### The `.agents/` convention[#](https://blog.serghei.pl/posts/agent-skills-101/#the-agents-convention)

`.agents/skills/` is now read by Codex, Gemini CLI, Antigravity, Cursor, VS Code Copilot, Zed, Devin, Warp, Amp, Roo Code, Kilo Code, Junie, Factory, Goose, and OpenCode. It is worth being precise about its status, because it is easy to mistake for part of the standard. The agentskills.io implementor guide states the position exactly: “The `.agents/skills/` paths have emerged as a widely-adopted convention for cross-client skill sharing. While the Agent Skills specification does not mandate where skill directories live (it only defines what goes inside them), scanning `.agents/skills/` means skills installed by other compliant clients are automatically visible to yours, and vice versa.”

So it is a convention documented as recommended practice on a non-normative page, not a normative requirement. Claude Code, notably, does not read it. Zed reads _only_ `.agents/skills/` and imposes a constraint others do not: “Skills must be direct children of the skills root. Nested folders like `~/.agents/skills/group/my-skill/` are not discovered.”

If you want one directory with the widest reach today, `.agents/skills/` is it. If your team is on Claude Code, you need `.claude/skills/` regardless.

### Precedence is not portable, and one common belief about it is wrong[#](https://blog.serghei.pl/posts/agent-skills-101/#precedence-is-not-portable)

Earlier versions of this article stated that project skills take precedence over personal skills. That is the majority convention, and agentskills.io’s implementor guide even calls it universal: “The universal convention across existing implementations: **project-level skills override user-level skills.**”

Claude Code does the opposite. Its documentation is explicit: “Across levels, enterprise overrides personal, and personal overrides project.” Your personal skill silently wins over the project skill your team committed, which is the reverse of how `CLAUDE.md` and most configuration layering behave, and a genuine trap when debugging why a team skill is not running.

Cline also inverts the convention: “When a global skill and project skill have the same name, the global skill takes precedence.” Roo Code and Kilo Code follow the usual project-over-global rule.

The honest summary is that precedence is not portable. Verify it on the platform you actually deploy to rather than assuming. A few other resolution rules are worth knowing: Claude Code namespaces plugin skills as `plugin-name:skill-name` so they cannot collide, and resolves a skill over a command of the same name; Codex does not merge same-named skills at all, and “both can appear in skill selectors”.

## Skills vs. everything else[#](https://blog.serghei.pl/posts/agent-skills-101/#skills-vs-everything-else)

If you have been working with AI agents, you have likely encountered custom instructions, prompt files, `AGENTS.md`, MCP servers, and Cursor Rules. Skills occupy a specific niche in this ecosystem, and understanding the boundaries prevents confusion.

## What problem do skills solve?[#](https://blog.serghei.pl/posts/agent-skills-101/#what-problem-do-skills-solve)

-   **Skills vs. Custom Instructions** (`.instructions.md`, `copilot-instructions.md`, User Rules). Custom instructions are always-on rules that apply to every session. They define coding standards, naming conventions, and general preferences. Skills are on-demand capabilities that load only when relevant. Your instruction file says “always use TypeScript and follow our naming conventions”. Your skill says “here is the step-by-step procedure for creating a new API endpoint in our specific framework”.
-   **Skills vs. `AGENTS.md`**. `AGENTS.md` files provide persistent context about your project that the agent reads at session start. They describe architecture, conventions, and project-specific knowledge. Skills are procedural - they describe _how to do something_, not _what something is_. Your `AGENTS.md` explains your project structure and tech stack. Your skill teaches the agent how to execute a specific workflow within that structure.
-   **Skills vs. Prompt Files / Commands**. Prompt files (`.prompt.md`) and Cursor Commands (`.cursor/commands/`) are user-invoked templates triggered by slash commands. You type `/create-component` and the prompt runs. Skills are model-invoked - the agent decides when to activate them based on the task at hand. You can also invoke skills manually with `/` in some platforms, but their primary mode is autonomous activation.
-   **Skills vs. MCP Servers**. MCP (Model Context Protocol) connects agents to external services - databases, APIs, issue trackers. Skills are procedural knowledge about _how_ to use those connections effectively. Your MCP server provides access to Jira. Your skill teaches the agent your team’s workflow for creating, updating, and transitioning Jira issues.
-   **Skills vs. Cursor Rules** (`.cursor/rules/`). These coexist in Cursor rather than competing, and both are native. Cursor’s own comparison splits them by loading model: rules are “included as context in every (or matching) conversation”, skills are “invoked on demand with `/skill-name` or `@skill-name`”. So the choice is about when the content should be in context, not about which format Cursor prefers. Cursor ships a `/migrate-to-skills` skill that converts dynamic rules and slash commands into skills; rules with `alwaysApply: true` or a `globs` pattern are deliberately left alone, because always-on context is what rules are for.
-   **Skills vs. Bundles**. A bundle is a curated collection of skills grouped by role or project type. Bundles are not a separate artifact or spec feature - they are documentation that says “for this role, install these five skills”. The bundle concept helps onboarding: instead of presenting fifty skills to a new team member, you point them to the “Backend Developer” bundle. Skills are the atoms; bundles are molecules.
-   **Skills vs. Workflows**. A workflow chains multiple skills into a sequence where output from one skill feeds into the next. Skills are standalone procedures. Workflows are documentation that orchestrates them into multi-step pipelines. Your `run-tests` skill and `deploy-staging` skill are independent. Your “Ship to Production” workflow document sequences them: run tests → deploy staging → verify → deploy production.

In practice, a well-organized project uses several of these together. Instructions set the baseline, `AGENTS.md` provides architectural context, skills handle specific procedures, and MCP servers connect external services.

## The “skills replace MCP” myth[#](https://blog.serghei.pl/posts/agent-skills-101/#the-skills-replace-mcp-myth)

When Agent Skills was published as an [open standard on 18 December 2025](https://claude.com/blog/organization-skills-and-directory) , a narrative emerged in some developer circles: MCP is now obsolete, Skills do everything MCP does, we can remove our MCP servers. This is a category error - a fundamental misunderstanding of what these technologies provide. The confusion is understandable, because both technologies “extend” what an agent can do. But they extend capabilities in completely different dimensions.

Two points of housekeeping on that sentence, since earlier versions of this article got the citation subtly wrong. The engineering post usually cited for this is dated 16 October 2025 and announces skills themselves; the open-standard event appears on it only as an update banner. The primary December announcement is the one linked above: “We’re also publishing Agent Skills as an open standard. Like MCP, we believe skills should be portable across tools and platforms.”

And “open standard” here means published and openly licensed, not independently governed. Anthropic donated MCP to the Linux Foundation’s Agentic AI Foundation on 9 December 2025, alongside Block’s goose and OpenAI’s AGENTS.md. Agent Skills was not part of that donation. The specification repository states that the format “was originally developed by Anthropic, released as an open standard”, and its contribution guide notes that showcase “logo requests are reviewed by the Anthropic team”. There is no neutral steward, no version number, no releases or tags, and no conformance suite. The maintainers are explicit about keeping it small: “We maintain a high bar for additions to the spec - it is much easier to add things to a specification than to remove them.”

That restraint shows in the record. Comparing the specification as published in December 2025 against its current state, the frontmatter table is identical in field set and requirements. The only substantive edits in nine months clarified that `metadata` is a map of string keys to string values and that `allowed-tools` is a space-separated string. The churn in this space is entirely at the vendor layer.

### The essential distinction[#](https://blog.serghei.pl/posts/agent-skills-101/#the-essential-distinction)

Think of it this way: MCP is a power cord. Skills are a user manual.

An MCP server gives the agent the _ability_ to interact with an external system - your database, your issue tracker, your cloud infrastructure. Without that connection, the agent cannot read your production logs or create a Jira ticket, no matter how detailed its instructions are. You cannot describe your way into a database connection. The agent needs live access, and MCP provides that access through a [standardized communication protocol](https://modelcontextprotocol.io/docs/learn/architecture) .

A skill teaches the agent _how to use_ that access effectively. Your MCP server connects to Jira. Your skill teaches the agent your team’s conventions for writing tickets: which fields matter, how to categorize issues, what information to include in the description, which project keys to use. The skill transforms raw tool access into disciplined, team-aligned behavior.

Neither one replaces the other. They operate at different layers of the stack entirely.

### Where MCP cannot be replaced[#](https://blog.serghei.pl/posts/agent-skills-101/#where-mcp-cannot-be-replaced)

Certain capabilities require active, bidirectional connectivity that no amount of documentation can provide. MCP remains essential for these scenarios:

**Live data access.** When an agent needs to query your database, check the current state of a Kubernetes cluster, or read messages from a Slack channel, it needs a live connection. Skills can describe query patterns and proven approaches, but they cannot execute queries. The MCP PostgreSQL server reads data from real tables. A skill about “how to write SQL queries” produces text that looks like SQL - the agent still needs MCP to run it against a real database.

**Real-time streaming.** MCP supports [Server-Sent Events and streaming protocols](https://streamnative.io/blog/introducing-the-streamnative-mcp-server-connecting-streaming-data-to-ai-agents) for continuous data flow. An agent monitoring production logs, processing real-time analytics, or watching a deployment pipeline needs streaming updates as they happen. Skills are static documents loaded once at activation. They cannot stream data.

**Write operations with side effects.** Creating a GitHub issue, sending a Slack message, deploying code to staging - these actions change state in external systems. MCP servers provide the authenticated connections that make these operations possible. A skill can describe your deployment workflow in perfect detail, but without an MCP server (or equivalent tool access), the agent cannot push the deploy button.

**Authentication and authorization.** MCP servers handle OAuth flows, API keys, service account credentials, and permission boundaries. They provide centralized credential management for team environments where multiple developers share access to the same services. Skills have no authentication layer - they are plain text files that assume tool access already exists.

**Cross-agent communication.** In multi-agent architectures, MCP enables [capability discovery](https://aws.amazon.com/blogs/opensource/open-protocols-for-agent-interoperability-part-1-inter-agent-communication-on-mcp/) where agents negotiate which features they support and how to interact. This coordination requires active protocol participation that static files cannot provide.

### Where skills work better[#](https://blog.serghei.pl/posts/agent-skills-101/#where-skills-work-better)

Skills outperform MCP in scenarios that require teaching rather than connecting:

**Procedural knowledge.** Your team’s code review checklist, the steps for creating a database migration, the conventions for writing commit messages - these are procedures that agents must learn, not systems they must connect to. Skills excel at encoding this institutional knowledge in a format agents follow reliably.

**Context efficiency, with an important caveat that did not apply when this article was first published.** In December 2025, Armin Ronacher reported that loading the Sentry MCP server cost him “around 8k tokens out of the box” in [Skills vs Dynamic MCP Loadouts](https://lucumr.pocoo.org/2025/12/13/skills-vs-mcp/) , before any work began. That was a fair description of the default behavior at the time: connecting a server loaded all its tool definitions up front. Skills, by contrast, cost roughly 100 tokens per description and load the body only on activation.

That premise no longer holds by default, and the section below explains why the argument needs retiring rather than repeating.

**Portability and iteration.** Skills are markdown files. You can write them, commit them, review them in pull requests, and iterate on them without deploying any infrastructure. MCP servers require running services, handling connections, and maintaining availability. For solo developers or small teams, the [skills plus CLI approach](https://tty4.dev/development/2025-12-13-skills-or-mcp/) often proves more practical than standing up MCP servers.

**Domain expertise transfer.** When you want to teach an agent how your team handles incident response, the skill format provides a natural structure: workflow steps, conditional logic, verification checkpoints, references to additional documentation. MCP has no equivalent concept for transmitting procedural expertise - it provides tools, not training.

### The context-efficiency argument has expired[#](https://blog.serghei.pl/posts/agent-skills-101/#the-context-efficiency-argument-has-expired)

This is the part of the original article that has aged worst, and it is worth correcting in full rather than quietly deleting, because the same reasoning still circulates widely.

The argument ran: MCP loads every tool definition into context when you connect a server, skills load ~100 tokens each, therefore skills scale better. Its factual premise was the up-front loading. That premise is now false by default on the platform most readers of this article use.

Anthropic shipped a **tool search tool**, described plainly in the docs: “Instead of loading all tool definitions into the context window up front, Claude searches your tool catalog (including tool names, descriptions, argument names, and argument descriptions) and loads only the tools it needs.” The published figures use the very server the original claim rested on: “A typical multiserver setup (GitHub, Slack, Sentry, Grafana, and Splunk) can consume ~55k tokens in definitions before Claude does any work. Tool search typically reduces this by over 85 percent, loading only the 3-5 tools Claude needs for a given request.”

In Claude Code this is not opt-in. The MCP documentation states: “Tool search is enabled by default: MCP tools are deferred and discovered on demand.” On the Claude API you set `defer_loading: true`, or set it once on an `mcp_toolset` entry for a whole server. A related approach, [code execution with MCP](https://www.anthropic.com/engineering/code-execution-with-mcp) , reports reducing one workload “from 150,000 tokens to 2,000 tokens”.

Two clarifications keep this accurate. First, this is a client and API layer feature, not a protocol one: MCP’s own specification, through its 2026-07-28 revision, still has no protocol-level progressive tool disclosure. Second, Ronacher’s 8k figure was never wrong; it described the world with deferred loading off, which is still what you get on clients that have not implemented it.

Ronacher predicted this outcome in the same post the argument was drawn from: “I suspect that dynamic tool loading with MCP will become a thing, but it will probably quite some protocol changes to bring in skill-like summaries and built-in manuals for the tools.” It happened, at the client layer rather than in the protocol.

The convergence runs in both directions. Anthropic’s MCP docs now recommend that server authors write server instructions “similar to how skills work”, and Sourcegraph’s Amp lets a skill declare its own MCP servers in frontmatter, then “hides tools from a server defined only by a skill until the skill is loaded” - using skills as the progressive-disclosure gate for MCP tools.

**What to take from this.** Do not choose between skills and MCP on token count; that gap is closing and is a property of your client, not of either technology. The durable distinction is the one Anthropic states directly, and it is unaffected by any of the above: MCP is connectivity, skills are procedural knowledge. Measure your own setup before repeating any token figure, including the ones in this article.

### Where they work together[#](https://blog.serghei.pl/posts/agent-skills-101/#where-they-work-together)

The most effective agent deployments combine both technologies. [Anthropic’s official guidance](https://claude.com/blog/skills-explained) is explicit: “Use both together: MCP for connectivity, Skills for procedural knowledge”.

Consider a concrete example. Your company uses Google Drive for document storage. The [Google Drive MCP server](https://github.com/modelcontextprotocol/servers) provides the connection - the agent can list files, read contents, create documents. But your team has conventions: project documents live in specific folder hierarchies, naming patterns encode project codes and document types, certain templates should be used for certain document categories.

A skill captures that expertise:

```yaml
---
name: company-docs
description: >
  Use when creating, finding, or organizing documents in Google Drive.
  Handles folder navigation, naming conventions, and template selection.
---

# Company Document Procedures

## Finding documents

1. Start from the shared "Projects" folder
2. Navigate by project code (format: PRJ-NNNN)
3. Within each project folder, documents are organized by type:
   - /specs - Technical specifications
   - /designs - Design documents and mockups
   - /reports - Status reports and retrospectives

## Creating new documents

1. Identify the document type and corresponding template
2. Copy the template from /Templates/{type}-template
3. Place the copy in the correct project subfolder
4. Rename following pattern: {PRJ-CODE}_{type}_{date}\_{title}
```

The MCP server provides access. The skill ensures that access is used according to your conventions. Neither alone is enough; together, they produce an agent that works with your documents the way your team works with them.

Another real-world example comes from [Sentry’s code review skill](https://mcpservers.org/claude-skills/sentry/sentry-code-review) , which explicitly complements their MCP server: “Automatically analyzes and fixes detected bugs in GitHub Pull Requests using Sentry’s error monitoring data via their MCP server”. The MCP server provides the live data feed from Sentry. The skill teaches the agent how to analyze that data and produce actionable fix recommendations.

### When MCP becomes unnecessary[#](https://blog.serghei.pl/posts/agent-skills-101/#when-mcp-becomes-unnecessary)

Fair warning: not every MCP use case survives scrutiny. Some teams deploy MCP servers when simpler approaches would work.

**CLI tools already handle it.** If your agent can run `git`, `npm`, `kubectl`, or `aws` via bash, an MCP server wrapping those same CLIs adds complexity without benefit. The agent already has tool access through the shell. A skill teaching effective CLI usage often outperforms an MCP server that re-exposes the same functionality through a different protocol.

**Static data that rarely changes.** Reference documentation, style guides, API schemas - if the data updates infrequently, embedding it in a skill’s `references/` directory may be simpler than maintaining an MCP server that serves the same content. MCP excels at live, changing data. For static reference material, the overhead is harder to justify.

**Local development workflows.** Solo developers working on local projects sometimes deploy MCP servers out of enthusiasm for the technology rather than necessity. If you are the only consumer and the tools are already available in your shell, skills provide the knowledge layer without the infrastructure burden.

### The decision framework[#](https://blog.serghei.pl/posts/agent-skills-101/#the-decision-framework)

When evaluating whether a capability needs MCP, skills, or both, ask these questions:

**Does this require live access to external state?** If yes, MCP (or equivalent tool access). Skills cannot query databases, call APIs, or interact with running systems.

**Does this require teaching a procedure or convention?** If yes, skills. MCP provides tools, not training. Even with perfect tool access, agents benefit from procedural guidance.

**Does this require authentication across a team?** If yes, MCP provides centralized credential management. Skills have no auth layer.

**Does this change frequently enough that embedding static content would become stale?** If yes, MCP can serve fresh data on demand. Skills load what they contain at skill-creation time.

**Can existing CLI tools accomplish this?** If yes, consider whether a skill teaching effective CLI usage is simpler than deploying an MCP server.

Most production environments land on a hybrid: MCP servers for essential integrations (source control, issue tracking, cloud infrastructure), skills for team-specific procedures and conventions. The ratio varies by organization, but the pattern of complementary deployment appears consistently in mature setups.

### The real alternative to MCP[#](https://blog.serghei.pl/posts/agent-skills-101/#the-real-alternative-to-mcp)

The [SmartScope analysis](https://smartscope.blog/en/blog/mcp-agent-skills-analysis/) captures an important insight: “Skills aren’t the replacement - bash and curl are”. When developers argue against MCP, they are often arguing for direct CLI access documented through skills, not for skills alone. The debate is about protocol complexity versus shell simplicity, with skills providing the procedural layer in both cases.

This framing clarifies what skills replace: not MCP servers, but the informal knowledge that developers carry in their heads about how to use tools effectively. Skills formalize that knowledge. MCP remains the connectivity layer that provides tool access in the first place.

## Installing and managing skills[#](https://blog.serghei.pl/posts/agent-skills-101/#installing-and-managing-skills)

**Manual installation** is straightforward: create the directory, add the SKILL.md file, and the agent discovers it automatically on the next session. This is how most teams manage their own skills - version-controlled alongside the codebase.

**CLI installation** using the [skills CLI](https://skills.sh/docs/cli) lets you install community skills from the [skills.sh](https://skills.sh/) directory. The CLI runs directly via npx without global installation:

```csharp
# Install a skill from the registry
npx skills add vercel-labs/agent-skills

# General pattern: owner/skill-name
npx skills add <owner>/<skill-name>
```

The CLI detects which agents you have installed and places skills in the right directory for each, defaulting to symlinks pointing at one canonical copy. Its supported-agent table now runs to roughly seventy entries. Other commands worth knowing: `npx skills find [query]` to search, `npx skills use <source>` to run one skill without installing it, plus `list`, `remove`, `update`, and `init`. There is no `publish` command, because distribution happens through git repositories rather than a package registry. Be aware that the CLI reports anonymous telemetry by default to rank its leaderboard, disabled with `DISABLE_TELEMETRY=1`.

Skills also arrive through **plugins**, which has become the dominant distribution route during 2026 and is covered below.

> **Note:** “Community” typically means unmoderated. Much of what circulates online is AI-generated content of questionable value - vague instructions, incorrect patterns, or procedures that sound plausible but fail in practice. Before installing any external skill, read the `SKILL.md` file yourself. Does the description follow trigger patterns or does it summarize the workflow? Are the instructions procedural or just documentation? Do the scripts actually exist and do what they claim? A few minutes of review prevents hours of debugging why your agent behaves strangely.
> 
> This is improving, unevenly. skills.sh now publishes [security audit results](https://www.skills.sh/audits) combining Gen Agent Trust Hub, Socket, and Snyk verdicts per skill, and maintains a separate index of official skills from vendors. Block validates every submission to its marketplace automatically. None of this is a substitute for reading the file: a skill is a set of instructions you are handing to an agent that can run commands on your machine.

**Managing skills in different platforms:**

In **VS Code**, type `/skills` in chat to open the Configure Skills menu. The old Diagnostics chat action has been replaced: use **Developer: Open Agent Debug Panel**, which shows “exactly which prompt files, skills, hooks, and other customizations are loaded for a session”.

In **Claude Code**, skills are auto-discovered from the storage directories. Use `claude --debug` to see parse errors during startup, `claude plugin validate .claude/skills` to find frontmatter that does not parse, and `/skill-doctor` to see “what each of your skills costs and how often it gets used, so you can decide which ones to turn off”.

In **Gemini CLI**, skills require explicit user consent before activation. Gemini calls an `activate_skill` tool, you see a prompt naming the skill and the directory it will gain access to, and only then does the body enter the conversation. Two qualifications the earlier version of this article missed: built-in skills bypass the prompt entirely, and workspace skills do not load at all in an untrusted folder. Interactive commands in chat:

-   `/skills list [all] [nodesc]` - display skills; `all` includes built-ins, `nodesc` hides descriptions
-   `/skills enable <name>` and `/skills disable <name>` - control activation (default scope is `user`)
-   `/skills link <path>` - link a skill from a local directory
-   `/skills reload` (or `/skills refresh`) - refresh skill discovery

Terminal commands (`gemini skills`): `list`, `install <source>`, `link <path>`, `uninstall <name>`, and `enable`/`disable` with `--all`. Options include `--scope user|workspace`, `--path` for a subdirectory within a Git repository, and `--consent` to skip the interactive confirmation. A `.skill` file is a zip archive.

In **Cursor**, open **Customize** in the sidebar and go to **Skills**. The 2026-06 release moved plugins, skills, MCP servers, subagents, rules, commands, and hooks into that one page, at user, team, or workspace level. The earlier instruction to use Settings > Rules > Import Settings is out of date.

In **OpenAI Codex**, disable a skill without deleting it using an array-of-tables entry in `~/.codex/config.toml`, then restart Codex:

```lua
[[skills.config]]
path = "/path/to/skill"
enabled = false
```

Two first-party OpenAI pages disagree on whether `path` points at the skill folder or at `SKILL.md` itself; test both.

**Validation** before deployment catches common issues. The canonical validator is `skills-ref`, and the specification documents it as:

```perl
skills-ref validate ./my-skill
```

This checks frontmatter structure, field constraints (name length, character restrictions), and format compliance.

> **Warning:** Earlier versions of this article suggested `npx skills-ref validate`. Do not run that. The official `skills-ref` is a **Python** package installed with `pip` or `uv`, and its repository publishes nothing to npm. The npm name `skills-ref` is registered to an unrelated third party, so `npx skills-ref` fetches and executes someone else’s code. Its own README also warns that the reference library “is intended for demonstration purposes only. It is not meant to be used in production.” Note there is no official JSON Schema for `SKILL.md`; the normative constraints live in the specification’s prose.

If you publish to GitHub, `gh skill publish --dry-run` validates a skill against the Agent Skills specification without pushing anything.

**Maintaining a skill catalog**

When a project accumulates more than ten skills, browsing the filesystem becomes tedious. Maintain a catalog file that lists all available skills with their categories and activation keywords.

A minimal catalog in `docs/SKILL-CATALOG.md`:

```perl
# Skill Catalog

| Skill                 | Category    | Keywords (from description)                 |
| --------------------- | ----------- | ------------------------------------------- |
| `create-api-endpoint` | Development | "new endpoint", "create route", "add API"   |
| `generate-migration`  | Database    | "migration", "schema change", "drizzle"     |
| `run-tests`           | Testing     | "run tests", "test suite", "jest", "pytest" |
| `security-audit`      | Security    | "security review", "vulnerability", "OWASP" |
| `deploy-staging`      | Release     | "deploy staging", "stage deploy"            |
```

The “Keywords” column documents phrases that activate each skill. These come from the skill’s `description` field (which agents read), not from a separate triggers field. The catalog is for humans browsing available skills.

Update the catalog when adding or removing skills. Some teams automate catalog generation by parsing SKILL.md frontmatter across all skill directories.

## Plugins: how skills are actually distributed now[#](https://blog.serghei.pl/posts/agent-skills-101/#plugins-how-skills-are-distributed)

The original version of this article treated skills as loose directories you copy or commit. That is still how most teams start, and it remains the right default for skills that live in the repository they serve. But through 2026 the ecosystem converged on a packaging layer above the individual skill, and a guide that omits it now describes only half of how skills reach an engineer’s machine.

A plugin bundles skills with the other things they depend on. VS Code’s release notes describe the consolidation directly: “[Agent Plugins 1.0](https://agent-plugins.org/) replaces those per-tool layouts with one open standard, and VS Code was part of its launch on August 6 along with other agent clients. A plugin that follows the standard is a directory with a `plugin.json` manifest, skills in `skills/`, and MCP server configuration in `mcp.json`.”

That last detail is the substantive one, and it connects to the MCP discussion above. A plugin carries both the procedural knowledge and the connectivity it assumes, which is what the skills-versus-MCP framing always implied you would eventually want. Codex states the resulting division of labor crisply: “Skills remain the authoring format; plugins are the installable distribution unit.”

The same shape now appears across vendors. Cursor’s 2.5 release packages “skills, subagents, MCP servers, hooks, and rules, into a single install” through a marketplace, and team administrators can mark plugins Default Off, Default On, or Required. Claude Code namespaces plugin skills as `plugin-name:skill-name` so they never collide with local ones. Codex distributes plugins “through the universal plugin directory shared by ChatGPT and Codex”. Devin and Goose both run marketplaces of their own.

For most readers the practical implication is small but worth acting on: if you are packaging skills for other teams, target a plugin rather than a bare directory, and keep the individual `SKILL.md` files spec-clean so they survive being unbundled.

## Skills outside the editor[#](https://blog.serghei.pl/posts/agent-skills-101/#skills-outside-the-editor)

A second gap in the original article: it assumed skills are a coding-agent feature, read from a filesystem by a tool running on your laptop. That stopped being the whole picture during 2026.

**The Skills API reached general availability on 20 August 2026.** Anthropic’s announcement puts it plainly: “With the Skills API you upload and version your own skills, then attach them to any request. They run in Claude’s code execution sandbox, so there is nothing for you to host.” The documentation confirms the status change: “The Skills API is out of beta and needs no beta header.”

The mechanics differ from filesystem skills in ways that matter. You upload a directory as a versioned artifact through `POST /v1/skills`, receive a `skill_id`, and attach skills to a request through the `container` parameter of the Messages API, up to twenty per request. Execution is constrained: “Skills on the API run in a sandboxed container with no network access and no runtime package installation.” Anthropic’s document-handling skills (`pptx`, `xlsx`, `docx`, `pdf`) are available as pre-built short names.

The portability consequence was flagged earlier but bears repeating here, because this is where it bites: the API accepts only the specification’s six frontmatter fields and rejects anything else outright. A skill developed against Claude Code’s twenty-field surface will not upload without editing.

**Skills in the Claude apps** are available on Pro, Max, Team, and Enterprise plans with code execution enabled, uploaded as zip files through Settings. They are per-user rather than centrally managed.

**The Agent SDK** loads skills from the filesystem rather than offering a registration API: “Unlike subagents, which you can define in the `agents` option, you create skills as files on disk. The SDK doesn’t provide a programmatic API for registering them.” You scope which ones are active with a `skills` option.

## Skills are executable content: the security model[#](https://blog.serghei.pl/posts/agent-skills-101/#skills-are-executable-content)

The original article treated skill safety as a quality problem, advising you to read a `SKILL.md` before installing it. That advice stands, but it undersells the risk, and vendors have since built real controls worth knowing about.

A skill is instructions handed to an agent that can run commands, plus optional scripts that the agent executes. Installing an untrusted skill is closer to running an untrusted script than to importing a document. The format itself has no security model: no signing, no sandboxing, no permission declarations. Everything protective lives in the host.

What exists today, and it is uneven:

-   **Per-skill permission gating.** OpenCode resolves each skill against `allow`, `deny`, or `ask` rules with glob patterns, so `internal-*` can be denied and `experimental-*` can prompt. Zed prompts before invoking any skill you installed or wrote, “using the same permission flow as other tools”, while exempting its own built-ins.
-   **Consent at activation.** Gemini CLI requires approval before a skill’s body enters the conversation, and refuses to load workspace skills from an untrusted folder at all.
-   **Automated scanning.** Claude Enterprise organizations can enable “Skill and plugin security scanning”, after which uploaded skills “are scanned for signs of malicious behavior” and a skill that fails, or has not finished scanning, is blocked. Note the documented gap: “Scanning doesn’t cover the Claude API. Skills you upload through the Skills API (`/v1/skills`), including from the Claude Console, aren’t scanned.”
-   **Provenance.** GitHub’s `gh skill` writes the source repository, ref, and tree SHA into an installed skill’s frontmatter, so you can tell later where a file came from.
-   **Registry audits.** skills.sh publishes combined Gen Agent Trust Hub, Socket, and Snyk verdicts per skill.

Two habits follow from this. Treat `allowed-tools` as what it is, a waiver of confirmation prompts, and be conservative about naming `shell` or `bash` in it. And review the `scripts/` directory of any third-party skill with the same suspicion you would apply to a shell script from a stranger, because that is what it is.

## Patterns that work[#](https://blog.serghei.pl/posts/agent-skills-101/#patterns-that-work)

These patterns come from production skills across multiple teams and platforms.

**Pattern: Multi-file skill with supporting resources.** When your procedure needs scripts, templates, or reference material, split them into separate files. The SKILL.md body stays focused on the workflow, and resources load only when the agent reaches the step that references them.

```cpp
api-endpoint-creator/
  SKILL.md
  scripts/
    scaffold.sh
    generate-tests.sh
  references/
    api-conventions.md
    error-codes.md
  assets/
    endpoint-template.ts
    test-template.ts
```

In the SKILL.md body, reference these files with relative paths:

```markdown
## Step 2: Scaffold the Endpoint

Run the scaffolding script to generate the boilerplate:

See `scripts/scaffold.sh` for the implementation.

## Step 4: Apply API Conventions

Follow the conventions documented in `references/api-conventions.md` for:

- URL naming patterns
- Request/response envelope format
- Error response structure
```

Keep referenced files one level deep. Deeply nested structures are harder for agents to navigate.

**Pattern: Tool permissions, and what they actually do.** This pattern appeared in earlier versions of this article as “restricted tool access for safety”, built on `allowed-tools`. That was wrong, and the corrected version is worth stating carefully because the mistake is easy to repeat.

`allowed-tools` grants pre-approval; it waives the confirmation prompt for the tools you name and leaves everything else available. To actually remove a capability on Claude Code, you need `disallowed-tools`:

```yaml
---
name: architecture-review
description: >
  Use when reviewing system architecture, analyzing dependencies,
  or evaluating design patterns in the codebase.
allowed-tools: Read Grep Glob
disallowed-tools: Write Edit
---
```

Read that as two separate statements. The first says “do not interrupt me to confirm reads, greps, and globs.” The second says “take writing and editing away for the duration of this skill.” Only the second is a safety property, and only on Claude Code.

For genuine enforcement elsewhere, look to the host rather than the frontmatter. OpenCode gates skills through its permission system, with per-skill `allow`, `deny`, and `ask` rules and glob patterns. Zed prompts before invoking any skill you installed, “using the same permission flow as other tools”. Codex has a `skill_approval` setting controlling whether skill-script approval prompts surface. These are host controls, not portable skill metadata, which is the honest state of the art: the skill format has no security model of its own.

**Pattern: Multi-service coordination.** When workflows span multiple services, a skill orchestrates the handoff between them. Without a skill, the user must direct each step manually, remembering which service handles what.

```markdown
## Design-to-development handoff

### Phase 1: Design export (Figma MCP)

1. Export design assets from Figma
2. Generate design specifications
3. Create asset manifest

### Phase 2: Asset storage (Drive MCP)

1. Create project folder in Drive
2. Upload all assets
3. Generate shareable links

### Phase 3: Task creation (Linear MCP)

1. Create development tasks referencing the design specs
2. Attach asset links to each task
3. Assign to the engineering team

### Phase 4: Notification (Slack MCP)

1. Post handoff summary to #engineering
2. Include asset links and task references
```

Each phase passes data to the next: asset URLs from Figma flow into Drive folders, shared links from Drive attach to Linear tasks, and task references appear in Slack notifications. Clear phase separation matters here. Validate at each phase boundary before proceeding. If asset upload fails, don’t create tasks pointing to missing files.

**Pattern: Cross-references without force-loading.** Sometimes skills relate to each other. A deployment skill might reference a testing skill. Avoid using `@` syntax to reference other skills - that force-loads the referenced file and burns tokens before they are needed. Instead, use plain text references with explicit markers:

```r
## Prerequisites

Before deploying, ensure all tests pass. If tests fail,
follow the procedures in the `test-runner` skill (REQUIRED).

For performance-critical deployments, also consult the
`load-testing` skill (OPTIONAL) for pre-deployment benchmarks.
```

The REQUIRED/OPTIONAL markers tell the agent how to prioritize without forcing immediate loading.

**Pattern: Naming conventions that communicate purpose.** Use gerunds (verb-ing) for process skills and verb-first phrases for action skills:

-   `code-reviewing` - an ongoing process with multiple passes
-   `generate-migration` - a discrete action that produces output
-   `test-debugging` - a diagnostic process
-   `create-api-endpoint` - a specific generation task

## Skill bundles[#](https://blog.serghei.pl/posts/agent-skills-101/#skill-bundles)

Bundles are a documentation convention, not a specification feature. No agent reads bundle files directly. You create bundles to help humans discover and organize skills.

When a project accumulates dozens of skills, discovery becomes a problem. New team members face a wall of options with no guidance on where to start. Bundles solve this by grouping skills into role-based collections.

A bundle is not a technical artifact - it is a curated recommendation list. You do not “install a bundle”. You install the skills, then document which combinations matter for which roles.

**Example bundles by role:**

| Role | Skills |
|-------------------|----------------------------------------------------------------------|
| Backend Developer | `create-api-endpoint`, `generate-migration`, `run-tests`, `code-review` |
| Security Engineer | `security-audit`, `dependency-scan`, `secrets-detection`, `penetration-test` |
| Agent Architect | `create-skill`, `prompt-optimizer`, `agent-debugger`, `mcp-connector` |
| Release Engineer | `changelog-generator`, `version-bump`, `deploy-staging`, `deploy-production` |

**Documenting bundles:**

Create a `BUNDLES.md` or add a section to your skill catalog:

```sql
## Backend Developer bundle

Start here if you work on API development and database operations.

| Skill                 | Purpose                                               |
| --------------------- | ----------------------------------------------------- |
| `create-api-endpoint` | Scaffold new REST endpoints with validation and tests |
| `generate-migration`  | Create and apply database schema changes              |
| `run-tests`           | Execute test suites with coverage reporting           |
| `code-review`         | Multi-pass review for logic, security, and style      |

### Learning path

1. Start with `run-tests` - understand the test workflow first
2. Move to `create-api-endpoint` - the most common daily task
3. Add `generate-migration` when you work on schema changes
4. Use `code-review` when reviewing others' PRs
```

Bundles also support progression. A “Junior Backend” bundle might include three core skills. The “Senior Backend” bundle adds four more. This creates natural learning paths without overwhelming new engineers.

## Composing skills into workflows[#](https://blog.serghei.pl/posts/agent-skills-101/#composing-skills-into-workflows)

Workflows are a documentation and prompting convention, not a specification feature. You create workflow documents that describe skill sequences. Agents follow them when you reference the document or describe a goal that matches the workflow.

Individual skills handle discrete tasks. Workflows chain skills into multi-step pipelines where output from one skill feeds into the next.

The difference matters: a skill is a standalone procedure. A workflow orchestrates multiple procedures toward a larger outcome.

**Example: Ship a feature workflow**

```sql
[Feature Request]
       |
       v
+------------------+    Tech specification    +------------------+    Plan    +------------------+
|    **specify**   | -----------------------> |   **make-plan**  | ---------> |  **implement**   |
|   (Architect)    |                          |    (Planner)     |            |    (Coder)       |
+------------------+                          +------------------+            +------------------+
                                                                                       |
                                                                                  Source code
                                                                                       |
                                                                                       v
+-------------------+       Approval      +------------------+     Test      +------------------+
| **deploy-staging**| <------------------ | **code-review**  | <------------ |  **run-tests**   |
|    (Release)      |                     |   (Reviewer)     |               |    (Tester)      |
+-------------------+                     +------------------+               +------------------+
```

Each step produces artifacts the next step consumes. The specification feeds the planner. The plan guides implementation. Tests verify the implementation. Review validates quality. Deployment ships the result.

**Documenting workflows:**

Create a `WORKFLOWS.md` or `docs/workflows/` directory:

```markdown
## Ship to production workflow

Use this workflow when releasing verified features to production.

### Prerequisites

- All tests pass
- Code review approved
- Staging verification complete

### Steps

1. **run-tests** - Execute full test suite
   - Input: Current branch
   - Output: Test results (must pass to proceed)
   - Skill: `run-tests`

2. **deploy-staging** - Deploy to staging environment
   - Input: Passing test results
   - Output: Staging URL
   - Skill: `deploy-staging`

3. **verify-staging** - Manual or automated verification
   - Input: Staging URL
   - Output: Verification checklist
   - Skill: `smoke-test` (optional)

4. **deploy-production** - Deploy to production
   - Input: Verified staging
   - Output: Production deployment
   - Skill: `deploy-production`

### Abort conditions

- Stop at step 1 if tests fail
- Stop at step 3 if verification finds issues
- Roll back at step 4 if health checks fail
```

**Workflow invocation:**

Workflows are not automatically executed. The agent follows them when you reference the workflow document or describe the goal that matches a workflow. For example:

-   “Follow the ship-to-production workflow”
-   “I need to deploy this feature to production” (agent matches to workflow)

Some teams create a thin wrapper skill that references the workflow document:

```yaml
---
name: ship-to-production
description: >
  Use when deploying verified features to production.
  Orchestrates testing, staging deployment, verification, and production release.
---
# Ship to Production

Follow the workflow documented in `docs/workflows/ship-to-production.md`.

Load and execute each step in sequence. Stop if any step fails.
```

This pattern keeps the workflow documentation human-readable while giving the agent a clear entry point.

## Testing[#](https://blog.serghei.pl/posts/agent-skills-101/#testing)

A skill isn’t finished when it’s written. It’s finished when it works reliably across different phrasings, contexts, and edge cases. The gap between “looks correct” and “works in practice” is where most skills fail quietly. This section covers proactive testing during development. If you’ve already deployed a skill and something is wrong, see [Troubleshooting](https://blog.serghei.pl/posts/agent-skills-101/#troubleshooting) .

### Start with one task[#](https://blog.serghei.pl/posts/agent-skills-101/#start-with-one-task)

The most effective skill authors share a common habit: they iterate on a single challenging task until the agent succeeds, then extract the winning approach into the skill. This is faster than building a comprehensive skill and testing broadly from the start.

The reasoning behind this approach is practical. When you test one task repeatedly, you get fast feedback on what works and what confuses the agent. You learn which instructions the agent follows reliably and which it treats as suggestions. You discover which phrasing produces consistent results. Once the skill handles one task well, expanding to cover related tasks becomes straightforward because you’ve established a working foundation.

### The three tests every skill needs[#](https://blog.serghei.pl/posts/agent-skills-101/#the-three-tests-every-skill-needs)

After the initial iteration, structured testing catches problems that ad-hoc use misses. Every skill benefits from three categories of tests.

**Triggering tests: does the skill load when it should?**

The description field determines activation, and it fails in two directions. Under-triggering means the skill doesn’t load for relevant requests. Over-triggering means it loads for unrelated requests. Both waste the user’s time and degrade trust in the skill.

Test with 10-20 queries across three groups:

_Should trigger (obvious phrasing):_

-   “Help me set up a new project workspace”
-   “Create a project in our system”

_Should trigger (paraphrased):_

-   “Initialize a workspace for Q4 planning”
-   “I need a new project environment”

_Should NOT trigger:_

-   “What’s the weather forecast?”
-   “Help me write a Python function”
-   “Create a spreadsheet”

Track how often the skill activates correctly. If it triggers on fewer than 80-90% of relevant queries, the description needs more trigger phrases or synonyms. If it triggers on unrelated queries, add negative triggers or narrow the description scope.

**Functional tests: does the skill produce correct outputs?**

Once the skill triggers, verify that the agent follows the instructions and produces the expected results:

-   Does each step execute in the correct order?
-   Are tool calls (MCP or CLI) successful?
-   Does the output match the expected format?
-   Do edge cases produce reasonable behavior?

Run the same request 3-5 times and compare outputs for structural consistency. If the agent produces different workflows across runs, the instructions are ambiguous somewhere. Find the ambiguous step and tighten the language or add an example.

**Performance comparison: is the skill worth the token cost?**

This test is often skipped, but it answers an important question: does the skill produce better results than a well-crafted prompt?

Compare the same task with and without the skill enabled:

| Metric | Without skill | With skill |
|-------------------------|---------------|------------|
| Back-and-forth messages | 15 | 2-3 |
| Failed tool calls | 3 | 0 |
| User corrections needed | 4 | 0-1 |
| Total tokens consumed | 12,000 | 6,000 |

If the skill doesn’t meaningfully improve at least one metric, it’s adding complexity without delivering value. Simplify the skill or reconsider whether a custom instruction would serve better.

## Anti-patterns[#](https://blog.serghei.pl/posts/agent-skills-101/#anti-patterns)

These are the most common mistakes observed in real-world skill repositories. Each one degrades agent performance, sometimes subtly and sometimes catastrophically.

### Workflow summary in the description[#](https://blog.serghei.pl/posts/agent-skills-101/#workflow-summary-in-the-description)

This is the most damaging mistake because it short-circuits progressive disclosure. When the description contains the procedure, the agent may never read the full skill body.

**❌ Bad: this IS the workflow, the agent may skip the body:**

```bash
description: "Analyzes git diff, identifies the change type,
  generates a commit message in conventional format with scope detection"
```

**✅ Good: this tells when to activate and what capabilities exist:**

```sql
description: >
  Use when generating commit messages or reviewing staged changes.
  Handles conventional commits, scope detection, and breaking change notation.
```

### Generic descriptions that match everything or nothing[#](https://blog.serghei.pl/posts/agent-skills-101/#generic-descriptions-that-match-everything-or-nothing)

Vague descriptions cause two problems: false activations (the skill loads when it should not) and missed activations (the skill does not load when it should).

**❌ Bad: too vague, could match almost any request:**

```vbnet
description: "Helps with data processing and analysis tasks"
```

**✅ Good: specific triggers with concrete terms:**

```vbnet
description: >
  Use when querying BigQuery, writing SQL for analytics pipelines,
  or optimizing query performance. Handles partitioned tables,
  materialized views, and cost estimation.
```

### README-style documentation instead of procedures[#](https://blog.serghei.pl/posts/agent-skills-101/#readme-style-documentation-instead-of-procedures)

Skills that explain concepts instead of providing step-by-step procedures leave the agent without actionable guidance.

**❌ Bad: explains what things are:**

```python
## About Our Testing Framework

We use Jest for unit testing and Playwright for E2E tests.
The test directory contains all test files organized by module.
Jest configuration is in jest.config.ts.
```

**✅ Good: tells the agent what to do:**

```perl
## Running Tests

1. Identify which modules are affected by the current changes
2. Run unit tests for affected modules:
   ```bash
   npx jest --testPathPattern=""
   ```
3. If changes affect UI components, also run E2E tests:
   ```bash
   npx playwright test --grep=""
   ```
4. If any tests fail, read the failure output and fix before proceeding
```

### Monolithic skills that try to do everything[#](https://blog.serghei.pl/posts/agent-skills-101/#monolithic-skills-that-try-to-do-everything)

A single skill that covers “all development workflows” will be enormous, expensive to load, and imprecise in its description matching. Split broad capabilities into focused skills.

Instead of one `development-workflow` skill (hundreds of lines), create separate focused skills: `run-tests`, `create-migration`, `deploy-staging`, `code-review`. Each one loads independently, keeping context costs low and activation precise.

### First or second person in descriptions[#](https://blog.serghei.pl/posts/agent-skills-101/#first-or-second-person-in-descriptions)

The description is injected into the system prompt, which is written in third person. Personal pronouns break the voice.

**❌ Bad: breaks system prompt voice:**

```vbnet
description: "I can help you create database migrations"
description: "You can use this to generate API documentation"
```

**✅ Good: third person, declarative:**

```vbnet
description: "Generates database migrations for Drizzle ORM with SQLite"
description: "Use when creating or updating API documentation for REST endpoints"
```

### Critical instructions buried in the middle[#](https://blog.serghei.pl/posts/agent-skills-101/#critical-instructions-buried-in-the-middle)

When the agent loads a skill but skips key steps, the problem is often structural rather than instructional. Agents process long documents with varying attention, and the middle of a 300-line SKILL.md is the most likely place for instructions to be missed.

Three common causes and their fixes:

**Instructions too verbose.** If the body reads like a technical manual, the agent may skim. Cut explanatory prose that doesn’t directly support a workflow step. Move reference material to `references/` files.

**Critical information buried.** Put the most important constraints at the top of the body. Use `## Critical` or `## Important` headers for non-negotiable rules. If a constraint like “never drop columns without confirmation” appears halfway through a long file, elevate it to the top.

**Ambiguous language.** “Make sure to validate things properly” gives the agent no actionable guidance. “Run `python scripts/validate.py --strict` and fix all errors before proceeding” does.

For critical validations that the agent occasionally skips, move the check into a script. Code is deterministic; language interpretation isn’t. A 10-line validation script will outperform a paragraph of validation instructions every time.

### External dependencies via git clone or network requests[#](https://blog.serghei.pl/posts/agent-skills-101/#external-dependencies-via-git-clone-or-network-requests)

Skills should be self-contained. If the agent needs to clone a repository or download files before the skill can work, the skill is fragile and environment-dependent. Bundle what you need in the skill directory. Move large reference material to `references/` where it loads on demand.

### Command lists without context or verification[#](https://blog.serghei.pl/posts/agent-skills-101/#command-lists-without-context-or-verification)

A flat list of commands without conditional logic, error handling, or verification steps produces brittle workflows.

**❌ Bad: no conditions, no verification, no error handling:**

```markdown
1. Run `npm run build`
2. Run `npm run test`
3. Run `npm run deploy`
```

**✅ Good: conditions, verification, error handling:**

```markdown
1. Run the build: `npm run build`
   - If the build fails, read the error output and fix before proceeding
2. Run the full test suite: `npm run test`
   - If tests fail, fix the failures. Do not proceed to deployment with failing tests
3. Verify the build artifact exists: `ls dist/`
4. Run a smoke check: `node dist/index.js --health-check`
   - If the health check fails, investigate the build output
5. Deploy to staging first: `npm run deploy -- --env staging`
6. Verify staging deployment: `curl https://staging.example.com/health`
7. Only after staging verification succeeds, deploy to production
```

### Reflexive cross-platform portability[#](https://blog.serghei.pl/posts/agent-skills-101/#reflexive-cross-platform-portability)

Earlier versions of this guide (and most others) implicitly told authors to stick to spec-level frontmatter on every skill, treating vendor-specific fields as a last resort. That advice fits one scenario - skills published for arbitrary teams on arbitrary tools - and misfires on every other scenario.

If your team uses one platform and there is no realistic plan to migrate, refusing to use that platform’s frontmatter (`disable-model-invocation`, `user-invocable`, `disallowed-tools`, `model`, `agent`, `hooks`, `context`) is the anti-pattern. You give up real ergonomic wins (manual invocation gates, genuine tool restriction, model selection, forked execution) for a portability guarantee no one is collecting on.

One caveat sharpens this since the first version of this article. If the skill might ever be uploaded to claude.ai or shipped through the Skills API, vendor fields become a hard failure rather than a silently ignored extra: those surfaces accept only the specification’s six fields and reject the rest with an error. “Claude Code only” and “Anthropic only” are different portability targets, and it is the narrower one that tolerates the full frontmatter table.

**Bad**: a Claude Code-only release-checklist skill written with only spec fields, then a paragraph in the body asking the user “please remember to invoke this manually because we don’t have a way to enforce it.” The platform supports `disable-model-invocation: true`. Use it.

**Good**: write down the portability target at the top of the skill or in your skill catalog. “Claude Code only - uses `disable-model-invocation`” is a complete and legitimate scope statement. So is “Claude Code + VS Code Copilot intersection.” So is “spec-level portability.” Pick one consciously, stop apologizing for it.

### Trigger-style description on a user-invoked-only skill[#](https://blog.serghei.pl/posts/agent-skills-101/#trigger-style-description-on-user-invoked-skill)

When `disable-model-invocation: true` is set, the description never enters the model’s context. “Use when…” trigger phrases become meaningless tokens that nobody reads.

**Bad** (description never reaches the model, but is written as if it must compete for activation):

```sql
description: >
  Use when preparing a production release, cutting a release branch,
  or running pre-deploy checks. Handles changelog generation, version
  bumps, staging verification, and rollback prep.
disable-model-invocation: true
```

**Good** (description is a label for the human who runs `/release-checklist`):

```sql
description: Walks the user through the production release checklist for the payments service.
disable-model-invocation: true
```

The bad version is not catastrophic - the description is simply unread - but it signals that the author copied trigger-style phrasing without thinking about who actually reads the field. New skills written with the same template inherit the confusion.

### Decorative formatting that targets human readers[#](https://blog.serghei.pl/posts/agent-skills-101/#decorative-formatting-that-targets-human-readers)

This guide is formatted for humans because it is read by humans. Hard-wrapped paragraphs, “Note:” blockquotes, three-deep bullet ladders, and emoji-prefixed headers are appropriate for the blog post you are reading right now. They are not appropriate for the SKILL.md files this post teaches you to write.

When skill authors copy this article’s prose conventions verbatim into their skills, they are making the model pay for visual scaffolding the model cannot use. The full treatment is in [Format SKILL.md for the model, not for humans](https://blog.serghei.pl/posts/agent-skills-101/#format-skill-md-for-the-model) . The short version: drop hard wraps, drop blockquotes, drop nested bullet ladders, drop decorative dividers; keep numbered steps, imperative form, tables for parallel data, code fences for anything mechanical.

## Troubleshooting[#](https://blog.serghei.pl/posts/agent-skills-101/#troubleshooting)

When a skill doesn’t behave as expected, resist the urge to rewrite it from scratch. Most problems fall into a handful of categories, and each has a targeted fix. Start by identifying which symptom matches your situation.

### Skill doesn’t activate[#](https://blog.serghei.pl/posts/agent-skills-101/#skill-doesnt-activate)

**Symptoms:** The agent ignores the skill entirely. You have to mention the skill by name or manually enable it for the agent to load it.

**Diagnose:** Ask the agent: “When would you use the \[skill-name\] skill?” If the agent can’t describe the skill’s purpose accurately, the description isn’t registering.

**Common causes:**

-   Description is too vague. “Helps with projects” matches nothing. Add specific trigger phrases that real users would type.
-   Missing synonyms. Engineers phrase the same request differently. If the skill handles PDF creation, mention “PDF”, “.pdf files”, “document generation”, and “portable document format”.
-   Keyword mismatch. The description uses abstract terms (“data processing”) while users type concrete ones (“parse CSV”, “BigQuery query”). Match the vocabulary your users use.

**Fix:** Rewrite the description with specific trigger phrases and test with 10-20 varied queries. See [The description field](https://blog.serghei.pl/posts/agent-skills-101/#the-description-field) for the full treatment.

### Skill activates too broadly[#](https://blog.serghei.pl/posts/agent-skills-101/#skill-activates-too-broadly)

**Symptoms:** The skill loads for unrelated requests. Users disable it or work around it.

**Diagnose:** Track which unrelated queries trigger the skill. Look for overly broad keywords in the description.

**Common causes:**

-   Description uses general terms that match many domains (“processes data”, “creates documents”).
-   No negative triggers to exclude adjacent use cases.

**Fix:** Narrow the scope with specific qualifiers and add explicit exclusions: “Advanced statistical analysis for CSV files. Do NOT use for basic data exploration or simple formatting.” See [Controlling over-triggering with negative triggers](https://blog.serghei.pl/posts/agent-skills-101/#controlling-over-triggering-with-negative-triggers) in the description section.

### Skill loads but the agent skips steps[#](https://blog.serghei.pl/posts/agent-skills-101/#skill-loads-but-the-agent-skips-steps)

**Symptoms:** The skill activates correctly, but the agent performs a shallow version of the workflow instead of following the detailed instructions.

**Diagnose:** Check whether the description summarizes the procedure. If the description already explains _what to do_, the agent may conclude it has enough information and skip the skill body entirely.

**Common causes:**

-   Description leakage: the description contains the workflow (“Analyzes git diff, identifies the change type, generates a commit message”). The agent treats the description as sufficient and doesn’t read the full instructions.
-   Critical steps buried in a long body. Agents process long documents with varying attention. Constraints in the middle of a 300-line file get missed.
-   Instructions too verbose. When the body reads like a technical manual, the agent skims for the actionable parts.

**Fix:** Rewrite the description to communicate _when_ to activate and _what capabilities_ exist, not _how_ the workflow proceeds. Elevate critical constraints to the top of the body. Cut explanatory prose that doesn’t directly support a workflow step. See the [Workflow summary in the description](https://blog.serghei.pl/posts/agent-skills-101/#workflow-summary-in-the-description) and [Critical instructions buried in the middle](https://blog.serghei.pl/posts/agent-skills-101/#critical-instructions-buried-in-the-middle) anti-patterns.

### Inconsistent results across runs[#](https://blog.serghei.pl/posts/agent-skills-101/#inconsistent-results-across-runs)

**Symptoms:** The same request produces different workflows or outputs in different sessions. Sometimes the skill works correctly, sometimes it doesn’t.

**Diagnose:** Run the same request 3-5 times and compare outputs side by side. Find the step where results diverge.

**Common causes:**

-   Ambiguous language at a decision point. “Process the file appropriately” means different things in different contexts. The agent interprets the ambiguity differently each time.
-   Multiple valid approaches without a clear default. “You can use either pdfplumber or PyMuPDF” forces the agent to choose, and it chooses differently across sessions.
-   Missing examples. Without input/output pairs showing the expected behavior, the agent falls back on its general training, which varies.

**Fix:** Tighten the language at the inconsistent step. Replace “process the file” with “run `python scripts/process.py input.pdf`”. Declare one default approach per task. Add multishot examples that demonstrate the expected output format.

For critical steps where consistency is non-negotiable, move the logic to a script. Code execution is deterministic; language interpretation isn’t. A `python scripts/validate.py` call produces the same result every time. A paragraph of validation instructions can drift in interpretation across sessions.

### Performance degradation with many skills[#](https://blog.serghei.pl/posts/agent-skills-101/#performance-degradation-with-many-skills)

**Symptoms:** Agent responses feel slower. Quality degrades even for tasks unrelated to any specific skill. Context seems crowded.

**Common causes:**

-   Too many skills enabled simultaneously. Each skill’s description costs ~100 tokens at startup. With 50+ skills, that’s 5,000+ tokens of description metadata before the conversation starts.
-   Large skill bodies loading unnecessarily. A skill that triggers broadly loads its full body often, consuming context that other tasks need.
-   All content inlined instead of using progressive disclosure. A 2,000-line SKILL.md with everything in the body defeats the three-level loading model.

**Fix:** Audit which skills are actively used. Disable skills that activate fewer than once per week. Move reference material from the body to `references/` files. Keep frequently-activated skill bodies under 200 words. See [Token efficiency](https://blog.serghei.pl/posts/agent-skills-101/#token-efficiency-why-size-matters) for size guidelines.

___

## A complete skill example[#](https://blog.serghei.pl/posts/agent-skills-101/#a-complete-skill-example)

Here is a production-quality skill that demonstrates the patterns discussed above. It handles creating new API endpoints in a Next.js application with specific team conventions.

```cpp
create-api-endpoint/
  SKILL.md
  references/
    api-conventions.md
    error-codes.md
  assets/
    route-template.ts
    test-template.ts
```

**SKILL.md:**

```markdown
---
name: create-api-endpoint
description: >
  Use when creating new API routes, REST endpoints, or server-side handlers
  in Next.js App Router. Handles route creation, validation, error handling,
  TypeScript types, and test scaffolding.
---

# Create API Endpoint

## Workflow

1. Confirm the path and HTTP methods with the user. Reject the request if the path collides with an existing route under `src/app/api/`.
2. Map the URL to a file: `/api/users` -> `src/app/api/users/route.ts`; `/api/users/[id]` -> `src/app/api/users/[id]/route.ts`.
3. Define types in `src/types/api/<resource>.ts`: request body (POST/PUT/PATCH), response body, query params (GET filters).
4. Copy `assets/route-template.ts` into the route file. Every handler validates with zod, returns `{ data, error, meta }`, sets status codes per `references/error-codes.md`, and wraps logic in try/catch with structured logging.
5. Copy `assets/test-template.ts`. Cover happy path per method, validation failure (malformed body), auth failure (missing/invalid token), not-found (when the path has parameters).
6. Verify: `npm run lint`, `npx tsc --noEmit`, `npm test -- --testPathPattern="api/"`. Fix all failures before reporting done.

## Status code lookup

| Status | Use for                               |
| ------ | ------------------------------------- |
| 400    | Validation failure (include field errors) |
| 401    | Missing authentication                |
| 403    | Insufficient permissions              |
| 404    | Missing resource                      |
| 500    | Unexpected error (log fully, return generic message) |

See `references/api-conventions.md` for envelope details and `references/error-codes.md` for the full taxonomy.
```

## Token efficiency: why size matters[#](https://blog.serghei.pl/posts/agent-skills-101/#token-efficiency-why-size-matters)

Every token in your skill costs real money and real performance. The description is loaded for every session, even when the skill is never activated. The body is loaded on activation. Referenced files are loaded on access.

Practical guidelines based on the specification and real-world usage:

-   **Description**: Under 1,024 characters. Aim for 2-4 sentences, with the trigger keywords early, because implementations that truncate under budget pressure cut from the end.
-   **Frequently-loaded skills**: Keep the SKILL.md body under 200 words (~300 tokens). These are skills that activate in most sessions (like code style or commit message skills).
-   **Standard skills**: Keep the body under 500 lines (~2,000-3,000 tokens). This covers most workflow skills, and matches the specification’s own guidance: “Keep your main `SKILL.md` under 500 lines.”
-   **Complex skills**: If the body exceeds 500 lines, split reference material into `references/` files that load on demand.
-   **Number of installed skills**: Treat this as a budget too, not just per-skill size. Claude Code allocates 1% of the context window to the skill listing and evicts the descriptions of least-used skills when it overflows; Codex allocates 2% or 8,000 characters and may omit skills entirely. Fifty installed skills do not cost fifty times one skill; past the threshold they cost you discoverability.

For calibration, Anthropic’s own `skill-creator` runs to 485 lines, just under the limit it recommends.

The progressive disclosure model only works if you respect the size boundaries. A 2,000-line SKILL.md with everything inlined defeats the purpose - the agent pays the full token cost every time the skill activates, even if it only needs one section.

## Getting started: your first skill in 10 minutes[#](https://blog.serghei.pl/posts/agent-skills-101/#getting-started-your-first-skill-in-10-minutes)

1.  **Pick a task you explain repeatedly.** What procedure do you describe in Slack messages, PR comments, or onboarding docs more than once a month? That is your first skill.
    
2.  **Create the directory:**
    
    ```bash
    mkdir -p .github/skills/my-first-skill
    ```
    
3.  **Write the SKILL.md:**
    
    ```yaml
    ---
    name: my-first-skill
    description: >
      Use when [specific trigger condition].
      Handles [specific capabilities].
    ---
    
    # My First Skill
    
    ## Workflow
    
    1. [First step with specific command or action]
    2. [Second step]
    3. [Verification step]
    
    ## Rules
    
    - [Important constraint]
    - [Edge case to handle]
    ```
    
4.  **Test it.** Start a new chat session and give the agent a task that matches your description. Watch whether the skill activates and whether the agent follows your procedure. If it does not activate, refine your description keywords. If it activates but skips steps, check whether your description accidentally summarizes the workflow.
    
5.  **Commit and share.** Push the skill directory to version control. Your entire team gets it automatically.
    

## Quick reference: specification constraints[#](https://blog.serghei.pl/posts/agent-skills-101/#quick-reference-specification-constraints)

The specification defines six frontmatter fields and nothing else. Everything below the divider is a vendor extension.

| Field | Portability | Requirement |
|----------------------------------------------------------------------|-----------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `name` | Spec (required) | 1-64 chars, lowercase, digits, hyphens; no leading, trailing, or doubled hyphen; must match directory name |
| `description` | Spec (required) | 1-1,024 chars; loaded at startup unless `disable-model-invocation: true` |
| `license` | Spec (optional) | Standard license name or LICENSE file reference |
| `compatibility` | Spec (optional) | Max 500 chars; environment requirements |
| `metadata` | Spec (optional) | Map of string keys to string values; agents do not act on it. The right home for `version`, `tags`, and ownership data |
| `allowed-tools` | Spec (Experimental) | **Space-separated string**, not a list. **Pre-approves** tools (waives confirmation); does not restrict. Claude Code and Copilot outside VS Code; rejected by VS Code; unsupported on Gemini CLI |
| ————————– | ——————————— | ———————————————————————- |
| `disable-model-invocation` | Claude Code, VS Code, Cursor, Zed | Default `false`. When `true`, skill is manual-only (`/skill-name`); description never loads into context |
| `user-invocable` | Claude Code, VS Code, Cursor CLI | Default `true`. When `false`, only the model can invoke; user cannot pick from `/` menu |
| `argument-hint` | Claude Code, VS Code | Hint text shown when the skill is invoked as a slash command |
| `context: fork` | Claude Code, VS Code | Runs the skill in an isolated subagent with no conversation history |
| `paths` | Claude Code, Cursor | Glob patterns limiting when the skill activates (Cursor’s legacy name for this was `globs`) |
| `disallowed-tools` | Claude Code only | The genuine restriction field: removes tools from the pool while the skill is active |
| `model`, `agent`, `hooks`, `effort`, `background`, `shell`, `arguments`, `when_to_use` | Claude Code only | Consult the [Claude Code skills reference](https://code.claude.com/docs/en/skills) ; the surface evolves |
| `icon`, `color` | Cursor only | Presentation metadata |
| `triggers`, `tags`, `version` | Not a field anywhere | Ignored by every agent. Nest under `metadata` instead |
| `SKILL.md` body | Spec | No format restrictions; spec recommends under 500 lines / 5,000 tokens |
| File references | Spec | Relative paths from skill root; keep one level deep |
| Directory structure | Spec | `SKILL.md` (required); `scripts/`, `references/`, `assets/` are recommended conventions, not an exhaustive list |

Two constraints do not fit the table. Codex takes no vendor fields in frontmatter at all, reading only `name`, `description`, and `metadata.short-description`, and puts everything else in a per-skill `agents/openai.yaml` sidecar (see [that section](https://blog.serghei.pl/posts/agent-skills-101/#codex-sidecar-file) ); if you target Codex alongside Claude Code, you write both files. And claude.ai uploads, the Skills API, and Anthropic’s `package_skill.py` accept only the six specification fields, rejecting anything else with an explicit error rather than ignoring it.

## Platform-specific notes[#](https://blog.serghei.pl/posts/agent-skills-101/#platform-specific-notes)

**VS Code / GitHub Copilot**: Agent Skills reached general availability in the January 2026 release and are enabled by default. Skills are no longer a VS Code-only feature: GitHub’s documentation states they “work with Copilot cloud agent, Copilot code review, the Copilot CLI, the GitHub Copilot app, and agent mode in VS Code and JetBrains IDEs”, with JetBrains marked as preview. Project skills load from `.github/skills/`, `.claude/skills/`, or `.agents/skills/`; personal skills from `~/.copilot/skills/` or `~/.agents/skills/`. Add locations with `chat.agentSkillsLocations`, and enable `chat.useCustomizationsInParentRepositories` for monorepos. Use `/skills` to manage and **Developer: Open Agent Debug Panel** to see what loaded. Extension authors contribute skills via the `chatSkills` contribution point in `package.json`. The `gh skill` CLI (public preview, GitHub CLI 2.90.0+) adds `search`, `preview`, `install`, `update`, and `publish`, writing provenance metadata (source repository, ref, and tree SHA) into the installed skill’s frontmatter.

**Claude Code**: Skills auto-discover from `.claude/skills/` (project), `~/.claude/skills/` (personal), plugin directories, and an enterprise location in the managed settings directory. Precedence runs enterprise over personal over project, which is the inverse of most tools. Supports the largest vendor frontmatter surface of any implementation, roughly twenty fields; see the [Claude Code skills reference](https://code.claude.com/docs/en/skills) . Plugin skills are namespaced `plugin-name:skill-name`, and skills in nested directories get a path-scoped command such as `/apps/web:deploy`. Use `claude --debug` for parse errors, `claude plugin validate` to check frontmatter, and `/skill-doctor` for per-skill cost and usage statistics. Note that Claude Code does not read `.agents/skills/`.

**Cursor**: Cursor added native Agent Skills in version 2.4 (January 2026), described in its changelog as support “in the editor and CLI”, with skills invocable from the slash-command menu and discoverable by the agent. It reads `.cursor/skills/` and `.agents/skills/` at project level, the same two under `~`, and for compatibility also `.claude/skills/` and `.codex/skills/`. Frontmatter support covers `name`, `description`, `paths` (legacy `globs` still accepted), `disable-model-invocation`, `icon`, `color`, and `metadata`; `user-invocable` is documented for the CLI. Progressive disclosure is explicit in the docs: “Skills load resources on demand, keeping context usage efficient.” Manage skills under **Customize** in the sidebar. Skills and Rules coexist by design, and a built-in `/migrate-to-skills` skill converts dynamic rules and slash commands into skills.

**Gemini CLI**: Skills are gated behind explicit user consent. Gemini calls an `activate_skill` tool, shows a prompt naming the skill and the directory it will access, and injects the body only on approval. Built-in skills bypass this prompt, and workspace skills do not load in an untrusted folder. Discovery runs across four tiers, lowest to highest: built-in, extension, user, workspace. Within a tier `.agents/skills/` takes precedence over `.gemini/skills/`, but a workspace `.gemini/skills/` still beats a user `~/.agents/skills/`. Ships two built-in skills, `skill-creator` and `antigravity-support`. Reads only `name` and `description` from frontmatter and ignores everything else.

**OpenAI Codex**: Skills load from `.agents/skills/` scanned from the working directory up to the repository root, `~/.agents/skills/`, an admin tier at `/etc/codex/skills`, and a system tier bundled by OpenAI. Codex uses `.agents/` not `.codex/` for storage. Both explicit and implicit invocation are supported, and **implicit is on by default**: type `$` (or `@` in ChatGPT) to invoke deliberately, or let Codex select a skill by matching your task to its `description`. Manual-only behavior requires `policy.allow_implicit_invocation: false` in a per-skill `agents/openai.yaml`, the sidecar file that also carries presentation metadata and MCP dependency declarations. Codex reads only `name`, `description`, and `metadata.short-description` from SKILL.md frontmatter and ignores the rest, including `allowed-tools`. Built-in `$skill-creator` and `$skill-installer` remain. Configure enablement with `[[skills.config]]` entries in `~/.codex/config.toml`; the catalog budget is `skills.max_context_tokens`. Duplicate names are not merged, and symlinked folders are followed. The `openai/skills` repository is deprecated in favor of `openai/plugins`.

**Google Antigravity**: Supports the standard, reading `<workspace-root>/.agents/skills/` with backward compatibility for the singular `.agent/skills/`. Makes `name` optional, defaulting it to the folder name, which diverges from the specification. Auto-invokes without a consent gate. Be careful with the global path: three first-party Antigravity pages document three different values, so cite it per surface or not at all. Its CLI also diverges from the standard layout, compiling flat `<name>.md` files in `.agents/skills/` into slash commands rather than reading `<folder>/SKILL.md`.

### Vendor-specific feature support matrix[#](https://blog.serghei.pl/posts/agent-skills-101/#vendor-specific-feature-support-matrix)

This table was substantially wrong in earlier versions of this article, most of all for Cursor, which was described as not implementing the format at all.

| Feature | Claude Code | VS Code Copilot | Cursor | Gemini CLI | Codex CLI |
|----------------------------|-------------|----------------------------------------------------------|------------|------------|----------------------------------|
| Native `SKILL.md` | Yes | Yes | Yes (2.4+) | Yes | Yes |
| Progressive disclosure | Yes | Yes | Yes | Yes | Yes |
| `allowed-tools` | Yes | Rejected in VS Code; supported on other Copilot surfaces | No | No | Not in SKILL.md |
| `disallowed-tools` | Yes | No | No | No | No |
| `disable-model-invocation` | Yes | Yes | Yes | No | Equivalent in `agents/openai.yaml` |
| `user-invocable` | Yes | Yes | CLI only | No | No direct equivalent |
| `context: fork` | Yes | Yes (behind a setting) | No | No | No |
| Reads `.agents/skills/` | No | Yes | Yes | Yes | Yes (primary) |
| Consent prompt on activate | No | No | No | Yes | Configurable |

Two caveats on reading this. Gemini CLI’s “No” entries are absolute rather than partial: its parser extracts `name` and `description` and discards every other key, so unsupported fields are not merely inert, they are invisible. And VS Code’s `allowed-tools` cell is genuinely split, because the field is documented for GitHub Copilot generally while the VS Code client reports it as an unsupported attribute.

## References[#](https://blog.serghei.pl/posts/agent-skills-101/#references)

-   [Agent Skills specification](https://agentskills.io/specification)
-   [Adding skills support (implementor guide)](https://agentskills.io/client-implementation/adding-skills-support)
-   [Agent Skills Client Showcase](https://agentskills.io/clients)
-   [Claude Code Skills documentation](https://code.claude.com/docs/en/skills)
-   [Claude Agent Skills (platform)](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview)
-   [Claude Skills API guide](https://platform.claude.com/docs/en/build-with-claude/skills-guide)
-   [Anthropic reference skills](https://github.com/anthropics/skills)
-   [GitHub Copilot Agent Skills](https://docs.github.com/en/copilot/concepts/agents/about-agent-skills)
-   [VS Code skills documentation](https://code.visualstudio.com/docs/agent-customization/agent-skills)
-   [Cursor Skills documentation](https://cursor.com/docs/skills)
-   [OpenAI documentation on skills](https://learn.chatgpt.com/docs/build-skills)
-   [OpenAI plugins repository](https://github.com/openai/plugins)
-   [Gemini CLI skills](https://geminicli.com/docs/cli/skills/)
-   [Google Antigravity skills](https://antigravity.google/docs/skills)
-   [Tool search tool (Claude)](https://platform.claude.com/docs/en/agents-and-tools/tool-use/tool-search-tool)
-   [Skills CLI for installation](https://skills.sh/)
-   [skills.sh security audits](https://www.skills.sh/audits)
