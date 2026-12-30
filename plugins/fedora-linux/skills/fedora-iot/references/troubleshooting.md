# Troubleshooting by symptom

Choose probes that test the current hypothesis. Use bounded output and the
relevant service/boot. If access is denied, distinguish missing permissions
from missing data; request elevation only for the needed evidence.
Read-only image/composefs mounts may report 100% usage by design. Check free
space on the backing writable filesystem and the actual failed write's mount
before diagnosing disk exhaustion. Agent sandbox mounts may also be read-only
while the corresponding host path is writable.

| Symptom | First probes | Interpretation and next step |
| --- | --- | --- |
| Installer fails on read-only `/usr` | `findmnt -T /usr`; deployment status | Choose user-space tooling, a development container, or the host's image/package mechanism. Do not remount the image writable as the default fix. |
| New package/command is absent | Deployment status; `rpm -q PACKAGE`; `command -v TOOL` | Distinguish staged packages, different binary names, wrong execution context, and missing PATH entries. |
| Update is stuck or fails | `rpm-ostree status`; `journalctl -b -u rpm-ostreed -n 100 --no-pager` | Separate active transaction, repository metadata/dependency error, trust failure, space exhaustion, DNS, and clock problems. Preserve the original error and pending work. |
| Service fails | Correct manager's status, unit definition, and recent unit journal | Check executable paths, environment, dependencies, identity, and permissions. Reloading units does not restart them. |
| Quadlet service not found | Source location; generator diagnostics from installed man page | Check manager scope and unsupported syntax before writing a replacement generated unit. |
| Container permission denied | Mount ownership/labels; device/group access; targeted AVC logs | Identify discretionary permissions, user namespace mapping, or SELinux before changing security settings. |
| Device disappears or I/O fails | `lsblk`; `udevadm info`; `journalctl -k -b -n 100 --no-pager` | Check stable device identity, driver, power, media errors, and architecture-specific support. Avoid bootloader/firmware edits without a matching diagnosis. |
| Disk full | `df -h / /var /boot`; `df -i / /var`; `podman system df`; targeted directory sizes | Identify the full mount and consumer. Do not prune volumes, images, deployments, or logs before identifying ownership and recovery needs. |
| DNS or network unavailable | `nmcli general status`; `nmcli device status`; `ip route`; `getent hosts HOST` | Separate link, route, DNS, and endpoint problems; a host ping is not an application check. |
| TLS/repository trust fails | `timedatectl status`; exact client error; configured trust/origin | Check clock sync and expected signing/TLS trust; do not bypass verification to make the error disappear. |

## Boot failures, reboot loops, or unexpected fallback

Compare `rpm-ostree status` (or the actual image manager's status) with the
expected deployment. Use `journalctl --list-boots`, then targeted logs from
`journalctl -b -1` when the prior boot is retained. An empty prior journal
does not prove the earlier boot was healthy; persistent logging may be absent.

Inspect `rpm -q greenboot greenboot-default-health-checks` and discover local
units with `systemctl list-unit-files 'greenboot*' 'redboot*' --no-pager`.
Read the installed implementation's configuration and recent health-check
journal. Legacy Greenboot and the Rust implementation differ; do not paste
the old list of unit-enabling commands onto every host.

Required health checks can drive retry/reboot/fallback; wanted checks are
advisory. Check the failing script and its dependencies. Offline devices need
health checks that reflect their intended connectivity, rather than an
unconditional external-service requirement. Do not manually run an unfamiliar
health-check hook without inspecting it: hooks can mutate state. Do not mask
Greenboot or change bootloader counters simply to silence a failure.

If SSH is unavailable, use the established serial/local/out-of-band console
and known-good boot entry. Preserve journal/error evidence before repair.
Watchdog, unstable power, and failing media can resemble an update regression.

## Network changes on a remote device

Inspect the active NetworkManager connection, routes, firewall zone, and SSH
listener before altering them. Never print connection secrets or dump keyfiles.
Use a tested NetworkManager checkpoint/rollback mechanism if available, or
an established console recovery path, when a change could sever access.
Do not restart networking as a generic DNS repair. Verify the actual remote
service and reconnect path after an authorized change.

## SELinux evidence

Use `getenforce` and `ls -Z`/`ls -Zd` on the specific resource. When authorized
and available, inspect recent denials with
`sudo ausearch -m AVC,USER_AVC -ts recent`. A missing audit tool or restricted
journal is an evidence gap. Do not immediately generate allow rules with
`audit2allow`; first test labels, ownership, namespaces, and supported policy.

Stop repeating a failed remedy when evidence points to another layer.
State the specific blocker if permissions, console access, a reboot window,
or unavailable repositories prevent verification; continue independent work
that does not require that capability.

## Sources

- [Greenboot Rust implementation and current hook behavior](https://github.com/fedora-iot/greenboot-rs)
- [Legacy Greenboot and implementation transition](https://github.com/fedora-iot/greenboot)
- [NetworkManager nmcli reference](https://www.networkmanager.dev/docs/api/latest/nmcli.html)
- [Fedora IoT documentation](https://docs.fedoraproject.org/en-US/iot/)
