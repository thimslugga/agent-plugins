"""Tests for tools/validate_agent_plugins.py."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

import pytest

from validate_agent_plugins import (
    check_manifest,
    check_skills,
    load_json,
    parse_front_matter,
    Report,
    SCHEMA_URL,
)

if TYPE_CHECKING:
    from pathlib import Path

LONG_DESCRIPTION = "Sandbox untrusted commands with bubblewrap. Use when isolating a build."


def front(body: str) -> dict[str, object]:
    """Parse ``body`` as the front matter of a Markdown file."""
    data, err = parse_front_matter(f"---\n{body}---\n\n# Body\n\nkey: not front matter\n")
    assert not err
    assert data is not None
    return data


def write_skill(root: Path, name: str, front_matter: str) -> None:
    skill_dir = root / "skills" / name
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(f"---\n{front_matter}---\n\n# {name}\n", encoding="utf-8")


def skill_report(root: Path) -> Report:
    report = Report()
    check_skills(root, report)
    return report


# --- shapes that already worked -------------------------------------------------


def test_simple_and_quoted_scalars() -> None:
    data = front(
        "name: my-skill\n"
        "# a comment\n"
        'title: "Quoted: with colon"\n'
        "single: 'it''s'\n"
        "url: https://example.com/a\n"
        "enabled: true\n"
    )
    assert data == {
        "name": "my-skill",
        "title": "Quoted: with colon",
        "single": "it's",
        "url": "https://example.com/a",
        "enabled": "true",
    }


def test_double_quoted_escapes_are_decoded() -> None:
    data = front('description: "say \\"hi\\" twice\\n"\n')
    assert data["description"] == 'say "hi" twice\n'


def test_block_sequences_indented_and_unindented() -> None:
    data = front("tags:\n  - one\n  - 'two'\n# comment\nglobs:\n- \"*.md\"\n- b\nname: x\n")
    assert data == {"tags": ["one", "two"], "globs": ["*.md", "b"], "name": "x"}


def test_flow_sequences() -> None:
    data = front('fileMatchPattern: ["**/*.md", "**/*.mmd"]\nempty: []\n')
    assert data == {"fileMatchPattern": ["**/*.md", "**/*.mmd"], "empty": []}


def test_key_without_value_is_empty_list() -> None:
    data = front("description:\nname: x\n")
    assert data == {"description": [], "name": "x"}


def test_missing_and_unterminated_front_matter() -> None:
    assert parse_front_matter("# no front matter\n") == (
        None,
        "missing front matter (file must begin with ---)",
    )
    assert parse_front_matter("---\nname: x\n") == (
        None,
        "front matter is not terminated by a closing ---",
    )


# --- block scalars --------------------------------------------------------------


@pytest.mark.parametrize(
    ("indicator", "expected"),
    [
        (">", "first line second line\n"),
        (">-", "first line second line"),
        (">+", "first line second line\n\n"),
        ("|", "first line\nsecond line\n"),
        ("|-", "first line\nsecond line"),
        ("|+", "first line\nsecond line\n\n"),
        (">2-", "first line second line"),
        (">-  # comment", "first line second line"),
    ],
)
def test_block_scalar_styles_and_chomping(indicator: str, expected: str) -> None:
    data = front(f"description: {indicator}\n  first line\n  second line\n\nname: x\n")
    assert data == {"description": expected, "name": "x"}


def test_folded_scalar_blank_lines_and_deeper_indentation() -> None:
    data = front("description: >-\n  para one\n  continues\n\n  para two\n    code\n  tail\n")
    assert data["description"] == "para one continues\npara two\n  code\ntail"


def test_literal_scalar_keeps_relative_indentation_and_hashes() -> None:
    data = front("script: |\n  # not a comment\n  if x:\n    run\n")
    assert data["script"] == "# not a comment\nif x:\n  run\n"


def test_block_scalar_with_no_content_is_empty() -> None:
    data = front("description: >-\nname: x\n")
    assert data == {"description": "", "name": "x"}


def test_block_scalar_lines_with_colons_do_not_become_keys() -> None:
    data = front(
        "name: real\ndescription: >-\n  Use when: the user asks.\n  name: hijack\nlicense: MIT\n"
    )
    assert data == {
        "name": "real",
        "description": "Use when: the user asks. name: hijack",
        "license": "MIT",
    }


def test_indented_closing_marker_inside_block_scalar_is_content() -> None:
    data = front("description: |-\n  above\n  ---\n  below\nname: x\n")
    assert data == {"description": "above\n---\nbelow", "name": "x"}


# --- plain multi-line scalars ---------------------------------------------------


def test_plain_scalar_on_following_lines() -> None:
    data = front("description:\n  Sandbox untrusted commands\n  with bubblewrap.\nname: x\n")
    assert data == {"description": "Sandbox untrusted commands with bubblewrap.", "name": "x"}


def test_plain_scalar_continuation_lines() -> None:
    data = front("name: real\ndescription: Starts here\n  name: hijack\n  and ends here.\n")
    assert data == {"name": "real", "description": "Starts here name: hijack and ends here."}


def test_quoted_scalar_spanning_lines() -> None:
    data = front('description: "Starts here\n  and # ends here."\nname: x\n')
    assert data == {"description": "Starts here and # ends here.", "name": "x"}


def test_trailing_comment_is_dropped_from_plain_scalars_only() -> None:
    data = front("inclusion: always  # every request\nref: a#b\nquoted: 'a # b'\n")
    assert data == {"inclusion": "always", "ref": "a#b", "quoted": "a # b"}


# --- nested mappings ------------------------------------------------------------


def test_nested_mapping_children_stay_nested() -> None:
    data = front(
        "name: real\n"
        "metadata:\n"
        "  name: hijack\n"
        "  author: someone\n"
        "  tags:\n"
        "    - a\n"
        "  deep:\n"
        "    description: >-\n"
        "      folded\n"
        "      text\n"
        "license: MIT\n"
    )
    assert data == {
        "name": "real",
        "metadata": {
            "name": "hijack",
            "author": "someone",
            "tags": ["a"],
            "deep": {"description": "folded text"},
        },
        "license": "MIT",
    }


def test_orphan_indented_lines_are_ignored() -> None:
    assert front("  stray: value\nname: x\n") == {"name": "x"}


# --- behaviour seen through check_skills ----------------------------------------


@pytest.mark.parametrize(
    "description",
    [
        f"description: >-\n  {LONG_DESCRIPTION[:40]}\n  {LONG_DESCRIPTION[40:]}\n",
        f"description: |\n  {LONG_DESCRIPTION}\n",
        f"description:\n  {LONG_DESCRIPTION[:40]}\n  {LONG_DESCRIPTION[40:]}\n",
        f"description: {LONG_DESCRIPTION[:40]}\n  {LONG_DESCRIPTION[40:]}\n",
    ],
    ids=["folded", "literal", "plain-next-line", "plain-continued"],
)
def test_multi_line_descriptions_validate_cleanly(tmp_path: Path, description: str) -> None:
    write_skill(tmp_path, "bubblewrap", f"name: bubblewrap\n{description}")
    report = skill_report(tmp_path)
    assert report.errors == []
    assert report.warnings == []


def test_short_block_scalar_description_still_warns(tmp_path: Path) -> None:
    write_skill(tmp_path, "tiny", "name: tiny\ndescription: >-\n  Too short.\n")
    report = skill_report(tmp_path)
    assert report.errors == []
    assert len(report.warnings) == 1
    assert "very short" in report.warnings[0][1]


def test_empty_description_is_still_missing(tmp_path: Path) -> None:
    write_skill(tmp_path, "empty", "name: empty\ndescription:\n")
    report = skill_report(tmp_path)
    assert [message for _, message in report.errors] == [
        "front matter is missing required field 'description'"
    ]


def test_folded_line_cannot_override_skill_name(tmp_path: Path) -> None:
    write_skill(
        tmp_path,
        "real",
        f"name: real\ndescription: >-\n  {LONG_DESCRIPTION}\n  name: hijack\n",
    )
    assert skill_report(tmp_path).errors == []


def test_nested_skills_are_rejected(tmp_path: Path) -> None:
    body = f"description: {LONG_DESCRIPTION}\n"
    write_skill(tmp_path, "outer", f"name: outer\n{body}")
    write_skill(tmp_path / "skills" / "outer", "inner", f"name: inner\n{body}")
    errors = skill_report(tmp_path).errors
    assert [where for where, _ in errors] == ["skills/outer/skills"]
    assert "inner" in errors[0][1]


def test_skill_template_in_assets_is_not_a_nested_skill(tmp_path: Path) -> None:
    write_skill(tmp_path, "outer", f"name: outer\ndescription: {LONG_DESCRIPTION}\n")
    assets = tmp_path / "skills" / "outer" / "assets"
    assets.mkdir()
    (assets / "SKILL.md").write_text("---\nname: template\n---\n", encoding="utf-8")
    assert skill_report(tmp_path).errors == []


# --- load_json ------------------------------------------------------------------


def test_load_json_returns_objects(tmp_path: Path) -> None:
    path = tmp_path / "plugin.json"
    path.write_text(json.dumps({"name": "x"}), encoding="utf-8")
    report = Report()
    assert load_json(path, report) == {"name": "x"}
    assert report.errors == []


@pytest.mark.parametrize(
    ("content", "fragment"),
    [("[1, 2]", "must be a JSON object"), ("{nope", "invalid JSON")],
)
def test_load_json_reports_bad_documents(tmp_path: Path, content: str, fragment: str) -> None:
    path = tmp_path / "plugin.json"
    path.write_text(content, encoding="utf-8")
    report = Report()
    assert load_json(path, report) is None
    assert len(report.errors) == 1
    assert fragment in report.errors[0][1]


def test_check_manifest_accepts_minimal_manifest(tmp_path: Path) -> None:
    root = tmp_path / "demo"
    root.mkdir()
    manifest = {"$schema": SCHEMA_URL, "name": "demo", "keywords": ["x"]}
    (root / "plugin.json").write_text(json.dumps(manifest), encoding="utf-8")
    report = Report()
    check_manifest(root, report)
    assert report.errors == []
    assert report.warnings == []
