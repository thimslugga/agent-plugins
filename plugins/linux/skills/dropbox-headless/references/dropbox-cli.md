# dropbox.py command reference

`dropbox.py` is the official command-line client for the Linux daemon. It is a single Python 3 file. It does not sync anything itself: it talks to a running `dropboxd` over the socket in
`~/.dropbox/`.

## Where to get it

| Source                                                 | Use it?                                                                                   |
| ------------------------------------------------------ | ----------------------------------------------------------------------------------------- |
| `https://linux.dropbox.com/packages/dropbox.py`        | Yes. Built, runnable copy.                                                                |
| `/usr/bin/dropbox` from the `nautilus-dropbox` package | Same script, installed by the distro package.                                             |
| `dropbox.in` in `github.com/dropbox/nautilus-dropbox`  | No. Build template with `@PACKAGE_VERSION@` placeholders. Read it to see the source only. |

```bash
curl -fsSL -o ~/.local/bin/dropbox https://linux.dropbox.com/packages/dropbox.py
chmod +x ~/.local/bin/dropbox
```

Run `dropbox help` for the list and `dropbox help <command>` for details.

## Commands

Commands marked *daemon* need a running `dropboxd`. Without it they print "Dropbox isn't running!".

| Command | Needs | What it does |
| --- | --- | --- |
| `status` | daemon | One-line state: `Up to date`, `Syncing N files`, `Starting...`, `Connecting...`, or the link URL if not linked. |
| `running` | - | Exit code 1 if the daemon runs, 0 if not. This is the reverse of normal shell logic; in scripts, prefer `systemctl --user is-active dropbox.service`. |
| `filestatus [-l] [-a] [FILE...]` (alias `stat`) | daemon | Sync state per file: `up to date`, `syncing`, `unwatched`, `unsyncable`. |
| `ls [FILE...]` | daemon | Like `ls`, with sync state colors. |
| `exclude [list]` | daemon | List folders excluded by selective sync. |
| `exclude add DIR...` | daemon | Stop syncing DIR here and delete the local copy. Paths must be inside the Dropbox folder. |
| `exclude remove DIR...` | daemon | Sync DIR again. |
| `throttle DOWN UP` | daemon | DOWN is `unlimited` or KB/s. UP is `unlimited`, `auto` or KB/s. |
| `lansync y\|n` | daemon | Turn LAN sync on or off. Turn it off on cloud VMs. |
| `proxy MODE [TYPE] [HOST] [PORT] [USER] [PASS]` | daemon | MODE `none`, `auto`, `manual`; TYPE `http`, `socks4`, `socks5`. A password ends up in shell history. |
| `sharelink FILE` | daemon | Print a shared link for FILE. |
| `version` | - | Daemon version (from `~/.dropbox-dist/VERSION`) and CLI version. |
| `update` | - | Download the latest daemon to `~/.dropbox-dist`. Not needed normally: the daemon updates itself. To update the CLI, download `dropbox.py` again. |
| `start [-i]` | - | Start the daemon. `-i` downloads it first; GPG check only if `python3-gpg` is installed. |
| `stop` | daemon | Stop the daemon. |
| `autostart y\|n` | - | Write or remove `~/.config/autostart/dropbox.desktop`. Desktop logins only. |
| `help [COMMAND]` | - | Help. |

## Rules when systemd manages the daemon

- Use `systemctl --user start|stop|restart dropbox.service`, not `dropbox start` or `dropbox stop`. `dropbox stop` makes the process exit, and `Restart=always` starts it again. `dropbox start` outside
  the unit makes a second, unmanaged starter.
- Do not use `dropbox autostart`. The systemd unit with `WantedBy=default.target` and linger is the autostart.
- `dropbox start -i` is still useful once, with `python3-gpg` installed, to download the daemon with a signature check instead of the plain tarball pipe. Stop that process right after
  (`dropbox stop`), then enable the service.
