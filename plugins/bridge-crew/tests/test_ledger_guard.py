from __future__ import annotations

import io
import json
import os
import subprocess  # ruff: ignore[suspicious-subprocess-import]
from typing import TYPE_CHECKING

import pytest

import ledger_guard

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

SECRET = "AKIA" + "ABCDEFGHIJKLMNOP"
REFERENCE = "Deploy used the credential at vault path secret/ci/deploy-key.\n"


def event(
    root: Path, *, tool: str = "Write", path: str = "docs/ledger/entry.md", **inputs: object
) -> dict[str, object]:
    return {
        "hook_event_name": "PreToolUse",
        "cwd": str(root),
        "tool_name": tool,
        "tool_input": {"file_path": path, **inputs},
    }


@pytest.fixture
def guard(monkeypatch: pytest.MonkeyPatch) -> Callable[[object], int]:
    def run(payload: object) -> int:
        monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(payload)))
        return ledger_guard.main()

    return run


def test_write_allows_reference_and_blocks_secret(
    tmp_path: Path, guard: Callable[[object], int], capsys: pytest.CaptureFixture[str]
) -> None:
    assert guard(event(tmp_path, content=REFERENCE)) == 0
    assert guard(event(tmp_path, content=SECRET)) == 2
    output = capsys.readouterr()
    assert SECRET not in output.out + output.err


def test_enforced_scan_does_not_honor_ignore_markers(
    tmp_path: Path, guard: Callable[[object], int]
) -> None:
    assert guard(event(tmp_path, content=SECRET + " scrub:ignore")) == 2


@pytest.mark.parametrize(
    "name", [SECRET + ".md", "person@example.com.md", SECRET + " scrub:ignore.md"]
)
def test_ledger_filenames_are_scanned(
    tmp_path: Path, guard: Callable[[object], int], name: str
) -> None:
    assert guard(event(tmp_path, path="docs/ledger/" + name, content=REFERENCE)) == 2


@pytest.mark.parametrize(
    "path",
    [
        "notes.md",
        ".claude/log/entry.md",
        ".claude/hooks/scrub.py",
        ".claude/agents/rand.md",
        "docs/ledger/../settings.json",
    ],
)
def test_only_ledger_writes_are_allowed(
    tmp_path: Path, guard: Callable[[object], int], path: str
) -> None:
    assert guard(event(tmp_path, path=path, content=REFERENCE)) == 2


def test_relative_paths_use_event_cwd(
    tmp_path: Path, guard: Callable[[object], int], monkeypatch: pytest.MonkeyPatch
) -> None:
    project = tmp_path / "project"
    project.mkdir()
    monkeypatch.chdir(tmp_path)
    assert guard(event(project, content=REFERENCE)) == 0
    assert guard(event(project, path=str(project / "docs/ledger/entry.md"), content=REFERENCE)) == 0


@pytest.mark.parametrize("component", ["docs", "docs/ledger", "docs/ledger/entry.md"])
def test_symlink_paths_are_blocked(
    tmp_path: Path, guard: Callable[[object], int], component: str
) -> None:
    link = tmp_path / component
    link.parent.mkdir(parents=True, exist_ok=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    link.symlink_to(outside)
    assert guard(event(tmp_path, content=REFERENCE)) == 2


def test_hardlinked_targets_are_blocked(tmp_path: Path, guard: Callable[[object], int]) -> None:
    outside = tmp_path / "outside.md"
    outside.write_text(REFERENCE, encoding="utf-8")
    target = tmp_path / "docs/ledger/entry.md"
    target.parent.mkdir(parents=True)
    os.link(outside, target)
    assert guard(event(tmp_path, content=REFERENCE)) == 2


def test_edit_scans_full_result(tmp_path: Path, guard: Callable[[object], int]) -> None:
    target = tmp_path / "docs/ledger/entry.md"
    target.parent.mkdir(parents=True)
    target.write_text(SECRET[:-1] + "\nbefore\n", encoding="utf-8")
    assert guard(event(tmp_path, tool="Edit", old_string="O\n", new_string="OP\n")) == 2
    target.write_text(SECRET + "\nbefore\n", encoding="utf-8")
    assert guard(event(tmp_path, tool="Edit", old_string="before", new_string="after")) == 2
    assert (
        guard(
            event(
                tmp_path,
                tool="Edit",
                old_string=SECRET,
                new_string="vault path secret/ci/deploy-key",
            )
        )
        == 0
    )


def test_edit_requires_exact_unambiguous_matches(
    tmp_path: Path, guard: Callable[[object], int]
) -> None:
    target = tmp_path / "docs/ledger/entry.md"
    target.parent.mkdir(parents=True)
    target.write_text("before before", encoding="utf-8")
    assert guard(event(tmp_path, tool="Edit", old_string="before", new_string="after")) == 2
    assert guard(event(tmp_path, tool="Edit", old_string="missing", new_string="after")) == 2
    assert guard(event(tmp_path, tool="Edit", old_string="", new_string="after")) == 2
    assert (
        guard(
            event(tmp_path, tool="Edit", old_string="before", new_string="after", replace_all=True)
        )
        == 0
    )


@pytest.mark.parametrize("payload", [None, [], {}, {"cwd": ".", "tool_name": "Write"}])
def test_malformed_events_block(guard: Callable[[object], int], payload: object) -> None:
    assert guard(payload) == 2


@pytest.mark.parametrize("status", [2, 3, -9])
def test_scanner_failures_block(
    tmp_path: Path, guard: Callable[[object], int], monkeypatch: pytest.MonkeyPatch, *, status: int
) -> None:
    def failed(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess([], status)

    monkeypatch.setattr(ledger_guard.subprocess, "run", failed)
    assert guard(event(tmp_path, content=REFERENCE)) == 2
