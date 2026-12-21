#!/usr/bin/env python3

"""Validate Architecture Decision Records and their generated index."""

from __future__ import annotations

import argparse
import ast
from datetime import date
import json
from pathlib import Path
import re
from typing import TYPE_CHECKING, TypedDict

if TYPE_CHECKING:
    from collections.abc import Sequence

STATUSES = {"proposed", "accepted", "rejected", "deprecated", "superseded"}
REQUIRED_FIELDS = (
    "id",
    "title",
    "status",
    "date",
    "deciders",
    "tags",
    "supersedes",
    "superseded_by",
)
LIST_FIELDS = {"deciders", "tags", "supersedes", "superseded_by"}
REFERENCE_FIELDS = ("supersedes", "superseded_by")
FILENAME_RE = re.compile(r"^(\d{4})-([a-z0-9]+(?:-[a-z0-9]+)*)\.md$")
ID_RE = re.compile(r"^\d{4}$")
EXPECTED_HEADINGS = (
    (1, "ADR-{id}: {title}"),
    (2, "Context"),
    (2, "Decision"),
    (2, "Alternatives Considered"),
    (2, "Consequences"),
    (3, "Positive"),
    (3, "Negative"),
    (3, "Neutral"),
    (2, "Compliance and Verification"),
    (2, "Revisit When"),
)
LEAF_HEADINGS = {
    "Context",
    "Decision",
    "Alternatives Considered",
    "Positive",
    "Negative",
    "Neutral",
    "Compliance and Verification",
    "Revisit When",
}
BEGIN_MARKER = "<!-- BEGIN GENERATED INDEX - do not edit below this line -->"
END_MARKER = "<!-- END GENERATED INDEX -->"
INDEX_HEADER = "| ID | Title | Status | Date |\n|----|-------|--------|------|"
MIN_QUOTED_LENGTH = 2  # opening and closing quote

Metadata = dict[str, str | list[str]]


class Error(TypedDict):
    """One validation failure, as reported in the JSON output."""

    path: str
    code: str
    message: str


class Record(TypedDict):
    """A parsed ADR: its file name and its frontmatter."""

    path: str
    metadata: Metadata


class Errors(list[Error]):
    """Accumulates validation failures for a run."""

    def add(self, path: str, code: str, message: str) -> None:
        """Record one failure against `path`."""
        self.append({"path": path, "code": code, "message": message})


def parse_scalar(value: str) -> str:
    """Parse a bare or quoted scalar; a quoted scalar must be a string literal."""
    value = value.strip()
    if len(value) >= MIN_QUOTED_LENGTH and value[0] == value[-1] and value[0] in "\"'":
        parsed = ast.literal_eval(value)
        if not isinstance(parsed, str):
            msg = "expected a string"
            raise ValueError(msg)
        return parsed
    return value


def parse_inline_list(value: str) -> list[str]:
    """Parse `[]` or `[item, item]` into a list of scalars."""
    value = value.strip()
    if not (value.startswith("[") and value.endswith("]")):
        msg = "expected an inline list such as [] or [item, item]"
        raise ValueError(msg)
    inner = value[1:-1].strip()
    if not inner:
        return []
    return [parse_scalar(item) for item in inner.split(",")]


def parse_frontmatter(text: str, path: str, errors: Errors) -> tuple[Metadata, str]:
    """Split `text` into frontmatter metadata and body, recording any syntax errors."""
    lines = text.splitlines()
    if not lines or lines[0] != "---":
        errors.add(path, "frontmatter.missing", "file must start with ---")
        return {}, ""
    try:
        closing = lines.index("---", 1)
    except ValueError:
        errors.add(path, "frontmatter.unclosed", "missing closing ---")
        return {}, ""

    metadata: Metadata = {}
    for line_number, line in enumerate(lines[1:closing], 2):
        if not line.strip():
            continue
        if line[:1].isspace() or ":" not in line:
            errors.add(
                path,
                "frontmatter.syntax",
                f"line {line_number} must be a top-level key: value pair",
            )
            continue
        key, raw_value = line.split(":", 1)
        key = key.strip()
        if key in metadata:
            errors.add(path, "frontmatter.duplicate", f"duplicate field: {key}")
            continue
        try:
            metadata[key] = (
                parse_inline_list(raw_value) if key in LIST_FIELDS else parse_scalar(raw_value)
            )
        except (SyntaxError, ValueError) as error:
            errors.add(path, "frontmatter.value", f"invalid {key}: {error}")

    for field in REQUIRED_FIELDS:
        if field not in metadata:
            errors.add(path, "frontmatter.required", f"missing required field: {field}")
    return metadata, "\n".join(lines[closing + 1 :])


def list_field(metadata: Metadata, field: str) -> list[str]:
    """Return a list-valued field, or an empty list if absent or not a list."""
    value = metadata.get(field, [])
    return value if isinstance(value, list) else []


