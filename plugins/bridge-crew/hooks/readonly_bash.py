#!/usr/bin/env python3

"""PreToolUse hook: allow only read-only shell commands.

Wired into the advisory agents that carry Bash (chekov, computer,
guardian-of-forever) so "read and audit only" is enforced by the harness
rather than by the agent's good behaviour.

Reads the hook JSON on stdin. Exit 0 allows the call; exit 2 blocks it and
returns stderr to the agent. Non-Bash tools pass through. Unparseable input
is blocked: this guard fails closed.

The policy validates each segment's command, options, and special operands
against positive grammars. Expansions, redirections, background operators,
sequences, and newlines are rejected. Only `|`, `&&` and `||` may join segments.
Executable resolution and shell startup configuration must be trusted; this
filter does not provide an operating-system sandbox.

Standard library only.
"""

from __future__ import annotations

import json
import shlex
import sys

BLOCK_EXIT = 2  # the exit code that tells Claude Code to block the tool call
JOINERS = {"|", "&&", "||"}

# Only exact options below are accepted. '=' requires a value; '?' permits only
# an attached optional value, so the following argument is checked separately.
# Execution-capable search/network tools are deliberately absent.
OPTIONS = {
    "cat": "-A -b -e -E -n -s -t -T -u -v",
    "head": "-n= -c= -q -v",
    "tail": "-n= -c= -q -v -f -F",
    "ls": "-a -A -l -h -d -R -r -t -S -1 -i -n -s -F -p --all --color?",
    "grep": (
        "-r -R -n -i -l -L -w -x -v -E -F -o -q -s -h -H -c -a -e= -f= -m= -A= -B= -C= "
        "--include= --exclude= --exclude-dir="
    ),
    "rg": (
        "--no-config -n -i -l -L -w -x -v -F -o -q -s -S -H -c -a -U -e= -f= -m= -A= -B= "
        "-C= -g= -t= -T= --glob= --type= --files --hidden --no-ignore --line-number "
        "--files-with-matches --count --fixed-strings --ignore-case --max-count= --context="
    ),
    "find": (
        "-H -L -P -name= -iname= -path= -ipath= -type= -maxdepth= -mindepth= -mtime= -mmin= "
        "-size= -user= -group= -perm= -a -and -o -or -not -print -print0 -ls -empty "
        "-readable -writable -executable -prune"
    ),
    "sort": (
        "-b -d -f -g -h -i -M -n -r -s -u -V -c -C -k= -t= --reverse --unique "
        "--numeric-sort --key= --field-separator="
    ),
    "wc": "-l -w -c -m -L",
    "cut": "-b= -c= -f= -d= -s --complement --output-delimiter=",
    "uniq": "-c -d -D -i -u -f= -s= -w=",
    "diff": "-u -U= -r -q -s -y -w -b -B -i -N --brief --recursive --unified=",
    "cmp": "-l -s -n= -i=",
    "stat": "-L -f -c= --format=",
    "file": "-b -i -L -h -r --mime --mime-type --mime-encoding",
    "md5sum": "-b -t -c --check",
    "sha1sum": "-b -t -c --check",
    "sha256sum": "-b -t -c --check",
    "realpath": "-e -m -s --relative-to=",
    "dirname": "",
    "basename": "-a -s=",
    "pwd": "-L -P",
    "tr": "-c -C -d -s -t",
    "jq": (
        "-r -c -e -s -n -R -S -a -M --raw-output --compact-output --slurp --null-input "
        "--raw-input --sort-keys --monochrome-output"
    ),
    "nl": "-b= -n= -w= -s=",
    "strings": "-a -n= -t=",
    "tree": "-a -d -f -h -i -l -p -s -u -g -L= -P= -I= --noreport",
    "du": "-a -h -s -k -m -c -d= --max-depth=",
    "df": "-a -h -i -k -m -T",
    "uname": "-a -s -n -r -v -m -p -i -o",
    "id": "-u -g -G -n -r",
    "whoami": "",
    "date": "-u -R -I? --iso-8601?",
    "echo": "-n -e -E",
    "true": "",
    "false": "",
}

