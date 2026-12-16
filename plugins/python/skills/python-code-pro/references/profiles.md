# Profiles: project vs one-off script

Repository conventions and CI commands take precedence. For a new project, the bundled standard has two profiles. `scripts/check.sh` and `scripts/format.sh`
take `--script` for the relaxed one; the default is the project profile.

## Project profile (default)

For anything with a `pyproject.toml`, dependencies, or tests:

- Full rule set from `assets/pyproject.toml` (ruff `select`, no relaxations
  beyond its `per-file-ignores`).
- **ty** with all rules at error severity. Use Pyrefly (strict preset) or mypy for repositories that select them, or explicitly with `scripts/check.sh --pyrefly` or `--mypy`.
- Google-style docstrings on public modules, classes, and functions (`D`).
- Full annotations on every function (`ANN`).
- Pytest discovers tests in the source directory, `test/`, and `tests/`. Source coverage gate at 90% (`--cov-fail-under=90`).
- `print` banned outside `**/cli.py` (`T201`); libraries log.

## Script profile (`--script`)

For single-file tools (`scripts/new-script.sh` output and the like) — stdlib
preferred, third-party only with the user's go-ahead (see SKILL.md). Relaxes
what is noise at this size:

- The bundled Ruff script settings relax `D` (docstrings), `ANN` (annotations), and `T201` (print). Local Ruff settings take precedence.
- Both helpers use the bundled Ruff profile when the target has no project Ruff settings.
- With `--script`, select `--ty`, `--pyrefly`, or `--mypy` to request type checking explicitly.
- Still enforced: everything else — pyflakes, bugbear, bandit (`S`),
  blind-except (`BLE`), exception style (`EM`, `TRY`), logging format
  (`G`, `LOG`), pathlib (`PTH`), pyupgrade (`UP`), simplification (`SIM`).

A module docstring is still expected even in the script profile — it costs
one line and `argparse` reuses it as `--help` text.

## When Python at all

Shell stays the default for glue under ~100 lines (see `shell-script-pro`).
Reach for Python when the script needs real data structures, error handling
beyond exit codes, or is growing past that size — port it rather than
stretching bash past what it is good at.
