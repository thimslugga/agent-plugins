---
name: distrobox
description: >-
  Create, enter, run commands in, assemble, export apps from, upgrade, and troubleshoot Distrobox containers (`distrobox create/enter/list/rm/stop/assemble/ephemeral/upgrade`, `distrobox-export`, `distrobox-host-exec`) on Fedora (Desktop/Server/Silverblue/Kinoite/IoT) and other hosts with Podman or Docker. Use when the user mentions distrobox, `distrobox-host-exec`, `distrobox.ini` manifests, or needs any distro's userland, systemd inside a container, a separate HOME, GPU/NVIDIA passthrough, or exported apps on an immutable host. For plain Toolbx use the `fedora-toolbox` skill instead.
---

# Distrobox

## What it is

Distrobox is a wrapper around Podman, Docker, or Lilipod that creates
containers tightly integrated with the host. They share your user, `$HOME`,
network, Wayland/X11 sockets, audio, USB devices, D-Bus, SSH agent, journal,
and `/dev`. Use any OCI image: Debian, Ubuntu, Arch, Alpine, Fedora, Alma,
openSUSE, and more. It follows the same idea as Toolbx but is more flexible.

It is not a sandbox. The container can read and write your home. With Docker,
or Podman/Lilipod with `--root`, root inside the container can change
host-level state. Prefer rootless Podman. Do not run untrusted code in it.
For isolation, use plain Podman, Quadlet, or a tool built for sandboxing.

## When to use it

- Fedora (Desktop, Server, Silverblue, Kinoite, IoT, CoreOS), Steam Deck, Ubuntu, etc. that needs a mutable package environment.
- Another distro, release, or architecture (`--platform linux/arm64` with qemu).
- Systemd or an init system inside the container (`--init`).
- A separate `$HOME` per container (`--home`).
- Declarative, repeatable sets of containers (`distrobox assemble` with a `distrobox.ini` manifest).
- GUI apps or CLIs from a container exported to the host menu or `PATH` (`distrobox-export`).

Use plain Toolbx instead when you want the simplest Fedora-only dev shell
with no extra options (see the `toolbox` skill).

## First: find where you are, and which version

```bash
echo "${CONTAINER_ID:-host}"        # set inside a distrobox
distrobox --version                 # stable 1.x is shell based
```

- Inside a container, `CONTAINER_ID` is set. The OS release describes the container, not the host.
- Stable is 1.x. The latest release is 1.8.2.6 (2026-11-23, branch `legacy`); the host had 1.8.2.5 when this skill was written. The 1.8.2.6 tag still prints `1.8.2.5` from `--version`, so tell the two apart by the 1.8.2.6 changes (for example no `echo -e` in `distrobox-init`). `distrobox.it` and the `legacy` branch docs match it.
- GitHub `main` is a 2.x Go rewrite that the README calls a release candidate. Its docs differ: for example, it reads `distrobox.conf` and `~/.distroboxrc` as literal `key=value` INI (no `$HOME` or `$PATH` expansion, no shell logic), while 1.x sources them as shell. Do not apply `main` docs to a 1.x host. Read `legacy` branch docs for 1.x.

## How to use it

```bash
distrobox create -n NAME -i IMAGE              # create (prompts before pulling)
distrobox create -n NAME -i IMAGE --yes        # non-interactive
distrobox enter NAME                           # interactive login shell
distrobox enter NAME -- CMD ARGS               # run one command (use in scripts/agents)
distrobox list                                 # (alias: ls)
distrobox stop NAME [--yes]
distrobox rm [-f] NAME [--rm-home]
distrobox ephemeral -i IMAGE -- CMD            # throwaway container, removed on exit
distrobox upgrade NAME | --all | --running
distrobox generate-entry NAME [--delete]       # app-menu entry
distrobox assemble create --file distrobox.ini # batch from a manifest
distrobox create --clone OLD -n NEW            # duplicate or rename
```

Key `create` flags (check `distrobox create --help` on the host):

| Flag | Purpose |
| --- | --- |
| `-i/--image`, `-n/--name` | Image and container name. Default image in 1.8: `registry.fedoraproject.org/fedora-toolbox:latest`. |
| `--pull/-p`, `--yes/-Y` | Always pull; no prompts. |
| `--home/-H DIR` | Separate `$HOME` (keeps host home clean). |
| `--volume SRC:DST[:ro]` | Extra mounts. |
| `--init/-I` | Systemd or OpenRC inside. Implies `--unshare-process`; host processes are hidden. May need `--additional-packages "systemd ..."`. |
| `--additional-packages/-ap` | Packages installed at first start. |
| `--init-hooks`, `--pre-init-hooks` | Commands at the end or start of init (for example enable EPEL). |
| `--additional-flags/-a` | Pass-through to Podman/Docker (`--platform`, `--env`, `--gpus all`). |
| `--nvidia` | Integrate host NVIDIA drivers. |
| `--root/-r` | Rootful container. Never use `sudo distrobox`. |
| `--unshare-all` (or `-devsys/-groups/-ipc/-netns/-process`) | Reduce sharing; needed for Docker/Podman/LXC inside. |
| `--dry-run/-d` | Print the generated container-manager command. |

