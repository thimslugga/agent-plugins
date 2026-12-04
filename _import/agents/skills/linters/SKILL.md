---
name: linters
description: Select, configure, and run linters, formatters, type checkers, and validation gates across application code, infrastructure, and documentation. Use for lint failures, formatting, strict Python typing, or pre-commit and CI setup.
---

# Linters

Use the tool choices below for new lint setups. For existing projects, preserve
working configuration unless the task requests migration or a demonstrated gap
requires a change. Configure only tools relevant to the repository.

## Workflow

1. Read project instructions, manifests, tool configuration, lockfiles, and CI.
   Identify relevant files, including extensionless scripts and specialized YAML.
2. Select check mode for review requests and fix mode for requested repairs.
   Start with the affected scope. Respect generated, vendored, and excluded files.
3. Resolve each selected tool's executable, effective configuration, and supported
   options. Use project-pinned dependencies. Record unavailable tools as blocked.
4. List each applicable gate with its scope, configuration, and command. Include
   gates affected by configuration or dependency changes, even without source
   changes. Use the whole package when a check needs package context.
5. For repairs, apply safe fixes first, then format. Review the diff for behavior
   changes. Run the checks again and run tests affected by semantic changes.
6. Finish only when every selected gate has a final status: passed, failed,
   blocked, or inapplicable with a reason. Report commands, scope, configuration,
   results, and changed files. Separate tool errors from source diagnostics.

Do not disable rules, broaden exclusions, add blanket ignores, or change exit
handling merely to pass. Explain narrow suppressions with the underlying reason.
Avoid unsafe fixes and broad dependency upgrades unless they are in scope.

## Tool selection

Read only the reference relevant to the current files:

| Target | Tools | Guidance |
| --- | --- | --- |
| Python | Ruff lint + format, Pyrefly strict, Bandit | [Languages](references/languages.md#python) |
| Go | golangci-lint v2, gofmt | [Languages](references/languages.md#go) |
| Bash/POSIX shell | ShellCheck, shfmt, executable-bit check | [Languages](references/languages.md#shell) |
| JavaScript/TypeScript | Oxlint, Oxfmt; ESLint for uncovered plugin rules | [Languages](references/languages.md#javascript-html-and-css) |
| HTML/CSS | html-validate, Stylelint; Oxfmt where supported | [Languages](references/languages.md#javascript-html-and-css) |
| Rust | cargo clippy, cargo fmt | [Languages](references/languages.md#rust) |
| Kotlin | ktlint | [Languages](references/languages.md#kotlin) |
| Java | Checkstyle, google-java-format | [Languages](references/languages.md#java) |
| C# | dotnet format | [Languages](references/languages.md#c) |
| Ruby | RuboCop | [Languages](references/languages.md#ruby) |
| C/C++ | clang-tidy, clang-format, cppcheck, cpplint, warnings, sanitizers | [Languages](references/languages.md#c-and-c) |
| YAML/Ansible/CloudFormation | ryl (yamllint if established) plus ansible-lint or cfn-lint | [Infrastructure](references/infrastructure.md) |
| Containerfile/Dockerfile | hadolint, dockerfmt | [Infrastructure](references/infrastructure.md) |
| Terraform | tflint, Trivy misconfiguration scanning | [Infrastructure](references/infrastructure.md) |
| Kubernetes | kubeconform, kube-linter | [Infrastructure](references/infrastructure.md) |
| GitHub Actions | actionlint, zizmor | [Infrastructure](references/infrastructure.md) |
| systemd/Quadlet | systemd-analyze verify, Quadlet generator | [Infrastructure](references/infrastructure.md) |
| RPM specs | rpmlint | [Infrastructure](references/infrastructure.md) |
| SQL | SQLFluff | [Text](references/text-and-hooks.md#text-and-data) |
| Markdown | rumdl | [Text](references/text-and-hooks.md#text-and-data) |
| Prose style | Vale with ai-tells | [Text](references/text-and-hooks.md#text-and-data) |
| Secrets | Kingfisher | [Text](references/text-and-hooks.md#text-and-data) |
| File and directory names | ls-lint | [Text](references/text-and-hooks.md#text-and-data) |
| Spelling | typos | [Text](references/text-and-hooks.md#text-and-data) |
| EditorConfig | editorconfig-checker | [Text](references/text-and-hooks.md#text-and-data) |
| TOML | Tombi | [Text](references/text-and-hooks.md#text-and-data) |
| Dotenv | dotenv-linter | [Text](references/text-and-hooks.md#text-and-data) |
| XML | xmllint | [Text](references/text-and-hooks.md#text-and-data) |
| Links | lychee | [Text](references/text-and-hooks.md#text-and-data) |
| Renovate | renovate-config-validator | [Text](references/text-and-hooks.md#text-and-data) |
| License headers | project's header checker | [Text](references/text-and-hooks.md#text-and-data) |

## Hooks and CI

For integration work, read [hook guidance](references/text-and-hooks.md#pre-commit).
Adapt the [local-hook example](assets/pre-commit-config.yaml) to the project.
It is a starting point, not a configuration to install wholesale.
Keep project checks that need package context separate from filename-based hooks.
Use check modes in CI and explicit failure policies for security scanners.
Do not install hooks or rewrite unrelated project configuration during a review.

For projects that manage tools with mise, adapt the
[mise template](assets/mise.toml) for pinned tools and lint/CI tasks. Like the
hook example, it is a starting point: keep only the tools the repository uses,
pin exact versions, and commit the lockfile.
