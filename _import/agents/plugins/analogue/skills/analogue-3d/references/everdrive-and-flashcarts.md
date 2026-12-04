# EverDrive 64 and flash carts on the Analogue 3D

The single most-reported Analogue 3D problem: an EverDrive 64 that boots fine on real
hardware sits at a black screen on the 3D. It is a known, fixed incompatibility, not a
broken console or a broken cart.

## Contents
- [Diagnose first](#diagnose-first)
- [X-series (X5 / X7): the fix](#x-series-x5--x7-the-fix)
- [Older V2.x / V3.x carts](#older-v2x--v3x-carts)
- [No access to an original N64](#no-access-to-an-original-n64)
- [Version reference](#version-reference)
- [After it boots](#after-it-boots)
- [Other flash carts](#other-flash-carts)

## Diagnose first

Ask three questions before recommending anything:

1. **Which cart?** EverDrive-64 **X5** or **X7** (X-series) versus the older
   **V2.0 / V2.5 / V3.0**. The fix is different and they are not interchangeable.
2. **Which cart OS?** Shown on the EverDrive menu screen. X-series needs V3.09 or newer.
3. **Is there any original N64 available**, even borrowed for ten minutes? This decides
   between a five-minute software fix and a hardware modification.

Symptom that confirms the diagnosis: the cart works on a real N64, and on the 3D you get
a black screen or nothing at all rather than a Library entry that fails to launch.

## X-series (X5 / X7): the fix

Two parts. Both are needed; the OS update alone is not enough.

**Part 1 — update the cartridge OS**

```sh
# Back up the existing ED64 folder first; krikzz recommends this for every OS update
cp -a /run/media/$USER/EVERDRIVE/ED64 ~/backups/ED64-$(date +%F)

# Download and extract to the SD card root
# https://krikzz.com/pub/support/everdrive-64/x-series/OS/
unzip -o OS-V3.11.zip -d /run/media/$USER/EVERDRIVE/
sync
```

**Part 2 — install bootloader v5.04**

1. Download `bootrom-v5.04.b64` from
   <https://krikzz.com/pub/support/everdrive-64/x-series/bootloader/> and copy it
   anywhere on the EverDrive's SD card.
2. **Run the cartridge on an original N64.** With the old bootloader it will not start
   on the Analogue 3D at all, so this step cannot be done on the 3D.
3. In the cartridge menu, select `bootrom-v5.04.b64` and press **A**.
4. When the installer screen opens, press **START** to begin.
5. Wait for it to finish, then move the cart to the 3D.

Carts bought new since late 2025 ship with this bootloader already, so a recent
purchase may only need the OS update — or nothing at all.

## Older V2.x / V3.x carts

No bootloader step. Install cart OS **V2.13** and you are done:
<https://krikzz.com/pub/support/everdrive-64/v2x-v3x/os-bin/OS-V2.13.zip>

Note that X-series OS 3.07 dropped support for V3.x/V2.x carts, so do not put a 3.x OS
on an older cart — the 2.x line is the correct branch for them.

## No access to an original N64

Three options, in order of preference:

1. **Borrow one.** The bootloader flash takes under a minute. Local retro shops, a
   friend, a library makerspace — worth an hour of effort to avoid the alternatives.
2. **Hardware fix: a 1 kΩ pull-down resistor on cartridge pin AD7.** With this in place
   the cart works on the Analogue 3D on any firmware and any bootloader. Forum members
   have demonstrated no-solder approaches:
   <https://krikzz.com/forum/index.php?topic=13718.msg94788#msg94788>
   Discussion thread: <https://krikzz.com/forum/index.php?topic=13718.0>
3. **Try the firmware-and-region workaround.** Widely reported to work, not officially
   guaranteed: update the 3D to the latest 3DOS **first**, then set
   Settings → Hardware → **Region = NTSC** (rather than Auto), then launch the
   EverDrive. Costs nothing to try before reaching for a soldering iron.

Present option 2 as a real option but be honest that it is a permanent modification of
the cartridge and that option 1 is easier for most people.

## Version reference

Confirm against <https://krikzz.com/pub/support/everdrive-64/x-series/OS/> before
advising — these move.

| Item | Version (as of 2026-08-24) | Notes |
| --- | --- | --- |
| X-series cart OS | **V3.11** (2026-05-19) | ROM size limit removed; ROM config db update |
| | V3.10 (2025-11-28) | Memory timing optimisations for the 3D in **Unleashed** overclock mode |
| | V3.09 (2025-11-26) | Bootloader installer function; Analogue 3D compatibility patches |
| X-series bootloader | **bootrom-v5.04.b64** (2025-11-26) | The A3D compatibility fix |
| V2.x/V3.x cart OS | **V2.13** | Separate branch for pre-X-series carts |

If the user is chasing frame rate with **Unleashed** overclock on the 3D, V3.10 or newer
matters specifically — that release exists for exactly that combination.

## After it boots

- The 3D cannot identify a flash cart, so it appears in Library as
  **"Unknown Cartridge"** and the name cannot be changed. That is a firmware-side
  limitation, not something the SD card can override.
- You *can* give it artwork. Find its cart ID from the folder name under
  `<SD>/Library/N64/Games/` and add a label:

  ```sh
  SD="/run/media/$USER/ANALOGUE 3D"
  ls "$SD/Library/N64/Games" | grep -i unknown        # e.g. "Unknown Cartridge 1c414340"
  a3d_labels.py set "$SD/Library/N64/Images/labels.db" --id 1c414340 --image everdrive.png
  ```

  The ID `fffffffe` is the placeholder for a cartridge the console could not identify at
  all. See `labels-and-artwork.md`.
- Per-game settings still apply to the flash cart's Library entry, but they apply to the
  cart as a whole, not to individual ROMs loaded through it.
- Memories and virtual Controller Pak behaviour with flash carts is less predictable
  than with original cartridges; the 'Recent Memory' startup action is documented as
  supporting original cartridges only.

## Other flash carts

For 64drive, SummerCart64 and similar, the same class of bus-behaviour issue can apply
and vendors have shipped their own firmware fixes on their own schedules. Do not
extrapolate the krikzz procedure to them. Check the vendor's current release notes and
search for recent reports before advising, and say plainly when the answer is not
verified.
