#!/usr/bin/env python3
"""Scan text for credentials, keys, and PII before it enters the ledger.

An instruction not to record secrets is not a control. This is the control.
Every log entry and handover document passes through here before it is written.

Design note: findings NEVER echo the matched value. A scrubber that prints the
secret it found to a terminal, a log file, or an agent's context has leaked it
a second time. Findings report line number, category, and a masked preview only.

Exit codes:
    0   clean
    1   warnings only (internal addresses, possible high-entropy strings)
    2   blocking findings (credentials, keys, PII) — do not write

Usage:
    ./scrub.py entry.md                 # check a file
    cat entry.md | ./scrub.py           # check stdin
    ./scrub.py entry.md --redact        # emit redacted text on stdout
    ./scrub.py entry.md --allow .scrubignore
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path
import re
import sys

BLOCK, WARN = "BLOCK", "WARN"

MASK_FULLY_UP_TO = 8  # values this short are masked entirely
ENTROPY_THRESHOLD = 4.2  # bits per character; above this a long token looks random

# (name, severity, compiled pattern). Ordered most specific first so that a
# match is attributed to the tightest rule that explains it.
RULES: list[tuple[str, str, re.Pattern[str]]] = [
    (
        "private key block",
        BLOCK,
        re.compile(
            r"-----BEGIN (?P<key>(?:[A-Z0-9]+ )*PRIVATE KEY(?: BLOCK)?)-----"
            r".*?(?:-----END (?P=key)-----|\Z)",
            re.S,
        ),
    ),
    ("AWS access key id", BLOCK, re.compile(r"\b(?:AKIA|ASIA|AGPA|AIDA|AROA)[0-9A-Z]{16}\b")),
    ("GitHub token", BLOCK, re.compile(r"\b(?:gh[pousr]_|github_pat_)[A-Za-z0-9_]{20,}\b")),
    ("GitLab token", BLOCK, re.compile(r"\bglpat-[A-Za-z0-9_-]{20,}\b")),
    ("Stripe secret", BLOCK, re.compile(r"\b(?:sk|rk)_live_[A-Za-z0-9]{20,}\b")),
    ("Slack token", BLOCK, re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b")),
    ("API key (sk- prefix)", BLOCK, re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")),
    (
        "JSON web token",
        BLOCK,
        re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"),
    ),
    (
        "connection string with credentials",
        BLOCK,
        re.compile(r"[a-zA-Z][a-zA-Z0-9+.-]*://(?P<val>[^\s:/@]+:[^\s/@]+)@"),
    ),
    (
        "secret assignment",
        BLOCK,
        re.compile(
            r"(?i)(?<![A-Za-z0-9_-])[\"']?[A-Za-z0-9_-]*"
            r"(?:password|passwd|pwd|secret|token|api[_-]?key"
            r"|access[_-]?key|private[_-]?key|credential|bearer)[\"']?"
            r"\s*[:=]\s*(?P<val>\"(?:\\.|[^\"\\])*(?:\"|\Z)"
            r"|'(?:\\.|[^'\\])*(?:'|\Z)|[^\s,}]+)"
        ),
    ),
    ("email address", BLOCK, re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    (
        "phone number",
        BLOCK,
        re.compile(
            r"(?<![\w.])(?:\+\d{1,3}[ .-]?)?(?:\(\d{3}\)|\d{3})"
            r"[ .-]\d{3}[ .-]\d{4}(?![\w.])"
        ),
    ),
    (
        "private network address",
        WARN,
        re.compile(
            r"\b(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))"
            r"\.\d{1,3}\.\d{1,3}\b"
        ),
    ),
]

# Values that look like secrets but are placeholders, references, or the
# explicitly-permitted identifiers the ledger exists to record.
PLACEHOLDER = re.compile(
    r"^(?:<.*>|\{\{.*\}\}|\$\{?\w+\}?|\*{3,}|x{3,}|REDACTED|CHANGEME|TODO"
    r"|None|null|true|false|\"\"|''|-)$",
    re.I,
)

# Git SHAs, image digests, and checksums are permitted identifiers, not secrets.
HEX_IDENTIFIER = re.compile(
    r"^(?:sha256:)?[0-9a-f]{7,8}$|^(?:sha256:)?[0-9a-f]{40}$"
    r"|^(?:sha256:)?[0-9a-f]{64}$",
    re.I,
)

ENTROPY_CANDIDATE = re.compile(r"\b[A-Za-z0-9+/=_-]{32,}\b")


def shannon_entropy(s: str) -> float:
    """Shannon entropy of `s` in bits per character; 0.0 for an empty string."""
    if not s:
        return 0.0
    return -sum((n := s.count(c) / len(s)) and n * math.log2(n) for c in set(s))


def mask(value: str) -> str:
    """Preview that identifies the location without reproducing the secret."""
    if len(value) <= MASK_FULLY_UP_TO:
        return "*" * len(value)
    return f"{value[:2]}{'*' * 6}{value[-2:]} (len {len(value)})"


def _merge_spans(spans: list[tuple[int, int, str, str]]) -> list[tuple[int, int, str, str]]:
    """Merge overlapping matches so a specific token never hides a larger secret."""
    merged: list[tuple[int, int, str, str]] = []
    for start, end, name, severity in sorted(spans, key=lambda span: (span[0], -span[1])):
        if merged and start < merged[-1][1]:
            old_start, old_end, old_name, old_severity = merged[-1]
            merged[-1] = (
                old_start,
                max(old_end, end),
                old_name,
                BLOCK if BLOCK in {severity, old_severity} else WARN,
            )
        else:
            merged.append((start, end, name, severity))
    return merged


def _ignored(text: str, start: int) -> bool:
    """Whether the match's line carries an explicit ignore marker."""
    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", start)
    return "scrub:ignore" in text[line_start : line_end if line_end >= 0 else len(text)]


