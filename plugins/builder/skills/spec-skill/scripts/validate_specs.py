#!/usr/bin/env python3

"""Validate Spec Driven Development specifications and their generated index."""

from __future__ import annotations

import argparse
import ast
import json
import re
from datetime import date
from pathlib import Path
from typing import TypedDict

STATUSES = {"draft", "approved", "implemented", "deprecated", "superseded"}

REQUIRED_FIELDS = (
    "id",
    "title",
    "status",
    "created",
    "updated",
    "owners",
    "reviewers",
    "rfc",
    "adr",
    "tags",
    "supersedes",
    "superseded_by",
)
LIST_FIELDS = {
    "owners",
    "reviewers",
    "rfc",
    "adr",
    "tags",
    "supersedes",
    "superseded_by",
}
REFERENCE_FIELDS = {"rfc": "RFC", "adr": "ADR"}

RE_FILENAME = re.compile(r"^(\d{4})-([a-z0-9]+(?:-[a-z0-9]+)*)\.md$")
RE_ID = re.compile(r"^\d{4}$")
RE_REQUIREMENT = re.compile(r"\bREQ-\d{3}\b")
RE_ACCEPTANCE = re.compile(r"\bAC-\d{3}\b")

EXPECTED_HEADINGS = (
    (1, "SPEC-{id}: {title}"),
    (2, "Summary"),
    (2, "Scope"),
    (2, "Requirements"),
    (2, "Design"),
    (2, "Interfaces and Data"),
    (2, "Failure Modes"),
    (2, "Security and Privacy"),
    (2, "Observability"),
    (2, "Acceptance Criteria"),
    (2, "Test Plan"),
    (2, "Rollout and Rollback"),
    (2, "Open Questions"),
    (2, "References"),
)

BEGIN_MARKER = "<!-- BEGIN GENERATED INDEX - do not edit below this line -->"
END_MARKER = "<!-- END GENERATED INDEX -->"
INDEX_HEADER = (
    "| ID | Title | Status | Updated | Owners |\n"
    "|----|-------|--------|---------|--------|"
)

MetadataValue = str | list[str]
Metadata = dict[str, MetadataValue]


class ValidationError(TypedDict):
    """A deterministic validation error."""

    path: str
    code: str
    message: str


class SpecRecord(TypedDict):
    """A parsed specification and its relative path."""

    path: str
    metadata: Metadata


Records = dict[str, SpecRecord]


def add_error(
    errors: list[ValidationError],
    path: str,
    code: str,
    message: str,
) -> None:
    """Append a structured validation error."""
    errors.append({"path": path, "code": code, "message": message})


def parse_scalar(value: str) -> str:
    """Parse a frontmatter scalar supported by the SPEC format."""
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        parsed = ast.literal_eval(value)
        if not isinstance(parsed, str):
            raise ValueError("expected a string")
        return parsed
    return value


def parse_inline_list(value: str) -> list[str]:
    """Parse a flat inline string list supported by the SPEC format."""
    value = value.strip()
    if not (value.startswith("[") and value.endswith("]")):
        raise ValueError("expected an inline list such as [] or [item, item]")
    inner = value[1:-1].strip()
    if not inner:
        return []
    return [parse_scalar(item) for item in inner.split(",")]


def parse_frontmatter(
    text: str,
    path: str,
    errors: list[ValidationError],
) -> tuple[Metadata, str]:
    """Parse strict top-level frontmatter and return metadata plus body."""
    lines = text.splitlines()
    if not lines or lines[0] != "---":
        add_error(errors, path, "frontmatter.missing", "file must start with ---")
        return {}, ""
    try:
        closing = lines.index("---", 1)
    except ValueError:
        add_error(errors, path, "frontmatter.unclosed", "missing closing ---")
        return {}, ""

    metadata: Metadata = {}
    for line_number, line in enumerate(lines[1:closing], 2):
        if not line.strip():
            continue
        if line[:1].isspace() or ":" not in line:
            add_error(
                errors,
                path,
                "frontmatter.syntax",
                f"line {line_number} must be a top-level key: value pair",
            )
            continue
        key, raw_value = line.split(":", 1)
        key = key.strip()
        if key in metadata:
            add_error(errors, path, "frontmatter.duplicate", f"duplicate field: {key}")
            continue
        try:
            metadata[key] = (
                parse_inline_list(raw_value)
                if key in LIST_FIELDS
                else parse_scalar(raw_value)
            )
        except (SyntaxError, ValueError) as error:
            add_error(errors, path, "frontmatter.value", f"invalid {key}: {error}")

    unknown_fields = sorted(set(metadata) - set(REQUIRED_FIELDS))
    for field in unknown_fields:
        add_error(errors, path, "frontmatter.unknown", f"unknown field: {field}")
    for field in REQUIRED_FIELDS:
        if field not in metadata:
            add_error(
                errors,
                path,
                "frontmatter.required",
                f"missing required field: {field}",
            )
    return metadata, "\n".join(lines[closing + 1 :])


