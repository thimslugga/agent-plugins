# Troubleshooting

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| Script hangs on create | Interactive pull prompt | `--yes` or `DBX_NON_INTERACTIVE=1`. |
| Enter fails after host upgrade | Stale container or runtime | `distrobox rm -f NAME`; recreate. |
| "cannot open display :0" | X11 access denied | Host: `xhost +si:localuser:$USER`; add to `~/.distroboxrc`. |
| No systemd/`systemctl` inside | Created without `--init` | Recreate with `--init` and `--additional-packages "systemd"`. |
| Distrobox on a host with no systemd | PID namespace | `--unshare-process`. |
| Host command shim loops | Shim visible on host | Put shim in `/usr/local/bin` inside the container, not `~/.local/bin`. |
| `distrobox-host-exec` fails | host-spawn cannot reach session helper | Run from a user session with D-Bus; check `$DBUS_SESSION_BUS_ADDRESS`. |
| Rootless create very slow, image grows | Old kernel (< 5.11) overlay | `~/.config/containers/storage.conf`: `driver="overlay"`, `mount_program="/usr/bin/fuse-overlayfs"`. |
| VirtualBox: `runc ... /dev/vboxusb ... permission denied` | runc drops host groups | Install `crun`; recreate the container. |
| Config `$HOME`/`$PATH` not expanded | 2.x (`main`) parses INI literally | Use absolute paths. 1.x sources the file as shell. |
| NVIDIA libs missing | Driver changed or no flag | Recreate with `--nvidia`, or nvidia-container-toolkit. |
| Sudo prompts repeat in rootful mode | No credential cache | Enable sudo persistence or use `sudo` with `--askpass`. |
| Waydroid fails | No `binder_linux` or not Wayland | Host needs the binder module and Wayland; see upstream tips. |
| Nested Docker/LXC fails | Namespaces shared | Rootful + `--unshare-all` (+ `--init`). |

Gather first: `distrobox --version`, `podman --version`, `distrobox list`,
`distrobox create --dry-run ...`, `podman logs NAME`, `echo $CONTAINER_ID`.

Upstream issues: https://github.com/89luca89/distrobox/issues
