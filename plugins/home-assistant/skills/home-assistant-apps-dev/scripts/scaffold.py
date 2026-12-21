#!/usr/bin/env python3
"""Scaffold a Home Assistant OS app repository or app from the skill's templates.

Usage (from any directory):
  scaffold.py repo REPO_DIR --name NAME --url URL [--maintainer TEXT]
  scaffold.py app REPO_DIR SLUG --name NAME --description TEXT
                  [--url URL] [--ingress] [--upstream-port N] [--ingress-port N]

Never overwrites: an existing target file or app folder is an error.
Prints a JSON summary to stdout: created files and the CHANGEME spots left.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path
import re
import shutil
import sys
from typing import Any
import urllib.parse

ASSETS = Path(__file__).resolve().parent.parent / "assets"
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_]*$")


def fail(message: str) -> None:
    print(f"error: {message}", file=sys.stderr)
    sys.exit(2)


def render(text: str, tokens: dict[str, str]) -> str:
    for key, value in tokens.items():
        text = text.replace(key, value)
    return text


def copy_tree(src: Path, dst_root: Path, tokens: dict[str, str]) -> list[Path]:
    """Copy src into dst_root, replacing tokens in paths and file contents."""
    created: list[Path] = []
    for path in sorted(src.rglob("*")):
        if path.is_dir():
            continue
        rel = Path(render(str(path.relative_to(src)), tokens))
        target = dst_root / rel
        if target.exists():
            fail(f"refusing to overwrite {target}")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(render(path.read_text(), tokens))
        shutil.copymode(path, target)
        created.append(target)
    return created


def changeme(paths: list[Path]) -> list[str]:
    spots = []
    for path in paths:
        for number, line in enumerate(path.read_text().splitlines(), start=1):
            if "CHANGEME" in line:
                spots.append(f"{path}:{number}")
    return spots


def cmd_repo(args: argparse.Namespace) -> dict[str, Any]:
    root = Path(args.repo_dir)
    root.mkdir(parents=True, exist_ok=True)
    for name in ("repository.yaml", "repository.yml", "repository.json"):
        if (root / name).exists():
            fail(f"{root / name} already exists")
    tokens = {
        "__REPO_NAME__": args.name,
        "__REPO_URL_ENCODED__": urllib.parse.quote(args.url, safe=""),
        "__REPO_URL__": args.url,
        "__MAINTAINER__": args.maintainer or "CHANGEME",
    }
    created = copy_tree(ASSETS / "repository", root, tokens)
    return {"created": [str(p) for p in created], "changeme": changeme(created)}


def repo_url(root: Path) -> str | None:
    config = root / "repository.yaml"
    if not config.exists():
        return None
    match = re.search(r"^url:\s*\"?([^\"\n]+)\"?\s*$", config.read_text(), re.MULTILINE)
    return match.group(1).rstrip("/") if match else None


def add_ingress(app: Path, args: argparse.Namespace, tokens: dict[str, str]) -> list[Path]:
    created = copy_tree(ASSETS / "ingress", app, tokens)
    config = app / "config.yaml"
    text = config.read_text()
    block = f"ingress: true\ningress_port: {args.ingress_port}\npanel_icon: mdi:application\n"
    config.write_text(text.replace("options:\n", block + "options:\n", 1))
    dockerfile = app / "Dockerfile"
    copy_line = "# s6-overlay services and other files for the image\nCOPY rootfs /\n"
    text = dockerfile.read_text()
    if copy_line not in text:
        fail(f"cannot find the COPY rootfs block in {dockerfile}")
    nginx = "# nginx serves the ingress port to the Supervisor only\nRUN apk add --no-cache nginx\n\n"
    dockerfile.write_text(text.replace(copy_line, nginx + copy_line, 1))
    return created


def cmd_app(args: argparse.Namespace) -> dict[str, Any]:
    root = Path(args.repo_dir)
    if not SLUG_RE.match(args.slug):
        fail("slug must be lowercase letters, digits and underscores, starting with a letter or digit")
    app = root / args.slug
    if app.exists():
        fail(f"{app} already exists")
    base = repo_url(root)
    url = args.url or (f"{base}/tree/main/{args.slug}" if base else "CHANGEME")
    tokens = {
        "__SLUG__": args.slug,
        "__NAME__": args.name,
        "__DESCRIPTION__": args.description,
        "__URL__": url,
        "__DATE__": dt.date.today().isoformat(),
        "__INGRESS_PORT__": str(args.ingress_port),
        "__UPSTREAM_PORT__": str(args.upstream_port),
    }
    created = copy_tree(ASSETS / "app", app, tokens)
    if args.ingress:
        created += add_ingress(app, args, tokens)
    return {
        "app": str(app),
        "created": [str(p) for p in created],
        "changeme": changeme(created),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)

    repo = sub.add_parser("repo", help="create repository.yaml, README.md and .gitattributes")
    repo.add_argument("repo_dir")
    repo.add_argument("--name", required=True, help="repository name shown in the app store")
    repo.add_argument("--url", required=True, help="Git URL users add, like https://github.com/me/my-apps")
    repo.add_argument("--maintainer", help='like "Jane Doe <jane@example.com>"')
    repo.set_defaults(func=cmd_repo)

    app = sub.add_parser("app", help="create an app folder with s6-overlay services")
    app.add_argument("repo_dir")
    app.add_argument("slug", help="app slug and folder name, like my_app")
    app.add_argument("--name", required=True)
    app.add_argument("--description", required=True)
    app.add_argument("--url", help="app homepage; default: repository url + /tree/main/<slug>")
    app.add_argument("--ingress", action="store_true", help="add nginx on the ingress port")
    app.add_argument("--ingress-port", type=int, default=8099)
    app.add_argument("--upstream-port", type=int, default=8080, help="app web server port on 127.0.0.1")
    app.set_defaults(func=cmd_app)

    args = parser.parse_args()
    print(json.dumps(args.func(args), indent=2))


if __name__ == "__main__":
    main()
