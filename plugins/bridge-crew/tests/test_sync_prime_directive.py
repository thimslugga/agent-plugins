from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

import sync_prime_directive as sync

if TYPE_CHECKING:
    from pathlib import Path

DIRECTIVE = f"head\n{sync.START}\nrule one\n{sync.END}\ntail\n"
AGENT = f"---\nname: x\n---\nbody\n{sync.START}\nold text\n{sync.END}\nmore\n"


def test_extract_block_keeps_markers(tmp_path: Path) -> None:
    source = tmp_path / sync.SOURCE_NAME
    source.write_text(DIRECTIVE, encoding="utf-8")
    assert sync.extract_block(source) == f"{sync.START}\nrule one\n{sync.END}"


def test_extract_block_exits_without_markers(tmp_path: Path) -> None:
    source = tmp_path / sync.SOURCE_NAME
    source.write_text("no markers\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        sync.extract_block(source)


def test_inject_replaces_only_the_marked_region(tmp_path: Path) -> None:
    agent = tmp_path / "x.md"
    agent.write_text(AGENT, encoding="utf-8")
    block = f"{sync.START}\nnew text\n{sync.END}"
    assert sync.inject(agent, block) is True
    text = agent.read_text(encoding="utf-8")
    assert "new text" in text
    assert "old text" not in text
    assert text.startswith("---\nname: x\n---\nbody\n")
    assert text.endswith("\nmore\n")


def test_inject_is_idempotent(tmp_path: Path) -> None:
    agent = tmp_path / "x.md"
    agent.write_text(AGENT, encoding="utf-8")
    block = f"{sync.START}\nnew text\n{sync.END}"
    sync.inject(agent, block)
    assert sync.inject(agent, block) is False


def test_inject_skips_files_without_markers(tmp_path: Path) -> None:
    agent = tmp_path / "x.md"
    agent.write_text("no markers\n", encoding="utf-8")
    assert sync.inject(agent, f"{sync.START}\nx\n{sync.END}") is False
    assert agent.read_text(encoding="utf-8") == "no markers\n"


def test_repository_agents_are_in_sync(repo_root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("sys.argv", ["sync", "-d", str(repo_root / "agents"), "--check"])
    assert sync.main() == 0


def test_check_does_not_write_stale_files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / sync.SOURCE_NAME).write_text(DIRECTIVE, encoding="utf-8")
    agent = tmp_path / "x.md"
    agent.write_text(AGENT, encoding="utf-8")

    def unexpected_write(self: Path, data: str, **kwargs: object) -> int:
        pytest.fail("--check must not write")

    monkeypatch.setattr(type(agent), "write_text", unexpected_write)
    monkeypatch.setattr("sys.argv", ["sync", "-d", str(tmp_path), "--check"])
    assert sync.main() == 1
    assert agent.read_text() == AGENT
