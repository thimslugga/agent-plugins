"""Regressions for the small standalone tools and the event-logger hook."""

from __future__ import annotations

from importlib import util
import json
from pathlib import Path
import subprocess  # ruff: ignore[suspicious-subprocess-import] - exercise the CLIs in temp dirs
import sys
from typing import TYPE_CHECKING

import pytest

import asciicheck
import init_skill
import migrate_frontmatter

if TYPE_CHECKING:
    from types import ModuleType

ROOT = Path(__file__).resolve().parents[1]
README_TOC = ROOT / "tools" / "readme-toc.py"
EVENT_LOGGER = ROOT / "hooks" / "event-logger.py"

BEGIN = "<!-- Begin ToC -->"
END = "<!-- End ToC -->"


def load(path: Path) -> ModuleType:
    """Import a script whose file name is not a valid module name."""
    spec = util.spec_from_file_location(path.stem.replace("-", "_"), path)
    assert spec is not None
    assert spec.loader is not None
    module = util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_skill(skills_dir: Path, name: str, frontmatter: str, *, body: str = "\nbody\n") -> Path:
    skill_md = skills_dir / name / "SKILL.md"
    skill_md.parent.mkdir(parents=True)
    skill_md.write_text(f"---\n{frontmatter}---{body}", encoding="utf-8")
    return skill_md


# --- tools/readme-toc.py -----------------------------------------------------


def test_readme_toc_fix_keeps_markers_and_is_idempotent(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    readme_toc = load(README_TOC)
    readme = tmp_path / "README.md"
    readme.write_text(f"# T\n\n{BEGIN}\n{END}\n\n## One\n\n### Two\n", encoding="utf-8")

    assert readme_toc.check_or_fix(readme, fix=True) == 0
    fixed = readme.read_text(encoding="utf-8")
    assert (
        fixed == f"# T\n\n{BEGIN}\n\n- [One](#one)\n  - [Two](#two)\n\n{END}\n\n## One\n\n### Two\n"
    )
    capsys.readouterr()

    assert readme_toc.check_or_fix(readme, fix=True) == 0
    assert readme.read_text(encoding="utf-8") == fixed
    assert "no markers found" not in capsys.readouterr().out
    assert readme_toc.check_or_fix(readme, fix=False) == 0


@pytest.mark.parametrize("fix", [False, True])
def test_readme_toc_rejects_end_marker_before_begin(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], fix: bool
) -> None:
    readme_toc = load(README_TOC)
    original = f"# T\n\n{END}\n- [x](#x)\n{BEGIN}\n\n## One\n"
    readme = tmp_path / "README.md"
    readme.write_text(original, encoding="utf-8")

    assert readme_toc.check_or_fix(readme, fix=fix) == 1
    assert "comes before" in capsys.readouterr().err
    assert readme.read_text(encoding="utf-8") == original


# --- tools/migrate_frontmatter.py ---------------------------------------------


