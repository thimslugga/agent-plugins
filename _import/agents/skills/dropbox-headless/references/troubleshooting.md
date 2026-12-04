# Troubleshooting dropboxd on a headless server

Start with these three commands:

```bash
systemctl --user status dropbox.service
journalctl --user -u dropbox.service -n 100 --no-pager
dropbox status
```

| Symptom | Cause | Fix |
| --- | --- | --- |
| `Failed to connect to bus` from `systemctl --user` | `su`/`sudo -u` shell has no user session. | SSH in as the user, or `sudo machinectl shell <user>@`. |
| Service stops when you log out, or does not start at boot | Linger is off. | `sudo loginctl enable-linger <user>`. |
| `Dropbox isn't running!` from the CLI | Daemon is down, or CLI runs as a different user. | Check `systemctl --user status dropbox.service`. Run the CLI as the same user as the daemon. |
| No link URL in the log | Already linked, or the log scrolled. | `dropbox status` prints the URL while unlinked. If linked, `~/.dropbox/info.json` exists. |
| Link URL changes each time | The daemon makes a new nonce after a restart. | Use the newest URL. Do not restart while the user approves. |
| `Unable to monitor entire Dropbox folder hierarchy` | inotify watch limit too low. | Raise `fs.inotify.max_user_watches`; see below. |
| Warning about an unsupported file system | `~/Dropbox` is on NFS, SMB, FUSE or similar. | Move it to local ext4, XFS, Btrfs or ZFS. Network file systems are not supported. |
| `Platform not supported` from `dropbox.py` | Not x86_64. | No official build. Use `rclone` instead. |
| Daemon exits and starts again every few hours | Self-update. The daemon replaces `~/.dropbox-dist` and restarts. | Expected with `Restart=always`. Do not make `~/.dropbox-dist` read-only. |
| Unit fails with `status=203/EXEC` | `~/.dropbox-dist/dropboxd` missing or not executable. | Install the tarball again. |
| `Permission denied` in `~/.dropbox` or `~/Dropbox` | The daemon once ran as root. | `sudo chown -R <user>: ~/.dropbox ~/.dropbox-dist ~/Dropbox`, then restart. |
| Two daemons, socket errors | Service plus `dropbox start` or a desktop autostart file. | Stop all, remove `~/.config/autostart/dropbox.desktop`, start only the service. |
| Disk fills on first sync | Full account downloads by default. | `dropbox exclude add` large folders before or during the first sync. |
| Missing `libglapi.so.0` on minimal images | Rare dependency of some daemon builds. | `dnf install mesa-libglapi` or `apt install libglapi-mesa`. |

## SELinux (Fedora, RHEL)

A daemon run by a user in the home directory runs unconfined and is not blocked. If something is denied, read it before you change policy:

```bash
sudo ausearch -m avc -ts recent | grep -i dropbox
```

Fix labels with `restorecon -Rv ~/Dropbox`. Do not set SELinux to permissive to make Dropbox work.

## Clean reset (keeps cloud data)

```bash
systemctl --user stop dropbox.service
mv ~/.dropbox ~/.dropbox.bak
rm -rf ~/.dropbox-dist
cd ~ && curl -fsSL "https://www.dropbox.com/download?plat=lnx.x86_64" | tar xzf -
systemctl --user start dropbox.service     # link again with the new URL
```

The existing `~/Dropbox` folder is reused and checked against the cloud. Delete `~/.dropbox.bak` when the new link works.

## inotify watch limit

Dropbox needs one inotify watch per folder. The default limit is too low for large accounts:

```bash
echo 'fs.inotify.max_user_watches=524288' | sudo tee /etc/sysctl.d/90-dropbox.conf
sudo sysctl --system
systemctl --user restart dropbox.service
```

## Stray daemons

To find a daemon that runs outside the service:

```bash
systemctl --user stop dropbox.service
pgrep -u "$USER" -a dropbox     # read the list before you kill anything
```
