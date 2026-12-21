#!/usr/bin/env python3

"""Validate Request for Comments documents and their generated index."""

from __future__ import annotations

import argparse
import ast
from datetime import date
import json
from pathlib import Path
import re
from typing import NotRequired, TYPE_CHECKING, TypedDict

if TYPE_CHECKING:
    from collections.abc import Sequence

OPEN_STATUSES = {"draft", "in-review"}
TERMINAL_STATUSES = {"approved", "rejected", "withdrawn"}
STATUSES = OPEN_STATUSES | TERMINAL_STATUSES
OUTCOME_STATUSES = {"rejected", "withdrawn"}
REQUIRED_FIELDS = (
    "id",
    "title",
    "status",
    "date",
    "updated",
    "authors",
    "reviewers",
    "adr",
    "outcome",
    "tags",
)
LIST_FIELDS = {"authors", "reviewers", "adr", "tags"}
FILENAME_RE = re.compile(r"^(\d{4})-([a-z0-9]+(?:-[a-z0-9]+)*)\.md$")
ID_RE = re.compile(r"^\d{4}$")
EXPECTED_HEADINGS = (
    (1, "RFC-{id}: {title}"),
    (2, "Summary"),
    (2, "Context and Problem Statement"),
    (2, "Goals and Non-Goals"),
    (2, "Proposed Solution"),
    (2, "Impact and Migration"),
    (2, "Drawbacks"),
    (2, "Alternatives Considered"),
    (2, "Supporting Materials"),
    (2, "Open Questions"),
    (2, "Decision"),
    (2, "References"),
)
BEGIN_MARKER = "<!-- BEGIN GENERATED INDEX - do not edit below this line -->"
END_MARKER = "<!-- END GENERATED INDEX -->"
OPEN_HEADER = (
    "| ID | Title | Status | Updated | Reviewers |\n|----|-------|--------|---------|-----------|"
)
CLOSED_HEADER = (
    "| ID | Title | Status | Updated | Outcome |\n|----|-------|--------|---------|---------|"
)
MIN_QUOTED_LENGTH = 2  # opening and closing quote

Metadata = dict[str, str | list[str]]


class Error(TypedDict):
    """One validation failure, as reported in the JSON output."""

    path: str
    code: str
    message: str


class Record(TypedDict):
    """A parsed RFC: its file name, frontmatter, and (once resolved) ADR links."""

    path: str
    metadata: Metadata
    adr_links: NotRequired[list[str]]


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


def scalar(metadata: Metadata, field: str) -> str:
    """Return a string-valued field, or an empty string if absent or not a string."""
    value = metadata.get(field, "")
    return value if isinstance(value, str) else ""


def list_field(metadata: Metadata, field: str) -> list[str]:
    """Return a list-valued field, or an empty list if absent or not a list."""
    value = metadata.get(field, [])
    return value if isinstance(value, list) else []


def meaningful_content(content: str) -> str:
    """Strip HTML comments and whitespace, leaving only content a reader would see."""
    return re.sub(r"<!--.*?-->", "", content, flags=re.DOTALL).strip()


def section_contents(body: str, matches: list[re.Match[str]]) -> dict[str, str]:
    """Map each section heading after the title to its meaningful content."""
    sections: dict[str, str] = {}
    for index, match in enumerate(matches[1:], 1):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(body)
        sections[match.group(2)] = meaningful_content(body[match.end() : end])
    return sections


def validate_headings(body: str, metadata: Metadata, *, path: str, errors: Errors) -> None:
    """Check the heading skeleton, non-empty sections, and Decision against status."""
    matches = list(re.finditer(r"^(#{1,6})\s+(.+?)\s*$", body, re.MULTILINE))
    headings = [(len(match.group(1)), match.group(2)) for match in matches]
    expected = [
        (
            level,
            title.format(
                id=metadata.get("id", "????"),
                title=metadata.get("title", ""),
            ),
        )
        for level, title in EXPECTED_HEADINGS
    ]
    if headings != expected:
        errors.add(
            path,
            "headings.structure",
            "headings must match the RFC template exactly and in order",
        )
        return

    sections = section_contents(body, matches)
    for heading, content in sections.items():
        if heading != "Decision" and not content:
            errors.add(path, "section.empty", f"section must not be empty: {heading}")

    status = metadata.get("status")
    decision = sections.get("Decision", "")
    if status in OPEN_STATUSES and decision:
        errors.add(
            path,
            "decision.open",
            "Decision must remain empty while status is draft or in-review",
        )
    if status in TERMINAL_STATUSES and not decision:
        errors.add(path, "decision.missing", "Decision must be populated for a terminal RFC")


