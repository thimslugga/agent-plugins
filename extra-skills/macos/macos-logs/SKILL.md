---
name: macos-logs
description: >-
  Read, filter, collect, and analyze macOS logs — the Apple Unified Log via `log show` / `log stream` / `log collect`, predicate filtering, legacy flat files in /var/log, crash reports (.ips), and .logarchive bundles. Use this skill whenever a task touches a Mac and logs, diagnostics, or "what happened" questions — app or system crashes, kernel panics, unexpected reboots and shutdown causes, failed software updates or installs, login and authentication history, SSH / Screen Sharing / VNC access, Time Machine, MDM, Gatekeeper, XProtect, networking, or incident-response and forensic triage of a collected log archive. Trigger it even when the user only says "check the logs", "grab the logs", "why did my Mac restart", or names a symptom without ever mentioning logging — and trigger it before writing any `log` command, because the command has sharp edges (unbounded output, blocking streams, hidden log levels) that this skill exists to avoid.
---

# macOS Logs Skill

macOS logging is two systems layered on top of each other. Getting this wrong wastes the
most time, so anchor on it before doing anything else:

1. **The Apple Unified Log (AUL)** — since macOS 10.12 Sierra, nearly everything the system
   records goes here. It is a compressed binary store in `/var/db/diagnostics` (the
   `.tracev3` data) and `/var/db/uuidtext` (the string catalogs). You never read these files
   directly; you query them with the `log` command. This is where the answer usually is.
2. **A shrinking set of legacy flat files** in `/var/log` and `~/Library/Logs`. Most were
   redirected into the AUL, but a few were not and remain independently valuable —
   `install.log` above all.

`/var/log/system.log` is _not_ where the interesting content lives on a current macOS. It is
nearly empty. Do not start there and do not conclude "nothing was logged" from it.

## Operating rules for running `log` in an agent shell

These exist because the failure modes are expensive, not merely annoying.

- **Always bound the time range.** Every `log show` needs `--last` or `--start`/`--end`. The
  unified log holds tens of millions of records; an unbounded query can take many minutes and
  emit gigabytes of text into the context window. Start at `--last 15m` and widen only if the
  window is genuinely empty.
- **Never run `log stream` in the foreground.** It never exits on its own, so a plain call
  hangs the session until it is killed. macOS has no `timeout` binary by default (that's GNU
  coreutils), so bound it yourself:

  ```bash
  log stream --predicate 'process == "sshd"' --style ndjson > /tmp/sshd-stream.ndjson &
  STREAM_PID=$!
  sleep 30
  kill "$STREAM_PID" 2>/dev/null
  ```

  Prefer `log show` over `log stream` whenever the event has already happened. Streaming is
  only for reproducing a problem live.

- **Redirect to a file, then read selectively.** Pipe through `head`, `wc -l`, or the bundled
  summarizer rather than letting raw output land in context.

  ```bash
  log show --last 1h --style ndjson --predicate 'subsystem == "com.apple.TimeMachine"' \
    > /tmp/tm.ndjson
  wc -l /tmp/tm.ndjson
  ```

- **Use `--style ndjson` when anything will parse the output**; one JSON object per line, so
  `jq`, Python, or `scripts/aul_summarize.py` can consume it without a parser. Use
  `--style syslog` or `--style compact` only when a human is reading directly.
- **Prefer `sudo`.** Some entries are withheld from unprivileged callers. Reading
  `/var/db/diagnostics` directly additionally needs Full Disk Access for the calling terminal
  or agent binary — a common silent cause of thin or empty results on managed Macs.
- **Info and debug levels are excluded by default.** If a query returns nothing, re-run with
  `--info` before concluding the event wasn't logged. Debug messages are generally _not
  persisted to disk at all_, so they cannot be recovered retroactively — see "Message levels"
  below.

## Picking a source

| Question                                      | Go to                                                                          |
| --------------------------------------------- | ------------------------------------------------------------------------------ |
| Why did a macOS or app update fail?           | `/var/log/install.log` first, then AUL `softwareupdated` / `installd`          |
| Why did the Mac reboot or shut down?          | AUL, predicate on `"Previous shutdown cause"`                                  |
| Did an app crash, and where?                  | `~/Library/Logs/DiagnosticReports/*.ips` and `/Library/Logs/DiagnosticReports` |
| Who logged in, when, and how?                 | AUL — `loginwindow`, `logind`, `sshd`, `screensharingd`                        |
| Permissions / TCC prompt denials              | AUL — `process == "tccd"`                                                      |
| Gatekeeper or XProtect blocked something      | AUL — `syspolicyd`, `com.apple.xprotect`                                       |
| Anything else on a live Mac                   | AUL via `log show`                                                             |
| Anything on a disk image or captured evidence | Reconstruct a `.logarchive` — see `references/forensics-and-ir.md`             |

