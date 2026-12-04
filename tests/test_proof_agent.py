"""Regressions for Proof Agent's capture and verdict CLI."""

from __future__ import annotations

from argparse import Namespace
from importlib import import_module
import json
from pathlib import Path
import re
import subprocess  # ruff: ignore[suspicious-subprocess-import] - exercise the CLI in a fixture repo
import sys
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from types import ModuleType

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "plugins"
    / "builder"
    / "skills"
    / "proof-agent"
    / "scripts"
    / "proof.py"
)


def run(repo: Path, *command: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true] - fixed test commands
        command, cwd=repo, capture_output=True, text=True, check=False
    )


@pytest.fixture
def review_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    run(repo, "git", "init", "-q").check_returncode()
    run(repo, "git", "config", "user.name", "Fixture").check_returncode()
    run(repo, "git", "config", "user.email", "fixture@example.invalid").check_returncode()
    run(repo, "git", "commit", "-qm", "baseline", "--allow-empty").check_returncode()
    (tmp_path / "request.md").write_text("Add a text file with two lines.\n", encoding="utf-8")
    (repo / "new.txt").write_bytes(b"first\nsecond\n")
    return repo


def proof(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return run(
        repo, sys.executable, str(SCRIPT), "--request", str(repo.parent / "request.md"), *args
    )


def get_review_id(capture: subprocess.CompletedProcess[str]) -> str:
    assert capture.returncode == 0, capture.stderr
    match = re.search(r"^Review ID: ([0-9a-f]{64})$", capture.stdout, re.MULTILINE)
    assert match is not None
    return match[1]


def test_untracked_capture_with_autocrlf(review_repo: Path) -> None:
    run(review_repo, "git", "config", "core.autocrlf", "true").check_returncode()
    captured = proof(review_repo)

    assert captured.returncode == 0, captured.stderr
    assert "+first\n+second\n" in captured.stdout


def test_report_rejects_duplicate_check_status(review_repo: Path) -> None:
    review_id = get_review_id(proof(review_repo))
    report = review_repo.parent / "verdict.json"
    report.write_text(
        '{"review_id": ' + json.dumps(review_id) + ', "verdict": "PASS", "checks": '
        '[{"criterion": "Two lines", "status": "failed", "status": "verified", '
        '"evidence": "new.txt:1-2"}]}',
        encoding="utf-8",
    )

    checked = proof(review_repo, "--report", str(report))

    assert checked.returncode == 2, checked.stdout
    assert 'Duplicate JSON field: "status"' in checked.stderr


@pytest.mark.parametrize(
    ("status", "verdict", "exit_code"),
    [("verified", "PASS", 0), ("failed", "FAIL", 1), ("unverified", "PARTIAL", 3)],
)
def test_report_is_bound_to_scoped_diff(
    review_repo: Path, *, status: str, verdict: str, exit_code: int
) -> None:
    scope = ("--path", "new.txt")
    review_id = get_review_id(proof(review_repo, *scope))
    report = review_repo.parent / "verdict.json"
    report.write_text(
        json.dumps(
            {
                "review_id": review_id,
                "verdict": verdict,
                "checks": [{"criterion": "Two lines", "status": status, "evidence": "new.txt:1-2"}],
            }
        ),
        encoding="utf-8",
    )
    (review_repo / "unrelated.txt").write_text("outside scope\n", encoding="utf-8")

    checked = proof(review_repo, *scope, "--report", str(report))

    assert (checked.returncode, checked.stdout.strip()) == (exit_code, verdict)

    (review_repo / "new.txt").write_bytes(b"first\nchanged\n")
    checked = proof(review_repo, *scope, "--report", str(report))

    assert checked.returncode == 2
    assert "does not match the current Review ID" in checked.stderr


def test_fact_evidence_changes_the_review_id_and_blocks_false_pass(review_repo: Path) -> None:
    base_id = get_review_id(proof(review_repo))
    facts = review_repo.parent / "facts.json"
    fact = {
        "criterion": "Confirm example@1.0.0 exists",
        "status": "failed",
        "evidence": "The public registry did not list this version.",
        "sources": ["https://registry.npmjs.org/example/1.0.0"],
    }
    facts.write_text(json.dumps({"base_review_id": base_id, "checks": [fact]}), encoding="utf-8")
    captured = proof(review_repo, "--facts", str(facts))
    review_id = get_review_id(captured)
    assert review_id != base_id
    assert "https://registry.npmjs.org/example/1.0.0" in captured.stdout

    report = review_repo.parent / "verdict.json"
    report.write_text(
        json.dumps(
            {
                "review_id": review_id,
                "verdict": "PASS",
                "checks": [
                    {"criterion": "Two lines", "status": "verified", "evidence": "new.txt:1-2"}
                ],
            }
        ),
        encoding="utf-8",
    )
    checked = proof(review_repo, "--facts", str(facts), "--report", str(report))
    assert checked.returncode == 2
    assert "imply FAIL" in checked.stderr

    fact["status"] = "verified"
    facts.write_text(json.dumps({"base_review_id": base_id, "checks": [fact]}), encoding="utf-8")
    checked = proof(review_repo, "--facts", str(facts), "--report", str(report))
    assert checked.returncode == 2
    assert "does not match the current Review ID" in checked.stderr

    (review_repo / "new.txt").write_bytes(b"first\nchanged\n")
    checked = proof(review_repo, "--facts", str(facts))
    assert checked.returncode == 2
    assert "facts do not match" in checked.stderr


@pytest.fixture
def fact_checker(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    pytest.importorskip("packaging")
    pytest.importorskip("yaml")
    monkeypatch.syspath_prepend(str(SCRIPT.parent))
    return import_module("fact_check")


def test_facts_cover_new_index_and_worktree_declarations(
    review_repo: Path, fact_checker: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    package = review_repo / "package.json"
    package.write_text('{"dependencies":{"existing":"1.0.0"}}', encoding="utf-8")
    run(review_repo, "git", "add", "package.json").check_returncode()
    run(review_repo, "git", "commit", "-qm", "existing dependency").check_returncode()
    package.write_text(
        '{"dependencies":{"existing":"1.0.0","new":"2.0.0","range":"^1.0.0"}}',
        encoding="utf-8",
    )
    requirements = review_repo / "requirements.txt"
    requirements.write_text("Example_Pkg==1.0\n", encoding="utf-8")
    run(review_repo, "git", "add", "requirements.txt").check_returncode()
    requirements.unlink()
    workflow = review_repo / ".github/workflows/ci.yml"
    workflow.parent.mkdir(parents=True)
    workflow.write_text(
        "jobs:\n  build:\n    steps:\n      - uses: owner/repo/subaction@v1\n"
        "      - run: |\n          uses: no/lookup@v2\n",
        encoding="utf-8",
    )
    sha = "a" * 40
    sources: dict[str, tuple[int, object]] = {
        "https://registry.npmjs.org/new/2.0.0": (200, {"version": "2.0.0"}),
        "https://pypi.org/simple/example-pkg/": (200, {"versions": ["1.0.0"]}),
        "https://api.github.com/repos/owner/repo/commits/tags%2Fv1": (200, {"sha": sha}),
        f"https://api.github.com/repos/owner/repo/contents/subaction/action.yml?ref={sha}": (
            200,
            {"type": "file"},
        ),
    }
    monkeypatch.chdir(review_repo)
    scope = fact_checker.resolve_scope(Namespace(base="HEAD", head=None, path=[]))
    checks = list(fact_checker.manifest_checks(scope, sources.__getitem__))

    assert {(check["reference"], check["snapshot"], check["line"]) for check in checks} == {
        ("new@2.0.0", "working tree", 1),
        ("owner/repo/subaction@v1", "working tree", 4),
        ("example-pkg@1.0", "index", 1),
    }
    assert {check["status"] for check in checks} == {"verified"}


def test_fact_check_reads_selected_commit_even_if_worktree_differs(
    review_repo: Path, fact_checker: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    requirements = review_repo / "requirements.txt"
    requirements.write_text("example==1.0\n", encoding="utf-8")
    run(review_repo, "git", "add", "requirements.txt").check_returncode()
    run(review_repo, "git", "commit", "-qm", "add dependency").check_returncode()
    requirements.write_text("example==2.0\n", encoding="utf-8")

    monkeypatch.chdir(review_repo)
    scope = fact_checker.resolve_scope(Namespace(base="HEAD^", head="HEAD", path=[]))
    sources = {"https://pypi.org/simple/example/": (200, {"versions": ["1.0"]})}
    checks = list(fact_checker.manifest_checks(scope, sources.__getitem__))

    assert [(check["reference"], check["snapshot"], check["status"]) for check in checks] == [
        ("example@1.0", "commit", "verified")
    ]


@pytest.mark.parametrize(
    ("project_status", "expected"),
    [(200, "failed"), (404, "unverified"), (429, "unverified")],
)
def test_npm_missing_pin_requires_public_project_confirmation(
    fact_checker: ModuleType, *, project_status: int, expected: str
) -> None:
    claim = import_module("fact_claims").Reference("npm", "example", "1.0.0")
    responses = {
        "https://registry.npmjs.org/example/1.0.0": (404, None),
        "https://registry.npmjs.org/example": (project_status, {"name": "example"}),
    }
    probe = fact_checker.Probe(responses.__getitem__)

    assert fact_checker.check_reference(claim, probe)[0] == expected
