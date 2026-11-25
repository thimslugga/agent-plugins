---
name: rumdl
description: >-
  Lint and format Markdown with rumdl. Use when checking or fixing Markdown,
  configuring rumdl rules or flavors, migrating from markdownlint, or setting up
  rumdl in pre-commit or CI.
---

# rumdl

Use the project's pinned rumdl version when available. Check it with
`rumdl --version`. For a one-off run, use `uvx rumdl check .`. For a persistent
install, use `uv tool install rumdl`, `brew install rumdl`, or `cargo install rumdl`.
See the [installation guide](https://rumdl.dev/getting-started/installation/) for
other platforms and package managers.

## Check, preview, and fix

Start with the affected files or directories. Use `rumdl check .` for a recursive
project-wide check.

```bash
rumdl check README.md docs/
rumdl check --diff README.md
rumdl check --fix README.md
rumdl fmt --check README.md
rumdl fmt README.md
```

- `check` reports violations. Exit `0` means no violations met the failure
  threshold, `1` means violations met it, and `2` means a usage, configuration,
  or runtime error. The default `--fail-on any` includes info-level findings.
  `--deny-config-warnings` makes configuration warnings fail with exit `2`.
  A run that checks zero files can also exit `0`. Read the file-count or
  filtering message before treating a run as clean.
- `check --diff` previews fixes without rewriting files. `check --fix` applies
  available fixes and reports any remaining violations. Use `--fixable MD009,MD012`
  to limit which rules can change content.
- `fmt` applies fixes and can exit `0` with lint findings still present.
  `fmt --diff` previews formatting and `fmt --check` exits `1` when formatting
  would change files. Run `check` for lint coverage. Review the diff for changes
  to rendering, links, or examples, then re-run the original check.

## Select rules

The default rule set excludes opt-in rules such as `MD060` (table formatting).
Use `--enable` for an explicit base set, `--extend-enable` to add to the current
set, and `--disable` to remove rules. Disables win over enables. Use
`--extend-disable` to add to the configured list of disabled rules.

```bash
rumdl rule
rumdl explain MD013
rumdl check --enable MD009,MD012 README.md
rumdl check --extend-enable MD060 README.md
```

## Configure the project

Inspect the current directory's config with `rumdl config file` and
`rumdl config --no-defaults`. Use `rumdl init` to create a project config.
Native config uses `.rumdl.toml`, `rumdl.toml`, or the `[tool.rumdl]` namespace
in `pyproject.toml`. In `pyproject.toml`, prefix each table below with
`tool.rumdl.`, for example `[tool.rumdl.MD013]`.

```toml
[global]
exclude = ["generated/**"]

[MD013]
line-length = 100

[per-file-flavor]
"docs/**/*.md" = "mkdocs"
"**/*.mdx" = "mdx"
```

- With Git project auto-discovery, a file uses the nearest config. A nested
  config inherits only when it declares a top-level `extends` path. Use
  `--config <file>` to apply one config to the whole run, or an inline override
  like `--config 'MD013.line-length = 100'` to try a setting for one run.
- Directory scans respect ignore files by default. Explicitly named files bypass
  `.gitignore` and `.markdownlintignore`, but configured `exclude` patterns still
  apply. Check which filter excluded a file before changing project settings.
- Use the flavor that matches the renderer when framework syntax triggers
  findings. Set `[global] flavor` for the project, `[per-file-flavor]` for mixed
  trees, or `--flavor mkdocs` for a one-off run. Rumdl can infer flavors from
  filenames such as `.mdx` and `.qmd`.
- For an intentional exception, use a narrow `[per-file-ignores]` pattern or a
  directive such as `<!-- rumdl-disable-next-line MD013 -->` on the preceding
  line. Existing `markdownlint-` directives are supported.

## Migrate from markdownlint

Rumdl can discover common markdownlint JSON, JSONC, and YAML configurations.
Preview a native conversion with `rumdl import --dry-run .markdownlint.jsonc`
using the actual source path. To write it, remove `--dry-run` and use
`--output .rumdl.toml` after checking for existing settings. Compare diagnostics
on representative files before replacing the old integration, especially when
it uses custom rules or flavor-specific syntax.

## Stdin, structured output, and CI

```bash
rumdl check --stdin-filename docs/guide.md - < draft.md
rumdl fmt --silent - < draft.md
rumdl check --output-format json docs/
rumdl check --output-format github .
```

- `--stdin-filename` gives stdin a project path for diagnostics and applicable
  file settings. `fmt --silent -` emits formatted Markdown on stdout.
- For pre-commit, pin a release of [rumdl-pre-commit](https://github.com/rvben/rumdl-pre-commit).
  `rumdl` lints, `rumdl` with `args: [--fix]` applies lint fixes, and `rumdl-fmt`
  formats files in place. For GitHub Actions, `rvben/rumdl@v0` checks by default.
- Fenced code can invoke external tools through `[code-block-tools]` when
  enabled. Use `--no-code-block-tools` to check the surrounding Markdown without
  invoking those tools, for example with an unfamiliar project config.

## Documentation

- [Source and releases](https://github.com/rvben/rumdl)
- [CLI commands](https://rumdl.dev/usage/cli/) and [output formats](https://rumdl.dev/output-formats/)
- [Global settings](https://rumdl.dev/global-settings/) and [inline directives](https://rumdl.dev/inline-configuration/)
- [Rules](https://rumdl.dev/rules/) and [Markdown flavors](https://rumdl.dev/flavors/)
- [Pre-commit](https://rumdl.dev/usage/pre-commit/) and [CI](https://rumdl.dev/usage/ci-cd/)
- [Code block tools](https://rumdl.dev/code-block-tools/)
