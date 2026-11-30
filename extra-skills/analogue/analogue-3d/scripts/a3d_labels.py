#!/usr/bin/env python3
"""
a3d_labels.py - inspect and edit the Analogue 3D cartridge label database.

The Analogue 3D reads cartridge artwork from a single binary file on the SD card:

    <SD>/Library/N64/Images/labels.db

The console never creates this file itself. If it is missing, malformed, or does
not contain an entry for a cartridge's ID, that cartridge shows up in Library
with no artwork. This tool exists so that "my labels are missing" can be
diagnosed and fixed from the command line instead of guessed at.

Format (all offsets hex, all integers little-endian):
    0x0000  256-byte header: 0x07 "Analogue-Co" ... "Analogue-3D.labels" ... version 2.0
    0x0100  cartridge ID table: N x uint32, sorted ascending, padded to 0x40FF with 0xFF
    0x4100  image data: N slots x 25600 bytes
            (74x86 BGRA = 25456 bytes of pixels, then 144 bytes of 0xFF padding)

Slot index in the image region matches the index of the ID in the sorted ID
table, so the two sections must always be rebuilt together - which is why this
tool parses the whole file into memory and re-serialises it rather than patching
bytes in place.

Reading and writing PNGs of the labels needs no third-party module for export
(a minimal PNG encoder is included); importing arbitrary images needs Pillow.

Examples:
    a3d_labels.py info    labels.db
    a3d_labels.py list    labels.db --games-dir "/run/media/$USER/ANALOGUE 3D/Library/N64/Games"
    a3d_labels.py missing labels.db --games-dir "/run/media/$USER/ANALOGUE 3D/Library/N64/Games"
    a3d_labels.py extract labels.db ./out
    a3d_labels.py set     labels.db --id 1c414340 --image everdrive.png
    a3d_labels.py merge   community.db mine.db -o labels.db
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import struct
import sys
import zlib

# --- format constants ---------------------------------------------------------
HEADER_SIZE = 0x100
ID_TABLE_START = 0x100
DATA_START = 0x4100
IMG_W, IMG_H = 74, 86
PIXEL_BYTES = IMG_W * IMG_H * 4  # 25456
SLOT_SIZE = 25600
SLOT_PAD = SLOT_SIZE - PIXEL_BYTES  # 144
MAX_ENTRIES = (DATA_START - ID_TABLE_START) // 4  # 4096
EMPTY_ID = 0xFFFFFFFF

MAGIC = 0x07
IDENT = b"Analogue-Co"
FILETYPE = b"Analogue-3D.labels"
VERSION = b"\x00\x00\x02\x00"

GAMEDIR_ID = re.compile(r"([0-9a-fA-F]{8})\s*$")


class LabelsError(Exception):
    pass


# --- pixel helpers ------------------------------------------------------------
def swap_rb(buf: bytes) -> bytes:
    """BGRA <-> RGBA. The swap is its own inverse, so one function covers both."""
    a = bytearray(buf)
    a[0::4], a[2::4] = a[2::4], a[0::4]
    return bytes(a)


def write_png(path: str, width: int, height: int, rgba: bytes) -> None:
    """Minimal 8-bit RGBA PNG encoder so export works with a stock Python."""
    stride = width * 4
    raw = b"".join(b"\x00" + rgba[y * stride:(y + 1) * stride] for y in range(height))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    with open(path, "wb") as fh:
        fh.write(b"\x89PNG\r\n\x1a\n")
        fh.write(chunk(b"IHDR", ihdr))
        fh.write(chunk(b"IDAT", zlib.compress(raw, 9)))
        fh.write(chunk(b"IEND", b""))


def load_image_as_bgra(path: str, fit: str = "stretch") -> bytes:
    """Load any image and return 74x86 BGRA bytes. Requires Pillow."""
    try:
        from PIL import Image
    except ImportError:
        raise LabelsError(
            "Importing artwork needs Pillow.\n"
            "  Fedora : sudo dnf install python3-pillow\n"
            "  venv   : python3 -m venv .venv && .venv/bin/pip install Pillow\n"
            "Exporting labels (extract/info/list/missing) works without it."
        )
    img = Image.open(path).convert("RGBA")
    if fit == "contain":
        img.thumbnail((IMG_W, IMG_H), Image.LANCZOS)
        canvas = Image.new("RGBA", (IMG_W, IMG_H), (0, 0, 0, 0))
        canvas.paste(img, ((IMG_W - img.width) // 2, (IMG_H - img.height) // 2))
        img = canvas
    else:
        img = img.resize((IMG_W, IMG_H), Image.LANCZOS)
    return swap_rb(img.tobytes())


# --- database model -----------------------------------------------------------
class LabelsDB:
    def __init__(self, entries: dict[int, bytes] | None = None):
        # cart id -> 25456 bytes of BGRA pixel data
        self.entries: dict[int, bytes] = dict(entries or {})

    # -- load / save --
    @classmethod
    def load(cls, path: str) -> "LabelsDB":
        with open(path, "rb") as fh:
            blob = fh.read()
        cls._check_header(blob, path)

        size = len(blob)
        if size < DATA_START:
            raise LabelsError(f"{path}: truncated ({size} bytes, minimum {DATA_START})")
        count, remainder = divmod(size - DATA_START, SLOT_SIZE)
        if remainder:
            raise LabelsError(
                f"{path}: image region is {size - DATA_START} bytes, not a whole number of "
                f"{SLOT_SIZE}-byte slots. File is corrupt or was truncated by a bad copy."
            )

        ids: list[int] = []
        for i in range(count):
            (cid,) = struct.unpack_from("<I", blob, ID_TABLE_START + i * 4)
            if cid == EMPTY_ID:
                raise LabelsError(
                    f"{path}: ID table ends at index {i} but {count} images are present. "
                    "The ID table and image region disagree."
                )
            ids.append(cid)

        entries = {}
        for i, cid in enumerate(ids):
            off = DATA_START + i * SLOT_SIZE
            entries[cid] = blob[off:off + PIXEL_BYTES]
        return cls(entries)

    @staticmethod
    def _check_header(blob: bytes, path: str) -> None:
        if len(blob) < HEADER_SIZE:
            raise LabelsError(f"{path}: too small to be a labels.db")
        if blob[0] != MAGIC or blob[1:1 + len(IDENT)] != IDENT:
            raise LabelsError(
                f"{path}: bad header. Expected 0x07 + 'Analogue-Co'. "
                "This is not a labels.db (a macOS '._labels.db' sidecar is a common mix-up)."
            )

    def serialise(self) -> bytes:
        ids = sorted(self.entries)
        if len(ids) > MAX_ENTRIES:
            raise LabelsError(f"{len(ids)} entries exceeds the {MAX_ENTRIES}-entry ID table")
        out = bytearray(DATA_START)
        out[0] = MAGIC
        out[1:1 + len(IDENT)] = IDENT
        out[0x20:0x20 + len(FILETYPE)] = FILETYPE
        out[0x40:0x44] = VERSION
        for i, cid in enumerate(ids):
            struct.pack_into("<I", out, ID_TABLE_START + i * 4, cid)
        pad_from = ID_TABLE_START + len(ids) * 4
        out[pad_from:DATA_START] = b"\xff" * (DATA_START - pad_from)
        for cid in ids:
            px = self.entries[cid]
            if len(px) != PIXEL_BYTES:
                raise LabelsError(f"{cid:08x}: image is {len(px)} bytes, expected {PIXEL_BYTES}")
            out += px + b"\xff" * SLOT_PAD
        return bytes(out)

    def save(self, path: str, backup: bool = True) -> None:
        """Write atomically. A half-written labels.db on a yanked SD card is the
        one failure mode that loses an entire artwork collection."""
        data = self.serialise()
        if backup and os.path.exists(path):
            shutil.copy2(path, path + ".bak")
        tmp = path + ".tmp"
        with open(tmp, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
        d = os.open(os.path.dirname(os.path.abspath(path)), os.O_RDONLY)
        try:
            os.fsync(d)
        except OSError:
            pass  # some filesystems (exFAT via FUSE) refuse directory fsync
        finally:
            os.close(d)


# --- helpers ------------------------------------------------------------------
def parse_id(text: str) -> int:
    value = int(text.lower().removeprefix("0x"), 16)
    if not 0 <= value <= 0xFFFFFFFF:
        raise LabelsError(f"cartridge ID out of range: {text}")
    return value


def scan_games_dir(path: str) -> dict[int, str]:
    """Map cart ID -> title using the folder names the console itself created."""
    found: dict[int, str] = {}
    if not os.path.isdir(path):
        raise LabelsError(f"not a directory: {path}")
    for name in sorted(os.listdir(path)):
        if name.startswith("."):
            continue
        m = GAMEDIR_ID.search(name)
        if m and os.path.isdir(os.path.join(path, name)):
            found[int(m.group(1), 16)] = name[:m.start()].strip() or "(untitled)"
    return found


def human(n: int) -> str:
    return f"{n / 1024 / 1024:.1f} MiB" if n >= 1 << 20 else f"{n / 1024:.1f} KiB"


# --- commands -----------------------------------------------------------------
def cmd_info(args) -> int:
    db = LabelsDB.load(args.db)
    size = os.path.getsize(args.db)
    print(f"file       : {args.db}")
    print(f"size       : {size} bytes ({human(size)})")
    print(f"entries    : {len(db.entries)} of {MAX_ENTRIES} max")
    print(f"image      : {IMG_W}x{IMG_H} BGRA, {SLOT_SIZE} bytes/slot")
    print(f"expected   : {DATA_START + len(db.entries) * SLOT_SIZE} bytes -> "
          f"{'OK' if size == DATA_START + len(db.entries) * SLOT_SIZE else 'MISMATCH'}")
    if db.entries:
        ids = sorted(db.entries)
        print(f"id range   : {ids[0]:08x} .. {ids[-1]:08x}")
    return 0


def cmd_list(args) -> int:
    db = LabelsDB.load(args.db)
    names = scan_games_dir(args.games_dir) if args.games_dir else {}
    for i, cid in enumerate(sorted(db.entries)):
        if args.ids_only:
            print(f"{cid:08x}")
        else:
            print(f"{i:5d}  {cid:08x}  {names.get(cid, '')}".rstrip())
    return 0


def cmd_missing(args) -> int:
    """The direct answer to 'why do some of my cartridges have no artwork'."""
    games = scan_games_dir(args.games_dir)
    have = set(LabelsDB.load(args.db).entries) if os.path.exists(args.db) else set()
    if not os.path.exists(args.db):
        print(f"note: {args.db} does not exist - every cartridge is missing artwork\n",
              file=sys.stderr)
    gaps = {cid: title for cid, title in games.items() if cid not in have}
    for cid, title in sorted(gaps.items(), key=lambda kv: kv[1].lower()):
        note = "  <- unidentified cartridge (flash cart/homebrew/repro)" if cid == 0xFFFFFFFE else ""
        print(f"{cid:08x}  {title}{note}")
    print(f"\n{len(gaps)} of {len(games)} cartridges have no label entry", file=sys.stderr)
    return 1 if gaps else 0


def cmd_extract(args) -> int:
    db = LabelsDB.load(args.db)
    names = scan_games_dir(args.games_dir) if args.games_dir else {}
    os.makedirs(args.outdir, exist_ok=True)
    wanted = {parse_id(args.id)} if args.id else set(db.entries)
    n = 0
    for cid in sorted(db.entries):
        if cid not in wanted:
            continue
        title = names.get(cid, "")
        safe = re.sub(r"[^\w.-]+", "_", title).strip("_")
        fname = f"{cid:08x}{'_' + safe if safe else ''}.png"
        write_png(os.path.join(args.outdir, fname), IMG_W, IMG_H, swap_rb(db.entries[cid]))
        n += 1
    print(f"wrote {n} PNG(s) to {args.outdir}")
    return 0


def cmd_set(args) -> int:
    db = LabelsDB.load(args.db) if os.path.exists(args.db) else LabelsDB()
    cid = parse_id(args.id)
    action = "replaced" if cid in db.entries else "added"
    db.entries[cid] = load_image_as_bgra(args.image, args.fit)
    db.save(args.db, backup=not args.no_backup)
    print(f"{action} {cid:08x} from {args.image} ({len(db.entries)} entries)")
    return 0


def cmd_remove(args) -> int:
    db = LabelsDB.load(args.db)
    cid = parse_id(args.id)
    if cid not in db.entries:
        raise LabelsError(f"{cid:08x} is not in {args.db}")
    del db.entries[cid]
    db.save(args.db, backup=not args.no_backup)
    print(f"removed {cid:08x} ({len(db.entries)} entries left)")
    return 0


def cmd_create(args) -> int:
    if os.path.exists(args.db) and not args.force:
        raise LabelsError(f"{args.db} already exists (use --force to overwrite)")
    LabelsDB().save(args.db, backup=False)
    print(f"created empty {args.db}")
    return 0


def cmd_merge(args) -> int:
    merged = LabelsDB.load(args.base)
    base_n = len(merged.entries)
    added = replaced = 0
    for extra in args.overlay:
        for cid, px in LabelsDB.load(extra).entries.items():
            if cid in merged.entries:
                if args.keep_base:
                    continue
                replaced += 1
            else:
                added += 1
            merged.entries[cid] = px
    merged.save(args.output, backup=not args.no_backup)
    print(f"{args.output}: {base_n} + {added} new, {replaced} replaced "
          f"= {len(merged.entries)} entries")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        prog="a3d_labels.py",
        description="Inspect and edit an Analogue 3D labels.db.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Always work on a copy pulled off the SD card, then copy the result back.",
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("info", help="validate the header and report entry count")
    s.add_argument("db")
    s.set_defaults(func=cmd_info)

    s = sub.add_parser("list", help="list cartridge IDs in the database")
    s.add_argument("db")
    s.add_argument("--games-dir", help="Library/N64/Games on the SD card, to resolve titles")
    s.add_argument("--ids-only", action="store_true")
    s.set_defaults(func=cmd_list)

    s = sub.add_parser("missing", help="list cartridges on the SD card that have no artwork")
    s.add_argument("db")
    s.add_argument("--games-dir", required=True)
    s.set_defaults(func=cmd_missing)

    s = sub.add_parser("extract", help="export labels as PNG")
    s.add_argument("db")
    s.add_argument("outdir")
    s.add_argument("--id", help="export only this cartridge ID")
    s.add_argument("--games-dir", help="use folder names to label the PNG filenames")
    s.set_defaults(func=cmd_extract)

    s = sub.add_parser("set", help="add or replace one label from an image file")
    s.add_argument("db")
    s.add_argument("--id", required=True, help="8-hex cartridge ID, e.g. ac631da0")
    s.add_argument("--image", required=True)
    s.add_argument("--fit", choices=["stretch", "contain"], default="stretch")
    s.add_argument("--no-backup", action="store_true")
    s.set_defaults(func=cmd_set)

    s = sub.add_parser("remove", help="delete one label")
    s.add_argument("db")
    s.add_argument("--id", required=True)
    s.add_argument("--no-backup", action="store_true")
    s.set_defaults(func=cmd_remove)

    s = sub.add_parser("create", help="create an empty labels.db")
    s.add_argument("db")
    s.add_argument("--force", action="store_true")
    s.set_defaults(func=cmd_create)

    s = sub.add_parser("merge", help="merge databases (later files win unless --keep-base)")
    s.add_argument("base")
    s.add_argument("overlay", nargs="+")
    s.add_argument("-o", "--output", required=True)
    s.add_argument("--keep-base", action="store_true")
    s.add_argument("--no-backup", action="store_true")
    s.set_defaults(func=cmd_merge)

    args = p.parse_args(argv)
    try:
        return args.func(args)
    except LabelsError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
