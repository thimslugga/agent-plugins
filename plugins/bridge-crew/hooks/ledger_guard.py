#!/usr/bin/env python3
"""PreToolUse guard: scan complete prospective Rand ledger writes."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess  # ruff: ignore[suspicious-subprocess-import]
import sys

SCAN_TIMEOUT = 10


class GuardError(ValueError):
    """The tool request cannot be safely scanned."""


def string_field(fields: dict[str, object], key: str) -> str:
    """Return one required string field without coercion."""
    value = fields.get(key)
    if not isinstance(value, str):
        msg = "malformed tool request"
        raise GuardError(msg)
    return value


def ledger_path(cwd: str, filename: str) -> Path:
    """Permit only direct, non-aliased paths within this project's ledger."""
    root = Path(cwd)
    if not root.is_absolute() or not root.is_dir():
        msg = "invalid project directory"
        raise GuardError(msg)
    root = root.resolve()
    target = Path(filename)
    if not target.is_absolute():
        target = root / target
    ledger = root / "docs" / "ledger"
    if target == ledger or not target.is_relative_to(ledger) or ".." in target.parts:
        msg = "Rand may write only inside docs/ledger/"
        raise GuardError(msg)
    if target.resolve() != target:
        msg = "ledger symlinks are not allowed"
        raise GuardError(msg)
    if target.exists() and (not target.is_file() or target.stat().st_nlink != 1):
        msg = "ledger target must be a regular file with one link"
        raise GuardError(msg)
    return target


def prospective_text(event: object) -> str:
    """Build scanner input from the ledger-relative path and complete prospective file."""
    if not isinstance(event, dict) or event.get("hook_event_name") != "PreToolUse":
        msg = "invalid hook event"
        raise GuardError(msg)
    fields = event.get("tool_input")
    tool = event.get("tool_name")
    if not isinstance(fields, dict) or not isinstance(tool, str) or tool not in {"Write", "Edit"}:
        msg = "unsupported tool request"
        raise GuardError(msg)
    cwd = string_field(event, "cwd")
    path = ledger_path(cwd, string_field(fields, "file_path"))
    label = "Ledger path: " + path.relative_to(Path(cwd).resolve()).as_posix() + "\n"
    if tool == "Write":
        return label + string_field(fields, "content")
    old = string_field(fields, "old_string")
    new = string_field(fields, "new_string")
    replace_all = fields.get("replace_all", False)
    text = path.read_text(encoding="utf-8")
    count = text.count(old) if old else 0
    if not isinstance(replace_all, bool) or not count or (not replace_all and count != 1):
        msg = "Edit requires an exact, unambiguous match"
        raise GuardError(msg)
    return label + text.replace(old, new, -1 if replace_all else 1)


def main() -> int:
    """Block malformed requests, scanner errors, and detected credentials or PII."""
    try:
        text = prospective_text(json.load(sys.stdin))
        scanner = Path(__file__).with_name("scrub.py")
        # ruff: ignore[subprocess-without-shell-equals-true]
        result = subprocess.run(
            [sys.executable, str(scanner), "--no-ignore-markers"],
            input=text,
            capture_output=True,
            text=True,
            timeout=SCAN_TIMEOUT,
            check=False,
        )
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError):
        print("Ledger guard blocked: request could not be safely scanned.", file=sys.stderr)
        return 2
    if result.returncode not in {0, 1}:
        print(
            "Ledger guard blocked: scanner failed or found credentials/PII. Use references.",
            file=sys.stderr,
        )
        return 2
    message = (
        "Ledger scrubber passed."
        if result.returncode == 0
        else "Ledger scrubber passed with warnings; review the entry."
    )
    print(
        json.dumps(
            {"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": message}}
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
