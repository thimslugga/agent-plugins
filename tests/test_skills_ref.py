"""Tests for the tools/skills_ref package."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from click.testing import CliRunner
import pytest

import skills_ref
from skills_ref.cli import main
from skills_ref.errors import ValidationError
from skills_ref.parser import read_properties
from skills_ref.validator import validate, validate_metadata

if TYPE_CHECKING:
    from pathlib import Path


def make_skill(root: Path, name: str, extra: str = "") -> Path:
    skill_dir = root / name
    skill_dir.mkdir()
    (skill_dir / "SKILL.md").write_text(
        f"---\nname: {name}\ndescription: Does a thing. Use when asked to.\n{extra}---\n\n# Body\n",
        encoding="utf-8",
    )
    return skill_dir


def test_version_option_prints_package_version() -> None:
    result = CliRunner().invoke(main, ["--version"])
    assert result.exit_code == 0
    assert result.exception is None
    assert skills_ref.__version__
    assert skills_ref.__version__ in result.output


def test_validate_command_accepts_valid_skill(tmp_path: Path) -> None:
    skill_dir = make_skill(tmp_path, "my-skill")
    result = CliRunner().invoke(main, ["validate", str(skill_dir)])
    assert result.exit_code == 0
    assert "Valid skill" in result.output


def test_validate_command_rejects_unknown_field(tmp_path: Path) -> None:
    skill_dir = make_skill(tmp_path, "my-skill", "bogus: 1\n")
    result = CliRunner().invoke(main, ["validate", str(skill_dir)])
    assert result.exit_code == 1


def test_read_properties_command_outputs_json(tmp_path: Path) -> None:
    skill_dir = make_skill(tmp_path, "my-skill", "license: MIT\nmetadata:\n  author: me\n")
    result = CliRunner().invoke(main, ["read-properties", str(skill_dir / "SKILL.md")])
    assert result.exit_code == 0
    assert json.loads(result.stdout) == {
        "name": "my-skill",
        "description": "Does a thing. Use when asked to.",
        "license": "MIT",
        "metadata": {"author": "me"},
    }


def test_read_properties_defaults_metadata_to_empty_dict(tmp_path: Path) -> None:
    props = read_properties(make_skill(tmp_path, "my-skill"))
    assert props.metadata == {}
    assert props.license is None
    assert props.to_dict() == {
        "name": "my-skill",
        "description": "Does a thing. Use when asked to.",
    }


def test_read_properties_rejects_non_string_optional_field(tmp_path: Path) -> None:
    skill_dir = make_skill(tmp_path, "my-skill", "allowed-tools:\n  - Bash\n")
    with pytest.raises(ValidationError, match="'allowed-tools' must be a string"):
        read_properties(skill_dir)


def test_validate_reports_directory_name_mismatch(tmp_path: Path) -> None:
    skill_dir = make_skill(tmp_path, "my-skill")
    renamed = skill_dir.rename(tmp_path / "other")
    errors = validate(renamed)
    assert len(errors) == 1
    assert "must match skill name" in errors[0]


def test_validate_metadata_handles_non_string_values() -> None:
    errors = validate_metadata({"name": ["a"], "description": {"a": "b"}, "compatibility": ["x"]})
    assert errors == [
        "Field 'name' must be a non-empty string",
        "Field 'description' must be a non-empty string",
        "Field 'compatibility' must be a string",
    ]