def scalar_value(metadata: Metadata, field: str) -> str:
    """Return a scalar metadata field, or an empty string for an invalid type."""
    value = metadata.get(field, "")
    return value if isinstance(value, str) else ""


def list_value(metadata: Metadata, field: str) -> list[str]:
    """Return a list metadata field, or an empty list for an invalid type."""
    value = metadata.get(field, [])
    return value if isinstance(value, list) else []


def meaningful_content(content: str) -> str:
    """Remove comments before checking whether a section has prose."""
    return re.sub(r"<!--.*?-->", "", content, flags=re.DOTALL).strip()


def repeated_values(values: list[str]) -> set[str]:
    """Return values that occur more than once."""
    seen: set[str] = set()
    duplicates: set[str] = set()
    for value in values:
        if value in seen:
            duplicates.add(value)
        else:
            seen.add(value)
    return duplicates


def validate_headings(
    body: str,
    metadata: Metadata,
    path: str,
    errors: list[ValidationError],
) -> None:
    """Validate the canonical section order and testable identifiers."""
    matches = list(re.finditer(r"^(#{1,6})\s+(.+?)\s*$", body, re.MULTILINE))
    headings = [(len(match.group(1)), match.group(2)) for match in matches]
    expected = [
        (
            level,
            title.format(
                id=scalar_value(metadata, "id") or "????",
                title=scalar_value(metadata, "title"),
            ),
        )
        for level, title in EXPECTED_HEADINGS
    ]
    if headings != expected:
        add_error(
            errors,
            path,
            "headings.structure",
            "headings must match the SPEC template exactly and in order",
        )
        return

    sections: dict[str, str] = {}
    for index, match in enumerate(matches[1:], 1):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(body)
        sections[match.group(2)] = meaningful_content(body[match.end() : end])

    for heading, content in sections.items():
        if not content:
            add_error(
                errors, path, "section.empty", f"section must not be empty: {heading}"
            )

    requirements = RE_REQUIREMENT.findall(sections.get("Requirements", ""))
    acceptance = RE_ACCEPTANCE.findall(sections.get("Acceptance Criteria", ""))
    if not requirements:
        add_error(
            errors,
            path,
            "requirements.missing",
            "Requirements must contain at least one REQ-NNN identifier",
        )
    if not acceptance:
        add_error(
            errors,
            path,
            "acceptance.missing",
            "Acceptance Criteria must contain at least one AC-NNN identifier",
        )
    for code, values in (
        ("requirements.duplicate", requirements),
        ("acceptance.duplicate", acceptance),
    ):
        duplicates = sorted(repeated_values(values))
        if duplicates:
            add_error(
                errors, path, code, f"duplicate identifiers: {', '.join(duplicates)}"
            )

    requirement_ids = set(requirements)
    covered_requirements = set(
        RE_REQUIREMENT.findall(sections.get("Acceptance Criteria", ""))
    )
    missing_coverage = sorted(requirement_ids - covered_requirements)
    if missing_coverage:
        add_error(
            errors,
            path,
            "acceptance.coverage",
            "Acceptance Criteria must reference every requirement: "
            + ", ".join(missing_coverage),
        )


def validate_date(
    metadata: Metadata,
    field: str,
    path: str,
    errors: list[ValidationError],
) -> str | None:
    """Validate and return an ISO date metadata field."""
    value = scalar_value(metadata, field)
    try:
        if date.fromisoformat(value).isoformat() != value:
            raise ValueError
    except ValueError:
        add_error(
            errors, path, f"{field}.invalid", f"{field} must be a real YYYY-MM-DD date"
        )
        return None
    return value


