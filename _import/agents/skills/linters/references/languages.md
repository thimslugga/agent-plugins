# Language checks

Example paths identify the command's scope, not required directory names.
Run check commands first. Write modes belong to requested formatting or repairs.

## Python

Use Ruff for linting and formatting, and Pyrefly for strict type checking:

```bash
ruff check src tests
ruff format --check src tests
pyrefly check --preset strict
```

For repairs, run `ruff check --fix src tests`, then `ruff format src tests`.
Do not enable `--unsafe-fixes` by default.
Ruff can consolidate flake8, isort, pyupgrade, and Black roles, but its default
rules do not enable every replacement. Map existing rules before removing tools.
Enable import sorting (`I`) and upgrade rules (`UP`) where appropriate.

Add Bandit for security scanning of Python source:

```bash
bandit -r src -c pyproject.toml
```

Bandit reads `[tool.bandit]` only with the `bandit[toml]` extra; otherwise use
`.bandit` or `.bandit.yml`. Exclude test directories with `-x` or skip `B101`
there, since `assert` is expected in tests. Ruff's `S` rules port flake8-bandit,
so do not enable both over the same code without mapping the overlap. Never use
`--exit-zero` to pass. A `# nosec` needs the test ID and a reason.

For new strict typing configuration in `pyproject.toml`:

```toml
[tool.pyrefly]
preset = "strict"
project-includes = ["src", "tests"]
```

Adapt include paths, Python version, dependencies, and environment to the project.
The explicit CLI preset also selects strict defaults when configuration is absent.
Review explicit error overrides: they can still relax individual strict checks.
Pyrefly strict mode differs from mypy strict mode. Review overrides and migrated
errors instead of assuming equal coverage. Prefer Pyrefly for new setups under
this skill. Keep an existing checker until migration is requested and validated.
Do not replace it with ty based solely on speed or repeat dated beta claims.