def _spans(
    text: str, allow: set[str], *, respect_ignores: bool = True
) -> list[tuple[int, int, str, str]]:
    """Find complete credential spans, including multiline private key blocks."""
    claimed: list[tuple[int, int, str, str]] = []
    for name, severity, pattern in RULES:
        for match in pattern.finditer(text):
            group = "val" if match.groupdict().get("val") is not None else 0
            value = match.group(group)
            start, end = match.span(group)
            if value in allow or PLACEHOLDER.fullmatch(value.strip("\"'")):
                continue
            if respect_ignores and name != "private key block" and _ignored(text, start):
                continue
            claimed.append((start, end, name, severity))

    for match in ENTROPY_CANDIDATE.finditer(text):
        value = match.group(0)
        start, end = match.span()
        if (
            value in allow
            or HEX_IDENTIFIER.fullmatch(value)
            or (respect_ignores and _ignored(text, start))
        ):
            continue
        if any(start < ce and cs < end for cs, ce, _, _ in claimed):
            continue
        if shannon_entropy(value) > ENTROPY_THRESHOLD:
            claimed.append((start, end, "high-entropy string", WARN))
    return _merge_spans(claimed)


def scan(
    text: str, allow: set[str], *, respect_ignores: bool = True
) -> list[tuple[int, str, str, str]]:
    """Return (line_no, severity, category, masked_preview)."""
    return [
        (text.count("\n", 0, start) + 1, severity, name, mask(text[start:end]))
        for start, end, name, severity in _spans(text, allow, respect_ignores=respect_ignores)
    ]


def redact(text: str, allow: set[str], *, respect_ignores: bool = True) -> str:
    """Replace complete matches with `[REDACTED: <category>]` markers."""
    for start, end, name, _severity in reversed(
        _spans(text, allow, respect_ignores=respect_ignores)
    ):
        text = f"{text[:start]}[REDACTED: {name}]{text[end:]}"
    return text


def main() -> int:
    """Scan a file or stdin; exit 0 clean, 1 warnings only, 2 blocking findings."""
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("path", nargs="?", type=Path, help="file to scan (default: stdin)")
    ap.add_argument(
        "--redact", action="store_true", help="emit redacted text on stdout instead of a report"
    )
    ap.add_argument("--allow", type=Path, help="file of known-safe literals, one per line")
    ap.add_argument(
        "--no-ignore-markers", action="store_true", help="scan lines carrying scrub:ignore markers"
    )
    args = ap.parse_args()

    try:
        text = args.path.read_text(encoding="utf-8") if args.path else sys.stdin.read()
        allow = (
            {
                line.strip()
                for line in args.allow.read_text(encoding="utf-8").splitlines()
                if line.strip() and not line.lstrip().startswith("#")
            }
            if args.allow
            else set()
        )
    except (OSError, UnicodeError):
        print("blocking: could not read scrubber input or allow file", file=sys.stderr)
        return 2

    if args.redact:
        sys.stdout.write(redact(text, allow, respect_ignores=not args.no_ignore_markers))
        return 0

    findings = scan(text, allow, respect_ignores=not args.no_ignore_markers)
    if not findings:
        print("clean — no credentials or PII detected")
        return 0

    blocking = [f for f in findings if f[1] == BLOCK]
    for lineno, severity, name, preview in findings:
        print(f"[{severity}] line {lineno}: {name} — {preview}")

    print(f"\n{len(blocking)} blocking, {len(findings) - len(blocking)} warning")
    if blocking:
        print("DO NOT WRITE. Replace each value with a reference to where it lives, then re-run.")
    return 2 if blocking else 1


if __name__ == "__main__":
    raise SystemExit(main())
