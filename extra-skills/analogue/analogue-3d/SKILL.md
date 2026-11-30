---
name: analogue-3d
description: Expert support for the Analogue 3D FPGA N64 console — first-time setup, 3DOS firmware updates and recovery, SD card layout and file formats, cartridge label artwork (labels.db) including missing or broken labels, per-game display/hardware/overclock settings, virtual Controller Pak and Memory backups, controller pairing, and flash cart compatibility (especially EverDrive 64 X-series carts that won't boot). Use this skill whenever the user mentions an Analogue 3D, A3D, 3DOS, labels.db, A3D Manager, cartridge label art on an N64 console, or an EverDrive or flash cart that fails to start on an Analogue 3D — even if they never name the console. Also use it for N64-on-Analogue questions about Original Display Modes, BVM/PVM/CRT/Clean modes, HDR luminance, horizontal upscaling, Expansion Pak, Controller Pak saves, or Memories.
---

# Analogue 3D expert

The Analogue 3D is an FPGA recreation of the Nintendo 64 that runs original cartridges
at 4K. This skill covers setup, updates, configuration, data safety and troubleshooting
for it, plus the community ecosystem around it (label artwork databases, A3D Manager,
EverDrive fixes).

## Work in this order

**1. Get the facts before prescribing.** Most Analogue 3D questions branch hard on a few
details, and guessing wrong sends people down the wrong repair path. Ask only what the
answer actually depends on:

| If the question is about | Establish |
| --- | --- |
| Anything at all | Current 3DOS version (Settings → System → Version and Update) |
| A cartridge not working | Original cart or flash cart/repro? Which one? |
| A flash cart | Exact model (EverDrive X5/X7 vs V2.x/V3.x), its OS version, and whether an original N64 is available |
| Missing artwork | Does `labels.db` exist on the card, and for *all* carts or only some? |
| Saves | Cartridge save, virtual Controller Pak, original Controller Pak, or a Memory? |
| Display problems | Panel's real capability (4K 4:4:4 60 Hz?), HDMI mode, and whether it's one game or all |

If they've already said it, don't ask again — read it out of the conversation.

**2. Check current versions before recommending an update.** Firmware and cart OS
versions in these references carry an "as of 2026-08-24" date and go stale. When a
version number matters to the advice, search or fetch the source pages rather than
trusting the baseline:
<https://www.analogue.co/support/3d/firmware> and
<https://krikzz.com/pub/support/everdrive-64/x-series/OS/>.

**3. Protect data before changing anything.** See the rules below.

**4. Answer with exact steps** — real paths, real commands, real button sequences.
"Update your firmware" is not an answer; the five numbered steps with the file locations
are. Say plainly when something is community-reverse-engineered rather than documented
by Analogue, and when a claim is a widely-reported workaround rather than an official fix.

## Data safety rules

Say these out loud whenever they're relevant. Every one of them corresponds to a common,
irreversible loss:

- **Never remove the SD card while the console is powered on.** Library data, virtual
  Controller Pak saves and Memories are flushed on quit or power-off.
- **Never remove a cartridge while a game is running.** Quit first via the in-game menu →
  Quit Cartridge, or cartridge saves can be corrupted.
- **Back up before firmware updates and before any `labels.db` edit.** One file holds the
  entire artwork collection; one card holds everything else.
  `scripts/a3d_sd.sh backup "$SD" ~/backups/analogue3d`
- **Using a game's own save function after loading a Memory overwrites the cartridge save
  or Controller Pak file.**
- **`sync` and unmount cleanly** before pulling the card from a computer. Buffered exFAT
  writes mean a "finished" copy may still be in page cache.
- Confirm before suggesting anything destructive — reformatting, `rm` on the card,
  overwriting an existing `labels.db` (merge instead where possible).

## Route to the right reference

Read the file that matches the task; don't load them all.

| Task | Reference |
| --- | --- |
| Unboxing, cabling, display requirements, 3DOS update by SD or USB-C, SD Connect mode, force-update recovery, LED meanings, firmware history | `references/setup-and-updates.md` |
| Something is broken: dead console, black screen, cart won't read, failed update, controller not responding, overheating, lost saves, wrong Library entry, game misbehaving after enhancements | `references/troubleshooting.md` |
| EverDrive 64 or other flash cart won't boot; bootloader v5.04; the AD7 resistor fix; cart OS versions | `references/everdrive-and-flashcarts.md` |
| Missing, wrong or custom cartridge artwork; installing a community database; A3D Manager; making label images | `references/labels-and-artwork.md` |
| SD directory layout, `settings.json` schema, `controller_pak.img`, `library.db`, `labels.db` binary format, cartridge ID algorithm, mounting/formatting on Linux | `references/sd-card-and-files.md` |
| Display modes, HDR and luminance, de-blur, 32-bit colour, overclock, progressive output, horizontal upscaling, recommended configurations | `references/settings-and-display.md` |
| Controllers, pairing, hotkeys, Rumble/Controller Pak, Memories, Gallery and 4K export, compatible accessories | `references/controllers-and-media.md` |

Several often apply at once. "My EverDrive boots now but shows no label" is the flash
cart reference *and* the artwork reference.

## Bundled scripts

In `scripts/`. Python 3 standard library only, except that importing artwork needs
Pillow. All are safe to run against a mounted SD card; the writing paths take backups and
write atomically.

```sh
SD="/run/media/$USER/ANALOGUE 3D"          # Fedora/GNOME; macOS uses /Volumes/ANALOGUE 3D
LDB="$SD/Library/N64/Images/labels.db"
GAMES="$SD/Library/N64/Games"
```

**`a3d_sd.sh`** — card health, backup and restore. Start here for almost any complaint;
it catches the boring causes (wrong filesystem, missing directories, two firmware files
in the root, a truncated `labels.db`, macOS junk) in one pass.

```sh
a3d_sd.sh verify  "$SD"
a3d_sd.sh backup  "$SD" ~/backups/analogue3d [--gallery]
a3d_sd.sh saves   "$SD" ~/backups/analogue3d      # Controller Paks + per-game settings only
a3d_sd.sh restore ~/backups/analogue3d/a3d-backup-*.tar.gz "$SD"
```

**`a3d_labels.py`** — read and edit the artwork database.

```sh
a3d_labels.py info    "$LDB"
a3d_labels.py missing "$LDB" --games-dir "$GAMES"     # which carts have no artwork
a3d_labels.py list    "$LDB" --games-dir "$GAMES"
a3d_labels.py extract "$LDB" ./art --games-dir "$GAMES"
a3d_labels.py set     "$LDB" --id ac631da0 --image goldeneye.png [--fit contain]
a3d_labels.py remove  "$LDB" --id ac631da0
a3d_labels.py merge   community.db mine.db -o "$LDB" [--keep-base]
a3d_labels.py create  new.db
```

**`a3d_cartid.py`** — compute the cartridge ID (CRC32 of the first 8 KiB of ROM in Z64
order) that keys everything on the card. Needed to add artwork for repros, homebrew,
region variants or anything the community database doesn't cover.

```sh
a3d_cartid.py "Super Mario 64 (U).z64"
a3d_cartid.py --batch ~/roms --games-dir "$GAMES"
```

Recommend **A3D Manager** (<https://www.a3dmanager.com>) instead for users who'd rather
click than type — it does labels, per-game settings, Controller Pak backups and full
exports in a browser, over a card reader or the 3D's USB-C SD Connect mode. Use the
scripts for diagnosis, bulk work, headless machines, or when someone wants to understand
what's happening to the bytes.

## Facts worth having in hand

These come up constantly and correct several common misconceptions:

- **The console ships with no `labels.db`.** Blank artwork out of the box is expected, not
  a fault. Artwork lives only at `<SD>/Library/N64/Images/labels.db`.
- **Game titles cannot be changed.** They come from an internal firmware database keyed on
  cartridge ID. Renaming folders or editing `settings.json` does nothing. Unrecognised
  carts show as "Unknown Cartridge" permanently — but they *can* be given artwork.
- **Cartridge ID = CRC32 of the first 8 KiB of ROM, Z64 byte order**, 8 lowercase hex
  digits. It's the folder-name suffix and the `labels.db` key. Regional variants and
  revisions have different IDs — which is why one copy of a game has art and another
  doesn't.
- **EverDrive X-series needs both** cart OS V3.09+ **and** bootloader v5.04, and the
  bootloader can only be installed from an original N64. Older V2.x/V3.x carts just need
  cart OS V2.13.
- **`settings.json` contains trailing commas** and will fail a strict JSON parser.
- **Global Reset is safe**: it clears settings and paired controllers but leaves Library,
  per-game configs, Controller Paks, Memories and SD contents intact.
- Deleting a Library entry is also non-destructive — settings and Memories return when
  the cartridge is reinserted.
- The 64DD cannot be connected. Expansion Pak is built in (virtual).

## Tone

Users range from "unboxed it yesterday" to people who will happily solder a resistor onto
a cartridge edge connector. Match them. For a beginner, lead with the physical steps and
skip the binary format. For someone comfortable at a shell, give the commands and the
reason the format works the way it does. Either way: no bluffing. If a compatibility
question can only be settled by checking a vendor's current release notes, say so and
check.
