"""Exercise the skill's public commands in isolated projects."""

from __future__ import annotations

from pathlib import Path
import shutil
import subprocess  # ruff: ignore[suspicious-subprocess-import]  # Exercise the local CLI entry points.
import sys
import tomllib

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def run(directory: Path, *command: str | Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true]  # Commands and arguments are separate fixture values.
        command, cwd=directory, text=True, capture_output=True, check=False
    )


@pytest.mark.parametrize("setting", ["fix", "fix-only"])
def test_review_preserves_source(tmp_path: Path, setting: str) -> None:
    (tmp_path / "ruff.toml").write_text(f"{setting} = true\n")
    source = tmp_path / "module.py"
    source.write_bytes(b"import sys\n")
    result = run(tmp_path, SCRIPTS / "check.sh", "--", source.name)
    assert result.returncode == 1
    assert "F401" in result.stdout
    assert source.read_bytes() == b"import sys\n"


def test_format_stays_in_scope_and_finishes_after_lint_findings(tmp_path: Path) -> None:
    target = tmp_path / "-target.py"
    target.write_bytes(b"from datetime import datetime\n\nnow=datetime.now()\n")
    other = tmp_path / "other.py"
    other.write_bytes(b"x=1\n")
    result = run(tmp_path, SCRIPTS / "format.sh", "--script", "--", target.name)
    assert result.returncode == 1
    assert "DTZ005" in result.stdout
    assert b"now = datetime.now()" in target.read_bytes()
    assert other.read_bytes() == b"x=1\n"
    result = run(tmp_path, SCRIPTS / "check.sh", "--script", "--", target.name)
    assert result.returncode == 1
    assert "DTZ005" in result.stdout
    assert "other.py" not in result.stdout


def test_scaffold_preserves_project_metadata_and_respects_nested_configs(tmp_path: Path) -> None:
    metadata = tmp_path / "pyproject.toml"
    metadata.write_bytes(b'[project]\nname = "demo"\nversion = "1"\n')
    child = tmp_path / "child"
    child.mkdir()
    run(child, SCRIPTS / "new-script.sh", "first").check_returncode()
    assert "ruff" in tomllib.loads((child / "pyproject.toml").read_text())["tool"]
    run(tmp_path, SCRIPTS / "new-script.sh", "second").check_returncode()
    assert metadata.read_bytes() == b'[project]\nname = "demo"\nversion = "1"\n'
    assert "DTZ" in tomllib.loads((tmp_path / "ruff.toml").read_text())["lint"]["select"]
    run(tmp_path, SCRIPTS / "check.sh", "--no-mypy", "second.py").check_returncode()
    (child / "ruff.toml").write_bytes(b'[lint]\nselect = ["F"]\n')
    (child / "first.py").write_bytes(b"from datetime import datetime\n\nnow = datetime.now()\n")
    run(tmp_path, SCRIPTS / "check.sh", "--script", "child/first.py").check_returncode()


def test_mypy_uses_each_targets_project(tmp_path: Path) -> None:
    sources = []
    for name in ("first", "second"):
        project = tmp_path / name
        project.mkdir()
        if name == "first":
            (project / "pyproject.toml").write_bytes(b"[tool.mypy]\nstrict = true\n")
        else:
            (project / "mypy.ini").write_bytes(b"[mypy]\nstrict = True\n")
        source = project / "module.py"
        source.write_bytes(b'value: int = "bad"\n')
        sources.append(source)
    subdir = sources[0].parent / "sub"
    subdir.mkdir()
    result = run(subdir, SCRIPTS / "check.sh", "--", "../module.py", sources[1])
    assert result.returncode == 1
    assert result.stdout.count("[assignment]") == 2
    assert result.stdout.count("mypy: --config-file") == 2


def test_project_prefers_ty_and_supports_explicit_alternatives(tmp_path: Path) -> None:
    run(tmp_path, SCRIPTS / "init-config.py").check_returncode()
    metadata = tomllib.loads((tmp_path / "pyproject.toml").read_text())
    assert "ty" in metadata["dependency-groups"]["dev"]
    assert metadata["tool"]["ty"]["rules"]["all"] == "error"
    assert metadata["tool"]["pyrefly"]["preset"] == "strict"

    source = tmp_path / "src/module.py"
    source.parent.mkdir()
    source.write_bytes(b'"""Example."""\n\nvalue: int = "bad"\n')
    result = run(source.parent, SCRIPTS / "check.sh", "--", source.name)
    assert result.returncode == 1
    assert "invalid-assignment" in result.stdout + result.stderr
    assert "ty: check --project" in result.stdout
    assert "pyrefly:" not in result.stdout
    result = run(source.parent, SCRIPTS / "check.sh", "--pyrefly", "--", source.name)
    assert result.returncode == 1
    assert "[bad-assignment]" in result.stdout + result.stderr
    assert "mypy:" not in result.stdout
    result = run(source.parent, SCRIPTS / "check.sh", "--mypy", "--", source.name)
    assert result.returncode == 1
    assert "[assignment]" in result.stdout
    assert "pyrefly:" not in result.stdout


