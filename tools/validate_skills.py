#!/usr/bin/env python3

"""Skill Validation Script for Claude Skills Repository.

Validates skill structure, YAML frontmatter, and count consistency.
Run before releases to prevent broken skills from being published.

Usage:
    python tools/validate_skills.py              # Run all checks
    python tools/validate_skills.py --check yaml # YAML-related checks only
    python tools/validate_skills.py --check references  # Reference checks only
    python tools/validate_skills.py --check workflows   # Workflow definition checks only
    python tools/validate_skills.py --check crossrefs   # Cross-reference validation only
    python tools/validate_skills.py --skill react-expert  # Single skill
    python tools/validate_skills.py --format json  # JSON for CI

Exit codes:
    0 = Success (warnings allowed)
    1 = Errors found
"""

from abc import ABC, abstractmethod
import argparse
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum, IntEnum
import json
from pathlib import Path
import re
import sys
from typing import Any

# Try to import PyYAML, fall back to simple parser if not available
try:
    import yaml

    HAS_PYYAML = True
except ImportError:
    HAS_PYYAML = False


def _strip_quotes(value: str) -> str:
    """Strip one pair of surrounding double quotes from a scalar value.

    Args:
        value: Scalar text taken from the right-hand side of a mapping entry.

    Returns:
        The value without its surrounding double quotes, or unchanged if unquoted.
    """
    if value.startswith('"') and value.endswith('"'):
        return value[1:-1]
    return value


@dataclass
class _SimpleYamlState:
    """Mutable parser state for :func:`simple_yaml_parse`.

    Attributes:
        result: Top-level mapping built so far.
        current_key: Top-level key whose children are being collected, if any.
        current_collection: Children collected for ``current_key``. ``None`` until the
            first child line decides whether the collection is a list or a mapping.
    """

    result: dict[str, Any] = field(default_factory=dict)
    current_key: str | None = None
    current_collection: list[str] | dict[str, str] | None = None

    def add_list_item(self, line: str) -> None:
        """Record an indented ``- item`` line under the current key.

        Args:
            line: Raw input line that starts with an indented list marker.
        """
        if self.current_key is None:
            return
        if self.current_collection is None:
            # First child is a list item — this is a list
            self.current_collection = []
        if isinstance(self.current_collection, list):
            self.current_collection.append(line.strip().lstrip("- ").strip())

    def add_nested_pair(self, line: str) -> None:
        """Record an indented ``key: value`` line under the current key.

        Args:
            line: Raw input line that is indented and contains a colon.
        """
        if self.current_key is None:
            return
        if self.current_collection is None:
            # First child is a key: value — this is a dict
            self.current_collection = {}
        if isinstance(self.current_collection, dict):
            nested_parts = line.strip().split(":", 1)
            nested_key = nested_parts[0].strip()
            nested_value = nested_parts[1].strip() if len(nested_parts) > 1 else ""
            self.current_collection[nested_key] = _strip_quotes(nested_value)

    def start_top_level(self, line: str) -> None:
        """Record a top-level ``key: value`` line, closing any open collection.

        Args:
            line: Raw, unindented input line that contains a colon.
        """
        self._save_current()

        parts = line.split(":", 1)
        key = parts[0].strip()
        value = parts[1].strip() if len(parts) > 1 else ""

        if not value:
            # Starts a collection — type determined by first child
            self.current_key = key
        else:
            self.result[key] = _strip_quotes(value)

    def finish(self) -> dict[str, Any]:
        """Store any collection that is still open and return the parsed mapping.

        Returns:
            The top-level mapping parsed from the input.
        """
        self._save_current()
        return self.result

    def _save_current(self) -> None:
        """Store the open key's collection and reset the state.

        A key with no children is stored as an empty mapping, wherever it appears.
        """
        if self.current_key is not None:
            if self.current_collection is None:
                # Key with no children — store as empty dict
                self.result[self.current_key] = {}
            else:
                self.result[self.current_key] = self.current_collection
        self.current_key = None
        self.current_collection = None


def simple_yaml_parse(yaml_str: str) -> dict[str, Any]:
    """Parse the subset of YAML used by skill frontmatter.

    Handles the basic structure used in this project:
    - Simple key: value pairs
    - Lists with - prefix
    - One level of nested mappings (e.g., metadata: with indented key: value)

    Args:
        yaml_str: YAML text to parse.

    Returns:
        The parsed top-level mapping.
    """
    state = _SimpleYamlState()

    for line in yaml_str.strip().split("\n"):
        # Skip empty lines
        if not line.strip():
            continue

        # Check for list item (indented with -)
        if line.startswith(("  - ", "    - ")):
            state.add_list_item(line)
        # Check for nested key: value (indented, part of a mapping)
        elif line.startswith("  ") and ":" in line:
            state.add_nested_pair(line)
        # Check for top-level key: value pair
        elif ":" in line and not line.startswith(" "):
            state.start_top_level(line)

    # Save any remaining collection
    return state.finish()


def parse_yaml(yaml_str: str) -> dict[str, Any]:
    """Parse YAML using PyYAML if available, otherwise use simple parser.

    Args:
        yaml_str: YAML text to parse.

    Returns:
        The parsed document, or an empty mapping when the document is empty.
    """
    if HAS_PYYAML:
        return yaml.safe_load(yaml_str) or {}
    return simple_yaml_parse(yaml_str)


def _read_text(path: Path) -> str:
    """Read a file using the interpreter's default text encoding.

    Args:
        path: File to read.

    Returns:
        The decoded file contents.
    """
    # Explicit encoding omitted on purpose: keep the historical locale-default decoding.
    return path.read_text()  # ruff: ignore[unspecified-encoding]


def _load_yaml_file(path: Path) -> object:
    """Read and parse a YAML file without normalising the parsed document.

    Unlike :func:`parse_yaml`, an empty document is not replaced by an empty mapping,
    so callers can tell an empty file from one whose top level is not a mapping.

    Args:
        path: YAML file to load.

    Returns:
        The parsed document: ``None`` when the file holds no document, otherwise
        whatever its top level is (a mapping in every valid workflow file).
    """
    text = _read_text(path)
    if HAS_PYYAML:
        return yaml.safe_load(text)
    # The fallback parser always builds a mapping; an empty one means no content.
    return simple_yaml_parse(text) or None


def _attempt[T](func: Callable[..., T], *args: object) -> tuple[T | None, Exception | None]:
    """Call ``func`` and capture any exception instead of propagating it.

    YAML loading can raise arbitrary exception types (parser errors, constructor
    ``ValueError``s, I/O and decoding errors), and callers report or skip every one of
    them, so the broad catch lives here in a single place.

    Args:
        func: Callable to invoke.
        *args: Positional arguments forwarded to ``func``.

    Returns:
        ``(result, None)`` when the call succeeds, otherwise ``(None, exception)``.
    """
    try:
        return func(*args), None
    # Broad on purpose: every failure is reported or skipped by the caller.
    except Exception as e:  # ruff: ignore[blind-except]
        return None, e


# =============================================================================
# Constants
# =============================================================================

SKILLS_DIR = "skills"
REQUIRED_FIELDS = ["name", "description"]
MAX_DESCRIPTION_LENGTH = 1024
DESCRIPTION_TRIGGER = "Use when"
NAME_PATTERN = re.compile(r"^[a-zA-Z0-9-]+$")

# Number of parts produced by splitting a document with complete frontmatter on ---
FRONTMATTER_PARTS = 3

# Required metadata sub-fields (under the metadata key)
REQUIRED_METADATA_FIELDS = [
    "triggers",
    "role",
    "scope",
    "output-format",
    "domain",
    "related-skills",
]

# Known domain values (warning, not error, for unknown)
KNOWN_DOMAINS = {
    "language",
    "backend",
    "frontend",
    "infrastructure",
    "api-architecture",
    "quality",
    "devops",
    "security",
    "data-ml",
    "platform",
    "specialized",
    "workflow",
}

# Valid enum values for metadata fields
VALID_SCOPES = {
    "implementation",
    "review",
    "design",
    "system-design",
    "analysis",
    "testing",
    "infrastructure",
    "optimization",
    "architecture",
}

VALID_OUTPUT_FORMATS = {
    "code",
    "document",
    "report",
    "architecture",
    "analysis",
    "manifests",
    "specification",
    "schema",
    "analysis-and-code",
}

# Canonical section order (H2 headers)
CANONICAL_SECTIONS = [
    "Role Definition",
    "When to Use This Skill",
    "Core Workflow",
    "Reference Guide",
    "Constraints",
    "Output Templates",
    "Knowledge Reference",
    "Related Skills",
]

# Line count thresholds for SKILL.md
MIN_NON_BLANK_LINES = 80
MAX_NON_BLANK_LINES = 100

# Number of numbered steps expected in the Core Workflow section
EXPECTED_WORKFLOW_STEPS = 5

# Minimum number of canonical sections needed before their order can be checked
MIN_SECTIONS_FOR_ORDER_CHECK = 2

# How many leading lines of a reference file are scanned for legacy headers
REFERENCE_HEADER_LINES = 10

# Width of the separator rules in the table report
TABLE_WIDTH = 80

# Compiled regex patterns for body content checks
CORE_WORKFLOW_PATTERN = re.compile(r"##\s*Core\s+Workflow")
WHEN_TO_USE_PATTERN = re.compile(r"##\s*When\s+to\s+Use(?:\s+This\s+Skill)?", re.IGNORECASE)
NUMBERED_STEP_PATTERN = re.compile(r"^\d+\.\s", re.MULTILINE)
BULLET_PATTERN = re.compile(r"^\s*[-*]\s")
NEXT_SECTION_PATTERN = re.compile(r"\n##\s+")
H2_HEADER_PATTERN = re.compile(r"^##\s+(.+)$", re.MULTILINE)

