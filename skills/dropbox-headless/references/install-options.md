# Install options by distribution

All routes install the same proprietary daemon into the user's home, `~/.dropbox-dist`. The packages only add the `dropbox` CLI, a desktop file and a file-manager plugin, and then download the daemon
on first start.

| Route                                   | Root needed | Pulls in GUI libraries | Use on a server                                                   |
| --------------------------------------- | ----------- | ---------------------- | ----------------------------------------------------------------- |
| Official tarball                        | No          | No                     | **Recommended.** Same on every x86_64 glibc distribution.         |
| `dropbox start -i` (from `dropbox.py`)  | No          | No                     | Good. Adds a GPG signature check when `python3-gpg` is installed. |
| Fedora RPM `nautilus-dropbox`           | Yes         | Yes (Nautilus, GTK)    | Avoid on servers. Fine on a workstation.                          |
| Ubuntu/Debian `.deb` `nautilus-dropbox` | Yes         | Yes (Nautilus, GTK)    | Avoid on servers.                                                 |

## Official tarball (any distribution)

```bash
cd ~ && curl -fsSL "https://www.dropbox.com/download?plat=lnx.x86_64" | tar xzf -
```

The URL redirects to a versioned file such as `dropbox-lnx.x86_64-<version>.tar.gz` on `edge.dropboxstatic.com`. It extracts to `~/.dropbox-dist/`, which holds `dropboxd` and a
`dropbox-lnx.x86_64-<version>/` directory.

To inspect before you extract, save it to its own empty directory first:

```bash
dir=$(mktemp -d) && curl -fsSL -o "$dir/dropbox.tar.gz" "https://www.dropbox.com/download?plat=lnx.x86_64"
tar tzf "$dir/dropbox.tar.gz" | head        # all paths must start with .dropbox-dist/
tar xzf "$dir/dropbox.tar.gz" -C ~ && rm -r "$dir"
```

## Fedora

- Workstation, Server, Cloud: use the tarball. Install Python for the CLI if missing: `sudo dnf install python3`.
- Fedora Atomic (Silverblue, Kinoite), CoreOS and IoT: use the tarball. The home directory is writable, so no `rpm-ostree` layering and no reboot are needed. Home is `/var/home/<user>`; `%h` in the
  unit resolves it.
- SELinux in enforcing mode does not block a user-run daemon in the home directory. If the Dropbox folder is on a custom mount, run `restorecon -Rv ~/Dropbox` after you mount it.
- The RPM repo is `https://linux.dropbox.com/fedora/<release>/`. It installs `nautilus-dropbox`, which needs Nautilus. Use it only on a desktop.

## Ubuntu and Debian

- Use the tarball. Install Python for the CLI if missing: `sudo apt install python3`.
- The `.deb` from `https://www.dropbox.com/install-linux` and the `nautilus-dropbox` package in Ubuntu multiverse and Debian contrib pull in Nautilus and GTK. Avoid them on a server.
- Ubuntu Server and minimal Debian use `systemd-logind`, so `loginctl enable-linger` works.

## Other distributions

- Arch, openSUSE, RHEL, Rocky, Alma: tarball, same commands.
- Alpine and other musl systems: not supported by the binary.
- Containers: run the daemon as a non-root user with a persistent volume for both `~/.dropbox` and `~/Dropbox`. Losing `~/.dropbox` unlinks the device. Inside a container there is usually no systemd
  user manager; run `dropboxd` as the container's main process instead.

## Source

There is no source build of the daemon: it is closed source. Only the CLI and the Nautilus plugin are open (`github.com/dropbox/nautilus-dropbox`, GPL). "Install from source" means build that package
with `./configure && make`, which still downloads the binary daemon. On a server, the tarball plus `dropbox.py` gives the same result with no build.

## Local user versus service account

- Personal machine: run Dropbox as the user who uses the files.
- Shared server: create a dedicated account, for example `sudo useradd -m -s /bin/bash dropbox`, then `sudo loginctl enable-linger dropbox`. Log in as that user (`sudo machinectl shell dropbox@`) to
  run the install and `systemctl --user` commands. Give other users access with group permissions on `~dropbox/Dropbox`, not by running the daemon as root.
- Several Dropbox accounts on one host: one Linux user per account. Each user has its own `~/.dropbox`, `~/Dropbox` and user service.
