import re

import pytest

import audit_skills


def _rule(code: str) -> re.Pattern[str]:
    return next(rule.regex for rule in audit_skills.SUSPICIOUS_RULES if rule.code == code)


@pytest.mark.parametrize(
    "command",
    [
        r"del /s /q C:\Windows\System32",
        r"del /q /s c:\users",
        r"DEL /S /Q C:\Users\Public",
        "del\t/sq %SystemRoot%\\..\\Windows",
    ],
)
def test_destructive_root_matches_windows_del(command: str) -> None:
    assert _rule("filesystem.destructive_root").search(command)


@pytest.mark.parametrize(
    "command",
    [
        "del /q temp.txt",
        r"del /s /q build\output",
        r"del C:\Windows\Temp\scratch.log",
        "del notes.txt",
    ],
)
def test_destructive_root_ignores_benign_del(command: str) -> None:
    assert not _rule("filesystem.destructive_root").search(command)


def test_no_rule_requires_a_literal_backslash_before_a_class_letter() -> None:
    # A doubled backslash in a raw string compiles to "literal backslash, then letter".
    mis_escaped = re.compile(r"\\\\[sSdDwWbB]")
    offenders = [
        rule.code
        for rule in audit_skills.SUSPICIOUS_RULES
        if mis_escaped.search(rule.regex.pattern)
    ]
    assert offenders == []
