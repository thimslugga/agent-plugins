# Command Line Interface Guidelines: rule reference

Condensed adaptation of the *Command Line Interface Guidelines*
(<https://clig.dev>) by Aanand Prasad, Ben Firshman, Carl Tashian, and Eva
Parish. Licensed CC BY-SA 4.0. Source commit `697d6a2`.

Each rule has a stable ID for citation. The guide covers ordinary command-line
programs, not full-screen terminal apps, and is language-agnostic.

The Basics are required. Everything else is strongly recommended. A rule can
be broken when there is a considered reason.

## Contents

- [BAS: The basics](#bas-the-basics)
- [HELP: Help](#help-help)
- [DOC: Documentation](#doc-documentation)
- [OUT: Output](#out-output)
- [ERR: Errors](#err-errors)
- [ARG: Arguments and flags](#arg-arguments-and-flags)
- [INT: Interactivity](#int-interactivity)
- [SUB: Subcommands](#sub-subcommands)
- [ROB: Robustness](#rob-robustness)
- [FUT: Future-proofing](#fut-future-proofing)
- [SIG: Signals and control characters](#sig-signals-and-control-characters)
- [CFG: Configuration](#cfg-configuration)
- [ENV: Environment variables](#env-environment-variables)
- [NAM: Naming](#nam-naming)
- [DIST: Distribution](#dist-distribution)
- [ANA: Analytics](#ana-analytics)
- [Further reading](#further-reading)

---

## BAS: The basics

**BAS-1 Use an argument-parsing library.** Use the language's built-in parser
or a good third-party one. It handles args, flags, help text, and often
spelling suggestions. Examples the guide recommends:

| Language | Libraries |
| --- | --- |
| Multi-platform | docopt |
| Bash | argbash |
| Go | Cobra, urfave/cli |
| Haskell | optparse-applicative |
| Java | picocli |
| Julia | ArgParse.jl, Comonicon.jl |
| Kotlin | clikt |
| Node | oclif |
| Deno | `@std/cli` parseArgs |
| Perl | Getopt::Long |
| PHP | symfony/console, CLImate |
| Python | argparse, Click, Typer |
| Ruby | TTY |
| Rust | clap |
| Swift | swift-argument-parser |

**BAS-2 Exit zero on success, non-zero on failure.** Scripts rely on exit
codes. Map distinct non-zero codes to the most important failure modes.

**BAS-3 Send output to stdout.** The primary output, and anything machine
readable, goes to stdout. That is what pipes carry.

**BAS-4 Send messaging to stderr.** Logs, warnings, errors and progress go to
stderr so they reach the user and do not pollute the next command in a pipe.

---

## HELP: Help

**HELP-1 Show extensive help on `-h` and `--help`.** This applies to every
subcommand too.

**HELP-2 Show concise help by default.** When the command needs arguments and
gets none, print concise help. Skip this if the program is interactive by
default (for example, `npm init`). Concise help contains only:

- what the program does,
- one or two example invocations,
- flag descriptions, unless there are many,
- a pointer to `--help` for more.

`jq` with no arguments is the model: a description, a usage line, an example,
then "For a listing of options, use jq --help."

**HELP-3 `-h`/`--help` always wins.** Adding `-h` to the end of any command
line shows help and ignores the other flags and args. Do not give `-h` any
other meaning. For git-like tools, all of these show help:

```text
myapp help
myapp help subcommand
myapp subcommand --help
myapp subcommand -h
```

**HELP-4 Give a support path.** Put a website or issue-tracker link in the
top-level help.

**HELP-5 Link to web docs.** Link from help text to the web documentation,
to the exact page or anchor for a subcommand where one exists.

**HELP-6 Lead with examples.** Users reach for examples first. Put them near
the top, especially common complex uses. Show real output if it is short.
A series of examples can build from simple to complex.

**HELP-7 Put long example lists elsewhere.** Move exhaustive examples to a
cheat-sheet command or a web page. Write a tutorial for complex integrations.

**HELP-8 Put the most common flags and commands first.** `git` groups its
commands by task ("start a working area", "work on the current change") and
lists the common ones first.

**HELP-9 Format help text.** Bold section headings (USAGE, OPTIONS, EXAMPLES,
COMMANDS) make it scannable. Emit no escape codes when output is piped or
paged.

**HELP-10 Suggest a correction when you can guess the intent.**
`brew update jq` suggests `brew upgrade jq`. You may offer to run it
(`Did you mean ps? [y/n]`), but do not run it silently. Invalid input can be
a logic mistake, not a typo, and guessing can change state wrongly. If you do
accept the alternate syntax, you commit to it forever: document both forms.

**HELP-11 Don't hang waiting for piped input.** If the command expects stdin
from a pipe and stdin is an interactive terminal, print help and exit (or at
least print a note to stderr). Do not sit there like `cat`.

---

## DOC: Documentation

Help text is a brief, immediate summary. Documentation is the full detail:
what the tool is for, what it is not for, how it works.

**DOC-1 Provide web documentation.** It is searchable and linkable, and it is
the most inclusive format.

**DOC-2 Provide terminal documentation.** It is fast, offline, and matches
the installed version.

**DOC-3 Consider man pages.** Many users try `man mycmd` first. Tools such as
ronn generate man pages and web docs together. Because `man` is not on every
platform, also expose the docs through the tool itself
(`npm help ls` = `man npm-ls`).

---

## OUT: Output

**OUT-1 Human-readable output comes first.** Humans first, machines second.
Check whether each stream (stdout, stderr) is a TTY to decide whether a human
is reading it.

**OUT-2 Offer machine-readable output where it costs no usability.** Text
lines are the universal interface. Output should work with `grep` the way a
user expects. "Expect the output of every program to become the input to
another, as yet unknown, program." (Doug McIlroy)

**OUT-3 Add `--plain` when human formatting breaks parsing.** If the human
view wraps table cells across lines or otherwise breaks one record per line,
`--plain` disables that and prints one record per line for `grep` and `awk`.

**OUT-4 Print JSON with `--json`.** JSON carries structure, works with `jq`,
and pipes to and from web services with `curl`.

**OUT-5 Print brief output on success.** Total silence looks like a hang to a
person (`cp` on a big file). Err on the side of less. Offer `-q`/`--quiet`
to suppress non-essential output so scripts need not redirect stderr.

**OUT-6 Tell the user when you change state.** Explain what just happened so
they can model the system, especially when the result does not map directly
to the request. `git push` reports each step and the new remote branch state.

**OUT-7 Make current state easy to see.** If state is complex and not visible
in the filesystem, give a way to view it. `git status` shows the state and
hints at how to change it.

**OUT-8 Suggest the next command.** In multi-step workflows, suggest what to
run next (as `git status` does with `git add` and `git restore`).

**OUT-9 Make boundary-crossing actions explicit.** Be explicit about reading
or writing files the user did not pass (internal state such as a cache is
fine) and about talking to remote servers.

**OUT-10 Increase information density.** Compact, structured layouts like the
`ls -l` permission column can be ignored at first and learned over time.

**OUT-11 No animations when stdout is not a TTY.** Otherwise progress bars
turn into "Christmas trees" in CI logs.

**OUT-12 Use color with intention.** Highlight what matters, red for errors.
If everything is colored, color means nothing.

**OUT-13 Disable color when appropriate.** Disable color when any of these is
true:

- the stream is not a TTY (check stdout and stderr separately; piped stdout
  can still have colored stderr),
- `NO_COLOR` is set and not empty, whatever its value,
- `TERM=dumb`,
- the user passes `--no-color`,
- optionally, `MYAPP_NO_COLOR` is set.

`FORCE_COLOR` may force color on and bypass detection (see ENV-5).

**OUT-14 Use symbols and emoji where they add clarity.** They can add
structure and catch the eye (`✅ Done!`, `❌` for a critical warning). Overuse
makes a tool look cluttered or like a toy.

**OUT-15 Don't show developer-only output by default.** Output that only
helps the authors belongs in verbose mode. Ask newcomers for usability
feedback; they see what authors cannot.

**OUT-16 Don't treat stderr as a log file by default.** No `ERR`/`WARN` level
labels or extra context unless in verbose mode.

**OUT-17 Page long output.** Use a pager for a lot of text (as `git diff`
does), but only when stdin or stdout is a TTY. `less -FIRX` is a good default:
no paging for one screen, case-insensitive search, color passes through,
content stays on screen after quit. Prefer a robust library over piping by
hand where one exists. Respect `PAGER`.

---

## ERR: Errors

Users read docs mostly to fix errors. Make the errors the documentation.

**ERR-1 Catch expected errors and rewrite them for humans.** Treat it as a
conversation that guides the user: "Can't write to file.txt. You might need
to make it writable by running 'chmod +w file.txt'."

**ERR-2 Keep signal-to-noise high.** Group many errors of one kind under one
explanatory header instead of many similar lines.

**ERR-3 Put the most important information last.** That is where the eye
lands. Red draws the eye; use it sparingly.

**ERR-4 For unexpected errors, give debug info and bug-report steps.** Include
traceback information and say how to report the bug, without flooding the
user. Consider writing the debug log to a file instead of the terminal.

**ERR-5 Make bug reports effortless.** Give a URL with as much information
pre-filled as possible.

---

## ARG: Arguments and flags

*Arguments* are positional; their order often matters (`cp foo bar`).
*Flags* are named (`-r`, `--recursive`), may take a value (`--file foo.txt`,
`--file=foo.txt`), and their order usually does not matter.

**ARG-1 Prefer flags to args.** Clearer, and easier to extend later without
breaking or creating ambiguity.

**ARG-2 Give every flag a long form.** Have `--help` as well as `-h`. Long
forms make scripts self-describing.

**ARG-3 Reserve one-letter flags for common options.** Especially at the top
level of tools with subcommands, so the short namespace is not used up.

**ARG-4 Multiple args are fine for one action over many files.**
`rm a.txt b.txt c.txt` works with globs (`rm *.txt`).

**ARG-5 Two or more args of different kinds is usually a smell.** The
exception is a very common primary action where brevity is worth memorizing,
like `cp <source> <destination>`.

**ARG-6 Use standard flag names.** If a common command already uses a name,
reuse it:

| Flag | Meaning |
| --- | --- |
| `-a`, `--all` | All (`ps`, `fetchmail`) |
| `-d`, `--debug` | Debugging output |
| `-f`, `--force` | Force; skip confirmation for destructive actions in scripts |
| `--json` | JSON output (OUT-4) |
| `-h`, `--help` | Help, and only help (HELP-3) |
| `-n`, `--dry-run` | Describe changes without making them (`rsync`, `git add`) |
| `--no-input` | Disable all prompts (INT-2) |
| `-o`, `--output` | Output file (`sort`, `gcc`) |
| `-p`, `--port` | Port (`psql`, `ssh`) |
| `-q`, `--quiet` | Less output |
| `-u`, `--user` | User (`ps`, `ssh`) |
| `--version` | Version |
| `-v` | Ambiguous (verbose or version). Consider `-d` for verbose and `-v` for version, or leave `-v` unused |

**ARG-7 Make the default right for most users.** Most users never find the
flag. If `ls` were designed today, its default would probably be `ls -lhF`.

**ARG-8 Prompt for missing input.** If a required value was not passed, ask
for it, subject to INT-1 and INT-2.

**ARG-9 Never *require* a prompt.** Every input must be passable by flag or
arg. When stdin is not a TTY, skip prompts and require the flags.

**ARG-10 Confirm before dangerous actions.** Interactive: ask for `y`/`yes`.
Non-interactive: require `-f`/`--force`. Scale it to the danger:

- **Mild** (delete a file): confirmation optional. Not needed if the command
  is literally called `delete`.
- **Moderate** (delete a directory, delete a remote resource, bulk changes
  that are hard to undo): usually confirm. Offer `--dry-run`.
- **Severe** (delete a whole remote app or server): make accidental
  confirmation hard. Ask the user to type the resource name, and accept
  `--confirm="name-of-thing"` for scripts.

Watch for indirect destruction. If changing a config value from 10 to 1
implicitly deletes 9 things, treat it as severe.

**ARG-11 Accept `-` for stdin/stdout.** If input or output is a file, `-`
means stdin or stdout: `curl https://example.com/x.tar.gz | tar xvf -`.

**ARG-12 Use a sentinel word for "no value".** For flags with an optional
value, accept a word like `none` (`ssh -F none`). Do not use a blank value;
that makes args and flag values ambiguous.

**ARG-13 Make args, flags and subcommands order-independent where you can.**
Users press up-arrow and append a flag. `mycmd subcmd --foo=1` failing while
`mycmd --foo=1 subcmd` works is confusing.

**ARG-14 Never read secrets from flags.** `--password` values leak into `ps`
output and shell history, and encourage putting secrets in env vars. Accept
secrets via a file (`--password-file`) or stdin. `--password $(< file)` has
the same leak and should be avoided.

---

## INT: Interactivity

**INT-1 Only prompt when stdin is a TTY.** Otherwise the input is piped or
the program runs in a script. Fail with an error that names the flag to pass.

**INT-2 Honor `--no-input`.** It disables all prompts and interactive
elements. If input is required, fail and say which flag supplies it.

**INT-3 Don't echo passwords.** Turn off terminal echo; use the language's
helper (for example, `getpass`).

**INT-4 Let the user escape.** Make the exit obvious (unlike vim). Ctrl-C
must work even during network I/O. If the program wraps another one where
Ctrl-C cannot quit (SSH, tmux, telnet), say how to get out, like SSH's `~`
escape sequences.

---

## SUB: Subcommands

Subcommands reduce the complexity of a big tool, or unify closely related
tools (RCS versus Git). They share global flags, help, config and storage.

**SUB-1 Be consistent across subcommands.** Same flag names for the same
things, similar output formats.

**SUB-2 Use consistent names across levels.** For objects and operations, use
two levels, noun and verb (`docker container create`). Use the same verbs for
every object type. `noun verb` is more common than `verb noun`; either works
if applied consistently.

**SUB-3 Avoid ambiguous or similar names.** `update` versus `upgrade` confuses
people. Choose different words or add qualifying words.

---

## ROB: Robustness

**ROB-1 Validate input.** Bad data will arrive. Check early, bail out before
damage, and explain the problem (ERR-1).

**ROB-2 Responsive beats fast.** Print something within 100 ms. Print before
a network request so it never looks hung.

**ROB-3 Show progress for long operations.** Use a spinner or progress bar;
it makes the program feel faster. Show time remaining or keep an animated
element so a stalled bar does not look crashed. Use a library (tqdm,
schollz/progressbar, node-progress, and so on). Hiding logs behind a progress
bar is fine on success, but print the logs on failure.

**ROB-4 Parallelize thoughtfully.** Parallel work can help a lot (`docker
pull` shows one bar per layer), but output must not interleave confusingly.
Use a library that supports multiple progress bars.

**ROB-5 Add timeouts.** Network timeouts get a sensible default and can be
configured. Never hang forever.

**ROB-6 Make it recoverable.** After a transient failure, up-arrow and Enter
should resume where it stopped.

**ROB-7 Make it crash-only.** Beyond idempotence: avoid needing cleanup, or
defer cleanup to the next run, so the program can exit at once on failure or
interrupt.

**ROB-8 Expect misuse.** People will wrap it in scripts, run it on bad
connections, run many copies at once, and use it on platforms you did not
test (for example, case-insensitive but case-preserving macOS filesystems).

---

## FUT: Future-proofing

Subcommands, args, flags, config files and env vars are all interfaces. Do
not change them without a long, documented deprecation. SemVer only excuses
so much; monthly major versions are meaningless.

**FUT-1 Keep changes additive.** Add a new flag rather than change an old
one incompatibly, as long as the interface does not bloat.

**FUT-2 Warn before a breaking change.** When the user passes the
soon-to-change flag, say so in the program and say how to change their usage
now. Stop warning once they have migrated.

**FUT-3 Changing human output is usually fine.** Human output must be free to
evolve. Tell script authors to use `--plain` or `--json` for stability.

**FUT-4 No catch-all subcommand.** Treating any unknown first word as an
implicit `run` (`mycmd echo hi` meaning `mycmd run echo hi`) blocks every
future subcommand name.

**FUT-5 No arbitrary prefix abbreviations.** If `mycmd i` means `install`, no
new command can ever start with `i`. Explicit, stable aliases are fine.

**FUT-6 Don't build a time bomb.** Will it still run in 20 years, or will it
break when some server disappears? The server most likely to vanish is the
one you run. Never make a blocking call to an analytics service.

---

## SIG: Signals and control characters

**SIG-1 Exit fast on Ctrl-C (SIGINT).** Print something immediately, before
cleanup. Put a timeout on cleanup so it cannot hang.

**SIG-2 A second Ctrl-C skips long cleanup.** Say what a second Ctrl-C will
do, especially if it is destructive. Docker Compose prints:
`Gracefully stopping... (press Ctrl+C again to force)`.

**SIG-3 Expect to start after an unfinished cleanup.** The program must cope
with leftover state from an interrupted run (see ROB-7).

---

## CFG: Configuration

**CFG-1 Choose the mechanism by how the setting varies.**

| Category | Examples | Use |
| --- | --- | --- |
| Varies per invocation | debug level, dry run | Flags (env vars optional) |
| Usually stable, varies by user or machine, sometimes by project | non-default paths, color, HTTP proxy | Flags and env vars (shell profile or `.env`); a config file only if complex |
| Stable within a project for all users | build settings, service definitions | A command-specific, version-controlled file (like `Makefile`, `package.json`, `docker-compose.yml`) |

**CFG-2 Follow the XDG Base Directory spec.** Put user config under
`$XDG_CONFIG_HOME` (default `~/.config`) instead of new dotfiles in `$HOME`.

**CFG-3 Ask before modifying config that is not yours.** Say exactly what you
will change. Prefer a new file (`/etc/cron.d/myapp`) over appending to a
shared one (`/etc/crontab`). If you must edit a shared file, mark your lines
with a dated comment.

**CFG-4 Apply configuration in precedence order,** highest first:

1. Flags
2. The running shell's environment variables
3. Project-level configuration (for example, `.env`)
4. User-level configuration
5. System-wide configuration

---

## ENV: Environment variables

**ENV-1 Env vars are for behavior that varies with context.** That context is
the terminal session, the machine, or the project checkout.

**ENV-2 Use portable names.** Only uppercase letters, digits and underscores,
and do not start with a digit.

**ENV-3 Keep values on one line.** Multi-line values make `env` output hard
to use.

**ENV-4 Don't take over widely used names.** Check the POSIX list of standard
variables.

**ENV-5 Read general-purpose variables where relevant:**

| Variable | Use |
| --- | --- |
| `NO_COLOR` / `FORCE_COLOR` | Disable color / force color and skip detection |
| `DEBUG` | More verbose output |
| `EDITOR` | Editing a file or multi-line input |
| `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY`, `NO_PROXY` | Network proxies (your HTTP library may already handle them) |
| `SHELL` | Opening the user's interactive shell (run scripts with a fixed interpreter such as `/bin/sh`) |
| `TERM`, `TERMINFO`, `TERMCAP` | Terminal-specific escape sequences |
| `TMPDIR` | Temporary files |
| `HOME` | Locating config files |
| `PAGER` | Paging output |
| `LINES`, `COLUMNS` | Screen-size-dependent output such as tables |

**ENV-6 Read `.env` where it fits.** For settings that stay fixed while the
user works in one directory, also read a local `.env` file.

**ENV-7 Don't use `.env` instead of a real config file.** `.env` is usually
not in version control (so no history), has only string values, tends to be
disorganized, invites encoding bugs, and often holds credentials that belong
somewhere safer.

**ENV-8 Never read secrets from env vars.** They leak: exported vars reach
every child process and end up in logs; `curl -H "Authorization: Bearer
$TOKEN"` exposes the value in process listings (use `curl -H @file`);
`docker inspect` shows container env; `systemctl show` shows unit env to all
users. Accept secrets only via credential files, pipes, `AF_UNIX` sockets,
secret managers, or other IPC.

---

## NAM: Naming

Users type the name constantly, so it must be easy to remember and type.

**NAM-1 Use a simple, memorable word,** but not so generic that it collides
with other tools (ImageMagick and Windows both shipped `convert`).

**NAM-2 Lowercase only, dashes only if needed.** `curl`, not `DownloadURL`.

**NAM-3 Keep it short,** but leave the very shortest names (`cd`, `ls`, `ps`)
to ubiquitous utilities.

**NAM-4 Make it easy to type.** Docker Compose was briefly `plum`, an awkward
one-handed sequence, and was quickly renamed `fig`.

---

## DIST: Distribution

**DIST-1 Ship a single binary if possible.** For interpreted languages, use a
bundler such as PyInstaller. Otherwise use the platform's native package
manager so nothing is left scattered on disk. Language-specific tools (for
example, a linter for that language) may assume the interpreter is present.

**DIST-2 Make it easy to uninstall.** Put uninstall steps at the bottom of the
install instructions. People often want to uninstall right after installing.

---

## ANA: Analytics

CLI users expect to control their environment and are surprised by hidden
background activity.

**ANA-1 Never send usage or crash data without consent.** Say exactly what you
collect, why, how it is anonymized, and how long you keep it. Prefer opt-in.
If opt-out, say so clearly on the website or at first run and make it easy to
disable. (Angular is opt-in; Homebrew documents its practice in an FAQ;
Next.js is opt-out with anonymized data.)

**ANA-2 Consider alternatives to telemetry.** Instrument the web docs and
docs search, instrument downloads, and talk to users. Encourage feedback in
docs and repositories.

---

## Further reading

- *The Unix Programming Environment*, Brian W. Kernighan and Rob Pike
- [POSIX Utility Conventions](https://pubs.opengroup.org/onlinepubs/9699919799/basedefs/V1_chap12.html)
- [GNU Coding Standards: Program Behavior for All Programs](https://www.gnu.org/prep/standards/html_node/Program-Behavior.html)
- [12 Factor CLI Apps](https://medium.com/@jdxcode/12-factor-cli-apps-dd3c227a0e46), Jeff Dickey
- [Heroku CLI Style Guide](https://devcenter.heroku.com/articles/cli-style-guide)
- [no-color.org](https://no-color.org/)
- [Crash-only software: More than meets the eye](https://lwn.net/Articles/191059/)
- [The Poetics of CLI Command Names](https://smallstep.com/blog/the-poetics-of-cli-command-names/)
