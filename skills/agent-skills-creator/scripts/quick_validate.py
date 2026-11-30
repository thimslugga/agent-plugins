#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "markdown-it-py==4.0.0",
#   "skills-ref @ git+https://github.com/agentskills/agentskills.git@83021e2be457a9b6679148719c1f6074f0ad975e#subdirectory=skills-ref",
# ]
# ///
"""Validate an Agent Skills directory using the reference implementation."""

import argparse
import sys
from pathlib import Path, PureWindowsPath
from urllib.parse import unquote, urlsplit


# Host-specific fields described in references/claude-code.md.
CLAUDE_CODE_FIELDS = {
    "agent": "selects the subagent for a fork",
    "argument-hint": "shows an argument hint in autocomplete",
    "arguments": "names positional arguments for substitution",
    "background": "controls whether a fork runs in the background",
    "context": "can run the skill in a forked context",
    "disable-model-invocation": "controls automatic skill invocation",
    "disallowed-tools": "restricts the tools available during the skill",
    "effort": "requests a reasoning effort level",
    "hooks": "registers lifecycle actions",
    "model": "selects the model for the skill",
    "paths": "scopes skill discovery to matching files",
    "user-invocable": "controls whether users can invoke the skill directly",
    "when_to_use": "adds trigger text to the skill description",
}


def check_resource_links(skill_dir, markdown):
    """Check Markdown links and images in the entrypoint against the bundled files."""
    from markdown_it import MarkdownIt

    parser = MarkdownIt("commonmark").enable("table")
    # Let the checker see file: URLs that the renderer would normally suppress.
    parser.validateLink = lambda url: True
    errors = []
    for block in parser.parse(markdown):
        for token in block.children or []:
            if token.type not in {"link_open", "image"}:
                continue
            target = token.attrGet("href" if token.type == "link_open" else "src")
            try:
                url = urlsplit(target)
                path = unquote(url.path)
                windows_drive = PureWindowsPath(unquote(target)).drive
                if url.scheme == "file" or (windows_drive and not target.startswith("//")):
                    reason = "host-specific path"
                elif url.scheme or url.netloc or not path:
                    continue
                elif Path(path).is_absolute() or not (skill_dir / path).resolve().is_relative_to(skill_dir):
                    reason = "outside the skill directory"
                elif not (skill_dir / path).exists():
                    reason = "missing target"
                else:
                    continue
            except (OSError, ValueError, RuntimeError):
                reason = "invalid path"
            errors.append(f"SKILL.md: {target} ({reason})")
    return errors


def validate_skill(skill_path, *, check_links=False):
    """Return the validation outcome and a printable diagnostic."""
    try:
        from skills_ref import validate
    except ModuleNotFoundError as exc:
        if exc.name != "skills_ref":
            raise
        return False, "Run uv run --script scripts/quick_validate.py <skill-directory> from the agent-skills-creator directory, or install skills-ref in this Python environment."

    skill_dir = Path(skill_path).absolute()
    errors = validate(skill_dir)
    unexpected_fields = any(
        error.startswith("Unexpected fields in frontmatter:") for error in errors
    )
    if unexpected_fields or (check_links and not errors):
        from skills_ref import find_skill_md
        from skills_ref.parser import parse_frontmatter

        content = find_skill_md(skill_dir).read_text(encoding="utf-8")
        frontmatter, body = parse_frontmatter(content)
        if unexpected_fields:
            for field in sorted(CLAUDE_CODE_FIELDS.keys() & frontmatter.keys()):
                errors.append(
                    f"Claude Code extension '{field}' {CLAUDE_CODE_FIELDS[field]}. "
                    "Keep it for Claude-specific use."
                )
        else:
            try:
                errors.extend(check_resource_links(skill_dir.resolve(), body))
            except ModuleNotFoundError as exc:
                if exc.name != "markdown_it":
                    raise
                return False, "Use uv run --script or install markdown-it-py for --check-links."
    return not errors, "\n".join(errors) if errors else "Skill is valid!"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("skill_directory", help="Directory containing SKILL.md")
    parser.add_argument("--check-links", action="store_true", help="Check local Markdown link and image targets in SKILL.md")
    args = parser.parse_args()
    valid, message = validate_skill(args.skill_directory, check_links=args.check_links)
    print(message, file=sys.stdout if valid else sys.stderr)
    sys.exit(0 if valid else 1)
