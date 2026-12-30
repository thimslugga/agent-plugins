# Install and run

- [Choose an install method](#choose-an-install-method)
- [Packages](#packages)
- [Static binary](#static-binary)
- [systemd](#systemd)
- [Low ports](#low-ports)
- [SELinux](#selinux)
- [Containers](#containers)
- [Upgrade](#upgrade)
- [Command line](#command-line)
- [Admin API](#admin-api)

## Choose an install method

| Situation                                      | Use                                         |
| ---------------------------------------------- | ------------------------------------------- |
| Server on Debian, Ubuntu, Fedora, RHEL or Arch | Distribution package, with its systemd unit |
| Immutable host, or a container-based stack     | Official image                              |
| Local development                              | Static binary, Homebrew or mise             |
| Third-party plugins                            | [Custom build](custom-builds.md)            |

Official packages and images contain only the standard modules.

## Packages

Debian, Ubuntu, Raspbian. This starts and enables the service:

```bash
sudo apt install --yes debian-keyring debian-archive-keyring apt-transport-https curl
curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | sudo gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' | sudo tee /etc/apt/sources.list.d/caddy-stable.list
sudo chmod o+r /usr/share/keyrings/caddy-stable-archive-keyring.gpg /etc/apt/sources.list.d/caddy-stable.list
sudo apt update
sudo apt install caddy
```

Fedora. For CentOS and RHEL, install `dnf-plugins-core` instead of `dnf5-plugins`. The service is not enabled automatically:

```bash
sudo dnf install dnf5-plugins
sudo dnf copr enable @caddy/caddy
sudo dnf install caddy
sudo systemctl enable --now caddy
```

Others: `pacman -Syu caddy`, `brew install caddy`, `choco install caddy`, `scoop install caddy`, `mise use -g caddy@latest`. Full list: <https://caddyserver.com/docs/install>

## Static binary

Checksums in Caddy releases are SHA-512.

```bash
v=2.11.9 # latest: https://github.com/caddyserver/caddy/releases
f="caddy_${v}_linux_amd64.tar.gz"
base="https://github.com/caddyserver/caddy/releases/download/v${v}"
dir=$(mktemp -d) && cd "$dir"
curl -fsSLO "$base/$f"
curl -fsSLO "$base/caddy_${v}_checksums.txt"
sha512sum --check --ignore-missing "caddy_${v}_checksums.txt"
tar -xzf "$f" caddy
install -Dm755 caddy "$HOME/.local/bin/caddy"
```

Stop if the checksum fails. To verify the signature as well, see <https://caddyserver.com/docs/signature-verification>.

## systemd

| Unit                | Use                                                                  |
| ------------------- | -------------------------------------------------------------------- |
| `caddy.service`     | Configured by `/etc/caddy/Caddyfile`                                 |
| `caddy-api.service` | Configured only through the admin API; keeps changes across restarts |

Never run both.

```bash
sudo systemctl reload caddy           # apply config
journalctl -u caddy --no-pager -n 100 # logs
sudo systemctl edit caddy             # drop-in override
```

Set environment variables in a drop-in, then restart; the running process keeps its old `{env.NAME}` values across a reload:

```ini
[Service]
EnvironmentFile=/etc/caddy/caddy.env
```

Keep `caddy.env` owned by root with mode `0600`; systemd reads it before dropping privileges. Do not quote values in it.

For a binary installed without a package, create the user and install the official unit from <https://github.com/caddyserver/dist/tree/master/init>:

```bash
sudo groupadd --system caddy
sudo useradd --system --gid caddy --create-home --home-dir /var/lib/caddy \
    --shell /usr/sbin/nologin --comment "Caddy web server" caddy
sudo curl -fsSL -o /etc/systemd/system/caddy.service \
    https://raw.githubusercontent.com/caddyserver/dist/master/init/caddy.service
sudo systemctl daemon-reload
sudo systemctl enable --now caddy
```

The unit expects `/usr/bin/caddy` and `/etc/caddy/Caddyfile`; edit `ExecStart` and `ExecReload` if yours differ. An `Exec*` override must first be cleared with an empty assignment.

Exit code 1 means the config failed to start, so an automatic restart will fail again. If you add `Restart=on-failure`, also add `RestartPreventExitStatus=1`.

## Low ports

The packaged unit grants `CAP_NET_BIND_SERVICE`. For a binary run by hand, choose one:

```bash
sudo setcap cap_net_bind_service=+p "$(readlink -f "$(command -v caddy)")" # 2.11.8 and later
```

- Before 2.11.8, use `=+ep`.
- Replacing the binary removes the capability; set it again after an upgrade.
- Or listen on a high port, such as `:8080`. For a name with a certificate, set `http_port` and `https_port` and forward 80 and 443 to them.

## SELinux

A binary placed by hand needs the right label, or systemd fails to execute it:

```bash
sudo semanage fcontext -a -t bin_t /usr/bin/caddy
sudo restorecon -v /usr/bin/caddy
```

The COPR package is already labeled. If Caddy still cannot connect or read files, look at `sudo ausearch -m avc -ts recent` before changing booleans or labels. Do not disable SELinux.

## Containers

```yaml
services:
  caddy:
    image: docker.io/library/caddy:2.11.9
    restart: unless-stopped
    ports:
      - "80:80"
      - "443:443"
      - "443:443/udp"
    volumes:
      - ./conf:/etc/caddy:Z
      - ./site:/srv:Z
      - caddy_data:/data
      - caddy_config:/config

volumes:
  caddy_data:
  caddy_config:
```

- **`/data` must be a persistent volume.** Without it, every new container requests new certificates and soon hits rate limits.
- Mount the directory that holds the Caddyfile, not the file. Many editors replace the file, and the container keeps the old one.
- `:Z` relabels for SELinux. Drop it on other systems, and never use it on system or home directories.
- Proxy to `service-name:internal-port` on a shared network. Those services need no `ports:`.
- Do not publish port 2019.

Reload and logs, for either `docker` or `podman`:

```bash
docker compose exec -w /etc/caddy caddy caddy reload
docker compose logs caddy -n 200 -f
```

Validate a config with the same image before deploying. Named volumes are not mounted here, so nothing is left behind:

```bash
podman run --rm -v ./conf:/etc/caddy:Z docker.io/library/caddy:2.11.9 \
    caddy validate --config /etc/caddy/Caddyfile
```

Rootless Podman cannot publish ports below 1024 by default. Either lower `net.ipv4.ip_unprivileged_port_start` to 80, which lets every user bind those ports, or publish high ports and forward 80 and 443 to them at the firewall. Public certificates still need 80 or 443 reachable from outside, or the DNS challenge.

## Upgrade

| Installed with | Upgrade with                                                                  |
| -------------- | ----------------------------------------------------------------------------- |
| Package        | `apt` or `dnf`, then check the service                                        |
| Image          | Change the tag, pull, recreate                                                |
| Static binary  | Replace the file, or `caddy upgrade` (experimental; keeps registered plugins) |
| xcaddy build   | Rebuild with a new version                                                    |

Read the release notes, back up the data directory, and run `caddy validate` with the **new** binary first. A new binary takes effect only after a restart. Do not run `caddy upgrade` on a package-managed binary; the package manager will overwrite it.

## Command line

| Command                                                     | Purpose                                                      |
| ----------------------------------------------------------- | ------------------------------------------------------------ |
| `caddy run`                                                 | Run in the foreground; use for services and containers       |
| `caddy start`, `caddy stop`                                 | Run in the background; for development only                  |
| `caddy reload`                                              | Apply a config without downtime                              |
| `caddy validate`                                            | Load and provision a config without serving it               |
| `caddy adapt --pretty`                                      | Print the JSON a Caddyfile produces                          |
| `caddy fmt --overwrite`                                     | Format in place. `--diff` shows changes.                     |
| `caddy file-server`, `caddy reverse-proxy`, `caddy respond` | One-off servers without a config                             |
| `caddy hash-password`                                       | Hash for `basic_auth`                                        |
| `caddy list-modules`                                        | Modules in the binary. `--skip-standard` shows plugins only. |
| `caddy build-info`                                          | Go module versions in the binary                             |
| `caddy trust`, `caddy untrust`                              | Add or remove the local root CA in the trust store           |
| `caddy environ`                                             | Environment and paths as Caddy sees them. May print secrets. |

`caddy run --watch` reloads on file changes; use it only in development. `caddy help <command>` lists all flags.

Exit codes: 0 normal, 1 failed startup, 2 forced quit, 3 error during cleanup.

## Admin API

Listens on `localhost:2019`. All changes are atomic, and a failed one keeps the old config.

```bash
curl -s localhost:2019/config/ | jq                 # active config; may contain secrets
curl -s localhost:2019/reverse_proxy/upstreams | jq # upstream state
curl localhost:2019/load -H "Content-Type: text/caddyfile" --data-binary @Caddyfile
```

Use `--data-binary`; `-d` strips newlines and breaks a Caddyfile. If you change the config through the API, keep doing so and use `caddy run --resume`, since a file reload discards those changes. Reference: <https://caddyserver.com/docs/api>
