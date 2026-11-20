---
name: dropbox-headless
description: Install, link, run and manage the Dropbox sync daemon (dropboxd) on a headless Linux server with no desktop, as a systemd user service. Covers what Dropbox is, where the Dropbox folder lives (~/Dropbox), the x86_64 tarball install, the dropbox.py CLI, account linking over SSH, lingering, selective sync and troubleshooting on Fedora, Ubuntu, Debian and other distributions. Use when someone asks to set up, start, link, autostart, check or fix Dropbox on a server, VPS, NAS, container host or any machine without a GUI, or asks about dropboxd, ~/.dropbox-dist or dropbox.py. Do NOT use for the Dropbox HTTP API or SDK (dropbox-sdk-python), for rclone, or for desktop installs with a file manager.
---

# Dropbox on a headless Linux server

## What Dropbox is

Dropbox is a commercial file sync service. A local daemon, `dropboxd`, keeps one folder on disk in sync with the user's Dropbox account. The Linux daemon is closed source. It runs as a normal user,
not as root, and it needs no GUI.

Four parts matter on a server:

| Part          | Path                       | What it is                                                                                 |
| ------------- | -------------------------- | ------------------------------------------------------------------------------------------ |
| Daemon        | `~/.dropbox-dist/dropboxd` | Launcher script for the proprietary sync binary. The daemon updates itself in place.       |
| State         | `~/.dropbox/`              | Account link, config, sync database, PID file and command socket. Do not edit or share it. |
| Synced folder | `~/Dropbox`                | The folder that syncs. Default path is `$HOME/Dropbox` (capital D).                        |
| CLI           | `dropbox.py`               | Python 3 script from Dropbox that talks to the running daemon over its socket.             |

### Where the Dropbox folder is

- Default: `~/Dropbox`, so `/home/<user>/Dropbox` (or `/var/home/<user>/Dropbox` on Fedora Atomic and IoT).
- Some setups use lowercase `~/dropbox`. Dropbox does not create that name by itself. It comes from a symlink, a moved folder or a different tool. Check both names. Do not assume one.
- Accounts with a team space can show `~/Dropbox (Personal)` and `~/Dropbox (<Team>)` instead.
- The headless daemon has no option to choose a different path at link time. To keep data on another disk, mount or bind-mount that disk at `~/Dropbox` *before* you link the account. A symlinked
  `~/Dropbox` is not reliable.

To find the real path on a linked machine:

```bash
python3 -c 'import json,os;print(json.load(open(os.path.expanduser("~/.dropbox/info.json")))["personal"]["path"])'
ls -ld ~/Dropbox ~/dropbox 2>/dev/null
```

## Requirements

- Linux on **x86_64 only**. There is no official 32-bit or ARM (aarch64, Raspberry Pi) build. `dropbox.py` fails with "Platform not supported" on other architectures. Check with `uname -m`.
- glibc. The binary does not run on musl distributions (Alpine) without a compatibility layer.
- A supported file system for `~/Dropbox`: ext4, XFS, Btrfs, ZFS or eCryptfs. NFS, SMB and FUSE mounts are not supported.
- Python 3 for `dropbox.py`.
- Outbound HTTPS to `*.dropbox.com` and `*.dropboxstatic.com`.
- A browser on *any* device to approve the link. The server does not need one.
- systemd with user services (`systemctl --user`). This skill uses systemd user units only. Do not write SysV init scripts, Upstart jobs, `rc.local` entries, cron `@reboot` lines, or
  `dropbox.py autostart` (that only writes a desktop autostart file for GUI logins).

## Procedure

Run every step as the user who owns the Dropbox folder. Do not run `dropboxd` with `sudo` or as root: it creates root-owned files in `~/.dropbox` and `~/Dropbox`.

The bundled script `scripts/install-dropbox-headless.sh` does steps 1 to 3 and is safe to run again. Run it with `--help` first, then with `--dry-run`. It stops before it changes anything if a Dropbox
daemon already runs outside the service, or if the systemd user manager cannot be reached. `--reinstall` downloads a fresh daemon, stops the service, replaces `~/.dropbox-dist` and starts the
service again. Do the steps by hand when the user wants to see each one.

### 1. Install the daemon

Use the official tarball. It works the same on Fedora, Ubuntu, Debian, Arch, RHEL and others, and it needs no root.

```bash
cd ~ && curl -fsSL "https://www.dropbox.com/download?plat=lnx.x86_64" | tar xzf -
~/.dropbox-dist/dropboxd --version 2>/dev/null || cat ~/.dropbox-dist/VERSION
```

The URL has no space: `download?plat=lnx.x86_64`. Some copied guides show `download? plat=` and fail.

`wget -O - "<url>" | tar xzf -` works the same as the `curl` line. Read [references/install-options.md](references/install-options.md) for the distro packages (`nautilus-dropbox` on Fedora and Ubuntu)
and why they are a poor fit for a server.

### 2. Install the CLI

