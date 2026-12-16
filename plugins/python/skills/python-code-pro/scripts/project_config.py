"""Locate target-project settings for the python-code-pro shell commands."""

from __future__ import annotations

from configparser import ConfigParser
from configparser import Error as ConfigError
from pathlib import Path
import shutil
import subprocess  # ruff: ignore[suspicious-subprocess-import]  # Run the selected local checker.
import sys
import tomllib


def local_config(directory: Path, tool: str) -> Path | None:
    """Find the tool's configuration at this directory level."""
    filenames = {
        "ruff": (".ruff.toml", "ruff.toml"),
        "mypy": ("mypy.ini", ".mypy.ini"),
        "pyrefly": ("pyrefly.toml",),
        "ty": ("ty.toml",),
    }
    for filename in filenames[tool]:
        candidate = directory / filename
        if candidate.is_file():
            return candidate
    candidate = directory / "pyproject.toml"
    if candidate.is_file():
        with candidate.open("rb") as stream:
            if tool in tomllib.load(stream).get("tool", {}):
                return candidate
    candidate = directory / "setup.cfg"
    if tool == "mypy" and candidate.is_file():
        settings = ConfigParser(interpolation=None)
        with candidate.open(encoding="utf-8") as stream:
            settings.read_file(stream)
        if settings.has_section("mypy"):
            return candidate
    return None


def install_script_config(directory: Path) -> None:
    """Install the script profile, preserving existing project metadata."""
    for parent in (directory, *directory.parents):
        if existing := local_config(parent, "ruff"):
            print(f"using Ruff config at {existing}")
            return

    template = Path(__file__).resolve().parents[1] / "assets/pyproject-script.toml"
    content = template.read_text(encoding="utf-8")
    destination = directory / "pyproject.toml"
    if destination.exists():
        # The template groups all Ruff tables together before the ty table.
        start = content.index("[tool.ruff]")
        end = content.index("[tool.ty", start)
        content = (
            content[start:end].strip().replace("[tool.ruff]\n", "").replace("[tool.ruff.", "[")
        )
        destination = directory / "ruff.toml"
    with destination.open("x", encoding="utf-8") as output:
        output.write(content.rstrip() + "\n")
    print(f"wrote {destination} (script profile)")


def select_checker(directory: Path, mode: str) -> tuple[str, Path | None]:
    """Choose the nearest project config, preferring ty, then Pyrefly, at the same level."""
    tools = ("ty", "pyrefly", "mypy") if mode == "auto" else (mode,)
    for parent in (directory, *directory.parents):
        matches = [(tool, config) for tool in tools if (config := local_config(parent, tool))]
        if matches:
            return next((match for match in matches if shutil.which(match[0])), matches[0])
    return mode, None


def check_types(mode: str, targets: list[str]) -> int:
    """Run each target project's selected checker from its configuration directory."""
    groups: dict[tuple[str, Path | None], list[str]] = {}
    for target in targets:
        path = Path(target).resolve()
        selection = select_checker(path if path.is_dir() else path.parent, mode)
        groups.setdefault(selection, []).append(str(path))

    status = 0
    for (tool, config), paths in groups.items():
        if tool == "auto":
            print("typecheck: skipped (no ty, Pyrefly, or mypy config for " + ", ".join(paths) + ")")
            continue
        executable = shutil.which(tool)
        if executable is None:
            print(f"error: {tool} not found on PATH for {', '.join(paths)}", file=sys.stderr)
            status = 2
            continue
        if tool == "ty":
            options = ["check"]
            if config:
                options.extend(["--project", str(config.parent)])
        elif tool == "pyrefly":
            options = ["check"]
            if config:
                options.extend(["--config", str(config)])
        else:
            options = ["--config-file", str(config)] if config else ["--strict"]
        print(f"{tool}:", *options, flush=True)
        result = subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true]  # Targets follow -- and are passed without a shell.
            [executable, *options, "--", *paths], cwd=config.parent if config else None, check=False
        )
        status = max(status, result.returncode if result.returncode >= 0 else 2)
    return status


if __name__ == "__main__":
    try:
        if sys.argv[1] == "script-config":
            # Targets in one directory share one config, so install once per directory.
            targets = (Path(arg).resolve() for arg in sys.argv[2:])
            for directory in dict.fromkeys(t if t.is_dir() else t.parent for t in targets):
                install_script_config(directory)
        else:
            sys.exit(check_types(sys.argv[2], sys.argv[3:]))
    except (ConfigError, OSError, ValueError) as error:
        print(f"configuration error: {error}", file=sys.stderr)
        sys.exit(2)
