# config.yaml, options and app files

Sources: [App configuration](https://contributors.home-assistant.io/apps/reference/configuration/),
[Add options](https://contributors.home-assistant.io/apps/guides/options/),
[App files](https://contributors.home-assistant.io/apps/reference/files/),
[Access hardware](https://contributors.home-assistant.io/apps/guides/hardware/).

Contents:

- [Required keys](#required-keys)
- [Behavior keys](#behavior-keys)
- [Options and schema](#options-and-schema)
- [Network](#network)
- [Folders](#folders)
- [Hardware](#hardware)
- [Deprecated](#deprecated)
- [App folder files](#app-folder-files)

## Required keys

| Key | Rule |
| --- | --- |
| `name` | Shown in the app store. |
| `version` | Quote it (`"1.10"`), or YAML reads a number. With `image`, also the tag pulled. |
| `slug` | Letters, digits, `-`, `_`, `.`. Unique in the repository. Keep it equal to the folder name. |
| `description` | One line for the app store. |
| `arch` | `aarch64`, `amd64`. `armhf`, `armv7`, `i386` are deprecated and have no current base image. |

Unknown keys are ignored without a warning: check spelling.

## Behavior keys

| Key | Default | Note |
| --- | --- | --- |
| `init` | `true` | Set `false` for every HA base image (s6-overlay must be PID 1). |
| `startup` | `application` | `initialize`, `system`, `services`, `application`, `once`. |
| `boot` | `auto` | `manual`, `manual_only`. |
| `stage` | `stable` | `experimental` for untested apps, `deprecated` to retire one. |
| `homeassistant` | | Minimum Core version, like `"2026.12.0"`. |
| `timeout` | `10` | Seconds to stop before kill, 10 to 300. |
| `breaking_versions` | | Versions automatic updates never install or cross. |
| `image` | | Pull this image (no tag) instead of building. |
| `backup` | `hot` | `cold` stops the app during backups. `backup_exclude` takes globs. |

## Options and schema

- `options` holds defaults; `schema` holds types. Every schema key is required
  unless its type ends in `?`.
- A required option with no default, or `null`, must be filled in before the
  app starts. Leave optional options out of `options`.
- Types: `str`, `str(min,max)`, `password`, `bool`, `int(min,max)`,
  `float(min,max)`, `email`, `url`, `port`, `match(regex)`, `list(a|b|c)`,
  `device`, `device(subsystem=tty)`. Lists of values or of mappings are
  allowed, a list directly in a list is not.
- `schema: false` turns off validation and the form.
- Options are written to `/data/options.json` before each start. Read them with
  `bashio::config 'key'` (jq path, like `'logins[0].username'`).
- To drop an option users already saved: remove it at startup with
  `bashio::app.option 'old_key'` (no value deletes it).
- Label every option in `translations/en.yaml`:

```yaml
configuration:
  device:
    name: GPS device
    description: The serial port of the receiver.
network:
  2947/tcp: gpsd TCP port
```

## Network

| Key | Note |
| --- | --- |
| `ports` | `"8080/tcp": 8080`. A `null` host port is off by default; the user can turn it on. |
| `ports_description` | Prefer `translations/<lang>.yaml` `network:`. |
| `host_network` | Only for discovery protocols or real interfaces. Lowers the rating. |
| `webui` | `"http://[HOST]:[PORT:8080]/path"` for an Open Web UI button without ingress. |
| `watchdog` | `"tcp://[HOST]:[PORT:2947]"` or `http://...`; HTTP status below 300 is healthy. |
| `ingress`, `ingress_port`, `ingress_entry`, `ingress_stream`, `panel_icon`, `panel_title`, `panel_admin` | See [ingress and security](ingress-security.md). |

## Folders

`map` entries: `- type: <type>`, optional `read_only: false` and `path`.
Read-only by default.

| Type | Mounted at |
| --- | --- |
| `homeassistant_config` | `/homeassistant` |
| `app_config` | `/config` (this app's public config folder) |
| `all_app_configs` | `/app_configs` |
| `local_apps` | `/local_apps` |
| `ssl`, `share`, `media`, `backup` | `/ssl`, `/share`, `/media`, `/backup` |
| `data` | `/data` (always read-write; only to change `path`) |

Old names (warned): `config` (use `homeassistant_config`), `addon_config`,
`all_addon_configs`, `addons`, and the short form `share:rw`.

## Hardware

Pick the narrowest:

1. A `device(subsystem=tty)` option: the user picks from a dropdown with stable
   `/dev/serial/by-id/` paths, and only that device is mapped.
2. `devices: [/dev/ttyAMA0]` for a fixed device.
3. `uart`, `usb`, `video`, `gpio`, `udev`, `devicetree` for whole classes.
4. `full_access` only with protection mode off; it makes the others pointless.

## Deprecated

`advanced`, `codenotary` (ignored); `snapshot*` (use `backup*`); `auto_uart`
(use `uart`); `startup: before|after`; `build.yaml` and `build.json` (move
`build_from` to `ARG BUILD_FROM=<image>`, `args` to `ARG`, `labels` to
`LABEL`).

## App folder files

| File | Purpose |
| --- | --- |
| `config.yaml` | Required. Do not use the name for anything else unless inside `rootfs/` or a hidden folder: the Supervisor scans the repository at any depth. |
| `Dockerfile` (or `Dockerfile.aarch64`, `Dockerfile.amd64`) | Build when there is no `image`. |
| `README.md` | Short introduction in the app store. |
| `DOCS.md` | Documentation tab: install, every option with an example, limitations, support, license, and why any extra privilege is needed. |
| `CHANGELOG.md` | Newest first; breaking changes at the top of their version. |
| `icon.png` (128x128), `logo.png` (about 250x100) | Optional; check light and dark backgrounds. |
| `apparmor.txt` | Custom AppArmor profile. |
| `translations/<lang>.yaml` | Option and port labels. |
