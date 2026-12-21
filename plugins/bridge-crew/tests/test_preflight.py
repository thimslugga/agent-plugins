from __future__ import annotations

import json
import shlex
from typing import TYPE_CHECKING

import pytest

import preflight

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(
    ("variable", "value", "harmful"),
    [
        ("CLAUDE_CODE_SUBAGENT_MODEL", "sonnet", True),
        ("CLAUDE_CODE_SUBAGENT_MODEL", "inherit", False),
        ("CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH", "1", True),
        ("CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH", "3", False),
        ("CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS", "2", True),
        ("CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS", "20", False),
        ("CLAUDE_CODE_ENABLE_TASKS", "0", True),
        ("CLAUDE_CODE_ENABLE_TASKS", "1", False),
        ("CLAUDE_CODE_DISABLE_BACKGROUND_TASKS", "1", True),
        ("CLAUDE_CODE_DISABLE_BACKGROUND_TASKS", "0", False),
        ("CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS", "not-a-number", False),
    ],
)
def test_harmful_values(variable: str, value: str, harmful: bool) -> None:
    assert preflight.CHECKS[variable]["harmful"](value) is harmful


def test_environment_scan_reports_set_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in preflight.CHECKS:
        monkeypatch.delenv(name, raising=False)
    assert preflight.scan_environment() == []
    monkeypatch.setenv("CLAUDE_CODE_SUBAGENT_MODEL", "haiku")
    [finding] = preflight.scan_environment()
    assert finding["var"] == "CLAUDE_CODE_SUBAGENT_MODEL"
    assert finding["severity"] == "CRITICAL"


def write_agent(folder: Path, name: str, command: str | None) -> None:
    hook = (
        f'hooks:\n  PreToolUse:\n    - matcher: "Bash"\n      hooks:\n'
        f"        - type: command\n          command: \"python3 '{command}' || exit 2\"\n"
        if command
        else ""
    )
    (folder / f"{name}.md").write_text(f"---\nname: {name}\nmodel: opus\n{hook}---\nbody\n")


def test_missing_hook_script_is_critical(tmp_path: Path) -> None:
    write_agent(tmp_path, "chekov", str(tmp_path / "gone" / "readonly_bash.py"))
    [finding] = preflight.scan_hooks(tmp_path)
    assert finding["severity"] == "CRITICAL"
    assert finding["var"] == "HOOK:chekov"


def test_present_hook_script_and_source_placeholder_are_fine(tmp_path: Path) -> None:
    script = tmp_path / "readonly_bash.py"
    script.write_text("", encoding="utf-8")
    write_agent(tmp_path, "chekov", str(script))
    write_agent(tmp_path, "computer", "__CREW_HOOKS__/readonly_bash.py")
    write_agent(tmp_path, "rand", "__CREW_HOOKS__/ledger_guard.py")
    assert preflight.scan_hooks(tmp_path) == []


def test_roster_shows_the_override(tmp_path: Path) -> None:
    write_agent(tmp_path, "spock", None)
    (tmp_path / "prime-directive.md").write_text("no frontmatter name\n", encoding="utf-8")
    override = preflight.Finding(
        var="CLAUDE_CODE_SUBAGENT_MODEL", value="haiku", origin="process environment"
    )
    assert preflight.effective_roster(tmp_path, []) == [("spock", "opus", "opus")]
    assert preflight.effective_roster(tmp_path, [override]) == [("spock", "opus", "haiku")]


def test_hook_output_is_silent_when_clean() -> None:
    assert '"suppressOutput": true' in preflight.render_hook([])


def test_hook_report_command_uses_the_actual_script_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    script = tmp_path / "O'Brien crew" / "hooks" / "preflight.py"
    monkeypatch.setattr(preflight, "__file__", str(script))
    monkeypatch.setenv("CLAUDE_CODE_SUBAGENT_MODEL", "haiku")
    report = json.loads(preflight.render_hook(preflight.scan_environment()))
    command = report["systemMessage"].rsplit(". Run ", 1)[1].removesuffix(" for detail.")
    assert shlex.split(command) == ["python3", str(script)]
