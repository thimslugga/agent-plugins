"""The plugin-level dispatcher applies each guard only to the agent it protects."""

from __future__ import annotations

import io
import json
from typing import TYPE_CHECKING

import pytest

import guard_dispatch

if TYPE_CHECKING:
    from pathlib import Path


def run(monkeypatch: pytest.MonkeyPatch, event: object | str) -> int:
    raw = event if isinstance(event, str) else json.dumps(event)
    monkeypatch.setattr("sys.stdin", io.StringIO(raw))
    return guard_dispatch.main()


def bash(agent: str | None, command: str) -> dict[str, object]:
    event: dict[str, object] = {
        "hook_event_name": "PreToolUse",
        "tool_name": "Bash",
        "tool_input": {"command": command},
    }
    if agent is not None:
        event["agent_type"] = agent
    return event


@pytest.mark.parametrize("agent", ["chekov", "computer", "guardian-of-forever"])
@pytest.mark.parametrize("prefix", ["", "bridge-crew:"])
def test_read_only_advisors_cannot_run_a_mutating_command(
    monkeypatch: pytest.MonkeyPatch, agent: str, prefix: str
) -> None:
    assert run(monkeypatch, bash(prefix + agent, "rm -rf build")) == 2


@pytest.mark.parametrize("agent", ["chekov", "computer", "guardian-of-forever"])
def test_read_only_advisors_may_run_a_read_command(
    monkeypatch: pytest.MonkeyPatch, agent: str
) -> None:
    assert run(monkeypatch, bash(agent, "ls -l")) == 0


@pytest.mark.parametrize("agent", [None, "scotty", "sulu", "bridge-crew:scotty", "unknown"])
def test_other_callers_pass_through(monkeypatch: pytest.MonkeyPatch, agent: str | None) -> None:
    assert run(monkeypatch, bash(agent, "rm -rf build")) == 0


def test_rand_cannot_write_outside_the_ledger(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    event = {
        "hook_event_name": "PreToolUse",
        "tool_name": "Write",
        "tool_input": {"file_path": str(tmp_path / "src" / "app.py"), "content": "x\n"},
        "cwd": str(tmp_path),
        "agent_type": "bridge-crew:rand",
    }
    assert run(monkeypatch, event) == 2


def test_other_agents_may_write_anywhere(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    event = {
        "hook_event_name": "PreToolUse",
        "tool_name": "Write",
        "tool_input": {"file_path": str(tmp_path / "src" / "app.py"), "content": "x\n"},
        "cwd": str(tmp_path),
        "agent_type": "scotty",
    }
    assert run(monkeypatch, event) == 0


@pytest.mark.parametrize("raw", ["", "not json"])
def test_unreadable_input_is_blocked(monkeypatch: pytest.MonkeyPatch, raw: str) -> None:
    assert run(monkeypatch, raw) == 2


def test_every_guarded_agent_is_a_crew_agent(agents: dict[str, object]) -> None:
    assert set(guard_dispatch.GUARDS) <= set(agents)
