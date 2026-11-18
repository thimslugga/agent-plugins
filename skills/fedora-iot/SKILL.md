---
name: fedora-iot
description: >-
  Operate and troubleshoot Fedora IoT hosts: identify the deployment model, choose host or user-space tooling, manage updates and systemd/Podman workloads, and diagnose boot, network, storage, and SELinux problems. Use when Fedora IoT host behavior affects the task; ordinary application edits on a Fedora machine do not need this skill.
---

# Fedora IoT Skill

Treat the device as an image-based host with persistent state and potentially
limited storage, intermittent networking, and remote-only access. Do not infer
its release, architecture, update mechanism, or permissions from this skill.
An agent sandbox can expose the host's files while restricting mounts, D-Bus,
and SELinux visibility. Treat those observations as execution-context limits;
do not conclude that the real host is broken or has SELinux disabled.

## Establish the execution context

Start with `cat /etc/os-release`, `uname -m`, `id`, and
`systemd-detect-virt --container`. A container's OS release describes that
container; it does not establish the host's edition. Check `/run/ostree-booted`
and inspect `rpm-ostree status` where available. If bootc is installed, also
inspect `bootc status`; binary presence alone does not identify the owner of
OS updates. A failed or forbidden probe leaves the state unknown.

Use `bash scripts/host-summary.sh` relative to this skill directory for a
bounded, best-effort snapshot. It uses no sudo, writes no report, and does not
install tools or collect application logs. Review its output before sharing;
deployment origins and unit names can reveal local infrastructure.

Distinguish the booted deployment, a staged next boot, and a fallback. In JSON,
select the deployment marked `booted`, rather than assuming index zero.
Record the actual architecture before selecting binaries, images, or firmware.

## Choose the correct layer

| Need | Preferred location or mechanism |
| --- | --- |
| Project dependency | Project environment or container; keep its lockfile conventions |
| Agent/developer CLI | Existing user tool manager or `~/.local/bin`; check licensing, architecture, and PATH as needed |
| Application or edge workload | Podman, with Quadlet for systemd-managed operation |
| Host driver, service, or system integration | Package layering on an rpm-ostree-managed host, or the established image build on a bootc-managed host |
| System configuration | `/etc`, using service drop-ins where appropriate |
| Persistent service data | `/var` or an explicitly provisioned persistent volume |

`/usr` is normally image-managed. `/etc` is writable configuration with
deployment merge semantics; `/var` is shared persistent state. Resolve paths
such as `/home` and `/usr/local` on the actual host instead of assuming a
conventional filesystem layout. OS rollback is not a database or volume restore.

DNF may be installed even when it cannot mutate the booted host. Do not choose
`dnf install` merely because the command exists. DNF inside a mutable build or
development container is a different context. Avoid unlocking `/usr`, replacing
base RPMs, or live-applying a deployment as a routine tooling workaround.

## Route the task

- For packages, updates, rollback, provisioning, or reboot planning, read
  [references/host-lifecycle.md](references/host-lifecycle.md).
- For services, containers, rootless execution, and device access, read
  [references/workloads.md](references/workloads.md).
- For failures, use the symptom-led probes in
  [references/troubleshooting.md](references/troubleshooting.md).

Use installed `--help` and man pages for version-sensitive flags, then consult
the linked upstream sources. Verify current release support and image origins
before proposing a rebase. Fedora IoT and Fedora CoreOS have different
provisioning and update arrangements; do not import Ignition or Zincati recipes
without evidence that the target uses them.

## Execute and verify

Continue useful inspection and preparation within the user's authorization.
Stage reviewable configuration before a disruptive step. Package installation
does not by itself authorize reboot, network interruption, image-source changes,
or deleting deployments and container volumes. If those steps are already
authorized, proceed within that scope; otherwise explain the concrete impact
when requesting the missing authorization.

For remote hosts, establish how access will return before changing SSH,
firewall, networking, boot settings, or rebooting. Never use disabled SELinux,
disabled signature/TLS verification, or broad container privileges as an
unexplained fix. Match the fix to the observed cause.

Verify at the affected layer: a command must run in the agent's actual shell;
a service must be healthy in the correct system/user manager; a staged OS
change must be distinguished from a booted and tested change. Report the
evidence, remaining uncertainty, and any reboot or reconnect still required.
