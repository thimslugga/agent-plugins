#!/bin/sh
# a3d_sd.sh - verify, back up and restore an Analogue 3D SD card.
#
# The 3D keeps everything the user cannot re-create - Library entries, per-game
# settings, virtual Controller Pak saves, Memories, screenshots and label
# artwork - on one removable FAT32/exFAT card with no redundancy. Back it up
# before every firmware update and before every labels.db edit.
#
# POSIX sh, no bashisms; works on Fedora, Ubuntu, macOS and busybox.
#
# Usage:
#   a3d_sd.sh verify  <sd-root>
#   a3d_sd.sh backup  <sd-root> <dest-dir> [--gallery]
#   a3d_sd.sh saves   <sd-root> <dest-dir>
#   a3d_sd.sh restore <archive.tar.gz> <sd-root>
#
# Example (Fedora, GNOME automount):
#   a3d_sd.sh verify "/run/media/$USER/ANALOGUE 3D"
#   a3d_sd.sh backup "/run/media/$USER/ANALOGUE 3D" ~/backups/analogue3d

set -eu

PROG=$(basename "$0")

die() { printf '%s: %s\n' "$PROG" "$*" >&2; exit 1; }
info() { printf '  %s\n' "$*"; }
ok() { printf '  [ ok ] %s\n' "$*"; }
warn() { printf '  [warn] %s\n' "$*"; }
bad() { printf '  [FAIL] %s\n' "$*"; }

usage() {
    sed -n '2,22p' "$0" | sed 's/^# \{0,1\}//'
    exit 2
}

need_dir() {
    [ -d "$1" ] || die "not a directory: $1"
}

# --- verify -------------------------------------------------------------------
cmd_verify() {
    SD=$1
    need_dir "$SD"
    rc=0

    printf 'Analogue 3D SD card check: %s\n\n' "$SD"

    printf 'Filesystem\n'
    if command -v findmnt >/dev/null 2>&1; then
        fstype=$(findmnt -no FSTYPE --target "$SD" 2>/dev/null || echo unknown)
        info "type: $fstype"
        case "$fstype" in
            vfat|exfat|msdos|fuseblk) ok "supported (FAT32/exFAT expected)" ;;
            unknown) warn "could not determine filesystem type" ;;
            *) warn "$fstype is not FAT32/exFAT - the 3D will not read this card" ;;
        esac
    fi
    if command -v df >/dev/null 2>&1; then
        info "free: $(df -h "$SD" 2>/dev/null | awk 'NR==2 {print $4}')"
    fi

    printf '\nLayout\n'
    for d in "Library" "Library/N64" "Library/N64/Games" "Library/N64/Images"; do
        if [ -d "$SD/$d" ]; then ok "$d"; else warn "$d missing (created by the console on first use)"; fi
    done

    printf '\nLibrary contents\n'
    if [ -d "$SD/Library/N64/Games" ]; then
        n=$(find "$SD/Library/N64/Games" -mindepth 1 -maxdepth 1 -type d 2>/dev/null | wc -l | tr -d ' ')
        info "$n cartridge folder(s)"
        p=$(find "$SD/Library/N64/Games" -name controller_pak.img 2>/dev/null | wc -l | tr -d ' ')
        info "$p virtual Controller Pak file(s)"
    fi
    [ -f "$SD/Library/N64/library.db" ] && ok "library.db present" || warn "library.db missing"

    printf '\nLabel artwork\n'
    LDB="$SD/Library/N64/Images/labels.db"
    if [ -f "$LDB" ]; then
        size=$(wc -c < "$LDB" | tr -d ' ')
        magic=$(dd if="$LDB" bs=1 count=12 2>/dev/null | tr -d '\000' | tr -dc '[:print:]')
        info "size: $size bytes"
        case "$magic" in
            *Analogue-Co*) ok "header valid" ;;
            *) bad "header invalid - not a labels.db, or the file is corrupt"; rc=1 ;;
        esac
        # 0x4100 header+table, then 25600 bytes per entry
        rem=$(( (size - 16640) % 25600 ))
        entries=$(( (size - 16640) / 25600 ))
        if [ "$size" -lt 16640 ] || [ "$rem" -ne 0 ]; then
            bad "size is not 16640 + n*25600 - file is truncated or corrupt"; rc=1
        else
            ok "$entries label entries"
        fi
    else
        warn "no labels.db - cartridges will show without artwork"
    fi

    printf '\nStray files\n'
    junk=$(find "$SD" -name '._*' 2>/dev/null | wc -l | tr -d ' ')
    [ "$junk" -gt 0 ] && warn "$junk macOS '._' sidecar file(s); harmless, remove with: find \"$SD\" -name '._*' -delete" || ok "no macOS sidecar files"
    upd=$(find "$SD" -maxdepth 1 -iname '*.bin' 2>/dev/null | wc -l | tr -d ' ')
    if [ "$upd" -gt 1 ]; then
        bad "$upd firmware update files in the root - remove all but the newest or the update will fail"
        find "$SD" -maxdepth 1 -iname '*.bin' -exec basename {} \; | sed 's/^/         /'
        rc=1
    elif [ "$upd" -eq 1 ]; then
        info "1 firmware update file staged in root:"
        find "$SD" -maxdepth 1 -iname '*.bin' -exec basename {} \; | sed 's/^/         /'
    fi

    printf '\n'
    [ "$rc" -eq 0 ] && printf 'No blocking problems found.\n' || printf 'Problems found - see [FAIL] lines above.\n'
    return $rc
}

