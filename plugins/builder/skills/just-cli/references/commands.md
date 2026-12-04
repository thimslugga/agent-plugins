# Commands and recipe patterns

## CLI lookup

Run these in the project. Replace `test` and `backend` with names from its justfile.

| Command                                   | Use                                                         |
| ----------------------------------------- | ----------------------------------------------------------- |
| `just --help` / `just --version`          | Check options available in the installed release.           |
| `just --init`                             | Generate a starter justfile in the project root.            |
| `just --list` / `just --summary`          | Show public recipes with descriptions, or just their names. |
| `just --show test`                        | Read one recipe's declaration and body.                     |
| `just --dry-run test`                     | Preview recipe lines and dependencies.                      |
| `just test 'tests/My Project.Tests'`      | Pass a single argument containing a space.                  |
| `just --justfile backend/justfile --list` | Inspect a specific justfile from the root.                  |
| `just --list backend`                     | List a declared module named `backend`.                     |
| `just --set configuration Release build`  | Override the build configuration declared below.            |
| `just --dump`                             | Print the parsed justfile for inspection.                   |

## Arguments, variables, and dependencies

```just
set positional-arguments

export configuration := "Debug"

# Run the selected test project
test project="./tests/MyProject.Tests":
    dotnet test "$1"

# Build before testing
verify: build (test "./tests/MyProject.Tests")

build:
    dotnet build --configuration "$configuration"
```

In a POSIX shell recipe, `set positional-arguments` passes parameters to the
shell. Use `"$1"` for one parameter, or `"$@"` to forward a variadic parameter
(for example, `compose +args:` with body `docker compose "$@"`). This preserves
spaces and literal shell characters. `{{expression}}` interpolates text into
the command before the shell parses it. Use it for controlled values such as
a project-defined constant. [Recipe parameters](https://just.systems/man/en/recipe-parameters.html)
and [positional arguments](https://just.systems/man/en/positional-arguments.html)

A dependency precedes the recipe body. Shared dependencies with the same
arguments normally run once per invocation. A comment immediately above a
recipe supplies its description in `just --list`.

## Shell, directory, and environment

- Each ordinary recipe line starts a fresh shell. To keep a directory change
  for one command, use `cd backend && command` on one line. Use a shebang
  recipe for a multi-line script that needs shared variables or shell state.
- The default shell is `sh -cu`. Select Bash with
  `set shell := ["bash", "-eu", "-o", "pipefail", "-c"]` when recipes use Bash
  syntax. On Windows choose a shell installed on the host and use its syntax.
  [Shell configuration](https://just.systems/man/en/shell.html)
- Enable optional dotenv loading with `set dotenv-load`. This searches for
  `.env` from the working directory upward. Use `set dotenv-path := ".env.local"`
  for a specific file. Loaded values are environment variables, for example
  `"$PORT"` in a POSIX shell. [Dotenv settings](https://just.systems/man/en/dotenv-settings.html)
- Relative paths normally resolve from the justfile directory. Use
  `invocation_directory()` if a recipe needs the directory where the caller
  invoked `just`. [Working directory](https://just.systems/man/en/working-directory.html)

## Multiple justfiles in practice

Baserow keeps Compose orchestration at the root, Python/Django tasks under
`backend/`, and Node/Nuxt tasks under `web-frontend/`. Its root recipes expose
shortcuts such as `just b test` and `just f lint`. Those names belong to Baserow.
For another repository, inspect its own `just --list`. To inspect a nested
justfile directly, run `just --list` from that directory. [Baserow command reference](https://baserow.io/docs/development/justfile)
