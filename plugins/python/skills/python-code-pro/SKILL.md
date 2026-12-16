---
name: python-code-pro
description: >-
  Writes, edits, and reviews Python code using the target repository’s standards. Provides Ruff, ty, pytest, and standalone-script defaults when establishing a new project. Supports Pyrefly and mypy as alternatives.
compatibility: "Helpers require Bash, Python 3.11+ and Ruff on PATH. Type checks require the selected checker on PATH (ty, Pyrefly, or mypy)."
---

# Python Code Pro

## Follow the repository first

**Existing codebase standards always take precedence over this skill’s defaults, generic best practices, and external style guides.** Before editing or reviewing, read the repository and directory instructions, inspect its configuration and CI commands, and find a nearby implementation and test that solve a similar problem.

Keep the change in the established module or layer. Reuse existing APIs, helpers, and dependencies before introducing an abstraction or package. Follow the project’s Python version, naming, formatter, import order, type checker, and test layout. For example, a repository that uses Black and mypy should continue to use its Black and mypy commands. Apply the defaults below where the repository leaves a decision open.

## Workflow

1. **Choose the project or script workflow.**
   - Existing project: use its documented development environment, lockfile, and check commands. For a review, use the read-only variants.
   - New project: `scripts/init-config.py` installs the bundled settings. The default layout uses `src/<package>/` with tests in `test/`, `tests/`, or alongside the source. Set `--src-dir` for a different source root. The template declares ty in the development group, and Pyrefly and mypy in optional groups. All three have settings in `pyproject.toml`. With uv, use `uv lock` and commit the lockfile.
   - New one-off script: `scripts/new-script.sh` scaffolds a CLI and script profile. Use `--no-config` when adding it to a repository that already specifies its tooling. The script defaults relax Ruff’s D, ANN, and T201 rules. Prefer the standard library and dependencies already available in the target project.
2. **Apply the project’s coding conventions.** The bundled project profile uses `from __future__ import annotations`;
   `pathlib.Path` over `os.path` (banned); type hints on all public
   functions (project); Google-style docstrings on public modules, classes,
   functions (project); logging, not `print` — libraries never print,
   CLIs may (`**/cli.py`); no f-strings or `.format()` in log calls (`G`);
   no bare or blind `except` (`BLE`) — catch specific exceptions; raise with
   intention (`EM`, `TRY` — no string-literal messages, no
   `raise X from None` abuse); timezone-aware datetimes (`DTZ`); modern
   syntax for 3.12+ (`UP`); complexity ≤ 12; no commented-out code (`ERA`).
   Docstrings document parameters, return values, and raised exceptions, with
   examples for complex functions. Comments explain *why*, never *what* — no
   tautological comments, and never leak the prompt or a file overview into
   comments. Follow `references/naming.md` (naming conventions),
   `references/design.md` (function/class design, error handling), and
   `references/frameworks.md` when working inside a framework (its idioms
   layer on top of PEP 8).
   argparse CLIs with `--help`; `main() -> int` + `sys.exit(main())`;
   stdout is the script's real output, diagnostics go to stderr via logging.
3. **Lint.** Run the repository’s lint command. For the bundled profile use `scripts/check.sh`. Fix every finding. In the bundled profile, write a justified suppression as
   `# noqa: RULE  # <reason>` with a real reason; blanket `noqa` is banned
   (`PGH`). Never invent a rule code — look it up in the ruff docs.
4. **Format.** Use the repository’s formatter and scope it to the edited files. The bundled Ruff workflow uses `scripts/format.sh`.
5. **Typecheck.** Use the checker and command required by the repository. The bundled `scripts/check.sh` uses the nearest ty, Pyrefly, or mypy configuration for each target. At the same level it prefers ty, then Pyrefly, then mypy, and uses the first one that is installed. With neither configuration, auto mode reports a skip. A failed check is reported by the checker that ran. Use `--ty`, `--pyrefly`, or `--mypy` to select one explicitly. Use `--no-typecheck` when running a separate project typing command.
6. **Test.** Run the project’s test command. For the bundled profile, run pytest from the project root. The template collects from
   the source directory, `test/`, and `tests/`, with a 90% gate on application source.
   Scripts: smoke-run with representative inputs, including `--help` and
   failure cases (missing args, bad paths).
7. **Report** per the Output Contract.

### Review mode

