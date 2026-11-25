---
name: podman-quadlet
description: Deploy and operate containers in production with Podman using rootless containers and systemd via Quadlet. Use this skill whenever the user works with Podman, Quadlet, '.container'/'.pod'/'.network'/'.volume' unit files, rootless containers, running a container as a systemd service, podman-compose, converting docker-compose or 'docker run' commands into Podman/Quadlet, or building container images for Podman (especially on Amazon Linux 2023). Trigger it even when the user says things like "run this container as a service", "keep this container alive across reboots", "set up auto-updating containers", or mentions subuid/subgid, pasta/slirp4netns networking, or SELinux volume labels (:Z/:z), even if they never say the word "Quadlet". Also use it when the user has a Containerfile/Dockerfile and wants to deploy it on a Linux server without Docker or a background daemon.
---

# Podman: production containers with rootless + Quadlet

This skill is for running containers as durable services on a Linux host using Podman, the daemonless container engine. The target workflow is rootless containers managed by systemd through Quadlet, which is the modern, recommended way to run Podman containers as services (it replaced the older `podman generate systemd` approach).

## Mental model

A few ideas make everything else click:

- **Daemonless.** Unlike Docker, there is no always-running root daemon. Each container is a direct child process of the user (or of systemd) that launched it. If nothing is keeping the process alive, it stops. This is why systemd integration is not optional polish in production: systemd is what supervises, restarts, and boots your containers.
- **Rootless by default.** A normal unprivileged user can run containers. Inside the container, processes can think they are root, but on the host they map to a harmless high-numbered UID. Think of it like a hotel handing your guest a block of internal room numbers: the guest can assign "room 0" (container root) to someone, but it is just an internal label and grants no authority over the actual building (the host).
- **Quadlet is declarative.** You write a short `.container` file describing the container (image, ports, volumes, env), and a systemd generator turns it into a full `.service` unit at boot or on reload. You describe the *what*; systemd handles the *running and re-running*. It is the difference between writing a recipe card versus standing at the stove all day.
- **Docker-compatible where it counts.** The CLI mirrors Docker (`alias docker=podman` covers most casual use), and a Containerfile is just a Dockerfile. The differences that matter in production are rootless networking, SELinux labels, and systemd integration, all covered here.

## The production workflow

This is the canonical path. Most tasks are some slice of it.

1. **Build or pull an image.** Build from a Containerfile (Amazon Linux 2023 base recommended) or pull a fully-qualified image like `docker.io/library/postgres:16`. Always use fully-qualified names in production: auto-update and reproducibility depend on it. See `references/building-images.md`.
2. **Prepare the rootless host once.** Confirm subuid/subgid ranges, enable linger so the user's services survive logout and start at boot, and decide how privileged ports are handled. This is a one-time setup per user per host. See `references/rootless-setup.md`.
3. **Write a Quadlet unit.** Drop a `.container` (and optionally `.network`, `.volume`, `.pod`) file into the systemd directory. This is the heart of the deployment. See `references/quadlet.md`.
4. **Activate and verify.** `systemctl --user daemon-reload`, then start and enable the service, then check status and logs. When a unit fails to appear, the dry-run generator tells you exactly why (covered in the Quadlet reference).
5. **Operate it.** Wire up secrets, health checks, logging, auto-update, and backups. See `references/operations.md`.

## Quick command reference

Podman's verbs mirror Docker's. The ones you reach for constantly:

```bash
podman pull docker.io/library/nginx:1.27        # fetch an image (use full names)
podman build -t myapp:1.0 -f Containerfile .     # build from a Containerfile
podman run -d --name web -p 8080:80 nginx:1.27   # run detached (ad hoc; prefer Quadlet for services)
podman ps -a                                     # list containers (running and stopped)
podman logs -f web                               # follow a container's logs
podman exec -it web /bin/bash                    # shell into a running container
podman inspect web                               # full JSON state (filter with --format)
podman images                                    # list local images
podman system df                                 # disk usage by images/containers/volumes
podman unshare cat /proc/self/uid_map            # run a command inside your user namespace
```

For services, you rarely use `podman run` directly. You write a Quadlet file and let systemd run it:

