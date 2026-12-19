---
name: ruff-lsp
description: Resolves Ruff diagnostics and lints or formats Python with the ruff CLI, and troubleshoots the ruff language server (ruff server). Use when Ruff reports a violation after an edit, when asked to lint, format, sort imports or add noqa comments in Python or Jupyter files, or when Ruff diagnostics are missing or differ from the command line. Not for type errors.
compatibility: Requires ruff 0.5.3 or later on PATH.
---

# Ruff

## Workflow

The plugin runs `ruff server`, which reports diagnostics for `.py` and `.pyi`
files after each edit. Its code actions and formatting are editor requests, so
apply fixes with the CLI. Run commands from the project root and pass only the
files you changed.

Use the project's Ruff if it pins one (`uv run ruff`), otherwise `ruff`.

1. See what is wrong. `--no-fix` keeps a `fix = true` config from editing files.

   ```sh
   ruff check --no-fix --force-exclude path/to/file.py
   ruff rule F401   # what a rule means and whether it has a fix
   ```

2. Preview the fixes, then apply them.

   ```sh
   ruff check --diff --force-exclude path/to/file.py
   ruff check --fix --force-exclude path/to/file.py
   ```

3. Fix what remains by hand. `--unsafe-fixes` can change behavior or remove
   comments: read its `--diff` first.

4. Format, if the project uses the Ruff formatter. Check for a `[format]` or
   `[tool.ruff.format]` table or a `ruff format` hook; do not reformat a
   project that uses another formatter.

   ```sh
   ruff format --force-exclude path/to/file.py
   ```

`--force-exclude` applies the project's exclude list to files named on the
command line.

| Task | Command |
| --- | --- |
| Sort imports only | `ruff check --select I --fix FILE` |
| Lint a notebook | `ruff check --no-fix notebook.ipynb` |
| Format some lines | `ruff format --range=10-20 FILE` |
| Show the settings in effect | `ruff check --show-settings FILE` |

## Suppressing a diagnostic

Fix the code first. Suppress only a false positive or a deliberate choice, name
the rule, and say why. Ask the user before disabling a rule in the config.

```python
import os  # noqa: F401  (re-exported for plugins)
```

A file-wide suppression is `# ruff: noqa: F401`. Do not use a bare `# noqa`.
`ruff check --add-noqa` suppresses every current violation; run it only when
the user asks for that.

## Server problems

| Symptom | Check |
| --- | --- |
| No diagnostics | `command -v ruff`; the file is `.py` or `.pyi` and is not excluded; no other Python language server is enabled |
| Differs from `uv run ruff check` | Compare `ruff --version` with `uv run ruff --version` |
| Stale after a config change | Run the CLI, which reads the config on each run; restart the session to reload the server |

The server does not type check or provide navigation. Use the project's type
checker from the command line, such as `uv run ty check`. The Ruff docs suggest
the [ty language server](https://docs.astral.sh/ty/features/language-server/)
for navigation, but Claude Code runs one language server per file extension.

## Validation

`ruff check --no-fix` passes on the changed files, `ruff format --check` passes
if the project uses the Ruff formatter, and any new `noqa` names a rule and a
reason.

## References

- [Editor integration](https://docs.astral.sh/ruff/editors/) and
  [server settings](https://docs.astral.sh/ruff/editors/settings/)
- [Rules](https://docs.astral.sh/ruff/rules/)
