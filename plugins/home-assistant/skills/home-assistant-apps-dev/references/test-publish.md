# Test and publish

Sources: [Test your app](https://contributors.home-assistant.io/apps/guides/testing/),
[Publish your app](https://contributors.home-assistant.io/apps/guides/publishing/),
[Create and share a repository](https://contributors.home-assistant.io/apps/guides/repository/),
[Present your app](https://contributors.home-assistant.io/apps/guides/presentation/).

Contents:

- [Test levels](#test-levels)
- [Local smoke test](#local-smoke-test)
- [Fake hardware](#fake-hardware)
- [Versions and releases](#versions-and-releases)
- [Publish images](#publish-images)
- [Repository](#repository)

## Test levels

| Level | Proves | How |
| --- | --- | --- |
| Static | config, Dockerfile, s6 layout, scripts | `scripts/check_app.py` |
| Build | the image builds | `podman build --build-arg BUILD_ARCH=amd64 <app>` |
| Smoke | services start under `/init` with options | `scripts/smoke_test.sh` |
| Devcontainer | Supervisor, UI, ingress, options form | home-assistant/apps-example `.devcontainer.json` + `.vscode/tasks.json`, UI at `http://localhost:7123/` |
| Device | real hardware, AppArmor | copy the folder to `local_apps` (Samba or SSH app), **Check for updates**, **Rebuild**, or `ha apps rebuild --force local_<slug>` |

Report which levels ran. A smoke test is not a Supervisor test: say so.

## Local smoke test

`smoke_test.sh` writes the options JSON to bashio's cache file
`/tmp/.bashio/addons.self.options.config.cache` and to `/data/options.json`,
then runs the real `/init`. Only `bashio::config` works; other API calls
fail. Add checks with `--keep`, then `podman exec <slug>-smoke ...`:

- Is each service supervised? `ps -o pid,ppid,args` (s6-supervise parents).
- Ingress deny rule: a request from the host to a published ingress port
  must get 403. To test the proxy itself, temporarily add
  `allow 127.0.0.1;` inside the container and `nginx -s reload`; never in the
  repository.
- WebSocket: `curl -i --http1.1 -H "Connection: Upgrade" -H "Upgrade: websocket" -H "Sec-WebSocket-Version: 13" -H "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==" http://127.0.0.1:<port>/ws` returns 101.
- Failure paths: a missing device or bad option makes the oneshot fail and
  the container exit 1; `kill -9` of a longrun makes s6 restart it.
- SSH: test with `-o ControlPath=none`; a reused control socket hides an
  authentication failure.

## Fake hardware

A serial device: `socat pty,link=/dev/gpstest,raw,echo=0 pty,link=/tmp/feed,raw,echo=0`
in the container, then write NMEA (or other protocol) lines to `/tmp/feed`
and point the device option at `/dev/gpstest`. Install socat with an
entrypoint wrapper that ends in `exec /init`.

## Versions and releases

- `version` is the single source of truth: what users see, the image tag
  pulled, and the update check. Bump it with every user-visible change.
- Semantic versioning or date versions (`2026.10.0`); they must sort.
- Add a CHANGELOG entry per version, newest first.
- `breaking_versions: ["3.0.0"]` stops automatic updates across that
  version; explain the change at the top of the CHANGELOG.
- With `image`: push the image tag before bumping `version`, and never push a
  different image under an existing tag.

## Publish images

- Without `image`, every device builds the Dockerfile (slow, fragile). Once
  people use the app, publish multi-arch images and set
  `image: "ghcr.io/<owner>/<slug>"` (no tag).
- Use the composable actions in home-assistant/builder
  (`prepare-multi-arch-matrix`, `build-image`, `publish-multi-arch-manifest`),
  pinned to a release. The all-in-one `home-assistant/builder` action is
  deprecated. Copy the workflow from home-assistant/apps-example.
- Permissions: `packages: write`; `id-token: write` for Cosign signing. Make
  the GHCR package public after the first push.
- While developing on a device with `image` set, comment `image` out: the
  Supervisor otherwise pulls instead of building.

## Repository

- `repository.yaml` at the root: `name` (required), `url`, `maintainer`.
  Without a valid one the repository does not load.
- Apps are found at any depth; hidden folders and `rootfs` are skipped.
- Repository ID: first 8 hex characters of SHA-1 of the lowercase URL
  (including `#branch`). App IDs are `<id>_<slug>`. Keep the URL stable: a
  renamed repository or branch makes different apps.
- Beta channel: a branch, added as `https://github.com/me/my-apps#next`, with
  a different `name` in its repository.yaml.
- README: one line per app and the My link badge
  (`supervisor_add_addon_repository`, URL-encoded `repository_url`).
- Keep scripts LF (`.gitattributes`: `* text=auto eol=lf`) and executable in
  Git (`git update-index --chmod=+x`).
