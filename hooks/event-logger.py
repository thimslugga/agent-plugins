#!/usr/bin/env python3

"""Event Logger - Logs all Claude Code hook events to a file for inspection.

When building custom hooks, it helps to see exactly what data Claude Code
provides for each event. This utility logs all hook events so you can inspect
payload structures and discover available fields before writing your own hooks.

Output: ~/.claude/logs/hooks/YYYY-MM-DD.jsonl

Setup in .claude/settings.json (add to any/all events you want to inspect):
{
  "hooks": {
    "PreToolUse": [{"hooks": [{"type": "command", "command": "python /path/to/event-logger.py"}]}],
    "PostToolUse": [{"hooks": [{"type": "command", "command": "python /path/to/event-logger.py"}]}],
    "Notification": [{"hooks": [{"type": "command", "command": "python /path/to/event-logger.py"}]}]
  }
}

All 13 supported events:
  SessionStart, SessionEnd, UserPromptSubmit, PreToolUse, PostToolUse,
  PostToolUseFailure, PermissionRequest, SubagentStart, SubagentStop,
  Stop, PreCompact, Setup, Notification

View logs:
  cat ~/.claude/logs/hooks/$(date +%Y-%m-%d).jsonl | jq
  tail -f ~/.claude/logs/hooks/$(date +%Y-%m-%d).jsonl | jq
  cat ~/.claude/logs/hooks/*.jsonl | jq 'select(.hook_event_name=="PreToolUse")'
"""

from datetime import datetime, UTC
import json
from pathlib import Path
import sys

type JsonValue = bool | int | float | str | list[JsonValue] | dict[str, JsonValue] | None


def local_now() -> datetime:
    """Return the current local wall-clock time as a naive datetime.

    The clock is read timezone-aware and converted to the local zone; the tzinfo
    is then dropped so that timestamps keep their historical offset-less format.

    Returns:
        The current local time without tzinfo.
    """
    return datetime.now(tz=UTC).astimezone().replace(tzinfo=None)


def get_log_file_path() -> Path:
    """Return today's log file path, creating the log directory if needed.

    Returns:
        Path to ``~/.claude/logs/hooks/YYYY-MM-DD.jsonl`` for the local date.
    """
    log_dir = Path.home() / ".claude" / "logs" / "hooks"
    log_dir.mkdir(parents=True, exist_ok=True)
    return log_dir / f"{local_now().strftime('%Y-%m-%d')}.jsonl"


def truncate[T](value: T, max_len: int = 2000) -> T | str:
    """Shorten a string that exceeds ``max_len``, noting its original length.

    Args:
        value: The value to shorten; anything other than a string is returned as is.
        max_len: Maximum number of characters to keep.

    Returns:
        The original value, or a truncated string with a length suffix.
    """
    if isinstance(value, str) and len(value) > max_len:
        return f"{value[:max_len]}... ({len(value)} chars)"
    return value


def process(value: object, max_str: int = 2000, max_list: int = 50) -> JsonValue:
    """Recursively convert a payload into a size-limited, JSON-friendly value.

    Args:
        value: The payload, or a part of it, to convert.
        max_str: Maximum length of each string value, at any depth.
        max_list: Maximum number of items kept from each list, at any depth.

    Returns:
        A JSON-serialisable copy with long strings and long lists truncated.
    """
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, str):
        return truncate(value, max_str)
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, list):
        items = [process(v, max_str, max_list) for v in value[:max_list]]
        if len(value) > max_list:
            items.append(f"... +{len(value) - max_list} more")
        return items
    if isinstance(value, dict):
        return {str(k): process(v, max_str, max_list) for k, v in value.items()}
    return str(value)


def main() -> None:
    """Read one hook event from stdin and append it to today's log file."""
    stdin_data = sys.stdin.read()

    try:
        data = json.loads(stdin_data) if stdin_data else {}
    except json.JSONDecodeError:
        data = {"_raw": stdin_data}

    event = {
        "ts": local_now().isoformat(),
        "hook_event_name": data.get("hook_event_name", "unknown"),
        "cwd": str(Path.cwd()),
        "data": process(data),
    }

    log_file = get_log_file_path()
    with Path(log_file).open("a", encoding="utf-8") as f:
        f.write(json.dumps(event, default=str) + "\n")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # ruff: ignore[blind-except] - a hook must never fail the event
        print(f"[event-logger] Error: {e}", file=sys.stderr)
