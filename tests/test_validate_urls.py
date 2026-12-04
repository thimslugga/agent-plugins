import asyncio
import sys

import pytest

import validate_urls


@pytest.fixture
def scans(monkeypatch: pytest.MonkeyPatch) -> list[bool]:
    """Replace the network scan with a recorder of the `strict` values it was called with."""
    calls: list[bool] = []

    async def fake_main_async(strict: bool) -> int:
        await asyncio.sleep(0)
        calls.append(strict)
        return 0

    monkeypatch.setattr(validate_urls, "main_async", fake_main_async)
    return calls


def _run(monkeypatch: pytest.MonkeyPatch, *args: str) -> int:
    monkeypatch.setattr(sys, "argv", ["validate_urls.py", *args])
    return validate_urls.main()


def test_plain_run_scans_without_strict(monkeypatch: pytest.MonkeyPatch, scans: list[bool]) -> None:
    assert _run(monkeypatch) == 0
    assert scans == [False]


def test_strict_flag_scans_with_strict(monkeypatch: pytest.MonkeyPatch, scans: list[bool]) -> None:
    assert _run(monkeypatch, "--strict") == 0
    assert scans == [True]


def test_exit_code_of_scan_is_returned(monkeypatch: pytest.MonkeyPatch) -> None:
    async def failing_main_async(strict: bool) -> int:
        await asyncio.sleep(0)
        return 1

    monkeypatch.setattr(validate_urls, "main_async", failing_main_async)
    assert _run(monkeypatch) == 1


def test_help_prints_usage_and_does_not_scan(
    monkeypatch: pytest.MonkeyPatch, scans: list[bool], capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as excinfo:
        _run(monkeypatch, "--help")
    assert excinfo.value.code == 0
    out = capsys.readouterr().out
    assert "usage:" in out
    assert "--strict" in out
    assert scans == []


@pytest.mark.parametrize("args", [["--bogus"], ["--strict", "--bogus"], ["extra"]])
def test_unknown_arguments_exit_2_and_do_not_scan(
    monkeypatch: pytest.MonkeyPatch, scans: list[bool], args: list[str]
) -> None:
    with pytest.raises(SystemExit) as excinfo:
        _run(monkeypatch, *args)
    assert excinfo.value.code == 2
    assert scans == []


def test_docstring_usage_names_the_real_file() -> None:
    doc = validate_urls.__doc__ or ""
    assert "tools/validate_urls.py" in doc
    assert "validate-urls.py" not in doc
