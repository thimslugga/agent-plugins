"""Command-line behaviour of scripts/rewrite-fidelity.py: exit codes, JSON output, flags."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from types import ModuleType

    import pytest

ASSETS = Path(__file__).resolve().parent.parent / "assets"
ORIGINAL = "Retry at most 3 times."
REWRITE = "Retry 3 times."


def _write(tmp_path: Path, original: str, rewrite: str) -> list[str]:
    (tmp_path / "original.txt").write_text(original, encoding="utf-8")
    (tmp_path / "rewrite.txt").write_text(rewrite, encoding="utf-8")
    return [str(tmp_path / "original.txt"), str(tmp_path / "rewrite.txt")]


def test_selftest_passes(*, fidelity: ModuleType) -> None:
    assert fidelity.main(["--selftest"]) == 0


def test_missing_arguments_is_usage_error(*, fidelity: ModuleType) -> None:
    assert fidelity.main([]) == 2


def test_both_stdin_is_usage_error(*, fidelity: ModuleType) -> None:
    assert fidelity.main(["-", "-"]) == 2


def test_identical_text_passes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], *, fidelity: ModuleType
) -> None:
    argv = _write(tmp_path, ORIGINAL, ORIGINAL)

    assert fidelity.main(argv) == 0
    assert "RESULT: PASS" in capsys.readouterr().out


def test_dropped_bound_fails(tmp_path: Path, *, fidelity: ModuleType) -> None:
    assert fidelity.main(_write(tmp_path, ORIGINAL, REWRITE)) == 1


def test_json_output_shape(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], *, fidelity: ModuleType
) -> None:
    argv = _write(tmp_path, ORIGINAL, REWRITE)

    assert fidelity.main(["--json", *argv]) == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["result"] == "FAIL"
    assert payload["findings"]
    assert {"severity", "check", "message"} <= set(payload["findings"][0])


def test_ignore_skips_matching_checks(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], *, fidelity: ModuleType
) -> None:
    argv = _write(tmp_path, ORIGINAL, REWRITE)
    fidelity.main(["--json", *argv])
    checks = {f["check"] for f in json.loads(capsys.readouterr().out)["findings"]}

    ignored = ",".join(sorted(checks))
    assert fidelity.main(["--json", "--ignore", ignored, *argv]) == 0


def test_warnings_only_pass_by_default_and_fail_when_strict(
    capsys: pytest.CaptureFixture[str], *, fidelity: ModuleType
) -> None:
    example = ASSETS / "en-good-split"
    argv = [str(example / "original.txt"), str(example / "rewrite.txt")]

    assert fidelity.main(["--json", *argv]) == 0
    lenient = json.loads(capsys.readouterr().out)
    assert lenient["result"] == "PASS WITH WARNINGS"
    assert {f["severity"] for f in lenient["findings"]} == {"warn"}

    assert fidelity.main(["--json", "--strict", *argv]) == 1
    assert json.loads(capsys.readouterr().out)["result"] == "FAIL"


def test_strict_text_verdict_matches_exit_code(
    capsys: pytest.CaptureFixture[str], *, fidelity: ModuleType
) -> None:
    example = ASSETS / "en-good-split"
    argv = [str(example / "original.txt"), str(example / "rewrite.txt")]

    assert fidelity.main(["--strict", *argv]) == 1
    output = capsys.readouterr().out
    assert output.rstrip().endswith("RESULT: FAIL")
    assert "RESULT: PASS" not in output