Sources: [Ruff](https://docs.astral.sh/ruff/),
[Pyrefly configuration](https://pyrefly.org/en/docs/configuration/),
[Bandit](https://bandit.readthedocs.io/).

## Go

Use golangci-lint v2 from the Go module directory:

```bash
golangci-lint config verify
golangci-lint run ./...
gofmt -l .
```

Nonempty `gofmt -l` output indicates unformatted files, even with exit code zero.
For fixes, run gofmt on the selected Go files and rerun linting.
Use a v2 configuration, not a v1 configuration with renamed fields:

```yaml
version: "2"
linters:
  default: none
  enable:
    - staticcheck
    - gosec
    - revive
    - govet
    - ineffassign
    - unused
```

Check Go version, build tags, and platform-dependent packages.
Use [the v2 configuration reference](https://golangci-lint.run/docs/configuration/file/)
when extending or migrating a configuration.

## Shell

Determine the dialect from the shebang and project contract, including scripts
without `.sh` extensions. Do not force Bash semantics onto POSIX scripts:

```bash
shellcheck -s bash scripts/example.bash
shfmt -ln bash -i 2 -ci -bn -d scripts/example.bash
shellcheck -s sh scripts/example.sh
shfmt -ln posix -i 2 -ci -bn -d scripts/example.sh
```

For repairs, replace shfmt `-d` with `-w`. Keep `-i 2 -ci -bn` as the formatting
preference. These flags alone do not establish full Google style compliance.
For mixed-dialect hooks, let shebangs select the dialect or use separate hooks.

Check that scripts meant to be executed have the executable bit. This is what
MegaLinter's `bash-exec` verifies, and it does not analyze script contents:

```bash
test -x scripts/example.sh
```

Apply it to scripts with a shebang that are invoked directly, not to sourced
libraries. A missing bit is a failure, fixed with `chmod +x` and, on filesystems
that lose modes, `git add --chmod=+x`.

Sources: [ShellCheck](https://www.shellcheck.net/),
[shfmt](https://github.com/mvdan/sh).

## JavaScript, HTML, and CSS

Use the project's package runner and locked versions of Oxlint and Oxfmt:

```bash
oxlint src
oxfmt --check src
html-validate 'public/**/*.html'
stylelint 'src/**/*.css'
```

For fixes, use `oxlint --fix src`, then `oxfmt src`.
Check Oxfmt's installed help for format support and write behavior.
Oxlint lints and Oxfmt formats. Neither replaces TypeScript compiler checks.
Before removing ESLint, map required rules/plugins to the installed Oxlint
version. Keep ESLint for uncovered rules, including framework checks where
applicable. Avoid duplicate rule execution.
Configure Stylelint's standard or project rules explicitly. Framework templates,
CSS preprocessors, and embedded languages can require additional parsers.

Sources: [Oxlint](https://oxc.rs/docs/guide/usage/linter.html),
[Oxfmt](https://oxc.rs/docs/guide/usage/formatter.html),
[html-validate](https://html-validate.org/usage/cli.html),
[Stylelint](https://stylelint.io/user-guide/cli/).

## Rust

Run from the workspace root so every member is covered:

```bash
cargo clippy --workspace --all-targets --all-features -- -D warnings
cargo fmt --all --check
```

For repairs, run `cargo clippy --fix` (it refuses a dirty tree unless told
otherwise, so do not add `--allow-dirty` without reason), then `cargo fmt --all`.
Feature flags and targets change what compiles, so match CI. Prefer
`[lints]` tables in `Cargo.toml` over `#![allow]` attributes, and give each
`#[allow]` a reason.

## Kotlin

```bash
ktlint
```

ktlint is both linter and formatter. Repair with `ktlint -F`. Pass globs for a
narrower scope. Respect `.editorconfig`, which carries ktlint's rule settings.
Kotlin source-level analysis beyond style, such as detekt, is not part of this
setup. Keep it if the project already uses it.

## Java

```bash
checkstyle -c checkstyle.xml src
google-java-format --dry-run --set-exit-if-changed $(git ls-files '*.java')
```

Checkstyle needs a rule file. Prefer the project's own. Its bundled
`/google_checks.xml` or `/sun_checks.xml` are starting points, and the two disagree
(2- versus 4-space indent), so choose to match the formatter. google-java-format
enforces Google style; repair with `--replace`. Build-tool plugins (Maven,
Gradle) may pin different versions than the CLI, so prefer the project's wrapper.

## C\#

```bash
dotnet format --verify-no-changes
```

`dotnet format` is the formatter and style/analyzer fixer, and no separate linter
is selected. `--verify-no-changes` exits nonzero when files would change. Repair
with `dotnet format`. Restrict to `whitespace`, `style`, or `analyzers` subcommands
when the full run is too broad. Pass the solution or project when a directory has
several, and restore packages first.

## Ruby

```bash
bundle exec rubocop --force-exclusion
```

Use the project's Bundler setup so plugins (`rubocop-rails`, `rubocop-rspec`,
and so on) and versions match. Config is `.rubocop.yml`. `--force-exclusion` makes
explicitly passed files honor `Exclude`, which matters for hooks. Repair with
`-a` (safe). Do not use `-A` (unsafe) unless asked. Avoid
`--disable-uncorrectable` as a way to pass; it writes `rubocop:todo` comments.

## C and C++

Use the real compiler flags and compilation database so analysis sees the same
include paths, macros, and target as the build:

```bash
clang-tidy -p build src/example.cpp
clang-format --dry-run --Werror src/example.cpp
cppcheck --project=build/compile_commands.json \
  --enable=warning,performance,portability --error-exitcode=1
cpplint --recursive src include
```

With a `.clang-tidy` file, run clang-tidy without `--checks`: that option
overrides the file's `Checks`, it does not add to it. For an ad-hoc run, use
`--checks='-*,cert-*,bugprone-*'`. For C++ also consider `modernize-*`,
`performance-*`, and `cppcoreguidelines-*` as the project's standard allows. Check
which checks the installed LLVM version provides.

clang-format reads `.clang-format`. Its default file matching is C-centric, so
name the C++ extensions (`.cc`, `.cpp`, `.cxx`, `.hpp`) explicitly in hooks. For
formatting fixes, use `clang-format -i` on the selected files. Use the same
clang-format version as CI, since output differs across major versions.

Cppcheck provides independent evidence. Review disagreements in source context.
Set `--std` and `--language` when the compilation database does not.

cpplint enforces the Google C++ style guide and overlaps clang-format and
clang-tidy `google-*` checks. Use it when the project follows that style or
already has `CPPLINT.cfg`. Otherwise skip it rather than adding conflicting
rules. Set `--root` for header-guard checks and `--filter` in `CPPLINT.cfg`, not
in scattered `NOLINT` comments.

Build project code with `-Wall -Wextra -Werror`. Apply warning policy to owned
targets without breaking third-party builds. In a separate test build, compile
and link with `-fsanitize=address,undefined -fno-omit-frame-pointer -g` and run
the tests. Compiler success alone does not exercise a sanitizer.
Run ThreadSanitizer separately when relevant; do not combine it with ASan.

Sources: [clang-tidy](https://clang.llvm.org/extra/clang-tidy/),
[clang-format](https://clang.llvm.org/docs/ClangFormat.html),
[cppcheck](https://cppcheck.sourceforge.io/manual.html),
[cpplint](https://github.com/cpplint/cpplint),
[sanitizers](https://clang.llvm.org/docs/UsersManual.html#controlling-code-generation).

Sources for the JVM, .NET, Rust, and Ruby sections:
[Clippy](https://doc.rust-lang.org/clippy/), [rustfmt](https://rust-lang.github.io/rustfmt/),
[ktlint](https://pinterest.github.io/ktlint/), [Checkstyle](https://checkstyle.org/),
[google-java-format](https://github.com/google/google-java-format),
[dotnet format](https://learn.microsoft.com/dotnet/core/tools/dotnet-format),
[RuboCop](https://docs.rubocop.org/rubocop/).
