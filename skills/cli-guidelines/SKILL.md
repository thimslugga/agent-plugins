---
name: cli-guidelines
description: Design, build, and audit command-line programs against the Command Line Interface Guidelines (clig.dev), a language-agnostic guide covering exit codes, stdout/stderr, help text, docs, output, color and TTY detection, errors, args and flags, prompts, subcommands, robustness, signals, config precedence, env vars, secrets, naming, distribution, analytics, and backwards compatibility. Use when someone is writing, extending, reviewing, or naming a CLI tool or script in any language (Python, Go, Rust, Bash, Node, etc.), or asks things like "review my CLI", "how should my CLI handle errors/help/--json/colors/Ctrl-C/config", "what flags should I support", "how do I deprecate a flag", or "is this a good command name". Also use when adding argparse, Click, Typer, clap, Cobra, or a similar parser. Do NOT use for full-screen TUIs (vim-style apps), GUIs, or backend services with no command-line entry point.
license: CC-BY-SA-4.0 (adapted from cli-guidelines/cli-guidelines; see LICENSE)
metadata:
  version: 1.0.0
  source: https://github.com/cli-guidelines/cli-guidelines/blob/main/content/_index.md
  source_commit: 697d6a29fc8c93d3981a755c0c7683507ad39c3e
---

# CLI Guidelines

Help design, build, and review command-line programs by following the
[Command Line Interface Guidelines](https://clig.dev). The guide takes
traditional UNIX conventions and updates them for programs that humans use
first and scripts use second.

## Critical

Read `references/guidelines.md` before you give advice or produce an audit.
It has every rule with a stable ID (for example, `OUT-13`) and the rationale.
Cite rules by ID so the user can look them up.

The guide is a set of defaults, not a law. If the user has a good reason to
break a rule, say what the rule protects against and let them decide.
In the guide's words, break a rule "with intention and clarity of purpose."

## Core philosophy (short form)

- **Human-first.** If people run it, design it for people. Detect a TTY to
  tell people and scripts apart.
- **Composable.** Assume the output will be piped into another program. Use
  stdin/stdout/stderr, exit codes, signals, plain lines, and JSON correctly.
- **Consistent.** Follow existing conventions unless they hurt usability.
- **Say just enough.** Not silent for minutes; not pages of debug noise.
- **Discoverable.** Help, examples, suggested next commands, useful errors.
- **Conversational.** Users iterate by trial and error. Suggest fixes, show
  state, confirm before danger.
- **Robust.** Be robust and feel robust: responsive, no scary stack traces.
- **Empathetic.** Show the user you are on their side.

## The basics (non-negotiable)

Get these wrong and the program is broken or a bad citizen:

1. Use an argument-parsing library (`BAS-1`).
2. Exit 0 on success, non-zero on failure (`BAS-2`).
3. Primary and machine-readable output goes to stdout (`BAS-3`).
4. Logs, progress, warnings and errors go to stderr (`BAS-4`).

## Choose the mode

| Request | Mode |
| --- | --- |
| "Review / audit / check my CLI", code or `--help` output supplied | **Audit** |
| "How should I implement X", "I'm building a CLI that…", scaffolding | **Guide** |
| "Review and improve" | **Audit, then Guide** for each failing rule |

## Guide mode

1. Find out the context: language and parser, who runs it (people, scripts,
   CI, or all of them), and whether it changes state or touches the network.
2. Pull the rules from `references/guidelines.md` that apply to the question.
   Lead with the basics if they are missing.
3. Give concrete, runnable code in the user's language and parser. Show
   expected terminal output where it helps (help text, errors, prompts).
4. Name the trade-offs. Example: a `noun verb` subcommand layout versus
   `verb noun`, or prompting versus requiring a flag.

Common checklists for new features:

- **New command:** `-h/--help` (HELP-1..4), concise help when run with no
  required args (HELP-2), examples first (HELP-6), exit codes (BAS-2),
  `--json`/`--plain` if it outputs data (OUT-3, OUT-4).
- **Anything destructive:** confirm by severity (ARG-10), `-f/--force` and
  `-n/--dry-run` (ARG-6), `--confirm=<name>` for severe actions, never
  require a prompt (ARG-9).
- **Prompts:** only when stdin is a TTY (INT-1), honor `--no-input` (INT-2),
  no echo for passwords (INT-3).
- **Secrets:** never from flags (ARG-14) or env vars (ENV-8); use
  `--password-file`, stdin, or a secret store.
- **Long operations:** print something within 100 ms (ROB-2), show progress
  (ROB-3), no animation when not a TTY (OUT-11), timeouts (ROB-5), Ctrl-C
  exits fast (SIG-1).
- **Config:** flags > env > project config > user config > system config
  (CFG-4), XDG paths (CFG-2).

## Audit mode

Compare the code, `--help` output, or README against every section of
`references/guidelines.md`. Judge only what the material shows. Mark a rule
not applicable (➖) when the program cannot be judged on it, for example
analytics in a tool that makes no network calls.

Rank findings by user impact. Broken exit codes, output on the wrong stream,
secrets in flags, and prompts that hang in CI hurt every user and every
script. A missing man page does not.

Report format:

```markdown
## CLI Guidelines Audit: <tool name>

### Summary
✅ N followed  ⚠️ N partial  ❌ N missing  ➖ N not applicable

### The Basics
| ID | Rule | Status | Finding |
| --- | --- | --- | --- |
| BAS-2 | Exit codes | ❌ | Returns 0 after a failed upload (cli.py:88) |

### <Next section>
...

### Priority fixes
**High** (breaks scripts, leaks secrets, or hangs):
- **BAS-4** Errors printed to stdout. Fix:
  <code in the user's language>

**Medium** (hurts usability):
- ...

**Low** (polish):
- ...
```

Rules for the audit:

- Cite a file and line, or quote the help text, for each ❌ and ⚠️.
- Give a code fix for every High item.
- Skip sections that do not apply as a whole (for example, Subcommands for a
  single-command tool) with a one-line note, not a table of ➖.

## Related skills

For Node.js CLIs, `nodejs-cli-best-practices` adds npm packaging, Node
package choices, and Node-specific testing. Use both if both are installed:
this skill for interface design, that one for the Node ecosystem.

## Attribution

Adapted from the *Command Line Interface Guidelines* by Aanand Prasad, Ben
Firshman, Carl Tashian, and Eva Parish (<https://clig.dev>), licensed under
CC BY-SA 4.0. This skill is a condensed adaptation and is shared under the
same license. See `LICENSE`.
