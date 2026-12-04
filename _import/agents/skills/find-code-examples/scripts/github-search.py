#!/usr/bin/env python3
"""github-search.py - find GitHub repositories that use a dependency.

Searches GitHub code for the dependency in each target language, groups the
hits by repository, and prints the most-starred repositories as JSON.

Auth: GitHub code search requires a token. The script uses GITHUB_TOKEN or
GH_TOKEN, or falls back to `gh auth token`.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.github.com"
TIMEOUT = 20


def get_token():
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        return token
    if shutil.which("gh"):
        result = subprocess.run(
            ["gh", "auth", "token"], capture_output=True, text=True, timeout=TIMEOUT
        )
        if result.returncode == 0:
            return result.stdout.strip()
    return None


def api_get(path, params, token):
    url = f"{API}{path}?{urllib.parse.urlencode(params)}"
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "find-code-examples-skill",
        },
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        return json.load(response)


def describe_error(exc):
    if isinstance(exc, urllib.error.HTTPError):
        if exc.code in (403, 429):
            reset = exc.headers.get("X-RateLimit-Reset", "unknown")
            return f"HTTP {exc.code} (rate limited? limit resets at epoch {reset})"
        return f"HTTP {exc.code} {exc.reason}"
    return str(exc)


def search_github(dependency, languages, limit, token):
    """Return up to `limit` repositories that use `dependency`."""
    repos = {}  # full_name -> {"lang": str, "files": [str]}
    errors = 0

    for lang in languages:
        query = f'"{dependency}" language:{lang} NOT is:fork'
        try:
            data = api_get(
                "/search/code", {"q": query, "per_page": 50}, token
            )
        except Exception as exc:  # network and API failures are reported, not fatal
            errors += 1
            print(f"error: code search for {lang}: {describe_error(exc)}", file=sys.stderr)
            continue
        for item in data.get("items", []):
            name = item["repository"]["full_name"]
            entry = repos.setdefault(name, {"lang": lang, "files": []})
            if len(entry["files"]) < 3:
                entry["files"].append(item["path"])

    results = []
    for name, meta in repos.items():
        try:
            info = api_get(f"/repos/{name}", {}, token)
        except Exception as exc:
            print(f"warning: skipping {name}: {describe_error(exc)}", file=sys.stderr)
            continue
        if info.get("archived") or info.get("fork"):
            continue
        results.append(
            {
                "full_name": info["full_name"],
                "html_url": info["html_url"],
                "description": info["description"],
                "stars": info["stargazers_count"],
                "forks": info["forks_count"],
                "pushed_at": info["pushed_at"],
                "language": info.get("language") or meta["lang"],
                "searched_as": meta["lang"],
                "matched_files": meta["files"],
            }
        )

    results.sort(key=lambda r: (r["stars"], r["pushed_at"]), reverse=True)
    return results[:limit], errors


def main():
    parser = argparse.ArgumentParser(
        description="Find GitHub repositories that use a dependency."
    )
    parser.add_argument("dependency", help="Package, SDK, or symbol to search for")
    parser.add_argument(
        "--lang",
        required=True,
        help='Comma-separated languages, e.g. "go,typescript"',
    )
    parser.add_argument("--limit", type=int, default=5, help="Maximum results (default 5)")
    args = parser.parse_args()

    languages = [x.strip() for x in args.lang.split(",") if x.strip()]
    if not languages:
        parser.error("--lang needs at least one language")

    token = get_token()
    if not token:
        print(
            "error: GitHub code search needs a token. Set GITHUB_TOKEN or run `gh auth login`.",
            file=sys.stderr,
        )
        return 2

    results, errors = search_github(args.dependency, languages, args.limit, token)
    print(json.dumps(results, indent=2))
    if not results:
        print("No examples found.", file=sys.stderr)
        return 1 if errors else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
