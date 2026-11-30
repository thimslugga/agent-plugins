# GNU Make and just

Choose GNU Make for a build graph where the modification times of files
determine which artifacts to rebuild. Choose just for named actions people
invoke, such as starting a service or testing one project. Projects can use
both by exposing a `build` recipe that runs `make`.

| Feature            | GNU Make                                                                                                       | just                                                                                          |
| ------------------ | -------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------- |
| File dependencies  | Targets and prerequisites drive incremental builds.                                                            | Recipe dependencies order tasks. By default, a same-named file does not suppress a recipe.    |
| Task targets       | Declare command targets `.PHONY` to avoid file-name collisions.                                                | Recipe names need no phony declaration.                                                       |
| Arguments          | Pass variable overrides, e.g. `make test PROJECT=tests/App`. Additional bare words are goals.                  | Declare recipe parameters and defaults, then run `just test tests/App`.                       |
| Shell              | On Unix, defaults to `/bin/sh`. Set `SHELL` and optionally `.SHELLFLAGS`.                                      | Defaults to `sh -cu`. Configure the interpreter and arguments with `set shell`.               |
| Working directory  | Starts in the invocation directory. `make -C dir` changes directory.                                           | Finds a justfile upward. Recipes normally run from its directory.                             |
| Failure            | Stops on an unignored recipe failure. A leading `-` ignores a line's failure. `-k` continues independent work. | Stops on an unignored recipe failure. A leading `-` ignores a line's failure.                 |
| Recipe indentation | A tab by default. GNU Make can change the prefix with `.RECIPEPREFIX`.                                         | Indent recipe bodies consistently with spaces or tabs.                                        |
| Preview            | `make -n` or `make --dry-run`. Exceptions include recursive Make lines.                                        | `just -n` or `just --dry-run`.                                                                |
| Discovery          | Projects commonly supply a `help` target.                                                                      | `just --list` shows public recipes and their doc comments.                                    |
| Environment files  | Supply variables through the environment or include a Make-compatible file and export its values.              | Configure dotenv loading, for example with `set dotenv-load`.                                 |
| Availability       | Common on Unix development systems. GNU Make also supports Windows.                                            | Available for Linux, macOS, and Windows. Recipe commands and shell syntax must suit the host. |

See the [just manual](https://just.systems/man/en/), [GNU Make recipe errors](https://www.gnu.org/software/make/manual/html_node/Errors.html),
[dry-run behavior](https://www.gnu.org/software/make/manual/html_node/Instead-of-Execution.html), and
[shell selection](https://www.gnu.org/software/make/manual/html_node/Choosing-the-Shell.html).

## Same workflow in both tools

These two definitions build Compose images and test a selectable .NET project.
The Makefile recipe lines start with literal tabs.

```makefile
.PHONY: build test
PROJECT ?= ./tests/MyProject.Tests
export PROJECT

build:
	docker compose build

test:
	dotnet test "$$PROJECT"
```

```just
set positional-arguments

build:
    docker compose build

test project="./tests/MyProject.Tests":
    dotnet test "$1"
```

Run `make test PROJECT='tests/My Project.Tests'` or
`just test 'tests/My Project.Tests'`. Both pass the path as one argument.
The [full Compose and .NET template](../assets/compose-dotnet/justfile) also
starts services, stops them, and offers an explicit volume-removal recipe.