## The `log` command

Four subcommands carry almost all real work.

### `log show` — query what already happened

```bash
# Last 15 minutes, human-readable
sudo log show --last 15m --style syslog

# A specific window (interpreted in the machine's local time zone)
sudo log show --start "2026-09-13 22:00:00" --end "2026-09-14 02:00:00" --style syslog

# One process, including info-level messages, saved for analysis
sudo log show --last 2h --info --style ndjson \
  --predicate 'process == "softwareupdated"' > /tmp/su.ndjson

# Read a previously collected archive instead of the live system
log show --archive ~/Desktop/device.logarchive --last 1h --style syslog
```

Useful flags: `--info` and `--debug` (include those levels), `--style default|compact|syslog|json|ndjson`,
`--archive <path>`, `--color none` (strip ANSI when redirecting), `--signpost`, `--loss`,
`--backtrace`.

### `log stream` — watch it happen

```bash
sudo log stream --level info --predicate 'subsystem == "com.apple.sharing" AND category == "AirDrop"'
```

`--level default|info|debug` controls verbosity. Always background-and-kill it as shown above.

### `log collect` — snapshot the log for later or elsewhere

```bash
sudo log collect --last 2h --output ~/Desktop/device.logarchive
```

The resulting `.logarchive` is portable: hand it to another Mac, a forensics tool, or attach
it to a support case. Bound it with `--last`/`--start` or `--size`, or it will be enormous.
`sysdiagnose` produces one automatically at `system_logs.logarchive` inside its output bundle.

### `log config` — change what gets recorded

```bash
# Inspect current settings for a subsystem
sudo log config --status --subsystem com.apple.TimeMachine

# Turn on debug logging for one subsystem, reproduce the issue, then reset
sudo log config --mode "level:debug" --subsystem com.apple.TimeMachine
sudo log config --reset --subsystem com.apple.TimeMachine
```

Scope changes to a single subsystem and always reset afterwards; system-wide debug logging
degrades performance and burns through retention. Note that `--mode "system"` is not valid
syntax — modes take the form `level:<default|info|debug>`, `persist:<level>`, or
`private_data:on|off`.

## Predicate filtering

Predicates are `NSPredicate` expressions and are the difference between a five-second answer
and a five-minute one. Filtering with a predicate is dramatically cheaper than piping
everything through `grep`, because the filter is applied before decompression and formatting.

**Fields:** `eventMessage`, `messageType`, `eventType`, `process`, `processImagePath`,
`processIdentifier`, `sender`, `senderImagePath`, `subsystem`, `category`, `threadIdentifier`.

**Operators:** `==` `!=` `<` `>` `<=` `>=`, `AND`/`&&`, `OR`/`||`, `NOT`/`!`, `CONTAINS`,
`BEGINSWITH`, `ENDSWITH`, `LIKE`, `MATCHES`, `IN`.

String comparisons are case- and diacritic-sensitive by default. Append `[c]`, `[d]`, or
`[cd]` to relax that — `eventMessage CONTAINS[c] "failed"` is usually what you actually want.

```bash
# Combine fields with AND
sudo log show --last 24h --predicate \
  'process == "screensharingd" AND eventMessage CONTAINS "Authentication: FAILED"'

# Case-insensitive substring across everything
sudo log show --last 30m --info --predicate 'eventMessage CONTAINS[c] "certificate"'

# Several processes at once
sudo log show --last 1h --predicate 'process IN {"sshd", "logind", "loginwindow"}'
```

Quote the whole predicate in single quotes and use double quotes inside it, so the shell
leaves it alone.

If a predicate is rejected, the exit status is non-zero and the message says so — test new
predicates against `--last 1m` before committing to a long window, and consult `man log` and
`man 5 NSPredicate`-style docs rather than guessing.

### Message levels

| Level   | Enabled by default | Destination                           |
| ------- | ------------------ | ------------------------------------- |
| Default | Always             | Disk                                  |
| Info    | Yes                | Memory (persisted only in some cases) |
| Debug   | No                 | Not stored                            |
| Error   | Always             | Disk                                  |
| Fault   | Always             | Disk                                  |

