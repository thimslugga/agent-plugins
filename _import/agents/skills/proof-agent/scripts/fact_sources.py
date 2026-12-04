"""Check existence against the public npm, PyPI, and GitHub APIs."""

from __future__ import annotations

from dataclasses import dataclass, field
from http import HTTPStatus
from http.client import HTTPException
import json
import re
from typing import TYPE_CHECKING
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import build_opener, HTTPRedirectHandler, Request

from packaging.specifiers import Specifier
from packaging.version import InvalidVersion

if TYPE_CHECKING:
    from collections.abc import Callable

    from fact_claims import Reference

NPM = "https://registry.npmjs.org"
PYPI = "https://pypi.org"
GITHUB = "https://api.github.com"
SHA = re.compile(r"[0-9a-fA-F]{40}")
MAX_RESPONSE_BYTES = 8 * 1024 * 1024


class NoRedirect(HTTPRedirectHandler):
    """Keep lookups on the official origin selected by the caller."""

    @staticmethod
    def redirect_request(*_args: object, **_kwargs: object) -> None:  # pyrefly: ignore[missing-override-decorator] - Python 3.10
        """Reject all redirects."""
        return


def fetch_json(url: str) -> tuple[int | None, object]:
    """Read bounded JSON over HTTPS and keep errors distinct from missing items."""
    if not url.startswith((f"{NPM}/", f"{PYPI}/", f"{GITHUB}/")):
        return None, None
    accept = "application/json"
    if url.startswith(f"{PYPI}/simple/"):
        accept = "application/vnd.pypi.simple.v1+json"
    request = Request(  # ruff: ignore[suspicious-url-open-usage] - fixed HTTPS origins, no redirects
        url, headers={"Accept": accept, "User-Agent": "proof-agent-fact-check"}
    )
    try:
        with build_opener(NoRedirect()).open(request, timeout=6) as response:
            body = response.read(MAX_RESPONSE_BYTES + 1)
            if len(body) > MAX_RESPONSE_BYTES:
                return None, None
            return response.status, json.loads(body)
    except HTTPError as error:
        return error.code, None
    except (HTTPException, OSError, ValueError):
        return None, None


@dataclass(slots=True)
class Probe:
    """Record the official URLs consulted for one reference."""

    fetch: Callable[[str], tuple[int | None, object]]
    urls: list[str] = field(default_factory=list)

    def get(self, url: str) -> tuple[int | None, object]:
        """Record a lookup even when the response comes from the run's cache."""
        self.urls.append(url)
        return self.fetch(url)


def check_reference(reference: Reference, probe: Probe) -> tuple[str, str]:
    """Check an exact package version or a remote Actions reference."""
    if reference.kind == "npm":
        return npm_version(reference, probe)
    if reference.kind == "pypi":
        return pypi_version(reference, probe)
    return github_reference(reference, probe)


def npm_version(reference: Reference, probe: Probe) -> tuple[str, str]:
    """Confirm a version exists for a public npm package."""
    package = f"{NPM}/{quote(reference.name, safe='@')}"
    status, data = probe.get(f"{package}/{quote(reference.version, safe='')}")
    version = data.get("version") if isinstance(data, dict) else None
    if status == HTTPStatus.OK and version == reference.version:
        return "verified", "npm returned metadata for this version."
    if status == HTTPStatus.NOT_FOUND:
        package_status, metadata = probe.get(package)
        if package_status == HTTPStatus.OK and isinstance(metadata, dict):
            return "failed", "This public npm package has no matching version endpoint."
    return "unverified", "The public npm API did not confirm this version."


def pypi_version(reference: Reference, probe: Probe) -> tuple[str, str]:
    """Use PyPI's version list and PEP 440 equality for an exact requirement."""
    status, data = probe.get(f"{PYPI}/simple/{quote(reference.name, safe='')}/")
    versions = data.get("versions") if isinstance(data, dict) else None
    if status != HTTPStatus.OK or not isinstance(versions, list):
        return "unverified", "The public PyPI index did not return a project version list."
    specifier = Specifier(f"=={reference.version}")
    try:
        if any(isinstance(version, str) and specifier.contains(version) for version in versions):
            return "verified", "PyPI lists a release matching this exact requirement."
    except InvalidVersion:
        return "unverified", "PyPI returned a version that could not be interpreted."
    if any(not isinstance(version, str) for version in versions):
        return "unverified", "PyPI returned an unexpected version list."
    return "failed", "The public PyPI project has no matching release."


def github_reference(reference: Reference, probe: Probe) -> tuple[str, str]:
    """Resolve the selected ref and confirm the action or workflow exists there."""
    owner, repo, *path = reference.name.split("/")
    project = f"{GITHUB}/repos/{quote(owner, safe='')}/{quote(repo, safe='')}"
    status, sha = github_commit(project, reference.version, probe)
    if sha is not None:
        return github_file(project, "/".join(path), sha=sha, kind=reference.kind, probe=probe)
    if status == HTTPStatus.NOT_FOUND:
        project_status, metadata = probe.get(project)
        if project_status == HTTPStatus.OK and isinstance(metadata, dict):
            return "failed", "GitHub could not find this ref in the public repository."
    return "unverified", "GitHub did not confirm the ref or repository's public availability."


def github_commit(project: str, version: str, probe: Probe) -> tuple[int | None, str | None]:
    """Resolve a SHA directly or a named ref with GitHub Actions' tag precedence."""
    names = (version,) if SHA.fullmatch(version) else (f"tags/{version}", f"heads/{version}")
    for name in names:
        status, data = probe.get(f"{project}/commits/{quote(name, safe='')}")
        if status == HTTPStatus.NOT_FOUND:
            continue
        sha = data.get("sha") if isinstance(data, dict) else None
        if status == HTTPStatus.OK and isinstance(sha, str) and SHA.fullmatch(sha):
            return status, sha
        return status, None
    return HTTPStatus.NOT_FOUND, None


def github_file(project: str, path: str, *, sha: str, kind: str, probe: Probe) -> tuple[str, str]:
    """Confirm a workflow file or an action metadata file at an immutable commit."""
    files: tuple[str, ...]
    if kind == "workflow":
        files = (path,)
    else:
        prefix = f"{path}/" if path else ""
        files = (f"{prefix}action.yml", f"{prefix}action.yaml")
    statuses = set()
    for name in files:
        url = f"{project}/contents/{quote(name, safe='/')}?{urlencode({'ref': sha})}"
        status, data = probe.get(url)
        if status == HTTPStatus.OK and isinstance(data, dict) and data.get("type") == "file":
            return "verified", f"GitHub returned {name} at commit {sha}."
        statuses.add(status)
    if statuses == {HTTPStatus.NOT_FOUND}:
        return "failed", f"GitHub found commit {sha} but no action metadata or workflow file."
    return "unverified", "GitHub did not confirm the action metadata or workflow file."