# Git's implicit helpers must also be disabled, not just command-line executors.
GIT_PREFIX = [
    "--no-pager",
    "--no-optional-locks",
    "--no-lazy-fetch",
    "-c",
    "core.fsmonitor=false",
    "-c",
    "format.pretty=medium",
]
GIT_OPTIONS = {
    "log": (
        "--oneline --all --graph --decorate --no-decorate --reverse --no-show-signature -n= "
        "--max-count= --since= --until= --author= --grep= --name-only --name-status --stat "
        "--no-ext-diff --no-textconv --submodule=short"
    ),
    "diff": (
        "--no-ext-diff --no-textconv --submodule=short --stat --name-only --name-status "
        "--check --cached --staged -w -b -U? --unified?"
    ),
    "show": (
        "--no-ext-diff --no-textconv --submodule=short --no-show-signature --stat "
        "--name-only --name-status"
    ),
    "ls-files": "-z -c -d -m -o -i -s --cached --others --exclude-standard --stage",
    "ls-tree": "-r -d -l -z --name-only",
    "rev-parse": "--show-toplevel --git-dir --show-prefix --verify --short --abbrev-ref",
    "rev-list": "--all --count --max-count= --since= --until= --objects",
    "describe": "--always --tags --long",
    "cat-file": "-t -s -p",
    "grep": "-n -i -l -w -v -E -F -e= -f= --cached --untracked --no-textconv",
    "shortlog": "-s -n -e --all",
    "name-rev": "--name-only --tags --all",
    "merge-base": "--all --is-ancestor --octopus --independent --fork-point",
}

SYSTEMCTL_SUBCOMMANDS = {
    "status",
    "show",
    "list-units",
    "list-unit-files",
    "list-timers",
    "is-active",
    "is-enabled",
    "cat",
}


def deny(reason: str) -> int:
    """Print the block reason to stderr (where the agent sees it); return exit code 2."""
    print(f"Blocked (read-only advisor): {reason}", file=sys.stderr)
    return BLOCK_EXIT


def _screen(command: str) -> str | None:
    """Reject expansions so the shell cannot change argv after validation."""
    if "\n" in command or "\r" in command:
        return "multi-line commands are not allowed"
    if "$" in command or "`" in command:
        return "shell expansion and command substitution are not allowed"
    quote = ""
    escaped = False
    for char in command:
        if escaped:
            escaped = False
        elif char == "\\" and quote != "'":
            escaped = True
        elif quote:
            if char == quote:
                quote = ""
        elif char in "\"'":
            quote = char
        elif char in "*?[{}~":
            return "unquoted shell expansions are not allowed"
    return None


def _split(command: str) -> tuple[list[list[str]], str | None]:
    """Split on `|`, `&&` and `||`; return (segments, reason to block)."""
    lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    lexer.commenters = ""
    try:
        tokens = list(lexer)
    except ValueError as exc:
        return [], f"unparseable command ({exc})"

    segment: list[str] = []
    segments = [segment]
    for tok in tokens:
        if tok in JOINERS:
            segment = []
            segments.append(segment)
        elif tok and all(c in "();<>|&" for c in tok):
            return [], f"operator {tok!r} is not allowed"
        else:
            segment.append(tok)
    return segments, None


def _option_value(words: list[str], index: int, options: dict[str, str]) -> int:
    """Return consumed argument count, or zero for an unsupported option."""
    word = words[index]
    name, equals, _value = (word, "", "") if word in options else word.partition("=")
    if name in options:
        if options[name] != "=":
            return 0 if equals and not options[name] else 1
        return 1 if equals else (2 if index + 1 < len(words) else 0)
    if word.startswith("--"):
        return 0
    for offset, char in enumerate(word[1:], 2):
        flag = f"-{char}"
        if flag not in options:
            return 0
        if options[flag]:
            attached = offset < len(word) or options[flag] == "?"
            return 1 if attached else (2 if index + 1 < len(words) else 0)
    return 1


