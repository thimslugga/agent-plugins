#!/usr/bin/env python3
"""
a3d_cartid.py - compute the Analogue 3D cartridge ID for an N64 ROM.

The Analogue 3D identifies a physical cartridge by taking a CRC32 (IEEE 802.3)
of the first 8 KiB of ROM data in big-endian Z64 byte order. That 8-hex-digit
value is what appears at the end of each folder under
<SD>/Library/N64/Games/, and it is the lookup key inside labels.db.

You need it whenever you want to attach artwork to a cartridge the community
database does not cover - a repro, a homebrew cart, a region variant, or a
flash cart. Dump or obtain the matching ROM, run it through this, and you have
the ID to pass to `a3d_labels.py set --id`.

ROM byte orders are detected from the magic word and normalised to Z64 first,
because the same game dumped as .v64 or .n64 would otherwise produce a
different, useless checksum:

    Z64 (big-endian, native)  80 37 12 40   used as-is
    V64 (byte-swapped)        37 80 40 12   adjacent bytes swapped
    N64 (little-endian)       40 12 37 80   each 4-byte word reversed

Examples:
    a3d_cartid.py "GoldenEye 007 (U).z64"
    a3d_cartid.py --batch ~/roms
    a3d_cartid.py --batch ~/roms --games-dir "/run/media/$USER/ANALOGUE 3D/Library/N64/Games"
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import zlib

CHUNK = 8192
EXTS = {".z64", ".n64", ".v64", ".rom", ".bin"}
GAMEDIR_ID = re.compile(r"([0-9a-fA-F]{8})\s*$")

MAGIC_Z64 = b"\x80\x37\x12\x40"
MAGIC_V64 = b"\x37\x80\x40\x12"
MAGIC_N64 = b"\x40\x12\x37\x80"


def to_z64(data: bytes) -> tuple[bytes, str]:
    """Normalise a ROM chunk to big-endian Z64 order; return (data, order)."""
    head = data[:4]
    if head == MAGIC_Z64:
        return data, "z64"
    if head == MAGIC_V64:
        a = bytearray(data)
        a[0::2], a[1::2] = a[1::2], a[0::2]
        return bytes(a), "v64"
    if head == MAGIC_N64:
        a = bytearray(data)
        for i in range(0, len(a) - 3, 4):
            a[i:i + 4] = a[i:i + 4][::-1]
        return bytes(a), "n64"
    return data, "unknown"


def cart_id(path: str) -> tuple[str, str]:
    with open(path, "rb") as fh:
        data = fh.read(CHUNK)
    if len(data) < CHUNK:
        raise ValueError(f"{path}: only {len(data)} bytes, need at least {CHUNK}")
    data, order = to_z64(data)
    return f"{zlib.crc32(data) & 0xFFFFFFFF:08x}", order


def scan_games_dir(path: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for name in sorted(os.listdir(path)):
        m = GAMEDIR_ID.search(name)
        if m and os.path.isdir(os.path.join(path, name)):
            out[m.group(1).lower()] = name[:m.start()].strip()
    return out


def iter_roms(root: str):
    for dirpath, _dirs, files in os.walk(root):
        for name in sorted(files):
            if os.path.splitext(name)[1].lower() in EXTS:
                yield os.path.join(dirpath, name)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        prog="a3d_cartid.py",
        description="Compute Analogue 3D cartridge IDs (CRC32 of the first 8 KiB, Z64 order).",
    )
    p.add_argument("paths", nargs="+", help="ROM file(s), or a directory with --batch")
    p.add_argument("--batch", action="store_true", help="walk directories looking for ROMs")
    p.add_argument("--games-dir", help="cross-check IDs against Library/N64/Games on the SD card")
    p.add_argument("--quiet", action="store_true", help="print just the IDs")
    args = p.parse_args(argv)

    known = {}
    if args.games_dir:
        try:
            known = scan_games_dir(args.games_dir)
        except OSError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2

    targets: list[str] = []
    for path in args.paths:
        if os.path.isdir(path):
            if not args.batch:
                print(f"error: {path} is a directory (pass --batch)", file=sys.stderr)
                return 2
            targets.extend(iter_roms(path))
        else:
            targets.append(path)

    if not targets:
        print("error: no ROM files found", file=sys.stderr)
        return 2

    rc = 0
    for path in targets:
        try:
            cid, order = cart_id(path)
        except (OSError, ValueError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            rc = 1
            continue
        if args.quiet:
            print(cid)
            continue
        note = ""
        if args.games_dir:
            note = (f"  -> on SD as '{known[cid]}'" if cid in known
                    else "  -> not present on SD")
        if order == "unknown":
            note += "  [!] unrecognised ROM header, ID may be meaningless"
        print(f"{cid}  {order:<7} {os.path.basename(path)}{note}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
