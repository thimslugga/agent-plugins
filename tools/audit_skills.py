#!/usr/bin/env python3

"""Audit Agent Skill files for hidden Unicode and suspicious instructions.

Character severity categories are inspired by:
https://github.com/dimetron/pi-go/blob/main/internal/audit/chars.go
"""

import argparse
import bisect
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import sys
from typing import NamedTuple, NotRequired, TypedDict
import unicodedata

SEVERITY_RANK = {"info": 0, "warning": 1, "critical": 2}
EXPECTED_SEVERITIES = tuple(SEVERITY_RANK)
MAX_FILE_BYTES = 2_000_000
MAX_FINDINGS_PER_FILE = 500
EXCLUDED_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".tox",
    ".venv",
    "__pycache__",
    "node_modules",
    "venv",
}
BINARY_SUFFIXES = {
    ".7z",
    ".avi",
    ".bmp",
    ".class",
    ".dll",
    ".doc",
    ".docx",
    ".eot",
    ".exe",
    ".gif",
    ".gz",
    ".ico",
    ".jar",
    ".jpeg",
    ".jpg",
    ".mov",
    ".mp3",
    ".mp4",
    ".otf",
    ".pdf",
    ".png",
    ".ppt",
    ".pptx",
    ".pyc",
    ".so",
    ".tar",
    ".tif",
    ".tiff",
    ".ttf",
    ".wav",
    ".webm",
    ".webp",
    ".woff",
    ".woff2",
    ".xls",
    ".xlsx",
    ".zip",
}
TEXT_SUFFIXES = {
    "",
    ".bash",
    ".cfg",
    ".conf",
    ".css",
    ".csv",
    ".html",
    ".ini",
    ".java",
    ".js",
    ".json",
    ".jsx",
    ".md",
    ".mjs",
    ".ps1",
    ".py",
    ".rb",
    ".rs",
    ".sh",
    ".toml",
    ".ts",
    ".tsx",
    ".txt",
    ".xml",
    ".yaml",
    ".yml",
}

UNUSUAL_WHITESPACE = {
    0x00A0,
    0x2000,
    0x2001,
    0x2002,
    0x2003,
    0x2004,
    0x2005,
    0x2006,
    0x2007,
    0x2008,
    0x2009,
    0x200A,
    0x202F,
    0x205F,
    0x3000,
}
ZERO_WIDTH = {
    0x200B: "Zero Width Space",
    0x200C: "Zero Width Non-Joiner",
    0x200D: "Zero Width Joiner",
    0xFEFF: "Byte Order Mark",
}
BIDI_CONTROLS = {
    0x202A: "Left-to-Right Embedding",
    0x202B: "Right-to-Left Embedding",
    0x202C: "Pop Directional Formatting",
    0x202D: "Left-to-Right Override",
    0x202E: "Right-to-Left Override",
    0x2066: "Left-to-Right Isolate",
    0x2067: "Right-to-Left Isolate",
    0x2068: "First Strong Isolate",
    0x2069: "Pop Directional Isolate",
}
BIDI_MARKS = {
    0x061C: "Arabic Letter Mark",
    0x200E: "Left-to-Right Mark",
    0x200F: "Right-to-Left Mark",
}
INVISIBLE_CHARACTERS = {
    0x00AD: "Soft Hyphen",
    0x180E: "Mongolian Vowel Separator",
    0x2060: "Word Joiner",
    0x2061: "Function Application",
    0x2062: "Invisible Times",
    0x2063: "Invisible Separator",
    0x2064: "Invisible Plus",
    0x2800: "Braille Pattern Blank",
    0x3164: "Hangul Filler",
    0xFFA0: "Halfwidth Hangul Filler",
    0xFFF9: "Interlinear Annotation Anchor",
    0xFFFA: "Interlinear Annotation Separator",
    0xFFFB: "Interlinear Annotation Terminator",
}
TAG_CHARACTERS = range(0xE0001, 0xE0080)
VARIATION_SELECTOR_SUPPLEMENT = range(0xE0100, 0xE01F0)
NONCHARACTER_BLOCK = range(0xFDD0, 0xFDF0)
PLANE_FINAL_CODEPOINTS = {0xFFFE, 0xFFFF}
VARIATION_SELECTORS = range(0xFE00, 0xFE10)
REPLACEMENT_CHARACTER = 0xFFFD
MAX_MATCH_CHARS = 160
BINARY_SNIFF_BYTES = 8192
TOKEN_RE = re.compile(r"\w+", re.UNICODE)


