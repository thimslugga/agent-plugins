#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["packaging>=24", "pyyaml>=6"]
# ///

"""Collect public-source fact checks for a Proof Agent Git scope."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime
from functools import cache
import json
from os import fsdecode
import stat
import sys
from typing import TYPE_CHECKING

from fact_claims import declarations, manifest_kind
from fact_sources import check_reference, fetch_json, Probe
from proof import add_scope_arguments, capture_packet, git, resolve_scope, untracked_paths
from yaml import YAMLError

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from fact_claims import Declaration, Reference
    from proof import GitScope


@dataclass(frozen=True, slots=True)
class ChangedManifest:
    """A manifest location and the snapshot from which to read it."""

    path: str
    revision: str | None
    location: str


def changed_paths(scope: GitScope, *comparison: str) -> list[str]:
    """Read NUL-delimited added, modified, or type-changed paths in scope."""
    names = git(
        "diff",
        "--name-only",
        "-z",
        "--no-relative",
        "--no-renames",
        "--diff-filter=AMT",
        *comparison,
        "--",
        *scope.paths,
        cwd=scope.root,
    )
    return [fsdecode(name) for name in names.split(b"\0")[:-1]]


def changed_manifests(scope: GitScope) -> Iterator[ChangedManifest]:
    """Prefer working-tree locations and include references unique to the index."""
    if scope.head is not None:
        for path in changed_paths(scope, scope.base, scope.head):
            yield ChangedManifest(path, scope.head, "commit")
        return

    worktree = {*changed_paths(scope, scope.base), *untracked_paths(scope)}
    for path in sorted(worktree):
        yield ChangedManifest(path, None, "working tree")
    for path in changed_paths(scope, "--cached", scope.base):
        yield ChangedManifest(path, "", "index")


def git_blob(scope: GitScope, path: str, revision: str) -> bytes | None:
    """Read a regular Git blob from a commit or the index."""
    command = ("ls-tree", "-z", revision) if revision else ("ls-files", "--stage", "-z")
    entry = git(*command, "--", path, cwd=scope.root)
    if not entry.startswith(b"100"):
        return None
    fields = entry.partition(b"\t")[0].split()
    object_id = (fields[2] if revision else fields[1]).decode()
    return git("cat-file", "blob", object_id, cwd=scope.root)


def current_blob(scope: GitScope, manifest: ChangedManifest) -> bytes:
    """Read the reviewed file from Git or from a regular working-tree path."""
    if manifest.revision is not None:
        content = git_blob(scope, manifest.path, manifest.revision)
        if content is not None:
            return content
    else:
        path = scope.root / manifest.path
        if stat.S_ISREG(path.lstat().st_mode) and path.resolve() == path:
            return path.read_bytes()
    msg = "The manifest is not a regular file at its reviewed path."
    raise ValueError(msg)


def new_declarations(scope: GitScope, manifest: ChangedManifest) -> list[Declaration]:
    """Compare declarations by identity so moved or reformatted pins are ignored."""
    kind = manifest_kind(manifest.path)
    if kind is None:
        return []
    baseline = git_blob(scope, manifest.path, scope.base)
    original = {item.reference for item in declarations(kind, baseline)} if baseline else set()
    return [
        item
        for item in declarations(kind, current_blob(scope, manifest))
        if item.reference not in original
    ]


def manifest_checks(
    scope: GitScope, fetch: Callable[[str], tuple[int | None, object]]
) -> Iterator[dict[str, object]]:
    """Collect verifiable new references and note incomplete manifest coverage."""
    seen: set[tuple[str, Reference]] = set()
    for manifest in changed_manifests(scope):
        try:
            items = new_declarations(scope, manifest)
        except (OSError, ValueError, YAMLError, RecursionError):
            yield {
                "criterion": f"Read declarations in {manifest.path}",
                "path": manifest.path,
                "snapshot": manifest.location,
                "status": "unverified",
                "evidence": "A manifest version could not be read or parsed.",
                "sources": [],
            }
            continue
        for item in items:
            key = (manifest.path, item.reference)
            if key not in seen:
                seen.add(key)
                yield fact_check(manifest, item, fetch)


def fact_check(
    manifest: ChangedManifest,
    declaration: Declaration,
    fetch: Callable[[str], tuple[int | None, object]],
) -> dict[str, object]:
    """Return one location, result, and its source URLs."""
    reference = declaration.reference
    probe = Probe(fetch)
    status, evidence = check_reference(reference, probe)
    return {
        "criterion": f"Confirm {reference} exists",
        "path": manifest.path,
        "line": declaration.line,
        "snapshot": manifest.location,
        "kind": reference.kind,
        "reference": str(reference),
        "status": status,
        "sources": probe.urls,
        "evidence": evidence,
    }


def collect_facts(args: argparse.Namespace) -> dict[str, object]:
    """Bind saved lookup results to the reviewed snapshot and original request."""
    scope = resolve_scope(args)
    review_id = capture_packet(args.request, scope).review_id
    checks = list(manifest_checks(scope, cache(fetch_json)))
    if capture_packet(args.request, resolve_scope(args)).review_id != review_id:
        msg = "The review scope or request changed during fact collection. Run it again."
        raise ValueError(msg)
    return {
        "base_review_id": review_id,
        "checked_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "checks": checks,
    }


def main() -> int:
    """Write a fact report for the selected Git scope."""
    parser = argparse.ArgumentParser(description=__doc__)
    add_scope_arguments(parser)
    args = parser.parse_args()

    try:
        facts = collect_facts(args)
    except (OSError, ValueError) as error:
        print(f"proof-agent fact check: {error}", file=sys.stderr)
        return 2
    print(json.dumps(facts, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
