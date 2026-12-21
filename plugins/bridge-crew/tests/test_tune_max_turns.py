from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any

import pytest

import tune_max_turns as tune


def stamp(offset: int) -> str:
    return f"2026-11-08T10:{offset // 60:02d}:{offset % 60:02d}.000Z"


@dataclass(frozen=True)
class Spec:
    """Shape of one synthetic subagent transcript."""

    session: str
    agent: str
    agent_id: str
    turns: int
    start: int = 100
    continuation: int = 0
    finished: bool = True


def make_run(root: Path, spec: Spec) -> None:
    folder = root / "proj" / spec.session / "subagents"
    folder.mkdir(parents=True, exist_ok=True)
    meta = {"agentType": spec.agent, "finished": spec.finished}
    (folder / f"agent-{spec.agent_id}.meta.json").write_text(json.dumps(meta), encoding="utf-8")
    rows: list[dict[str, Any]] = [{"type": "user"}]
    rows += [
        {"type": "assistant", "timestamp": stamp(spec.start + i), "message": {"id": f"m{i}"}}
        for i in range(spec.turns)
    ]
    # Turns after a resume land later, so a resume timestamp can separate them.
    later = spec.start + spec.turns + 10
    rows += [
        {"type": "assistant", "timestamp": stamp(later + i), "message": {"id": f"c{i}"}}
        for i in range(spec.continuation)
    ]
    lines = [json.dumps(row) for row in rows] + ['{"truncated']
    (folder / f"agent-{spec.agent_id}.jsonl").write_text("\n".join(lines), encoding="utf-8")


def make_resume(root: Path, session: str, *, when: int, target: str) -> None:
    block = {"type": "tool_use", "name": "SendMessage", "input": {"to": target, "message": "go"}}
    row = {
        "type": "assistant",
        "timestamp": stamp(when),
        "message": {"id": f"resume-{when}", "content": [block]},
    }
    path = root / "proj" / f"{session}.jsonl"
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row) + "\n")


def run(turns: int, *, resumed: bool = False) -> tune.Run:
    stamps: list[float | None] = [float(i) for i in range(turns)]
    return tune.Run("a", "id", Path(), stamps, 1e9 if resumed else None)


@pytest.mark.parametrize(
    ("value", "expected"),
    [(0.1, 5), (5, 5), (5.1, 10), (31, 35), (30, 30)],
)
def test_roundup(value: float, expected: int) -> None:
    assert tune.roundup(value) == expected


def test_percentile_is_nearest_rank() -> None:
    assert tune.percentile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 90) == 9
    assert tune.percentile([7], 50) == 7


def test_uncapped_agents_are_never_changed() -> None:
    assert tune.recommend([run(5)] * 20, None, 10)[0] is None


def test_too_few_runs_keeps_the_cap() -> None:
    new, why = tune.recommend([run(5)] * 3, 40, 10)
    assert new is None
    assert "need 10" in why


def test_comfortable_headroom_lowers_the_cap() -> None:
    new, _ = tune.recommend([run(10)] * 12, 40, 10)
    assert new == 15


def test_runs_that_hit_the_cap_raise_it_by_a_fixed_factor() -> None:
    runs = [run(25)] * 3 + [run(9)] * 7
    new, why = tune.recommend(runs, 25, 10)
    assert new == 40
    assert "3/10" in why


def test_small_change_is_ignored() -> None:
    assert tune.recommend([run(24)] * 12, 40, 10)[0] is None


def test_two_capped_resumes_justify_a_raise_without_enough_runs() -> None:
    runs = [run(25, resumed=True), run(25, resumed=True), run(9)]
    new, why = tune.recommend(runs, 25, 10)
    assert new == 40
    assert "resumed" in why


def test_one_capped_resume_is_not_enough() -> None:
    assert tune.recommend([run(25, resumed=True), run(9)], 25, 10)[0] is None


def test_follow_up_resume_of_a_short_run_does_not_raise_the_cap() -> None:
    runs = [run(9, resumed=True)] * 5 + [run(9)] * 5
    assert tune.recommend(runs, 40, 10)[0] == 15  # sized from the 9-turn runs, not raised


def test_collect_counts_turns_before_the_resume(tmp_path: Path) -> None:
    make_run(tmp_path, Spec("s1", "mudd", "aaa1", 25, continuation=15))
    make_resume(tmp_path, "s1", when=130, target="aaa1")
    [only] = tune.collect(tmp_path, {"mudd"}, None)["mudd"]
    assert only.resumed_at is not None
    assert only.turns == 25


def test_collect_matches_a_resume_by_name(tmp_path: Path) -> None:
    make_run(tmp_path, Spec("s1", "mudd", "aaa1", 25))
    make_resume(tmp_path, "s1", when=130, target="@mudd (agent)")
    [only] = tune.collect(tmp_path, {"mudd"}, None)["mudd"]
    assert only.resumed_at is not None


def test_a_message_sent_before_the_run_started_is_not_a_resume(tmp_path: Path) -> None:
    make_run(tmp_path, Spec("s1", "chekov", "ddd4", 40))
    make_resume(tmp_path, "s1", when=50, target="ddd4")
    [only] = tune.collect(tmp_path, {"chekov"}, None)["chekov"]
    assert only.resumed_at is None


def test_collect_skips_unfinished_and_unknown_agents(tmp_path: Path) -> None:
    make_run(tmp_path, Spec("s1", "mudd", "aaa1", 300, finished=False))
    make_run(tmp_path, Spec("s2", "stranger", "bbb2", 5))
    runs = tune.collect(tmp_path, {"mudd"}, None)
    assert runs == {"mudd": []}


def test_apply_cap_rewrites_only_the_cap_line(tmp_path: Path) -> None:
    agent = tmp_path / "a.md"
    agent.write_text("---\nname: a\nmaxTurns: 20\n---\nmaxTurns: 20 in prose\n", encoding="utf-8")
    tune.apply_cap(agent, 35)
    text = agent.read_text(encoding="utf-8")
    assert "maxTurns: 35\n---" in text
    assert "maxTurns: 20 in prose" in text