def validate_list_fields(
    metadata: Metadata,
    path: str,
    errors: list[ValidationError],
) -> None:
    """Validate list types, content, duplicates, and reference identifiers."""
    for field in LIST_FIELDS:
        value = metadata.get(field)
        if field in metadata and not isinstance(value, list):
            add_error(errors, path, "list.invalid", f"{field} must be an inline list")
            continue
        values = list_value(metadata, field)
        if any(not item.strip() for item in values):
            add_error(
                errors, path, f"{field}.empty", f"{field} cannot contain empty values"
            )
        if any("|" in item for item in values):
            add_error(
                errors,
                path,
                f"{field}.invalid",
                f"{field} cannot contain a table separator (|)",
            )
        duplicates = sorted(repeated_values(values))
        if duplicates:
            add_error(
                errors,
                path,
                "reference.duplicate",
                f"{field} contains duplicates: {', '.join(duplicates)}",
            )

    for field in (*REFERENCE_FIELDS, "supersedes", "superseded_by"):
        for referenced_id in list_value(metadata, field):
            if not RE_ID.fullmatch(referenced_id):
                add_error(
                    errors,
                    path,
                    "reference.invalid",
                    f"{field} contains invalid ID: {referenced_id}",
                )


def validate_document(file_path: Path) -> tuple[Metadata | None, list[ValidationError]]:
    """Validate one SPEC document."""
    errors: list[ValidationError] = []
    path = file_path.name
    filename_match = RE_FILENAME.fullmatch(path)
    if not filename_match:
        add_error(
            errors, path, "filename.invalid", "expected NNNN-lowercase-kebab-title.md"
        )

    try:
        text = file_path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as error:
        add_error(errors, path, "file.read", str(error))
        return None, errors

    metadata, body = parse_frontmatter(text, path, errors)
    document_id = scalar_value(metadata, "id")
    if not RE_ID.fullmatch(document_id):
        add_error(errors, path, "id.invalid", "id must contain exactly four digits")
    elif filename_match and document_id != filename_match.group(1):
        add_error(errors, path, "id.filename", "id must match the filename prefix")

    title = scalar_value(metadata, "title")
    if not title.strip():
        add_error(errors, path, "title.invalid", "title must be a non-empty string")
    elif "|" in title:
        add_error(
            errors, path, "title.invalid", "title cannot contain a table separator (|)"
        )

    status = scalar_value(metadata, "status")
    if status not in STATUSES:
        add_error(
            errors,
            path,
            "status.invalid",
            f"status must be one of: {', '.join(sorted(STATUSES))}",
        )

    created = validate_date(metadata, "created", path, errors)
    updated = validate_date(metadata, "updated", path, errors)
    if created and updated and updated < created:
        add_error(
            errors, path, "updated.order", "updated cannot be earlier than created"
        )

    validate_list_fields(metadata, path, errors)
    if not list_value(metadata, "owners"):
        add_error(errors, path, "owners.empty", "owners must contain at least one name")
    if status in {"approved", "implemented"} and not list_value(metadata, "reviewers"):
        add_error(
            errors,
            path,
            "reviewers.empty",
            f"{status} SPEC must contain at least one reviewer",
        )

    for field in ("supersedes", "superseded_by"):
        if document_id in list_value(metadata, field):
            add_error(
                errors, path, "reference.self", f"{field} cannot reference itself"
            )

    superseded_by = list_value(metadata, "superseded_by")
    if status == "superseded" and not superseded_by:
        add_error(
            errors,
            path,
            "supersession.missing",
            "superseded SPEC must set superseded_by",
        )
    if status != "superseded" and superseded_by:
        add_error(
            errors,
            path,
            "supersession.status",
            "SPEC with superseded_by must have status superseded",
        )

    validate_headings(body, metadata, path, errors)
    return metadata, errors


def resolve_source_references(
    directory: Path,
    records: Records,
    errors: list[ValidationError],
) -> None:
    """Require RFC and ADR IDs to resolve to one sibling document."""
    for document_id in sorted(records):
        record = records[document_id]
        for field, label in REFERENCE_FIELDS.items():
            source_directory = directory.parent / field
            for referenced_id in list_value(record["metadata"], field):
                matches = (
                    sorted(source_directory.glob(f"{referenced_id}-*.md"))
                    if source_directory.is_dir()
                    else []
                )
                if len(matches) != 1:
                    add_error(
                        errors,
                        record["path"],
                        f"{field}.resolve",
                        f"{label} {referenced_id} must resolve to exactly one sibling "
                        f"docs/{field} file",
                    )