def validate_date(metadata: Metadata, field: str, errors: Errors, *, path: str) -> str | None:
    """Return the date in `field` if it is a real YYYY-MM-DD date, else record an error."""
    value = metadata.get(field)
    if isinstance(value, str):
        try:
            if date.fromisoformat(value).isoformat() == value:
                return value
        except ValueError:
            pass
    errors.add(path, f"{field}.invalid", f"{field} must be a real YYYY-MM-DD date")
    return None


def check_identity(
    metadata: Metadata, path: str, errors: Errors, *, filename_match: re.Match[str] | None
) -> None:
    """Check `id`, `title` and `status`."""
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

    if metadata.get("status") not in STATUSES:
        errors.add(
            path,
            "status.invalid",
            f"status must be one of: {', '.join(sorted(STATUSES))}",
        )


def check_dates(metadata: Metadata, path: str, errors: Errors) -> None:
    """Check `date` and `updated`, and that updated is not before date."""
    created = validate_date(metadata, "date", errors, path=path)
    updated = validate_date(metadata, "updated", errors, path=path)
    if created and updated and updated < created:
        errors.add(path, "updated.order", "updated cannot be earlier than date")


def check_people(metadata: Metadata, path: str, errors: Errors) -> None:
    """Check the list-typed fields, and that authors and reviewers are named."""
    for field in LIST_FIELDS:
        if field in metadata and not isinstance(metadata[field], list):
            errors.add(path, "list.invalid", f"{field} must be an inline list")
    for field in ("authors", "reviewers"):
        values = metadata.get(field, [])
        if not isinstance(values, list):
            continue
        if not any(value.strip() for value in values):
            errors.add(path, f"{field}.empty", f"{field} must contain at least one name")
        if any("|" in value for value in values):
            errors.add(path, f"{field}.invalid", f"{field} cannot contain a table separator (|)")


def check_adr_references(metadata: Metadata, path: str, errors: Errors) -> None:
    """Check the `adr` handoff list against the RFC's status."""
    adr_ids = metadata.get("adr", [])
    if not isinstance(adr_ids, list):
        return
    status = metadata.get("status")
    if len(adr_ids) != len(set(adr_ids)):
        errors.add(path, "adr.duplicate", "adr contains duplicate IDs")
    errors.extend(
        {"path": path, "code": "adr.invalid", "message": f"invalid ADR id: {adr_id}"}
        for adr_id in adr_ids
        if not ID_RE.fullmatch(adr_id)
    )
    if status == "approved" and not adr_ids:
        errors.add(path, "adr.missing", "approved RFC must reference at least one ADR")
    if status != "approved" and adr_ids:
        errors.add(path, "adr.status", "only approved RFCs may reference ADRs")


def check_outcome(metadata: Metadata, path: str, errors: Errors) -> None:
    """Check `outcome`: required for rejected/withdrawn RFCs, forbidden otherwise."""
    status = metadata.get("status")
    outcome = scalar(metadata, "outcome")
    if "|" in outcome:
        errors.add(path, "outcome.invalid", "outcome cannot contain a table separator (|)")
    if status in OUTCOME_STATUSES and not outcome.strip():
        errors.add(path, "outcome.missing", f"{status} RFC must provide outcome")
    if status not in OUTCOME_STATUSES and outcome.strip():
        errors.add(path, "outcome.status", "outcome is only used for rejected or withdrawn RFCs")


def validate_document(file_path: Path) -> tuple[Metadata | None, Errors]:
    """Validate one RFC file; return its metadata (None if unreadable) and its errors."""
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
    check_dates(metadata, path, errors)
    check_people(metadata, path, errors)
    check_adr_references(metadata, path, errors)
    check_outcome(metadata, path, errors)
    validate_headings(body, metadata, path=path, errors=errors)
    return metadata, errors


