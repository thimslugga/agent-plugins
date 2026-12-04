# /// script
# requires-python = ">=3.12"
# dependencies = ["httpx>=0.28,<1"]
# ///
"""Check that HTTPS URLs in markdown files are reachable.

Scans all .md files for HTTPS URLs, checks them with HEAD (fallback GET),
and reports broken or redirected links. Network-dependent — not wired into
the main build pipeline. Run on-demand or in scheduled CI.

Usage:
    uv run tools/validate_urls.py [--strict]

With --strict, 301 permanent redirects and 403 responses also fail.
"""

import argparse
import asyncio
import os
from pathlib import Path
import re
import sys
from urllib.parse import urldefrag, urlparse

import httpx

ROOT = Path(__file__).resolve().parent.parent
IGNORE_FILE = ROOT / ".url-check-ignore"

CONCURRENCY = 10
TIMEOUT = 10.0
RETRIES = 1

HTTP_MOVED_PERMANENTLY = 301
HTTP_BAD_REQUEST = 400
HTTP_FORBIDDEN = 403
HTTP_METHOD_NOT_ALLOWED = 405
HTTP_INTERNAL_SERVER_ERROR = 500

# Match HTTPS URLs in markdown (links, raw URLs, angle-bracket URLs)
URL_RE = re.compile(r"https://[^\s)<>\"'`\]]+")

RED = "\033[91m"
YELLOW = "\033[93m"
GREEN = "\033[92m"
DIM = "\033[2m"
BOLD = "\033[1m"
RESET = "\033[0m"

type UrlLocations = dict[str, list[tuple[Path, int]]]
# Fields: the URL, its status code, and an error or note.
type CheckResult = tuple[str, int | None, str | None]


def load_ignore_patterns() -> list[str]:
    """Load URL prefixes/patterns to skip from .url-check-ignore."""
    if not IGNORE_FILE.exists():
        return []
    return [
        stripped
        for line in IGNORE_FILE.read_text().splitlines()
        if (stripped := line.strip()) and not stripped.startswith("#")
    ]


def should_ignore(url: str, patterns: list[str]) -> bool:
    """Report whether the URL contains any of the ignore patterns."""
    return any(pattern in url for pattern in patterns)


def collect_urls() -> UrlLocations:
    """Scan all .md files and collect unique URLs with their locations."""
    url_locations: UrlLocations = {}

    for md_file in sorted(ROOT.rglob("*.md")):
        # Skip hidden dirs, node_modules, .git, .tmp
        parts = md_file.relative_to(ROOT).parts
        if any(p.startswith(".") or p == "node_modules" for p in parts):
            continue

        try:
            text = md_file.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue

        for i, line in enumerate(text.splitlines(), 1):
            for match in URL_RE.finditer(line):
                raw_url = match.group(0)
                # Strip trailing punctuation that's likely not part of the URL
                raw_url = raw_url.rstrip(".,;:!?)")
                # Strip fragment
                url, _ = urldefrag(raw_url)
                if url not in url_locations:
                    url_locations[url] = []
                url_locations[url].append((md_file, i))

    return url_locations


def _auth_headers(url: str, gh_token: str | None, gh_hosts: tuple[str, ...]) -> dict[str, str]:
    """Build request headers, with the token only when the URL is on a GitHub host."""
    # Only attach auth header for GitHub domains — never leak tokens to third parties
    req_headers: dict[str, str] = {}
    if gh_token:
        host = urlparse(url).hostname or ""
        if any(host == h or host.endswith("." + h) for h in gh_hosts):
            req_headers["Authorization"] = f"Bearer {gh_token}"
    return req_headers


async def _fetch(client: httpx.AsyncClient, url: str, headers: dict[str, str]) -> httpx.Response:
    """Request the URL with HEAD, falling back to GET."""
    # Try HEAD first
    resp = await client.head(url, headers=headers, follow_redirects=True, timeout=TIMEOUT)
    if (
        resp.status_code == HTTP_METHOD_NOT_ALLOWED
        or resp.status_code >= HTTP_INTERNAL_SERVER_ERROR
    ):
        # Server rejects HEAD or is erroring — try GET
        resp = await client.get(url, headers=headers, follow_redirects=True, timeout=TIMEOUT)
    return resp


def _redirect_note(resp: httpx.Response) -> str | None:
    """Describe a permanent redirect in the response's redirect history, if any."""
    for r in resp.history:
        if r.status_code == HTTP_MOVED_PERMANENTLY:
            return f"301 → {resp.url}"
    return None


async def check_url(
    client: httpx.AsyncClient,
    url: str,
    semaphore: asyncio.Semaphore,
    *,
    gh_token: str | None = None,
    gh_hosts: tuple[str, ...] = (),
) -> CheckResult:
    """Check a single URL. Returns (url, status_code, error_or_note)."""
    req_headers = _auth_headers(url, gh_token, gh_hosts)

    async with semaphore:
        for attempt in range(1 + RETRIES):
            try:
                resp = await _fetch(client, url, req_headers)
                redirect_note = _redirect_note(resp)
            except httpx.TimeoutException:
                if attempt < RETRIES:
                    await asyncio.sleep(1)
                    continue
                return (url, None, "timeout")
            except (httpx.ConnectError, httpx.ReadError, httpx.RemoteProtocolError) as e:
                if attempt < RETRIES:
                    await asyncio.sleep(1)
                    continue
                return (url, None, type(e).__name__)
            except Exception as e:  # ruff: ignore[blind-except] - report any failure as broken
                return (url, None, str(e))
            else:
                return (url, resp.status_code, redirect_note)

    return (url, None, "unreachable")


