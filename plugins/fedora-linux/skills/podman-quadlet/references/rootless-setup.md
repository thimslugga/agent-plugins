# Rootless Podman: host setup and the landmines

Rootless containers run as an unprivileged user, which is the safer default. The cost is a handful of one-time setup steps and a few behaviors that differ from rootful or from Docker. This reference covers the host prep and the issues that produce "works as root but not as my user" symptoms.

## Contents
- The user namespace model
- subuid / subgid
- Enable linger (critical for boot)
- User systemd basics
- Privileged ports (below 1024)
- Pasta networking and its caveats
- Custom networks for service discovery
- SELinux volume labels
- Storage location
- Rootless vs rootful: when to switch

## The user namespace model

By default, container UID 0 maps to the invoking user's host UID. Additional UIDs map to subordinate IDs allocated to that user. If you bind-mount a host directory read-write, container root can modify files there as the invoking user, subject to host access controls. Options such as `--userns=keep-id` change the mapping.

Inspect your mapping:
```bash
podman unshare cat /proc/self/uid_map
# Example output:
#          0       1000          1   <- container UID 0 maps to host UID 1000 (you)
#          1     100000      65536   <- container UIDs 1..65536 map to host 100000+
```

## subuid / subgid

For the namespace to hand out more than one UID, your user needs an allocated range in `/etc/subuid` and `/etc/subgid`. On most modern distros this is set up automatically when the user is created, but on minimal servers and some cloud images it is missing, and rootless containers then fail with "no subuid ranges found."

Check:
```bash
grep "^$USER:" /etc/subuid /etc/subgid
# Expected, e.g.:
# /etc/subuid:youruser:100000:65536
# /etc/subgid:youruser:100000:65536
```

For a new account that has never run Podman, have the host administrator allocate any missing ranges before the first run. Check all allocations in both files first. This example assumes IDs 100000 through 165535 are available in both:

```bash
sudo usermod --add-subuids 100000-165535 --add-subgids 100000-165535 youruser
```

For an account that already runs rootless Podman, changing the mapping interrupts its workloads. Schedule downtime and preserve existing allocations used by stored files.

1. As the affected user, record the running containers and their managing units. Stop the affected user services and any timers or sockets that could start them again.
2. As that same user, run `podman system migrate`. This stops the user's remaining containers and the pause process that holds the old namespace.
3. Have the administrator update the ranges before the next Podman command recreates the namespace.
4. As the affected user, check `podman unshare cat /proc/self/uid_map /proc/self/gid_map`. Restart the recorded services, any standalone containers, and their activation units. Check service status and application health before ending downtime.

## Enable linger (critical for boot)

By default a user's systemd services run only while the user has an active login session and are killed at logout. For a server, that is wrong: you want the service up after a reboot with nobody logged in. Lingering fixes this.

```bash
sudo loginctl enable-linger youruser
loginctl show-user youruser | grep Linger   # Linger=yes
```

With lingering enabled, the user manager starts at boot and stays available after the last logout. The Quadlet's `[Install]` section connects the service to that manager's `default.target`.

## User systemd basics

Rootless services are user services, so they need the per-user systemd instance and a runtime dir. Over SSH this is usually set up for you, but in scripts and cron you may need to export it:

```bash
export XDG_RUNTIME_DIR="/run/user/$(id -u)"
systemctl --user daemon-reload
systemctl --user start web.service
```

Everything is the same as system systemd, just with `--user`. Logs go to the user journal: `journalctl --user -u web.service`.

## Privileged ports (below 1024)

A rootless user cannot bind ports below 1024 by default, so `PublishPort=80:80` fails. Three options, in order of preference:

1. **Publish a high port and reverse-proxy.** Run the container on `8080` and put a host-level reverse proxy (or a rootful proxy container) on 80/443 in front. Cleanest for web services.
2. **Lower the unprivileged port floor.** Let all users bind from a lower number:
   ```bash
   echo 'net.ipv4.ip_unprivileged_port_start=80' | sudo tee /etc/sysctl.d/99-rootless-ports.conf
   sudo sysctl --system
   ```
   This is host-wide; use it deliberately.