def test_nearer_mypy_config_wins_over_parent_pyrefly(tmp_path: Path) -> None:
    (tmp_path / "pyrefly.toml").write_bytes(b'preset = "strict"\n')
    child = tmp_path / "child"
    child.mkdir()
    (child / "mypy.ini").write_bytes(b"[mypy]\nstrict = True\n")
    module = child / "module.py"
    module.write_bytes(b"answer: int = 42\n")
    result = run(tmp_path, SCRIPTS / "check.sh", module)
    result.check_returncode()
    assert f"mypy: --config-file {child / 'mypy.ini'}" in result.stdout
    result = run(tmp_path, SCRIPTS / "check.sh", "--script", "--pyrefly", module)
    result.check_returncode()
    # --script created child/pyproject.toml from the template, so it is now the nearest config.
    assert f"pyrefly: check --config {child / 'pyproject.toml'}" in result.stdout


def test_configured_mypy_fallback_without_pyrefly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run(tmp_path, SCRIPTS / "init-config.py").check_returncode()
    source = tmp_path / "src/app.py"
    source.parent.mkdir()
    source.write_bytes(b'"""Example."""\n\nvalue: int = 1\n')
    tools = tmp_path / "bin"
    tools.mkdir()
    for name in ("bash", "dirname", "ruff", "mypy", "python3"):
        executable = shutil.which(name)
        assert executable
        (tools / name).symlink_to(executable)
    monkeypatch.setenv("PATH", str(tools))
    result = run(tmp_path, SCRIPTS / "check.sh", source)
    result.check_returncode()
    assert "mypy: --config-file" in result.stdout
    result = run(tmp_path, SCRIPTS / "check.sh", "--pyrefly", source)
    assert result.returncode == 2
    assert "pyrefly not found" in result.stderr


def test_script_uses_local_lint_rules(tmp_path: Path) -> None:
    (tmp_path / "ruff.toml").write_bytes(b'[lint]\nselect = ["T201"]\n')
    script = tmp_path / "cli.py"
    script.write_bytes(b'print("hello")\n')
    for helper in ("check.sh", "format.sh"):
        result = run(tmp_path, SCRIPTS / helper, "--script", script)
        assert result.returncode == 1
        assert "T201" in result.stdout


def test_initializer_stages_before_replacing_and_handles_literal_paths(tmp_path: Path) -> None:
    metadata = tmp_path / "pyproject.toml"
    metadata.write_bytes(b"[project]\n")
    (tmp_path / ".editorconfig").mkdir()
    result = run(tmp_path, SCRIPTS / "init-config.py", "--force")
    assert result.returncode != 0
    assert metadata.read_bytes() == b"[project]\n"
    assert not (tmp_path / "pyrightconfig.json").exists()
    (tmp_path / ".editorconfig").rmdir()
    source = "src#data & files"
    run(tmp_path, SCRIPTS / "init-config.py", "--force", "--src-dir", source).check_returncode()
    assert tomllib.loads(metadata.read_text())["tool"]["mypy"]["mypy_path"] == source
    run(tmp_path, SCRIPTS / "init-config.py", "--src-dir", "other").check_returncode()
    assert tomllib.loads(metadata.read_text())["tool"]["mypy"]["mypy_path"] == source


@pytest.mark.parametrize("locations", [("test",), ("tests",), ("test", "tests")])
def test_project_test_discovery_and_coverage(tmp_path: Path, locations: tuple[str, ...]) -> None:
    run(tmp_path, SCRIPTS / "init-config.py").check_returncode()
    source = tmp_path / "src"
    source.mkdir()
    (source / "app.py").write_bytes(b'"""Example module."""\n\nVALUE = 1\n')
    for location in ("src", *locations):
        folder = tmp_path / location / "nested"
        folder.mkdir(parents=True)
        (folder / f"test_{location}.py").write_bytes(
            b"from src.app import VALUE\n\n\ndef test_value():\n    assert VALUE == 1\n"
        )
    found = run(tmp_path, "ruff", "check", "--show-files", ".")
    found.check_returncode()
    for location in ("src", *locations):
        assert f"/{location}/nested/test_{location}.py" in found.stdout
    run(tmp_path, "ruff", "check", ".").check_returncode()
    tests = run(tmp_path, sys.executable, "-m", "pytest", "-q")
    assert tests.returncode == 0, tests.stdout + tests.stderr
    assert f"{len(locations) + 1} passed" in tests.stdout
    assert "src/app.py" in tests.stdout
    assert "100%" in tests.stdout
    assert "/nested/test_" not in tests.stdout