```bash
mkdir -p ~/.local/bin
curl -fsSL -o ~/.local/bin/dropbox https://linux.dropbox.com/packages/dropbox.py
chmod +x ~/.local/bin/dropbox
dropbox version
```

Make sure `~/.local/bin` is on `PATH`. A name of `dropbox` or `dropbox.py` both work; `dropbox` matches the packaged command.

Use `linux.dropbox.com/packages/dropbox.py`. Do not use `dropbox.in` from the `dropbox/nautilus-dropbox` GitHub repo directly: it is a build template with `@PACKAGE_VERSION@` and `@DESKTOP_FILE_DIR@`
placeholders. Command reference: [references/dropbox-cli.md](references/dropbox-cli.md).

### 3. Install the systemd user service

Copy [assets/dropbox.service](assets/dropbox.service) to `~/.config/systemd/user/dropbox.service`, then:

```bash
systemctl --user daemon-reload
systemctl --user enable --now dropbox.service
```

Keep the service as the only thing that starts the daemon. Do not also run `dropbox start` or `~/.dropbox-dist/dropboxd &`. Two starters fight over the PID file and socket.

### 4. Keep it running without a login session

A user service stops when the user's last session ends, unless lingering is on:

```bash
sudo loginctl enable-linger "$USER"
loginctl show-user "$USER" --property=Linger   # expect Linger=yes
```

On many systems a user can enable linger for themself without `sudo`. Without linger the service starts at boot only after the user logs in, and stops when they log out.

If `systemctl --user` fails with "Failed to connect to bus" in an `su` or `sudo -u` shell, log in directly over SSH, or use `machinectl shell <user>@`, or set `XDG_RUNTIME_DIR=/run/user/$(id -u)`.

### 5. Link the account

On the first start the daemon is not linked. It prints a link URL and retries every few seconds:

```text
This computer isn't linked to any Dropbox account...
Please visit https://www.dropbox.com/cli_link_nonce?nonce=<NONCE> to link this device.
```

Get the URL from the journal or the CLI:

```bash
journalctl --user -u dropbox.service -n 50 --no-pager | grep -o 'https://www.dropbox.com/cli_link_nonce?nonce=[^ ]*' | tail -1
dropbox status
```

Give the URL to the user. They open it in any browser, sign in, and approve. The nonce is a one-time secret: show it only to the user, and do not write it to files, commits or logs. After approval the
log shows "This computer is now linked to Dropbox. Welcome <name>", and `~/Dropbox` appears.

### 6. Check it

```bash
systemctl --user status dropbox.service
dropbox status          # "Up to date", "Syncing ...", "Starting...", ...
dropbox filestatus ~/Dropbox
ls ~/Dropbox
```

## Day-to-day operations

| Task                           | Command                                                          |
| ------------------------------ | ---------------------------------------------------------------- |
| Start, stop, restart           | `systemctl --user start\|stop\|restart dropbox.service`          |
| Logs                           | `journalctl --user -u dropbox.service -f`                        |
| Sync state                     | `dropbox status`                                                 |
| Skip a folder (selective sync) | `dropbox exclude add ~/Dropbox/Big`                              |
| List or undo exclusions        | `dropbox exclude list`, `dropbox exclude remove ~/Dropbox/Big`   |
| Limit bandwidth (KB/s)         | `dropbox throttle 2000 500` or `dropbox throttle unlimited auto` |
| Turn off LAN sync              | `dropbox lansync n`                                              |
| Shared link                    | `dropbox sharelink ~/Dropbox/file.pdf`                           |
| Versions                       | `dropbox version`                                                |

On a small disk, exclude large folders right after linking, before the first sync downloads them. `exclude` deletes the local copy only; the files stay in the cloud.

### Unlink or move to another account

```bash
systemctl --user stop dropbox.service
mv ~/.dropbox ~/.dropbox.bak     # unlinks this machine; keep until the new link works
systemctl --user start dropbox.service   # prints a new link URL
```

Also remove the old device under dropbox.com, Settings, Security. Leave `~/Dropbox` in place to reuse data, or move it away for a clean sync. Never delete `~/Dropbox` while the daemon runs: the
deletes sync to the cloud.

### Uninstall

```bash
systemctl --user disable --now dropbox.service
rm ~/.config/systemd/user/dropbox.service && systemctl --user daemon-reload
rm -rf ~/.dropbox-dist ~/.local/bin/dropbox
```

Ask the user before you remove `~/.dropbox` (account link) or `~/Dropbox` (their files).

## Troubleshooting

Read [references/troubleshooting.md](references/troubleshooting.md) for inotify limits, "Dropbox isn't running!", the file system warning, SELinux, permission errors, self-update restarts and missing
link URLs.

## Not covered here

- Programmatic API access: use the official SDK, `pip install dropbox` (`github.com/dropbox/dropbox-sdk-python`). It needs an app key and OAuth tokens and does not sync a folder.
- Non-x86_64 hosts or mount-on-demand: suggest `rclone` with its Dropbox backend instead.
