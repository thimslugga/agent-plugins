---
name: agent-skills-creator
description: Creates, updates, and evaluates portable Agent Skills. Use when authoring SKILL.md, scaffolding a skill directory, validating its format, or designing and grading evaluations of skill output.
compatibility: The optional initializer uses Python 3. Validation uses Python 3.11+ with skills-ref installed, or uv and Git with network access on first use. The optional OpenAI metadata generator uses PyYAML.
metadata:
  short-description: Create or update a skill
---

# Agent Skills Creator

Good agent skills are concise, well-structured, and tested with real usage.

Start with a representative request and the result the skill should produce. When the procedure is uncertain, work through one difficult example first. Capture the decisions that made it succeed and define an observable result for the next run. For example, a table extraction skill might need to preserve leading zeros in account IDs.

Before creating a skill, compare that request and result with nearby skills in the project and the installed catalog. If one already handles both, update it. When adapting an external skill, take the steps that fit the local task, verify any named helpers or sibling skills are available, and get project-specific thresholds and approval rules from the project's own sources.

## Create or update the directory

Choose the destination supplied by the user or the project. For an existing skill, edit its files in place. For a new skill, create a directory containing `SKILL.md`, or run the bundled initializer from this skill's directory.

```sh
python3 scripts/init_skill.py extract-tables --path ./skills
```

The default creates only `extract-tables/SKILL.md`. Use `--resources` to select the directories you need from `scripts,references,assets,evals`. For a skill with repeatable test cases, `--resources evals --examples` creates a starter case in `evals/evals.json` and an `evals/files/` directory for inputs.

## Write the skill

Start with `## Workflow` and `## Validation`. Use task-specific headings when they make the instructions easier to find, such as “Record a comment” and “Check the saved record.”

Add a **When to use** section when a prerequisite or a choice between similar skills needs more explanation than the frontmatter description provides. Add **Maintenance** when you can name both a trigger and an action, such as regenerating a fixture after an upstream schema change. Use **References** when readers need to choose among several resources. Link a single resource directly from the step that uses it.

- Include both required fields, `name` and `description`. Match `name` to the directory name. In `description`, state what the skill does in the third person and when to use it. Use concrete terms, for example "Checks PostgreSQL migrations for table locks before deployment." If another skill fits the same request, name the input or outcome that distinguishes this one.
- Put the shared workflow in the Markdown body. Give decision criteria when several approaches work. Use a parameterized helper when the procedure stays the same but inputs vary. Fix the sequence in code when a missed or reordered step would invalidate the result.
- Say what to inspect and what result marks completion. For example, a feedback recorder succeeds when it saves the comment and returns the file path. For a multi-step task, also identify which decisions belong to the user.
- Keep instructions that change a decision or prevent a known failure. Explain the reason for a surprising step. For example, read account IDs as text because numeric conversion drops leading zeros.
- If an output contract matters, show the required fields or a small template. When an example makes the requirement clearer, pair a representative input with its expected output (e.g., the ID `0017` becomes the JSON string `"0017"`).
- Describe operations in terms of inputs, actions, and expected outputs. Reference bundled files relative to the skill directory. For paths that vary by machine, accept a path argument or use a documented variable such as `$HOME`. State the working directory for relative commands.
- Declare required runtimes, tools, and network access in `compatibility`. If the target supports `allowed-tools` and the workflow needs pre-approval, name only the tools or commands that need it. Omit blanket grants.
- Bundle scripts for repeatable operations, references for detail needed on demand, and reusable output templates in `assets/`. For each helper, say when to run it, what inputs it takes, and how to check its output. If a skipped check repeatedly causes errors and has a deterministic pass condition, implement it in the helper before the dependent step.
- Budget roughly 100 tokens for `name` and `description` together. Aim to keep `SKILL.md` under 500 lines. Link directly to large schemas, detailed docs, and scenario-specific instructions where they are needed. Label each link with the decision it helps resolve. For a reference longer than about 100 lines, add a linked contents list near the top so a partial read reveals the available sections.

## References by scenario

| When you need to… | Read |
| --- | --- |
| Check naming limits or use optional `license`, `compatibility`, `metadata`, or experimental `allowed-tools` | [Frontmatter](references/agent-skills-spec.md#frontmatter) |
| Decide where instructions, scripts, and assets belong | [Optional directories](references/agent-skills-spec.md#optional-directories) |
| Choose between a direct command and a bundled helper, or design its CLI | [Writing script instructions](references/scripts.md) |
| Design repeatable cases, grade outputs, or test whether shortening a skill saves tokens | [Evaluating skill outputs](references/evaluations.md) |
| Configure Claude Code invocation, paths, tools, models, or subagents | [Claude Code extensions](references/claude-code.md) |
| Add a requested OpenAI interface to a new or existing skill | [OpenAI metadata](references/openai_yaml.md). For a new skill, pass `--interface key=value` to the initializer. |

## Check the result

From this agent-skills-creator directory, run the bundled validator against the directory you authored. With uv, the script's inline metadata installs the pinned reference validator into an isolated environment.

```sh
uv run --script scripts/quick_validate.py ./skills/extract-tables
```

For a deployment without uv or network access at runtime, provision the same skills-ref revision and its dependencies in a Python 3.11+ environment during the build. Then run `python3 scripts/quick_validate.py ./skills/extract-tables` with that interpreter.

Add `--check-links` to check local Markdown links and images in the entrypoint before distributing the directory. This optional check uses markdown-it-py (included by uv), skips external URLs, and checks file paths only.

During review, check that a reader can tell when to use the skill, what to do, and how to recognize a successful result under the author's chosen headings. Replace template text, follow the resource links, and run bundled scripts on representative inputs. If a check fails, fix the cause and repeat the same check before continuing.

Check discovery and execution separately.

- **Discovery.** Test with neighboring skills enabled and without naming the skill. "Export this invoice table to CSV" and "Put these invoice rows in a spreadsheet" should both select a table extraction skill. "Right-align the amounts in this invoice table" should lead elsewhere. For a miss, inspect the description as the host actually displays it, including any truncation. For a wrong selection, compare the two visible descriptions and rerun both the matching and neighboring requests after the edit.
- **Execution.** Run the representative request and inspect the output against the success condition. If the agent misses a relevant reference, revise the link label or its placement and retry the request. For a revision whose benefit is unclear, try the same input in fresh sessions with the previous and revised skill. For a new skill, the comparison can use a session without it. Keep the model, tools, and inputs consistent. Alongside output correctness, compare a cost the skill was meant to reduce, such as user corrections or failed tool calls.
