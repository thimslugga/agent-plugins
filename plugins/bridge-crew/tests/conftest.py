"""Shared fixtures: locations in the repository and parsed agent definitions."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re

import pytest

ROOT = Path(__file__).resolve().parent.parent
FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n(.*)\Z", re.DOTALL)


@dataclass(frozen=True)
class Agent:
    """One agent file: raw frontmatter lines, parsed top-level scalars, and body."""

    path: Path
    keys: list[str]
    fields: dict[str, str]
    body: str

    @property
    def name(self) -> str:
        """The agent's `name` field."""
        return self.fields["name"]

    @property
    def tools(self) -> list[str]:
        """The `tools` allowlist, split on top-level commas (parentheses respected)."""
        raw = self.fields.get("tools", "")
        return [t.strip() for t in re.split(r",\s*(?![^()]*\))", raw) if t.strip()]


def _parse(path: Path) -> Agent | None:
    match = FRONTMATTER.match(path.read_text(encoding="utf-8"))
    if not match:
        return None
    keys: list[str] = []
    fields: dict[str, str] = {}
    for line in match.group(1).splitlines():
        top = re.match(r"^([A-Za-z][A-Za-z0-9]*):\s*(.*)$", line)
        if top:
            keys.append(top.group(1))
            fields[top.group(1)] = top.group(2).strip()
    return Agent(path, keys, fields, match.group(2))


@pytest.fixture(scope="session")
def repo_root() -> Path:
    """Repository root."""
    return ROOT


@pytest.fixture(scope="session")
def agents() -> dict[str, Agent]:
    """Every loadable agent (a file with a `name`), keyed by name."""
    found = {}
    for path in sorted((ROOT / "agents").rglob("*.md")):
        agent = _parse(path)
        if agent and "name" in agent.fields:
            found[agent.name] = agent
    return found
