#!/usr/bin/env bash
# Best-effort inspection only: no sudo, downloads, configuration changes, or logs.
set -uo pipefail

case "${1:-}" in
  --help|-h)
    printf 'Usage: bash host-summary.sh\nRead-only Fedora IoT context; failures are reported and remaining probes continue.\n'
    exit 0 ;;
  '') ;;
  *) printf 'Unknown argument: %s\n' "$1" >&2; exit 2 ;;
esac
if [[ $# -gt 1 ]]; then
  printf 'No positional arguments are accepted.\n' >&2
  exit 2
fi

export LC_ALL=C SYSTEMD_PAGER=cat SYSTEMD_COLORS=0
probe() {
  local label=$1 rc
  shift
  printf '\n## %s\n' "$label"
  if ! command -v "$1" >/dev/null 2>&1; then
    printf 'Unavailable command: %s\n' "$1"
    return 0
  fi
  # timeout is part of coreutils on Fedora; do not run unbounded probes without it.
  if ! command -v timeout >/dev/null 2>&1; then
    printf 'Skipped: timeout is unavailable.\n'
    return 0
  fi
  timeout --kill-after=2s 8s "$@"
  rc=$?
  if [[ $rc -ne 0 ]]; then
    printf '[Probe exit %s; state may be unavailable or negative. Read the output.]\n' "$rc"
  fi
  return 0
}

printf 'Fedora IoT host context (inspection only). Review before sharing.\n'
probe 'OS release' cat /etc/os-release
probe 'Kernel and architecture' uname -srmo
probe 'Execution identity' id
probe 'Container context (exit 1 can mean no container detected)' systemd-detect-virt --container
printf '\n## OSTree boot marker\n'
if [[ -e /run/ostree-booted ]]; then printf 'Present\n'; else printf 'Absent or inaccessible\n'; fi
probe 'rpm-ostree deployments' rpm-ostree status
probe 'bootc state, if supported' bootc status
probe 'Root filesystem' findmnt -T / -o TARGET,SOURCE,FSTYPE,OPTIONS
probe 'Image filesystem' findmnt -T /usr -o TARGET,SOURCE,FSTYPE,OPTIONS
probe 'Persistent filesystem' findmnt -T /var -o TARGET,SOURCE,FSTYPE,OPTIONS
probe 'Space on relevant mounts' df -h / /var /boot
probe 'Inode availability' df -i / /var
probe 'Platform package versions' rpm -q rpm-ostree ostree bootc podman greenboot greenboot-default-health-checks
probe 'Failed system units' systemctl --failed --no-pager --plain
probe 'Health-check unit availability' systemctl list-unit-files 'greenboot*' 'redboot*' --no-pager
probe 'SELinux enforcement' getenforce
printf '\nCollection finished. Individual probe failures do not imply a healthy host.\n'