# Files to check for count consistency
COUNT_FILES = [
    ".claude-plugin/plugin.json",
    ".claude-plugin/marketplace.json",
    "README.md",
    "ROADMAP.md",
    "QUICKSTART.md",
    "assets/social-preview.html",
]


# =============================================================================
# Workflow Constants
# =============================================================================

COMMANDS_DIR_WORKFLOW = "commands"
MANIFEST_FILE = "commands/workflow-manifest.yaml"

# Required fields in per-command YAML definitions
REQUIRED_DEFINITION_FIELDS = [
    "command",
    "path",
    "description",
    "inputs",
    "outputs",
    "requires",
]

# Valid values for workflow definition fields
VALID_INPUT_TYPES = {"string", "url", "list[url]", "list[string]", "flag", "file[]"}
VALID_OUTPUT_TYPES = {"url", "document", "tickets", "report", "file", "directory"}
VALID_REQUIRES = {"ticketing", "documentation"}
VALID_STATUS = {"existing", "planned", "deprecated"}
VALID_PHASES = {"intake", "discovery", "planning", "execution", "retrospective"}
VALID_DEPENDENCY_STRENGTHS = {"required", "recommended"}


# =============================================================================
# Data Classes
# =============================================================================


class Severity(Enum):
    """Severity of a validation issue."""

    ERROR = "error"
    WARNING = "warning"


class DFSColor(IntEnum):
    """Colors for DFS cycle detection."""

    WHITE = 0  # Unvisited
    GRAY = 1  # In progress
    BLACK = 2  # Completed


@dataclass
class FrontmatterResult:
    """Result of frontmatter extraction."""

    frontmatter: dict[str, Any]
    body: str
    skill_md: Path


