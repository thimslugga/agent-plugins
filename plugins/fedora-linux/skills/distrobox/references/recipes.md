# Recipes (from upstream useful_tips.md)

## Systemd or OpenRC inside

```bash
distrobox create -i docker.io/almalinux/8-init --init -n test
distrobox create -i debian:stable --init --additional-packages "systemd libpam-systemd pipewire-audio-client-libraries" -n test
distrobox create -i alpine:latest --init --additional-packages "openrc" -n test
distrobox create -i archlinux:latest --init --additional-packages "systemd" -n test
```

Host processes are not visible inside an `--init` container.

## Docker, Podman, or LXC inside

```bash
# Docker
distrobox create --root -i registry.opensuse.org/opensuse/distrobox:latest \
  --additional-packages "systemd docker" --init --unshare-all
# Podman
distrobox create --root -i registry.opensuse.org/opensuse/distrobox:latest \
  --additional-packages "podman" --unshare-all
# LXC
distrobox create --root -i registry.opensuse.org/opensuse/distrobox:latest \
  --additional-packages "systemd lxc" --init --unshare-all
```

Podman inside also needs subuids (`usermod --add-subuids 10000-65536 $USER`,
same for subgids) and a `/etc/containers/containers.conf` with host
namespaces and `cgroup_manager = "cgroupfs"`.

## Use the host's Podman or Docker from inside

```bash
sudo ln -s /usr/bin/distrobox-host-exec /usr/local/bin/podman
sudo ln -s /usr/bin/distrobox-host-exec /usr/local/bin/docker
```

## Custom HOME, extra volume, clone, ephemeral

```bash
distrobox create -n t -i IMG --home /path/to/home
distrobox create -n t -i IMG --volume /data:/data:ro
distrobox create --clone old -n new
distrobox ephemeral -i alpine -- sh -c 'uname -a'
```

## Different shell

Change the shell in the container (`chsh -s /bin/zsh`) and re-enter.
1.4.0+ uses the container user's login shell.

## Rootful and sudo alternatives

Use `--root`, never `sudo distrobox`. To use `pkexec` or an askpass
helper: `DBX_SUDO_PROGRAM=pkexec distrobox create -r ...`, or
`distrobox_sudo_program="sudo --askpass"` with `SUDO_ASKPASS=/path/to/prompt`.
Configure sudo credential persistence, or you will be prompted for every
internal container-manager call.

## Behind a proxy (Debian/Ubuntu)

Use `--pre-init-hooks` to write `/etc/apt/apt.conf.d/proxy.conf` before apt
runs, and set `http_proxy` for the create command.

## Extra repos before init (RHEL family)

```bash
distrobox create -i docker.io/library/almalinux:9 -n alma9 \
  --pre-init-hooks "dnf -y install dnf-plugins-core && dnf config-manager --enable crb && dnf -y install epel-release"
```

## Other architecture

Install `qemu-user-static` and `binfmt-support` on the host, then:

```bash
distrobox create -i debian --additional-flags --platform=linux/aarch64 -n debian-arm64
```

## GPU

Intel and AMD work out of the box (container Mesa). NVIDIA:

```bash
distrobox create --nvidia -n n -i ubuntu:latest
# or nvidia-container-toolkit:
distrobox create -n n -i docker.io/nvidia/cuda --additional-flags "--gpus all"   # Podman
distrobox create -n n -i docker.io/nvidia/cuda --additional-flags "--gpus all --device=nvidia.com/gpu=all"   # Docker
```

## Save and restore a container

```bash
podman container commit -p NAME my-image
podman save my-image:latest | gzip > my-image.tar.gz
podman load < my-image.tar.gz
distrobox create --image my-image:latest --name NAME
```

## Resource limits on a running container

```bash
UUID=$(podman ps --all --no-trunc --format '{{.Names}} {{.ID}}' | awk '$1=="NAME"{print $2}')
systemctl --user set-property libpod-$UUID.scope MemoryMax=2G CPUQuota=200%
```

Transient. To keep: move the drop-in from `/run/user/<uid>/systemd/transient/`
to `~/.config/systemd/user/libpod-$UUID.scope.d/`, then `systemctl --user daemon-reload`.
Do not pass `--memory` or `--cpuset-cpus` through `--additional-flags`.

## Disk usage

`podman system df -v` (or `docker system df -v`).

## Use as the main terminal

Make a terminal profile that runs `distrobox enter NAME`, and keep a second
host profile.
