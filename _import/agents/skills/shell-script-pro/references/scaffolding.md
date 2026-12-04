# Bash scaffold variants

Run the generator from the project directory:

```bash
# Existing default: full executable with all helpers.
scripts/init-script.sh deploy 'Deploy the application'

# Minimal executable for a small task.
scripts/init-script.sh -t minimal check 'Check service health'

# Full executable whose helpers can also be sourced by tests.
scripts/init-script.sh -t full -s deploy 'Deploy the application'
```

Resolve `scripts/init-script.sh` relative to this skill, not the target project.
The generator never overwrites an existing file. Options precede the target;
use `--` before a target whose name begins with a dash.

| Template | Includes |
| --- | --- |
| `minimal` | Strict mode, timestamped error logging, `die`, `require_bash_version`, `-h`, and an ERR trap |
| `full` (default) | Minimal helpers plus logging levels, colors, dry-run execution, retry, config loading, variable/command/root checks, and cleanup |
| Library | Selected automatically for `.sh` files under a `lib/` directory; source-only functions without runtime settings |

The full template supplies `info`, `warn`, `debug`, `run_cmd`, `retry`,
`require_vars`, `load_config`, `is_root`, `require_root`,
`check_preconditions`, `cleanup`, `kill_children`, `__on_error`,
and `setup_colors` in addition to the core helpers.
Both templates have `setup_runtime`, `parse_args`, and `usage`.

Use the minimal template when its helpers cover the task. Use full when the
script needs the additional helpers. The `-s` option applies to either
executable template. Libraries are already sourceable; `-s` and
`-t minimal` are rejected for library targets.

## Version requirements

Both executable templates start with `require_bash_version 3 2` in `main`.
Raise that requirement before using newer Bash features. The helper takes
exactly two arguments: major and minor versions. It returns 0 when supported
or logs an error and exits 2 for an old Bash version or invalid arguments.
The check uses the Bash process actually running the script.

```bash
require_bash_version 4 3 # Before namerefs, for example.
```

See [portability](portability.md#bash-version-gates) for feature versions.
A version gate cannot protect syntax that the older shell cannot parse;
keep the gate before version-specific declarations and initialization.

## Sourceable executables

With `-s`, sourcing defines functions without running `main`, changing shell
options or traps, or initializing script globals. `main` calls `setup_runtime`
to enable runtime settings before doing work. The file ends with a top-level
guard followed by a bare invocation:

```bash
if [[ ${BASH_SOURCE[0]} != "$0" ]]; then
  return 0
fi
main "$@"
```

Keep `main` outside the condition. Putting it in an `if`, `&&`, or `||`
condition disables `set -e` and the ERR trap inside it.

Tests can source the generated executable directly. The helper functions
become available without the test harness removing the final line. Sourcing
still defines those names in the caller; use a separate Bash process when
the test needs to isolate function names. Calling `main` explicitly opts
into runtime setup and execution.

Related: [Octivi Bash Boilerplate](https://github.com/octivi/bash-boilerplate)
uses minimal/full variants and a guard for sourced files.