When reviewing code, run the repository’s read-only checks or use `scripts/check.sh` for the bundled profile. Evaluate findings against local requirements and report
findings ordered by severity (correctness/safety first, then typing, then
style), each with a `file:line` reference and the concrete fix. Do not edit
the files. If the code is vendored third-party, say so and don't apply the
standard to it.

## Output Contract

- Path(s) of every file created or changed.
- Project lint result: clean, or each remaining rule listed with its
  justification.
- Formatter used and files checked or formatted.
- Type checker and command used, outcome, and any check skipped.
- Typing and documentation findings against repository conventions.
- Error handling: no bare excepts; failure paths return/exit non-zero.
- Security: no hardcoded secrets; no secrets, tokens, PII, or key-bearing
  URLs in logs or output.
- Testing: smoke-run cases covered; project test and coverage results.
- Short changelog: what changed and what it was tested with.

## Tooling

- `ruff check` — lint under the curated rule set (`pyproject.toml`).
- `ruff format` — the formatter; never fight it.
- `ruff rule <CODE>` — look up what a rule means before suppressing it.
- `ty check` — default project checker in the template, with all rules at error severity.
- `scripts/check.sh --pyrefly` — use Pyrefly (strict preset). With the project template, `uv sync --group pyrefly` installs it.
- `scripts/check.sh --mypy` — use the mypy alternative. With the project template, `uv sync --group mypy` installs that group.
- `pytest` (+ `pytest-cov`, `--cov-fail-under=90`) — tests.
- `uv` — dependency and tool management (`uv tool install ruff`).
- `uv lock` — reproducible builds; commit `uv.lock`, refresh it to pick up
  security fixes.
- `pre-commit` — the deterministic gate: `assets/pre-commit-config.yaml`
  runs the same ruff check the skill runs (`pre-commit install`).
- `assets/pyproject-script.toml` — slim config for one-off scripts, written
  by `scripts/new-script.sh`; same ruff select as the project template, D/ANN/T201
  relaxed, plus ty, Pyrefly, and mypy settings for scripts.
- `assets/.editorconfig` — editor whitespace/indent defaults, installed by
  `scripts/init-config.py`.
- `assets/pyrightconfig.json` — editor settings for Pylance or Pyright when scaffolding a new project.

## Operating Rules

1. Run the repository’s required checks before calling the change complete. Report any outstanding findings.
2. Use the repository’s formatter and check the final diff for unrelated formatting changes.
3. Match nearby code. Use the skill’s reference guides for questions the repository leaves open.
4. Never invent a ruff rule code — check `ruff rule` / the docs.
5. Prefer the standard library for standalone scripts. In an existing project, reuse its dependencies and follow its dependency policy.
6. Security: never hardcode secrets, API keys, or passwords — use environment
   variables or a secrets manager, keep `.env` out of git. Never log secrets,
   tokens, PII, or URLs containing keys. Validate and sanitize external
   inputs.
7. Never silently swallow exceptions — log or re-raise. Use `with` for
   resource management. Prefer exceptions over error codes.
8. Keep this file's core stable; profile-specific or lengthy guidance belongs
   in `references/`.

## Sources

- The Zen of Python (PEP 20) — https://peps.python.org/pep-0020/
- PEP 8 — https://peps.python.org/pep-0008/
- Google Python Style Guide — https://google.github.io/styleguide/pyguide.html
- uv - https://docs.astral.sh/uv/
- Ruff — https://docs.astral.sh/ruff/ ; rules — https://docs.astral.sh/ruff/rules/
- ty — https://docs.astral.sh/ty/ ; configuration — https://docs.astral.sh/ty/reference/configuration/
- [Pyrefly configuration and project discovery](https://pyrefly.org/en/docs/configuration/)
- mypy — https://mypy.readthedocs.io/
- pyright - https://github.com/Microsoft/pyright
- pycodestyle - https://pycodestyle.pycqa.org/en/latest/
- Rope - https://github.com/python-rope/rope
- Mccabe - https://github.com/PyCQA/mccabe
- Bandit - https://bandit.readthedocs.io/en/latest/index.html
- IceCream - https://github.com/gruns/icecream
- pytest - https://github.com/pytest-dev/pytest
- pytest-asyncio - https://github.com/pytest-dev/pytest-asyncio
- pytest-cov - https://github.com/pytest-dev/pytest-cov
- pytest-mock - https://github.com/pytest-dev/pytest-mock
- nox - https://github.com/wntrblm/nox
- tox - https://github.com/tox-dev/tox
