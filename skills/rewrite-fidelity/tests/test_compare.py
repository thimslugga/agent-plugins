"""Unit tests for fidelity.compare and fidelity.result_of."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from types import ModuleType


def test_identical_text_has_no_findings(*, fidelity: ModuleType) -> None:
    text = "Run `make test` before 5 PM, unless the build is red."

    assert fidelity.compare(text, text) == []


@pytest.mark.parametrize(
    ("original", "rewrite"),
    [
        ("Wait 30 seconds.", "Wait 45 seconds."),
        ("Run `make test`.", "Run `make check`."),
        ("You must restart.", "You may restart."),
        ("Do not restart.", "Restart."),
    ],
    ids=["number", "code-literal", "modality", "negation"],
)
def test_meaning_change_is_reported(original: str, rewrite: str, *, fidelity: ModuleType) -> None:
    findings = fidelity.compare(original, rewrite)

    assert any(f["severity"] == "error" for f in findings)


@pytest.mark.parametrize(
    ("findings", "strict", "expected"),
    [
        ([], False, "PASS"),
        ([{"severity": "warn"}], False, "PASS WITH WARNINGS"),
        ([{"severity": "warn"}], True, "FAIL"),
        ([{"severity": "error"}], False, "FAIL"),
    ],
    ids=["clean", "warning", "warning-strict", "error"],
)
def test_result_of(
    findings: list[dict[str, str]], strict: bool, expected: str, *, fidelity: ModuleType
) -> None:
    assert fidelity.result_of(findings, strict=strict) == expected
