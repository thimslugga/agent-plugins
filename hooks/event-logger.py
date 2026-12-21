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

from datetime import datetime
import json
from pathlib import Path
import sys


def get_log_file_path() -> Path:
    """Return today's log file, creating its directory if needed."""
    log_dir = Path.home() / ".claude" / "logs" / "hooks"
    log_dir.mkdir(parents=True, exist_ok=True)
    return log_dir / f"{datetime.now().astimezone().strftime('%Y-%m-%d')}.jsonl"


def truncate(value: object, max_len: int = 2000) -> object:
    """Shorten a long string and note its original length."""
    if isinstance(value, str) and len(value) > max_len:
        return f"{value[:max_len]}... ({len(value)} chars)"
    return value


def process(value: object, max_str: int = 2000, max_list: int = 50) -> object:
    """Return a JSON-safe copy of `value` with long strings and lists truncated."""
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, str):
        return truncate(value, max_str)
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, list):
        items = [process(v) for v in value[:max_list]]
        if len(value) > max_list:
            items.append(f"... +{len(value) - max_list} more")
        return items
    if isinstance(value, dict):
        return {str(k): process(v) for k, v in value.items()}
    return str(value)


def main() -> None:
    """Append the hook event read from stdin to today's log file."""
    stdin_data = sys.stdin.read()

    try:
        data = json.loads(stdin_data) if stdin_data else {}
    except json.JSONDecodeError:
        data = {"_raw": stdin_data}

    event = {
        "ts": datetime.now().astimezone().isoformat(),
        "hook_event_name": data.get("hook_event_name", "unknown"),
        "cwd": str(Path.cwd()),
        "data": process(data),
    }

    log_file = get_log_file_path()
    with log_file.open("a", encoding="utf-8") as f:
        f.write(json.dumps(event, default=str) + "\n")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # ruff: ignore[blind-except]
        print(f"[event-logger] Error: {e}", file=sys.stderr)