```bash
systemctl --user daemon-reload                   # regenerate units after editing a Quadlet file
systemctl --user enable --now web.service        # start now and on boot (file web.container -> web.service)
systemctl --user status web.service              # is it healthy?
journalctl --user -u web.service -f              # follow the service log
```

Note the naming rule: a file named `web.container` produces a service named `web.service`. The service name comes from the filename, not from `ContainerName=`.

## Choosing your setup

**Rootless or rootful?** Default to rootless. It is the safer choice and works for the large majority of workloads. Reach for rootful (units in `/etc/containers/systemd/`, managed with plain `systemctl`) only when you genuinely need host-level capabilities: binding privileged ports without sysctl changes, certain device passthrough, or integrating with host services that demand root. The rootless reference explains the tradeoffs and the workarounds that let most "needs root" cases stay rootless.

**Single container or a pod?** Use a plain `.container` for an independent service. Use a `.pod` (with several `.container` files joined to it) when a group of containers must share a network namespace and lifecycle, for example an app plus its sidecar, addressing each other over `localhost`. A pod is Podman's nod to the Kubernetes pod concept. If two containers just need to talk to each other by name, a shared custom network (not a pod) is usually the cleaner choice.

**Which Quadlet unit type?** Start with `.container`. Add `.network` when you want a named bridge network for DNS-based service discovery between containers. Add `.volume` when you want Quadlet to manage a named volume's lifecycle. Use `.kube` only if you already have Kubernetes YAML you want to run as-is. The Quadlet reference has the full table.

## Reference files

Read these as the task demands; do not load them all up front.

- **`references/quadlet.md`** - The systemd integration. Unit types, the `[Container]`/`[Pod]`/`[Service]`/`[Install]` sections, dependencies between units, full annotated examples, and the dry-run debugging workflow. Read this for anything involving running a container as a service.
- **`references/rootless-setup.md`** - One-time host prep and the rootless-specific landmines: subuid/subgid, linger, user systemd, privileged ports, pasta networking (the current default) and its caveats, SELinux volume labels, and storage. Read this when setting up a host or debugging "works as root but not rootless" issues.
- **`references/building-images.md`** - Building images, with Amazon Linux 2023 as the base. The base-vs-minimal distinction (full `dnf` versus `microdnf`), multi-stage builds, layer hygiene, running as a non-root user inside the image, and pushing to a registry (including ECR). Read this when authoring or fixing a Containerfile.
- **`references/operations.md`** - Day-two operations: secrets, volumes and backups, health checks wired into systemd restarts, journald logging, auto-update with rollback, and a troubleshooting playbook. Read this once a service is running and needs to be operated safely.

## Gotchas that bite almost everyone

Keep these in mind; each is explained in detail in the referenced file. They are the difference between a deployment that survives a reboot and one that quietly does not.

- **No `[Install]` section means the service never starts on boot.** A Quadlet `.container` with no `[Install]` `WantedBy=` can be started by hand but will not auto-start. For rootless, use `WantedBy=default.target`. (quadlet.md)
- **Forgetting linger means rootless services die at logout and never start at boot.** Run `loginctl enable-linger <user>` once. (rootless-setup.md)
- **SELinux blocks volume writes unless you label them.** On SELinux hosts (RHEL, Fedora, AL2023), a bind-mounted volume needs `:Z` (private) or `:z` (shared) or the container gets permission-denied on files it should own. (rootless-setup.md)
- **Pasta (the default rootless network since Podman 5) copies the host IP and does no NAT.** This changes inter-container and container-to-host reachability versus the old slirp4netns. Use a custom network for container-to-container DNS. (rootless-setup.md)
- **Auto-update needs a fully-qualified image name and the timer enabled.** `AutoUpdate=registry` does nothing on its own without `podman-auto-update.timer`. (operations.md)
- **Editing the generated `.service` file directly is a trap.** It is regenerated on every `daemon-reload`. Edit the `.container` file and reload. (quadlet.md)
- **Minimal AL2023 images ship `microdnf` (symlinked as `dnf`), not full `dnf`.** Some subcommands like `swap` and `localinstall` are missing, which breaks Dockerfiles copied from full-image examples. (building-images.md)