@dataclass
class ValidationIssue:
    """Individual validation issue."""

    skill: str
    check: str
    severity: Severity
    message: str
    file: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Convert the issue to a JSON-serialisable mapping.

        Returns:
            Mapping with the issue's fields; the severity is given by its value.
        """
        return {
            "skill": self.skill,
            "check": self.check,
            "severity": self.severity.value,
            "message": self.message,
            "file": self.file,
        }


@dataclass
class ValidationResult:
    """Per-skill validation results."""

    skill: str
    issues: list[ValidationIssue] = field(default_factory=list)

    @property
    def has_errors(self) -> bool:
        """Whether any issue for this skill is an error."""
        return any(i.severity == Severity.ERROR for i in self.issues)

    @property
    def has_warnings(self) -> bool:
        """Whether any issue for this skill is a warning."""
        return any(i.severity == Severity.WARNING for i in self.issues)

    def to_dict(self) -> dict[str, Any]:
        """Convert the per-skill result to a JSON-serialisable mapping.

        Returns:
            Mapping with the skill name, its issues and the error/warning flags.
        """
        return {
            "skill": self.skill,
            "issues": [i.to_dict() for i in self.issues],
            "has_errors": self.has_errors,
            "has_warnings": self.has_warnings,
        }


@dataclass
class ValidationReport:
    """Full validation report."""

    results: list[ValidationResult] = field(default_factory=list)
    count_issues: list[ValidationIssue] = field(default_factory=list)
    workflow_issues: list[ValidationIssue] = field(default_factory=list)
    crossref_issues: list[ValidationIssue] = field(default_factory=list)

    @property
    def has_errors(self) -> bool:
        """Whether any issue anywhere in the report is an error."""
        return (
            any(r.has_errors for r in self.results)
            or any(i.severity == Severity.ERROR for i in self.count_issues)
            or any(i.severity == Severity.ERROR for i in self.workflow_issues)
            or any(i.severity == Severity.ERROR for i in self.crossref_issues)
        )

    @property
    def total_errors(self) -> int:
        """Total number of error-severity issues in the report."""
        count = sum(1 for r in self.results for i in r.issues if i.severity == Severity.ERROR)
        count += sum(1 for i in self.count_issues if i.severity == Severity.ERROR)
        count += sum(1 for i in self.workflow_issues if i.severity == Severity.ERROR)
        count += sum(1 for i in self.crossref_issues if i.severity == Severity.ERROR)
        return count

    @property
    def total_warnings(self) -> int:
        """Total number of warning-severity issues in the report."""
        count = sum(1 for r in self.results for i in r.issues if i.severity == Severity.WARNING)
        count += sum(1 for i in self.count_issues if i.severity == Severity.WARNING)
        count += sum(1 for i in self.workflow_issues if i.severity == Severity.WARNING)
        count += sum(1 for i in self.crossref_issues if i.severity == Severity.WARNING)
        return count

    def to_dict(self) -> dict[str, Any]:
        """Convert the full report to a JSON-serialisable mapping.

        Returns:
            Mapping with every issue group and a summary block.
        """
        return {
            "results": [r.to_dict() for r in self.results],
            "count_issues": [i.to_dict() for i in self.count_issues],
            "workflow_issues": [i.to_dict() for i in self.workflow_issues],
            "crossref_issues": [i.to_dict() for i in self.crossref_issues],
            "summary": {
                "total_skills": len(self.results),
                "total_errors": self.total_errors,
                "total_warnings": self.total_warnings,
                "has_errors": self.has_errors,
            },
        }


# =============================================================================
# Checker Classes (Strategy Pattern)
# =============================================================================


class BaseChecker(ABC):
    """Abstract base class for skill checkers."""

    name: str = "base"
    category: str = "general"

    @staticmethod
    def _extract_frontmatter(skill_path: Path) -> FrontmatterResult | None:
        """Extract frontmatter safely, returning None if invalid.

        Args:
            skill_path: Path to the skill directory.

        Returns:
            The parsed frontmatter and body, or None when SKILL.md is missing or its
            frontmatter cannot be parsed.
        """
        skill_md = skill_path / "SKILL.md"
        if not skill_md.exists():
            return None
        content = skill_md.read_text()
        if not content.startswith("---"):
            return None
        parts = content.split("---", 2)
        if len(parts) < FRONTMATTER_PARTS:
            return None
        frontmatter, error = _attempt(parse_yaml, parts[1])
        if error is not None or frontmatter is None:
            return None
        return FrontmatterResult(frontmatter, parts[2], skill_md)

    @abstractmethod
    def check(self, skill_path: Path, skill_name: str) -> list[ValidationIssue]:
        """Run the check and return any issues found.

        Args:
            skill_path: Path to the skill directory.
            skill_name: Name of the skill directory.

        Returns:
            Issues found by this check; empty when the skill passes.
        """


class YamlChecker(BaseChecker):
    """Validates YAML frontmatter parsing."""

    name = "yaml"
    category = "yaml"

    def check(self, skill_path: Path, skill_name: str) -> list[ValidationIssue]:
        """Check that SKILL.md exists and has parseable YAML frontmatter.

        Args:
            skill_path: Path to the skill directory.
            skill_name: Name of the skill directory.

        Returns:
            Issues found by this check; empty when the skill passes.
        """
        issues = []
        skill_md = skill_path / "SKILL.md"

        if not skill_md.exists():
            issues.append(
                ValidationIssue(
                    skill=skill_name,
                    check=self.name,
                    severity=Severity.ERROR,
                    message="Missing SKILL.md file",
                    file=str(skill_md),
                )
            )
            return issues

        content = skill_md.read_text()
        if not content.startswith("---"):
            issues.append(
                ValidationIssue(
                    skill=skill_name,
                    check=self.name,
                    severity=Severity.ERROR,
                    message="SKILL.md does not start with YAML frontmatter (---)",
                    file=str(skill_md),
                )
            )
            return issues

        parts = content.split("---", 2)
        if len(parts) < FRONTMATTER_PARTS:
            issues.append(
                ValidationIssue(
                    skill=skill_name,
                    check=self.name,
                    severity=Severity.ERROR,
                    message="Invalid YAML frontmatter structure (missing closing ---)",
                    file=str(skill_md),
                )
            )
            return issues

        _, error = _attempt(parse_yaml, parts[1])
        if error is not None:
            issues.append(
                ValidationIssue(
                    skill=skill_name,
                    check=self.name,
                    severity=Severity.ERROR,
                    message=f"YAML parsing error: {error}",
                    file=str(skill_md),
                )
            )

        return issues


class RequiredFieldsChecker(BaseChecker):
    """Validates required YAML fields are present."""

    name = "required-fields"
    category = "yaml"

    def check(self, skill_path: Path, skill_name: str) -> list[ValidationIssue]:
        """Check that every required frontmatter field is present.

        Args:
            skill_path: Path to the skill directory.
            skill_name: Name of the skill directory.

        Returns:
            Issues found by this check; empty when the skill passes.
        """
        result = self._extract_frontmatter(skill_path)
        if result is None:
            return []  # YamlChecker will report this

        return [
            ValidationIssue(
                skill=skill_name,
                check=self.name,
                severity=Severity.ERROR,
                message=f"Missing required field: {fld}",
                file=str(result.skill_md),
            )
            for fld in REQUIRED_FIELDS
            if fld not in result.frontmatter
        ]


class NameFormatChecker(BaseChecker):
    """Validates skill name format (letters, numbers, hyphens only)."""

    name = "name-format"
    category = "yaml"

    def check(self, skill_path: Path, skill_name: str) -> list[ValidationIssue]:
        """Check the skill name format and that it matches the directory name.

        Args:
            skill_path: Path to the skill directory.
            skill_name: Name of the skill directory.

        Returns:
            Issues found by this check; empty when the skill passes.
        """
        result = self._extract_frontmatter(skill_path)
        if result is None:
            return []

        issues = []
        name = result.frontmatter.get("name", "")
        if name and not NAME_PATTERN.match(name):
            issues.append(
                ValidationIssue(
                    skill=skill_name,
                    check=self.name,
                    severity=Severity.ERROR,
                    message=(
                        f"Invalid name format: '{name}'. Use only letters, numbers, and hyphens."
                    ),
                    file=str(result.skill_md),
                )
            )

        # Also check that directory name matches skill name
        if name and name != skill_name:
            issues.append(
                ValidationIssue(
                    skill=skill_name,
                    check=self.name,
                    severity=Severity.WARNING,
                    message=f"Directory name '{skill_name}' doesn't match skill name '{name}'",
                    file=str(result.skill_md),
                )
            )

        return issues


class DescriptionLengthChecker(BaseChecker):
    """Validates description is within max length."""

    name = "description-length"
    category = "yaml"

    def check(self, skill_path: Path, skill_name: str) -> list[ValidationIssue]:
        """Check that the description does not exceed the maximum length.

        Args:
            skill_path: Path to the skill directory.
            skill_name: Name of the skill directory.

        Returns:
            Issues found by this check; empty when the skill passes.
        """
        result = self._extract_frontmatter(skill_path)
        if result is None:
            return []

        issues = []
        description = result.frontmatter.get("description", "")
        if description and len(description) > MAX_DESCRIPTION_LENGTH:
            issues.append(
                ValidationIssue(
                    skill=skill_name,
                    check=self.name,
                    severity=Severity.WARNING,
                    message=(
                        f"Description exceeds {MAX_DESCRIPTION_LENGTH} chars "
                        f"({len(description)} chars)"
                    ),
                    file=str(result.skill_md),
                )
            )

        return issues


class DescriptionFormatChecker(BaseChecker):
    """Validates description contains a 'Use when' trigger clause."""

    name = "description-format"
    category = "yaml"

    def check(self, skill_path: Path, skill_name: str) -> list[ValidationIssue]:
        """Check that the description contains the trigger clause.

        Args:
            skill_path: Path to the skill directory.
            skill_name: Name of the skill directory.

        Returns:
            Issues found by this check; empty when the skill passes.
        """
        result = self._extract_frontmatter(skill_path)
        if result is None:
            return []

        issues = []
        description = result.frontmatter.get("description", "")
        if description and DESCRIPTION_TRIGGER not in description:
            issues.append(
                ValidationIssue(
                    skill=skill_name,
                    check=self.name,
                    severity=Severity.WARNING,
                    message=(
                        f"Description should contain a '{DESCRIPTION_TRIGGER}' trigger clause "
                        "(no process steps)"
                    ),
                    file=str(result.skill_md),
                )
            )

        return issues


class MetadataFieldsChecker(BaseChecker):
    """Validates metadata key exists with required sub-fields."""

    name = "metadata-fields"
    category = "yaml"

    def check(self, skill_path: Path, skill_name: str) -> list[ValidationIssue]:
        """Check the metadata mapping and its required sub-fields.

        Args:
            skill_path: Path to the skill directory.
            skill_name: Name of the skill directory.

        Returns:
            Issues found by this check; empty when the skill passes.
        """
        result = self._extract_frontmatter(skill_path)
        if result is None:
            return []

        issues = []
        metadata = result.frontmatter.get("metadata")
        if metadata is None:
            issues.append(
                ValidationIssue(
                    skill=skill_name,
                    check=self.name,
                    severity=Severity.ERROR,
                    message="Missing 'metadata' key",
                    file=str(result.skill_md),
                )
            )
            return issues

        if not isinstance(metadata, dict):
            issues.append(
                ValidationIssue(
                    skill=skill_name,
                    check=self.name,
                    severity=Severity.ERROR,
                    message="'metadata' must be a mapping",
                    file=str(result.skill_md),
                )
            )
            return issues

        issues.extend(
            ValidationIssue(
                skill=skill_name,
                check=self.name,
                severity=Severity.ERROR,
                message=f"Missing required metadata field: {fld}",
                file=str(result.skill_md),
            )
            for fld in REQUIRED_METADATA_FIELDS
            if fld not in metadata
        )

        # Validate triggers is a non-empty string
        triggers = metadata.get("triggers")
        if triggers is not None and (not isinstance(triggers, str) or not triggers.strip()):
            issues.append(
                ValidationIssue(
                    skill=skill_name,
                    check=self.name,
                    severity=Severity.ERROR,
                    message="'metadata.triggers' must be a non-empty string",
                    file=str(result.skill_md),
                )
            )

        # Validate domain is a known value (warning, not error)
        domain = metadata.get("domain")
        if domain is not None and domain not in KNOWN_DOMAINS:
            issues.append(
                ValidationIssue(
                    skill=skill_name,
                    check=self.name,
                    severity=Severity.WARNING,
                    message=(
                        f"Unknown domain: '{domain}'. Known: {', '.join(sorted(KNOWN_DOMAINS))}"
                    ),
                    file=str(result.skill_md),
                )
            )

        # Validate related-skills is a non-empty string with valid skill references
        if "related-skills" in metadata:
            issues.extend(
                self._check_related_skills(
                    metadata.get("related-skills"), skill_path, skill_name, skill_md=result.skill_md
                )
            )

        return issues

    def _check_related_skills(
        self, related: object, skill_path: Path, skill_name: str, *, skill_md: Path
    ) -> list[ValidationIssue]:
        """Validate the ``metadata.related-skills`` value.

        Args:
            related: Raw value of the ``related-skills`` metadata field.
            skill_path: Path to the skill directory.
            skill_name: Name of the skill directory.
            skill_md: Path to the skill's SKILL.md, used for reporting.

        Returns:
            Issues for an empty or non-string value, or for each referenced skill that
            has no directory next to this skill.
        """
        if related is None or (isinstance(related, str) and not related.strip()):
            return [
                ValidationIssue(
                    skill=skill_name,
                    check=self.name,
                    severity=Severity.WARNING,
                    message="'metadata.related-skills' is empty",
                    file=str(skill_md),
                )
            ]
        if not isinstance(related, str):
            return [
                ValidationIssue(
                    skill=skill_name,
                    check=self.name,
                    severity=Severity.ERROR,
                    message="'metadata.related-skills' must be a string",
                    file=str(skill_md),
                )
            ]

        # Validate each comma-separated value resolves to an existing skill directory
        skills_dir = skill_path.parent
        return [
            ValidationIssue(
                skill=skill_name,
                check=self.name,
                severity=Severity.WARNING,
                message=f"'metadata.related-skills' references non-existent skill: '{ref}'",
                file=str(skill_md),
            )
            for ref in (r.strip() for r in related.split(","))
            if ref and not (skills_dir / ref).is_dir()
        ]


class ReferencesDirectoryChecker(BaseChecker):
    """Validates references/ directory exists."""

    name = "references-directory"
    category = "references"

    def check(self, skill_path: Path, skill_name: str) -> list[ValidationIssue]:
        """Check that a references/ directory exists.

        Args:
            skill_path: Path to the skill directory.
            skill_name: Name of the skill directory.

        Returns:
            Issues found by this check; empty when the skill passes.
        """
        issues = []
        refs_dir = skill_path / "references"

        if not refs_dir.exists():
            issues.append(
                ValidationIssue(
                    skill=skill_name,
                    check=self.name,
                    severity=Severity.ERROR,
                    message="Missing references/ directory",
                    file=str(refs_dir),
                )
            )
        elif not refs_dir.is_dir():
            issues.append(
                ValidationIssue(
                    skill=skill_name,
                    check=self.name,
                    severity=Severity.ERROR,
                    message="'references' exists but is not a directory",
                    file=str(refs_dir),
                )
            )

        return issues


class ReferenceFileCountChecker(BaseChecker):
    """Validates skill has at least 1 reference file."""

    name = "reference-file-count"
    category = "references"

    def check(self, skill_path: Path, skill_name: str) -> list[ValidationIssue]:
        """Check that references/ holds at least one Markdown file.

        Args:
            skill_path: Path to the skill directory.
            skill_name: Name of the skill directory.

        Returns:
            Issues found by this check; empty when the skill passes.
        """
        issues = []
        refs_dir = skill_path / "references"

        if not refs_dir.exists() or not refs_dir.is_dir():
            return issues  # ReferencesDirectoryChecker will report this

        ref_files = list(refs_dir.glob("*.md"))
        if len(ref_files) == 0:
            issues.append(
                ValidationIssue(
                    skill=skill_name,
                    check=self.name,
                    severity=Severity.WARNING,
                    message="No reference files found in references/",
                    file=str(refs_dir),
                )
            )

        return issues


class NonStandardHeadersChecker(BaseChecker):
    """Reports reference files with non-standard headers that should be removed.

    The official Agent Skills spec (https://agentskills.io/specification) does not
    require any specific headers in reference files. This checker identifies files
    that have the old project-specific 'Reference for:' and 'Load when:' headers
    so they can be cleaned up.
    """

    name = "non-standard-headers"
    category = "references"

    def check(self, skill_path: Path, skill_name: str) -> list[ValidationIssue]:
        """Check reference files for legacy project-specific headers.

        Args:
            skill_path: Path to the skill directory.
            skill_name: Name of the skill directory.

        Returns:
            Issues found by this check; empty when the skill passes.
        """
        issues = []
        refs_dir = skill_path / "references"

        if not refs_dir.exists() or not refs_dir.is_dir():
            return issues

        ref_files = list(refs_dir.glob("*.md"))
        for ref_file in ref_files:
            content = ref_file.read_text()
            lines = content.split("\n")[:REFERENCE_HEADER_LINES]  # Check the leading lines only
            header_text = "\n".join(lines)

            has_ref_for = "Reference for:" in header_text
            has_load_when = "Load when:" in header_text

            if has_ref_for or has_load_when:
                headers_found = []
                if has_ref_for:
                    headers_found.append("'Reference for:'")
                if has_load_when:
                    headers_found.append("'Load when:'")
                issues.append(
                    ValidationIssue(
                        skill=skill_name,
                        check=self.name,
                        severity=Severity.ERROR,
                        message=(
                            f"Has non-standard headers ({', '.join(headers_found)}) "
                            "- must be removed"
                        ),
                        file=str(ref_file),
                    )
                )

        return issues


class MetadataEnumChecker(BaseChecker):
    """Generic checker for metadata enum fields."""

    field_name: str = ""  # e.g., "scope"
    valid_values: frozenset[str] = frozenset()

    def check(self, skill_path: Path, skill_name: str) -> list[ValidationIssue]:
        """Check that the configured metadata field holds a known value.

        Args:
            skill_path: Path to the skill directory.
            skill_name: Name of the skill directory.

        Returns:
            Issues found by this check; empty when the skill passes.
        """
        result = self._extract_frontmatter(skill_path)
        if result is None:
            return []

        metadata = result.frontmatter.get("metadata", {})
        if not isinstance(metadata, dict):
            return []

        value = metadata.get(self.field_name)
        if value is not None and value not in self.valid_values:
            return [
                ValidationIssue(
                    skill=skill_name,
                    check=self.name,
                    severity=Severity.WARNING,
                    message=(
                        f"Unknown {self.field_name}: '{value}'. "
                        f"Expected: {', '.join(sorted(self.valid_values))}"
                    ),
                    file=str(result.skill_md),
                )
            ]
        return []


class ScopeEnumChecker(MetadataEnumChecker):
    """Validates metadata.scope uses a known value."""

    name = "scope-enum"
    category = "yaml"
    field_name = "scope"
    valid_values = frozenset(VALID_SCOPES)


class OutputFormatEnumChecker(MetadataEnumChecker):
    """Validates metadata.output-format uses a known value."""

    name = "output-format-enum"
    category = "yaml"
    field_name = "output-format"
    valid_values = frozenset(VALID_OUTPUT_FORMATS)


class CoreWorkflowStepCountChecker(BaseChecker):
    """Validates Core Workflow section has exactly 5 numbered steps."""

    name = "core-workflow-steps"
    category = "yaml"

    def check(self, skill_path: Path, skill_name: str) -> list[ValidationIssue]:
        """Check the number of numbered steps in the Core Workflow section.

        Args:
            skill_path: Path to the skill directory.
            skill_name: Name of the skill directory.

        Returns:
            Issues found by this check; empty when the skill passes.
        """
        result = self._extract_frontmatter(skill_path)
        if result is None:
            return []

        # Find Core Workflow section
        workflow_match = CORE_WORKFLOW_PATTERN.search(result.body)
        if not workflow_match:
            return [
                ValidationIssue(
                    skill=skill_name,
                    check=self.name,
                    severity=Severity.WARNING,
                    message="Missing '## Core Workflow' section",
                    file=str(result.skill_md),
                )
            ]

        # Get section content (up to next H2 or end of file)
        section_start = workflow_match.end()
        next_section = NEXT_SECTION_PATTERN.search(result.body[section_start:])
        if next_section:
            section_content = result.body[section_start : section_start + next_section.start()]
        else:
            section_content = result.body[section_start:]

        # Count numbered list items (e.g., "1. ", "2. ", etc.)
        steps = NUMBERED_STEP_PATTERN.findall(section_content)
        step_count = len(steps)

        if step_count != EXPECTED_WORKFLOW_STEPS:
            return [
                ValidationIssue(
                    skill=skill_name,
                    check=self.name,
                    severity=Severity.WARNING,
                    message=(
                        f"Core Workflow has {step_count} steps (expected {EXPECTED_WORKFLOW_STEPS})"
                    ),
                    file=str(result.skill_md),
                )
            ]

        return []


class WhenToUseFormatChecker(BaseChecker):
    """Validates 'When to Use' section uses bullet list format."""

    name = "when-to-use-format"
    category = "yaml"

    def check(self, skill_path: Path, skill_name: str) -> list[ValidationIssue]:
        """Check that the 'When to Use' section is mostly a bullet list.

        Args:
            skill_path: Path to the skill directory.
            skill_name: Name of the skill directory.

        Returns:
            Issues found by this check; empty when the skill passes.
        """
        result = self._extract_frontmatter(skill_path)
        if result is None:
            return []

        # Find "When to Use" section (various forms)
        section_match = WHEN_TO_USE_PATTERN.search(result.body)
        if not section_match:
            # Section is optional; don't warn if missing
            return []

        # Get section content (up to next H2 or end of file)
        section_start = section_match.end()
        next_section = NEXT_SECTION_PATTERN.search(result.body[section_start:])
        if next_section:
            section_content = result.body[section_start : section_start + next_section.start()]
        else:
            section_content = result.body[section_start:]

        # Check for bullet list format
        lines = section_content.strip().split("\n")
        content_lines = [
            line for line in lines if line.strip() and not line.strip().startswith("#")
        ]

        if not content_lines:
            return []

        # Check if lines use bullet format (- or *)
        non_bullet_lines = [
            line for line in content_lines if line.strip() and not BULLET_PATTERN.match(line)
        ]

        # Allow some non-bullet lines (like sub-items or code blocks), but warn if majority is prose
        if len(non_bullet_lines) > len(content_lines) // 2:
            return [
                ValidationIssue(
                    skill=skill_name,
                    check=self.name,
                    severity=Severity.WARNING,
                    message="'When to Use' section should use bullet list format (- or *)",
                    file=str(result.skill_md),
                )
            ]

        return []


class SectionOrderChecker(BaseChecker):
    """Validates H2 sections appear in canonical order."""

    name = "section-order"
    category = "yaml"

    def check(self, skill_path: Path, skill_name: str) -> list[ValidationIssue]:
        """Check that canonical H2 sections appear in canonical order.

        Args:
            skill_path: Path to the skill directory.
            skill_name: Name of the skill directory.

        Returns:
            Issues found by this check; empty when the skill passes.
        """
        result = self._extract_frontmatter(skill_path)
        if result is None:
            return []

        # Extract all H2 headers
        headers = H2_HEADER_PATTERN.findall(result.body)

        # Filter to only canonical sections (ignore non-standard headers)
        canonical_set = set(CANONICAL_SECTIONS)
        found_canonical = [h.strip() for h in headers if h.strip() in canonical_set]

        if len(found_canonical) < MIN_SECTIONS_FOR_ORDER_CHECK:
            # Not enough canonical sections to check order
            return []

        # Check order: for each pair of canonical sections found, verify order
        for i, section in enumerate(found_canonical[:-1]):
            current_idx = CANONICAL_SECTIONS.index(section)
            next_idx = CANONICAL_SECTIONS.index(found_canonical[i + 1])
            if current_idx > next_idx:
                return [
                    ValidationIssue(
                        skill=skill_name,
                        check=self.name,
                        severity=Severity.WARNING,
                        message=(
                            f"Section order: '{section}' should come after "
                            f"'{found_canonical[i + 1]}'"
                        ),
                        file=str(result.skill_md),
                    )
                ]

        return []


class LineCountChecker(BaseChecker):
    """Validates SKILL.md has 80-100 non-blank lines (excluding frontmatter)."""

    name = "line-count"
    category = "yaml"

    def check(self, skill_path: Path, skill_name: str) -> list[ValidationIssue]:
        """Check that the SKILL.md body length is within the allowed range.

        Args:
            skill_path: Path to the skill directory.
            skill_name: Name of the skill directory.

        Returns:
            Issues found by this check; empty when the skill passes.
        """
        result = self._extract_frontmatter(skill_path)
        if result is None:
            return []

        # Count non-blank lines
        non_blank_lines = [line for line in result.body.split("\n") if line.strip()]
        count = len(non_blank_lines)

        if count < MIN_NON_BLANK_LINES:
            return [
                ValidationIssue(
                    skill=skill_name,
                    check=self.name,
                    severity=Severity.WARNING,
                    message=f"SKILL.md has {count} non-blank lines (minimum {MIN_NON_BLANK_LINES})",
                    file=str(result.skill_md),
                )
            ]
        if count > MAX_NON_BLANK_LINES:
            return [
                ValidationIssue(
                    skill=skill_name,
                    check=self.name,
                    severity=Severity.WARNING,
                    message=f"SKILL.md has {count} non-blank lines (maximum {MAX_NON_BLANK_LINES})",
                    file=str(result.skill_md),
                )
            ]

        return []


# =============================================================================
# Workflow Checkers
# =============================================================================


@dataclass(frozen=True)
class _EntrySpec:
    """Schema for the entries of a definition's ``inputs`` or ``outputs`` list.

    Attributes:
        label: Label used in messages, e.g. ``Input``.
        required_fields: Keys every entry must define.
        valid_types: Accepted values for an entry's ``type`` key.
    """

    label: str
    required_fields: tuple[str, ...]
    valid_types: frozenset[str]


_INPUT_SPEC = _EntrySpec(
    label="Input",
    required_fields=("name", "type", "required", "description"),
    valid_types=frozenset(VALID_INPUT_TYPES),
)
_OUTPUT_SPEC = _EntrySpec(
    label="Output",
    required_fields=("name", "type"),
    valid_types=frozenset(VALID_OUTPUT_TYPES),
)


class WorkflowDefinitionChecker:
    """Validates per-command YAML definition files against the schema."""

    name = "workflow-definition"

    def check(self, base_path: Path) -> list[ValidationIssue]:
        """Validate every per-command YAML definition under commands/.

        Args:
            base_path: Repository root containing the commands directory.

        Returns:
            Issues found by this check.
        """
        issues = []
        commands_dir = base_path / COMMANDS_DIR_WORKFLOW

        if not commands_dir.exists():
            issues.append(
                ValidationIssue(
                    skill="__workflow__",
                    check=self.name,
                    severity=Severity.ERROR,
                    message=f"Commands directory not found: {commands_dir}",
                )
            )
            return issues

        yaml_files = sorted(
            [f for f in commands_dir.rglob("*.yaml") if f.name != "workflow-manifest.yaml"]
        )

        if not yaml_files:
            issues.append(
                ValidationIssue(
                    skill="__workflow__",
                    check=self.name,
                    severity=Severity.WARNING,
                    message="No workflow definition YAML files found",
                )
            )
            return issues

        for yaml_file in yaml_files:
            rel_path = str(yaml_file.relative_to(base_path))
            issues.extend(self._validate_definition(yaml_file, rel_path, base_path))

        return issues

    def _issue(self, rel_path: str, severity: Severity, message: str) -> ValidationIssue:
        """Build an issue attributed to a definition file.

        Args:
            rel_path: Definition path relative to the base path.
            severity: Severity of the issue.
            message: Human-readable description of the problem.

        Returns:
            The issue, with the definition path as both its scope and its file.
        """
        return ValidationIssue(
            skill=rel_path,
            check=self.name,
            severity=severity,
            message=message,
            file=rel_path,
        )

    def _validate_definition(
        self, yaml_file: Path, rel_path: str, base_path: Path
    ) -> list[ValidationIssue]:
        """Validate one per-command YAML definition file.

        Args:
            yaml_file: Definition file to validate.
            rel_path: Definition path relative to ``base_path``, used for reporting.
            base_path: Repository root that paths in the definition are relative to.

        Returns:
            Issues found in the definition.
        """
        data, error = _attempt(_load_yaml_file, yaml_file)
        if error is not None:
            return [self._issue(rel_path, Severity.ERROR, f"YAML parse error: {error}")]
        if data is None:
            return [self._issue(rel_path, Severity.ERROR, "YAML file is empty")]
        if not isinstance(data, dict):
            return [
                self._issue(
                    rel_path,
                    Severity.ERROR,
                    f"Definition must be a YAML mapping, got {type(data).__name__}",
                )
            ]

        return [
            *self._check_required_fields(data, rel_path),
            *self._check_phase(data, rel_path),
            *self._check_status_and_paths(data, rel_path, base_path),
            *self._check_requires(data, rel_path),
            *self._check_entries(data.get("inputs", []), _INPUT_SPEC, rel_path),
            *self._check_entries(data.get("outputs", []), _OUTPUT_SPEC, rel_path),
        ]

    def _check_required_fields(self, data: dict[str, Any], rel_path: str) -> list[ValidationIssue]:
        """Check that the required top-level fields are present.

        Args:
            data: Parsed definition.
            rel_path: Definition path used for reporting.

        Returns:
            One error per missing field.
        """
        command = data.get("command", "")
        is_utility = ":" not in command

        # Check required fields (phase is optional for utility commands)
        issues = [
            self._issue(rel_path, Severity.ERROR, f"Missing required field: {req_field}")
            for req_field in REQUIRED_DEFINITION_FIELDS
            if req_field not in data
        ]

        if not is_utility and "phase" not in data:
            issues.append(
                self._issue(
                    rel_path,
                    Severity.ERROR,
                    "Missing required field: phase (required for phased commands)",
                )
            )
        return issues

    def _check_phase(self, data: dict[str, Any], rel_path: str) -> list[ValidationIssue]:
        """Check the phase value and that the command prefix matches it.

        Args:
            data: Parsed definition.
            rel_path: Definition path used for reporting.

        Returns:
            Warnings for a non-standard phase or a mismatching command prefix.
        """
        issues = []
        command = data.get("command", "")

        # Validate phase value
        phase = data.get("phase", "")
        if phase and phase not in VALID_PHASES:
            issues.append(
                self._issue(
                    rel_path,
                    Severity.WARNING,
                    f"Non-standard phase: '{phase}'. Expected: {', '.join(sorted(VALID_PHASES))}",
                )
            )

        # Validate command prefix matches phase
        if command and phase and ":" in command:
            cmd_phase = command.split(":")[0]
            # Allow plural forms (e.g., "retrospectives" phase, "retrospectives:" prefix)
            if cmd_phase != phase and cmd_phase.rstrip("s") != phase.rstrip("s"):
                issues.append(
                    self._issue(
                        rel_path,
                        Severity.WARNING,
                        f"Command prefix '{cmd_phase}' doesn't match phase '{phase}'",
                    )
                )
        return issues

    def _check_status_and_paths(
        self, data: dict[str, Any], rel_path: str, base_path: Path
    ) -> list[ValidationIssue]:
        """Check the status value and that referenced files exist.

        Args:
            data: Parsed definition.
            rel_path: Definition path used for reporting.
            base_path: Repository root that paths in the definition are relative to.

        Returns:
            Issues for an unknown status or missing command/description files.
        """
        issues = []

        # Validate status
        status = data.get("status", "existing")
        if status not in VALID_STATUS:
            issues.append(
                self._issue(
                    rel_path,
                    Severity.WARNING,
                    f"Unknown status: '{status}'. Expected: {', '.join(sorted(VALID_STATUS))}",
                )
            )

        # Validate path resolves (when status is existing)
        cmd_path = data.get("path", "")
        if cmd_path and status == "existing" and not (base_path / cmd_path).exists():
            issues.append(
                self._issue(rel_path, Severity.ERROR, f"Command file not found: {cmd_path}")
            )

        # Validate description path resolves
        desc_path = data.get("description", "")
        if desc_path and not (base_path / desc_path).exists():
            issues.append(
                self._issue(rel_path, Severity.ERROR, f"Description file not found: {desc_path}")
            )
        return issues

    def _check_requires(self, data: dict[str, Any], rel_path: str) -> list[ValidationIssue]:
        """Check that every ``requires`` value is known.

        Args:
            data: Parsed definition.
            rel_path: Definition path used for reporting.

        Returns:
            One warning per unknown ``requires`` value.
        """
        requires = data.get("requires", [])
        if not isinstance(requires, list):
            return []
        return [
            self._issue(
                rel_path,
                Severity.WARNING,
                f"Unknown requires value: '{req}'. Expected: {', '.join(sorted(VALID_REQUIRES))}",
            )
            for req in requires
            if req not in VALID_REQUIRES
        ]

    def _check_entries(
        self, entries: object, spec: _EntrySpec, rel_path: str
    ) -> list[ValidationIssue]:
        """Check the structure of an ``inputs`` or ``outputs`` list.

        Args:
            entries: Raw value of the list; anything that is not a list is ignored.
            spec: Schema describing the entries.
            rel_path: Definition path used for reporting.

        Returns:
            Errors for missing fields and warnings for unknown types.
        """
        if not isinstance(entries, list):
            return []

        issues = []
        for i, entry in enumerate(entries):
            if not isinstance(entry, dict):
                continue
            issues.extend(
                self._issue(
                    rel_path,
                    Severity.ERROR,
                    f"{spec.label} [{i}] missing field: {req_field}",
                )
                for req_field in spec.required_fields
                if req_field not in entry
            )
            entry_type = entry.get("type", "")
            if entry_type and entry_type not in spec.valid_types:
                issues.append(
                    self._issue(
                        rel_path,
                        Severity.WARNING,
                        f"{spec.label} [{i}] unknown type: '{entry_type}'",
                    )
                )
        return issues


@dataclass
class _ManifestContext:
    """Shared state for validating one workflow manifest.

    Attributes:
        base_path: Repository root that paths in the manifest are relative to.
        manifest_path: Path of the manifest being validated.
        phase_names: Names of every phase defined in the manifest.
        all_commands: Command names seen so far, used to detect duplicates.
    """

    base_path: Path
    manifest_path: Path
    phase_names: set[str] = field(default_factory=set)
    all_commands: set[str] = field(default_factory=set)


def _build_phase_graph(phases: dict[str, Any]) -> dict[str, list[str]]:
    """Build the phase dependency adjacency list.

    Args:
        phases: The manifest's ``phases`` mapping.

    Returns:
        Mapping of each well-formed phase to the phases it depends on.
    """
    graph = {}
    for phase_name, phase_data in phases.items():
        if not isinstance(phase_data, dict):
            continue
        deps = []
        for dep in phase_data.get("depends_on", []):
            if isinstance(dep, dict):
                dep_phase = dep.get("phase", "")
                if dep_phase:
                    deps.append(dep_phase)
        graph[phase_name] = deps
    return graph


class ManifestDagChecker:
    """Validates workflow-manifest.yaml structure and DAG integrity."""

    name = "manifest-dag"

    def check(self, base_path: Path) -> list[ValidationIssue]:
        """Validate the workflow manifest structure and phase dependency graph.

        Args:
            base_path: Repository root containing the commands directory.

        Returns:
            Issues found in the manifest.
        """
        manifest_path = base_path / MANIFEST_FILE

        if not manifest_path.exists():
            return [
                ValidationIssue(
                    skill="__manifest__",
                    check=self.name,
                    severity=Severity.ERROR,
                    message=f"Manifest file not found: {MANIFEST_FILE}",
                )
            ]

        ctx = _ManifestContext(base_path=base_path, manifest_path=manifest_path)

        data, error = _attempt(_load_yaml_file, manifest_path)
        if error is not None:
            return [self._issue(ctx, Severity.ERROR, f"YAML parse error: {error}")]
        if data is None:
            return [self._issue(ctx, Severity.ERROR, "Manifest is empty")]
        if not isinstance(data, dict):
            return [
                self._issue(
                    ctx,
                    Severity.ERROR,
                    f"Manifest must be a YAML mapping, got {type(data).__name__}",
                )
            ]

        phases = data.get("phases", {})
        if not phases:
            return [self._issue(ctx, Severity.ERROR, "No phases defined in manifest")]

        ctx.phase_names = set(phases.keys())

        issues = []
        for phase_name, phase_data in phases.items():
            issues.extend(self._check_phase(phase_name, phase_data, ctx))

        # Check utilities
        utilities = data.get("utilities", [])
        issues.extend(self._check_command_entries(utilities, "Utility", ctx))

        # DAG cycle detection
        issues.extend(self._detect_cycles(phases, manifest_path))

        # Cross-check: manifest commands match their definition files
        issues.extend(self._check_definition_consistency(phases, utilities, ctx))

        return issues

    def _issue(self, ctx: _ManifestContext, severity: Severity, message: str) -> ValidationIssue:
        """Build an issue attributed to the manifest file.

        Args:
            ctx: Manifest validation context.
            severity: Severity of the issue.
            message: Human-readable description of the problem.

        Returns:
            The issue, scoped to the manifest.
        """
        return ValidationIssue(
            skill="__manifest__",
            check=self.name,
            severity=severity,
            message=message,
            file=str(ctx.manifest_path),
        )

    def _check_phase(
        self, phase_name: str, phase_data: object, ctx: _ManifestContext
    ) -> list[ValidationIssue]:
        """Validate a single phase entry of the manifest.

        Args:
            phase_name: Name of the phase.
            phase_data: Raw value of the phase entry.
            ctx: Manifest validation context.

        Returns:
            Issues found in the phase's description, dependencies and commands.
        """
        if not isinstance(phase_data, dict):
            return [self._issue(ctx, Severity.ERROR, f"Phase '{phase_name}' must be a mapping")]

        issues = []

        # Check description path
        desc = phase_data.get("description", "")
        if desc and not (ctx.base_path / desc).exists():
            issues.append(
                self._issue(
                    ctx, Severity.ERROR, f"Phase '{phase_name}' description not found: {desc}"
                )
            )

        # Check dependency references
        issues.extend(self._check_dependencies(phase_name, phase_data.get("depends_on", []), ctx))

        # Check commands
        issues.extend(self._check_command_entries(phase_data.get("commands", []), "Command", ctx))

        return issues

    def _check_dependencies(
        self, phase_name: str, depends_on: object, ctx: _ManifestContext
    ) -> list[ValidationIssue]:
        """Validate the ``depends_on`` entries of a phase.

        Args:
            phase_name: Name of the phase that declares the dependencies.
            depends_on: Raw ``depends_on`` value; anything that is not a list is ignored.
            ctx: Manifest validation context.

        Returns:
            Errors for undefined phases and warnings for non-standard strengths.
        """
        if not isinstance(depends_on, list):
            return []

        issues = []
        for dep in depends_on:
            if not isinstance(dep, dict):
                continue
            dep_phase = dep.get("phase", "")
            if dep_phase and dep_phase not in ctx.phase_names:
                issues.append(
                    self._issue(
                        ctx,
                        Severity.ERROR,
                        f"Phase '{phase_name}' depends on undefined phase: '{dep_phase}'",
                    )
                )
            strength = dep.get("strength", "")
            if strength and strength not in VALID_DEPENDENCY_STRENGTHS:
                issues.append(
                    self._issue(
                        ctx,
                        Severity.WARNING,
                        f"Phase '{phase_name}' dependency strength '{strength}' not standard",
                    )
                )
        return issues

    def _check_command_entries(
        self, entries: object, label: str, ctx: _ManifestContext
    ) -> list[ValidationIssue]:
        """Validate a list of command entries (phase commands or utilities).

        Records every command name in ``ctx.all_commands``.

        Args:
            entries: Raw list value; anything that is not a list is ignored.
            label: Label used in messages, ``Command`` or ``Utility``.
            ctx: Manifest validation context.

        Returns:
            Errors for duplicate command names and missing definition files.
        """
        if not isinstance(entries, list):
            return []

        issues = []
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            cmd_name = entry.get("command", "")
            if cmd_name:
                if cmd_name in ctx.all_commands:
                    issues.append(
                        self._issue(ctx, Severity.ERROR, f"Duplicate command: '{cmd_name}'")
                    )
                ctx.all_commands.add(cmd_name)

            definition = entry.get("definition", "")
            if definition and not (ctx.base_path / definition).exists():
                issues.append(
                    self._issue(
                        ctx,
                        Severity.ERROR,
                        f"{label} '{cmd_name}' definition not found: {definition}",
                    )
                )
        return issues

    def _detect_cycles(self, phases: dict[str, Any], manifest_path: Path) -> list[ValidationIssue]:
        """Detect cycles in the phase dependency graph using DFS.

        Args:
            phases: The manifest's ``phases`` mapping.
            manifest_path: Path of the manifest, used for reporting.

        Returns:
            One error per cycle discovered.
        """
        issues = []

        graph = _build_phase_graph(phases)

        color = dict.fromkeys(graph, DFSColor.WHITE)
        path: list[str] = []

        def dfs(node: str) -> None:
            color[node] = DFSColor.GRAY
            path.append(node)
            for neighbor in graph.get(node, []):
                if neighbor not in color:
                    continue  # Reference to undefined phase (caught elsewhere)
                if color[neighbor] == DFSColor.GRAY:
                    cycle_start = path.index(neighbor)
                    cycle = [*path[cycle_start:], neighbor]
                    issues.append(
                        ValidationIssue(
                            skill="__manifest__",
                            check=self.name,
                            severity=Severity.ERROR,
                            message=f"DAG cycle detected: {' -> '.join(cycle)}",
                            file=str(manifest_path),
                        )
                    )
                    path.pop()
                    return
                if color[neighbor] == DFSColor.WHITE:
                    dfs(neighbor)
            path.pop()
            color[node] = DFSColor.BLACK

        for node in graph:
            if color[node] == DFSColor.WHITE:
                dfs(node)

        return issues

    def _check_definition_consistency(
        self, phases: dict[str, Any], utilities: object, ctx: _ManifestContext
    ) -> list[ValidationIssue]:
        """Verify manifest command names match the command field in their YAML definitions.

        Args:
            phases: The manifest's ``phases`` mapping.
            utilities: Raw ``utilities`` value; anything that is not a list is ignored.
            ctx: Manifest validation context.

        Returns:
            One error per manifest command whose definition names another command.
        """
        issues = []

        for phase_data in phases.values():
            if not isinstance(phase_data, dict):
                continue
            for cmd in phase_data.get("commands", []):
                if isinstance(cmd, dict):
                    issues.extend(self._check_command_matches(cmd, ctx))

        if isinstance(utilities, list):
            for util in utilities:
                if isinstance(util, dict):
                    issues.extend(self._check_command_matches(util, ctx))

        return issues

    def _check_command_matches(
        self, entry: dict[str, Any], ctx: _ManifestContext
    ) -> list[ValidationIssue]:
        """Compare one manifest entry's command name with its definition file.

        Args:
            entry: Command or utility entry from the manifest.
            ctx: Manifest validation context.

        Returns:
            A single-item list on mismatch; empty when the names match, the entry names
            no definition, the definition file is missing (already reported) or it
            cannot be parsed (reported elsewhere).
        """
        cmd_name = entry.get("command", "")
        definition_path = entry.get("definition", "")
        if not definition_path:
            return []  # No definition to compare; such entries are not reported
        if not (ctx.base_path / definition_path).exists():
            return []  # Missing file already reported
        # Parse errors reported elsewhere
        issue, _ = _attempt(self._command_mismatch, cmd_name, definition_path, ctx)
        return [] if issue is None else [issue]

    def _command_mismatch(
        self, cmd_name: str, definition_path: str, ctx: _ManifestContext
    ) -> ValidationIssue | None:
        """Load a definition file and report a command name mismatch.

        Args:
            cmd_name: Command name given in the manifest.
            definition_path: Definition path relative to the base path.
            ctx: Manifest validation context.

        Returns:
            An error when the definition names a different command, otherwise None.
        """
        data = _load_yaml_file(ctx.base_path / definition_path)
        if isinstance(data, dict) and data and data.get("command", "") != cmd_name:
            return self._issue(
                ctx,
                Severity.ERROR,
                f"Manifest command '{cmd_name}' doesn't match "
                f"definition command '{data.get('command', '')}' in {definition_path}",
            )
        return None


class CommandFrontmatterChecker:
    """Strict-parses YAML frontmatter on every .md file under commands/.

    The lenient simple_yaml_parse fallback would mask real bugs (e.g. unquoted
    inner double quotes, leading '[', unquoted ': ') that strict parsers in
    downstream tools (oh-my-pi, GitHub renderer) reject. Always uses PyYAML
    here regardless of HAS_PYYAML; emits one warning if PyYAML is missing.
    """

    name = "command-frontmatter"

    def check(self, base_path: Path) -> list[ValidationIssue]:
        """Strict-parse the YAML frontmatter of every command Markdown file.

        Args:
            base_path: Repository root containing the commands directory.

        Returns:
            Issues found by this check.
        """
        issues: list[ValidationIssue] = []
        commands_dir = base_path / COMMANDS_DIR_WORKFLOW

        if not commands_dir.exists():
            return issues

        if not HAS_PYYAML:
            issues.append(
                ValidationIssue(
                    skill="__command-frontmatter__",
                    check=self.name,
                    severity=Severity.WARNING,
                    message=(
                        "PyYAML not installed; skipping strict frontmatter parse of command files"
                    ),
                )
            )
            return issues

        for md_file in sorted(commands_dir.rglob("*.md")):
            if "references" in md_file.parts:
                continue

            rel_path = str(md_file.relative_to(base_path))
            try:
                content = md_file.read_text()
            except OSError as e:
                issues.append(
                    ValidationIssue(
                        skill=rel_path,
                        check=self.name,
                        severity=Severity.ERROR,
                        message=f"Could not read file: {e}",
                        file=rel_path,
                    )
                )
                continue

            if not content.startswith("---"):
                continue  # No frontmatter; slash commands without it are valid

            parts = content.split("---", 2)
            if len(parts) < FRONTMATTER_PARTS:
                issues.append(
                    ValidationIssue(
                        skill=rel_path,
                        check=self.name,
                        severity=Severity.ERROR,
                        message="Frontmatter opened with --- but never closed",
                        file=rel_path,
                    )
                )
                continue

            try:
                yaml.safe_load(parts[1])
            except yaml.YAMLError as e:
                first_line = str(e).split("\n")[0]
                issues.append(
                    ValidationIssue(
                        skill=rel_path,
                        check=self.name,
                        severity=Severity.ERROR,
                        message=f"YAML frontmatter parse error: {first_line}",
                        file=rel_path,
                    )
                )

        return issues


def _collect_referenced_path(yaml_file: Path, referenced_paths: set[str]) -> None:
    """Record the ``path`` named by a per-command YAML definition, if any.

    Args:
        yaml_file: Definition file to load.
        referenced_paths: Set that the definition's ``path`` value is added to.
    """
    data = _load_yaml_file(yaml_file)
    if isinstance(data, dict) and "path" in data:
        referenced_paths.add(data["path"])


class WorkflowOrphanChecker:
    """Detects command .md files not referenced by any YAML definition."""

    name = "workflow-orphans"

    def check(self, base_path: Path) -> list[ValidationIssue]:
        """Find command Markdown files that no YAML definition references.

        Args:
            base_path: Repository root containing the commands directory.

        Returns:
            Issues found by this check.
        """
        issues = []
        commands_dir = base_path / COMMANDS_DIR_WORKFLOW

        if not commands_dir.exists():
            return issues

        # Collect path references from all per-command YAML files
        referenced_paths = set()
        for yaml_file in commands_dir.rglob("*.yaml"):
            if yaml_file.name == "workflow-manifest.yaml":
                continue
            # Parse errors reported by WorkflowDefinitionChecker
            _attempt(_collect_referenced_path, yaml_file, referenced_paths)

        # Collect command .md files (exclude references/, skip COMMAND.md pattern)
        for md_file in sorted(commands_dir.rglob("*.md")):
            if "references" in md_file.parts:
                continue
            if md_file.name == "COMMAND.md":
                continue

            md_rel = str(md_file.relative_to(base_path))
            if md_rel not in referenced_paths:
                issues.append(
                    ValidationIssue(
                        skill="__orphans__",
                        check=self.name,
                        severity=Severity.WARNING,
                        message=f"Command file has no YAML definition: {md_rel}",
                        file=md_rel,
                    )
                )

        return issues


# =============================================================================
# Count Consistency Checker
# =============================================================================


class CountConsistencyChecker:
    """Validates count consistency across documentation files."""

    @staticmethod
    def check(skills_dir: Path) -> list[ValidationIssue]:
        """Compare counts quoted in documentation against the actual counts.

        Args:
            skills_dir: Directory containing one sub-directory per skill.

        Returns:
            Issues found by this check.
        """
        issues = []
        base_path = skills_dir.parent

        # Count actual skills
        skill_count = sum(
            1 for d in skills_dir.iterdir() if d.is_dir() and (d / "SKILL.md").exists()
        )

        # Count actual reference files
        ref_count = sum(1 for ref in skills_dir.rglob("references/*.md"))

        # Check each file for count mentions
        for file_path in COUNT_FILES:
            full_path = base_path / file_path
            if not full_path.exists():
                continue

            content = full_path.read_text()

            # Check for skill count mentions
            # Matched case-insensitively, so this also covers "N Skills".
            skill_patterns = [
                r"(\d+)\s*(?:specialized\s+)?skills",
            ]

            for pattern in skill_patterns:
                matches = re.findall(pattern, content, re.IGNORECASE)
                for match in matches:
                    found_count = int(match)
                    if found_count != skill_count:
                        issues.append(
                            ValidationIssue(
                                skill="__counts__",
                                check="count-consistency",
                                severity=Severity.WARNING,
                                message=(
                                    f"Skill count mismatch: file says {found_count}, "
                                    f"actual is {skill_count}"
                                ),
                                file=str(full_path),
                            )
                        )
                        break  # Only report once per file

            # Check for reference file count mentions
            ref_patterns = [
                r"(\d+)\s*[Rr]eference\s*[Ff]iles",
            ]

            for pattern in ref_patterns:
                matches = re.findall(pattern, content)
                for match in matches:
                    found_count = int(match)
                    if found_count != ref_count:
                        issues.append(
                            ValidationIssue(
                                skill="__counts__",
                                check="count-consistency",
                                severity=Severity.WARNING,
                                message=(
                                    f"Reference count mismatch: file says {found_count}, "
                                    f"actual is {ref_count}"
                                ),
                                file=str(full_path),
                            )
                        )
                        break

        return issues


# =============================================================================
# Cross-Reference Checker
# =============================================================================


class CrossRefChecker:
    """Validates bidirectional related-skills references and detects orphan skills."""

    name = "crossrefs"

    def check(self, skills_dir: Path) -> list[ValidationIssue]:
        """Validate related-skills references across all skills.

        Args:
            skills_dir: Directory containing one sub-directory per skill.

        Returns:
            Issues found by this check.
        """
        issues = []
        graph = self._build_graph(skills_dir)
        issues.extend(self._check_bidirectional(graph))
        issues.extend(self._check_orphans(graph))
        return issues

    @staticmethod
    def _build_graph(skills_dir: Path) -> dict[str, set[str]]:
        """Parse all skills' metadata.related-skills into a graph.

        Args:
            skills_dir: Directory containing one sub-directory per skill.

        Returns:
            Mapping of each skill name to the set of skills it references.
        """
        graph: dict[str, set[str]] = {}

        for skill_path in sorted(skills_dir.iterdir()):
            if not skill_path.is_dir() or skill_path.name.startswith("."):
                continue

            result = BaseChecker._extract_frontmatter(skill_path)
            if result is None:
                if (skill_path / "SKILL.md").exists():
                    graph[skill_path.name] = set()
                continue

            metadata = result.frontmatter.get("metadata", {})
            if not isinstance(metadata, dict):
                graph[skill_path.name] = set()
                continue

            related = metadata.get("related-skills", "")
            if isinstance(related, str) and related.strip():
                refs = {r.strip() for r in related.split(",") if r.strip()}
            else:
                refs = set()

            graph[skill_path.name] = refs

        return graph

    def _check_bidirectional(self, graph: dict[str, set[str]]) -> list[ValidationIssue]:
        """Warn when A references B but B does not reference A.

        Args:
            graph: Mapping of each skill name to the set of skills it references.

        Returns:
            One warning per one-directional pair.
        """
        issues = []
        reported: set[tuple[str, str]] = set()

        for skill, refs in sorted(graph.items()):
            for ref in sorted(refs):
                if ref not in graph:
                    continue  # Non-existent skill; MetadataFieldsChecker handles this
                pair = (min(skill, ref), max(skill, ref))
                if pair in reported:
                    continue
                if skill not in graph[ref]:
                    reported.add(pair)
                    issues.append(
                        ValidationIssue(
                            skill="__crossrefs__",
                            check=self.name,
                            severity=Severity.WARNING,
                            message=(
                                f"'{skill}' references '{ref}' "
                                f"but '{ref}' does not reference '{skill}'"
                            ),
                        )
                    )

        return issues

    def _check_orphans(self, graph: dict[str, set[str]]) -> list[ValidationIssue]:
        """Warn about skills with no incoming or outgoing references.

        Args:
            graph: Mapping of each skill name to the set of skills it references.

        Returns:
            One warning per orphan skill.
        """
        issues = []

        # Collect all skills that are referenced by at least one other skill
        referenced: set[str] = set()
        for refs in graph.values():
            referenced.update(refs)

        for skill, refs in sorted(graph.items()):
            if not refs and skill not in referenced:
                issues.append(
                    ValidationIssue(
                        skill="__crossrefs__",
                        check=self.name,
                        severity=Severity.WARNING,
                        message=(
                            f"Orphan skill: '{skill}' has no related-skills "
                            "and is not referenced by any other skill"
                        ),
                    )
                )

        return issues


# =============================================================================
# Workflow Validator
# =============================================================================


class WorkflowValidator:
    """Orchestrates workflow definition and manifest validation."""

    def __init__(self, base_path: Path) -> None:
        """Initialise the validator.

        Args:
            base_path: Repository root containing the commands directory.
        """
        self.base_path = base_path
        self.checkers = [
            WorkflowDefinitionChecker(),
            ManifestDagChecker(),
            CommandFrontmatterChecker(),
            WorkflowOrphanChecker(),
        ]

    def validate(self) -> list[ValidationIssue]:
        """Run every workflow checker.

        Returns:
            All workflow issues, in checker order.
        """
        issues = []
        for checker in self.checkers:
            issues.extend(checker.check(self.base_path))
        return issues


# =============================================================================
# Formatters
# =============================================================================


class TableFormatter:
    """Human-readable table output."""

    @staticmethod
    def format(report: ValidationReport) -> str:
        """Render the report as a human-readable table.

        Args:
            report: Report to render.

        Returns:
            The rendered report text.
        """
        lines: list[str] = []

        # Header
        lines.append("=" * TABLE_WIDTH)
        lines.append("SKILL VALIDATION REPORT")
        lines.append("=" * TABLE_WIDTH)
        lines.append("")

        # Skill issues
        skills_with_issues = [r for r in report.results if r.issues]
        if skills_with_issues:
            lines.append("SKILL ISSUES:")
            lines.append("-" * TABLE_WIDTH)
            for result in skills_with_issues:
                lines.append(f"\n  {result.skill}:")
                for issue in result.issues:
                    icon = "ERROR" if issue.severity == Severity.ERROR else "WARN "
                    file_info = f" ({issue.file})" if issue.file else ""
                    lines.append(f"    [{icon}] {issue.check}: {issue.message}{file_info}")

        # Workflow issues
        if report.workflow_issues:
            lines.append("")
            lines.append("WORKFLOW ISSUES:")
            lines.append("-" * TABLE_WIDTH)
            for issue in report.workflow_issues:
                icon = "ERROR" if issue.severity == Severity.ERROR else "WARN "
                file_info = f" ({issue.file})" if issue.file else ""
                scope = f"[{issue.skill}] " if issue.skill else ""
                lines.append(f"  [{icon}] {scope}{issue.check}: {issue.message}{file_info}")

        # Cross-reference issues
        if report.crossref_issues:
            lines.append("")
            lines.append("CROSS-REFERENCE ISSUES:")
            lines.append("-" * TABLE_WIDTH)
            for issue in report.crossref_issues:
                icon = "ERROR" if issue.severity == Severity.ERROR else "WARN "
                lines.append(f"  [{icon}] {issue.message}")

        # Count issues
        if report.count_issues:
            lines.append("")
            lines.append("COUNT CONSISTENCY ISSUES:")
            lines.append("-" * TABLE_WIDTH)
            for issue in report.count_issues:
                icon = "ERROR" if issue.severity == Severity.ERROR else "WARN "
                file_info = f" ({issue.file})" if issue.file else ""
                lines.append(f"  [{icon}] {issue.message}{file_info}")

        # Summary
        lines.append("")
        lines.append("=" * TABLE_WIDTH)
        lines.append("SUMMARY")
        lines.append("=" * TABLE_WIDTH)
        lines.append(f"  Skills validated: {len(report.results)}")
        lines.append(f"  Total errors:     {report.total_errors}")
        lines.append(f"  Total warnings:   {report.total_warnings}")
        lines.append("")

        if report.has_errors:
            lines.append("  STATUS: FAILED (errors found)")
        elif report.total_warnings > 0:
            lines.append("  STATUS: PASSED (with warnings)")
        else:
            lines.append("  STATUS: PASSED")

        lines.append("")
        return "\n".join(lines)


class JsonFormatter:
    """Machine-readable JSON output."""

    @staticmethod
    def format(report: ValidationReport) -> str:
        """Render the report as indented JSON.

        Args:
            report: Report to render.

        Returns:
            The JSON document.
        """
        return json.dumps(report.to_dict(), indent=2)


# =============================================================================
# Skill Validator
# =============================================================================


class SkillValidator:
    """Main validator that orchestrates skill checks."""

    def __init__(
        self,
        skills_dir: str = SKILLS_DIR,
        check_category: str | None = None,
        skill_filter: str | None = None,
    ) -> None:
        """Initialise the validator and select the checkers to run.

        Args:
            skills_dir: Directory containing one sub-directory per skill.
            check_category: If given, run only checkers in this category.
            skill_filter: If given, validate only the skill with this name.
        """
        self.skills_dir = Path(skills_dir)
        self.check_category = check_category
        self.skill_filter = skill_filter

        # Register all checkers
        all_checkers = [
            YamlChecker(),
            RequiredFieldsChecker(),
            MetadataFieldsChecker(),
            NameFormatChecker(),
            DescriptionLengthChecker(),
            DescriptionFormatChecker(),
            ScopeEnumChecker(),
            OutputFormatEnumChecker(),
            CoreWorkflowStepCountChecker(),
            WhenToUseFormatChecker(),
            SectionOrderChecker(),
            LineCountChecker(),
            ReferencesDirectoryChecker(),
            ReferenceFileCountChecker(),
            NonStandardHeadersChecker(),
        ]

        # Filter by category if specified
        if check_category:
            self.checkers = [c for c in all_checkers if c.category == check_category]
        else:
            self.checkers = all_checkers

        self.count_checker = CountConsistencyChecker()

    def validate(self) -> ValidationReport:
        """Run all validations and return report.

        Exits the process with status 1 when the skills directory or the requested
        skill does not exist.

        Returns:
            The report with per-skill results and, when applicable, count issues.
        """
        report = ValidationReport()

        # Find all skill directories
        if not self.skills_dir.exists():
            print(f"Error: Skills directory not found: {self.skills_dir}")
            sys.exit(1)

        skill_dirs = sorted(
            [d for d in self.skills_dir.iterdir() if d.is_dir() and not d.name.startswith(".")]
        )

        # Filter to specific skill if requested
        if self.skill_filter:
            skill_dirs = [d for d in skill_dirs if d.name == self.skill_filter]
            if not skill_dirs:
                print(f"Error: Skill not found: {self.skill_filter}")
                sys.exit(1)

        # Run checks on each skill
        for skill_dir in skill_dirs:
            result = ValidationResult(skill=skill_dir.name)
            for checker in self.checkers:
                issues = checker.check(skill_dir, skill_dir.name)
                result.issues.extend(issues)
            report.results.append(result)

        # Run count consistency check (unless filtering to single skill or category)
        if not self.skill_filter and not self.check_category:
            report.count_issues = self.count_checker.check(self.skills_dir)

        return report


# =============================================================================
# CLI
# =============================================================================


def main() -> None:
    """Parse command-line arguments, run the validations and exit.

    Exits with status 1 when errors were found, otherwise 0.
    """
    parser = argparse.ArgumentParser(
        description="Validate skill structure and consistency for Claude Skills repository.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python tools/validate_skills.py              # Run all checks
  python tools/validate_skills.py --check yaml # YAML-related checks only
  python tools/validate_skills.py --check references  # Reference checks only
  python tools/validate_skills.py --check workflows   # Workflow definition checks only
  python tools/validate_skills.py --skill react-expert  # Single skill
  python tools/validate_skills.py --format json  # JSON for CI

Check categories:
  yaml        - YAML frontmatter validation (parsing, required fields, format)
  references  - Reference file validation (directory, count, headers)
  workflows   - Workflow YAML definitions, manifest DAG, orphan detection
  crossrefs   - Bidirectional related-skills validation, orphan detection
""",
    )

    parser.add_argument(
        "--check",
        choices=["yaml", "references", "workflows", "crossrefs"],
        help="Run only checks in the specified category",
    )

    parser.add_argument(
        "--skill",
        help="Validate only the specified skill",
    )

    parser.add_argument(
        "--format",
        choices=["table", "json"],
        default="table",
        help="Output format (default: table)",
    )

    parser.add_argument(
        "--skills-dir",
        default=SKILLS_DIR,
        help=f"Path to skills directory (default: {SKILLS_DIR})",
    )

    args = parser.parse_args()

    report = ValidationReport()

    # Run skill validation (unless --check workflows or --check crossrefs)
    if args.check not in {"workflows", "crossrefs"}:
        validator = SkillValidator(
            skills_dir=args.skills_dir,
            check_category=args.check,
            skill_filter=args.skill,
        )
        report = validator.validate()

    # Run workflow validation (unless filtering to skill-specific checks)
    if args.check == "workflows" or (args.check is None and not args.skill):
        base_path = Path()
        workflow_validator = WorkflowValidator(base_path)
        report.workflow_issues = workflow_validator.validate()

    # Run cross-reference validation (unless filtering to single skill or non-crossref category)
    if args.check == "crossrefs" or (args.check is None and not args.skill):
        crossref_checker = CrossRefChecker()
        report.crossref_issues = crossref_checker.check(Path(args.skills_dir))

    # Format and output
    formatter = JsonFormatter() if args.format == "json" else TableFormatter()

    print(formatter.format(report))

    # Exit with appropriate code
    sys.exit(1 if report.has_errors else 0)


if __name__ == "__main__":
    main()
