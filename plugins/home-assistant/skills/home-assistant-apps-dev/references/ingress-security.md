# Ingress and security

Sources: [Ingress](https://contributors.home-assistant.io/apps/guides/ingress/),
[Secure your app](https://contributors.home-assistant.io/apps/guides/security/),
[Runtime environment](https://contributors.home-assistant.io/apps/reference/environment/),
[Talk to Home Assistant](https://contributors.home-assistant.io/apps/guides/communication/).

Contents:

- [Ingress rules](#ingress-rules)
- [Ingress with nginx](#ingress-with-nginx)
- [Least privilege](#least-privilege)
- [API access](#api-access)
- [AppArmor](#apparmor)
- [Logins without ingress](#logins-without-ingress)
- [Network facts](#network-facts)

## Ingress rules

1. `ingress: true`; the web server listens on `ingress_port` (default 8099).
2. Accept connections from `172.30.32.2` only (the Supervisor). Deny the rest.
3. Do not ask for a login: Home Assistant already did.
4. Use relative URLs. The app is served under `/api/hassio_ingress/<token>/`.
   From Core 2026.12, read `X-Forwarded-Prefix` for absolute URLs (older:
   `X-Ingress-Path`, removed in 2027.12); set `homeassistant: "2026.12.0"`
   before trusting it, and never apply both.
5. User headers `X-Remote-User-Id`, `X-Remote-User-Name`,
   `X-Remote-User-Display-Name` are set by the Supervisor when known; treat a
   missing header as an unknown user.
6. The proxy supports HTTP/1.x, streaming responses and WebSockets.
   `ingress_stream: true` only for large uploads.
7. On `host_network`, use `ingress_port: 0` and read the port with
   `bashio::app.ingress_port`; do not map ports 62000 to 65500.

## Ingress with nginx

When the program cannot filter client addresses itself (ttyd, most dev
servers), bind it to loopback and put nginx on the ingress port:

- Program: listen on `127.0.0.1:<upstream>` (ttyd: `-i lo -p 7682`).
- nginx: `listen <ingress_port>; allow 172.30.32.2; deny all;`,
  `proxy_pass http://127.0.0.1:<upstream>;` with the `Upgrade`/`Connection`
  headers for WebSockets.
- Prefer loopback TCP over a unix socket: nginx workers run as `nginx` and
  cannot connect to a root-owned `0660` socket. ttyd 1.7.7 on Alpine ignored
  `-U` (socket owner).
- If the program applies `X-Forwarded-Prefix` itself and nginx rewrites paths,
  clear it: `proxy_set_header X-Forwarded-Prefix "";`.

Template: `assets/ingress/` (added by `scaffold.py app --ingress`).

## Least privilege

- No `host_network` unless required.
- Map folders read-only unless the app writes.
- `device` option or `devices` over `uart`, `usb`, `full_access`.
- Only the `privileged` capabilities used. `NET_RAW`, `AUDIT_WRITE`, `MKNOD`,
  `SETFCAP` are being dropped from Docker's default set: list them if needed.
- Ingress over exposed ports. An exposed port needs its own authentication
  (or `auth_api`).
- Protection mode blocks `full_access`, `docker_api`, `host_pid`; if the app
  needs it off, explain why in DOCS.md.

## API access

| Key | Gives |
| --- | --- |
| none | Own `/addons/self/*` (not `security`, `update`), `/info`, services, discovery, auth |
| `hassio_api` + `hassio_role` | `default`, `homeassistant`, `backup`, `manager` (rating -1), `admin` (rating -2) |
| `homeassistant_api` | Core API proxy at `http://supervisor/core/api`, as an administrator |
| `auth_api` | Check HA user credentials at `POST http://supervisor/auth` with `X-Supervisor-Token` |

## AppArmor

`apparmor.txt` in the app folder replaces Docker's default profile and raises
the rating. One top-level `profile` line, named after the slug (the Supervisor
renames it to the app ID). Start from `assets/apparmor.txt` (complain mode),
use every feature, read
`journalctl _TRANSPORT="audit" -g 'apparmor="ALLOWED"'` on the host, add what
is missing, then remove `complain`. Never remove the s6-overlay rules. A
profile cannot be tested on a host without AppArmor (Fedora uses SELinux):
test on Home Assistant OS.

## Logins without ingress

Do not keep passwords in options. Use `auth_api: true` and post the user's
credentials to `http://supervisor/auth` (200 means valid).

## Network facts

- Internal network `172.30.32.0/23`. Supervisor `172.30.32.2` (`supervisor`,
  `hassio`); Core at `172.30.32.1` (`homeassistant`).
- Other apps by host name `<repo-id>-<slug>` (app ID with `_` as `-`), like
  `0d84d441-gpsd`. Integrations in Core connect to that name, not
  `127.0.0.1`.
- `SUPERVISOR_TOKEN` (old: `HASSIO_TOKEN`) and `TZ` are set in the container.
