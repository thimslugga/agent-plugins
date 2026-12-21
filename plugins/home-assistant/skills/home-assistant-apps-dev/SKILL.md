---
name: home-assistant-apps-dev
description: Creates, updates, checks and tests Home Assistant OS apps (formerly add-ons) and app repositories, covering config.yaml, Dockerfile on the HA base image, s6-overlay services, bashio, ingress, translations, docs, versions and local container tests. Use for a folder with an app config.yaml or a repository.yaml. Not for HA integrations, Lovelace cards or automations.
compatibility: Scripts need Python 3.11+ and uv (first run fetches PyYAML), and bash with podman or docker for smoke tests. Network access to pull ghcr.io/home-assistant/base.
metadata:
  sources: "https://contributors.home-assistant.io/apps/ (fetched 2026-12-19)"
---

# Home Assistant Application Development

An app is a container image plus a `config.yaml` that tells the Supervisor
what it needs. A repository is a Git repository with `repository.yaml` at the
root and one folder per app. "Add-on" is the old name; it survives in APIs,
bashio aliases and URLs.

## When to use

Use this skill to create an app or app repository, change an app's config,
image, services or docs, review an app against current Home Assistant
practice, or prepare a release. For Python custom integrations use
`home-assistant-integration`; for custom cards `home-assistant-card`; for
automations, dashboards and HA configuration `home-assistant-best-practices`.

Run the scripts from this skill's directory (`scripts/...`). They take the
repository or app path as an argument.

## Decisions for the user

Ask before deciding these; each changes what users get:

- Architectures beyond `aarch64` and `amd64` (deprecated, no current base
  image).
- Exposing a host port, `host_network`, mapped folders with write access,
  hardware classes (`uart`, `usb`, `full_access`), API roles, or anything
  that needs protection mode off.
- How users reach a web UI: ingress only, or also an exposed port with its
  own login.
- Removing options, devices or architectures that existing users rely on,
  and whether to add `breaking_versions`. Check the project's own rules
  first: some projects declare there are no users to stay compatible with.
- Publishing images (`image:`) and the registry.

## Workflow

### Create a repository

1. Scaffold: `scripts/scaffold.py repo REPO_DIR --name "My apps" --url https://github.com/me/my-apps --maintainer "Name <email>"`.
   It writes `repository.yaml`, `README.md` (with the My link badge) and
   `.gitattributes` (LF), and refuses to overwrite.
2. Add apps as below; list each in the repository README.

### Create an app

1. Scaffold: `scripts/scaffold.py app REPO_DIR my_app --name "My app" --description "One line."`.
   Add `--ingress --upstream-port 8080` for a web UI behind ingress (nginx on
   8099 allowing only `172.30.32.2`, proxying to the program on loopback).
   The JSON output lists every file and each `CHANGEME` left.
2. Fill in the `CHANGEME` spots: packages in the Dockerfile, setup in
   `init-<slug>/run`, the foreground program in `<slug>/run`.
3. Add options to `config.yaml` (`options` + `schema`), and label each in
   `translations/en.yaml`. Types and rules:
   [config reference](references/config.md#options-and-schema).
4. Pin downloads in the Dockerfile with a version and a sha256 checked in
   the same `RUN`.
5. Write README.md (short), DOCS.md (every option with an example,
   limitations, support, license) and the CHANGELOG entry.
6. Validate (below).

### Update or review an app

1. Run `uv run --script scripts/check_app.py REPO_OR_APP_DIR` first to get
   the deterministic findings.
2. Read the app's config.yaml, Dockerfile, rootfs services and docs. Compare
   with the references for what the checker cannot judge: privilege needs,
   option design, ingress URL handling, docs accuracy.
3. Common migrations for older apps:
   - `FROM ${BUILD_FROM}` without a default, per-arch base images, or
     `build.yaml`: set `ARG BUILD_FROM=ghcr.io/home-assistant/base:<tag>` and
     delete `build.yaml`.
   - A `run.sh` started with `CMD` that starts several programs or a
     background daemon: move to s6-rc services
     ([layout](references/s6-and-bashio.md#s6-rc-layout)).
   - `uart: true` for one receiver: a `device(subsystem=tty)` option.
   - `ports_description`: `translations/en.yaml` `network:`.
   - An ingress program that other apps can reach: loopback plus nginx
     ([pattern](references/ingress-security.md#ingress-with-nginx)).
4. Bump `version` and add a CHANGELOG entry for user-visible changes.
5. Validate.

### Release

Bump `version` (quoted), update the CHANGELOG, and if images are published,
push the image tag before the version bump lands. Details:
[versions and publishing](references/test-publish.md#versions-and-releases).

## Validation

Run all that apply, and report which ran and what was not tested:

1. Static: `uv run --script scripts/check_app.py REPO_DIR`. Done when it
   prints `0 error(s)`. Each warning is fixed or reported with a reason.
   `--json` gives machine-readable findings; `--strict` fails on warnings.
2. Shell: `shellcheck` and `shfmt -d -i 2` on every `run`, `finish` and other
   script in `rootfs`; `hadolint` on the Dockerfile when available.
3. Smoke: `scripts/smoke_test.sh -o options.json APP_DIR`. Done when it
   prints `RESULT running` and the log shows each service started. Use
   `--keep` and `-p` for further checks
   ([what to check](references/test-publish.md#local-smoke-test)), including
   one failure path (a bad option or missing device makes the app exit).
4. The Supervisor, the ingress UI and real hardware need the devcontainer or
   a device ([test levels](references/test-publish.md#test-levels)). If they
   did not run, say so; consider `stage: experimental` for a new app.

## References

| When you need to | Read |
| --- | --- |
| Look up a config.yaml key, option type, map type, translation format, or app file | [references/config.md](references/config.md) |
| Write the Dockerfile, s6 services, finish scripts, or bashio code | [references/s6-and-bashio.md](references/s6-and-bashio.md) |
| Add ingress, limit privileges, choose API access, write AppArmor | [references/ingress-security.md](references/ingress-security.md) |
| Test beyond the static check, version, publish images, set up a repository | [references/test-publish.md](references/test-publish.md) |

Templates in `assets/`: `app/` (app with s6 services), `ingress/` (nginx
overlay), `repository/` (repository files), `apparmor.txt` (starting
profile). Prefer `scaffold.py` over copying them by hand: it fills the
`__SLUG__`-style placeholders.
