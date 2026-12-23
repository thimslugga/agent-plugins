"""Integration tests for the SPEC validator CLI."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

SCRIPT_PATH = Path(__file__).parents[1] / "scripts" / "validate_specs.py"

SPEC_BODY = """# SPEC-{spec_id}: {title}

## Summary

Define deterministic retry behavior for outbound requests.

## Scope

This specification covers retry timing and terminal failures.

## Requirements

- REQ-001: The client MUST retry transient failures at most three times.

## Design

Use bounded exponential backoff between attempts.

## Interfaces and Data

The retry policy accepts an attempt count and returns a delay in milliseconds.

## Failure Modes

Exhausted retries raise the last service error with request context.

## Security and Privacy

Logs MUST exclude credentials and request bodies.

## Observability

Emit attempt count, operation name, and terminal status as structured fields.

## Acceptance Criteria

- AC-001 (REQ-001): A transient failure succeeds when the second attempt passes.

## Test Plan

Exercise success, transient failure, and exhausted retry paths.

## Rollout and Rollback

Deploy with the client release and roll back by restoring the prior policy.

## Open Questions

None.

## References

See the linked RFC and ADR metadata.
"""


def write_spec(
    spec_directory: Path,
    *,
    spec_id: str = "0001",
    title: str = "Define retry behavior",
    status: str = "implemented",
    rfc: str = "[0001]",
    adr: str = "[0001]",
    supersedes: str = "[]",
    superseded_by: str = "[]",
) -> Path:
    """Write a complete SPEC fixture and return its path."""
    spec_directory.mkdir(parents=True, exist_ok=True)
    slug = "-".join(title.lower().split())
    path = spec_directory / f"{spec_id}-{slug}.md"
    frontmatter = f"""---
id: "{spec_id}"
title: "{title}"
status: {status}
created: "2026-08-26"
updated: "2026-08-26"
owners: [adamkam]
reviewers: [reviewer]
rfc: {rfc}
adr: {adr}
tags: [reliability]
supersedes: {supersedes}
superseded_by: {superseded_by}
---

"""
    path.write_text(
        frontmatter + SPEC_BODY.format(spec_id=spec_id, title=title),
        encoding="utf-8",
    )
    return path


def write_source_documents(docs_directory: Path) -> None:
    """Write sibling RFC and ADR files referenced by the SPEC fixture."""
    rfc_directory = docs_directory / "rfc"
    adr_directory = docs_directory / "adr"
    rfc_directory.mkdir(parents=True, exist_ok=True)
    adr_directory.mkdir(parents=True, exist_ok=True)
    (rfc_directory / "0001-retry-policy.md").write_text(
        "# RFC-0001\n", encoding="utf-8"
    )
    (adr_directory / "0001-use-bounded-retries.md").write_text(
        "# ADR-0001\n",
        encoding="utf-8",
    )


def write_index(spec_directory: Path, rows: list[str]) -> None:
    """Write the canonical SPEC index around generated rows."""
    table_rows = "\n".join(rows)
    generated = (
        "\n\n"
        "| ID | Title | Status | Updated | Owners |\n"
        "|----|-------|--------|---------|--------|\n"
        f"{table_rows}\n\n"
    )
    (spec_directory / "README.md").write_text(
        "# Specifications\n\n"
        "<!-- BEGIN GENERATED INDEX - do not edit below this line -->"
        f"{generated}"
        "<!-- END GENERATED INDEX -->\n",
        encoding="utf-8",
    )


def run_validator(spec_directory: Path) -> subprocess.CompletedProcess[str]:
    """Run the validator CLI and return its completed process."""
    return subprocess.run(
        [sys.executable, str(SCRIPT_PATH), str(spec_directory), "--json"],
        check=False,
        capture_output=True,
        text=True,
    )


def error_codes(result: subprocess.CompletedProcess[str]) -> set[str]:
    """Return validation error codes from JSON CLI output."""
    payload = json.loads(result.stdout)
    return {error["code"] for error in payload["errors"]}


def test_valid_spec_set_passes(tmp_path: Path) -> None:
    """Accept a complete SPEC, source links, and canonical index."""
    docs_directory = tmp_path / "docs"
    spec_directory = docs_directory / "spec"
    write_source_documents(docs_directory)
    spec_path = write_spec(spec_directory)
    write_index(
        spec_directory,
        [
            (
                "| [0001](0001-define-retry-behavior.md) | Define retry behavior | "
                "implemented | 2026-08-26 | adamkam |"
            )
        ],
    )

    result = run_validator(spec_directory)

    assert result.returncode == 0, result.stdout + result.stderr
    assert json.loads(result.stdout) == {"valid": True, "documents": 1, "errors": []}
    assert spec_path.is_file()


def test_missing_normative_requirements_and_acceptance_criteria_fail(
    tmp_path: Path,
) -> None:
    """Reject prose that lacks stable requirement and acceptance identifiers."""
    docs_directory = tmp_path / "docs"
    spec_directory = docs_directory / "spec"
    write_source_documents(docs_directory)
    spec_path = write_spec(spec_directory)
    text = spec_path.read_text(encoding="utf-8")
    text = text.replace("REQ-001", "the requirement").replace("AC-001", "the criterion")
    spec_path.write_text(text, encoding="utf-8")
    write_index(
        spec_directory,
        [
            (
                "| [0001](0001-define-retry-behavior.md) | Define retry behavior | "
                "implemented | 2026-08-26 | adamkam |"
            )
        ],
    )

    result = run_validator(spec_directory)

    assert result.returncode == 1
    assert {"requirements.missing", "acceptance.missing"} <= error_codes(result)


def test_unresolved_rfc_and_adr_references_fail(tmp_path: Path) -> None:
    """Reject source IDs that do not resolve to one sibling document."""
    spec_directory = tmp_path / "docs" / "spec"
    write_spec(spec_directory)
    write_index(
        spec_directory,
        [
            (
                "| [0001](0001-define-retry-behavior.md) | Define retry behavior | "
                "implemented | 2026-08-26 | adamkam |"
            )
        ],
    )

    result = run_validator(spec_directory)

    assert result.returncode == 1
    assert {"rfc.resolve", "adr.resolve"} <= error_codes(result)


def test_supersession_must_be_reciprocal_and_index_current(tmp_path: Path) -> None:
    """Reject incomplete supersession metadata and a stale generated index."""
    spec_directory = tmp_path / "docs" / "spec"
    old_path = write_spec(
        spec_directory,
        status="superseded",
        rfc="[]",
        adr="[]",
        superseded_by="[0002]",
    )
    new_path = write_spec(
        spec_directory,
        spec_id="0002",
        title="Replace retry behavior",
        status="implemented",
        rfc="[]",
        adr="[]",
    )
    write_index(
        spec_directory,
        [
            (
                f"| [0001]({old_path.name}) | Define retry behavior | superseded | "
                "2026-08-26 | adamkam |"
            )
        ],
    )

    result = run_validator(spec_directory)

    assert result.returncode == 1
    assert {"supersession.reciprocal", "index.generated"} <= error_codes(result)
    assert new_path.is_file()
