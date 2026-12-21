#!/usr/bin/env python3

"""Sync the Prime Directive block into every agent file.

Claude Code subagent files do not support includes, so shared constraints have
to be physically present in each file. This keeps prime-directive.md as the
single source of truth and injects its content between the marker pair in every
agent under the agents/ tree.

Usage:
    ./sync_prime_directive.py                 # sync ./agents (default)
    ./sync_prime_directive.py --check         # exit 1 if any file is stale
    ./sync_prime_directive.py -d ~/.claude/agents
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

SOURCE_NAME = "prime-directive.md"
START = "<!-- PRIME-DIRECTIVE:START -->"
END = "<!-- PRIME-DIRECTIVE:END -->"


def extract_block(source: Path) -> str:
    """Pull the canonical directive text from between the markers."""
    text = source.read_text(encoding="utf-8")
    try:
        body = text.split(START, 1)[1].split(END, 1)[0]
    except IndexError:
        sys.exit(f"error: {source} is missing the START/END marker pair")
    body = body.strip("\n")
    if not body:
        sys.exit(f"error: {source} has an empty directive block")
    return f"{START}\n{body}\n{END}"


def replace_block(text: str, block: str) -> str:
    """Return the text with its marked region replaced, leaving unmarked text alone."""
    if START not in text or END not in text:
        return text
    head, rest = text.split(START, 1)
    _, tail = rest.split(END, 1)
    return f"{head}{block}{tail}"


def inject(path: Path, block: str, *, check: bool = False) -> bool:
    """Replace the marked region in `path`. Returns True if the file changed."""
    text = path.read_text(encoding="utf-8")
    if START not in text or END not in text:
        print(f"  skip   {path.name}: no marker pair", file=sys.stderr)
        return False

    updated = replace_block(text, block)

    if updated == text:
        return False
    if not check:
        path.write_text(updated, encoding="utf-8")
    return True


def main() -> int:
    """Sync (or with --check, verify) the Prime Directive block in every agent file."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "-d",
        "--directory",
        type=Path,
        default=Path("agents"),
        help="agents directory (default: ./agents)",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="report drift without writing; exit 1 if any file is stale",
    )
    args = parser.parse_args()

    root: Path = args.directory
    if not root.is_dir():
        sys.exit(f"error: {root} is not a directory")

    source = root / SOURCE_NAME
    if not source.is_file():
        sys.exit(f"error: canonical source {source} not found")

    block = extract_block(source)
    targets = sorted(p for p in root.rglob("*.md") if p != source)
    if not targets:
        sys.exit(f"error: no agent files found under {root}")

    stale: list[Path] = []
    for path in targets:
        changed = inject(path, block, check=args.check)
        if changed:
            stale.append(path)
            print(f"  {'stale ' if args.check else 'synced'} {path.relative_to(root)}")

    verb = "stale" if args.check else "synced"
    print(f"\n{len(stale)} {verb}, {len(targets) - len(stale)} already current")
    return 1 if (args.check and stale) else 0


if __name__ == "__main__":
    raise SystemExit(main())