# --- backup -------------------------------------------------------------------
cmd_backup() {
    SD=$1; DEST=$2; shift 2
    gallery=0
    for arg in "$@"; do
        case "$arg" in
            --gallery) gallery=1 ;;
            *) die "unknown option: $arg" ;;
        esac
    done
    need_dir "$SD"
    mkdir -p "$DEST"

    stamp=$(date +%Y%m%d-%H%M%S)
    out="$DEST/a3d-backup-$stamp.tar.gz"

    set -- Library
    [ -d "$SD/Settings" ] && set -- "$@" Settings
    [ "$gallery" -eq 1 ] && [ -d "$SD/Gallery" ] && set -- "$@" Gallery

    printf 'Backing up: %s\n' "$*"
    tar -C "$SD" --exclude='._*' --exclude='.Spotlight-V100' --exclude='.Trashes' \
        -czf "$out" "$@"

    manifest="$DEST/a3d-backup-$stamp.txt"
    {
        printf 'Analogue 3D SD backup\n'
        printf 'created : %s\n' "$(date)"
        printf 'source  : %s\n' "$SD"
        printf 'contents: %s\n\n' "$*"
        printf 'cartridge folders:\n'
        find "$SD/Library/N64/Games" -mindepth 1 -maxdepth 1 -type d -exec basename {} \; 2>/dev/null | sort
    } > "$manifest"

    printf 'Wrote %s (%s)\n' "$out" "$(du -h "$out" | cut -f1)"
    printf 'Wrote %s\n' "$manifest"
}

# --- saves only ---------------------------------------------------------------
cmd_saves() {
    SD=$1; DEST=$2
    need_dir "$SD/Library/N64/Games"
    stamp=$(date +%Y%m%d-%H%M%S)
    out="$DEST/a3d-saves-$stamp"
    mkdir -p "$out"
    n=0
    find "$SD/Library/N64/Games" -mindepth 1 -maxdepth 1 -type d | while IFS= read -r dir; do
        game=$(basename "$dir")
        if [ -f "$dir/controller_pak.img" ] || [ -f "$dir/settings.json" ]; then
            mkdir -p "$out/$game"
            [ -f "$dir/controller_pak.img" ] && cp -p "$dir/controller_pak.img" "$out/$game/"
            [ -f "$dir/settings.json" ] && cp -p "$dir/settings.json" "$out/$game/"
            n=$((n + 1))
            printf '  %s\n' "$game"
        fi
    done
    printf 'Copied per-game saves and settings to %s\n' "$out"
}

# --- restore ------------------------------------------------------------------
cmd_restore() {
    ARCHIVE=$1; SD=$2
    [ -f "$ARCHIVE" ] || die "no such archive: $ARCHIVE"
    need_dir "$SD"
    printf 'This will overwrite Library/ and Settings/ on %s\n' "$SD"
    printf 'from %s\n' "$ARCHIVE"
    printf 'The 3D must be powered off and the card must not be in use.\n'
    printf 'Type YES to continue: '
    read -r reply
    [ "$reply" = "YES" ] || die "aborted"
    tar -C "$SD" -xzf "$ARCHIVE"
    sync
    printf 'Restored. Eject the card cleanly before reinserting it.\n'
}

# --- dispatch -----------------------------------------------------------------
[ $# -ge 1 ] || usage
cmd=$1; shift
case "$cmd" in
    verify)  [ $# -eq 1 ] || usage; cmd_verify "$1" ;;
    backup)  [ $# -ge 2 ] || usage; cmd_backup "$@" ;;
    saves)   [ $# -eq 2 ] || usage; cmd_saves "$1" "$2" ;;
    restore) [ $# -eq 2 ] || usage; cmd_restore "$1" "$2" ;;
    -h|--help|help) usage ;;
    *) die "unknown command: $cmd (try: verify, backup, saves, restore)" ;;
esac
