#!/bin/bash
set -euo pipefail

# macos-log-bundle.sh - Collect a bounded macOS log triage bundle.
#
# Gathers the things you almost always want at the start of an investigation:
# system facts, shutdown causes, install.log excerpts, an error/fault slice of
# the unified log, and a crash report inventory. Every unified log query is time
# bounded, because unbounded queries can run for many minutes and emit gigabytes.
#
# Usage:
#   ./mac_log_triage.sh [-t HOURS] [-o OUTDIR] [-p PREDICATE] [-a] [-q]
#
#   -t HOURS      Lookback window in hours (default: 6)
#   -o OUTDIR     Output directory (default: ~/Desktop/mac-log-triage-<timestamp>)
#   -p PREDICATE  Extra unified log predicate to capture as its own file
#   -a            Also run 'log collect' to produce a portable .logarchive
#   -q            Quiet; suppress progress output
#   -h            Show this help
#
# Examples:
#   ./mac_log_triage.sh -t 24
#   ./mac_log_triage.sh -t 2 -a -o ~/Desktop/incident
#   ./mac_log_triage.sh -t 12 -p 'process == "sshd"'
#
# Run with sudo for complete results; some log entries are withheld from
# unprivileged callers, and /var/log files may not be readable.

HOURS=6
OUTDIR=""
EXTRA_PREDICATE=""
COLLECT_ARCHIVE=0
QUIET=0

usage() {
  sed -n '2,30p' "$0" | sed 's/^# \{0,1\}//'
  exit "${1:-0}"
}

log_msg() {
  [ "$QUIET" -eq 1 ] || printf '==> %s\n' "$*" >&2
}

warn() {
  printf 'warning: %s\n' "$*" >&2
}

while getopts ":t:o:p:aqh" opt; do
  case "$opt" in
  t) HOURS="$OPTARG" ;;
  o) OUTDIR="$OPTARG" ;;
  p) EXTRA_PREDICATE="$OPTARG" ;;
  a) COLLECT_ARCHIVE=1 ;;
  q) QUIET=1 ;;
  h) usage 0 ;;
  :)
    printf 'error: -%s requires an argument\n' "$OPTARG" >&2
    usage 2
    ;;
  \?)
    printf 'error: unknown option -%s\n' "$OPTARG" >&2
    usage 2
    ;;
  esac
done

case "$HOURS" in
'' | *[!0-9]*)
  printf 'error: -t must be a positive integer\n' >&2
  exit 2
  ;;
esac

if [ "$(uname -s)" != "Darwin" ]; then
  printf 'error: this script only runs on macOS\n' >&2
  exit 1
fi

if ! command -v log >/dev/null 2>&1; then
  printf 'error: /usr/bin/log not found; unified logging unavailable\n' >&2
  exit 1
fi

TS="$(date +%Y%m%d-%H%M%S)"
[ -n "$OUTDIR" ] || OUTDIR="$HOME/Desktop/mac-log-triage-$TS"
mkdir -p "$OUTDIR"

# Escalation strategy: already root -> no wrapper; sudo present -> use it
# (may prompt); otherwise proceed unprivileged with reduced coverage.
if [ "$(id -u)" -eq 0 ]; then
  SUDO=""
elif command -v sudo >/dev/null 2>&1; then
  SUDO="sudo"
else
  SUDO=""
  warn "not root and sudo unavailable; results will be incomplete"
fi

log_msg "Output directory: $OUTDIR"
log_msg "Lookback window : ${HOURS}h"

# ---------------------------------------------------------------------------
# 1. System facts
# ---------------------------------------------------------------------------
log_msg "Collecting system facts"
{
  printf '=== collected ===\n%s\n\n' "$(date '+%Y-%m-%d %H:%M:%S %z')"
  printf '=== sw_vers ===\n'
  sw_vers 2>&1 || true
  printf '\n=== uname -a ===\n'
  uname -a 2>&1 || true
  printf '\n=== hostname ===\n'
  hostname 2>&1 || true
  printf '\n=== timezone ===\n'
  systemsetup -gettimezone 2>/dev/null || date '+%z %Z'
  printf '\n=== uptime ===\n'
  uptime 2>&1 || true
  printf '\n=== kern.boottime ===\n'
  sysctl -n kern.boottime 2>&1 || true
  printf '\n=== disk free ===\n'
  df -h / /System/Volumes/Data 2>&1 || true
  printf '\n=== last reboot ===\n'
  last reboot 2>&1 | head -15 || true
} >"$OUTDIR/00-system-facts.txt" 2>&1

