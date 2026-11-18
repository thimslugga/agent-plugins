"""Load the hyphenated skill script for tests without changing Python's import path."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from types import ModuleType

SCRIPT_PATH = Path(__file__).resolve().parent / "scripts" / "rewrite-fidelity.py"


def pytest_configure(config: pytest.Config) -> None:
    """Register this skill's markers even when a parent config is in charge."""
    config.addinivalue_line("markers", "slow: tests with longer execution times")
    config.addinivalue_line("markers", "integration: tests that use external services or tools")


@pytest.fixture(scope="session")
def fidelity() -> ModuleType:
    """Load the script once and expose its functions to the test suite."""
    spec = importlib.util.spec_from_file_location("rewrite_fidelity", SCRIPT_PATH)
    if spec is None or spec.loader is None:
        message = f"Cannot load {SCRIPT_PATH}"
        raise ImportError(message)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