3. **Run that one service rootful.** If a container truly must own port 443 directly, a rootful Quadlet unit is a reasonable, scoped exception.

## Pasta networking and its caveats

Since Podman 5, the default rootless network backend is **pasta** (it replaced slirp4netns as the default). The network backend itself is netavark. Pasta copies the host's primary interface IP into the container and does no NAT, which is faster than the old slirp4netns NAT path but changes some behaviors you may have relied on:

- **Container-to-host:** because pasta reflects the host IP, early Podman 5 releases could not reach the host from a container via that IP. This was fixed in Podman 5.3, so on current versions it works, but it is worth knowing if you hit it on an older build.
- **Container-to-container on the default network:** with a single host interface, containers on the default pasta setup may not reach each other by the host IP. The correct fix is not to fight pasta but to put containers that must talk on a shared custom network (next section), which gives them a private subnet and DNS.

Check what you are running:
```bash
podman info --format '{{ .Host.NetworkBackend }}'      # netavark
grep -rh default_rootless_network_cmd \
  ~/.config/containers/containers.conf \
  /etc/containers/containers.conf \
  /usr/share/containers/containers.conf 2>/dev/null     # pasta or slirp4netns
```

If a workload genuinely needs the old NAT behavior, fall back per-run with `--network slirp4netns`, or set it globally in `~/.config/containers/containers.conf`:
```ini
[network]
default_rootless_network_cmd = "slirp4netns"
```

## Custom networks for service discovery

The clean pattern for containers that talk to each other is a shared user-defined network. On a custom network, Podman runs an internal DNS resolver, so containers reach each other by name. Create one with a `.network` Quadlet unit (see quadlet.md) or ad hoc:

```bash
podman network create app-net
podman run -d --name db   --network app-net postgres:16
podman run -d --name api  --network app-net myorg/api:2.0
# api can now connect to host "db" on the standard port; no published ports needed between them
```

Only publish ports to the host for services that the outside world must reach. Internal traffic stays on the custom network.

## SELinux volume labels

On SELinux-enforcing hosts (RHEL, Fedora, Amazon Linux 2023, CentOS Stream), a container is denied access to bind-mounted host files unless the mount is relabeled. The symptom is permission-denied inside the container on files that look world-readable from the host. The fix is a suffix on the volume:

- `:Z` (capital) relabels the content as **private** to this one container. Use this for a volume one container owns, like a database's data directory.
- `:z` (lowercase) relabels as **shared** among containers. Use when multiple containers mount the same path.

```ini
Volume=%h/pgdata:/var/lib/postgresql/data:Z
Volume=%h/shared:/srv/shared:z
```

Named volumes managed by Podman are labeled correctly on their own; the `:Z`/`:z` concern is mainly for host bind mounts. Apply `:Z` carefully: relabeling a directory that the host also uses for other purposes can disrupt those other users of the directory.

## Storage location

Rootless images, containers, and volumes live under `~/.local/share/containers/storage` (config in `~/.config/containers/storage.conf`), not under `/var/lib/containers` (which is rootful). Two practical consequences:

- Disk fills up in the user's home/partition, not `/var`. Watch it with `podman system df` and reclaim with `podman system prune`.
- On older kernels without native rootless overlayfs, Podman uses `fuse-overlayfs`. Modern kernels support native overlay for rootless, which is faster. Check the driver with `podman info --format '{{ .Store.GraphDriverName }}'`.

## Rootless vs rootful: when to switch

Default to rootless. Move a specific service to rootful (units in `/etc/containers/systemd/`, managed with plain `systemctl`) only when you have a concrete need:

- Binding a privileged port directly without the sysctl change, and a reverse proxy is not acceptable.
- Device or capability passthrough that the kernel will not grant an unprivileged user.
- Integration with host-level subsystems that require root.

Even then, scope it: run just that one container rootful and keep the rest rootless. Mixing is fine and is better than making everything rootful for the sake of one exception.
