# SD card layout and file formats

Everything the console cannot regenerate lives here, on one removable card with no
redundancy. Format details are community-reverse-engineered (primarily by the A3D
Manager project) and match observed behaviour, but they are not an Analogue
specification and could change in a firmware update.

## Contents
- [Directory layout](#directory-layout)
- [Cartridge IDs](#cartridge-ids)
- [settings.json](#settingsjson)
- [controller_pak.img](#controller_pakimg)
- [library.db](#librarydb)
- [labels.db](#labelsdb)
- [Mounting and formatting on Linux](#mounting-and-formatting-on-linux)

## Directory layout

```
<SD root>/
├── AnalogueOS_3D_*.bin              # firmware update, root only, delete after updating
├── Library/
│   └── N64/
│       ├── Games/
│       │   └── <Game Title> <8-hex-id>/
│       │       ├── controller_pak.img    # virtual Controller Pak, 32768 bytes
│       │       └── settings.json         # per-game display + hardware settings
│       ├── Images/
│       │   └── labels.db                 # all cartridge artwork, one file
│       └── library.db                    # index of known cartridge IDs
├── Gallery/
│   └── 4K Export/N64/                    # lossless 4K PNG exports
└── Settings/
    └── Global/
```

Notes that matter in practice:

- Folder names are created by the console. **Renaming them changes nothing** — the
  displayed title comes from an internal firmware database keyed on the cartridge ID.
- macOS creates `._` sidecar files (`._labels.db` and friends). Harmless, but they
  confuse people reading the card; clean with `find "$SD" -name '._*' -delete`.
- Files are typically mode 700 when the card is read on a POSIX system.

## Cartridge IDs

The 8-hex-digit suffix on each game folder is how everything on the card is keyed.

**ID = CRC32 (IEEE 802.3) of the first 8192 bytes of the ROM, in big-endian Z64 byte
order**, printed as 8 lowercase hex digits.

Because byte order matters, the same game dumped as `.v64` or `.n64` produces a
different checksum unless it is normalised to Z64 first — which is what
`scripts/a3d_cartid.py` does before hashing.

```sh
a3d_cartid.py "Super Mario 64 (U) [!].z64"
a3d_cartid.py --batch ~/roms --games-dir "/run/media/$USER/ANALOGUE 3D/Library/N64/Games"
```

Known values, useful for sanity checks:

| ID | Game |
| --- | --- |
| `03cc04ee` | Mario Kart 64 |
| `04079b93` | Super Smash Bros. |
| `ac631da0` | GoldenEye 007 |
| `b04b4109` | Star Fox 64 |
| `b393776d` | Super Mario 64 |
| `e5240d18` | The Legend of Zelda: Ocarina of Time |
| `fffffffe` | placeholder for an unidentified cartridge |

Regional variants and revisions have different IDs, which is exactly why a PAL copy of a
game can show up with no artwork while the NTSC copy has some.

## settings.json

Per-game display and hardware configuration. **The console writes JSON with trailing
commas**, which is invalid JSON — a strict parser will reject it. Sanitise before
parsing:

```python
import json, re
def load_a3d_json(path):
    text = open(path, encoding="utf-8").read()
    return json.loads(re.sub(r",(\s*[}\]])", r"\1", text))
```

Shape:

```json
{
  "title": "GoldenEye 007",
  "display": {
    "odm": "crt",
    "catalog": {
      "bvm":       { "horizontalBeamConvergence": "Professional",
                     "verticalBeamConvergence": "Professional",
                     "enableEdgeOvershoot": false,
                     "enableEdgeHardness": false,
                     "imageSize": "Fill",
                     "imageFit": "Original" },
      "pvm":       { "...": "same shape" },
      "crt":       { "...": "same shape" },
      "scanlines": { "...": "same shape" },
      "clean":     { "interpolationAlg": "BC Spline",
                     "gammaTransferFunction": "Tube",
                     "sharpness": "Medium",
                     "imageSize": "Fill",
                     "imageFit": "Original" }
    }
  },
  "hardware": {
    "virtualExpansionPak": true,
    "region": "Auto",
    "disableDeblur": false,
    "enable32BitColor": true,
    "disableTextureFiltering": false,
    "disableAntialiasing": false,
    "forceOriginalHardware": false,
    "overclock": "Auto"
  }
}
```

Value domains: `odm` ∈ bvm|pvm|crt|scanlines|clean · beam convergence ∈ Off|Consumer|
Professional · `imageSize` ∈ Fill|Integer|Integer+ · `imageFit` ∈ Original|Stretch|
Cinema Zoom · `interpolationAlg` ∈ BC Spline|Bilinear|Blackman Harris|Lanczos2 ·
`gammaTransferFunction` ∈ Tube|Modern|Professional · `sharpness` ∈ Very Soft|Soft|
Medium|Sharp|Very Sharp · `region` ∈ Auto|NTSC|PAL · `overclock` ∈ Auto|Enhanced|
Enhanced+|Unleashed.

Copying one game's `settings.json` to another game's folder is the manual equivalent of
A3D Manager's copy/paste settings feature. The `title` field is cosmetic and has no
effect. Do it with the console off and the card unmounted cleanly.

## controller_pak.img

Raw 32768-byte (256 Kbit) N64 Controller Pak dump: 123 pages of 256 bytes, with index
and allocation tables in the first pages. The `file` command sometimes calls it a TGA
image; it is not. These are ordinary N64 mempak images, so standard N64 mempak tools
generally read them.

Back these up before firmware updates: `a3d_sd.sh saves "$SD" ~/backups`.

## library.db

Fixed 16736-byte binary index of cartridge IDs the system knows about (magic `0x07`,
identifier `Analogue-Co`, type `Analogue-3D.library`, IDs as little-endian uint32 from
offset `0x100`, capacity 1112). Rarely worth touching by hand. Deleting a Library entry
from the UI is safe — configuration and Memories come back when the cart is reinserted.

## labels.db

The artwork database. Full treatment in `labels-and-artwork.md`; summary here:

| Property | Value |
| --- | --- |
| Path | `<SD>/Library/N64/Images/labels.db` |
| Header | 256 bytes: `0x07` + `Analogue-Co`, type `Analogue-3D.labels`, version 2.0 |
| ID table | from `0x100`, uint32 little-endian, **sorted ascending**, padded with `0xFF` |
| Image data | from `0x4100`, 25600 bytes per slot |
| Image | 74 × 86 px, **BGRA**, 25456 bytes + 144 bytes of `0xFF` padding |
| Size | `0x4100 + n × 25600` — any other size means corruption |
| Max entries | 4096 |

Slot order follows ID-table order, so adding an entry means re-sorting the table *and*
shifting every later image. Use `scripts/a3d_labels.py`, which rebuilds and writes the
file atomically, rather than patching bytes.

## Mounting and formatting on Linux

```sh
lsblk -o NAME,LABEL,FSTYPE,SIZE,MOUNTPOINT
SD="/run/media/$USER/ANALOGUE 3D"          # GNOME automount path on Fedora

udisksctl mount -b /dev/sdX1               # manual mount
sync && udisksctl unmount -b /dev/sdX1     # always sync before pulling the card
udisksctl power-off -b /dev/sdX            # for USB readers
```

Reformatting (destroys everything — back up first):

```sh
sudo dnf install exfatprogs dosfstools     # Fedora
sudo mkfs.exfat -n "ANALOGUE 3D" /dev/sdX1       # exFAT, for cards > 32 GB
sudo mkfs.vfat -F 32 -n "ANALOGUE3D" /dev/sdX1   # FAT32
```

Cards up to 1 TB are supported. After reformatting, the console rebuilds `Library/`
itself; restore your backup afterwards to get artwork, settings and saves back.

Buffered writes are the main hazard: a 22 MB `labels.db` or firmware file can still be
in page cache when the copy command returns. Always `sync` and unmount cleanly, and
never pull the card while the console is powered on.
