"""YAML frontmatter parsing for SKILL.md files."""

from pathlib import Path

import strictyaml

from skills_ref.errors import ParseError, ValidationError
from skills_ref.models import SkillProperties

# ``content.split("---", 2)`` yields three parts when the frontmatter is closed:
# the text before the opening marker, the frontmatter itself, and the body.
_FRONTMATTER_PARTS = 3


def find_skill_md(skill_dir: Path) -> Path | None:
    """Find the SKILL.md file in a skill directory.

    Prefers SKILL.md (uppercase) but accepts skill.md (lowercase).

    Args:
        skill_dir: Path to the skill directory

    Returns:
        Path to the SKILL.md file, or None if not found
    """
    for name in ("SKILL.md", "skill.md"):
        path = skill_dir / name
        if path.exists():
            return path
    return None


def parse_frontmatter(content: str) -> tuple[dict[str, object], str]:
    """Parse YAML frontmatter from SKILL.md content.

    Args:
        content: Raw content of SKILL.md file

    Returns:
        Tuple of (metadata dict, markdown body)

    Raises:
        ParseError: If frontmatter is missing or invalid
    """
    if not content.startswith("---"):
        msg = "SKILL.md must start with YAML frontmatter (---)"
        raise ParseError(msg)

    parts = content.split("---", 2)
    if len(parts) < _FRONTMATTER_PARTS:
        msg = "SKILL.md frontmatter not properly closed with ---"
        raise ParseError(msg)

    frontmatter_str = parts[1]
    body = parts[2].strip()

    try:
        parsed = strictyaml.load(frontmatter_str)
        raw: object = parsed.data
    except strictyaml.YAMLError as e:
        msg = f"Invalid YAML in frontmatter: {e}"
        raise ParseError(msg) from e

    if not isinstance(raw, dict):
        msg = "SKILL.md frontmatter must be a YAML mapping"
        raise ParseError(msg)

    metadata: dict[str, object] = {str(key): value for key, value in raw.items()}
    nested = metadata.get("metadata")
    if isinstance(nested, dict):
        metadata["metadata"] = {str(k): str(v) for k, v in nested.items()}

    return metadata, body


def _optional_str(metadata: dict[str, object], key: str) -> str | None:
    """Return an optional frontmatter field that must be a string when present.

    Args:
        metadata: Parsed frontmatter mapping.
        key: Field name to look up.

    Returns:
        The field value, or None if the field is absent.

    Raises:
        ValidationError: If the field is present but is not a string.
    """
    value = metadata.get(key)
    if value is None or isinstance(value, str):
        return value
    msg = f"Field '{key}' must be a string"
    raise ValidationError(msg)


def read_properties(skill_dir: Path) -> SkillProperties:
    """Read skill properties from SKILL.md frontmatter.

    This function parses the frontmatter and returns properties.
    It does NOT perform full validation. Use validate() for that.

    Args:
        skill_dir: Path to the skill directory

    Returns:
        SkillProperties with parsed metadata

    Raises:
        ParseError: If SKILL.md is missing or has invalid YAML
        ValidationError: If required fields (name, description) are missing,
            or an optional string field holds a list or mapping
    """
    skill_dir = Path(skill_dir)
    skill_md = find_skill_md(skill_dir)

    if skill_md is None:
        msg = f"SKILL.md not found in {skill_dir}"
        raise ParseError(msg)

    content = skill_md.read_text()
    metadata, _ = parse_frontmatter(content)

    if "name" not in metadata:
        msg = "Missing required field in frontmatter: name"
        raise ValidationError(msg)
    if "description" not in metadata:
        msg = "Missing required field in frontmatter: description"
        raise ValidationError(msg)

    name = metadata["name"]
    description = metadata["description"]

    if not isinstance(name, str) or not name.strip():
        msg = "Field 'name' must be a non-empty string"
        raise ValidationError(msg)
    if not isinstance(description, str) or not description.strip():
        msg = "Field 'description' must be a non-empty string"
        raise ValidationError(msg)

    nested = metadata.get("metadata")
    return SkillProperties(
        name=name.strip(),
        description=description.strip(),
        license=_optional_str(metadata, "license"),
        compatibility=_optional_str(metadata, "compatibility"),
        allowed_tools=_optional_str(metadata, "allowed-tools"),
        metadata={str(k): str(v) for k, v in nested.items()} if isinstance(nested, dict) else {},
    )
