# Controllers, accessories, Memories and Gallery

Source: User Guide v1.5.0 sections 4, 5, 6.2–6.4.

## Contents
- [Compatible media](#compatible-media)
- [Original accessories](#original-accessories)
- [Controllers](#controllers)
- [Rumble and Controller Pak](#rumble-and-controller-pak)
- [Hotkeys](#hotkeys)
- [Memories](#memories)
- [Gallery and screenshots](#gallery-and-screenshots)

## Compatible media

- Official Nintendo-manufactured N64 cartridges, **all regions**
- Official reproduction cartridges
- Cartridge real-time clocks and SmartMedia card readers work
- Expansion Pak functionality is built in (virtual) for supported games
- The **64DD disk drive cannot be mounted** to the Analogue 3D

## Original accessories

Supported through the four original-style controller ports:

Official standard and special N64 controllers · Tsurikon 64 · ASCIIWHEEL 64 ·
Densha de Go 64 controller · N64 Mouse · VRU/VRS · Rumble Pak · Transfer Pak ·
Controller Pak · Bio Sensor.

An original N64 controller with an accessory slot is required to use original
controller accessories.

## Controllers

Up to four Bluetooth, four original, or two USB controllers — any combination up to four
total.

Supported wireless:

| Brand | Model |
| --- | --- |
| 8BitDo | 64 Bluetooth controller |
| 8BitDo | Modkit for original N64 controllers |
| Nintendo | Switch Online N64 controllers |

**8BitDo 64 and Modkit must be updated and set to D-mode** (switch on the back) before
pairing. Firmware updater: <https://support.8bitdo.com/firmware-updater.html>.
3DOS 1.5.0's Modkit C-button fix requires Modkit firmware 1.04 or later.

Pairing: press the pairing button on the front — the power LED flashes blue and the
controller is assigned the next free player slot. Press again to cancel.

Priority: original controllers take precedence over wireless and USB, and will displace
an already-connected controller in that slot. Wireless controllers can be used while
charging over USB.

## Rumble and Controller Pak

With a wireless controller the console provides **virtual** Controller Pak and Rumble Pak
functionality, picking the most suitable one when a game starts. Switch between them
in-game with **Select** on the 8BitDo 64.

Constraints that cause real data loss if ignored:

- Virtual Controller Pak is **player 1 only** and requires an SD card.
- Do **not** switch to an original controller mid-game while using the virtual pak.
- Only remove or switch original accessories when a game tells you to.
- Virtual Controller Pak data is written to the SD card when the cartridge is quit or the
  console is powered off — so never remove the card while a game is running.

Original Controller Paks and Rumble Paks work by inserting them into the back of a
connected original controller.

## Hotkeys

Available actions: In-Game Menu · Cycle Display Modes · Select Rumble/Controller Pak ·
Create Memory · Quick Load Memory · Create Screenshot · Library jump to inserted
cartridge · Library alphabetical index.

Documented button combinations:

| Action | 8BitDo 64 | Original N64 controller |
| --- | --- | --- |
| Create Memory | Home + D-Pad Up | Z + Start + C-Up |
| Quick Load Memory | Home + D-Pad Down | Z + Start + C-Down |
| Screenshot | Star | Z + Start + R (also 8BitDo ModKit); Capture on NSO |
| Select Rumble/Controller Pak | Select | not available |

The full per-controller chart lives on the console: **Settings → About → 3DOS Hotkeys**.
Point users there rather than guessing at a combination — the guide renders the rest as
button glyphs.

## Memories

Save states, stored on the SD card.

- In Library, press **down** on a game to see its Memories; also reachable from the
  in-game menu.
- Up to **20 Memories per game**. When full, creating a new one deletes the oldest —
  **pin** a Memory to protect it.
- Quick Load can be disabled at Settings → System → Enable Quick Load.
- 3DOS 1.5.0 made quick-loading instant and added a 'Recent Memory' startup action
  (original cartridges only).

Two behaviours worth warning about:

- **Using a game's own save function after loading a Memory overwrites the cartridge
  save or Controller Pak file.**
- Some games (F-Zero X is the usual example) do not tolerate hot-plugged controllers.
  When loading a Memory, make sure the number of active player slots matches what the
  'Active Players' section shows.

## Gallery and screenshots

- Screenshots are saved with date and time. From Library press **R** for Gallery; **B**
  jumps to the most recent shot.
- Full-screen viewer: select and press **A**; **L**/**R** to browse; **A** toggles the menu.
- 4K export: in the full-screen viewer press **C-Right** to configure ODM and HDR (it
  defaults to how the shot was captured), then **C-Down** to export.
- Exports land in `<SD>/Gallery/4K Export/N64` as lossless 4K PNGs; HDR exports are
  labelled in the filename.
- Requires an SD card; 4K export requires a compatible 4K display. 4K exports appear in
  the Gallery but cannot be opened in the full-screen viewer.
- If Horizontal Upscaling is enabled, screenshots capture it.