def validate_supersession(
    records: Records,
    errors: list[ValidationError],
) -> None:
    """Validate reciprocal references between replaced specifications."""
    for document_id in sorted(records):
        record = records[document_id]
        metadata = record["metadata"]
        path = record["path"]
        supersedes = list_value(metadata, "supersedes")
        superseded_by = list_value(metadata, "superseded_by")

        for field, references in (
            ("supersedes", supersedes),
            ("superseded_by", superseded_by),
        ):
            for referenced_id in references:
                if referenced_id not in records:
                    add_error(
                        errors,
                        path,
                        "reference.missing",
                        f"{field} references missing SPEC {referenced_id}",
                    )

        for old_id in supersedes:
            if old_id not in records:
                continue
            old_metadata = records[old_id]["metadata"]
            if document_id not in list_value(old_metadata, "superseded_by"):
                add_error(
                    errors,
                    path,
                    "supersession.reciprocal",
                    f"SPEC {old_id} must list {document_id} in superseded_by",
                )
            if scalar_value(old_metadata, "status") != "superseded":
                add_error(
                    errors,
                    path,
                    "supersession.status",
                    f"SPEC {old_id} must have status superseded",
                )

        for new_id in superseded_by:
            if new_id in records and document_id not in list_value(
                records[new_id]["metadata"],
                "supersedes",
            ):
                add_error(
                    errors,
                    path,
                    "supersession.reciprocal",
                    f"SPEC {new_id} must list {document_id} in supersedes",
                )


def expected_index_block(records: Records) -> str:
    """Build the canonical generated index block."""
    rows: list[str] = []
    for document_id in sorted(records):
        record = records[document_id]
        metadata = record["metadata"]
        owners = ", ".join(list_value(metadata, "owners")) or "-"
        rows.append(
            f"| [{document_id}]({record['path']}) | {scalar_value(metadata, 'title')} | "
            f"{scalar_value(metadata, 'status')} | {scalar_value(metadata, 'updated')} | "
            f"{owners} |"
        )
    table = INDEX_HEADER
    if rows:
        table += "\n" + "\n".join(rows)
    return "\n\n" + table + "\n\n"


def validate_index(
    directory: Path,
    records: Records,
    errors: list[ValidationError],
) -> None:
    """Validate generated index rows while preserving manual prose."""
    index_path = directory / "INDEX.md"
    if not index_path.is_file():
        add_error(errors, "INDEX.md", "index.missing", "SPEC index does not exist")
        return
    try:
        text = index_path.read_text(encoding="utf-8").replace("\r\n", "\n")
    except (OSError, UnicodeError) as error:
        add_error(errors, "INDEX.md", "index.read", str(error))
        return

    if (
        text.count(BEGIN_MARKER) != 1
        or text.count(END_MARKER) != 1
        or text.find(BEGIN_MARKER) > text.find(END_MARKER)
    ):
        add_error(
            errors,
            "INDEX.md",
            "index.markers",
            "index must contain one ordered BEGIN marker and END marker",
        )
        return
    generated = text.split(BEGIN_MARKER, 1)[1].split(END_MARKER, 1)[0]
    if generated != expected_index_block(records):
        add_error(
            errors,
            "INDEX.md",
            "index.generated",
            "generated block must exactly match SPEC metadata in ascending ID order",
        )


def validate_directory(directory: Path) -> tuple[Records, list[ValidationError]]:
    """Validate every SPEC and the index in a directory."""
    errors: list[ValidationError] = []
    records: Records = {}
    if not directory.is_dir():
        add_error(errors, ".", "directory.missing", "SPEC directory does not exist")
        return records, errors

    for file_path in sorted(directory.glob("*.md"), key=lambda path: path.name):
        if file_path.name == "INDEX.md":
            continue
        metadata, document_errors = validate_document(file_path)
        errors.extend(document_errors)
        if metadata and RE_ID.fullmatch(scalar_value(metadata, "id")):
            document_id = scalar_value(metadata, "id")
            if document_id in records:
                add_error(
                    errors,
                    file_path.name,
                    "id.duplicate",
                    f"duplicate id also used by {records[document_id]['path']}",
                )
            else:
                records[document_id] = {
                    "path": file_path.name,
                    "metadata": metadata,
                }

    resolve_source_references(directory, records, errors)
    validate_supersession(records, errors)
    validate_index(directory, records, errors)
    errors.sort(key=lambda item: (item["path"], item["code"], item["message"]))
    return records, errors


def main(argv: list[str] | None = None) -> int:
    """Run the SPEC validator CLI."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", nargs="?", default="docs/spec")
    parser.add_argument("--json", action="store_true", dest="json_output")
    args = parser.parse_args(argv)

    records, errors = validate_directory(Path(args.directory))
    result = {"valid": not errors, "documents": len(records), "errors": errors}
    if args.json_output:
        print(json.dumps(result, indent=2))
    elif errors:
        for error in errors:
            print(f"{error['path']}: {error['code']}: {error['message']}")
        print(f"INVALID: {len(errors)} error(s) across {len(records)} SPEC(s)")
    else:
        print(f"VALID: {len(records)} SPEC(s)")
    return 0 if result["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
