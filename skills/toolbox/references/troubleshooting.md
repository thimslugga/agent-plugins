# Troubleshooting

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `toolbox enter` fails after host upgrade | Container image older than host, or stale state | `toolbox rm -f NAME`; recreate. `~` is kept. |
| "Error: image not found" or pull fails | No network, wrong registry, auth | `podman pull IMAGE` to see the real error. |
| `toolbox` inside container fails | No path to host Podman | Run it from the host, or install `flatpak-spawn`/host-spawn. |
| Tool works on host, missing in container (or reverse) | Separate package sets | Install in the container, or `host-spawn CMD`. |
| Host and container disagree on `~/.local/bin` tools, R/Python libs | Shared `$HOME` | Install to `/usr/local/bin` or `/opt`; use per-env venvs; avoid mixing user libs. |
| `xdg-open` does nothing | No host bridge | Install `flatpak-xdg-utils` in the container. |
| host-spawn shim loops forever | Shim in `~/.local/bin` is visible on host | Move to `/usr/local/bin` in the container. |
| host-spawn "no such D-Bus name" | Session helper unavailable (rootful, ssh without session bus, non-toolbox container) | Run from a graphical or lingering user session; check `$DBUS_SESSION_BUS_ADDRESS`. |
| Slow DNS or hangs | `nss-myhostname` order in custom image | Fix `nsswitch.conf`; see image-requirements.md. |
| NVIDIA GPU missing | Driver changed on host | Recreate the container; confirm `ldconfig` present. |
| Podman storage errors | Rootless storage out of sync | `podman system migrate`; `podman ps -a`. |
| Distrobox on host without systemd | PID namespace issue | `distrobox create --unshare-process`. |
| "failed to start container" on rootless Podman with VirtualBox installed | Strict perms on `/dev/vboxusb` | `chmod -R 755 /dev/vboxusb` on the host (ArchWiki). |
| X11 app: "Authorization required, but no authorization protocol specified" | Container lacks X cookie | On the host: `xauth nlist \| sed -e 's/^..../ffff/' \| xauth nmerge -` (ArchWiki). |
| Arch host: containers only run as root | Rootless Podman not set up | Configure rootless Podman first; most Toolbx issues are Podman issues. |

Gather first: `toolbox --version`, `podman --version`, `toolbox list`,
`podman logs NAME`, `cat /run/.containerenv` (inside).

Upstream issues: https://github.com/containers/toolbox/issues
