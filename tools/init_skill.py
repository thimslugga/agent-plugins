#!/usr/bin/env python3

"""Scaffold a new skill directory with correct SKILL.md template."""

import argparse
from pathlib import Path
import re
from string import Template
import sys

ROOT = Path(__file__).resolve().parent.parent
PLUGINS_DIR = ROOT / "plugins"
NAME_RE = re.compile(r"^[a-z][a-z0-9-]*$")
MAX_SKILL_NAME_LEN = 64

SKILL_TEMPLATE = Template("""\
---
name: $name
description: >-
  $description
version: "1.0.0"
---

# $title

## When to Use

[FILL: Describe the specific scenarios and contexts where this skill applies.]

## Core Concepts

[FILL: Key concepts, terminology, and mental models.]

## Quick Reference

[FILL: The most commonly needed patterns, commands, or code snippets.]

## Anti-Patterns

[FILL: Common mistakes and what to do instead.]

## References

- `references/` — [FILL: Describe what detailed reference material is available.]

""")


def _find_plugin_dir(plugin_name: str) -> Path | None:
    """Resolve a plugin's directory, printing an error if it is not usable.

    Args:
        plugin_name: Name of the plugin directory under ``plugins/``.

    Returns:
        The resolved plugin directory, or None if the name escapes ``plugins/``
        or no such plugin exists.
    """
    # Validate plugin exists and is under PLUGINS_DIR (no path traversal)
    plugin_dir = (PLUGINS_DIR / plugin_name).resolve()
    if not plugin_dir.is_relative_to(PLUGINS_DIR.resolve()):
        print(f"Error: plugin name must not contain path traversal: '{plugin_name}'")
        return None
    if not plugin_dir.is_dir():
        print(f"Error: plugin '{plugin_name}' not found at {plugin_dir}")
        available = sorted(
            d.name for d in PLUGINS_DIR.iterdir() if d.is_dir() and not d.name.startswith(".")
        )
        if available:
            print(f"Available plugins: {', '.join(available)}")
        return None
    return plugin_dir


def _is_valid_skill_name(skill_name: str) -> bool:
    """Check a skill name against the naming rules, printing the first violation.

    Args:
        skill_name: The proposed skill name.

    Returns:
        True if the name is acceptable, False otherwise.
    """
    # Validate skill name format
    if not NAME_RE.match(skill_name):
        print(f"Error: '{skill_name}' is not a valid skill name")
        print("Must be kebab-case (lowercase letters, digits, hyphens)")
        return False

    if len(skill_name) > MAX_SKILL_NAME_LEN:
        print(f"Error: skill name exceeds 64 characters (current: {len(skill_name)})")
        return False

    if "--" in skill_name:
        print(f"Error: '{skill_name}' contains consecutive hyphens")
        return False

    # Check reserved words
    if re.search(r"\b(anthropic|claude)\b", skill_name, re.IGNORECASE):
        print(f"Error: '{skill_name}' contains reserved word")
        return False

    return True


def _create_skill(skill_dir: Path, plugin_name: str, description: str) -> None:
    """Create the skill directory structure and print the next steps.

    Args:
        skill_dir: Directory to create; its name is the skill name.
        plugin_name: Name of the plugin the skill belongs to, for reporting.
        description: Description written into the SKILL.md frontmatter.
    """
    skill_name = skill_dir.name
    title = skill_name.replace("-", " ").title()
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(
        SKILL_TEMPLATE.safe_substitute(name=skill_name, description=description, title=title),
        encoding="utf-8",
    )
    refs_dir = skill_dir / "references"
    refs_dir.mkdir()
    (refs_dir / ".gitkeep").touch()

    rel_path = skill_dir.relative_to(ROOT)
    print(f"Created skill '{skill_name}' in plugin '{plugin_name}':")
    print(f"  {rel_path}/SKILL.md")
    print(f"  {rel_path}/references/.gitkeep")
    print()
    print("Next steps:")
    print(f"  1. Edit {rel_path}/SKILL.md — fill in the [FILL] sections")
    print(f"  2. Add reference files to {rel_path}/references/")
    print("  3. Run: mise run validate")


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    """Parse the command-line arguments.

    Args:
        argv: Arguments to parse, or None to use ``sys.argv[1:]``.

    Returns:
        Namespace with ``plugin_name``, ``skill_name`` and ``description``.
    """
    parser = argparse.ArgumentParser(
        description="Scaffold a new skill directory with correct SKILL.md template.",
        epilog=(
            "Example: uv run %(prog)s deploy-on-aws my-skill"
            " 'Brief description. Use when the user asks to...'"
        ),
    )
    parser.add_argument(
        "plugin_name",
        metavar="plugin-name",
        help="Name of an existing plugin directory under plugins/",
    )
    parser.add_argument(
        "skill_name",
        metavar="skill-name",
        help="Name of the skill to create (kebab-case, at most 64 characters)",
    )
    parser.add_argument(
        "description",
        help="Skill description; should contain a 'Use when' or 'Use this' trigger phrase",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Scaffold a skill from the command-line arguments.

    Args:
        argv: Arguments to parse, or None to use ``sys.argv[1:]``.

    Returns:
        Process exit code: 0 if the skill was created, 1 on any error.
    """
    args = _parse_args(argv)
    plugin_name: str = args.plugin_name
    skill_name: str = args.skill_name
    description: str = args.description

    plugin_dir = _find_plugin_dir(plugin_name)
    if plugin_dir is None:
        return 1

    if not _is_valid_skill_name(skill_name):
        return 1

    # Check skill doesn't already exist
    skills_dir = plugin_dir / "skills"
    skill_dir = skills_dir / skill_name
    if skill_dir.exists():
        print(f"Error: skill '{skill_name}' already exists at {skill_dir}")
        return 1

    # Warn about trigger phrase
    if "Use when" not in description and "Use this" not in description:
        print("Warning: description should contain 'Use when' or 'Use this' trigger phrase")

    # Create structure
    _create_skill(skill_dir, plugin_name, description)

    return 0


if __name__ == "__main__":
    sys.exit(main())
