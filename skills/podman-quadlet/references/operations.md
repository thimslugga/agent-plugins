# Operating Podman services in production

Once a container runs as a Quadlet service, the work shifts to operating it safely: secrets, persistent data, health, logs, updates, and recovery. This reference covers day-two operations.

## Contents
- Secrets
- Volumes and backups
- Health checks wired into systemd
- Logging with journald
- Auto-update and rollback
- Monitoring and disk usage
- Updating a deployed service
- Troubleshooting playbook

## Secrets

Never put real secrets directly in a Quadlet file or in `Environment=` lines: those values are world-readable in the unit file and visible in `podman inspect` and process listings. Podman has a secret store for this.

Create a secret (from a file or stdin, so it never lands in shell history):
```bash
printf '%s' "$DB_PASSWORD" | podman secret create db_password -
podman secret ls
```

Consume it in a Quadlet `.container` file, either as an env var or as a mounted file:
```ini
# As an environment variable inside the container
Secret=db_password,type=env,target=POSTGRES_PASSWORD
Secret=db_password,type=mount,target=/run/secrets/db_password
```

For non-sensitive configuration, `EnvironmentFile=%h/.config/app/app.env` is fine and keeps values out of the unit file itself. Reserve the secret store for actual credentials. For larger setups, secrets can be sourced from an external manager (the store supports drivers), but the built-in store covers most single-host needs.

## Volumes and backups

Two kinds of persistent storage:

- **Named volumes** (`Volume=app-data.volume:/data` or `app-data:/data`): Podman owns the storage under `~/.local/share/containers`. Labeled correctly for SELinux automatically. Preferred for data the container owns.
- **Bind mounts** (`Volume=%h/data:/data:Z`): a host path. You control the location, but you must handle SELinux labels (`:Z`/`:z`) and UID mapping yourself. Use when the host needs direct access to the files.

The [web example](quadlet.md) mounts `app-data.volume`, whose default Podman volume name is `systemd-app-data`. Use that name for both export and import. If the unit sets `VolumeName=`, use its configured name instead.

Stop writes to the volume or take an application-consistent snapshot before a file-level backup. To export the quiesced example volume:

```bash
podman volume export systemd-app-data --output "app-data-$(date +%F).tar"
```

On a recovery host, before starting the service, import the chosen archive into a new volume. The import runs only if creation succeeds, so an existing volume is left alone.

```bash
podman volume create systemd-app-data &&
    podman volume import systemd-app-data app-data-2026-06-12.tar
```

For a running PostgreSQL database, use a logical dump. Run this Bash script from the backup directory. It publishes the dated file only after both the dump and compression succeed. A failed run removes the temporary file and preserves any earlier backup for that day.

```bash
#!/usr/bin/env bash
set -e -o pipefail
backup="appdb-$(date +%F).sql.gz"
tmp=$(mktemp "./${backup}.XXXXXX")
trap 'rm -f -- "$tmp"' EXIT
podman exec app-db pg_dump -U postgres appdb | gzip > "$tmp"
mv -- "$tmp" "$backup"
```

Schedule the script with a systemd timer or cron. Verify recoverability by restoring a backup into a separate database.

## Health checks wired into systemd

A health check alone only labels the container healthy or unhealthy; it does not restart anything. To make systemd act on a failed check, combine the health directives with `HealthOnFailure=kill`. When the check fails enough times, Podman kills the container, and because the service has `Restart=always`, systemd brings it back:

```ini
[Container]
HealthCmd=curl -fsS http://localhost:8080/healthz
HealthInterval=30s
HealthTimeout=5s
HealthRetries=3
HealthStartPeriod=20s
HealthOnFailure=kill
Notify=healthy

[Service]
Restart=always
TimeoutStartSec=120
```

This gives you self-healing: an app that hangs but does not crash still gets recycled. Without `HealthOnFailure=kill`, a hung-but-running process stays "up" forever and `Restart=` never triggers, which is a common reason a "monitored" service silently serves errors.

Check health state:
```bash
podman healthcheck run web                      # run the check now
podman inspect web --format '{{.State.Health.Status}}'   # healthy / unhealthy / starting
```

## Logging with journald

By default Podman sends container stdout/stderr to the systemd journal, so logs land next to the rest of your system logs and rotate under journald's policy.

```bash
journalctl --user -u web.service -f             # follow
journalctl --user -u web.service -n 200          # last 200 lines
journalctl --user -u web.service --since "1 hour ago"
journalctl --user -u web.service -p err          # only error priority and above
```

journald handles rotation centrally; you do not manage per-container log files. If you need logs shipped elsewhere, point your log forwarder at the journal rather than at files. For rootful services, drop `--user`.

