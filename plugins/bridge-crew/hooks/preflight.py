#!/usr/bin/env python3

"""Preflight check for environment settings that silently flatten the crew.

Several Claude Code environment variables override subagent frontmatter without
any indication in the session. The model tiering, the parallel dispatch, and
Kirk's ability to delegate at all can each be disabled from outside the agent
files, and nothing in the transcript will say so.

This checks both the process environment and the `env` blocks of every settings
file that can set these variables, then reports the effective model each officer
will actually run on.

Standard library only. No third-party dependencies.

Usage:
    ./preflight.py                    # human-readable report
    ./preflight.py --hook             # SessionStart hook JSON, always exits 0
    ./preflight.py --quiet            # exit code only, for CI
    ./preflight.py -d ~/.claude/agents
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shlex
import signal
from typing import Any

# Behave like a well-mannered CLI tool when piped into head, grep -m, etc.
# Without this, `preflight.py | head` dies with a BrokenPipeError traceback.
if hasattr(signal, "SIGPIPE"):
    signal.signal(signal.SIGPIPE, signal.SIG_DFL)

# --------------------------------------------------------------------------
# Variables that override agent definitions from outside the agent files
# --------------------------------------------------------------------------


def _flattens_models(value: str) -> bool:
    # As of Claude Code v2.1.196, "inherit" is equivalent to leaving it unset:
    # resolution continues to the per-invocation parameter, then frontmatter.
    return value.strip().lower() not in {"", "inherit"}


def _blocks_delegation(value: str) -> bool:
    try:
        return int(value) <= 1
    except ValueError:
        return False


MIN_PARALLEL_SUBAGENTS = 4  # below this, parallel `computer` sweeps degrade


def _is_zero(value: str) -> bool:
    return value.strip() == "0"


def _is_one(value: str) -> bool:
    return value.strip() == "1"


def _throttles_parallel(value: str) -> bool:
    try:
        return int(value) < MIN_PARALLEL_SUBAGENTS
    except ValueError:
        return False


CHECKS: dict[str, dict[str, Any]] = {
    "CLAUDE_CODE_SUBAGENT_MODEL": {
        "harmful": _flattens_models,
        "severity": "CRITICAL",
        "impact": (
            "Overrides the `model` field of every agent. The haiku/sonnet/opus "
            "tiering is flattened and per-dispatch model overrides are ignored."
        ),
        "fix": "unset CLAUDE_CODE_SUBAGENT_MODEL  (or set it to 'inherit')",
    },
    "CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH": {
        "harmful": _blocks_delegation,
        "severity": "CRITICAL",
        "impact": (
            "At 1, a subagent cannot spawn subagents. Kirk cannot convene the "
            "bridge; he will do the work himself and report as though he had "
            "delegated it."
        ),
        "fix": "export CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH=3  (the default)",
    },
    "CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS": {
        "harmful": _throttles_parallel,
        "severity": "WARNING",
        "impact": (
            "Throttles parallel dispatch. Narrow parallel `computer` sweeps "
            "degrade into fewer, broader ones — which is the retrieval pattern "
            "the crew is specifically designed to avoid."
        ),
        "fix": "export CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS=20  (the default)",
    },
    "CLAUDE_CODE_ENABLE_TASKS": {
        "harmful": _is_zero,
        "severity": "WARNING",
        "impact": (
            "Swaps TaskCreate/TaskGet/TaskList/TaskUpdate for TodoWrite. "
            "Kirk and Sulu list both, so they keep a checklist, but on models "
            "without default task tools (see CLAUDE_CODE_ENABLE_TODO_TOOLS) "
            "neither is provided at all."
        ),
        "fix": "unset CLAUDE_CODE_ENABLE_TASKS, and export "
        "CLAUDE_CODE_ENABLE_TODO_TOOLS=1 on models without task tools",
    },
    "CLAUDE_CODE_DISABLE_BACKGROUND_TASKS": {
        "harmful": _is_one,
        "severity": "WARNING",
        "impact": (
            "Forces every subagent into the foreground, serialising the "
            "briefing. Note this also changes the tool pool: foreground and "
            "background subagents resolve the same definition differently."
        ),
        "fix": "unset CLAUDE_CODE_DISABLE_BACKGROUND_TASKS",
    },
}

# Settings files whose `env` block can set the above. Ordered roughly by
# increasing precedence; managed settings outrank everything.
SETTINGS_PATHS = [
    Path.home() / ".claude" / "settings.json",
    Path(".claude") / "settings.json",
    Path(".claude") / "settings.local.json",
    Path("/etc/claude-code/managed-settings.json"),
    Path("/Library/Application Support/ClaudeCode/managed-settings.json"),
]

FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n", re.S)
MODEL_LINE = re.compile(r"^model:\s*(\S+)\s*$", re.M)
NAME_LINE = re.compile(r"^name:\s*(\S+)\s*$", re.M)


class Finding(dict[str, str]):
    """A detected override: variable, value, origin, and its consequence."""


def scan_environment() -> list[Finding]:
    """Report harmful variables set in the process environment."""
    findings: list[Finding] = []
    for var, spec in CHECKS.items():
        value = os.environ.get(var)
        if value is not None and spec["harmful"](value):
            findings.append(
                Finding(
                    var=var,
                    value=value,
                    origin="process environment",
                    severity=spec["severity"],
                    impact=spec["impact"],
                    fix=spec["fix"],
                )
            )
    return findings


def scan_settings() -> list[Finding]:
    """Report harmful variables set in the `env` block of any settings file."""
    findings: list[Finding] = []
    for path in SETTINGS_PATHS:
        try:
            if not path.is_file():
                continue
            data = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            # A malformed or unreadable settings file is not this tool's problem
            continue
        env = data.get("env") or {}
        if not isinstance(env, dict):
            continue
        for var, spec in CHECKS.items():
            value = env.get(var)
            if value is not None and spec["harmful"](str(value)):
                findings.append(
                    Finding(
                        var=var,
                        value=str(value),
                        origin=str(path),
                        severity=spec["severity"],
                        impact=spec["impact"],
                        fix=f'remove "{var}" from the env block of {path}',
                    )
                )
    return findings


HOOK_COMMAND = re.compile(r'^\s*command:\s*("(?:\\.|[^"\\])*")\s*$', re.M)


def scan_hooks(agents_dir: Path) -> list[Finding]:
    """Check that each agent's read-only Bash guard points at a real script.

    A hook that fails with any exit code other than 2 does not block, so a
    missing script would silently lift the read-only restriction (the agents
    append `|| exit 2` to guard against this, but say so loudly anyway).
    Unresolved placeholders mean the source tree, not an install: skip them.
    """
    findings = []
    if not agents_dir.is_dir():
        return findings
    for path in sorted(agents_dir.rglob("*.md")):
        try:
            head = FRONTMATTER.match(path.read_text(encoding="utf-8"))
        except OSError:
            continue
        if not head:
            continue
        for raw_command in HOOK_COMMAND.findall(head.group(1)):
            try:
                words = shlex.split(json.loads(raw_command))
            except ValueError:
                continue
            if len(words) <= 1 or words[0] != "python3":
                continue
            script = words[1]
            if "__CREW_HOOKS__" in script or Path(script).is_file():
                continue
            findings.append(
                Finding(
                    var=f"HOOK:{path.stem}",
                    value=script,
                    origin=str(path),
                    severity="CRITICAL",
                    impact=(
                        "The agent protection hook script is missing, so its "
                        "protected tool calls are blocked."
                    ),
                    fix="re-run python3 install.py",
                )
            )
    return findings


def effective_roster(agents_dir: Path, findings: list[Finding]) -> list[tuple[str, str, str]]:
    """Return (name, declared_model, effective_model) for each agent found.

    The override may come from the process environment or from a settings
    `env` block, so resolve it from the findings rather than os.environ alone.
    A value already present in the environment wins, since that is what
    actually reaches the process.
    """
    override = ""
    for f in findings:
        if f["var"] != "CLAUDE_CODE_SUBAGENT_MODEL":
            continue
        if f["origin"] == "process environment":
            override = f["value"]
            break
        override = override or f["value"]

    roster = []
    for path in sorted(agents_dir.rglob("*.md")):
        try:
            head = FRONTMATTER.match(path.read_text(encoding="utf-8"))
        except OSError:
            continue
        if not head:
            continue  # documentation file, no frontmatter — skipped by Claude Code
        block = head.group(1)
        name_m = NAME_LINE.search(block)
        if not name_m:
            continue  # no `name`: Claude Code treats this as documentation
        model_m = MODEL_LINE.search(block)
        declared = model_m.group(1) if model_m else "inherit"
        roster.append((name_m.group(1), declared, override or declared))
    return roster


def render_report(findings: list[Finding], roster: list[tuple[str, str, str]]) -> str:
    """Render the human-readable report: findings first, then the roster."""
    lines: list[str] = []
    if not findings:
        lines.append("All clear. No environment overrides detected.")
    else:
        crit = sum(1 for f in findings if f["severity"] == "CRITICAL")
        lines.append(f"{len(findings)} override(s) detected — {crit} critical.\n")
        for f in findings:
            lines.append(f"[{f['severity']}] {f['var']}={f['value']}")
            lines.append(f"  set in : {f['origin']}")
            lines.append(f"  impact : {f['impact']}")
            lines.append(f"  fix    : {f['fix']}\n")

    if roster:
        flattened = any(d != e for _, d, e in roster)
        lines.append("Effective roster:" if flattened else "Roster (as declared):")
        for name, declared, effective in roster:
            mark = f"{declared} -> {effective}  OVERRIDDEN" if declared != effective else declared
            lines.append(f"  {name:22} {mark}")
    return "\n".join(lines)


def render_hook(findings: list[Finding]) -> str:
    """SessionStart hook JSON: warn the user, and tell the crew."""
    if not findings:
        return json.dumps({"suppressOutput": True})

    # A variable set in both the environment and a settings file yields two
    # findings — both need fixing — but the headline counts it once.
    distinct = sorted({f["var"] for f in findings})
    crit = {f["var"] for f in findings if f["severity"] == "CRITICAL"}
    headline = (
        f"Crew preflight: {len(distinct)} environment override(s) active"
        + (f", {len(crit)} critical" if crit else "")
        + ". Agent definitions are not fully in effect: "
        + ", ".join(distinct)
        + f". Run python3 {shlex.quote(str(Path(__file__).resolve()))} for detail."
    )
    context = (
        "ENVIRONMENT NOTICE — the following overrides are active and take "
        "precedence over subagent frontmatter. Do not assume an officer is "
        "running on its declared model, and do not rely on per-dispatch model "
        "overrides while CLAUDE_CODE_SUBAGENT_MODEL is set:\n"
        + "\n".join(
            f"- {f['var']}={f['value']} (from {f['origin']}): {f['impact']}" for f in findings
        )
    )
    return json.dumps(
        {
            "systemMessage": headline,
            "hookSpecificOutput": {
                "hookEventName": "SessionStart",
                "additionalContext": context,
            },
        }
    )


def main() -> int:
    """Run the preflight; exit 1 if any override is active (always 0 with --hook)."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "-d",
        "--directory",
        type=Path,
        default=Path("agents"),
        help="agents directory (default: ./agents)",
    )
    parser.add_argument(
        "--hook", action="store_true", help="emit SessionStart hook JSON and always exit 0"
    )
    parser.add_argument("--quiet", action="store_true", help="suppress output; exit code only")
    args = parser.parse_args()

    findings = scan_environment() + scan_settings() + scan_hooks(args.directory)

    if args.hook:
        # A hook must never break the session. Print and leave quietly.
        print(render_hook(findings))
        return 0

    roster = effective_roster(args.directory, findings) if args.directory.is_dir() else []
    if not args.quiet:
        print(render_report(findings, roster))
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
