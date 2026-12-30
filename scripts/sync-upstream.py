#!/usr/bin/env python3
"""Copy third-party skills into plugins/ at the commits pinned in upstreams.toml.

Each entry's dest directory is replaced as a whole. UPSTREAM.md, and LICENSE when the
upstream has one, are written next to it. No code from the fetched repository is run.

    python3 scripts/sync-upstream.py               # sync every entry
    python3 scripts/sync-upstream.py bevy          # sync one
    python3 scripts/sync-upstream.py --check       # exit 1 if any copy differs from its pin
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
import re
import shutil
import subprocess  # ruff: ignore[suspicious-subprocess-import] - runs git with fixed arguments
import sys
import tempfile
import tomllib

ROOT = Path(__file__).resolve().parent.parent
CONFIG = "upstreams.toml"
NOTICE = "UPSTREAM.md"
KEYS = {"repo", "sha", "path", "dest"}
GIT_TIMEOUT = 300


class SyncError(Exception):
    """A problem to report to the user without a traceback."""


@dataclass(frozen=True)
class Upstream:
    """One entry of upstreams.toml."""

    name: str
    repo: str
    sha: str
    path: str
    dest: Path


def load_config(root: Path) -> dict[str, Upstream]:
    """Read and validate upstreams.toml."""
    try:
        data = tomllib.loads((root / CONFIG).read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        msg = f"cannot read {CONFIG}: {exc}"
        raise SyncError(msg) from exc
    return {name: parse_entry(root, name, entry) for name, entry in data.items()}


def parse_entry(root: Path, name: str, entry: object) -> Upstream:
    """Validate one entry; dest must be a directory inside a plugin."""
    if (
        not isinstance(entry, dict)
        or set(entry) != KEYS
        or not all(isinstance(value, str) for value in entry.values())
    ):
        msg = f"[{name}] needs exactly these string keys: {', '.join(sorted(KEYS))}"
        raise SyncError(msg)
    if not re.fullmatch(r"[0-9a-f]{40}", entry["sha"]):
        msg = f"[{name}] sha must be a full 40-character commit SHA"
        raise SyncError(msg)
    if entry["repo"].startswith("-"):
        msg = f"[{name}] repo is not a git URL"
        raise SyncError(msg)
    plugins = (root / "plugins").resolve()
    dest = (root / entry["dest"]).resolve()
    if plugins not in dest.parent.parents:
        msg = f"[{name}] dest must be a directory inside plugins/<plugin>/"
        raise SyncError(msg)
    return Upstream(name, entry["repo"], entry["sha"], entry["path"], dest)


def git(*args: str, cwd: Path) -> None:
    """Run git and turn a failure into a SyncError."""
    command = ["git", "-c", "core.autocrlf=false", *args]
    try:
        subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true] - no shell
            command, cwd=cwd, check=True, capture_output=True, text=True, timeout=GIT_TIMEOUT
        )
    except FileNotFoundError as exc:
        msg = "git is not installed"
        raise SyncError(msg) from exc
    except subprocess.TimeoutExpired as exc:
        msg = f"timed out: git {' '.join(args)}"
        raise SyncError(msg) from exc
    except subprocess.CalledProcessError as exc:
        msg = f"failed: git {' '.join(args)}\n{exc.stderr.strip()}"
        raise SyncError(msg) from exc


def stage(upstream: Upstream, work: Path) -> Path:
    """Fetch the pinned commit and build what dest's parent should hold."""
    src = work / "src"
    src.mkdir()
    git("init", "--quiet", cwd=src)
    git("fetch", "--quiet", "--depth", "1", upstream.repo, upstream.sha, cwd=src)
    git("checkout", "--quiet", "FETCH_HEAD", cwd=src)

    origin = (src / upstream.path).resolve()
    if not origin.is_dir() or not origin.is_relative_to(src.resolve()):
        msg = f"[{upstream.name}] {upstream.path} is not a directory at {upstream.sha}"
        raise SyncError(msg)
    # A link could point outside the copied tree, or outside the repository.
    links = [p.relative_to(src).as_posix() for p in origin.rglob("*") if p.is_symlink()]
    if links:
        msg = f"[{upstream.name}] upstream contains symlinks: {', '.join(sorted(links))}"
        raise SyncError(msg)

    out = work / "out"
    shutil.copytree(origin, out / upstream.dest.name, ignore=shutil.ignore_patterns(".git"))
    license_file = src / "LICENSE"
    if license_file.is_file() and not license_file.is_symlink():
        shutil.copyfile(license_file, out / "LICENSE")
    (out / NOTICE).write_text(notice(upstream, out), encoding="utf-8")
    return out


