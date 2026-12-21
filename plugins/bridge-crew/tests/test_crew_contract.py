"""Structural contracts the README promises about the crew, checked against the files."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

import pytest

import guard_dispatch
import ledger_guard
import readonly_bash

if TYPE_CHECKING:
    from pathlib import Path

    from conftest import Agent

READ_ONLY_BASH = {"chekov", "computer", "guardian-of-forever"}
ADVISORS = {
    "spock",
    "mccoy",
    "chekov",
    "khan",
    "mudd",
    "sarek",
    "guardian-of-forever",
    "mirror-spock",
}
WRITERS = {"Write", "Edit", "NotebookEdit"}
EXPECTED_MODELS = {
    "computer": "haiku",
    "captain-kirk": "opus",
    "spock": "opus",
    "mccoy": "opus",
    "chekov": "opus",
    "scotty": "sonnet",
    "sulu": "sonnet",
    "uhura": "sonnet",
    "rand": "sonnet",
    "mudd": "sonnet",
    "khan": "opus",
    "sarek": "opus",
    "guardian-of-forever": "opus",
    "mirror-spock": "opus",
}
# Installed for the Skill tool to discover on demand; deliberately not preloaded.
DISCOVERABLE_SKILLS = {"bridge-crew-adr", "bridge-crew-rfc"}


def test_the_crew_is_complete(agents: dict[str, Agent]) -> None:
    assert len(agents) == 14
    assert {"captain-kirk", "computer", "spock", "rand", "khan"} <= set(agents)


def test_no_agent_file_repeats_a_frontmatter_key(agents: dict[str, Agent]) -> None:
    for agent in agents.values():
        assert len(agent.keys) == len(set(agent.keys)), f"{agent.name}: duplicate key"


def test_names_match_filenames(agents: dict[str, Agent]) -> None:
    for agent in agents.values():
        assert agent.path.stem == agent.name


def test_prime_directive_file_is_not_loadable(repo_root: Path) -> None:
    text = (repo_root / "agents" / "prime-directive.md").read_text(encoding="utf-8")
    assert not re.search(r"^name:", text, re.MULTILINE)


def test_every_agent_carries_the_directive_markers(agents: dict[str, Agent]) -> None:
    for agent in agents.values():
        assert "PRIME-DIRECTIVE:START" in agent.path.read_text(encoding="utf-8"), agent.name


def test_captain_kirk_can_spawn_exactly_the_rest_of_the_crew(agents: dict[str, Agent]) -> None:
    [spawn] = [t for t in agents["captain-kirk"].tools if t.startswith("Agent(")]
    allowed = {n.strip() for n in spawn.removeprefix("Agent(").removesuffix(")").split(",")}
    crew = set(agents) - {"captain-kirk"}
    assert allowed == crew | {f"bridge-crew:{name}" for name in crew}


def test_captain_kirk_cannot_write_or_run_commands(agents: dict[str, Agent]) -> None:
    tools = set(agents["captain-kirk"].tools)
    assert not tools & (WRITERS | {"Bash"})


@pytest.mark.parametrize("name", sorted(ADVISORS))
def test_advisors_cannot_write_files(agents: dict[str, Agent], name: str) -> None:
    assert not set(agents[name].tools) & WRITERS


def test_only_the_read_only_advisors_with_bash_have_it(agents: dict[str, Agent]) -> None:
    holders = {a.name for a in agents.values() if "Bash" in a.tools}
    advisors_with_bash = holders & ADVISORS
    assert advisors_with_bash == {"chekov", "guardian-of-forever"}


@pytest.mark.parametrize("name", sorted(READ_ONLY_BASH))
def test_bash_holders_without_write_access_are_guarded_by_the_hook(
    agents: dict[str, Agent], name: str
) -> None:
    text = agents[name].path.read_text(encoding="utf-8")
    assert "hooks:" not in text, "plugin agents ignore frontmatter hooks; guard in hooks/hooks.json"
    assert name in guard_dispatch.GUARDS, "the plugin-level dispatcher must guard this agent"
    assert guard_dispatch.GUARDS[name] is readonly_bash.main


def test_line_officers_are_not_hooked(agents: dict[str, Agent]) -> None:
    for name in ("scotty", "sulu"):
        assert name not in guard_dispatch.GUARDS


def test_rand_writes_only_through_the_ledger_hook(agents: dict[str, Agent]) -> None:
    assert set(agents["rand"].tools) == {"Read", "Write", "Edit", "Grep", "Glob"}
    text = agents["rand"].path.read_text(encoding="utf-8")
    assert "hooks:" not in text
    assert guard_dispatch.GUARDS["rand"] is ledger_guard.main


@pytest.mark.parametrize(("name", "model"), sorted(EXPECTED_MODELS.items()))
def test_model_tiering(agents: dict[str, Agent], name: str, model: str) -> None:
    assert agents[name].fields["model"] == model


def test_every_agent_has_a_model(agents: dict[str, Agent]) -> None:
    for agent in agents.values():
        assert agent.fields.get("model") in {"haiku", "sonnet", "opus"}, agent.name


def test_the_cheap_retriever_is_turn_capped(agents: dict[str, Agent]) -> None:
    assert int(agents["computer"].fields["maxTurns"]) > 0


def test_retrieval_contract_fields_appear_on_both_sides_of_the_seam(
    agents: dict[str, Agent], repo_root: Path
) -> None:
    standards = (repo_root / "skills" / "bridge-crew-evidence-standards" / "SKILL.md").read_text(
        encoding="utf-8"
    )
    for text in (agents["computer"].body, agents["spock"].body, standards):
        assert "NO DATA AVAILABLE" in text
        assert "COVERAGE" in text


def test_spock_is_told_to_read_the_gaps_before_the_results(agents: dict[str, Agent]) -> None:
    body = agents["spock"].body
    assert body.index("NO DATA AVAILABLE") < body.index("Output contract")


def test_computer_is_forbidden_conclusions(agents: dict[str, Agent]) -> None:
    assert "No conclusions" in agents["computer"].body


def test_preloaded_skills_exist(agents: dict[str, Agent], repo_root: Path) -> None:
    for agent in agents.values():
        text = agent.path.read_text(encoding="utf-8")
        head = text.split("\n---\n", 1)[0]
        match = re.search(r"^skills:\n((?:  - .+\n?)+)", head + "\n", re.MULTILINE)
        for skill in re.findall(r"- (\S+)", match.group(1)) if match else []:
            assert (repo_root / "skills" / skill / "SKILL.md").is_file(), f"{agent.name}: {skill}"


def test_every_skill_is_preloaded_by_someone(agents: dict[str, Agent], repo_root: Path) -> None:
    blob = "\n".join(
        a.path.read_text(encoding="utf-8").split("\n---\n", 1)[0] for a in agents.values()
    )
    for skill in (repo_root / "skills").iterdir():
        if skill.name in DISCOVERABLE_SKILLS:
            continue
        assert f"- {skill.name}" in blob, f"{skill.name} is installed but never preloaded"


def test_rand_is_the_only_writer_that_owns_the_ledger(agents: dict[str, Agent]) -> None:
    owners = {a.name for a in agents.values() if WRITERS & set(a.tools) and "docs/ledger" in a.body}
    assert owners == {"rand"}
