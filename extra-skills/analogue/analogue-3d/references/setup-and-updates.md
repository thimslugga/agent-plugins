# Setup, 3DOS updates and recovery

Source: Analogue 3D User Guide v1.5.0 (2026-07-21), sections 1, 1.1, 2, 3, 8.4.

## Contents
- [First-time setup](#first-time-setup)
- [Display requirements](#display-requirements)
- [SD card requirements](#sd-card-requirements)
- [Updating 3DOS](#updating-3dos)
- [SD Connect mode](#sd-connect-mode-usb-c)
- [Force OS update (recovery)](#force-os-update-recovery)
- [LED reference](#led-reference)
- [Version history](#version-history)

## First-time setup

1. Site the console away from heat sources; not in a closed cabinet. It vents through
   dust filters on the bottom left and right edges.
2. Power supply into AC, included USB-C cable into the **Power Port** on the back.
   All LEDs flash white briefly when power is detected.
3. HDMI to a UHD (4K) display with the included cable.
4. Set the display to Game Mode. ALLM usually does this automatically.
5. Slide and release the Power Switch.
6. Follow the on-screen setup.

Use the included HDMI cable, USB-C cable and power supply. The PSU must be
**USB-C PD 3.0, 18 W or more** — an underpowered supply produces a blinking
orange power LED and no boot, which is easy to misread as a dead console.

## Display requirements

4K output needs a display that accepts **4K 50/60 Hz 4:4:4 RGB**. Some 4K sets only
negotiate 1080p because they offer incompatible refresh rates or restricted colour
formats at 60 Hz — that is a display limitation, not a fault.

HDMI modes available in Settings → Display: UHD (4K 2160p), FHD (1080p),
UHD 50 Hz, FHD 50 Hz. Use a 50 Hz mode when forcing PAL region.

## SD card requirements

- Dedicated card, FAT32 or exFAT, up to 1 TB. A 16 GB card ships pre-installed.
- Required for: 3DOS updates, Library persistence, virtual Controller Pak, Memories,
  Gallery/screenshots, and label artwork.
- **Never insert or remove the card while the console is powered on.** Library data,
  Controller Pak saves and Memories are written on quit/power-off, so pulling the card
  mid-game loses them.

## Updating 3DOS

Two supported paths. Both need the update file at the **root** of the SD card, and
both take 3–6 minutes with a solid yellow power LED and blinking controller LEDs.
Do not power off during the update.

### Via SD card reader
1. Download the latest 3DOS from <https://www.analogue.co/support/3d>.
2. Power the 3D fully off, remove the SD card.
3. **Delete any older update file already in the card root** — leftover update files are
   the most common cause of a failed update.
4. Copy the new file to the root.
5. Reinsert the card, power on. The update starts automatically and the console
   reboots when finished.

On Fedora with GNOME automount:

```sh
SD="/run/media/$USER/ANALOGUE 3D"
ls -la "$SD"/*.bin                 # see what update files are staged
rm -f "$SD"/*.bin                  # clear old ones
cp ~/Downloads/AnalogueOS_3D_*.bin "$SD"/
md5sum ~/Downloads/AnalogueOS_3D_*.bin   # compare with the MD5 on the release notes page
sync && udisksctl unmount -b /dev/disk/by-label/ANALOGUE\ 3D
```

Verifying the MD5 against the release-notes page is worth the ten seconds; a
truncated download is indistinguishable from a bad SD card at the console.

### Via USB-C SD Connect
Use when the card is glued in place, or there is no card reader. See below.

## SD Connect mode (USB-C)

Exposes the installed SD card to a computer as mass storage.

1. Power the 3D fully off; disconnect controllers and cables. Leave the SD card in.
2. Connect the 3D's **power port** to the computer with the included USB-C cable
   (USB-A to USB-C also works). Wait 5 seconds.
3. Hold **Reset**; while holding it, press and hold the **Power Switch**. Hold both
   until the power LED turns **green**, then release.
4. The card appears on the computer. The power LED breathes green while in this mode.
5. Copy the update file to the root, then power off, reconnect the PSU and HDMI, and
   power on to start the update.

On Linux the card enumerates as an ordinary USB mass storage device:

```sh
lsblk -o NAME,LABEL,FSTYPE,SIZE,MOUNTPOINT
udisksctl mount -b /dev/sdX1        # if it did not automount
# ... copy files ...
sync
udisksctl unmount -b /dev/sdX1
```

Always `sync` and unmount before disconnecting. exFAT writes are buffered
aggressively and a 22 MB update file can still be in page cache when the
progress bar reads 100%.

## Force OS update (recovery)

For a console that boots to nothing usable, or an update that failed halfway:

1. Put a card containing the update file in the slot.
2. With the 3D **powered off**, hold the **Pairing Button**, then briefly press the
   Power Switch.
3. Keep holding pairing until the power LED turns **yellow**. The update runs.

This is the first thing to try before assuming hardware failure.

## LED reference

| Power LED | Meaning |
| --- | --- |
| Solid white | Powered on, normal |
| Solid yellow | Updating 3DOS |
| Blinking blue | Controller pairing mode |
| Breathing green | SD Connect mode |
| Solid orange | Too hot — improve ventilation, clean dust filters |
| Blinking orange | Incompatible PSU (needs PD 3.0, 18 W+) |
| Blinking orange + controller LEDs 1,2 | Bad USB device in the left USB port |
| Blinking orange + controller LEDs 3,4 | Bad USB device in the right USB port |
| Intermittent blinking orange | System clock battery low |
| Blue/red blinking pattern | Diagnostic code — contact Analogue support |

Controller LEDs: solid white = that player slot is connected; all blinking once = reboot.

## Version history

Current as of 2026-08-24 — **always confirm against
<https://www.analogue.co/support/3d/firmware> before advising an update**, because
this list goes stale.

| 3DOS | Date | Notable |
| --- | --- | --- |
| 1.5.0 | 2026-07-21 | Horizontal (internal) upscaling; instant Memory quick-load; 'Recent Memory' startup action; new Advanced menu; 8BitDo Modkit C-button fix (needs Modkit fw 1.04+) |
| 1.4.0 | 2026-06-23 | |
| 1.3.0 | 2026-05-15 | |
| 1.2.0–1.2.6 | 2026-01-30 → 2026-04-24 | |
| 1.1.9 | 2025-11-28 | Widely cited as the build that improved EverDrive launch behaviour |
| 1.1.0 | 2025-11-18 | |

The guide itself is versioned separately (v1.5.0, 2026-07-21) at
<https://www.analogue.co/support/3d/guide>.
