# Command cheatsheet

Verify flags with `toolbox <cmd> --help` and `man toolbox-<cmd>` on the
target machine. Versions differ.

| Task | Command |
| --- | --- |
| Create default | `toolbox create` |
| Create named | `toolbox create NAME` |
| Other distro/release | `toolbox create -d DISTRO -r RELEASE NAME` |
| Custom or remote image | `toolbox create -i IMAGE NAME` |
| Enter | `toolbox enter [NAME]` (or `-d`/`-r` to pick by distro/release) |
| Leave | `exit` or Ctrl+D. Prompt shows a diamond inside a toolbox. |
| Run one command | `toolbox run [-c NAME] [-d DISTRO] [-r RELEASE] CMD...` |
| List | `toolbox list` (`-c` containers only, `-i` images only) |
| Remove container | `toolbox rm [-f] NAME` / `--all` |
| Remove image | `toolbox rmi IMAGE` / `--all`; `-f` also removes containers made from it |
| Man pages | `man toolbox`, `man toolbox-create`, `man toolbox.conf` |

Without options, `toolbox create` uses the image matching the host release,
and falls back to a Fedora image if none matches. The `toolbox` command itself
is forwarded to the host (via `flatpak-spawn`), so it works inside a container.

## Images

Name pattern: container name = image name, tag joined with `-`.

Use `--distro` and `--release` for these (maintained with Toolbx):

| Distro | Example | Registry |
| --- | --- | --- |
| Fedora | `toolbox create -d fedora -r 45` | `registry.fedoraproject.org/fedora-toolbox` |
| Arch Linux | `toolbox create -d arch` | `quay.io/toolbx/arch-toolbox` |
| Ubuntu | `toolbox create -d ubuntu -r 26.04` | `quay.io/toolbx/ubuntu-toolbox` |
| RHEL UBI | `toolbox create -d rhel -r 10.2` | `registry.access.redhat.com/ubi<N>/toolbox` (Red Hat; RHEL 8, 9, 10) |

`registry.access.redhat.com/ubi8/toolbox` and `ubi9/toolbox` exist for
aarch64, ppc64le, s390x, and x86_64.

Community images (`github.com/toolbx-images/images`, published as
`quay.io/toolbx-images/<distro>-toolbox:<tag>`) use `--image`:

| Distro | Tags (snapshot, check the repo) |
| --- | --- |
| AlmaLinux | 10, 9, 8 (EPEL on) |
| Alpine | edge, 3.24, 3.23, 3.22 |
| Amazon Linux | 2023, 2 (EPEL on for 2 only) |
| CentOS Stream | stream10, stream9 (EPEL on) |
| Debian | unstable, testing, 13, 12 |
| openSUSE | tumbleweed |
| Rocky Linux | 10, 9, 8 (EPEL on) |
| Wolfi | latest |

```bash
toolbox create --image quay.io/toolbx-images/debian-toolbox:13
toolbox enter debian-toolbox-13
```

Optional: verify sigstore signatures for `quay.io/toolbx-images` by adding
the project's public key to `registries.d` and `policy.json` (see the repo
README for the exact key and files).

## Detect the environment

```bash
test -f /run/.toolboxenv          # true inside a Toolbx container
cat /run/.containerenv            # name, image, engine metadata
podman inspect --format '{{index .Config.Labels "com.github.containers.toolbox"}}' NAME
```

## What is shared with the host

Home directory, Wayland/X11 sockets, network (Avahi, CA certs), removable
media, journal, SSH agent, D-Bus, `/dev`, udev database, ulimits, Kerberos
KCM cache. Host root is at `/run/host`. These files sync from the host:
`/etc/host.conf`, `/etc/hosts`, `/etc/localtime`, `/etc/machine-id`,
`/etc/resolv.conf`, `/etc/timezone`.

## Build and commit images

```bash
podman build --squash --tag localhost/NAME -f Containerfile .
podman commit --squash CONTAINER localhost/NAME   # snapshot a hand-edited container
```

## Toolbox vs distrobox

| | Toolbx | Distrobox |
| --- | --- | --- |
| Goal | Simple dev/debug shell, tight Fedora fit | Any image, more options (init, extra mounts, export apps) |
| Home | Shared | Shared by default, can be separate (`--home`) |
| Host exec | host-spawn / flatpak-spawn | `distrobox-host-exec` (bundles host-spawn) |
| Systemd inside | No | Optional (`--init`) |
| No-systemd host | n/a | `--unshare-process` |
