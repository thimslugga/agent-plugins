#!/usr/bin/env python3
"""Apply a crew guard to PreToolUse calls made by specific subagents.

Plugin subagents ignore `hooks` in their frontmatter, so the guards live in the
plugin-level hooks/hooks.json. This dispatcher reads `agent_type` from the hook
input and runs the matching guard. Calls from any other agent, including the
main session, pass through untouched.

Exit 0 allows the call; exit 2 blocks it. Standard library only.
"""

from __future__ import annotations

import io
import json
from pathlib import Path
import sys
from typing import TYPE_CHECKING

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ledger_guard
import readonly_bash

if TYPE_CHECKING:
    from collections.abc import Callable

GUARDS: dict[str, Callable[[], int]] = {
    "chekov": readonly_bash.main,
    "computer": readonly_bash.main,
    "guardian-of-forever": readonly_bash.main,
    "rand": ledger_guard.main,
}


def agent_name(event: object) -> str | None:
    """The agent's bare name, without any plugin prefix, or None if absent."""
    if not isinstance(event, dict):
        return None
    agent_type = event.get("agent_type")
    if not isinstance(agent_type, str) or not agent_type:
        return None
    return agent_type.rsplit(":", 1)[-1]


def main() -> int:
    """Read the hook event from stdin and run the guard for its agent, if any."""
    try:
        raw = sys.stdin.read()
        event = json.loads(raw)
    except (json.JSONDecodeError, OSError, UnicodeError):
        print("BLOCKED: could not read hook input", file=sys.stderr)
        return 2
    guard = GUARDS.get(agent_name(event) or "")
    if guard is None:
        return 0
    sys.stdin = io.StringIO(raw)
    return guard()


if __name__ == "__main__":
    raise SystemExit(main())
