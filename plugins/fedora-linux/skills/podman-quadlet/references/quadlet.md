# Quadlet: running Podman containers under systemd

Quadlet is Podman's built-in systemd generator. You write a declarative unit file (`.container`, `.pod`, `.network`, `.volume`, and others), and at boot or on `daemon-reload` a generator reads it and produces a real systemd `.service` unit. This is the recommended way to run Podman in production. The older `podman generate systemd` command still exists but is legacy; do not use it for new work.

## Contents
- How the generator works
- Where files live (rootless vs rootful)
- Service naming
- Unit type reference
- The `[Container]` section
- `[Unit]`, `[Service]`, `[Install]` sections
- Dependencies between units
- Full example: rootless web app
- Full example: a pod with two containers
- The dry-run debugging workflow
- Lifecycle commands
- Common mistakes

## How the generator works

When Podman is installed it registers a systemd generator. At boot and on every `systemctl daemon-reload`, systemd runs `/usr/libexec/podman/quadlet`, which scans the Quadlet directories, parses each unit file, and writes a generated `.service` unit into a runtime location. systemd then treats those services like any other. You never write the `.service` file by hand and you never edit the generated one.

The flow: `web.container` (you write this) -> generator -> `web.service` (generated) -> `podman` runs the container under systemd supervision.

## Where files live

The directory determines whether the service is rootless or rootful.

- **Rootless** (recommended): `~/.config/containers/systemd/` and managed with `systemctl --user`.
- **Rootful**: `/etc/containers/systemd/` (or `/usr/share/containers/systemd/` for vendored units), managed with plain `systemctl`.

A rootless unit runs as your user with no root involvement. A rootful unit runs as root. Pick the directory accordingly; the same file content works in either, aside from the `[Install]` target (see below).

## Service naming

The generated service name is the filename with its extension swapped for `.service`:

- `web.container` -> `web.service`
- `db.container` -> `db.service`
- `cache.pod` -> `cache-pod.service` (pods get a `-pod` suffix)

`ContainerName=` inside the file sets the Podman container's name (what `podman ps` shows). It does not change the service name. Keep the filename meaningful, because that is the handle you use with `systemctl`.

## Unit type reference

| Extension | Manages | Use when |
|-----------|---------|----------|
| `.container` | A single container | The common case: one service in one container |
| `.pod` | A pod (shared netns for grouped containers) | Several containers must share `localhost` and a lifecycle |
| `.network` | A named Podman network | You want DNS-based discovery between containers |
| `.volume` | A named Podman volume | You want Quadlet to create/manage a volume's lifecycle |
| `.build` | An image built from a Containerfile | Build-from-source as a managed unit |
| `.image` | A pulled image | Pre-pull an image as a dependency of other units |
| `.kube` | Pods/containers from a Kubernetes YAML | You already have k8s YAML to run as-is |

Most deployments use `.container` alone, or `.container` plus a `.network` and one or more `.volume` units.

## The `[Container]` section

This is where the container is described. Almost every key maps to a `podman run` flag, so anything you know from the CLI translates. Put comments on their own lines. Quadlet treats a trailing `#` and its text as part of the value.

```ini
[Container]
Image=docker.io/library/postgres:16
ContainerName=app-db
PublishPort=5432:5432
# Quadlet creates the named volume. The config directory is a read-only bind mount.
Volume=app-db.volume:/var/lib/postgresql/data
Volume=%h/config:/etc/app:ro,Z
Network=app.network
Environment=TZ=UTC
# Read non-sensitive settings from the file and supply the password as a Podman secret.
EnvironmentFile=%h/.config/app/db.env
Secret=db_password,type=env,target=POSTGRES_PASSWORD
Exec=postgres -c max_connections=200
User=1000:1000
HealthCmd=pg_isready -U postgres
HealthInterval=30s
HealthRetries=3
AutoUpdate=registry
Label=app=db
PodmanArgs=--shm-size=256m
```

`%h` expands to the user's home directory, `%t` to the runtime directory (`XDG_RUNTIME_DIR`). These make units portable across users. Repeatable keys (`Volume`, `PublishPort`, `Environment`, `Network`, `Label`) can appear on multiple lines.

`PodmanArgs=` passes raw arguments to `podman run`. Reach for it only when no dedicated key exists, because the generator cannot reason about what those args do.

## `[Unit]`, `[Service]`, `[Install]` sections

systemd handles ordering and restart policy. Quadlet applies the supported `[Install]` directives when it generates the service.

```ini
[Unit]
Description=Application database

[Service]
Restart=always
TimeoutStartSec=90
# Quadlet sets Type and ExecStart for you; do not set those

[Install]
WantedBy=default.target
```

For boot activation, use `WantedBy=default.target` for a user service or `WantedBy=multi-user.target` for a system service. On reload, Quadlet creates the target's dependency on the service. Use `systemctl --user start` to start it immediately.

`Restart=always` (or `on-failure`) is what turns a one-shot run into a supervised service. Without it, a crash is permanent until you intervene.

