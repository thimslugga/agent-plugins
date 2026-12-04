# Text checks and hook integration

## Text and data

| Target | Check | Repair |
| --- | --- | --- |
| SQL | `sqlfluff lint --dialect postgres sql/` | `sqlfluff fix --dialect postgres sql/` |
| Markdown | `rumdl check docs/` | `rumdl fmt docs/` |
| Prose style | `vale sync`, then `vale docs README.md` | Rewrite by hand; Vale has no fix mode. |
| Secrets | `kingfisher scan . --no-validate --redact --no-update-check` | Rotate the secret, then remove it. |
| File names | `ls-lint` | Rename with `git mv` and update references. |
| Spelling | `typos` | `typos --write-changes` |
| EditorConfig | `editorconfig-checker` | Correct the reported files or conflicting formatting policy. |
| TOML | `tombi lint` and `tombi format --check` | `tombi format` |
| Dotenv | `dotenv-linter check` | `dotenv-linter fix` |
| XML | `xmllint --noout file.xml` | No formatter selected; edit manually. |
| License headers | The project's header checker, in check mode | The same tool's add/fix mode. |
| Links | `lychee --no-progress '**/*.md'` | Correct or remove the reported links. |
| Renovate | `renovate-config-validator --strict` | Correct the reported configuration. |

Choose the SQL dialect and templater for the project, not the example's Postgres
dialect by default. Prefer `dialect` in `.sqlfluff` over a CLI flag so hooks and
CI agree. Use dbt integration where applicable.
Review spelling changes to identifiers and product names before accepting them.
Keep narrow dictionaries for intentional words.
`xmllint` is part of libxml2, not a language package, so report it as blocked when
absent. `--noout` only checks well-formedness. Add `--schema`, `--relaxng`, or
`--dtdvalid` where the project has one. Dotenv files can hold secrets: report
diagnostics by key name and never print values. Lychee is networked and
rate-limited, so keep it out of per-commit hooks, cache results, and treat
timeouts as blocked rather than as broken links. `renovate-config-validator`
ships with the `renovate` package. Run it on the configuration the repository
actually uses (`renovate.json`, `.github/renovate.json5`, or a `package.json`
key). There is no single standard license-header tool: find the one the project
configures (for example hawkeye or addlicense) before proposing one, and do not
add headers to generated, vendored, or third-party files.
Vale reads `.vale.ini`. Install the AI-tells style with `Packages = ai-tells` and
`BasedOnStyles = ai-tells` under `[*.md]`, then run `vale sync` once. Pin a release
URL instead of the bare package name when reproducibility matters. `vale sync`
downloads packages, so report it as blocked when offline. All rules default to
`error`, and some are broad (for example `EmptyPadding` and `NegatedObject`). Tune
`MinAlertLevel` or disable noisy rules per domain instead of rewriting good prose
to satisfy them. A hit is a style signal, not proof of who wrote the text. Apply
it to prose the project owns, not changelogs, quotations, or vendored docs. Commit
messages use the separate `ai-tells-commits` style and a `commit-msg` hook.

Kingfisher validates findings against provider APIs by default, which sends the
candidate secret to third parties. Pass `--no-validate` for reviews and CI unless
live validation is explicitly authorized, and always pass `--redact` so reports
never contain secret values. It scans Git history by default; use
`--git-history none` for the working tree only, and `--staged` for pre-commit.
`scan` exits `200` when it finds secrets and `205` when validated secrets are
present, so those codes are findings, not tool errors. Do not run
`kingfisher revoke` without being asked. Deleting a committed secret does not
remove it from history; report that it needs rotation. Check Kingfisher's
baseline documentation before suppressing known findings, and never baseline a
live secret to pass.

ls-lint reads `.ls-lint.yml`, which maps path globs to naming rules (`kebab-case`,
`camelCase`, `PascalCase`, `regex:`, `exists:`) per extension, plus an `ignore:`
list. It checks names only, not contents. Ignore dependency and generated
directories, and check `ls-lint --help` for the installed version's options.

Align EditorConfig indentation and final-newline rules with language formatters.
For Tombi, retain schemas and project configuration as well as format checks.

Sources: [SQLFluff](https://docs.sqlfluff.com/),
[rumdl](https://github.com/rvben/rumdl), [typos](https://github.com/crate-ci/typos),
[editorconfig-checker](https://github.com/editorconfig-checker/editorconfig-checker),
[Tombi CLI](https://tombi-toml.github.io/tombi/docs/cli/),
[Vale](https://vale.sh/), [vale-ai-tells](https://github.com/tbhb/vale-ai-tells),
[Kingfisher](https://github.com/mongodb/kingfisher),
[ls-lint](https://github.com/loeffel-io/ls-lint),
[dotenv-linter](https://dotenv-linter.github.io/), [lychee](https://lychee.cli.rs/),
[Renovate config validation](https://docs.renovatebot.com/config-validation/),
[xmllint](https://gnome.pages.gitlab.gnome.org/libxml2/xmllint.html).

## Pre-commit

Adapt [the local-hook example](../assets/pre-commit-config.yaml).
It uses installed, project-pinned tools rather than remote hook revisions.
It intentionally covers a small mixed-language project. Add specialized hooks
only for files present, with the commands in the other references.
The example checks formatting without writes. For requested automatic fixes,
switch individual hooks to their documented repair commands.

The Python, Go, and Oxc example hooks run project-wide with
`pass_filenames: false`. Their filters include source, configuration, and
dependency files, so a config-only commit checks the affected source tree.
Adapt triggers to custom configuration names, shared configs, and workspace
lockfiles. For monorepos, select the correct package working directory.
For other filename-based hooks, add a separate project-wide config-change hook
when their configuration can change independently of the checked source files.
Do not pass a config filename as a substitute for the affected source tree.
Keep slow builds, sanitizers, and environment-sensitive
checks in CI or explicit commands rather than running them for every commit.
Shell hooks must include extensionless scripts through file-type detection.
The example lets shebangs select the shell dialect. For known POSIX groups,
use a separate ShellCheck hook with `-s sh`.

For remote hooks, verify the repository's `.pre-commit-hooks.yaml`, hook ID,
version compatibility, and a real release revision before adding the entry.
Do not commit `rev: v0.0.0` placeholders. `pre-commit autoupdate` refreshes
remote revisions; it does not pin binaries used by `repo: local` hooks.
Pin local tools in the project's package manager, lockfile, or tool manifest.
Use the same tools and configuration in CI.

When hook setup is requested, prepare the configuration before installation:

```bash
pre-commit validate-config .pre-commit-config.yaml
pre-commit run --all-files
```

Run `pre-commit autoupdate` when updating remote hook revisions is in scope.
Review the resulting changes and run the hooks after updating.
Report skipped hooks and missing dependencies. Do not mask failures with
`|| true` or describe a hook with no matched files as coverage of that language.

Source: [pre-commit](https://pre-commit.com/).