def resolve_adr_links(directory: Path, records: dict[str, Record], errors: Errors) -> None:
    """Attach a link to the sibling ADR for each approved RFC's `adr` ids."""
    adr_directory = directory.parent / "adr"
    for document_id in sorted(records):
        record = records[document_id]
        metadata = record["metadata"]
        record["adr_links"] = []
        if metadata.get("status") != "approved":
            continue
        for adr_id in list_field(metadata, "adr"):
            matches = sorted(adr_directory.glob(f"{adr_id}-*.md")) if adr_directory.is_dir() else []
            if len(matches) != 1:
                errors.add(
                    record["path"],
                    "adr.resolve",
                    f"ADR {adr_id} must resolve to exactly one sibling docs/adr file",
                )
                continue
            record["adr_links"].append(f"[ADR-{adr_id}](../adr/{matches[0].name})")


def index_row(document_id: str, record: Record, last_column: str) -> str:
    """Render one table row of the generated index."""
    metadata = record["metadata"]
    return (
        f"| [{document_id}]({record['path']}) | {metadata.get('title', '')} | "
        f"{metadata.get('status', '')} | {metadata.get('updated', '')} | {last_column} |"
    )


def expected_index_block(records: dict[str, Record]) -> str:
    """Render the generated region of INDEX.md: an Open table and a Closed table."""
    open_records = [
        (document_id, record)
        for document_id, record in records.items()
        if record["metadata"].get("status") in OPEN_STATUSES
    ]
    closed_records = [
        (document_id, record)
        for document_id, record in records.items()
        if record["metadata"].get("status") in TERMINAL_STATUSES
    ]
    open_records.sort(
        key=lambda item: (scalar(item[1]["metadata"], "updated"), item[0]),
        reverse=True,
    )
    closed_records.sort(key=lambda item: (scalar(item[1]["metadata"], "updated"), item[0]))

    open_rows = [
        index_row(
            document_id, record, ", ".join(list_field(record["metadata"], "reviewers")) or "-"
        )
        for document_id, record in open_records
    ]
    closed_rows = [
        index_row(document_id, record, closed_outcome(record))
        for document_id, record in closed_records
    ]

    open_table = OPEN_HEADER + ("\n" + "\n".join(open_rows) if open_rows else "")
    closed_table = CLOSED_HEADER + ("\n" + "\n".join(closed_rows) if closed_rows else "")
    return f"\n\n## Open\n\n{open_table}\n\n## Closed\n\n{closed_table}\n\n"


def closed_outcome(record: Record) -> str:
    """The Outcome cell for a closed RFC: ADR links if approved, else its outcome text."""
    metadata = record["metadata"]
    if metadata.get("status") == "approved":
        return ", ".join(record.get("adr_links", [])) or "-"
    return scalar(metadata, "outcome") or "-"


def validate_index(directory: Path, records: dict[str, Record], errors: Errors) -> None:
    """Check INDEX.md exists, has one ordered marker pair, and matches the records."""
    index_path = directory / "INDEX.md"
    if not index_path.is_file():
        errors.add("INDEX.md", "index.missing", "RFC index does not exist")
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
            "generated block must exactly match RFC metadata and canonical ordering",
        )


def collect_records(directory: Path, errors: Errors) -> dict[str, Record]:
    """Validate every RFC file in `directory`; return the ones with a usable id."""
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
    """Validate an RFC directory; return its records and every error found."""
    errors = Errors()
    if not directory.is_dir():
        errors.add(".", "directory.missing", "RFC directory does not exist")
        return {}, errors

    records = collect_records(directory, errors)
    resolve_adr_links(directory, records, errors)
    validate_index(directory, records, errors)
    errors.sort(key=lambda item: (item["path"], item["code"], item["message"]))
    return records, errors


def main(argv: Sequence[str] | None = None) -> int:
    """Validate a directory of RFCs; exit 0 if valid, 1 if not."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", nargs="?", default="docs/rfc")
    parser.add_argument("--json", action="store_true", dest="json_output")
    args = parser.parse_args(argv)

    records, errors = validate_directory(Path(args.directory))
    result = {"valid": not errors, "documents": len(records), "errors": errors}
    if args.json_output:
        print(json.dumps(result, indent=2))
    elif errors:
        for error in errors:
            print(f"{error['path']}: {error['code']}: {error['message']}")
        print(f"INVALID: {len(errors)} error(s) across {len(records)} RFC(s)")
    else:
        print(f"VALID: {len(records)} RFC(s)")
    return 0 if result["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
