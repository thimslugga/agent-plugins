# Cartridge label artwork

## Contents
- [How artwork actually works](#how-artwork-actually-works)
- [Diagnosing missing labels](#diagnosing-missing-labels)
- [Getting a starting database](#getting-a-starting-database)
- [Tool options](#tool-options)
- [Command-line recipes](#command-line-recipes)
- [Making artwork that looks right](#making-artwork-that-looks-right)
- [Things that surprise people](#things-that-surprise-people)

## How artwork actually works

When a cartridge is inserted, the console:

1. Computes the cartridge ID (CRC32 of the first 8 KiB of ROM, Z64 order).
2. Looks that ID up in its **internal firmware database** to get the title.
3. Creates or opens `<SD>/Library/N64/Games/<Title> <id>/`.
4. Looks the same ID up in **`<SD>/Library/N64/Images/labels.db`** to get the artwork.

Consequences worth stating plainly to a user:

- **The console ships without any `labels.db`.** Out of the box, every cartridge is
  artwork-less by design. This is the answer to most "my labels are missing" questions.
- Artwork is keyed on cartridge ID, not on title. A PAL copy, a revision, or a repro has
  a different ID and needs its own entry.
- Titles and artwork are independent. A cart can show the right name and no art, or
  (for an unrecognised cart) show "Unknown Cartridge" with perfectly good art.
- Everything lives in one file. Corrupt or truncate `labels.db` and the whole
  collection's artwork goes at once — hence backups before every edit.

## Diagnosing missing labels

Work top to bottom; stop when one explains the symptom.

```sh
SD="/run/media/$USER/ANALOGUE 3D"
LDB="$SD/Library/N64/Images/labels.db"

a3d_sd.sh verify "$SD"                                   # 1. card, layout, db integrity
ls -la "$LDB"                                            # 2. does it exist at all?
a3d_labels.py info "$LDB"                                # 3. header + size sanity
a3d_labels.py missing "$LDB" --games-dir "$SD/Library/N64/Games"   # 4. which carts lack entries
```

| Finding | Meaning | Fix |
| --- | --- | --- |
| No `labels.db` | Never installed | Install a community database |
| Wrong path (e.g. `Images/labels.db` under the wrong parent) | Console won't find it | Must be exactly `<SD>/Library/N64/Images/labels.db` |
| `bad header` | Not a labels.db, or a `._labels.db` sidecar was copied over it | Restore from backup or reinstall |
| Size not `16640 + n × 25600` | Truncated copy — card pulled early, or full card | Recopy with `sync`; check free space |
| File fine, specific carts missing | Those cartridge IDs have no entry | Add them (below) |
| Everything present but nothing shows | SD removed while running, or card not readable | Re-seat card, power-cycle, re-verify |

`a3d_labels.py missing` is the direct answer to "why do *some* of my games have art":
it prints exactly which cartridge IDs the console has seen but the database doesn't
cover.

## Getting a starting database

**retrogamecorps/Analogue-3D-Images** — the stock label images distributed to Analogue 3D
reviewers, packaged as a ready-to-use `labels.db`:
<https://github.com/retrogamecorps/Analogue-3D-Images>

Install:

```sh
SD="/run/media/$USER/ANALOGUE 3D"
git clone https://github.com/retrogamecorps/Analogue-3D-Images.git
mkdir -p "$SD/Library/N64/Images"
cp Analogue-3D-Images/Images/labels.db "$SD/Library/N64/Images/labels.db"
sync
a3d_labels.py info "$SD/Library/N64/Images/labels.db"
udisksctl unmount -b /dev/sdX1
```

Artwork appears as cartridges are inserted. If the user already has a customised
database, **merge instead of overwrite**:

```sh
a3d_labels.py merge Analogue-3D-Images/Images/labels.db mine.db -o labels.db
# later files win; add --keep-base to protect existing entries instead
```

## Tool options

Match the tool to the person.

**A3D Manager** — <https://www.a3dmanager.com> (unofficial, by TheLeggett;
source at <https://github.com/TheLeggett/A3D-Manager>). A hosted progressive web app
that talks to the SD card either through a card reader or the 3D's USB-C SD Connect
mode; installable from Chrome for offline use. Best choice for most people:

- Label management with local editing and a global "Sync Now" to push artwork to the card
- Annotated Controller Pak / save backups
- A UI for per-game Display and Hardware settings, including copy/paste of settings
  between cartridges in bulk
- Export of specific cartridge data or a full dump of settings
- A bundled database of 340+ known cartridge IDs mapped to titles, regions and languages

**enoznal label editor** — <https://enoznal.com/3d/labels.html>, the browser tool the
Analogue-3D-Images README recommends for modifying or adding images to a database.
Good for a handful of quick edits with no install.

**`scripts/a3d_labels.py`** (bundled here) — scriptable, no GUI, no network, works over
SSH on a headless box. Best for batch work, diagnosis, CI-style repeatability, or when
someone wants to understand what is actually happening to the file.

Recommend A3D Manager for casual users; reach for the script when the task is
diagnostic, bulk, or automated.

## Command-line recipes

```sh
SD="/run/media/$USER/ANALOGUE 3D"
LDB="$SD/Library/N64/Images/labels.db"
GAMES="$SD/Library/N64/Games"

# Always work on a copy, then put it back
cp "$LDB" ~/labels.db

# What is in there
a3d_labels.py info ~/labels.db
a3d_labels.py list ~/labels.db --games-dir "$GAMES"

# What is missing
a3d_labels.py missing ~/labels.db --games-dir "$GAMES"

# Add or replace one cartridge's art
a3d_labels.py set ~/labels.db --id ac631da0 --image goldeneye.png
a3d_labels.py set ~/labels.db --id 1c414340 --image everdrive.png --fit contain

# Batch: add every PNG in a directory named <cartid>.png
for f in art/*.png; do
    id=$(basename "$f" .png)
    a3d_labels.py set ~/labels.db --id "$id" --image "$f"
done

# Pull existing art out to edit it
a3d_labels.py extract ~/labels.db ./art --games-dir "$GAMES"

# Work out the ID for a cart the community db doesn't cover
a3d_cartid.py "My Repro Cart.z64"

# Put it back and leave cleanly
cp ~/labels.db "$LDB" && sync
udisksctl unmount -b /dev/sdX1
```

`set`, `remove` and `merge` write a `.bak` beside the target and write atomically via a
temp file plus `fsync`, so an interrupted write cannot leave a half-file. Pass
`--no-backup` only when the user has their own backup.

Writing a 22 MB `labels.db` to an SD card takes roughly 25–40 seconds depending on the
card; larger write chunks are meaningfully faster than small ones. Slowness here is
normal, not a hang.

## Making artwork that looks right

The console stores each label at **74 × 86 pixels, BGRA**. That is small — roughly a
thumbnail — so:

- Start from a clean, high-contrast scan or a vector recreation, not a photo of a cart.
- Crop to the label area with the same proportions (74:86 is slightly taller than wide,
  matching an N64 label). `--fit stretch` (default) fills the frame; `--fit contain`
  letterboxes with transparency and preserves aspect.
- Downscale with a good filter — the script uses Lanczos.
- Fine print will not survive. Favour the big central logo.
- Alpha is preserved, so transparent corners work.
- Cartridge *colour* is separate: Settings → Customization → Cartridge Color, per game,
  defaulting to the colour of the original release.

## Things that surprise people

- **You cannot rename a game.** Titles come from firmware. Folder names and
  `settings.json` `title` fields are ignored. Unknown carts stay "Unknown Cartridge"
  forever — only their artwork is customisable.
- Deleting a Library entry does not lose settings or Memories; they return with the cart.
- Do not remove the SD card while a game is running, or Library data may not be written.
- A macOS `._labels.db` copied over the real file produces "bad header" — recognisable
  because the file will be a few KB rather than megabytes.
- Community databases cover known NTSC releases best. Japanese and PAL variants,
  revisions, repros and homebrew usually need entries added by hand.
