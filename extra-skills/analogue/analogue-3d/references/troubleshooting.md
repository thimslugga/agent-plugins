# Troubleshooting playbooks

Ordered cheapest-and-most-likely first. Official material comes from User Guide
section 8; the rest is community-established practice, marked where relevant.

## Contents
- [Cartridge won't run / black screen / corrupt video or audio](#cartridge-wont-run)
- [Console won't power on](#console-wont-power-on)
- [No video, or only 1080p on a 4K set](#no-video-or-1080p-only)
- [3DOS update fails](#3dos-update-fails)
- [Controller not responding](#controller-not-responding)
- [Console runs hot / solid orange LED](#console-runs-hot)
- [Saves lost or not persisting](#saves-lost-or-not-persisting)
- [Library entry wrong or missing](#library-entry-wrong-or-missing)
- [Game runs oddly after enabling enhancements](#game-runs-oddly-after-enhancements)
- [When to escalate to Analogue](#when-to-escalate)

## Cartridge won't run

Black screen, garbled graphics, wrong colours, crackling audio, game resets when the
console is nudged. Dirty or oxidised cartridge pins cause the large majority of these.

1. **Clean the cartridge pins** with the included cleaner: split the two cleaners apart,
   insert one into the bottom of the cart with the **white side facing the pins**, brush
   side to side 5–10 times, repeat on the other side. Pins should end up shiny gold and
   the oxidation visibly transfers to the cleaner. The same cleaner works on Controller
   Paks, Transfer Paks and Rumble Paks.
2. Reseat the cartridge firmly, straight down.
3. Press the physical **Reset** button.
4. Try a second cartridge to separate "bad cart" from "bad slot".
5. If it is a flash cart or repro, go to `everdrive-and-flashcarts.md` — this is a
   completely different failure mode and cleaning will not help.

Never remove a cartridge while a game is running: quit first via the in-game menu →
**Quit Cartridge**, or cartridge-based saves can be corrupted.

## Console won't power on

1. Confirm power reaches the unit: all LEDs flash white briefly when the USB-C cable
   is connected.
2. **Blinking orange power LED = incompatible PSU.** Needs USB-C PD 3.0, 18 W or more.
   Laptop chargers usually work, phone chargers and unpowered hubs often do not.
3. Check the HDMI cable is fully seated at both ends and is 4K-certified.
4. Blinking orange plus controller LEDs 1,2 (or 3,4) means a bad USB device in the left
   (or right) USB port — unplug it and do not use that device.

## No video, or 1080p only

- The display must support 4K 50/60 Hz **4:4:4 RGB**. Sets that only take 4:2:0 at
  60 Hz will fall back to 1080p; that is expected.
- Use the bundled HDMI cable or a certified 4K one. Long or unbranded cables are a
  frequent cause of dropouts and sparkle.
- Try Settings → Display → HDMI Mode → FHD (1080p) to get a picture, then work upward.
- Bypass AV receivers and switches while diagnosing; many mangle EDID.
- If forcing PAL region, pair it with a 50 Hz HDMI mode.

## 3DOS update fails

1. Is the SD card properly inserted and readable?
2. **Is more than one update file sitting in the card root?** Remove all but the newest.
3. Is the card full, or formatted as something other than FAT32/exFAT?
4. Re-download and check the MD5 against the release notes page.
5. Use the [force OS update](setup-and-updates.md#force-os-update-recovery) sequence:
   powered off, hold Pairing, tap Power, keep holding until the LED turns yellow.
6. Try a different SD card. Cheap or counterfeit cards fail exactly this way.

`a3d_sd.sh verify <sd-root>` checks points 1–3 in one pass.

## Controller not responding

1. Is the controller on the supported list? Wireless support covers the 8BitDo 64
   Bluetooth controller, the 8BitDo Modkit for original N64 controllers, and Nintendo
   Switch Online N64 controllers.
2. **8BitDo 64 and Modkit must be in D-mode** (switch on the back) and on current
   firmware. This is the single most common wireless problem.
   Update at <https://support.8bitdo.com/firmware-updater.html>. 3DOS 1.5.0's Modkit
   C-button fix requires Modkit firmware 1.04 or later.
3. Re-pair: press the pairing button on the front (power LED flashes blue), the
   controller is assigned the next free player slot. Press again to cancel.
4. Charge it.
5. Wired: clean the connector, reseat. Original controllers take priority over wireless
   and USB, and will displace an already-connected controller in that slot.
6. If the USB warning LED pattern appears, stop using that device.

Connection limits: up to four Bluetooth, four original, or two USB controllers, in any
combination up to four total.

## Console runs hot

Solid orange power LED means the operating temperature is too high.

1. Move it into open air — no cabinets, away from other heat sources.
2. Clean the dust filters on the bottom left and right edges with a soft brush or
   canned air.

## Saves lost or not persisting

Understand which save type is involved before advising anything:

| Type | Lives on | Lost when |
| --- | --- | --- |
| Cartridge save (SRAM/EEPROM/FlashRAM) | The cartridge itself | Cart pulled while running; battery dead |
| Virtual Controller Pak | SD card, `controller_pak.img` per game | SD removed while running |
| Memories (save states) | SD card | SD removed while running |
| Original Controller Pak | The physical pak | Pak removed mid-game |

Rules that prevent nearly all reported loss:
- Quit the cartridge from the in-game menu before removing it.
- Never remove the SD card while a game is running — Controller Pak data is flushed on
  quit or power-off.
- Virtual Controller Pak is **player 1 only**, and you must not switch to an original
  controller mid-game while using it.
- **Using an in-game save after loading a Memory overwrites the cartridge save or
  Controller Pak file.** This surprises people constantly.
- Each game holds up to 20 Memories; the oldest is deleted automatically when a new one
  is created. Pin a Memory to protect it.

Back up before firmware updates and before any SD card surgery:
`a3d_sd.sh backup "$SD" ~/backups/analogue3d`.

## Library entry wrong or missing

- Titles come from an **internal firmware database keyed on the cartridge ID**. They
  cannot be changed from the SD card. Renaming the game folder or editing
  `settings.json` has no effect on the displayed name.
- Unrecognised carts (flash carts, homebrew, some repros) display as
  "Unknown Cartridge" permanently. Only the artwork can be customised.
- Deleting a Library entry does not destroy anything: per-game configuration and
  Memories return when the cartridge is reinserted.
- Missing artwork is a separate issue — see `labels-and-artwork.md`.
- Library info and per-game defaults are updated in firmware releases, so a title that
  looks wrong may simply need a newer 3DOS.

## Game runs oddly after enhancements

Overclock, Progressive Output, Horizontal Upscaling, 32-bit colour and de-blur are
per-game settings and several are explicitly experimental or beta. When a specific game
misbehaves — speed changes, instability, corrupt menus, field-rendering artefacts —
revert that game's settings before suspecting hardware:

1. Set Overclock back to **Auto**.
2. Turn **Progressive Output** off (menus using field rendering break with it on).
3. Turn **Horizontal Upscaling** off.
4. If it still misbehaves, enable **Force Original Hardware** for that game, which
   disables all enhancements at once. If the problem disappears, reintroduce settings
   one at a time.

See `settings-and-display.md` for what each option actually does.

## When to escalate

Contact Analogue support if the power LED shows a blue/red blinking diagnostic pattern,
if a force update cannot recover the console, or if the fault persists with a known-good
PSU, HDMI cable, SD card and cartridge. Support: <https://www.analogue.co/support/3d>.
