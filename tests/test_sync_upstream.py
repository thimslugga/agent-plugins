"""Tests for scripts/sync-upstream.py, against a local git repository."""

from __future__ import annotations

from importlib import util
from pathlib import Path
import subprocess  # ruff: ignore[suspicious-subprocess-import] - builds the upstream fixture
import sys
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from types import ModuleType

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "sync-upstream.py"


def load() -> ModuleType:
    spec = util.spec_from_file_location("sync_upstream", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses looks the module up by name
    spec.loader.exec_module(module)
    return module


sync = load()


def git(repo: Path, *args: str) -> str:
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
    command = ["git", *identity, *args]
    done = subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true]
        command, cwd=repo, check=True, capture_output=True, text=True
    )
    return done.stdout.strip()


def commit(repo: Path) -> str:
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "x")
    return git(repo, "rev-parse", "HEAD")


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    path = tmp_path / "upstream"
    (path / "skills" / "one").mkdir(parents=True)
    (path / "skills" / "one" / "SKILL.md").write_text("one\n", encoding="utf-8")
    script = path / "skills" / "one" / "run.sh"
    script.write_text("#!/bin/sh\n", encoding="utf-8")
    script.chmod(0o755)
    (path / "LICENSE").write_text("terms\n", encoding="utf-8")
    (path / "README.md").write_text("not copied\n", encoding="utf-8")
    git(path, "init", "-q")
    return path


@pytest.fixture
def root(tmp_path: Path) -> Path:
    path = tmp_path / "root"
    (path / "plugins" / "demo").mkdir(parents=True)
    return path


def pin(root: Path, repo: Path | str, sha: str, *, dest: str = "plugins/demo/skills") -> None:
    (root / "upstreams.toml").write_text(
        f'[demo]\nrepo = "{repo}"\nsha = "{sha}"\npath = "skills"\ndest = "{dest}"\n',
        encoding="utf-8",
    )


def test_sync_copies_tree_and_check_passes(root: Path, repo: Path) -> None:
    sha = commit(repo)
    pin(root, repo, sha)

    assert sync.run(root, [], check=False) == 0

    plugin = root / "plugins" / "demo"
    assert (plugin / "skills" / "one" / "SKILL.md").read_text(encoding="utf-8") == "one\n"
    assert (plugin / "skills" / "one" / "run.sh").stat().st_mode & 0o100
    assert (plugin / "LICENSE").read_text(encoding="utf-8") == "terms\n"
    assert sha in (plugin / "UPSTREAM.md").read_text(encoding="utf-8")
    assert sorted(p.name for p in plugin.iterdir()) == ["LICENSE", "UPSTREAM.md", "skills"]
    assert sync.run(root, ["demo"], check=True) == 0


def test_new_pin_removes_files_deleted_upstream(root: Path, repo: Path) -> None:
    pin(root, repo, commit(repo))
    sync.run(root, [], check=False)
    (repo / "skills" / "one" / "run.sh").unlink()
    (repo / "skills" / "one" / "SKILL.md").write_text("two\n", encoding="utf-8")
    pin(root, repo, commit(repo))

    assert sync.run(root, [], check=True) == 1
    assert sync.run(root, [], check=False) == 0

    skill = root / "plugins" / "demo" / "skills" / "one"
    assert [p.name for p in skill.iterdir()] == ["SKILL.md"]
    assert (skill / "SKILL.md").read_text(encoding="utf-8") == "two\n"


def test_check_reports_edits_and_writes_nothing(
    root: Path, repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pin(root, repo, commit(repo))
    sync.run(root, [], check=False)
    skill = root / "plugins" / "demo" / "skills" / "one"
    (skill / "SKILL.md").write_text("edited\n", encoding="utf-8")
    (skill / "extra.md").write_text("mine\n", encoding="utf-8")
    (skill / "run.sh").unlink()

    assert sync.run(root, [], check=True) == 1

    out = capsys.readouterr().out
    assert "differs: skills/one/SKILL.md" in out
    assert "not upstream: skills/one/extra.md" in out
    assert "missing: skills/one/run.sh" in out
    assert (skill / "SKILL.md").read_text(encoding="utf-8") == "edited\n"


def test_refuses_to_replace_files_it_did_not_write(root: Path, repo: Path) -> None:
    pin(root, repo, commit(repo))
    own = root / "plugins" / "demo" / "skills" / "own.md"
    own.parent.mkdir()
    own.write_text("mine\n", encoding="utf-8")

    with pytest.raises(sync.SyncError, match="did not write"):
        sync.run(root, [], check=False)

    assert own.read_text(encoding="utf-8") == "mine\n"


def test_refuses_symlinks(root: Path, repo: Path) -> None:
    (repo / "skills" / "one" / "link").symlink_to("/etc/hostname")
    pin(root, repo, commit(repo))

    with pytest.raises(sync.SyncError, match="symlinks: skills/one/link"):
        sync.run(root, [], check=False)

    assert not (root / "plugins" / "demo" / "skills").exists()


def test_failed_fetch_keeps_the_old_copy(root: Path, repo: Path, tmp_path: Path) -> None:
    sha = commit(repo)
    pin(root, repo, sha)
    sync.run(root, [], check=False)
    pin(root, tmp_path / "absent", sha)

    with pytest.raises(sync.SyncError, match="git fetch"):
        sync.run(root, [], check=False)

    assert (root / "plugins" / "demo" / "skills" / "one" / "SKILL.md").is_file()


@pytest.mark.parametrize("dest", ["plugins", "plugins/demo", "../out/a/b", "plugins/../a/b"])
def test_rejects_dest_outside_a_plugin(root: Path, dest: str) -> None:
    pin(root, "repo", "a" * 40, dest=dest)
    with pytest.raises(sync.SyncError, match="dest must be"):
        sync.load_config(root)


@pytest.mark.parametrize("sha", ["main", "abc1234", "A" * 40])
def test_rejects_anything_but_a_full_sha(root: Path, sha: str) -> None:
    pin(root, "repo", sha)
    with pytest.raises(sync.SyncError, match="full 40-character"):
        sync.load_config(root)


def test_rejects_missing_key_and_unknown_name(root: Path) -> None:
    pin(root, "repo", "a" * 40)
    with pytest.raises(sync.SyncError, match=r"not in upstreams\.toml: nope"):
        sync.run(root, ["nope"], check=True)
    (root / "upstreams.toml").write_text('[demo]\nrepo = "x"\n', encoding="utf-8")
    with pytest.raises(sync.SyncError, match="needs exactly"):
        sync.load_config(root)
