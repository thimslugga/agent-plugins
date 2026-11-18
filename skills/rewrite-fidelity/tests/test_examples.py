"""Run every example under assets/ and check the exit code against its expected-exit file."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from collections.abc import Sequence
    from types import ModuleType

ASSETS = Path(__file__).resolve().parent.parent / "assets"
EXAMPLES = sorted(p for p in ASSETS.iterdir() if (p / "expected-exit").is_file())


def test_examples_are_discovered() -> None:
    assert len(EXAMPLES) >= 5


@pytest.mark.parametrize("example", EXAMPLES, ids=[p.name for p in EXAMPLES])
def test_example_exit_code(
    example: Path, capsys: pytest.CaptureFixture[str], *, fidelity: ModuleType
) -> None:
    expected = int((example / "expected-exit").read_text(encoding="utf-8").strip())
    argv: Sequence[str] = [str(example / "original.txt"), str(example / "rewrite.txt")]

    assert fidelity.main(argv) == expected
    assert "RESULT:" in capsys.readouterr().out
