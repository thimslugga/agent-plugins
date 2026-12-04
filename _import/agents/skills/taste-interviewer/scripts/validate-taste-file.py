#!/usr/bin/env python3

"""Validate a taste-interviewer voice profile markdown file.

Checks the structural contract from references/output-schema.md:
frontmatter fields, required sections, quick-reference-card-first ordering,
a non-empty Never list, and a questions_asked count that matches the
transcript. Exits 0 when there are no errors (warnings are advisory, including
unlabeled items and an Always list longer than Never), 1 on any error, 2 on
unreadable input.

Usage:
    validate-taste-file.py <profile.md> [--json]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

FRONTMATTER_REQUIRED = ("name", "version", "updated")
FRONTMATTER_RECOMMENDED = ("interview_date", "questions_asked", "format")

FRONTMATTER_BLOCK_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*(?:\n|\Z)", re.S)

SECTION_CHECKS_RE = (
    ("quick reference card", re.compile(r"^##\s+quick reference card", re.I | re.M)),
    ("Always list", re.compile(r"^###\s+always\b", re.I | re.M)),
    ("Never list", re.compile(r"^###\s+never\b", re.I | re.M)),
    ("anti-overfitting guide", re.compile(r"^##\s+anti-overfitting guide", re.I | re.M)),
    ("model usage instructions", re.compile(r"^##\s+how to use this file", re.I | re.M)),
)

TRANSCRIPT_RE = re.compile(r"^##\s+(interview transcript|transcript|appendix)", re.I | re.M)
FREQUENCY_RE = re.compile(r"\b(HARD RULE|STRONG TENDENCY|LIGHT PREFERENCE)\b")
LIST_ITEM_RE = re.compile(r"^\s*[-*]\s+\S", re.M)
QUESTION_HEADING_RE = re.compile(r"^###\s+Q\d+\b", re.M)
HEADING_RE = re.compile(r"^#{1,3}\s+", re.M)


def parse_frontmatter(text: str) -> dict[str, str] | None:
    match = FRONTMATTER_BLOCK_RE.match(text)
    if not match:
        return None
    fields: dict[str, str] = {}
    for line in match.group(1).splitlines():
        key, sep, value = line.partition(":")
        if sep:
            fields[key.strip().lower()] = value.strip()
    return fields


def section_body(text: str, heading_re: re.Pattern[str]) -> str:
    """Return the text under the first heading matching heading_re, up to the
    next heading of equal or higher level."""
    match = heading_re.search(text)
    if not match:
        return ""
    level = len(re.match(r"#+", match.group(0)).group(0))  # type: ignore[union-attr]
    rest = text[match.end():]
    nxt = re.search(rf"^#{{1,{level}}}\s+", rest, re.M)
    return rest[: nxt.start()] if nxt else rest


def list_items(body: str) -> list[str]:
    """Return each bullet in body as one string, joining wrapped continuation lines."""
    items: list[str] = []
    for line in body.splitlines():
        if LIST_ITEM_RE.match(line):
            items.append(line.strip())
        elif line.strip() and items:
            items[-1] += " " + line.strip()
    return items


def validate(text: str) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    fields = parse_frontmatter(text)
    if fields is None:
        errors.append("missing frontmatter block (--- ... ---) at the top of the file")
    else:
        for key in FRONTMATTER_REQUIRED:
            if not fields.get(key):
                errors.append(f"frontmatter is missing required field: {key}")
        for key in FRONTMATTER_RECOMMENDED:
            if not fields.get(key):
                warnings.append(f"frontmatter is missing recommended field: {key}")

    found: dict[str, re.Match[str] | None] = {}
    for label, pattern in SECTION_CHECKS_RE:
        match = pattern.search(text)
        found[label] = match
        if match is None:
            errors.append(f"missing required section: {label}")

    card = found["quick reference card"]
    transcript = TRANSCRIPT_RE.search(text)
    if transcript is not None:
        if card is None:
            pass  # already reported as a missing section
        elif card.start() > transcript.start():
            errors.append(
                "quick reference card must come before the interview transcript "
                "(models weight early context)"
            )
    else:
        warnings.append("no interview transcript / appendix section found")

    never_body = section_body(text, SECTION_CHECKS_RE[2][1])
    if never_body and not LIST_ITEM_RE.search(never_body):
        errors.append("Never list is empty: taste is refusals, this list must be specific")

    items = {
        label: list_items(section_body(text, SECTION_CHECKS_RE[index][1]))
        for label, index in (("Always", 1), ("Never", 2))
    }
    for label, bullets in items.items():
        for item in bullets:
            if not FREQUENCY_RE.search(item):
                warnings.append(
                    f"{label} item has no frequency label (read as LIGHT PREFERENCE): {item[:60]}"
                )
    if len(items["Always"]) > len(items["Never"]):
        warnings.append(
            "Always list is longer than Never list: taste is mostly refusals, "
            "so Never should be the longest part of the card"
        )

    question_count = len(QUESTION_HEADING_RE.findall(text))
    if transcript is not None and question_count == 0:
        errors.append("transcript has no '### Q<n>: <question>' entries")
    claimed = fields.get("questions_asked") if fields else None
    if claimed:
        if not claimed.isdigit():
            errors.append(f"questions_asked is not a number: {claimed}")
        elif int(claimed) != question_count:
            errors.append(
                f"questions_asked is {claimed} but the transcript has {question_count} entries"
            )

    if not FREQUENCY_RE.search(text):
        warnings.append(
            "no frequency labels found (HARD RULE / STRONG TENDENCY / LIGHT PREFERENCE)"
        )

    return errors, warnings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate a voice profile markdown file.")
    parser.add_argument("path", help="path to the voice profile .md file")
    parser.add_argument("--json", action="store_true", help="emit results as JSON")
    args = parser.parse_args(argv)

    path = Path(args.path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"[ERROR] cannot read {path}: {exc}", file=sys.stderr)
        return 2

    errors, warnings = validate(text)
    ok = not errors

    if args.json:
        print(json.dumps({"ok": ok, "errors": errors, "warnings": warnings}, indent=2))
    else:
        for message in errors:
            print(f"[ERROR] {message}")
        for message in warnings:
            print(f"[WARN] {message}")
        if ok and not warnings:
            print("OK: profile passes all checks")
        elif ok:
            print("OK: profile passes (with warnings)")

    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
