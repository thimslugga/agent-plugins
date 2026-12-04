#!/usr/bin/env python3

"""Capture a Git review packet or check a verdict against a fresh capture."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from hashlib import sha256
import json
from os import devnull, fsdecode
from pathlib import Path
import stat
import subprocess  # ruff: ignore[suspicious-subprocess-import] - Git requires a subprocess
import sys

GIT_DIFF = (
    "diff",
    "--no-ext-diff",
    "--no-textconv",
    "--no-color",
    "--full-index",
    "--no-renames",
    "--no-relative",
    "--src-prefix=a/",
    "--dst-prefix=b/",
    "--submodule=short",
    "--ignore-submodules=none",
)

SKILL_DIR = Path(__file__).resolve().parents[1]

EXIT_STATUS = {"PASS": 0, "FAIL": 1, "PARTIAL": 3}

DIFFERENCES = 1


@dataclass(frozen=True, slots=True)
class ReviewPacket:
    """The instructions and raw evidence covered by a Review ID."""

    instructions: str
    evidence: bytes
    failed_facts: bool = False

    @property
    def review_id(self) -> str:
        """Hash the raw evidence before escaping any non-UTF-8 bytes for display."""
        return sha256(self.instructions.encode() + b"\0" + self.evidence).hexdigest()

    def markdown(self) -> str:
        """Render the self-contained brief for the independent reviewer."""
        evidence = self.evidence.decode(errors="backslashreplace")
        return f"{self.instructions}\nReview ID: {self.review_id}\n\n{evidence}"


@dataclass(frozen=True, slots=True)
class GitScope:
    """Resolved Git endpoints and literal path filters for a review."""

    root: Path
    base: str
    head: str | None
    paths: tuple[str, ...]


def add_scope_arguments(parser: argparse.ArgumentParser) -> None:
    """Expose the same scope arguments for packet capture and fact collection."""
    parser.add_argument(
        "--request", type=Path, required=True, help="file with the original request"
    )
    parser.add_argument("--base", default="HEAD", help="baseline commit (default: HEAD)")
    parser.add_argument("--head", help="compare with this commit instead of the working tree")
    parser.add_argument(
        "--path", action="append", default=[], help="literal repo-relative path; repeatable"
    )


def resolve_scope(args: argparse.Namespace) -> GitScope:
    """Pin the selected refs before reading evidence."""
    root = Path(fsdecode(git("rev-parse", "--show-toplevel").removesuffix(b"\n")))
    base = revision(args.base, root)
    head = revision(args.head, root) if args.head is not None else None
    return GitScope(root, base, head, tuple(args.path))


def git(*args: str, cwd: Path | None = None, allow_differences: bool = False) -> bytes:
    """Read Git output, accepting the difference status for a no-index diff."""
    # Inspecting a diff does not require Git's line-ending safety check for writes.
    result = subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true] - fixed Git command and argument boundaries
        ["git", "--no-optional-locks", "--literal-pathspecs", "-c", "core.safecrlf=false", *args],  # ruff: ignore[start-process-with-partial-path] - Git on PATH
        cwd=cwd,
        capture_output=True,
        check=False,
    )
    if result.returncode and not (
        allow_differences and result.returncode == DIFFERENCES and not result.stderr
    ):
        detail = result.stderr.decode(errors="replace").strip()
        msg = f"git {args[0]} failed ({result.returncode}): {detail}"
        raise ValueError(msg)
    return result.stdout


def revision(ref: str, root: Path) -> str:
    """Resolve a commit before passing it to any diff command."""
    return (
        git("rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}", cwd=root)
        .decode()
        .strip()
    )


def untracked_paths(scope: GitScope) -> list[str]:
    """List the non-ignored untracked files in scope."""
    names = git(
        "ls-files", "-z", "--others", "--exclude-standard", "--", *scope.paths, cwd=scope.root
    )
    return [fsdecode(name) for name in names.split(b"\0")[:-1]]


def untracked_diff(scope: GitScope) -> bytes:
    """Read new files using Git's no-index diff without staging them."""
    patches = []
    for name in untracked_paths(scope):
        mode = (scope.root / name).lstat().st_mode
        if not (stat.S_ISREG(mode) or stat.S_ISLNK(mode)):
            msg = f"Cannot capture untracked path {name!r}. Scope the review to regular files."
            raise ValueError(msg)
        patches.append(
            git(
                *GIT_DIFF, "--no-index", "--", devnull, name, cwd=scope.root, allow_differences=True
            )
        )
    return b"".join(patches)


def changed_sections(scope: GitScope) -> dict[str, bytes]:
    """Get a committed comparison or the three working-tree deltas."""
    root, base, head, paths = scope.root, scope.base, scope.head, scope.paths
    if head is not None:
        return {"Committed changes": git(*GIT_DIFF, base, head, "--", *paths, cwd=root)}
    if git("ls-files", "--unmerged", "--", *paths, cwd=root):
        msg = "The review scope contains unresolved merge conflicts."
        raise ValueError(msg)
    return {
        "Baseline to index": git(*GIT_DIFF, "--cached", base, "--", *paths, cwd=root),
        "Index to working tree": git(*GIT_DIFF, "--", *paths, cwd=root),
        "Untracked additions": untracked_diff(scope),
    }