# ---------------------------------------------------------------------------
# 2. Shutdown causes (fixed 7-day window; these are sparse and worth the reach)
# ---------------------------------------------------------------------------
log_msg "Collecting shutdown causes (last 7d)"
$SUDO log show --last 7d --style syslog \
  --predicate 'eventMessage CONTAINS "Previous shutdown cause"' \
  >"$OUTDIR/01-shutdown-causes.txt" 2>&1 || warn "shutdown cause query failed"

# ---------------------------------------------------------------------------
# 3. install.log and rotated copies
# ---------------------------------------------------------------------------
log_msg "Collecting install.log excerpts"
{
  printf '=== tail of /var/log/install.log ===\n'
  $SUDO tail -n 500 /var/log/install.log 2>&1 || printf '(unreadable)\n'
  printf '\n=== update/error lines, current log ===\n'
  $SUDO grep -iE 'softwareupdate|installer|PackageKit|error|fail' \
    /var/log/install.log 2>/dev/null | tail -200 || printf '(none)\n'
  printf '\n=== update/error lines, rotated logs ===\n'
  $SUDO zgrep -iE 'softwareupdate|installer|error|fail' \
    /var/log/install.log.*.gz 2>/dev/null | tail -200 || printf '(none)\n'
} >"$OUTDIR/02-install-log.txt" 2>&1

# ---------------------------------------------------------------------------
# 4. Error and fault slice
#
# Level filtering syntax differs across macOS releases, so probe the known
# forms against a cheap 1-minute window and use the first one accepted. If all
# fail, fall back to an unfiltered export and let aul_summarize.py filter it.
# ---------------------------------------------------------------------------
log_msg "Locating a working messageType predicate"
PREDICATE_FORMS=(
  'messageType == "Error" OR messageType == "Fault"'
  'messageType == error OR messageType == fault'
  'messageType == 16 OR messageType == 17'
)
LEVEL_PREDICATE=""
for form in "${PREDICATE_FORMS[@]}"; do
  if $SUDO log show --last 1m --style compact --predicate "$form" >/dev/null 2>&1; then
    LEVEL_PREDICATE="$form"
    break
  fi
done

if [ -n "$LEVEL_PREDICATE" ]; then
  log_msg "Collecting errors and faults (last ${HOURS}h)"
  $SUDO log show --last "${HOURS}h" --info --style ndjson \
    --predicate "$LEVEL_PREDICATE" \
    >"$OUTDIR/03-errors-faults.ndjson" 2>/dev/null ||
    warn "error/fault query failed"
else
  warn "no messageType predicate accepted; exporting unfiltered slice instead"
  log_msg "Collecting unfiltered slice (last ${HOURS}h) - this may be large"
  $SUDO log show --last "${HOURS}h" --info --style ndjson \
    >"$OUTDIR/03-unfiltered.ndjson" 2>/dev/null || warn "unfiltered query failed"
fi

# ---------------------------------------------------------------------------
# 5. High-signal process slice
# ---------------------------------------------------------------------------
log_msg "Collecting auth, access, and update activity"
$SUDO log show --last "${HOURS}h" --info --style syslog --predicate \
  'process IN {"sudo", "logind", "loginwindow", "sshd", "screensharingd", "tccd", "softwareupdated", "installd"}' \
  >"$OUTDIR/04-auth-and-updates.txt" 2>&1 || warn "auth/update query failed"

