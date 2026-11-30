---
name: just-cli
description: Writes and runs justfiles with just, the project command runner. Use when discovering recipes, passing arguments, setting up local tasks, or deciding which Makefile targets to migrate.
compatibility: Running recipes requires just, the shell selected by the justfile, and the programs each recipe invokes. The bundled templates use a POSIX shell.
---

# just CLI

`just` runs named project commands called *recipes*. A `justfile` stores their
commands, parameters, dependencies, and descriptions. Use it to give developers
and CI the same entry points for tasks such as testing, linting, or starting
services. Keep Make rules for artifacts whose timestamps determine what to
rebuild. A just recipe can call the existing build system. [Just manual](https://just.systems/man/en/)

## Install

Choose one installation method for the host, then run `just --version`. If the
project pins a version, use that version when writing or checking its recipes.

| Environment                                                     | Command                                  |
| --------------------------------------------------------------- | ---------------------------------------- |
| Fedora                                                          | `sudo dnf install just`                  |
| Debian 13 or Ubuntu 24.04 and later, with the package available | `sudo apt install just`                  |
| Homebrew                                                        | `brew install just`                      |
| Windows                                                         | `winget install --id Casey.Just --exact` |
| Rust toolchain                                                  | `cargo install --locked just`            |
| uv                                                              | `uv tool install rust-just`              |

On Windows, install a POSIX shell for the bundled templates or write recipes
for an available shell such as PowerShell. For other package managers and
prebuilt binaries, see the [package list](https://just.systems/man/en/packages.html)
and [upstream releases](https://github.com/casey/just/releases).

## Work in an existing project

1. Run `just --list` in the project. Discovery starts in the current directory
   and walks upward. Recipes normally run in the directory containing the
   selected justfile. A nested justfile can therefore change the available tasks.
2. Inspect a recipe with `just --show test` and its dependencies with
   `just --show NAME`. Preview recipe lines with `just --dry-run test`.
   Substitute a name from the project's list.
3. Run the recipe with its arguments, for example `just test './tests/My Project.Tests'`.
   Bare `just` normally runs the first recipe. Use `--list` for discovery.

## Create or migrate a justfile

From the project root, use `just --init` to generate a starter, or copy one
of these templates into a new project's root as `justfile`. Both templates
list the available recipes when invoked without arguments.

- [Git project starter](assets/starter/justfile) provides `status` and a
  parameterized whitespace check for staged and unstaged changes.
- [Compose and .NET](assets/compose-dotnet/justfile) provides `build`, `up`,
  `down`, `clean`, and `test`. Set the default test project to match the repository.
  The `clean` recipe asks before removing Compose volumes.

Use the [Make comparison and migration example](references/make-vs-just.md)
to decide which targets to port. Use the [command and recipe reference](references/commands.md)
for arguments, shells, dotenv, and repositories with multiple justfiles.

## Validate

Run `just --list` to check parsing and descriptions. Run `just --show NAME`
and `just --dry-run NAME` for each changed recipe, supplying required arguments.
Exercise the intended task in a suitable project. For a recipe accepting a
path, include a path with spaces and verify the underlying tool receives one
argument. Check the project's actual result and exit status.
