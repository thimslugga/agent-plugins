# Workloads and development tools

## Agent tools and execution environments

Inspect `command -v TOOL`, `type -a TOOL`, the executable architecture, and
the actual agent PATH before installing. Prefer an existing user tool manager;
use isolated Python environments instead of system pip, and a user-owned
prefix for npm globals. Check a tool's supported platforms and libc needs
before downloading a binary. Do not add a repository or root-level package
layer for a CLI that can live in user space.

Interactive shell activation may be absent in an agent subprocess, cron, or
systemd. Verify the command from that execution context; use an explicit
executable path or tool-manager execution command when needed. A toolbox or
development container can supply mutable tooling if installed and suitable,
but its dependencies do not become host dependencies. Choose this deliberately
when the task needs host service, device, or filesystem access.

## systemd scope

For a system service, inspect `systemctl status UNIT --no-pager`,
`systemctl cat UNIT`, and `journalctl -b -u UNIT -n 100 --no-pager`.
Use `systemctl --user` and `journalctl --user` for user services, as the owning
user. Failure to reach a user bus is different from a missing service.
Avoid assuming that `sudo systemctl --user` targets the original user.

Edit local units/drop-ins in `/etc/systemd/system` or the user's configuration
directory instead of vendor units under `/usr`. Validate regular unit files
with `systemd-analyze verify PATH`, reload the correct manager, restart the
affected unit when authorized, and check its state and logs. A daemon reload
does not restart a running service or load its new environment.

## Podman and Quadlet

Start with the workload owner's `podman ps -a` and `podman --version`.
Rootless and rootful Podman have separate containers, storage, and credentials.
An empty container list is not proof that the system has no workloads.
Use targeted logs and inspection; full container inspection can expose secrets.

For persistent services, prefer a Quadlet definition if supported locally.
Place rootless files in `~/.config/containers/systemd/` (or the configured
XDG directory), rootful files in `/etc/containers/systemd/`. A file named
`sensor.container` produces `sensor.service`. Inspect name collisions first.
Use `[Install]` with `WantedBy=default.target` for user services or
`WantedBy=multi-user.target` for system services. Reload the matching manager
and start the generated service. Do not enable generated services directly.
Check the installed Quadlet man page for supported fields and generator
validation; new fields may prevent service generation on older versions.

For rootless operation across logout and boot, inspect
`loginctl show-user USER -p Linger`. Enabling linger changes user-service
lifetime; apply it when the requested persistence needs it. Use the user's
manager instead of setting `User=` in a rootful Quadlet as a substitute.

Use fully qualified image references; choose a tested tag or digest and check
architecture compatibility. Coordinate host updates, image auto-updates, and
data migrations rather than assuming they form one atomic transaction.
Pre-pull images when a known boot-time network delay would otherwise exceed
startup limits. Verify application readiness beyond a running container.

## SELinux, volumes, and physical devices

Before fixing bind-mount access, inspect the source directory's owner, mode,
SELinux label (`ls -Zd PATH`), and the process's namespace identity. Podman
`:Z` requests a private label; `:z` permits sharing among containers. Relabel
only dedicated workload directories: applying these to broad system/home
trees can damage access for unrelated processes. Persistent labels should
match the path's intended use; inspect policy before changing it.

For serial, GPIO, USB, or other hardware, inspect `ls -l /dev/DEVICE`,
`udevadm info --query=property --name=/dev/DEVICE`, user groups, and relevant
kernel messages. Prefer stable device paths when available. Rootless access
is constrained by host permissions, group propagation, user namespaces, and
SELinux; `--device` alone may not grant access. Investigate these separately
before considering broader capabilities or rootful execution. Verify device
access after reconnect/reboot if group or udev rules changed.

## Sources

- [Podman Quadlet reference](https://docs.podman.io/en/latest/markdown/podman-systemd.unit.5.html)
- [Podman run reference: mounts, namespaces, devices, and labels](https://docs.podman.io/en/latest/markdown/podman-run.1.html)
- [systemctl reference](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html)
