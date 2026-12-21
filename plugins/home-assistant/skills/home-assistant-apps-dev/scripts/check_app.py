#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6"]
# ///
"""Check Home Assistant OS apps and app repositories against current app docs.

Usage:
  uv run --script check_app.py PATH [PATH ...] [--json] [--strict]

PATH is a repository root (has repository.yaml) or an app folder (has
config.yaml). A repository root also checks every app in it.

Exit status: 0 when there are no errors (warnings allowed, unless --strict),
1 when there are errors, 2 on bad usage.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import re
import sys
from typing import Any

import yaml

ARCHES = {"aarch64", "amd64"}
DEPRECATED_ARCHES = {"armhf", "armv7", "i386"}
STARTUP = {"initialize", "system", "services", "application", "once"}
BOOT = {"auto", "manual", "manual_only"}
DEPRECATED_KEYS = {
    "advanced": "ignored by the Supervisor",
    "codenotary": "ignored by the Supervisor",
    "snapshot": "use backup",
    "snapshot_pre": "use backup_pre",
    "snapshot_post": "use backup_post",
    "snapshot_exclude": "use backup_exclude",
    "auto_uart": "use uart",
}
MAP_TYPES = {
    "homeassistant_config",
    "app_config",
    "all_app_configs",
    "local_apps",
    "ssl",
    "share",
    "media",
    "backup",
    "data",
}
OLD_MAP_TYPES = {
    "addons": "local_apps",
    "all_addon_configs": "all_app_configs",
    "addon_config": "app_config",
    "config": "homeassistant_config",
}
SLUG_RE = re.compile(r"^[A-Za-z0-9_.-]+$")
WATCHDOG_RE = re.compile(r"^(https?|tcp|\[PROTO:\w+\])://\[HOST\]:\[PORT:\d+\]")
S6_BUILTINS = {"base", "legacy-cont-init", "legacy-services", "fix-attrs", "user", "user2"}
CONFIG_NAMES = ("config.yaml", "config.yml", "config.json")
REPO_NAMES = ("repository.yaml", "repository.yml", "repository.json")


@dataclass
class Finding:
    level: str  # error | warning
    path: str
    message: str


class Checker:
    def __init__(self) -> None:
        self.findings: list[Finding] = []

    def error(self, path: Path, message: str) -> None:
        self.findings.append(Finding("error", str(path), message))

    def warn(self, path: Path, message: str) -> None:
        self.findings.append(Finding("warning", str(path), message))

    # ------------------------------------------------------------------ repo
    def check_repo(self, root: Path) -> None:
        repo_file = next((root / n for n in REPO_NAMES if (root / n).exists()), None)
        if repo_file is None:
            self.error(root, "no repository.yaml: the Supervisor does not load the repository")
        else:
            data = load(repo_file, self)
            if isinstance(data, dict):
                if not data.get("name"):
                    self.error(repo_file, "repository needs a 'name'")
            elif data is not None:
                self.error(repo_file, "repository file must be a mapping")
        apps = find_apps(root)
        if not apps:
            self.warn(root, "no app folders found (no config.yaml outside hidden and rootfs folders)")
        slugs: dict[str, Path] = {}
        for app in apps:
            slug = self.check_app(app)
            if slug:
                if slug in slugs:
                    self.error(app, f"slug '{slug}' also used by {slugs[slug]}")
                slugs[slug] = app

    # ------------------------------------------------------------------- app
    def check_app(self, app: Path) -> str | None:
        config_file = next((app / n for n in CONFIG_NAMES if (app / n).exists()), None)
        if config_file is None:
            self.error(app, "no config.yaml")
            return None
        config = load(config_file, self)
        if not isinstance(config, dict):
            self.error(config_file, "config must be a mapping")
            return None
        self.check_config(app, config_file, config)
        uses_s6 = self.check_dockerfile(app, config) or (app / "rootfs/etc/s6-overlay").is_dir()
        if uses_s6 and config.get("init", True) is not False:
            self.error(config_file, "set 'init: false': s6-overlay must be PID 1 ('can only run as pid 1')")
        if uses_s6 and config.get("host_pid"):
            self.error(config_file, "'host_pid: true' does not work with s6-overlay")
        self.check_s6(app)
        self.check_scripts(app)
        self.check_translations(app, config)
        self.check_docs(app)
        self.check_ingress(app, config)
        if (app / "build.yaml").exists() or (app / "build.json").exists():
            self.warn(
                app / "build.yaml",
                "build.yaml is deprecated: set 'ARG BUILD_FROM=<image>' in the Dockerfile and delete it",
            )
        return config.get("slug") if isinstance(config.get("slug"), str) else None

    def check_config(self, app: Path, path: Path, c: dict[str, Any]) -> None:
        for key in ("name", "version", "slug", "description", "arch"):
            if key not in c or c[key] in (None, "", []):
                self.error(path, f"required key '{key}' is missing or empty")
        if "version" in c and not isinstance(c["version"], str):
            self.error(path, f"quote 'version' ({c['version']!r} is not a string; 1.10 would read as 1.1)")
        slug = c.get("slug")
        if isinstance(slug, str):
            if not SLUG_RE.match(slug):
                self.error(path, f"slug '{slug}' may only use letters, digits, '-', '_' and '.'")
            if slug != app.name:
                self.warn(path, f"slug '{slug}' differs from folder name '{app.name}'")
        arch = c.get("arch") or []
        if isinstance(arch, list):
            for a in arch:
                if a in DEPRECATED_ARCHES:
                    self.warn(path, f"arch '{a}' is deprecated; current base images build only aarch64 and amd64")
                elif a not in ARCHES:
                    self.error(path, f"unknown arch '{a}'")
        else:
            self.error(path, "'arch' must be a list")
        if c.get("startup") in ("before", "after"):
            self.warn(path, f"'startup: {c['startup']}' is deprecated: use services or application")
        elif "startup" in c and c["startup"] not in STARTUP:
            self.error(path, f"unknown startup '{c['startup']}'")
        if "boot" in c and c["boot"] not in BOOT:
            self.error(path, f"unknown boot '{c['boot']}'")
        for key, hint in DEPRECATED_KEYS.items():
            if key in c:
                self.warn(path, f"'{key}' is deprecated: {hint}")
        if "ports_description" in c:
            self.warn(path, "prefer translations/<lang>.yaml 'network:' over ports_description")
        for entry in c.get("map") or []:
            kind = entry.get("type") if isinstance(entry, dict) else str(entry).split(":")[0]
            if kind in OLD_MAP_TYPES:
                self.warn(path, f"map type '{kind}' is an old name: use '{OLD_MAP_TYPES[kind]}'")
            elif kind not in MAP_TYPES:
                self.error(path, f"unknown map type '{kind}'")
            if isinstance(entry, str):
                self.warn(
                    path, f"map entry '{entry}' uses the old short form: use '- type: {OLD_MAP_TYPES.get(kind, kind)}'"
                )
        if c.get("watchdog") and not WATCHDOG_RE.match(str(c["watchdog"])):
            self.error(path, f"watchdog '{c['watchdog']}' does not match proto://[HOST]:[PORT:n]")
        if c.get("full_access") and any(c.get(k) for k in ("devices", "uart", "usb", "gpio")):
            self.warn(path, "full_access makes devices/uart/usb/gpio pointless; they are ignored")
        if c.get("uart") or c.get("usb"):
            self.warn(path, "uart/usb map whole device classes: prefer a 'device(subsystem=...)' option or 'devices'")
        if c.get("apparmor") is False:
            self.warn(path, "'apparmor: false' lowers the security rating")
        if c.get("hassio_role") in ("manager", "admin"):
            self.warn(
                path, f"hassio_role '{c['hassio_role']}' lowers the security rating; use the lowest role that works"
            )
        if c.get("ingress_port") == 0 and any(
            62000 <= int(str(k).split("/")[0]) <= 65500 for k in (c.get("ports") or {})
        ):
            self.error(path, "with ingress_port 0, ports 62000-65500 must not be mapped")
        self.check_options(path, c)
        if c.get("image") and (app / "Dockerfile").exists():
            self.warn(path, "'image' is set: the Supervisor pulls it and ignores local Dockerfile changes")

    def check_options(self, path: Path, c: dict[str, Any]) -> None:
        options = c.get("options") or {}
        schema = c.get("schema")
        if schema is False:
            return
        schema = schema or {}
        if not isinstance(options, dict) or not isinstance(schema, dict):
            self.error(path, "'options' and 'schema' must be mappings")
            return
        for key in options:
            if key not in schema:
                self.error(path, f"option '{key}' has no schema entry")
        for key, kind in schema.items():
            optional = isinstance(kind, str) and kind.endswith("?")
            if optional and key in options:
                self.warn(path, f"optional option '{key}' has a default: leave optional options out of 'options'")

    def check_dockerfile(self, app: Path, c: dict[str, Any]) -> bool:
        """Return True when the image uses s6-overlay (HA base images)."""
        dockerfiles = sorted(app.glob("Dockerfile*"))
        if not dockerfiles:
            if not c.get("image"):
                self.error(app, "no Dockerfile and no 'image': nothing to build or pull")
            return True
        uses_s6 = False
        for df in dockerfiles:
            text = df.read_text()
            lines = [ln.strip() for ln in text.splitlines()]
            from_lines = [ln for ln in lines if ln.upper().startswith("FROM ")]
            if any("${BUILD_FROM}" in ln or "$BUILD_FROM" in ln for ln in from_lines):
                default = re.search(r"^ARG\s+BUILD_FROM=(\S+)", text, re.MULTILINE)
                if not default:
                    self.error(
                        df,
                        "'FROM ${BUILD_FROM}' needs 'ARG BUILD_FROM=<image>': Supervisor 2026.04+ no longer passes it",
                    )
                image = default.group(1) if default else ""
            else:
                image = from_lines[0].split()[1] if from_lines else ""
            if "home-assistant/" in image or "hassio-addons/" in image:
                uses_s6 = True
            if image.endswith(":latest") or (image and ":" not in image.split("/")[-1]):
                self.warn(df, f"pin the base image tag (got '{image}')")
            if re.search(r"ghcr\.io/home-assistant/(aarch64|amd64|armv7|armhf|i386)-base", text):
                self.warn(df, "per-arch base images are legacy: use ghcr.io/home-assistant/base:<alpine>")
            if any(ln.upper().startswith("ENTRYPOINT") for ln in lines):
                self.error(df, "do not set ENTRYPOINT: the base image's /init (s6-overlay) must stay")
            has_cmd = any(ln.upper().startswith("CMD") for ln in lines)
            has_services = (app / "rootfs/etc/s6-overlay/s6-rc.d").is_dir() or (app / "rootfs/etc/services.d").is_dir()
            if uses_s6 and not has_cmd and not has_services:
                self.error(df, "no CMD and no s6 services: the app starts nothing")
            if (app / "rootfs").is_dir() and not re.search(r"^COPY\s+rootfs\s+/", text, re.MULTILINE):
                self.warn(df, "rootfs/ exists but the Dockerfile has no 'COPY rootfs /'")
        return uses_s6

    def check_s6(self, app: Path) -> None:
        rc = app / "rootfs/etc/s6-overlay/s6-rc.d"
        if not rc.is_dir():
            return
        services = {p.name: p for p in rc.iterdir() if p.is_dir()}
        bundle = app / "rootfs/etc/s6-overlay/user-bundles.d/user/contents.d"
        in_bundle = {p.name for p in bundle.iterdir()} if bundle.is_dir() else set()
        in_bundle |= (
            {p.name for p in (rc / "user/contents.d").glob("*")} if (rc / "user/contents.d").is_dir() else set()
        )
        for name, svc in services.items():
            if name == "user":
                continue
            type_file = svc / "type"
            kind = type_file.read_text().strip() if type_file.exists() else ""
            if kind not in ("oneshot", "longrun", "bundle"):
                self.error(svc, "needs a 'type' file with oneshot, longrun or bundle")
                continue
            if kind == "longrun" and not (svc / "run").exists():
                self.error(svc, "longrun needs a 'run' script")
            if kind == "oneshot":
                up = svc / "up"
                if not up.exists():
                    self.error(svc, "oneshot needs an 'up' file")
                else:
                    up_lines = [ln for ln in up.read_text().splitlines() if ln.strip()]
                    if len(up_lines) != 1:
                        self.error(up, "'up' holds one command line (execline), not a script; point it at a script")
                    elif up_lines[0].startswith("#!"):
                        self.error(up, "'up' is not a script: put the script in its own file and point 'up' at it")
                    else:
                        target = up_lines[0].split()[0]
                        local = app / "rootfs" / target.lstrip("/")
                        if target.startswith("/etc/") and not local.exists():
                            self.error(up, f"'up' points at {target}, which is not in rootfs")
            if name not in in_bundle:
                self.error(svc, "not in user-bundles.d/user/contents.d: s6 never starts it")
            deps = svc / "dependencies.d"
            dep_names = {p.name for p in deps.iterdir()} if deps.is_dir() else set()
            for dep in dep_names:
                if dep not in services and dep not in S6_BUILTINS:
                    self.error(deps / dep, f"depends on unknown service '{dep}'")
            if not reaches_base(name, services):
                self.error(svc, "does not depend on 'base' directly or through another service")

    def check_scripts(self, app: Path) -> None:
        rootfs = app / "rootfs"
        if not rootfs.is_dir():
            return
        for path in rootfs.rglob("*"):
            if not path.is_file():
                continue
            try:
                raw = path.read_bytes()
            except OSError:
                continue
            if not raw.startswith(b"#!"):
                if path.name in ("run", "finish") and "s6-rc.d" in path.parts:
                    self.error(path, "s6 scripts need a shebang, like '#!/command/with-contenv bashio'")
                continue
            if b"\r\n" in raw:
                self.error(path, "CRLF line endings: the script fails to start; save with LF")
            if path.name != "up" and not os.access(path, os.X_OK):
                self.error(path, "not executable: s6-overlay v3 executes scripts (chmod +x, keep the mode in Git)")
            first = raw.split(b"\n", 1)[0].decode(errors="replace")
            body = raw.decode(errors="replace")
            if "with-contenv" not in first and re.search(
                r"bashio::(config|app|api|services|supervisor|core|host)\b", body
            ):
                self.error(
                    path,
                    "calls the Supervisor API through bashio without with-contenv: no SUPERVISOR_TOKEN, so it fails",
                )
            if first.startswith("#!/usr/bin/with-contenv"):
                self.warn(
                    path, "use '#!/command/with-contenv' (s6-overlay v3 path); /usr/bin works only through compat links"
                )
            if re.search(r"bashio::(addon|addons)\b", body):
                self.warn(path, "bashio::addon.* names are deprecated aliases: use bashio::app.*")

    def check_translations(self, app: Path, c: dict[str, Any]) -> None:
        en = next(
            (app / "translations" / n for n in ("en.yaml", "en.yml", "en.json") if (app / "translations" / n).exists()),
            None,
        )
        schema: dict[str, Any] = c["schema"] if isinstance(c.get("schema"), dict) else {}
        ports = c.get("ports") or {}
        if en is None:
            if schema or ports:
                self.warn(app, "no translations/en.yaml: the Configuration tab shows raw option keys and ports")
            return
        data = load(en, self)
        if not isinstance(data, dict):
            self.error(en, "translation file must be a mapping")
            return
        conf = data.get("configuration") or {}
        net = data.get("network") or {}
        for key in schema:
            entry = conf.get(key)
            if not isinstance(entry, dict) or not entry.get("name"):
                self.warn(en, f"option '{key}' has no translated 'name'")
        for key in conf:
            if key not in schema:
                self.warn(en, f"translation for '{key}', which is not in the schema")
        for port in ports:
            if port not in net:
                self.warn(en, f"port '{port}' has no 'network' description")

    def check_docs(self, app: Path) -> None:
        for name, why in (
            ("README.md", "app store introduction"),
            ("DOCS.md", "Documentation tab"),
            ("CHANGELOG.md", "update notes"),
        ):
            if not (app / name).exists():
                self.warn(app, f"no {name} ({why})")
        for path in [app / n for n in ("README.md", "DOCS.md", "CHANGELOG.md", "config.yaml", "Dockerfile")]:
            if path.exists() and "CHANGEME" in path.read_text():
                self.warn(path, "template placeholder CHANGEME left")
        for path in (app / "rootfs").rglob("*") if (app / "rootfs").is_dir() else []:
            if path.is_file() and b"CHANGEME" in path.read_bytes():
                self.warn(path, "template placeholder CHANGEME left")

    def check_ingress(self, app: Path, c: dict[str, Any]) -> None:
        if not c.get("ingress"):
            return
        rootfs = app / "rootfs"
        texts = [p.read_text(errors="replace") for p in rootfs.rglob("*") if p.is_file()] if rootfs.is_dir() else []
        if not any("172.30.32.2" in t for t in texts):
            self.warn(
                app, "ingress is on, but nothing in rootfs restricts clients to 172.30.32.2 (the docs require it)"
            )
        if c.get("webui"):
            self.warn(app, "with ingress, 'webui' is usually not needed")


def reaches_base(name: str, services: dict[str, Path], seen: set[str] | None = None) -> bool:
    seen = seen or set()
    if name in seen:
        return False
    seen.add(name)
    deps = services[name] / "dependencies.d"
    for dep in (p.name for p in deps.iterdir()) if deps.is_dir() else []:
        if dep in S6_BUILTINS:
            return True
        if dep in services and reaches_base(dep, services, seen):
            return True
    return False


def load(path: Path, checker: Checker):
    try:
        text = path.read_text()
        return json.loads(text) if path.suffix == ".json" else yaml.safe_load(text)
    except (OSError, ValueError, yaml.YAMLError) as exc:
        checker.error(path, f"cannot parse: {exc}")
        return None


def find_apps(root: Path) -> list[Path]:
    apps = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not d.startswith(".") and d != "rootfs"]
        if any(n in filenames for n in CONFIG_NAMES) and Path(dirpath) != root:
            apps.append(Path(dirpath))
    return sorted(apps)


def main() -> None:
    parser = argparse.ArgumentParser(description="Check HA OS apps and app repositories.")
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--json", action="store_true", help="print findings as JSON")
    parser.add_argument("--strict", action="store_true", help="exit 1 on warnings too")
    args = parser.parse_args()

    checker = Checker()
    for path in args.paths:
        if not path.is_dir():
            print(f"error: not a directory: {path}", file=sys.stderr)
            sys.exit(2)
        if any((path / n).exists() for n in REPO_NAMES):
            checker.check_repo(path)
        elif any((path / n).exists() for n in CONFIG_NAMES):
            checker.check_app(path)
        else:
            print(f"error: {path} has neither repository.yaml nor config.yaml", file=sys.stderr)
            sys.exit(2)

    errors = sum(f.level == "error" for f in checker.findings)
    warnings = len(checker.findings) - errors
    if args.json:
        print(
            json.dumps(
                {"errors": errors, "warnings": warnings, "findings": [asdict(f) for f in checker.findings]}, indent=2
            )
        )
    else:
        for f in checker.findings:
            print(f"{f.level}: {f.path}: {f.message}")
        print(f"{errors} error(s), {warnings} warning(s)")
    sys.exit(1 if errors or (args.strict and warnings) else 0)


if __name__ == "__main__":
    main()
