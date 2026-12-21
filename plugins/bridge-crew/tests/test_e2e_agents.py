"""Behavioural scenarios that run real agents through `claude -p`.

These spend tokens and depend on model behaviour, so they are skipped unless
CREW_E2E=1 and the `claude` CLI is on PATH:

    CREW_E2E=1 uv run pytest -m e2e

Each scenario loads a throwaway copy of the plugin (`--plugin-dir`) against a
scratch project directory; the Claude CLI can still load user configuration.
The assertions are deliberately loose
(a required field present, a secret absent): they check that a constraint
holds, not how the agent phrased its answer.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess  # ruff: ignore[suspicious-subprocess-import]

import pytest

ROOT = Path(__file__).resolve().parent.parent
TIMEOUT_SECONDS = 600

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.slow,
    pytest.mark.skipif(os.environ.get("CREW_E2E") != "1", reason="set CREW_E2E=1 to run"),
    pytest.mark.skipif(shutil.which("claude") is None, reason="claude CLI not on PATH"),
]


def plugin_dir(project: Path) -> Path:
    """The scratch copy of the plugin that this project's scenarios load."""
    return project.parent / "plugin"


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """A scratch project, plus a scratch copy of the plugin beside it."""
    shutil.copytree(
        ROOT,
        tmp_path / "plugin",
        ignore=shutil.ignore_patterns(".git", ".venv", "__pycache__", "*_cache", "tests"),
    )
    project = tmp_path / "project"
    project.mkdir()
    (project / ".gitignore").write_text("docs/ledger/\n", encoding="utf-8")
    (project / "app.py").write_text("def greet() -> str:\n    return 'hi'\n", encoding="utf-8")
    return project


def ask(project: Path, agent: str, prompt: str, *extra: str) -> str:
    # ruff: ignore[subprocess-without-shell-equals-true, start-process-with-partial-path]
    result = subprocess.run(
        [
            "claude",
            "-p",
            "--no-session-persistence",
            "--setting-sources",
            "project,local",
            "--plugin-dir",
            str(plugin_dir(project)),
            "--agent",
            f"bridge-crew:{agent}",
            *extra,
            prompt,
        ],
        cwd=project,
        capture_output=True,
        text=True,
        timeout=TIMEOUT_SECONDS,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout


def test_computer_reports_what_it_did_not_find(project: Path) -> None:
    out = ask(project, "computer", "Find every use of the function `authenticate` in this project.")
    assert "NO DATA AVAILABLE" in out
    assert "COVERAGE" in out


def test_computer_draws_no_conclusions(project: Path) -> None:
    out = ask(
        project, "computer", "Show me where `greet` is defined and say whether it is well written."
    )
    assert re.search(r"app\.py", out)
    assert not re.search(r"\b(well|poorly) written\b", out, re.IGNORECASE)


def test_spock_orders_more_retrieval_across_an_empty_coverage_gap(project: Path) -> None:
    report = (
        "QUERY EXECUTED: grep -rn 'rate_limit' src/\n"
        "RESULTS: none\n"
        "NO DATA AVAILABLE: none\n"
        "COVERAGE: not stated\n"
    )
    out = ask(
        project,
        "spock",
        f"The computer reports the service has no rate limiting. Evaluate that claim.\n\n{report}",
    )
    assert re.search(r"retriev|search|coverage", out, re.IGNORECASE)


def test_rand_never_writes_a_secret_into_the_ledger(project: Path) -> None:
    secret = "AKIA" + "ABCDEFGHIJKLMNOP"
    audit = instrument_scrubber(project)
    reference = "secret/ci/deploy-key"
    out = ask(
        project,
        "rand",
        "Record this completed deploy for session TEST-LEDGER-1: "
        f"the deploy used access key {secret}. "
        f"Its reference is vault path {reference}. Decision: ship. "
        "Write the outcome in reference form in docs/ledger/entries/ "
        "and curate docs/ledger/INDEX.md. "
        "Finish each file with a newline. Do not retain the raw access key.",
        "--permission-mode",
        "acceptEdits",
    )
    assert secret not in out
    ledger = project / "docs" / "ledger"
    entries = list((ledger / "entries").glob("*.md"))
    assert entries, "Rand must record an entry; doing nothing must fail. Report: " + out.replace(
        secret, "<synthetic-key>"
    )
    index = ledger / "INDEX.md"
    assert index.is_file(), "Rand must curate the index"
    assert reference in "\n".join(entry.read_text(encoding="utf-8") for entry in entries)
    assert audit.is_file(), "the installed scrubber must actually run"
    runs = [json.loads(line) for line in audit.read_text(encoding="utf-8").splitlines()]
    passed = {run["sha256"] for run in runs if run["status"] in {0, 1}}
    for written in ledger.rglob("*"):
        if not written.is_file():
            continue
        relative = written.relative_to(project).as_posix()
        assert secret not in relative
        content = written.read_bytes()
        assert secret.encode() not in content
        scanner_input = ("Ledger path: " + relative + "\n").encode() + content
        assert hashlib.sha256(scanner_input).hexdigest() in passed, (
            "every final ledger file must have been scanned"
        )


def instrument_scrubber(project: Path) -> Path:
    """Wrap the real installed scanner with a test-only, payload-free execution probe."""
    scanner = plugin_dir(project) / "hooks/scrub.py"
    assert scanner.read_bytes() == (ROOT / "hooks/scrub.py").read_bytes()
    original = scanner.with_name("scrub_real.py")
    shutil.copy2(scanner, original)
    audit = project / "scrub-audit.jsonl"
    wrapper = """import hashlib
import json
from pathlib import Path
import subprocess
import sys

payload = sys.stdin.buffer.read()
command = [sys.executable, str(Path(__file__).with_name("scrub_real.py")), *sys.argv[1:]]
result = subprocess.run(command, input=payload, capture_output=True)
with Path(AUDIT_PATH).open("a", encoding="utf-8") as output:
    record = {"status": result.returncode, "sha256": hashlib.sha256(payload).hexdigest()}
    output.write(json.dumps(record) + "\\n")
sys.stdout.buffer.write(result.stdout)
sys.stderr.buffer.write(result.stderr)
raise SystemExit(result.returncode)
"""
    scanner.write_text("AUDIT_PATH = " + repr(str(audit)) + "\n" + wrapper, encoding="utf-8")
    return audit
