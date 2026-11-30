"""Extract literal dependency pins and remote workflow references from manifests."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import PurePosixPath
import re
from typing import Literal, TYPE_CHECKING

from packaging.requirements import InvalidRequirement, Requirement
from packaging.utils import canonicalize_name
from packaging.version import Version
import yaml
from yaml.nodes import MappingNode, ScalarNode, SequenceNode

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from yaml.nodes import Node

Kind = Literal["npm", "pypi", "action", "workflow"]
NPM_NAME = re.compile(r"(?:@[a-zA-Z0-9._-]+/)?[a-zA-Z0-9._-]+")
NPM_VERSION = re.compile(
    r"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)"
    r"(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?"
)
REMOTE_REF = re.compile(r"([a-zA-Z0-9_.-]+(?:/[a-zA-Z0-9_.-]+)+)@([a-zA-Z0-9_./+-]+)")
INDEX_OVERRIDE = re.compile(
    r"\s*(?:-i|-f|--(?:extra-)?index-url|--find-links|--no-index)(?:[\s=]|$)"
)
DEPENDENCY_FIELDS = ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies")
WORKFLOW_DIR = PurePosixPath(".github/workflows")


@dataclass(frozen=True, slots=True)
class Reference:
    """The fields that identify a request to a public source."""

    kind: Kind
    name: str
    version: str

    def __str__(self) -> str:
        """Display the package or action with its exact version or ref."""
        return f"{self.name}@{self.version}"


@dataclass(frozen=True, slots=True)
class Declaration:
    """A reference and its line in the source manifest."""

    reference: Reference
    line: int


def manifest_kind(path: str) -> Kind | None:
    """Return the parser for a supported manifest path."""
    location = PurePosixPath(path)
    if location.name == "package.json":
        return "npm"
    if location.match("requirements*.txt"):
        return "pypi"
    if location.parent == WORKFLOW_DIR and location.suffix in {".yml", ".yaml"}:
        return "workflow"
    return None


def declarations(kind: Kind, content: bytes) -> Iterable[Declaration]:
    """Read exact declarations without evaluating the manifest."""
    text = content.decode("utf-8-sig")
    if kind == "pypi":
        return pypi_declarations(text)
    if kind == "npm":
        json.loads(text)
        return npm_declarations(yaml.compose(text, Loader=yaml.BaseLoader))
    return workflow_declarations(yaml.compose(text, Loader=yaml.BaseLoader))


def mapping(node: Node | None) -> dict[str, Node]:
    """Read a plain mapping and reject duplicate scalar keys."""
    entries: dict[str, Node] = {}
    if isinstance(node, MappingNode):
        for key, value in node.value:
            if isinstance(key, ScalarNode):
                if key.value in entries:
                    msg = "Duplicate manifest mapping key."
                    raise ValueError(msg)
                entries[key.value] = value
    return entries


def npm_declarations(document: Node | None) -> Iterator[Declaration]:
    """Yield literal SemVer strings from package.json dependency maps."""
    fields = mapping(document)
    for section in DEPENDENCY_FIELDS:
        for name, node in mapping(fields.get(section)).items():
            if (
                isinstance(node, ScalarNode)
                and NPM_NAME.fullmatch(name)
                and valid_path_parts(name)
                and NPM_VERSION.fullmatch(node.value)
            ):
                yield Declaration(Reference("npm", name, node.value), node.start_mark.line + 1)


def pypi_declarations(text: str) -> Iterator[Declaration]:
    """Yield exact PEP 508 pins from a requirements text file."""
    for line_number, line in logical_lines(text):
        if INDEX_OVERRIDE.match(line):
            msg = "The requirements file specifies its own package sources."
            raise ValueError(msg)
        value = re.split(r"(?:^|\s)#|\s+--hash(?:=|\s)", line, maxsplit=1)[0].strip()
        try:
            requirement = Requirement(value)
        except InvalidRequirement:
            continue
        specifiers = list(requirement.specifier)
        if len(specifiers) != 1 or specifiers[0].operator != "==" or "*" in specifiers[0].version:
            continue
        name = canonicalize_name(requirement.name)
        version = str(Version(specifiers[0].version))
        yield Declaration(Reference("pypi", name, version), line_number)


def logical_lines(text: str) -> Iterator[tuple[int, str]]:
    """Keep the first line number for continued requirements."""
    parts: list[str] = []
    first_line = 1
    for line_number, line in enumerate(text.splitlines(), 1):
        if not parts:
            first_line = line_number
        if line.endswith("\\"):
            parts.append(line[:-1])
        else:
            yield first_line, "".join(parts) + line
            parts.clear()


def workflow_declarations(document: Node | None) -> Iterator[Declaration]:
    """Yield job-level reusable workflows and step-level actions."""
    for job in mapping(mapping(document).get("jobs")).values():
        fields = mapping(job)
        reference = github_declaration("workflow", fields.get("uses"))
        if reference is not None:
            yield reference
        steps = fields.get("steps")
        if isinstance(steps, SequenceNode):
            for step in steps.value:
                reference = github_declaration("action", mapping(step).get("uses"))
                if reference is not None:
                    yield reference


def github_declaration(kind: Kind, node: Node | None) -> Declaration | None:
    """Accept only literal owner/repo[/path]@ref values."""
    if not isinstance(node, ScalarNode) or (match := REMOTE_REF.fullmatch(node.value)) is None:
        return None
    target, ref = match.groups()
    if not valid_path_parts(target) or not valid_path_parts(ref):
        return None
    if kind == "workflow":
        workflow = PurePosixPath(*target.split("/")[2:])
        if workflow.parent != WORKFLOW_DIR or workflow.suffix not in {".yml", ".yaml"}:
            return None
    return Declaration(Reference(kind, target, ref), node.start_mark.line + 1)


def valid_path_parts(value: str) -> bool:
    """Exclude empty and special components from URL parameters."""
    return all(part not in {"", ".", ".."} for part in value.split("/"))