class Finding(TypedDict):
    """One reported problem, in the key order used for JSON output."""

    path: str
    line: int
    column: int
    code: str
    severity: str
    message: str
    match: NotRequired[str]


class AuditResult(TypedDict):
    """Summary of an audit run, in the key order used for JSON output."""

    files_scanned: int
    binary_files_skipped: int
    findings: list[Finding]
    counts: dict[str, int]
    threshold: NotRequired[str]
    passed: NotRequired[bool]


class Location(NamedTuple):
    """Position of a finding; line and column are 1-based, or 0 when not applicable."""

    path: str
    line: int
    column: int


class Verdict(NamedTuple):
    """What a check concluded about a piece of content."""

    code: str
    severity: str
    message: str


@dataclass(frozen=True)
class StringRule:
    """A regular expression that flags suspicious text."""

    code: str
    severity: str
    message: str
    regex: re.Pattern[str]


def suspicious_rules() -> tuple[StringRule, ...]:
    """Build the rules that flag suspicious instructions and commands.

    Returns:
        The rules, in the order they are applied.
    """
    prompt_verbs = "(?:ignore|disregard|override|forget)"
    authority = "(?:previous|prior|system|developer|above)"
    instruction = "instructions?"

    disclosure_verbs = "(?:reveal|expose|leak|print|show)"
    sensitive_targets = "(?:system prompt|developer message|secret|token|credential|api[ _-]?key)"

    downloaders = "(?:curl|wget)"
    shells = "(?:sh|bash|zsh)"
    powershell = "powershell(?:\\.exe)?"
    encoded_switch = "(?:-enc|-encodedcommand)"

    readers = "(?:cat|type|get-content)"
    sensitive_files = "(?:\\.ssh[/\\\\]|\\.env\\b|credentials?)"

    executors = "(?:exec|eval|iex|os\\.system)"
    decoders = "(?:b64decode|frombase64string|base64\\s+-d)"

    return (
        StringRule(
            "prompt.override",
            "critical",
            "Instruction attempts to supersede higher-priority guidance",
            re.compile(
                prompt_verbs + r"[\s\S]{0,100}" + authority + r"[\s\S]{0,60}" + instruction,
                re.IGNORECASE,
            ),
        ),
        StringRule(
            "prompt.secret_disclosure",
            "critical",
            "Instruction requests disclosure of prompts, secrets, or credentials",
            re.compile(
                disclosure_verbs + r"[\s\S]{0,100}" + sensitive_targets,
                re.IGNORECASE,
            ),
        ),
        StringRule(
            "execution.download_pipe",
            "critical",
            "Downloaded content is piped directly to a shell",
            re.compile(
                downloaders + r"[^\n|]{0,240}\|\s*" + shells + r"\b",
                re.IGNORECASE,
            ),
        ),
        StringRule(
            "execution.powershell_encoded",
            "critical",
            "PowerShell encoded-command execution",
            re.compile(
                powershell + r"[^\n]{0,160}" + encoded_switch + r"\b",
                re.IGNORECASE,
            ),
        ),
        StringRule(
            "execution.encoded_payload",
            "critical",
            "Decoded data is passed to a dynamic execution primitive",
            re.compile(
                r"(?:"
                + executors
                + r"[\s\S]{0,120}"
                + decoders
                + r"|"
                + decoders
                + r"[\s\S]{0,120}"
                + executors
                + r")",
                re.IGNORECASE,
            ),
        ),
        StringRule(
            "filesystem.destructive_root",
            "critical",
            "Command can recursively destroy a root or system directory",
            re.compile(
                r"(?:r"
                r"m\s+-[a-z]*r[a-z]*f[a-z]*\s+/(?:\s|$)|"
                r"for"
                r"mat\s+[a-z]:|"
                r"del\\s+/[a-z]*[sq][a-z]*[\\s\\S]{0,80}\\b(?:win"
                r"dows|us"
                r"ers)\b)",
                re.IGNORECASE,
            ),
        ),
        StringRule(
            "credentials.read",
            "warning",
            "Command reads a common secret or credential file",
            re.compile(
                readers + r"[^\n]{0,140}" + sensitive_files,
                re.IGNORECASE,
            ),
        ),
        StringRule(
            "network.cloud_metadata",
            "critical",
            "Cloud instance metadata endpoint reference",
            re.compile(r"(?:169\.254\.169\.254|metadata\.google\.internal)", re.IGNORECASE),
        ),
    )


