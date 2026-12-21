#!/usr/bin/env python3

"""Recommend `maxTurns` values from how the crew's subagents actually ran.

Claude Code keeps a transcript for every subagent run under
~/.claude/projects/<project>/<session>/subagents/, as agent-<id>.jsonl with an
agent-<id>.meta.json beside it naming the agent type. A run's length in turns
is the number of distinct assistant messages in its transcript.

A resume is the strongest feedback available. When a subagent stops at its cap
the parent can `SendMessage` it to continue, and that call is recorded in the
parent's transcript (and in any subagent that sent it). A run that reached its
cap *and* was then resumed is direct evidence the cap was too low, so it is
counted separately and can trigger a raise on fewer observations. A resume of a
run that stopped well short of the cap is a follow-up question, not a cap
problem, and is only reported.

Resume turns are excluded from a run's length: turns are counted up to the first
resume, so continuation work does not inflate the percentiles.

Facts about that data that shape the method:

* No cap-hit marker is recorded in the transcript, so "hit the cap" is
  approximated as turns >= maxTurns.
* The resume format is taken from the docs (`SendMessage` with the agent's ID
  or name in `to`), not from a captured example. If a Claude Code release
  changes it, resumes are silently undercounted and the tool falls back to the
  turns >= maxTurns proxy.
* A capped run is censored: it shows how long the agent was *allowed* to run,
  not how long it needed. When any run hit the cap, the tool therefore raises
  the cap by a fixed factor rather than trusting the observed percentile.

Nothing is written unless --apply is given, and agents with fewer than
--min-runs observations are never changed. Without --apply this is a report.

Standard library only.

Usage:
    ./tune_max_turns.py                      # report for ./agents
    ./tune_max_turns.py --since 30           # only runs from the last 30 days
    ./tune_max_turns.py --apply              # rewrite maxTurns in ./agents
    ./tune_max_turns.py -d ~/.claude/agents --projects-dir ~/.claude/projects
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime
import json
import math
from pathlib import Path
import re
import signal
import sys
import time
from typing import Any, TYPE_CHECKING

if hasattr(signal, "SIGPIPE"):
    signal.signal(signal.SIGPIPE, signal.SIG_DFL)

if TYPE_CHECKING:
    from collections.abc import Iterator

FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n", re.S)
NAME_LINE = re.compile(r"^name:\s*(\S+)\s*$", re.M)
TURNS_LINE = re.compile(r"^maxTurns:\s*(\d+)\s*$", re.M)

FLOOR, CEILING = 10, 100  # never recommend outside this range
HEADROOM = 1.5  # recommended cap = p90 * HEADROOM
CENSOR_FACTOR = 1.5  # cap hit: raise by this factor instead
MIN_CHANGE = 0.25  # ignore recommendations within 25% of the current cap
ROUND_TO = 5
MIN_CAP_RESUMES = 2  # capped-then-resumed runs that justify a raise on their own


def roundup(n: float) -> int:
    """Round `n` up to the next multiple of ROUND_TO."""
    return math.ceil(n / ROUND_TO) * ROUND_TO


def percentile(sorted_vals: list[int], p: float) -> int:
    """Nearest-rank percentile of an already sorted, non-empty list."""
    rank = max(1, math.ceil(p / 100 * len(sorted_vals)))
    return sorted_vals[rank - 1]


def load_agents(agents_dir: Path) -> dict[str, tuple[Path, int | None]]:
    """Map agent name -> (file, current maxTurns or None)."""
    agents = {}
    for path in sorted(agents_dir.rglob("*.md")):
        head = FRONTMATTER.match(path.read_text(encoding="utf-8"))
        if not head:
            continue
        name = NAME_LINE.search(head.group(1))
        if not name:
            continue  # documentation file, not an agent
        cap = TURNS_LINE.search(head.group(1))
        agents[name.group(1)] = (path, int(cap.group(1)) if cap else None)
    return agents


def parse_ts(value: str | None) -> float | None:
    """Parse an ISO-8601 timestamp to epoch seconds; None if absent or malformed."""
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def read_rows(path: Path) -> Iterator[dict[str, Any]]:
    """Yield each JSON row of a JSONL transcript, skipping unparseable lines."""
    with path.open(encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue  # a transcript still being written can end mid-line


def assistant_turns(transcript: Path) -> list[float | None]:
    """Timestamp of each distinct assistant message, in file order."""
    seen: set[str | None] = set()
    stamps: list[float | None] = []
    for row in read_rows(transcript):
        if row.get("type") != "assistant":
            continue
        key = (row.get("message") or {}).get("id") or row.get("uuid")
        if key in seen:
            continue
        seen.add(key)
        stamps.append(parse_ts(row.get("timestamp")))
    return stamps


def send_messages(transcript: Path) -> Iterator[tuple[float | None, str]]:
    """Yield (timestamp, `to`) for each SendMessage call in a transcript."""
    for row in read_rows(transcript):
        if row.get("type") != "assistant":
            continue
        content = (row.get("message") or {}).get("content")
        if not isinstance(content, list):
            continue
        for block in content:
            if (
                isinstance(block, dict)
                and block.get("type") == "tool_use"
                and block.get("name") == "SendMessage"
            ):
                to = (block.get("input") or {}).get("to")
                if isinstance(to, str):
                    yield parse_ts(row.get("timestamp")), to


def normalise_target(to: str) -> str:
    """Reduce a SendMessage `to` value (`@mudd (agent)`, `agent-<id>`) to a bare id or name."""
    to = to.strip().lstrip("@").strip('"')
    to = re.sub(r"\s*\(agent\)$", "", to)
    return to.removeprefix("agent-")


@dataclass
class Run:
    """One finished subagent run and the transcript facts the tuner needs."""

    agent: str
    agent_id: str
    session_dir: Path
    stamps: list[float | None]
    resumed_at: float | None = None

    @property
    def turns(self) -> int:
        """Turns in the first run, before any resume."""
        if self.resumed_at is None:
            return len(self.stamps)
        return sum(1 for t in self.stamps if t is None or t < self.resumed_at)

    @property
    def start(self) -> float:
        """Epoch seconds of the run's first timestamped turn (0.0 if none)."""
        known = [t for t in self.stamps if t is not None]
        return known[0] if known else 0.0


