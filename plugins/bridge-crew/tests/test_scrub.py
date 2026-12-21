from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

import scrub

if TYPE_CHECKING:
    from pathlib import Path

AWS_KEY = "AKIA" + "ABCDEFGHIJKLMNOP"
GITHUB_TOKEN = "ghp_" + "a" * 36
EMAIL = "bob@example.com"
COMMIT = "a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0"


@pytest.mark.parametrize(
    ("secret", "category"),
    [
        (AWS_KEY, "AWS access key id"),
        (GITHUB_TOKEN, "GitHub token"),
        (EMAIL, "email address"),
    ],
)
def test_secrets_are_blocking_findings(secret: str, category: str) -> None:
    findings = scrub.scan(f"value {secret}\n", set())
    assert [(sev, cat) for _, sev, cat, _ in findings] == [(scrub.BLOCK, category)]


def test_findings_never_contain_the_secret() -> None:
    for _, _, _, preview in scrub.scan(f"{AWS_KEY} {GITHUB_TOKEN} {EMAIL}", set()):
        assert AWS_KEY not in preview
        assert GITHUB_TOKEN not in preview
        assert EMAIL not in preview


def test_commit_shas_pass_through() -> None:
    assert scrub.scan(f"fixed in {COMMIT}\n", set()) == []


def test_ignore_marker_skips_the_line() -> None:
    assert scrub.scan(f"{AWS_KEY}  scrub:ignore\n", set()) == []


def test_strict_mode_scans_and_redacts_ignore_markers() -> None:
    text = f"{AWS_KEY} scrub:ignore"
    assert any(f[1] == scrub.BLOCK for f in scrub.scan(text, set(), respect_ignores=False))
    assert AWS_KEY not in scrub.redact(text, set(), respect_ignores=False)


def test_allow_list_suppresses_a_literal() -> None:
    assert scrub.scan(f"mail {EMAIL}\n", {EMAIL}) == []


def test_redact_replaces_without_leaving_the_value() -> None:
    out = scrub.redact(f"key {AWS_KEY}\nmail {EMAIL}\n", set())
    assert AWS_KEY not in out
    assert EMAIL not in out
    assert "[REDACTED: AWS access key id]" in out
    assert out.endswith("\n")


def test_entropy_ranks_random_above_prose() -> None:
    assert scrub.shannon_entropy("aaaaaaaa") < scrub.shannon_entropy("a8Fk2Zq9Lm4Xr7Tv")
    assert scrub.shannon_entropy("") == pytest.approx(0.0)


@pytest.mark.parametrize(
    ("content", "expected_exit"),
    [("nothing to see here\n", 0), (f"key {AWS_KEY}\n", 2)],
)
def test_exit_codes(
    content: str,
    expected_exit: int,
    *,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    entry = tmp_path / "entry.md"
    entry.write_text(content, encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["scrub.py", str(entry)])
    assert scrub.main() == expected_exit


@pytest.mark.parametrize(
    "text",
    [
        'password: "abc def"',
        'password: "abc def',
        "password='abc def'",
        "password='abc def",
        '{"password": "abc def"}',
        "API_TOKEN=deadbeef",
        "AWS_SECRET_ACCESS_KEY=" + "a" * 40,
        "token=" + "b" * 64,
        "github_pat_" + "a" * 82,
        "glpat-" + "a" * 20,
        "sk_live_" + "a" * 24,
    ],
)
def test_common_credentials_block_and_redact_fully(text: str) -> None:
    assert any(f[1] == scrub.BLOCK for f in scrub.scan(text, set()))
    redacted = scrub.redact(text, set())
    assert "abc" not in redacted
    assert "def" not in redacted
    assert "deadbeef" not in redacted
    assert "a" * 20 not in redacted
    assert "b" * 20 not in redacted


@pytest.mark.parametrize(
    "kind", ["PRIVATE KEY", "RSA PRIVATE KEY", "OPENSSH PRIVATE KEY", "PGP PRIVATE KEY BLOCK"]
)
@pytest.mark.parametrize("closed", [True, False])
def test_private_key_redaction_removes_the_entire_block(kind: str, closed: bool) -> None:
    text = f"before\n-----BEGIN {kind}-----\n" + "KEYMATERIAL" * 8 + "\n"
    if closed:
        text += f"-----END {kind}-----\nafter\n"
    assert any(f[1] == scrub.BLOCK for f in scrub.scan(text, set()))
    redacted = scrub.redact(text, set())
    assert "KEYMATERIAL" not in redacted
    assert redacted.startswith("before\n")
    if closed:
        assert redacted.endswith("after\n")


@pytest.mark.parametrize("redact", [True, False])
def test_read_failure_blocks(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, redact: bool) -> None:
    argv = ["scrub.py", str(tmp_path / "missing.md")]
    if redact:
        argv.append("--redact")
    monkeypatch.setattr("sys.argv", argv)
    assert scrub.main() == 2


def test_missing_allow_file_blocks(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    entry = tmp_path / "entry.md"
    entry.write_text("ordinary prose", encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["scrub.py", str(entry), "--allow", str(tmp_path / "missing")])
    assert scrub.main() == 2


def test_specific_token_cannot_hide_a_larger_secret_assignment() -> None:
    text = "password=other-secret-part+" + GITHUB_TOKEN
    redacted = scrub.redact(text, set())
    assert "other-secret-part" not in redacted
    assert GITHUB_TOKEN not in redacted


def test_decode_error_blocks_without_echoing_input(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    entry = tmp_path / "entry.md"
    entry.write_bytes(b"password=do-not-echo\xff")
    monkeypatch.setattr("sys.argv", ["scrub.py", str(entry)])
    assert scrub.main() == 2
    output = capsys.readouterr()
    assert "do-not-echo" not in output.out + output.err