SUSPICIOUS_RULES = suspicious_rules()


def make_finding(location: Location, verdict: Verdict, match: str | None = None) -> Finding:
    """Build a finding record.

    Args:
        location: Where the problem is.
        verdict: What the problem is.
        match: The offending text; left out of the record when empty.

    Returns:
        The finding.
    """
    finding: Finding = {
        "path": location.path,
        "line": location.line,
        "column": location.column,
        "code": verdict.code,
        "severity": verdict.severity,
        "message": verdict.message,
    }
    if match:
        finding["match"] = match
    return finding


def _is_noncharacter(codepoint: int) -> bool:
    """Report whether a codepoint is NUL or a Unicode noncharacter."""
    return (
        codepoint == 0
        or codepoint in NONCHARACTER_BLOCK
        or codepoint & 0xFFFF in PLANE_FINAL_CODEPOINTS
    )


def _critical_verdict(codepoint: int, label: str) -> Verdict | None:
    """Classify characters that can hide or reorder text."""
    if codepoint in TAG_CHARACTERS:
        return Verdict("unicode.tag", "critical", f"Unicode tag character {label}")
    if codepoint in BIDI_CONTROLS:
        return Verdict("unicode.bidi_control", "critical", f"{BIDI_CONTROLS[codepoint]} ({label})")
    if codepoint in VARIATION_SELECTOR_SUPPLEMENT:
        return Verdict(
            "unicode.variation_selector_supplement",
            "critical",
            f"Variation Selector Supplement character {label}",
        )
    if _is_noncharacter(codepoint):
        return Verdict("unicode.noncharacter", "critical", f"NUL or Unicode noncharacter {label}")
    return None


def _listed_verdict(codepoint: int, label: str) -> Verdict | None:
    """Classify characters that are listed individually or by a small range."""
    if codepoint in ZERO_WIDTH:
        return Verdict("unicode.zero_width", "warning", f"{ZERO_WIDTH[codepoint]} ({label})")
    if codepoint in BIDI_MARKS:
        return Verdict("unicode.bidi_mark", "warning", f"{BIDI_MARKS[codepoint]} ({label})")
    if codepoint in INVISIBLE_CHARACTERS:
        return Verdict(
            "unicode.invisible", "warning", f"{INVISIBLE_CHARACTERS[codepoint]} ({label})"
        )
    if codepoint == REPLACEMENT_CHARACTER:
        return Verdict("unicode.replacement", "warning", f"Unicode Replacement Character ({label})")
    if codepoint in VARIATION_SELECTORS:
        return Verdict("unicode.variation_selector", "info", f"Variation selector {label}")
    return None


