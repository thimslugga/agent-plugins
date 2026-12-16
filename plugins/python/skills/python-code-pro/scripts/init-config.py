#!/usr/bin/env python3
"""Install the python-code-pro project configuration in the current directory."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import tomllib

ASSETS = Path(__file__).resolve().parents[1] / "assets"
FILES = {
    "pyproject.toml": "pyproject.toml",
    ".pre-commit-config.yaml": "pre-commit-config.yaml",
    "pyrightconfig.json": "pyrightconfig.json",
    ".editorconfig": ".editorconfig",
}


def validate(name: str, content: str) -> None:
    """Parse generated TOML and the editor's JSON with full-line comments."""
    if name == "pyproject.toml":
        tomllib.loads(content)
    elif name == "pyrightconfig.json":
        json.loads(re.sub(r"(?m)^\s*//.*$", "", content))


def publish(staged: Path, dest: Path, force: bool) -> None:
    """Move a staged file into place, never overwriting an existing file unless forced."""
    if force:
        staged.replace(dest)
        return
    try:
        os.link(staged, dest)  # Atomic create without overwriting a concurrent install.
    except FileExistsError:
        raise
    except OSError:  # shortcut: filesystem has no hard links, so the write is not atomic.
        with dest.open("xb") as output:
            output.write(staged.read_bytes())


def install(name: str, source: str, force: bool) -> None:
    """Stage and validate the templates, then publish them, undoing all of it on failure."""
    if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?", name):
        message = f"invalid distribution name: {name!r}"
        raise ValueError(message)
    if not source or not source.isprintable():
        message = "expected a nonempty source directory without control characters"
        raise ValueError(message)
    values = {"__PROJECT_NAME__": name, "__SOURCE_DIR__": source}
    with TemporaryDirectory(dir=".") as temporary:
        stage = Path(temporary)
        pending = []
        for filename, asset in FILES.items():
            dest = Path(filename)
            exists = dest.is_symlink() or dest.exists()
            if exists and not force:
                if filename == "pyproject.toml":
                    validate(filename, dest.read_text(encoding="utf-8"))
                print(f"skip: {dest} exists (use --force to overwrite)")
                continue
            if exists and not dest.is_file() and not dest.is_symlink():
                message = f"expected a file at {dest}"
                raise ValueError(message)
            template = (ASSETS / asset).read_text(encoding="utf-8")
            # The placeholders occur inside double-quoted TOML/JSON strings or comments.
            content = re.sub(
                r"__PROJECT_NAME__|__SOURCE_DIR__",
                lambda match: json.dumps(values[match[0]], ensure_ascii=False)[1:-1],
                template,
            )
            validate(filename, content)
            staged = stage / filename
            staged.write_text(content, encoding="utf-8")
            if dest.is_file():
                staged.chmod(dest.stat().st_mode & 0o777)
            pending.append((staged, dest))
        done: list[tuple[Path, Path | None]] = []  # (published file, backup of what it replaced)
        try:
            for staged, dest in pending:
                backup = None
                if force and (dest.is_symlink() or dest.exists()):
                    backup = stage / f"{dest.name}.orig"
                    dest.replace(backup)
                try:
                    publish(staged, dest, force)
                except BaseException:
                    if backup:
                        backup.replace(dest)
                    raise
                done.append((dest, backup))
        except BaseException:
            for dest, backup in reversed(done):
                dest.unlink(missing_ok=True)
                if backup:
                    backup.replace(dest)
            raise
        for dest, _ in done:
            print(f"wrote {dest}")


def main() -> int:
    """Parse the initializer options and install the selected templates."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", help="distribution name (defaults to the directory name)")
    parser.add_argument("--src-dir", default="src", help="source directory (default: src)")
    parser.add_argument("--force", action="store_true", help="overwrite existing files")
    args = parser.parse_args()
    name = args.name
    if name is None:
        name = re.sub(
            r"[^a-z0-9-]", "", Path.cwd().name.lower().replace("_", "-").replace(" ", "-")
        )
    try:
        install(name, args.src_dir, args.force)
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(f"init-config.py: done (name={name} src-dir={args.src_dir})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