def capture_packet(request_path: Path, scope: GitScope) -> ReviewPacket:
    """Capture the original request and Git evidence for the selected scope."""
    request = request_path.read_text(encoding="utf-8").strip()
    if not request:
        msg = "The original request is empty."
        raise ValueError(msg)
    sections = changed_sections(scope)
    if not any(sections.values()):
        msg = "No Git changes in the selected scope. Check --base, --head, and --path."
        raise ValueError(msg)

    manifest = json.dumps({"base": scope.base, "head": scope.head, "paths": scope.paths})
    return ReviewPacket(reviewer_instructions(), format_evidence(manifest, request, sections))


def reviewer_instructions() -> str:
    """Embed the same verdict template used to prepare reviewer responses."""
    instructions = (SKILL_DIR / "references" / "reviewer.md").read_text(encoding="utf-8")
    verdict = (SKILL_DIR / "assets" / "verdict.json").read_text(encoding="utf-8").rstrip()
    before, marker, after = instructions.partition("<!-- verdict-example -->")
    if not marker:
        msg = "The reviewer instructions are missing the verdict example marker."
        raise ValueError(msg)
    return f"{before}```json\n{verdict}\n```{after}"


def format_evidence(scope: str, request: str, sections: dict[str, bytes]) -> bytes:
    """Add section headings while preserving the exact Git output bytes."""
    parts = [f"## Scope\n\n{scope}\n\n## Original request\n\n{request}\n".encode()]
    for title, patch in sections.items():
        if patch:
            parts.extend((f"\n## {title}\n\n".encode(), patch))
    return b"".join(parts)


def check_status(check: object) -> str:
    """Validate one criterion and its associated evidence."""
    if not isinstance(check, dict) or not all(
        isinstance(check.get(field), str) and check[field].strip()
        for field in ("criterion", "evidence")
    ):
        msg = "Every check needs a criterion and evidence."
        raise ValueError(msg)
    status = check.get("status")
    if not isinstance(status, str) or status not in {"verified", "failed", "unverified"}:
        msg = "Check status must be verified, failed, or unverified."
        raise ValueError(msg)
    return status


def attach_facts(packet: ReviewPacket, path: Path) -> ReviewPacket:
    """Bind saved lookup results to the current packet without querying sources."""
    facts = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_json_object)
    if not isinstance(facts, dict) or facts.get("base_review_id") != packet.review_id:
        msg = "The facts do not match the current Git scope or request. Collect fresh facts."
        raise ValueError(msg)
    checks = facts.get("checks")
    if not isinstance(checks, list):
        msg = "The facts file needs a checks array."
        raise ValueError(msg)  # ruff: ignore[type-check-without-type-error] - malformed input data
    statuses = {check_status(check) for check in checks}
    evidence = (
        "\n## Automated fact checks\n\n"
        "These results cover existence at lookup time. Include confirmed failures in your "
        "verdict and account for unresolved checks that matter to the request.\n\n"
        f"```json\n{json.dumps(facts, indent=2)}\n```\n"
    )
    return ReviewPacket(
        packet.instructions, packet.evidence + evidence.encode(), "failed" in statuses
    )


def assess(report: object, packet: ReviewPacket) -> str:
    """Reject stale reports and verdicts inconsistent with the evidence statuses."""
    if not isinstance(report, dict) or report.get("review_id") != packet.review_id:
        msg = "The report does not match the current Review ID. Capture a new packet and re-review."
        raise ValueError(msg)
    checks = report.get("checks")
    if not isinstance(checks, list) or not checks:
        msg = "The report needs at least one check."
        raise ValueError(msg)
    statuses = {check_status(check) for check in checks}
    verdict = "PASS"
    if "failed" in statuses or packet.failed_facts:
        verdict = "FAIL"
    elif "unverified" in statuses:
        verdict = "PARTIAL"
    if report.get("verdict") != verdict:
        msg = f"The checks imply {verdict}. Ask the reviewer for a consistent verdict."
        raise ValueError(msg)
    return verdict


def unique_json_object(fields: list[tuple[str, object]]) -> dict[str, object]:
    """Reject duplicate JSON fields before a later value can hide an earlier one."""
    result: dict[str, object] = {}
    for name, value in fields:
        if name in result:
            msg = f"Duplicate JSON field: {json.dumps(name)}"
            raise ValueError(msg)
        result[name] = value
    return result


def run(args: argparse.Namespace) -> int:
    """Write the packet or print the validated verdict."""
    packet = capture_packet(args.request, resolve_scope(args))
    if args.facts is not None:
        packet = attach_facts(packet, args.facts)
    if args.report is None:
        sys.stdout.buffer.write(packet.markdown().encode())
        return 0
    report = json.loads(
        args.report.read_text(encoding="utf-8"), object_pairs_hook=unique_json_object
    )
    verdict = assess(report, packet)
    print(verdict)
    return EXIT_STATUS[verdict]


def main() -> int:
    """Parse the scope and report errors on stderr."""
    parser = argparse.ArgumentParser(description=__doc__)
    add_scope_arguments(parser)
    parser.add_argument("--facts", type=Path, help="include saved fact checks from fact_check.py")
    parser.add_argument(
        "--report", type=Path, help="validate this verdict JSON against the current capture"
    )
    args = parser.parse_args()

    try:
        return run(args)
    except (OSError, ValueError) as error:
        print(f"proof-agent: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
