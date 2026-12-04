"""Regressions for the skill validation script."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

import validate_skills as vs

if TYPE_CHECKING:
    from pathlib import Path

    from pytest_mock import MockerFixture

MANIFEST = """\
phases:
  plan:
    commands:
      - command: plan:start
"""


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def messages(issues: list[vs.ValidationIssue]) -> list[str]:
    return [issue.message for issue in issues]


@pytest.fixture(params=[True, False], ids=["pyyaml", "fallback-parser"])
def yaml_backend(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> bool:
    has_pyyaml: bool = request.param
    monkeypatch.setattr(vs, "HAS_PYYAML", has_pyyaml)
    return has_pyyaml


# Bug 1: a definition or manifest whose top level is not a mapping crashed the run.


@pytest.mark.parametrize("document", ["- a\n- b\n", "just a string\n", "42\n"])
def test_non_mapping_definition_is_reported_and_run_continues(
    tmp_path: Path, document: str
) -> None:
    write(tmp_path / "commands" / "a-bad.yaml", document)
    write(tmp_path / "commands" / "b-empty.yaml", "")

    issues = vs.WorkflowDefinitionChecker().check(tmp_path)

    by_file = {issue.file: issue for issue in issues}
    assert len(issues) == 2
    bad = by_file["commands/a-bad.yaml"]
    assert bad.severity is vs.Severity.ERROR
    assert "mapping" in bad.message
    # The file after the malformed one is still validated.
    assert by_file["commands/b-empty.yaml"].message == "YAML file is empty"


def test_non_mapping_manifest_is_reported(tmp_path: Path) -> None:
    write(tmp_path / vs.MANIFEST_FILE, "- a\n- b\n")

    issues = vs.ManifestDagChecker().check(tmp_path)

    assert len(issues) == 1
    assert issues[0].severity is vs.Severity.ERROR
    assert "mapping" in issues[0].message


def test_non_mapping_definition_does_not_break_other_workflow_checks(tmp_path: Path) -> None:
    write(tmp_path / "commands" / "plan" / "start.yaml", "- a\n")
    write(
        tmp_path / vs.MANIFEST_FILE,
        MANIFEST.replace(
            "command: plan:start",
            "command: plan:start\n        definition: commands/plan/start.yaml",
        ),
    )

    assert vs.ManifestDagChecker().check(tmp_path) == []
    assert vs.WorkflowOrphanChecker().check(tmp_path) == []


# Bug 2: the "empty" branches were unreachable.


@pytest.mark.parametrize("document", ["", "\n\n", "# only a comment\n"])
def test_empty_definition_reports_single_error(
    tmp_path: Path, yaml_backend: bool, document: str
) -> None:
    write(tmp_path / "commands" / "empty.yaml", document)

    issues = vs.WorkflowDefinitionChecker().check(tmp_path)

    assert messages(issues) == ["YAML file is empty"]
    assert issues[0].severity is vs.Severity.ERROR


def test_empty_manifest_reports_single_error(tmp_path: Path, yaml_backend: bool) -> None:
    write(tmp_path / vs.MANIFEST_FILE, "")

    issues = vs.ManifestDagChecker().check(tmp_path)

    assert messages(issues) == ["Manifest is empty"]


def test_manifest_without_phases_still_reports_no_phases(tmp_path: Path) -> None:
    write(tmp_path / vs.MANIFEST_FILE, "utilities: []\n")

    assert messages(vs.ManifestDagChecker().check(tmp_path)) == ["No phases defined in manifest"]


def test_definition_with_fields_still_reports_missing_fields(tmp_path: Path) -> None:
    write(tmp_path / "commands" / "partial.yaml", "command: common-ground\n")

    issues = vs.WorkflowDefinitionChecker().check(tmp_path)

    expected = [f for f in vs.REQUIRED_DEFINITION_FIELDS if f != "command"]
    assert messages(issues) == [f"Missing required field: {f}" for f in expected]


def test_empty_frontmatter_still_parses_to_empty_mapping() -> None:
    assert vs.parse_yaml("") == {}


# Bug 3: the fallback parser dropped a childless key unless it was the last one.


def test_fallback_parser_keeps_childless_key_followed_by_another_key() -> None:
    assert vs.simple_yaml_parse("metadata:\nname: demo\n") == {"metadata": {}, "name": "demo"}


def test_fallback_parser_keeps_childless_last_key() -> None:
    assert vs.simple_yaml_parse("name: demo\nmetadata:\n") == {"name": "demo", "metadata": {}}


def test_fallback_parser_still_collects_children() -> None:
    text = "triggers:\n  - a\n  - b\nmetadata:\n  scope: x\nname: demo\n"

    assert vs.simple_yaml_parse(text) == {
        "triggers": ["a", "b"],
        "metadata": {"scope": "x"},
        "name": "demo",
    }


# Bug 4: an entry without a definition was "handled" by a swallowed IsADirectoryError.


def test_manifest_entry_without_definition_is_skipped_explicitly(
    tmp_path: Path, mocker: MockerFixture
) -> None:
    write(tmp_path / vs.MANIFEST_FILE, MANIFEST + "utilities:\n  - command: helper\n")
    load = mocker.spy(vs, "_load_yaml_file")

    issues = vs.ManifestDagChecker().check(tmp_path)

    assert issues == []
    # Only the manifest is loaded; no attempt is made to read the base directory.
    assert [call.args[0] for call in load.call_args_list] == [tmp_path / vs.MANIFEST_FILE]


def test_manifest_entry_with_mismatching_definition_is_still_reported(tmp_path: Path) -> None:
    write(tmp_path / "commands" / "plan" / "start.yaml", "command: plan:other\n")
    write(
        tmp_path / vs.MANIFEST_FILE,
        MANIFEST.replace(
            "command: plan:start",
            "command: plan:start\n        definition: commands/plan/start.yaml",
        ),
    )

    assert messages(vs.ManifestDagChecker().check(tmp_path)) == [
        "Manifest command 'plan:start' doesn't match definition command 'plan:other' "
        "in commands/plan/start.yaml"
    ]


# Bug 5: usage text named a script path that does not exist.


def test_usage_text_names_this_script(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("sys.argv", ["validate_skills.py", "--help"])

    with pytest.raises(SystemExit) as excinfo:
        vs.main()

    assert excinfo.value.code == 0
    for text in (capsys.readouterr().out, vs.__doc__ or ""):
        assert "python tools/validate_skills.py --check yaml" in text
        assert "validate-skills.py" not in text
        assert "scripts/" not in text


# Bug 6: one mismatching file was reported once per overlapping pattern.


@pytest.mark.parametrize(
    "text",
    ["Ships 7 Skills today.\n", "Ships 7 skills today.\n", "7 specialized skills\n"],
)
def test_skill_count_mismatch_is_reported_once_per_file(tmp_path: Path, text: str) -> None:
    skills_dir = tmp_path / "skills"
    write(skills_dir / "demo" / "SKILL.md", "---\nname: demo\n---\n")
    count_file = write(tmp_path / vs.COUNT_FILES[0], text)

    issues = vs.CountConsistencyChecker.check(skills_dir)

    assert messages(issues) == ["Skill count mismatch: file says 7, actual is 1"]
    assert issues[0].file == str(count_file)


def test_matching_skill_count_is_not_reported(tmp_path: Path) -> None:
    skills_dir = tmp_path / "skills"
    write(skills_dir / "demo" / "SKILL.md", "---\nname: demo\n---\n")
    write(tmp_path / vs.COUNT_FILES[0], "Ships 1 Skills today.\n")

    assert vs.CountConsistencyChecker.check(skills_dir) == []