async def _check_all(urls: list[str]) -> list[CheckResult]:
    """Check the URLs concurrently and return the results in the same order."""
    # GitHub token for rate limit avoidance — ONLY sent to GitHub domains
    base_headers = {"User-Agent": "agent-plugins-url-checker/1.0"}
    gh_token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    gh_hosts = ("github.com", "api.github.com", "raw.githubusercontent.com")

    semaphore = asyncio.Semaphore(CONCURRENCY)

    async with httpx.AsyncClient(headers=base_headers) as client:
        tasks = [
            check_url(client, url, semaphore, gh_token=gh_token, gh_hosts=gh_hosts) for url in urls
        ]
        return await asyncio.gather(*tasks)


def _categorize(
    results: list[CheckResult], *, strict: bool
) -> tuple[list[CheckResult], list[CheckResult], int]:
    """Split the results into broken URLs, warnings, and a count of working URLs."""
    broken: list[CheckResult] = []
    warnings: list[CheckResult] = []
    ok_count = 0

    for url, status, note in results:
        if status is None or (status >= HTTP_BAD_REQUEST and status != HTTP_FORBIDDEN):
            broken.append((url, status, note))
        elif status == HTTP_FORBIDDEN:
            if strict:
                broken.append((url, status, note))
            else:
                warnings.append((url, status, "403 Forbidden (may be WAF/bot protection)"))
        elif note and note.startswith("301"):
            if strict:
                broken.append((url, status, note))
            else:
                warnings.append((url, status, note))
        else:
            ok_count += 1

    return broken, warnings, ok_count


def _first_location(locs: list[tuple[Path, int]]) -> str:
    """Format the first place a URL appears, noting how many more there are."""
    first_loc = locs[0]
    rel = first_loc[0].relative_to(ROOT)
    extra = f" (+{len(locs) - 1} more)" if len(locs) > 1 else ""
    return f"{rel}:{first_loc[1]}{extra}"


def _report_broken(broken: list[CheckResult], urls_to_check: UrlLocations) -> None:
    """Print the broken URLs, if any."""
    if not broken:
        return
    print(f"{RED}Broken URLs ({len(broken)}):{RESET}")
    for url, status, note in broken:
        status_str = str(status) if status else note or "error"
        print(f"  {RED}[{status_str}]{RESET} {url}")
        print(f"         {DIM}{_first_location(urls_to_check[url])}{RESET}")
    print()


def _report_warnings(warnings: list[CheckResult], urls_to_check: UrlLocations) -> None:
    """Print the URLs that work but deserve a look, if any."""
    if not warnings:
        return
    print(f"{YELLOW}Warnings ({len(warnings)}):{RESET}")
    for url, status, note in warnings:
        print(f"  {YELLOW}[{status}]{RESET} {url}")
        print(f"         {DIM}{note} — {_first_location(urls_to_check[url])}{RESET}")
    print()


async def main_async(strict: bool) -> int:
    """Check every URL found in the repository's markdown files and print a report.

    Args:
        strict: Also treat 301 permanent redirects and 403 responses as broken.

    Returns:
        1 if any URL is broken, otherwise 0.
    """
    ignore_patterns = load_ignore_patterns()
    url_locations = collect_urls()

    if not url_locations:
        print(f"{GREEN}No HTTPS URLs found in markdown files.{RESET}")
        return 0

    # Filter out ignored URLs
    urls_to_check = {
        url: locs for url, locs in url_locations.items() if not should_ignore(url, ignore_patterns)
    }
    ignored_count = len(url_locations) - len(urls_to_check)

    print(f"{BOLD}URL Liveness Check{RESET}")
    print(f"Found {len(url_locations)} unique URLs, checking {len(urls_to_check)}", end="")
    if ignored_count:
        print(f" ({ignored_count} ignored)", end="")
    print("\n")

    results = await _check_all(sorted(urls_to_check.keys()))
    broken, warnings, ok_count = _categorize(results, strict=strict)

    _report_broken(broken, urls_to_check)
    _report_warnings(warnings, urls_to_check)

    print(
        f"{BOLD}Summary:{RESET} {ok_count} ok, {len(warnings)} warnings,"
        f" {len(broken)} broken out of {len(urls_to_check)} checked"
    )

    return 1 if broken else 0


def main() -> int:
    """Run the check from the command line and return the exit code."""
    parser = argparse.ArgumentParser(
        description="Check that HTTPS URLs in markdown files are reachable."
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="also fail on 301 permanent redirects and 403 responses",
    )
    args = parser.parse_args()
    strict: bool = args.strict
    return asyncio.run(main_async(strict))


if __name__ == "__main__":
    sys.exit(main())