# ---------------------------------------------------------------------------
# 6. Optional caller-supplied predicate
# ---------------------------------------------------------------------------
if [ -n "$EXTRA_PREDICATE" ]; then
  log_msg "Collecting custom predicate"
  $SUDO log show --last "${HOURS}h" --info --style ndjson \
    --predicate "$EXTRA_PREDICATE" \
    >"$OUTDIR/05-custom-predicate.ndjson" 2>/dev/null ||
    warn "custom predicate rejected: $EXTRA_PREDICATE"
  printf '%s\n' "$EXTRA_PREDICATE" >"$OUTDIR/05-custom-predicate.txt"
fi

# ---------------------------------------------------------------------------
# 7. Crash report inventory
# ---------------------------------------------------------------------------
log_msg "Inventorying crash reports"
{
  for dir in "$HOME/Library/Logs/DiagnosticReports" "/Library/Logs/DiagnosticReports"; do
    printf '=== %s ===\n' "$dir"
    if [ -d "$dir" ]; then
      ls -lt "$dir" 2>/dev/null | head -40 || printf '(unreadable)\n'
    else
      printf '(absent)\n'
    fi
    printf '\n'
  done
  printf '=== recent report headers ===\n'
  # Captured first: under 'set -o pipefail' a find over a missing directory
  # would otherwise abort the whole script.
  reports="$(find "$HOME/Library/Logs/DiagnosticReports" /Library/Logs/DiagnosticReports \
    -name '*.ips' -mtime -7 2>/dev/null | head -25 || true)"
  if [ -n "$reports" ]; then
    while IFS= read -r report; do
      [ -n "$report" ] || continue
      printf -- '--- %s\n' "$report"
      head -1 "$report" 2>/dev/null || printf '(unreadable)\n'
      printf '\n'
    done <<EOF
$reports
EOF
  else
    printf '(no .ips reports in the last 7 days)\n'
  fi
} >"$OUTDIR/06-crash-reports.txt" 2>&1 || warn "crash report inventory incomplete"

# ---------------------------------------------------------------------------
# 8. Optional portable archive
# ---------------------------------------------------------------------------
if [ "$COLLECT_ARCHIVE" -eq 1 ]; then
  log_msg "Running log collect (this can take a while)"
  if $SUDO log collect --last "${HOURS}h" \
    --output "$OUTDIR/unified-${HOURS}h.logarchive" 2>"$OUTDIR/07-collect-errors.txt"; then
    log_msg "Archive written"
  else
    warn "log collect failed; see 07-collect-errors.txt"
  fi
fi

# ---------------------------------------------------------------------------
# 9. Manifest with hashes
# ---------------------------------------------------------------------------
log_msg "Writing manifest"
{
  printf 'macOS log triage bundle\n'
  printf 'Generated : %s\n' "$(date '+%Y-%m-%d %H:%M:%S %z')"
  printf 'Host      : %s\n' "$(hostname)"
  printf 'macOS     : %s\n' "$(sw_vers -productVersion 2>/dev/null || echo unknown)"
  printf 'Window    : %sh\n' "$HOURS"
  printf 'Privileged: %s\n' "$([ -z "$SUDO" ] && [ "$(id -u)" -ne 0 ] && echo no || echo yes)"
  printf '\nFiles (sha256):\n'
  find "$OUTDIR" -maxdepth 1 -type f ! -name 'MANIFEST.txt' -print0 2>/dev/null |
    xargs -0 shasum -a 256 2>/dev/null || printf '(hashing failed)\n'
} >"$OUTDIR/MANIFEST.txt" 2>&1

log_msg "Done."
printf '\nTriage bundle: %s\n' "$OUTDIR"
du -sh "$OUTDIR" 2>/dev/null || true
printf '\nNext step:\n'
if [ -f "$OUTDIR/03-errors-faults.ndjson" ]; then
  printf '  python3 %s/aul_summarize.py %s/03-errors-faults.ndjson --top 20\n' \
    "$(cd "$(dirname "$0")" && pwd)" "$OUTDIR"
elif [ -f "$OUTDIR/03-unfiltered.ndjson" ]; then
  printf '  python3 %s/aul_summarize.py %s/03-unfiltered.ndjson --level error --top 20\n' \
    "$(cd "$(dirname "$0")" && pwd)" "$OUTDIR"
fi
