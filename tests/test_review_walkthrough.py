"""Check walkthrough capture and rendering with non-default Git settings."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess  # ruff: ignore[suspicious-subprocess-import] - exercise the Git and renderer CLIs
import sys
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import pytest


def test_render_committed_patch_with_no_prefix_and_autocrlf(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    renderer = (
        Path(__file__).resolve().parents[1]
        / "plugins/builder/skills/review-walkthrough/scripts/render_walkthrough.py"
    )
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*args: str) -> bytes:
        return subprocess.check_output(["git", *args], cwd=repo)  # ruff: ignore[subprocess-without-shell-equals-true, start-process-with-partial-path] - fixed fixture commands

    git("init", "-q")
    git("config", "user.email", "review@example.org")
    git("config", "user.name", "Reviewer")
    git("config", "diff.noprefix", "true")
    git("config", "core.autocrlf", "input")
    source = repo / "feature.txt"
    source.write_bytes(b"original\r\n")
    git("add", "feature.txt")
    git("commit", "-qm", "base")
    source.write_bytes(b"committed\r\n")
    git("commit", "-qam", "head")
    source.write_bytes(b"uncommitted\r\n")

    patch = git(
        "diff",
        "--no-ext-diff",
        "--no-textconv",
        "--no-color",
        "--src-prefix=a/",
        "--dst-prefix=b/",
        "HEAD^",
        "HEAD",
        "--",
    )
    assert patch.startswith(b"diff --git a/feature.txt b/feature.txt\n")
    assert b"+committed\n" in patch
    assert b"uncommitted" not in patch
    patch_path = tmp_path / "captured.patch"
    patch_path.write_bytes(patch)
    data_path = tmp_path / "data.json"
    data_path.write_text(
        json.dumps(
            {
                "title": "Feature review",
                "steps": [
                    {
                        "sha": "step-1",
                        "message": "Change feature",
                        "files": ["feature.txt"],
                        "diff": patch.decode(),
                    }
                ],
                "explanations": ["Update the feature value."],
                "reviews": [[]],
                "pr_meta": None,
            }
        ),
        encoding="utf-8",
    )
    output = tmp_path / "walkthrough.html"
    subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true] - local renderer with fixture paths
        [sys.executable, renderer, "--input", data_path, "--diff", patch_path, "--output", output],
        cwd=repo,
        check=True,
    )
    assert "Feature review" in output.read_text(encoding="utf-8")
