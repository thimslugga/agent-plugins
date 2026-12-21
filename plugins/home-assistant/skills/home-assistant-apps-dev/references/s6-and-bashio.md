# s6-overlay services and bashio

Sources: [Run services with S6 overlay](https://contributors.home-assistant.io/apps/guides/s6-overlay/),
[Build the container image](https://contributors.home-assistant.io/apps/guides/dockerfile/),
[Bashio](https://contributors.home-assistant.io/apps/bashio/),
[hassio-addons/app-example](https://github.com/hassio-addons/app-example).

Contents:

- [Dockerfile](#dockerfile)
- [Choose how to start](#choose-how-to-start)
- [s6-rc layout](#s6-rc-layout)
- [finish scripts](#finish-scripts)
- [Environment](#environment)
- [Bashio](#bashio)
- [Common mistakes](#common-mistakes)

## Dockerfile

- `ARG BUILD_FROM=ghcr.io/home-assistant/base:3.24` then `FROM ${BUILD_FROM}`.
  Supervisor 2026.04+ no longer passes `BUILD_FROM`; without a default the
  build fails. Or write a fixed `FROM`.
- Base images (multi-arch, amd64 and aarch64): `base` (Alpine),
  `base-python`, `base-debian`, `base-ubuntu`. They contain s6-overlay v3,
  bashio, tempio, bash, curl, jq, tzdata. Prefer Alpine; pin the tag.
- Build args: `BUILD_ARCH` (`aarch64`, `amd64`) and `BUILD_VERSION`. BuildKit
  also gives `TARGETARCH` (`arm64`, not `aarch64`).
- Never set `ENTRYPOINT`: `/init` must stay. Use `CMD` or services.
- The Alpine base sets `SHELL ["/bin/ash", "-o", "pipefail", "-c"]`.
- Download pinned release assets and check a sha256 in the same `RUN`.
- hadolint DL3018 asks for pinned `apk` versions. Alpine deletes old package
  revisions, so exact pins break builds unless a bot (Renovate) updates them.
  Pin when such a bot runs; otherwise leave packages unpinned on a pinned base
  tag and say why.

## Choose how to start

| Way | Use when |
| --- | --- |
| `CMD ["/run.sh"]` | One program; the app stops when it stops. |
| Legacy `/etc/cont-init.d/` + `/etc/services.d/` | Existing apps; still supported. |
| s6-rc in `/etc/s6-overlay/s6-rc.d/` | New apps, setup steps, several programs, ordering. |

## s6-rc layout

```text
rootfs/etc/s6-overlay/
  s6-rc.d/
    init-<slug>/   type=oneshot, up, run, dependencies.d/base
    <slug>/        type=longrun, run, finish, dependencies.d/init-<slug>
  user-bundles.d/user/contents.d/
    init-<slug>    (empty file per service, or it never starts)
    <slug>
```

- `type`: `oneshot` or `longrun` plus a newline.
- `up` (oneshot) is one execline command, not a script:
  `/etc/s6-overlay/s6-rc.d/init-<slug>/run`.
- `run` (longrun): shebang, executable, `exec` the program in the
  foreground. A forking daemon looks like an exit, and s6 restarts it forever.
- `dependencies.d/`: an empty file per service that must be up first. Every
  service must reach `base`, directly or through another service.
- A oneshot failure stops the container (`S6_BEHAVIOUR_IF_STAGE2_FAILS=2`), so
  validate options there and exit with `bashio::exit.nok`.
- A program that daemonizes by design (it has no foreground mode) can be
  started from a oneshot: s6 adopts it for the life of the container, but does
  not restart it.

## finish scripts

`finish` gets `$1` (exit code, `256` for a signal) and `$2` (signal). To stop
the app on a crash so the Supervisor watchdog restarts it:

```bash
if [[ "${1}" -ne 0 ]] && [[ "${1}" -ne 256 ]]; then
  echo "${1}" >/run/s6-linux-init-container-results/exitcode
  exec /run/s6/basedir/bin/halt
fi
```

## Environment

- s6 starts scripts with an empty environment. `#!/command/with-contenv bashio`
  loads the container's (`SUPERVISOR_TOKEN`, `TZ`, `environment:` from
  config.yaml). `#!/usr/bin/with-contenv` works through compatibility links.
- A oneshot can pass a variable to later services:
  `printf '%s' "$value" >/var/run/s6/container_environment/NAME`.
- Tune with `ENV`: `S6_VERBOSITY`, `S6_KILL_GRACETIME` (3000 ms),
  `S6_SERVICES_GRACETIME`.

## Bashio

- Strict mode is on: `errexit`, `nounset`, `pipefail`, `errtrace`,
  `inherit_errexit`. A `grep` with no match stops the script: use `if`,
  `|| true` or `bashio::try`.
- Checks return status (`bashio::config.true`, `bashio::config.has_value`,
  `bashio::fs.file_exists`); getters print (`bashio::config`,
  `bashio::app.version`). Logs do not mix into captured output.
- `bashio::config` asks the Supervisor API, not `/data/options.json`, and
  caches answers in `/tmp/.bashio` (key `addons.self.options.config`).
- Arrays: `bashio::config 'list'` prints one element per line.
- Frequent: `bashio::config.require 'key' "message"`,
  `bashio::log.{trace,debug,info,notice,warning,error,fatal}`,
  `bashio::log.level "$(bashio::config 'log_level')"`, `bashio::exit.nok`,
  `bashio::app.ingress_port`, `bashio::services 'mqtt' 'host'`,
  `bashio::api.supervisor GET /path`.
- `bashio::addon.*` names are deprecated aliases of `bashio::app.*`.
- Full function list: <https://contributors.home-assistant.io/apps/bashio/>.

## Common mistakes

`init: true`; scripts not executable or with CRLF; no `with-contenv`; a
service missing from the user bundle; a script in `up`; a forking daemon; no
path to `base`; `host_pid: true` (breaks s6).