def notice(upstream: Upstream, out: Path) -> str:
    """Return the text of UPSTREAM.md."""
    files = sorted(tree(out))
    lines = [
        f"# Upstream source of {upstream.name}",
        "",
        f"`scripts/sync-upstream.py` copied these files unchanged. Do not edit them by hand: "
        f"change the pin in `{CONFIG}` and sync again.",
        "",
        f"- Repository: <{upstream.repo}>",
        f"- Commit: `{upstream.sha}`",
        f"- Directory: `{upstream.path}`",
        "",
        f"## Files ({len(files)})",
        "",
        *(f"- `{name}`" for name in files),
    ]
    return "\n".join(lines) + "\n"


def tree(root: Path) -> dict[str, tuple[bytes, bool]]:
    """Map each file under root to its content and executable bit, without Python caches."""
    return {
        path.relative_to(root).as_posix(): (path.read_bytes(), bool(path.stat().st_mode & 0o100))
        for path in root.rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
    }


def differences(staged: Path, upstream: Upstream) -> list[str]:
    """Return one line per file that differs between the pin and the copy."""
    parent = upstream.dest.parent
    want = tree(staged)
    have = {f"{upstream.dest.name}/{k}": v for k, v in tree(upstream.dest).items()}
    # Beside dest, only the files this script writes are ours to compare.
    beside = tree(parent)
    have |= {name: beside[name] for name in ("LICENSE", NOTICE) if name in want and name in beside}
    return (
        [f"missing: {name}" for name in sorted(want.keys() - have.keys())]
        + [f"not upstream: {name}" for name in sorted(have.keys() - want.keys())]
        + [
            f"differs: {name}"
            for name in sorted(want.keys() & have.keys())
            if want[name] != have[name]
        ]
    )


def install(staged: Path, upstream: Upstream) -> None:
    """Replace dest and the files beside it with the staged tree."""
    dest = upstream.dest
    parent = dest.parent
    if dest.exists() and any(dest.iterdir()) and not (parent / NOTICE).is_file():
        msg = f"[{upstream.name}] {dest} has files this script did not write; move them first"
        raise SyncError(msg)
    parent.mkdir(parents=True, exist_ok=True)
    # Copy first, so that a failed copy leaves the old tree in place.
    with tempfile.TemporaryDirectory(prefix=".sync-", dir=parent) as tmp:
        new = Path(tmp) / "new"
        shutil.copytree(staged / dest.name, new)
        if dest.exists():
            dest.rename(Path(tmp) / "old")
        new.rename(dest)
    for name in ("LICENSE", NOTICE):
        if (staged / name).is_file():
            shutil.copyfile(staged / name, parent / name)


def run(root: Path, names: list[str], *, check: bool) -> int:
    """Sync or check the named entries, or all of them; return the exit status."""
    config = load_config(root)
    unknown = [name for name in names if name not in config]
    if unknown:
        msg = f"not in {CONFIG}: {', '.join(unknown)}"
        raise SyncError(msg)
    status = 0
    for name in names or config:
        upstream = config[name]
        with tempfile.TemporaryDirectory(prefix="sync-upstream-") as tmp:
            staged = stage(upstream, Path(tmp))
            if not check:
                install(staged, upstream)
                print(f"{name}: synced to {upstream.sha[:12]}; review the diff before committing")
                continue
            found = differences(staged, upstream)
        if found:
            status = 1
            print(f"{name}: differs from {upstream.sha[:12]}")
            print("\n".join(f"  {line}" for line in found))
        else:
            print(f"{name}: matches {upstream.sha[:12]}")
    return status


def main() -> int:
    """Parse arguments and run."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("names", nargs="*", metavar="name", help=f"entry in {CONFIG}; default all")
    parser.add_argument("--check", action="store_true", help="compare only; write nothing")
    args = parser.parse_args()
    try:
        return run(ROOT, args.names, check=args.check)
    except SyncError as exc:
        print(f"sync-upstream: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