## Auto-update and rollback

For unattended registry updates, configure the image, the service, and the timer:

1. The image is a **fully-qualified name with a moving tag** (`registry.example.com/myorg/web:1.4`, not a bare name or a frozen digest).
2. The unit opts in: `AutoUpdate=registry` in the `[Container]` section (equivalently the label `io.containers.autoupdate=registry`).
3. Enable the packaged timer for scheduled checks:
   ```bash
   systemctl --user enable --now podman-auto-update.timer
   ```

Use `local` instead of `registry` when the image is built on the host and you want updates to trigger off the local image changing rather than a registry pull.

Dry-run and manual control:
```bash
podman auto-update --dry-run        # show what would update, change nothing
podman auto-update                  # update and restart now
journalctl --user -u podman-auto-update.service -n 50   # what the timer did
```

By default, `podman auto-update` rolls back to the previous image if the systemd restart fails. Set `Notify=healthy` alongside the health check so startup waits for the first successful probe. Allow enough `TimeoutStartSec=` for the image pull, application startup, and probe. Once systemd has accepted startup, a later health failure follows `HealthOnFailure=` and `Restart=` and can restart the same image.

For anything important, stage rollouts: update a canary host first, watch it, then let the rest follow, rather than pointing every host's auto-update at the same moving tag and updating the whole fleet at once.

## Monitoring and disk usage

```bash
podman ps                                  # running containers and their status
podman ps -a --format '{{.Names}}\t{{.Status}}'   # include stopped, custom columns
systemctl --user list-units 'podman*'      # all podman-related units at a glance
podman system df                           # space used by images, containers, volumes
podman stats --no-stream                   # one-shot CPU/memory snapshot
```

Reclaim space carefully (this removes unused data):
```bash
podman image prune                         # dangling images only
podman system prune                        # unused images, stopped containers, networks
podman system prune --volumes              # also unused volumes (verify first; data loss)
```

Run prunes deliberately, especially with `--volumes`, since an "unused" volume may just be temporarily detached.

## Updating a deployed service

The clean update loop for a Quadlet-managed service:

```bash
vim ~/.config/containers/systemd/web.container   # change the Image= tag or other settings
systemctl --user daemon-reload                   # regenerate the unit
systemctl --user restart web.service             # apply
systemctl --user status web.service              # verify it came back healthy
```

If you only changed the image tag, restart pulls the new image. If you changed structural settings (network, volumes), the restart recreates the container with them. Always `daemon-reload` after editing the file; the restart alone will not pick up file changes.

## Troubleshooting playbook

Work from the outside in. The first command resolves most "the unit will not start" cases.

1. **Did the unit even generate?** A syntax error makes systemd skip the file silently.
   ```bash
   /usr/lib/systemd/system-generators/podman-system-generator --user --dryrun 2>&1 | grep -A30 web.container
   ```
2. **What does systemd say?** Status shows the recent failure and exit code.
   ```bash
   systemctl --user status web.service
   journalctl --user -u web.service -n 100 --no-pager
   ```
3. **What does the container say?** Application-level errors live here.
   ```bash
   podman logs web
   ```
4. **Is it a permissions/SELinux problem?** Permission-denied on a volume usually means a missing `:Z`/`:z` label. Check the host audit log on SELinux systems:
   ```bash
   sudo ausearch -m avc -ts recent
   ```
5. **Is it a rootless boot problem?** If it ran interactively but not after reboot, check linger and look for the service in the target's direct dependencies:
   ```bash
   loginctl show-user "$USER" --property=Linger  # expect Linger=yes
   systemctl --user show default.target --property=Wants --value  # expect web.service among the names
   ```
6. **Inspect or shell in for anything else.**
   ```bash
   podman inspect web                             # full state, mounts, network, env
   podman exec -it web /bin/sh                     # poke around inside
   ```

Common symptom to likely cause:

| Symptom | Likely cause |
|---------|--------------|
| Unit not found after edit | Forgot `daemon-reload`, or syntax error (run the dry-run) |
| Starts by hand, not on boot | Missing `[Install] WantedBy=`, or linger not enabled |
| Permission denied on a mounted dir | Missing SELinux label `:Z`/`:z` on the volume |
| Container restarts in a tight loop | Image's command exits immediately, plus `Restart=always` |
| Port bind fails | Privileged port (<1024) under rootless, or port already in use |
| Containers cannot reach each other | On default pasta net; put them on a shared custom network |
| Auto-update does nothing | Timer not enabled, or image name not fully qualified |
| "no subuid ranges found" | Missing `/etc/subuid` and `/etc/subgid` entries for the user |