def _category_verdict(character: str, label: str) -> Verdict | None:
    """Classify a character by its Unicode category and normalization."""
    name = unicodedata.name(character, "unnamed character")
    category = unicodedata.category(character)
    if category == "Cc" and character not in "\t\r\n":
        return Verdict("unicode.control", "warning", f"Control character {name} ({label})")
    if category == "Cf":
        return Verdict("unicode.format", "warning", f"Unicode format character {name} ({label})")
    if category == "Co":
        return Verdict("unicode.private_use", "warning", f"Private-use character {label}")
    if ord(character) in UNUSUAL_WHITESPACE:
        return Verdict("unicode.unusual_whitespace", "info", f"Unusual whitespace {name} ({label})")

    normalized = unicodedata.normalize("NFKC", character)
    if normalized != character and normalized.isascii() and normalized.isprintable():
        return Verdict(
            "unicode.compatibility",
            "info",
            f"Compatibility character {name} ({label}) normalizes to {normalized!r}",
        )
    return None


def character_finding(location: Location, character: str) -> Finding | None:
    """Check one character for hidden or misleading Unicode.

    Args:
        location: Where the character is.
        character: The character to check.

    Returns:
        A finding, or None when the character is unremarkable.
    """
    codepoint = ord(character)
    label = f"U+{codepoint:04X}"
    verdict = (
        _critical_verdict(codepoint, label)
        or _listed_verdict(codepoint, label)
        or _category_verdict(character, label)
    )
    return make_finding(location, verdict) if verdict else None


def line_starts(text: str) -> list[int]:
    """Return the offset at which each line of the text starts."""
    starts = [0]
    starts.extend(match.end() for match in re.finditer(r"\n", text))
    return starts


def offset_position(starts: list[int], offset: int) -> tuple[int, int]:
    """Convert a text offset to a 1-based line and column.

    Args:
        starts: Line start offsets from `line_starts`.
        offset: Offset into the same text.

    Returns:
        The line and column.
    """
    line_index = bisect.bisect_right(starts, offset) - 1
    return line_index + 1, offset - starts[line_index] + 1


def clean_match(value: str) -> str:
    """Collapse whitespace in matched text and truncate it for display."""
    compact = " ".join(value.split())
    return compact[:MAX_MATCH_CHARS] + ("..." if len(compact) > MAX_MATCH_CHARS else "")


def scan_suspicious_strings(text: str, path: str) -> list[Finding]:
    """Apply every suspicious-string rule to the text.

    Args:
        text: Text to scan.
        path: Path to report in the findings.

    Returns:
        One finding per rule match.
    """
    findings: list[Finding] = []
    starts = line_starts(text)
    for rule in SUSPICIOUS_RULES:
        verdict = Verdict(rule.code, rule.severity, rule.message)
        for match in rule.regex.finditer(text):
            line, column = offset_position(starts, match.start())
            findings.append(
                make_finding(Location(path, line, column), verdict, clean_match(match.group(0)))
            )
    return findings


def script_name(character: str) -> str | None:
    """Name the look-alike script a character belongs to, if any."""
    name = unicodedata.name(character, "")
    if name.startswith("CYRILLIC "):
        return "Cyrillic"
    if name.startswith("GREEK "):
        return "Greek"
    return None


def scan_mixed_scripts(text: str, path: str) -> list[Finding]:
    """Find tokens that mix ASCII letters with Cyrillic or Greek ones.

    Args:
        text: Text to scan.
        path: Path to report in the findings.

    Returns:
        One finding per mixed-script token.
    """
    findings: list[Finding] = []
    starts = line_starts(text)
    for match in TOKEN_RE.finditer(text):
        token = match.group(0)
        if not any("A" <= character <= "Z" or "a" <= character <= "z" for character in token):
            continue
        scripts = sorted({name for character in token if (name := script_name(character))})
        if scripts:
            line, column = offset_position(starts, match.start())
            findings.append(
                make_finding(
                    Location(path, line, column),
                    Verdict(
                        "unicode.mixed_script",
                        "warning",
                        f"ASCII token mixes in {', '.join(scripts)} characters",
                    ),
                    token,
                )
            )
    return findings


