"""Characterisation tests for the ADR and RFC validators.

`tests/golden/*.json` holds the exact stdout and exit code the validators
produced on `tests/fixtures/` before their lint clean-up. Any change to a
message, an error code, an ordering, or an exit status shows up as a diff here.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

import validate_adrs
import validate_rfcs

TESTS = Path(__file__).resolve().parent
GOLDEN = {
    "adr": json.loads((TESTS / "golden" / "adr.json").read_text(encoding="utf-8")),
    "rfc": json.loads((TESTS / "golden" / "rfc.json").read_text(encoding="utf-8")),
}
CASES = [(kind, name) for kind, cases in GOLDEN.items() for name in sorted(cases)]


def fixture_dir(kind: str, name: str) -> Path:
    base = TESTS / "fixtures"
    if name == "missing_dir":
        return base / "does-not-exist"
    return base / name if kind == "adr" else base / name / "docs" / "rfc"


def run(
    kind: str, directory: Path, *flags: str, capsys: pytest.CaptureFixture[str]
) -> tuple[int, str]:
    main = validate_adrs.main if kind == "adr" else validate_rfcs.main
    code = main([str(directory), *flags])
    return code, capsys.readouterr().out


@pytest.mark.parametrize(("kind", "name"), CASES)
@pytest.mark.parametrize("mode", ["text", "json"])
def test_output_matches_golden(
    kind: str, name: str, mode: str, *, capsys: pytest.CaptureFixture[str]
) -> None:
    expected: dict[str, Any] = GOLDEN[kind][name][mode]
    flags = ["--json"] if mode == "json" else []
    code, out = run(kind, fixture_dir(kind, name), *flags, capsys=capsys)
    assert code == expected["exit"]
    assert out == expected["stdout"]


@pytest.mark.parametrize(
    ("kind", "name"),
    [("adr", "adr_valid"), ("adr", "adr_empty"), ("rfc", "rfc_valid")],
)
def test_valid_fixtures_are_valid(kind: str, name: str, capsys: pytest.CaptureFixture[str]) -> None:
    code, out = run(kind, fixture_dir(kind, name), capsys=capsys)
    assert code == 0
    assert out.startswith("VALID")


@pytest.mark.parametrize(
    ("kind", "expected_codes"),
    [
        (
            "adr",
            {
                "supersession.reciprocal",
                "reference.self",
                "id.duplicate",
                "section.empty",
                "index.generated",
            },
        ),
        (
            "rfc",
            {
                "updated.order",
                "adr.resolve",
                "decision.open",
                "decision.missing",
                "outcome.status",
                "index.generated",
            },
        ),
    ],
)
def test_invalid_fixtures_report_their_rules(
    kind: str, expected_codes: set[str], capsys: pytest.CaptureFixture[str]
) -> None:
    name = f"{kind}_invalid"
    _, out = run(kind, fixture_dir(kind, name), "--json", capsys=capsys)
    seen = {error["code"] for error in json.loads(out)["errors"]}
    assert expected_codes <= seen


def test_every_documented_rule_is_exercised() -> None:
    """Guard the fixtures themselves: if a rule loses coverage, say which one."""
    reachable = {"adr": 25, "rfc": 28}
    for kind, cases in GOLDEN.items():
        seen: set[str] = set()
        for case in cases.values():
            payload = case["json"]["stdout"]
            if payload.startswith("{"):
                seen |= {e["code"] for e in json.loads(payload)["errors"]}
        assert len(seen) >= reachable[kind], f"{kind}: fixtures only exercise {sorted(seen)}"