def test_migrate_reports_invalid_yaml_and_continues(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    bad_text = "name: bad\ndescription: React: things\ntriggers:\n  - a\n"
    bad = write_skill(tmp_path, "bad", bad_text)
    good = write_skill(tmp_path, "good", "name: good\ndescription: fine\ntriggers:\n  - a\n")

    with pytest.raises(SystemExit) as excinfo:
        migrate_frontmatter.main(["--skills-dir", str(tmp_path)])

    assert excinfo.value.code == 1
    captured = capsys.readouterr()
    assert "FAIL: bad: Invalid YAML in frontmatter" in captured.err
    assert "Migrated: 1" in captured.out
    assert "Failed:   1" in captured.out
    assert bad.read_text(encoding="utf-8") == f"---\n{bad_text}---\nbody\n"
    assert "metadata:" in good.read_text(encoding="utf-8")


def test_migrate_related_skills_reports_invalid_yaml(tmp_path: Path) -> None:
    write_skill(tmp_path, "bad", "name: bad\ndescription: React: things\n")

    ok, msg = migrate_frontmatter.migrate_related_skills(tmp_path / "bad", {"bad"})

    assert not ok
    assert msg.startswith("bad: Invalid YAML in frontmatter")


def test_migrate_author_and_skills_dir_options(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    skills_dir = tmp_path / "plugins" / "builder" / "skills"
    frontmatter = "name: {0}\ndescription: fine\ntriggers:\n  - a\n  - b\n"
    one = write_skill(skills_dir, "one", frontmatter.format("one"))
    two = write_skill(skills_dir, "two", frontmatter.format("two"))

    migrate_frontmatter.main(["--skills-dir", str(skills_dir), "--skill", "one"])
    migrate_frontmatter.main(
        [
            "--skills-dir",
            str(skills_dir),
            "--skill",
            "two",
            "--author",
            "https://example.com/me",
        ]
    )

    assert "  author: https://github.com/thimslugga\n" in one.read_text(encoding="utf-8")
    assert "  author: https://example.com/me\n" in two.read_text(encoding="utf-8")
    assert "Jeffallan" not in one.read_text(encoding="utf-8")
    assert "scripts/migrate-frontmatter.py" not in (migrate_frontmatter.__doc__ or "")
    assert "Skills without domain mapping: one" in capsys.readouterr().out


def test_migrate_unmapped_skill_gets_unknown_domain(tmp_path: Path) -> None:
    skill_md = write_skill(
        tmp_path, "not-in-the-map", "name: not-in-the-map\ndescription: fine\ntriggers:\n  - a\n"
    )

    ok, msg = migrate_frontmatter.migrate_skill(tmp_path / "not-in-the-map")

    assert (ok, msg) == (True, "not-in-the-map: Migrated")
    assert "  domain: unknown\n" in skill_md.read_text(encoding="utf-8")


def test_migrate_missing_skills_dir_exits_1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as excinfo:
        migrate_frontmatter.main(["--skills-dir", str(tmp_path / "missing")])

    assert excinfo.value.code == 1
    assert "Skills directory not found" in capsys.readouterr().out


def test_migrate_related_skills_omits_key_when_none_found(tmp_path: Path) -> None:
    frontmatter = "name: {0}\ndescription: fine\nmetadata:\n  author: x\n  triggers: a\n"
    lonely = write_skill(tmp_path, "lonely", frontmatter.format("lonely"))
    linked = write_skill(
        tmp_path,
        "linked",
        frontmatter.format("linked"),
        body="\n## Related Skills\n\n- **Lonely** - a neighbour\n- **Not There** - missing\n",
    )
    before = lonely.read_text(encoding="utf-8")
    valid = {"lonely", "linked"}

    ok, msg = migrate_frontmatter.migrate_related_skills(tmp_path / "lonely", valid)
    assert ok
    assert "skipped" in msg
    assert lonely.read_text(encoding="utf-8") == before

    ok, _ = migrate_frontmatter.migrate_related_skills(tmp_path / "linked", valid)
    assert ok
    assert "  triggers: a\n  related-skills: lonely\n---" in linked.read_text(encoding="utf-8")

    content = "---\nname: x\nmetadata:\n  author: x\n---\nbody\n"
    assert migrate_frontmatter.add_related_skills_to_frontmatter(content, "") == content


# --- tools/asciicheck.py --------------------------------------------------------


def run_asciicheck(monkeypatch: pytest.MonkeyPatch, *args: str) -> int:
    monkeypatch.setattr(sys, "argv", ["asciicheck.py", *args])
    return asciicheck.main()


def test_asciicheck_fix_exits_0_when_everything_was_fixed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "a.md"
    path.write_text("a\u00a0b \u2014 c\n", encoding="utf-8")

    assert run_asciicheck(monkeypatch, "--fix", str(path)) == 0
    assert "Fixed 2 of 2 errors" in capsys.readouterr().out
    assert path.read_text(encoding="utf-8") == "a b - c\n"
    assert run_asciicheck(monkeypatch, str(path)) == 0


def test_asciicheck_fix_exits_1_when_errors_remain(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "a.md"
    path.write_text("a\u00a0b \u00e9\n", encoding="utf-8")

    assert run_asciicheck(monkeypatch, "--fix", str(path)) == 1
    assert "Fixed 1 of 2 errors" in capsys.readouterr().out
    assert path.read_text(encoding="utf-8") == "a b \u00e9\n"


def test_asciicheck_without_fix_exits_1_on_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "a.md"
    path.write_text("a\u00a0b\n", encoding="utf-8")

    assert run_asciicheck(monkeypatch, str(path)) == 1
    assert path.read_text(encoding="utf-8") == "a\u00a0b\n"


# --- tools/init_skill.py --------------------------------------------------------


@pytest.fixture
def plugin_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    (tmp_path / "plugins" / "demo").mkdir(parents=True)
    monkeypatch.setattr(init_skill, "ROOT", tmp_path)
    monkeypatch.setattr(init_skill, "PLUGINS_DIR", tmp_path / "plugins")
    return tmp_path


def test_init_skill_help_is_not_a_plugin_name(
    plugin_root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as excinfo:
        init_skill.main(["--help", "a", "b"])

    assert excinfo.value.code == 0
    out = capsys.readouterr().out
    assert "plugin-name skill-name description" in out
    assert "not found" not in out


def test_init_skill_missing_arguments_is_a_usage_error(
    plugin_root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as excinfo:
        init_skill.main(["demo", "my-skill"])

    assert excinfo.value.code == 2
    assert "usage:" in capsys.readouterr().err
    assert not (plugin_root / "plugins" / "demo" / "skills").exists()


def test_init_skill_creates_skill(plugin_root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert init_skill.main(["demo", "my-skill", "Does things. Use when asked."]) == 0

    skill_dir = plugin_root / "plugins" / "demo" / "skills" / "my-skill"
    assert "name: my-skill\n" in (skill_dir / "SKILL.md").read_text(encoding="utf-8")
    assert (skill_dir / "references" / ".gitkeep").exists()
    out = capsys.readouterr().out
    assert "Created skill 'my-skill' in plugin 'demo':" in out
    assert "Warning" not in out


@pytest.mark.parametrize(
    "case",
    [
        (["nope", "my-skill", "d"], "Error: plugin 'nope' not found"),
        (["../x", "my-skill", "d"], "must not contain path traversal"),
        (["demo", "My_Skill", "d"], "is not a valid skill name"),
        (["demo", "a--b", "d"], "contains consecutive hyphens"),
        (["demo", "claude-helper", "d"], "contains reserved word"),
    ],
)
def test_init_skill_keeps_validation_messages(
    plugin_root: Path, capsys: pytest.CaptureFixture[str], case: tuple[list[str], str]
) -> None:
    args, message = case
    assert init_skill.main(args) == 1
    assert message in capsys.readouterr().out
    assert not (plugin_root / "plugins" / "demo" / "skills").exists()


# --- hooks/event-logger.py ------------------------------------------------------


def test_event_logger_process_passes_limits_to_nested_values() -> None:
    event_logger = load(EVENT_LOGGER)
    payload = {"s": "x" * 20, "nested": {"s": "y" * 20, "items": [[1, 2, 3, 4], "z" * 20]}}

    assert event_logger.process(payload, max_str=5, max_list=2) == {
        "s": "xxxxx... (20 chars)",
        "nested": {
            "s": "yyyyy... (20 chars)",
            "items": [[1, 2, "... +2 more"], "zzzzz... (20 chars)"],
        },
    }


def test_event_logger_writes_only_under_home(tmp_path: Path) -> None:
    home = tmp_path / "home"
    home.mkdir()
    result = subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true] - fixed test command
        [sys.executable, str(EVENT_LOGGER)],
        input=json.dumps({"hook_event_name": "PreToolUse", "tool_input": {"command": "ls"}}),
        env={"HOME": str(home), "USERPROFILE": str(home)},
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0
    assert not result.stderr
    (log_file,) = (home / ".claude" / "logs" / "hooks").glob("*.jsonl")
    event = json.loads(log_file.read_text(encoding="utf-8"))
    assert event["hook_event_name"] == "PreToolUse"
    assert event["data"]["tool_input"] == {"command": "ls"}