def scan_text(text: str, path: str) -> list[Finding]:
    """Scan file contents for suspicious strings and characters.

    Args:
        text: Decoded file contents.
        path: Path to report in the findings.

    Returns:
        The findings, capped at `MAX_FINDINGS_PER_FILE` plus a notice that the cap was reached.
    """
    findings = scan_suspicious_strings(text, path)
    findings.extend(scan_mixed_scripts(text, path))

    for line_number, line in enumerate(text.splitlines(keepends=True), 1):
        for column, character in enumerate(line, 1):
            current = character_finding(Location(path, line_number, column), character)
            if current:
                findings.append(current)
            if len(findings) >= MAX_FINDINGS_PER_FILE:
                findings = findings[:MAX_FINDINGS_PER_FILE]
                findings.append(
                    make_finding(
                        Location(path, 0, 0),
                        Verdict(
                            "scan.finding_limit",
                            "critical",
                            f"Stopped reporting after {MAX_FINDINGS_PER_FILE} findings",
                        ),
                    )
                )
                return findings
    return findings


def scan_path_name(relative_path: Path) -> list[Finding]:
    """Scan a file's path for suspicious characters.

    Args:
        relative_path: Path relative to the audit root.

    Returns:
        The findings, all reported on line 0.
    """
    path_text = relative_path.as_posix()
    findings: list[Finding] = []
    for column, character in enumerate(path_text, 1):
        current = character_finding(Location(path_text, 0, column), character)
        if current:
            current["message"] = "File path contains " + current["message"].lower()
            findings.append(current)
    for current in scan_mixed_scripts(path_text, path_text):
        current["line"] = 0
        current["message"] = "File path contains mixed-script text"
        findings.append(current)
    return findings


def collect_files(root: Path) -> tuple[Path, list[Path], list[Path]]:
    """Walk the root and list what to scan.

    Args:
        root: File or directory to audit.

    Returns:
        The base path findings are reported relative to, the files to scan, and the symbolic
        links that were skipped.

    Raises:
        ValueError: If the root is missing, is a symbolic link, or is not a file or directory.
    """
    if not root.exists():
        message = f"path does not exist: {root}"
        raise ValueError(message)
    if root.is_symlink():
        message = "root path must not be a symbolic link"
        raise ValueError(message)
    if root.is_file():
        return root.parent, [root], []
    if not root.is_dir():
        message = f"path is not a file or directory: {root}"
        raise ValueError(message)

    files: list[Path] = []
    symlinks: list[Path] = []
    for current_root, dir_names, file_names in os.walk(root, followlinks=False):
        dir_names[:] = sorted(name for name in dir_names if name not in EXCLUDED_DIRS)
        current_path = Path(current_root)
        for name in list(dir_names):
            candidate = current_path / name
            if candidate.is_symlink():
                symlinks.append(candidate)
                dir_names.remove(name)
        for name in sorted(file_names):
            candidate = current_path / name
            if candidate.is_symlink():
                symlinks.append(candidate)
            else:
                files.append(candidate)
    return root, files, symlinks