## Dependencies between units

Quadlet understands references between its own units and wires up the systemd ordering automatically. When a `.container` references a `.network` or `.volume` by its unit name, Quadlet adds the dependency so the network or volume is ready first:

```ini
[Container]
Network=app.network
Volume=app-data.volume:/data
```

For ordering against other containers (for example, an API that should start after its database), use plain systemd directives in `[Unit]`:

```ini
[Unit]
Requires=app-db.service
After=app-db.service
```

`Requires=` makes the dependency mandatory (stopping the db stops the api). `After=` only orders startup. Be aware that "started" does not mean "ready to accept connections"; for true readiness, the dependent service should retry its connection, or the database unit can use a readiness probe with `Notify=healthy` so systemd waits for the probe to pass.

## Full example: rootless web app with its own network and volume

Place these three files in `~/.config/containers/systemd/`. Substitute your image and create the referenced environment file. The example assumes the image includes `curl` and serves `/healthz` on port 8080.

`app.network`:
```ini
[Network]
# Quadlet creates a bridge network named systemd-app by default.
# Containers joined to it can resolve each other by ContainerName via DNS.
[Install]
WantedBy=default.target
```

`app-data.volume`:
```ini
[Volume]
# A named volume managed by Quadlet. Backed by ~/.local/share/containers storage.
[Install]
WantedBy=default.target
```

`web.container`:
```ini
[Unit]
Description=Web application
After=network-online.target

[Container]
Image=registry.example.com/myorg/web:1.4.2
ContainerName=web
Network=app.network
PublishPort=8080:8080
Volume=app-data.volume:/var/lib/app
EnvironmentFile=%h/.config/app/web.env
HealthCmd=curl -fsS http://localhost:8080/healthz
HealthInterval=30s
HealthRetries=3
HealthOnFailure=kill
Notify=healthy
AutoUpdate=registry

[Service]
Restart=always
TimeoutStartSec=120

[Install]
WantedBy=default.target
```

Activate:
```bash
systemctl --user daemon-reload
systemctl --user start web.service
systemctl --user status web.service
```

## Full example: a pod with two containers

When two containers must share a network namespace and address each other over `localhost`, put them in a pod. Note that `PublishPort=` for a pod goes on the `.pod` file, not the member containers.

`app.pod`:
```ini
[Pod]
PodName=app
PublishPort=8080:8080

[Install]
WantedBy=default.target
```

`api.container`:
```ini
[Container]
Image=registry.example.com/myorg/api:2.0
Pod=app.pod

[Install]
WantedBy=default.target
```

`cache.container`:
```ini
[Container]
Image=docker.io/library/valkey:8
Pod=app.pod

[Install]
WantedBy=default.target
```

Quadlet links each member container to the pod and orders them correctly. You manage them through their individual services plus the generated `app-pod.service`.

## The dry-run debugging workflow

This is the highest-value troubleshooting command in all of Quadlet. When you edit a unit and the service does not appear after `daemon-reload`, the file has a parse error and systemd silently skipped it. The dry-run generator prints the generated output and the errors:

```bash
# Rootless
/usr/lib/systemd/system-generators/podman-system-generator --user --dryrun

# Rootful
/usr/lib/systemd/system-generators/podman-system-generator --dryrun

# Narrow to one unit
/usr/lib/systemd/system-generators/podman-system-generator --user --dryrun 2>&1 | grep -A30 web.container
```

If your unit prints with no error, the syntax is fine and the problem is elsewhere (image pull, port conflict, volume permission). If it errors or is absent, the message points at the offending line.

## Lifecycle commands

```bash
systemctl --user daemon-reload              # always run after editing a Quadlet file
systemctl --user start web.service          # start now
systemctl --user restart web.service        # restart (use after pulling a new image manually)
systemctl --user stop web.service           # stop
systemctl --user status web.service         # state, recent log lines, PID
journalctl --user -u web.service -f         # follow logs
journalctl --user -u web.service -n 100     # last 100 lines
```

For rootful units, drop `--user`.

## Common mistakes

- **Editing the generated `.service` file.** It is overwritten on every reload. Edit the `.container` file instead, then `daemon-reload`.
- **Missing boot dependency.** To have the target start this service directly, add `WantedBy=default.target` (rootless) or `multi-user.target` (rootful).
- **Forgetting `daemon-reload`.** Editing a Quadlet file changes nothing until the generator reruns. Reload, then restart the service.
- **Expecting `ContainerName=` to set the service name.** It does not. The filename does.
- **Setting `ExecStart=` or `Type=` yourself.** Quadlet generates these. Setting them manually conflicts with the generator.
- **Short-lived images with `Restart=always` and no `Exec`.** If the image's default command exits immediately, systemd will restart it forever in a tight loop. Make sure the container runs a long-lived process.
- **Skipping the dry-run when a unit "disappears."** A silent skip almost always means a syntax error the dry-run will name for you.