def _check_options(cmd: str, args: list[str], spec: str) -> str | None:
    """Validate exact flags, short bundles and operands against a positive grammar."""
    options = {
        flag.rstrip("=?"): flag[-1] if flag.endswith(("=", "?")) else "" for flag in spec.split()
    }
    operands = []
    index = 0
    while index < len(args):
        word = args[index]
        if word == "--" and cmd != "find":
            operands.extend(args[index + 1 :])
            break
        if word.startswith("-") and word != "-":
            if cmd in {"head", "tail"} and word[1:].isdigit():
                index += 1
                continue
            count = _option_value(args, index, options)
            if not count:
                return f"{cmd}: unsupported option"
            index += count
        else:
            operands.append(word)
            index += 1
    if cmd == "uniq" and len(operands) > 1:
        return "uniq: output operands are not allowed"
    if cmd == "date" and any(not word.startswith("+") for word in operands):
        return "date: only format operands are allowed"
    return None


def _check_git(args: list[str]) -> str | None:
    """Require disabled pagers, index refresh, fsmonitor and content helpers."""
    if args[: len(GIT_PREFIX)] != GIT_PREFIX:
        return "git: requires " + " ".join(GIT_PREFIX)
    rest = args[len(GIT_PREFIX) :]
    if not rest or rest[0] not in GIT_OPTIONS:
        return "git: subcommand not on the read-only list"
    sub, flags = rest[0], rest[1:]
    required = ["--no-show-signature"] if sub in {"log", "show"} else []
    if sub in {"diff", "show", "log"}:
        required += ["--no-ext-diff", "--no-textconv", "--submodule=short"]
    # Require these first: a later occurrence can be another option's value.
    if flags[: len(required)] != required:
        return "git: subcommand requires prefix " + " ".join(required)
    remaining = flags[len(required) :]
    if sub == "diff" and (not remaining or remaining[0] not in {"--cached", "--staged"}):
        return "git diff: only staged/index diffs are supported"
    return _check_options("git", flags, GIT_OPTIONS[sub])


def _check_systemctl(args: list[str]) -> str | None:
    """Allow status queries with pagers disabled."""
    if len(args) <= 1 or args[0] != "--no-pager" or args[1] not in SYSTEMCTL_SUBCOMMANDS:
        return "systemctl: requires --no-pager and a read-only subcommand"
    return _check_options(
        "systemctl", args[2:], "--all --full --no-legend --plain --type= --state= -p= --property="
    )


def _check_segment(words: list[str]) -> str | None:
    """Return a reason to block one command (name plus arguments), or None."""
    if not words:
        return "empty pipeline segment"
    cmd, args = words[0], words[1:]
    if cmd == "git":
        return _check_git(args)
    if cmd == "systemctl":
        return _check_systemctl(args)
    if cmd not in OPTIONS:
        return "command is not on the read-only list"
    if cmd == "rg" and (not args or args[0] != "--no-config"):
        return "rg: requires --no-config"
    return _check_options(cmd, args, OPTIONS[cmd])


def check(command: str) -> str | None:
    """Return a reason to block, or None if the command is allowed."""
    if not command.strip():
        return None
    reason = _screen(command)
    if reason:
        return reason
    segments, reason = _split(command)
    if reason:
        return reason
    return next((r for r in map(_check_segment, segments) if r), None)


def main() -> int:
    """Read the hook event from stdin; exit 0 to allow, 2 to block."""
    try:
        event = json.load(sys.stdin)
    except (json.JSONDecodeError, OSError, UnicodeError):
        return deny("could not read hook input")
    if not isinstance(event, dict) or not isinstance(event.get("tool_name"), str):
        return deny("invalid hook event")
    if event.get("tool_name") != "Bash":
        return 0
    tool_input = event.get("tool_input")
    if not isinstance(tool_input, dict) or not isinstance(tool_input.get("command"), str):
        return deny("invalid Bash input")
    command = tool_input["command"]
    reason = check(command)
    return deny(reason) if reason else 0


if __name__ == "__main__":
    raise SystemExit(main())