Rules of thumb:

- Pass non-interactive intent explicitly: `--yes`, `DBX_NON_INTERACTIVE=1`, and `distrobox enter NAME -- cmd`.
- Install tools in `/usr/local/bin` or `/opt` in the container. Shared `~/.local/bin` leaks into the host.
- Config files (later wins): `/usr/share/distrobox/distrobox.conf`, `/usr/etc/distrobox/distrobox.conf`, `/etc/distrobox/distrobox.conf`, `~/.config/distrobox/distrobox.conf`, `~/.distroboxrc`. Env overrides: `DBX_CONTAINER_MANAGER`, `DBX_CONTAINER_IMAGE`, `DBX_CONTAINER_NAME`, `DBX_CONTAINER_ALWAYS_PULL`, `DBX_CONTAINER_CUSTOM_HOME`, `DBX_NON_INTERACTIVE`, `DBX_SKIP_WORKDIR`, `DBX_SUDO_PROGRAM`.
- Use the `--yes` flag in agents. A prompt will hang a non-interactive run.

## Host interaction

- `distrobox-host-exec CMD` (inside the container) runs a command on the host. It wraps host-spawn and offers to install it if missing (`--yes/-Y`, automatic in non-interactive shells). With no command it opens `$SHELL` on the host.
- Shim a host command: `sudo ln -s /usr/bin/distrobox-host-exec /usr/local/bin/podman` (or `docker`, `flatpak`, `systemctl`). The shim must live outside the host's view of `$HOME`, or it will call itself.
- `distrobox-export --app NAME` or `--bin PATH --export-path DIR` (inside) exposes an app or binary on the host. Add `--delete` to undo. Electron apps may need `--extra-flags "--foreground"`.
- Copy text to the host clipboard: install `xsel` (Xorg) or `wl-clipboard` (Wayland) in the container.
- X11 "cannot open display": on the host run `xhost +si:localuser:$USER`; add it to `~/.distroboxrc` to persist.

## Nested and special setups

Short forms. Full commands are in `references/recipes.md`.

- Systemd container: `distrobox create -i docker.io/almalinux/8-init --init -n test`.
- Docker, Podman, or LXC inside: rootful container plus `--init` (Docker, LXC) plus `--unshare-all`.
- Other architecture: install qemu-user-static and binfmt, then `--additional-flags --platform=linux/aarch64`.
- Save and restore a configured container: `podman container commit -p NAME IMG; podman save IMG | gzip > IMG.tar.gz`.
- Resource limits after creation: `systemctl --user set-property libpod-$UUID.scope MemoryMax=2G`.

## Troubleshooting

Short list. Details in `references/troubleshooting.md`.

- Prompt hangs in a script: add `--yes` or `DBX_NON_INTERACTIVE=1`.
- Enter fails after a host upgrade: `distrobox rm -f NAME` and recreate. `~` is kept (unless `--home` plus `--rm-home`).
- `systemd` missing inside: recreate with `--init` and the needed packages.
- NVIDIA missing: recreate with `--nvidia`, or use nvidia-container-toolkit via `--additional-flags "--gpus all"`.
- Slow create on old kernels (< 5.11) rootless Podman: use `fuse-overlayfs`.

## References

- `references/commands.md`: command, config, and manifest cheatsheet.
- `references/recipes.md`: init system, Docker/Podman/LXC inside, proxy, rootful, architecture, GPU, save/restore, limits.
- `references/troubleshooting.md`: failure modes and fixes.
- `references/toolbox-vs-distrobox.md`: when to choose which.
- `references/links.md`: upstream docs and related projects.

## Assets and scripts

- `assets/distrobox.ini.example`: example `assemble` manifest (keys verified against the 1.x docs).
- `assets/distrobox.conf.example`: example config.
- `scripts/distrobox-status.sh`: print context, version, and containers.
- `scripts/install-distrobox.sh [-p PREFIX] [-u] [VERSION]`: install (or `-u` remove) a stable 1.x release under `~/.local` when the host package lags upstream. Refuses 2.x. Run it from the host.