def validate_headings(body: str, metadata: Metadata, *, path: str, errors: Errors) -> None:
    """Check the heading skeleton matches the template and leaf sections have content."""
    matches = list(re.finditer(r"^(#{1,6})\s+(.+?)\s*$", body, re.MULTILINE))
    headings = [(len(match.group(1)), match.group(2)) for match in matches]

    expected = [
        (level, title.format(id=metadata.get("id", "????"), title=metadata.get("title", "")))
        for level, title in EXPECTED_HEADINGS
    ]
    if headings != expected:
        errors.add(
            path,
            "headings.structure",
            "headings must match the ADR template exactly and in order",
        )
        return

    for index, match in enumerate(matches):
        title = match.group(2)
        if title not in LEAF_HEADINGS:
            continue
        end = matches[index + 1].start() if index + 1 < len(matches) else len(body)
        if not body[match.end() : end].strip():
            errors.add(path, "section.empty", f"section must not be empty: {title}")


def check_identity(
    metadata: Metadata, path: str, errors: Errors, *, filename_match: re.Match[str] | None
) -> None:
    """Check `id` and `title`."""
    document_id = metadata.get("id")
    if not isinstance(document_id, str) or not ID_RE.fullmatch(document_id):
        errors.add(path, "id.invalid", "id must contain exactly four digits")
    elif filename_match and document_id != filename_match.group(1):
        errors.add(path, "id.filename", "id must match the filename prefix")

    title = metadata.get("title")
    if not isinstance(title, str) or not title.strip():
        errors.add(path, "title.invalid", "title must be a non-empty string")
    elif "|" in title:
        errors.add(path, "title.invalid", "title cannot contain a table separator (|)")


def is_iso_date(value: object) -> bool:
    """True if `value` is a real calendar date written exactly as YYYY-MM-DD."""
    if not isinstance(value, str):
        return False
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def check_lifecycle(metadata: Metadata, path: str, errors: Errors) -> None:
    """Check `status`, `date`, the list-typed fields, and in-document references."""
    if metadata.get("status") not in STATUSES:
        errors.add(
            path,
            "status.invalid",
            f"status must be one of: {', '.join(sorted(STATUSES))}",
        )

    if not is_iso_date(metadata.get("date")):
        errors.add(path, "date.invalid", "date must be a real YYYY-MM-DD date")

    for field in LIST_FIELDS:
        if field in metadata and not isinstance(metadata[field], list):
            errors.add(path, "list.invalid", f"{field} must be an inline list")

    for field in REFERENCE_FIELDS:
        for referenced_id in list_field(metadata, field):
            if not ID_RE.fullmatch(referenced_id):
                errors.add(
                    path,
                    "reference.invalid",
                    f"{field} contains invalid ADR id: {referenced_id}",
                )
            elif referenced_id == metadata.get("id"):
                errors.add(path, "reference.self", f"{field} cannot reference itself")


def validate_document(file_path: Path) -> tuple[Metadata | None, Errors]:
    """Validate one ADR file; return its metadata (None if unreadable) and its errors."""
    errors = Errors()
    path = file_path.name
    filename_match = FILENAME_RE.fullmatch(path)
    if not filename_match:
        errors.add(path, "filename.invalid", "expected NNNN-lowercase-kebab-title.md")

    try:
        text = file_path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as error:
        errors.add(path, "file.read", str(error))
        return None, errors

    metadata, body = parse_frontmatter(text, path, errors)
    check_identity(metadata, path, errors, filename_match=filename_match)
    check_lifecycle(metadata, path, errors)
    validate_headings(body, metadata, path=path, errors=errors)
    return metadata, errors


def check_reference_lists(record: Record, records: dict[str, Record], errors: Errors) -> None:
    """Check each reference list for duplicates and for ids with no matching ADR."""
    for field in REFERENCE_FIELDS:
        references = list_field(record["metadata"], field)
        if len(references) != len(set(references)):
            errors.add(record["path"], "reference.duplicate", f"{field} contains duplicates")
        errors.extend(
            {
                "path": record["path"],
                "code": "reference.missing",
                "message": f"{field} references missing ADR {referenced_id}",
            }
            for referenced_id in references
            if referenced_id not in records
        )


def check_supersession_status(record: Record, errors: Errors) -> None:
    """Check that `status` agrees with whether `superseded_by` is set."""
    metadata, path = record["metadata"], record["path"]
    superseded_by = list_field(metadata, "superseded_by")
    if metadata.get("status") == "superseded" and not superseded_by:
        errors.add(path, "supersession.missing", "superseded ADR must set superseded_by")
    if metadata.get("status") != "superseded" and superseded_by:
        errors.add(
            path,
            "supersession.status",
            "ADR with superseded_by must have status superseded",
        )