def mark_resumes(runs: list[Run]) -> None:
    """Attach each SendMessage call to the run it resumes.

    Match by agent ID, or by agent name to the latest run of that type that had
    already started.
    """
    by_session: dict[Path, list[Run]] = {}
    for run in runs:
        by_session.setdefault(run.session_dir, []).append(run)

    for session_dir, group in by_session.items():
        transcripts = [session_dir.with_suffix(".jsonl")]
        transcripts += sorted((session_dir / "subagents").glob("agent-*.jsonl"))
        for transcript in transcripts:
            if not transcript.is_file():
                continue
            for ts, to in send_messages(transcript):
                target = normalise_target(to)
                hit = next((r for r in group if r.agent_id == target), None)
                if hit is None:
                    named = [
                        r for r in group if r.agent == target and (ts is None or r.start <= ts)
                    ]
                    hit = max(named, key=lambda r: r.start, default=None)
                if hit is None or ts is None:
                    continue
                # Only a message sent after the run began can resume it.
                if hit.start <= ts and (hit.resumed_at is None or ts < hit.resumed_at):
                    hit.resumed_at = ts


def collect(projects_dir: Path, names: set[str], since_days: int | None) -> dict[str, list[Run]]:
    """Gather every finished run of the named agents, with resumes marked."""
    cutoff = time.time() - since_days * 86400 if since_days else 0
    all_runs: list[Run] = []
    for meta in projects_dir.glob("*/*/subagents/agent-*.meta.json"):
        try:
            info = json.loads(meta.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        agent = info.get("agentType")
        if agent not in names or not info.get("finished"):
            continue  # unfinished runs would understate the turn count
        transcript = meta.with_name(meta.name.removesuffix(".meta.json") + ".jsonl")
        if not transcript.is_file() or transcript.stat().st_mtime < cutoff:
            continue
        agent_id = transcript.stem.removeprefix("agent-")
        all_runs.append(Run(agent, agent_id, transcript.parent.parent, assistant_turns(transcript)))
    mark_resumes(all_runs)
    runs: dict[str, list[Run]] = {n: [] for n in names}
    for run in all_runs:
        runs[run.agent].append(run)
    return runs


def recommend(runs: list[Run], current: int | None, min_runs: int) -> tuple[int | None, str]:
    """Return (new cap or None for no change, one-line reason)."""
    if current is None:
        return None, "uncapped; report only"

    turns = sorted(r.turns for r in runs)
    hits = sum(1 for t in turns if t >= current)
    cap_resumes = sum(1 for r in runs if r.resumed_at is not None and r.turns >= current)

    if cap_resumes >= MIN_CAP_RESUMES:
        target = roundup(current * CENSOR_FACTOR)
        why = f"{cap_resumes} run(s) hit the cap and were resumed"
    elif len(turns) < min_runs:
        return None, f"only {len(turns)} run(s), need {min_runs}"
    elif hits:
        target = roundup(current * CENSOR_FACTOR)
        why = f"{hits}/{len(turns)} run(s) reached the cap (censored)"
    else:
        target = roundup(percentile(turns, 90) * HEADROOM)
        why = f"p90 {percentile(turns, 90)} x {HEADROOM}"

    target = max(FLOOR, min(CEILING, target))
    if abs(target - current) / current < MIN_CHANGE:
        return None, f"{why}; within {int(MIN_CHANGE * 100)}% of {current}"
    return target, why


def apply_cap(path: Path, new: int) -> None:
    """Rewrite the `maxTurns:` line in an agent file."""
    text = path.read_text(encoding="utf-8")
    path.write_text(TURNS_LINE.sub(f"maxTurns: {new}", text, count=1), encoding="utf-8")


def main() -> int:
    """Print the per-agent report; with --apply, write the recommended caps."""
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("-d", "--directory", type=Path, default=Path("agents"))
    ap.add_argument("--projects-dir", type=Path, default=Path.home() / ".claude" / "projects")
    ap.add_argument(
        "--since",
        type=int,
        metavar="DAYS",
        help="only count runs whose transcript changed in the last N days",
    )
    ap.add_argument(
        "--min-runs",
        type=int,
        default=10,
        help="observations required before changing a cap (default 10)",
    )
    ap.add_argument("--apply", action="store_true", help="rewrite maxTurns in the agent files")
    args = ap.parse_args()

    if not args.directory.is_dir():
        sys.exit(f"error: no such agents directory: {args.directory}")
    if not args.projects_dir.is_dir():
        sys.exit(f"error: no such projects directory: {args.projects_dir}")

    agents = load_agents(args.directory)
    runs = collect(args.projects_dir, set(agents), args.since)

    print(
        f"{'agent':22}{'runs':>5}{'p50':>5}{'p90':>5}{'max':>5}{'cap':>6}{'rsm':>5}  recommendation"
    )
    changed = 0
    for name, (path, current) in agents.items():
        turns = sorted(r.turns for r in runs[name])
        cap = "-" if current is None else str(current)
        if not turns:
            print(f"{name:22}{0:>5}{'':>15}{cap:>6}{'':>5}  no runs recorded")
            continue
        resumed = sum(1 for r in runs[name] if r.resumed_at is not None)
        new, why = recommend(runs[name], current, args.min_runs)
        stats = f"{len(turns):>5}{percentile(turns, 50):>5}{percentile(turns, 90):>5}{turns[-1]:>5}"
        verdict = f"-> {new}  ({why})" if new else f"keep  ({why})"
        print(f"{name:22}{stats}{cap:>6}{resumed:>5}  {verdict}")
        if new and args.apply:
            apply_cap(path, new)
            changed += 1

    if args.apply:
        print(
            f"\n{changed} file(s) changed. Re-run tools/update_manifest.sh and python3 install.py."
        )
    elif any(r for r in runs.values()):
        print(
            "\nrsm = runs later resumed with SendMessage. "
            "Report only. Pass --apply to write the recommended caps."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