This table explains two recurring surprises: info-level messages may age out of memory before
you query, and debug messages are simply absent unless you enabled them with `log config`
_before_ the event, or you were watching with `log stream --level debug` at the time.

Filtering by level is inconsistent across macOS releases. Try these forms in order and use the
first that is accepted:

```bash
--predicate 'messageType == "Error"'     # string form
--predicate 'messageType == error'       # bare enum form
--predicate 'messageType == 16'          # numeric: 0 default, 1 info, 2 debug, 16 error, 17 fault
```

When in doubt, skip level filtering in the predicate, export `--style ndjson`, and filter on
the `messageType` field afterwards — `scripts/aul_summarize.py` does exactly this.

## Private data

Entries containing user names, hostnames, paths, or other identifying values are redacted to
`<private>` by default. This is deliberate, and it is the single most common reason a log line
looks useless.

To unmask, install a configuration profile enabling private data logging for the _specific
subsystem_ under investigation, reproduce the issue, then remove the profile. Do not leave it
on system-wide. On current macOS the profile is the supported mechanism;
`sudo log config --mode "private_data:on"` is blocked or ineffective on many releases.

## Legacy flat files still worth reading

`install.log` is the important one — it survives reboots and records installer work performed
while nothing else was watching.

```bash
# Update-related entries, including rotated history
grep -iE "softwareupdate|installer|PackageKit" /var/log/install.log
zgrep -iE "softwareupdate|installer" /var/log/install.log.*.gz

# Watch an install as it runs
tail -f /var/log/install.log
```

Others that still carry content: `wifi.log`, `appfirewall.log`, `fsck_apfs.log`,
`DiskUtility.log`. Full map with forensic value ratings in `references/log-locations.md`.

## Crash reports

`.ips` files in `~/Library/Logs/DiagnosticReports/` (user) and
`/Library/Logs/DiagnosticReports/` (system, includes kernel panics). Each file is a one-line
JSON header followed by a JSON body — parse the two halves separately:

```bash
head -1 report.ips | jq '{app: .app_name, version: .app_version, ts: .timestamp}'
tail -n +2 report.ips | jq '.exception, .termination'
```

## Bundled resources

Read these when the task goes past the basics above:

- `references/log-locations.md` — full filesystem map of log paths, what each contains, which
  are legacy, and BSM audit logs in `/var/audit`.
- `references/predicate-cookbook.md` — ready-to-run predicates by task: authentication, SSH,
  Screen Sharing, sudo, TCC, kernel extensions, MDM, Gatekeeper, networking, updates, plus the
  known subsystem/category names worth memorizing.
- `references/troubleshooting-playbooks.md` — step-by-step investigations for the recurring
  cases: unexpected reboot, failed update, app crash, login failure, slow boot, Time Machine.
  Includes the shutdown-cause code table.
- `references/forensics-and-ir.md` — acquisition from live systems and disk images,
  reconstructing a `.logarchive`, retention and volume expectations, third-party parsers.

Scripts (run them, don't read them, unless modifying):

- `scripts/mac_log_triage.sh` — bounded triage collector. Gathers system facts, shutdown
  causes, install.log excerpts, error/fault slices, and crash report inventory into one
  directory. `./mac_log_triage.sh -t 6 -o ~/Desktop/triage` (`-t` hours, `-a` to also build a
  `.logarchive`, `-p` for an extra predicate).
- `scripts/aul_summarize.py` — reads `log show --style ndjson` output and reports the top
  processes, subsystems, and recurring error/fault messages. Standard library only.
  `log show --last 1h --style ndjson | python3 scripts/aul_summarize.py --top 15`

## Traps that repeatedly cost time

- Concluding "nothing was logged" after querying without `--info`.
- Querying `/var/log/system.log` on a modern Mac and finding it empty. Expected. Use the AUL.
- Expecting debug messages retroactively. They were never written.
- `grep`-ing gigabytes of `log show` output instead of using a predicate.
- Forgetting retention: the unified log typically covers only the last ~7–30 days, scaled to
  disk size. If the incident is older, the data is gone unless an archive was collected.
- Treating `<private>` as a bug rather than a policy.
- Assuming `/var/log/kernel.log` or `/var/log/asl/` exist. They do not on current macOS.
- Reading a `.logarchive` collected from a much newer macOS on a much older one — parsing can
  fail or silently drop records.