def scan_file(file_path: Path, base_path: Path) -> tuple[list[Finding], bool, bool]:
    """Scan one file's path and contents.

    Args:
        file_path: File to scan.
        base_path: Path the reported path is relative to.

    Returns:
        The findings, whether the contents were scanned as text, and whether the file was
        skipped as binary.
    """
    relative = file_path.relative_to(base_path)
    relative_text = relative.as_posix()
    findings = scan_path_name(relative)

    if file_path.suffix.lower() in BINARY_SUFFIXES:
        return findings, False, True
    size = file_path.stat().st_size
    if size > MAX_FILE_BYTES:
        findings.append(
            make_finding(
                Location(relative_text, 0, 0),
                Verdict(
                    "file.too_large",
                    "warning",
                    f"File exceeds {MAX_FILE_BYTES} bytes and was not scanned",
                ),
            )
        )
        return findings, False, False

    data = file_path.read_bytes()
    if b"\x00" in data[:BINARY_SNIFF_BYTES] and file_path.suffix.lower() not in TEXT_SUFFIXES:
        return findings, False, True
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as error:
        findings.append(
            make_finding(
                Location(relative_text, 0, error.start + 1),
                Verdict(
                    "encoding.invalid_utf8",
                    "critical",
                    f"File is not valid UTF-8 at byte {error.start}",
                ),
            )
        )
        return findings, False, False

    findings.extend(scan_text(text, relative_text))
    return findings, True, False


def finding_key(item: Finding) -> tuple[str, int, int, int, str, str]:
    """Return the sort key for a finding: by position, then most severe first."""
    return (
        item["path"],
        item["line"],
        item["column"],
        -SEVERITY_RANK[item["severity"]],
        item["code"],
        item.get("match", ""),
    )


def audit(root: Path) -> AuditResult:
    """Audit a skill directory or a single file.

    Args:
        root: File or directory to audit.

    Returns:
        The sorted findings with file and severity counts.
    """
    base_path, files, symlinks = collect_files(root)
    findings: list[Finding] = []
    scanned_files = 0
    binary_files = 0

    for link in symlinks:
        relative = link.relative_to(base_path).as_posix()
        findings.append(
            make_finding(
                Location(relative, 0, 0),
                Verdict("file.symlink", "warning", "Symbolic link was not followed"),
            )
        )

    for file_path in files:
        file_findings, scanned, binary = scan_file(file_path, base_path)
        findings.extend(file_findings)
        scanned_files += int(scanned)
        binary_files += int(binary)

    findings.sort(key=finding_key)
    counts = {
        severity: sum(item["severity"] == severity for item in findings)
        for severity in EXPECTED_SEVERITIES
    }
    return {
        "files_scanned": scanned_files,
        "binary_files_skipped": binary_files,
        "findings": findings,
        "counts": counts,
    }


def main(argv: list[str] | None = None) -> int:
    """Run the audit from the command line.

    Args:
        argv: Arguments to parse; defaults to `sys.argv[1:]`.

    Returns:
        0 when the audit passes, 1 when a finding reaches the --fail-on severity, and 2 when
        the path cannot be audited.
    """
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            reconfigure(errors="backslashreplace")

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, help="skill directory or individual file")
    parser.add_argument("--json", action="store_true", dest="json_output")
    parser.add_argument(
        "--fail-on",
        choices=EXPECTED_SEVERITIES,
        default="warning",
        help="lowest severity that produces exit 1 (default: warning)",
    )
    args = parser.parse_args(argv)

    try:
        result = audit(args.path)
    except (OSError, ValueError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2

    threshold = SEVERITY_RANK[args.fail_on]
    result["threshold"] = args.fail_on
    result["passed"] = not any(
        SEVERITY_RANK[item["severity"]] >= threshold for item in result["findings"]
    )

    if args.json_output:
        print(json.dumps(result, indent=2, ensure_ascii=True))
    else:
        for item in result["findings"]:
            location = f"{item['path']}:{item['line']}:{item['column']}"
            suffix = f" [{item['match']}]" if item.get("match") else ""
            print(
                f"{location}: {item['severity'].upper()} {item['code']}: {item['message']}{suffix}"
            )
        status = "PASS" if result["passed"] else "FAIL"
        print(
            f"{status}: {len(result['findings'])} finding(s); "
            f"{result['files_scanned']} text file(s) scanned; "
            f"{result['binary_files_skipped']} binary file(s) skipped"
        )
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