def check_reciprocity(
    record: Record, records: dict[str, Record], errors: Errors, *, document_id: str
) -> None:
    """Check that supersedes / superseded_by links are mirrored on the other ADR."""
    metadata, path = record["metadata"], record["path"]
    for old_id in list_field(metadata, "supersedes"):
        if old_id not in records:
            continue
        old_metadata = records[old_id]["metadata"]
        if document_id not in list_field(old_metadata, "superseded_by"):
            errors.add(
                path,
                "supersession.reciprocal",
                f"ADR {old_id} must list {document_id} in superseded_by",
            )
        if old_metadata.get("status") != "superseded":
            errors.add(path, "supersession.status", f"ADR {old_id} must have status superseded")

    for new_id in list_field(metadata, "superseded_by"):
        if new_id in records and document_id not in list_field(
            records[new_id]["metadata"], "supersedes"
        ):
            errors.add(
                path,
                "supersession.reciprocal",
                f"ADR {new_id} must list {document_id} in supersedes",
            )


def validate_references(records: dict[str, Record], errors: Errors) -> None:
    """Check cross-document references and the supersession lifecycle."""
    for document_id in sorted(records):
        record = records[document_id]
        check_reference_lists(record, records, errors)
        check_supersession_status(record, errors)
        check_reciprocity(record, records, errors, document_id=document_id)


def index_row(document_id: str, record: Record) -> str:
    """Render one table row of the generated index."""
    metadata = record["metadata"]
    return (
        f"| [{document_id}]({record['path']}) | {metadata.get('title', '')} | "
        f"{metadata.get('status', '')} | {metadata.get('date', '')} |"
    )


def expected_index_block(records: dict[str, Record]) -> str:
    """Render the generated region of INDEX.md for `records`."""
    rows = [index_row(document_id, records[document_id]) for document_id in sorted(records)]
    table = INDEX_HEADER
    if rows:
        table += "\n" + "\n".join(rows)
    return "\n\n" + table + "\n\n"


def validate_index(directory: Path, records: dict[str, Record], errors: Errors) -> None:
    """Check INDEX.md exists, has one ordered marker pair, and matches the records."""
    index_path = directory / "INDEX.md"
    if not index_path.is_file():
        errors.add("INDEX.md", "index.missing", "ADR index does not exist")
        return
    try:
        text = index_path.read_text(encoding="utf-8").replace("\r\n", "\n")
    except (OSError, UnicodeError) as error:
        errors.add("INDEX.md", "index.read", str(error))
        return

    if (
        text.count(BEGIN_MARKER) != 1
        or text.count(END_MARKER) != 1
        or text.find(BEGIN_MARKER) > text.find(END_MARKER)
    ):
        errors.add(
            "INDEX.md",
            "index.markers",
            "index must contain one ordered BEGIN marker and END marker",
        )
        return
    generated = text.split(BEGIN_MARKER, 1)[1].split(END_MARKER, 1)[0]
    if generated != expected_index_block(records):
        errors.add(
            "INDEX.md",
            "index.generated",
            "generated block must exactly match ADR metadata in ascending ID order",
        )


def collect_records(directory: Path, errors: Errors) -> dict[str, Record]:
    """Validate every ADR file in `directory`; return the ones with a usable id."""
    records: dict[str, Record] = {}
    for file_path in sorted(directory.glob("*.md"), key=lambda path: path.name):
        if file_path.name == "INDEX.md":
            continue
        metadata, document_errors = validate_document(file_path)
        errors.extend(document_errors)
        if metadata and ID_RE.fullmatch(str(metadata.get("id", ""))):
            document_id = str(metadata["id"])
            if document_id in records:
                errors.add(
                    file_path.name,
                    "id.duplicate",
                    f"duplicate id also used by {records[document_id]['path']}",
                )
            else:
                records[document_id] = {"path": file_path.name, "metadata": metadata}
    return records


def validate_directory(directory: Path) -> tuple[dict[str, Record], Errors]:
    """Validate an ADR directory; return its records and every error found."""
    errors = Errors()
    if not directory.is_dir():
        errors.add(".", "directory.missing", "ADR directory does not exist")
        return {}, errors

    records = collect_records(directory, errors)
    validate_references(records, errors)
    validate_index(directory, records, errors)
    errors.sort(key=lambda item: (item["path"], item["code"], item["message"]))
    return records, errors


def main(argv: Sequence[str] | None = None) -> int:
    """Validate a directory of ADRs; exit 0 if valid, 1 if not."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", nargs="?", default="docs/adr")
    parser.add_argument("--json", action="store_true", dest="json_output")
    args = parser.parse_args(argv)

    records, errors = validate_directory(Path(args.directory))
    result = {"valid": not errors, "documents": len(records), "errors": errors}
    if args.json_output:
        print(json.dumps(result, indent=2))
    elif errors:
        for error in errors:
            print(f"{error['path']}: {error['code']}: {error['message']}")
        print(f"INVALID: {len(errors)} error(s) across {len(records)} ADR(s)")
    else:
        print(f"VALID: {len(records)} ADR(s)")
    return 0 if result["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
