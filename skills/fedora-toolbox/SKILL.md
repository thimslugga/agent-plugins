---
name: fedora-toolbox
description: >-
  Create, enter, run commands in, customize, and troubleshoot Toolbx (`toolbox`) containers on Fedora Silverblue, Kinoite, IoT, CoreOS, and other immutable or Podman-based hosts, including running host commands from inside a container with host-spawn. Use when the user mentions toolbox, toolbx, toolbox containers, fedora-toolbox images, `toolbox enter/create/run`, host-spawn, or needs dev tools or packages on an immutable host without layering them. For distrobox-specific questions, use this skill only for the toolbox-vs-distrobox comparison.
---

# Toolbox (Toolbx)

## What it is

Toolbx runs a mutable, interactive container (built on Podman) that shares
your home directory, user, network, display sockets, D-Bus, SSH agent,
journal, and `/dev` with the host. Install compilers, SDKs, and CLI tools in
the container and keep the host image untouched. The host filesystem is at
`/run/host`. The binary is still named `toolbox`.

It is not a security boundary. It gives no more isolation than your normal
host shell. SELinux label separation is off. Do not use it to run untrusted
code.

## When to use it

- Host is Fedora (Desktop, Server, Silverblue, Kinoite, IoT, CoreOS) and you need `dnf` packages, compilers, or language toolchains.
- You want a disposable, rebuildable dev environment that still sees `~`.
- You need another distro or release (RHEL, OpenSUSE, Ubuntu, Debian, Amazon Linux, Rocky, AlmaLinux, Arch Linux, older Fedora) for testing.

Do not use it for: service isolation, untrusted code, or per-project
dependency pinning that must not see `~` (use plain Podman or Quadlet).
Services that must survive reboots belong on the host or in Quadlet.

## First: find where you are

```bash
test -f /run/.toolboxenv && echo "inside toolbox: $(. /run/.containerenv; echo $name)" || echo host
```

- Inside a container, the OS release describes the container, not the host.
- Inside a container, `toolbox` needs `flatpak-spawn` or host-spawn to reach the host's Podman. Prefer running `toolbox` from the host.
- Host paths from inside: `/run/host/...`.

## How to use it

```bash
toolbox create                       # default: fedora-toolbox:<host release>, named fedora-toolbox-<N>
toolbox create -d ubuntu -r 24.04 ubu   # other distro/release, custom name
toolbox create --image quay.io/toolbx-images/debian-toolbox:13 deb   # community image (see references/commands.md)
toolbox list                         # containers and images
toolbox enter [NAME]                 # interactive shell
toolbox run [-c NAME] CMD ARGS...    # one-shot command (scripts, agents)
toolbox rm [-f] NAME                 # remove container
toolbox rmi IMAGE                    # remove image
```

Rules of thumb:

- Inside the container, `sudo dnf install ...` needs no password. Installed tools exist only in the container.
- Use `toolbox run -c NAME cmd` for non-interactive work. It does not need a TTY.
- A container is named after its image; tags use hyphens (`fedora-toolbox:44` becomes `fedora-toolbox-44`).
- Config file `toolbox.conf(5)` (`~/.config/containers/toolbox.conf`) sets defaults such as `[general] distro`, `release`, `image`. Check `man toolbox.conf` before editing.
- Never edit `$HOME` dotfiles to fit one container. Install tools to `/usr/local/bin` or `/opt` in the container, not `~/.local/bin`, which the host also sees.

## Reaching the host from inside: host-spawn

`host-spawn` runs a command on the host from a container (a better
`flatpak-spawn --host`: it allocates a pty, forwards SIGWINCH, and passes
`$TERM` and `$PWD`).

```bash
host-spawn systemctl --user status      # run one host command
host-spawn                              # host shell
```

- Install inside the container: `scripts/install-host-spawn.sh` (needs sudo; places the binary in `/usr/local/bin`).
- Distrobox bundles it; there, use `distrobox-host-exec CMD`.
- Shims: `ln -s /usr/local/bin/host-spawn /usr/local/bin/podman` makes `podman` in the container run on the host. Put shims only outside `$HOME` (for example `/usr/local/bin`). A shim visible on the host would call itself in a loop.
- It needs `org.freedesktop.Flatpak` session-helper D-Bus access, which Toolbx provides by default.
- Also useful: `flatpak-xdg-utils` in the container, so `xdg-open` opens the host browser.

## Custom image workflow

Use when the same packages are installed repeatedly. See `assets/Containerfile`.

```bash
podman build --squash --tag localhost/mybox -f assets/Containerfile .
toolbox create --image localhost/mybox mybox
```

Keep the home directory empty in the image, keep `ENTRYPOINT []`, and keep
the Containerfile in step with what you install by hand. Full image
requirements are in `references/image-requirements.md`.

## Troubleshooting

Short list. Details and more cases in `references/troubleshooting.md`.

- `toolbox enter` hangs or fails after a host upgrade: `toolbox rm -f NAME`, then recreate. Files in `~` stay.
- GPU or NVIDIA problems: the image needs `ldconfig`; recreate after driver changes.
- Command not found that works on the host: the container has its own packages. Install it, or use `host-spawn`.
- `systemd` services do not run inside a Toolbx container.
- Rootless Podman storage trouble: `podman system migrate`, then `podman ps -a`.

## References

- `references/commands.md`: command and flag cheatsheet, container detection, config.
- `references/image-requirements.md`: what a custom image MUST/SHOULD have.
- `references/troubleshooting.md`: failure modes and fixes.
- `references/links.md`: upstream docs, articles, and the host-spawn repo.

## Assets and scripts

- `assets/Containerfile`: example custom image based on `fedora-toolbox`.
- `assets/toolbox.conf.example`: example config.
- `scripts/install-host-spawn.sh`: download, verify arch, and install host-spawn in a container.
- `scripts/toolbox-status.sh`: print where you are and list containers (host or container).
