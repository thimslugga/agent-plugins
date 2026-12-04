# Display modes, HDR and per-game settings

Source: User Guide v1.5.0 sections 6.5, 6.6, 7.1–7.4. Defaults marked **bold**.

## Contents
- [Global display settings](#global-display-settings)
- [HDR and luminance](#hdr-and-luminance)
- [Original Display Modes](#original-display-modes)
- [Per-game hardware](#per-game-hardware)
- [Advanced: overclock and experimental features](#advanced-overclock-and-experimental-features)
- [System settings](#system-settings)
- [Suggested starting points](#suggested-starting-points)

## Global display settings

Settings → Display.

| Option | Values | Notes |
| --- | --- | --- |
| HDMI Mode | UHD 2160p, FHD 1080p, UHD 50 Hz, FHD 50 Hz | Auto-detected. Pair 50 Hz with forced PAL. |
| ALLM | **On** / Off | Auto Low Latency Mode; needs HDMI 2.1 on the display. |
| HDR | **On** / Off | Auto-enabled on compatible displays; ODMs use HDR10 fully. |
| Avg/Max Luminance | see below | Only visible when HDR is on. |

## HDR and luminance

| Setting | Recreates |
| --- | --- |
| **125/400 nits (CRT)** | Typical consumer CRT |
| 200/650 nits (BVM) | Professional/broadcast monitor |
| 250/800 nits | Brighter, works on most displays |
| 300/950 nits | Brighter still; may be tone-mapped by some sets |
| 500/1700 nits | Brightest; only the newest displays |

Getting this right matters more than any other setting for how the ODMs look:

- Set the display's HDR tone mapping to **HGiG** if available, otherwise disable it.
- Ensure Game Mode is active (or ALLM is working).
- Keep max luminance within what the panel can actually do. Overshooting causes washed
  out colour and tone-mapping compensation.
- Recreating a CRT beam needs high peak *localised* brightness, which is why OLED is
  recommended for the advanced HDR modes.
- Average luminance = 100% APL full-page fill; max luminance ≈ a 25% APL window.

## Original Display Modes

Per-game: Display Mode ∈ **BVM** / CRT / PVM / Scanlines / Clean.

CRT-family options (BVM, PVM, CRT, Scanlines):

| Option | Values | BVM | PVM | CRT | Scanlines |
| --- | --- | --- | --- | --- | --- |
| Horizontal Beam Convergence | Consumer / Professional / Off | **Prof** | **Prof** | **Consumer** | **Off** |
| Vertical Beam Convergence | Consumer / Professional / Off | **Prof** | **Prof** | **Consumer** | **Off** |
| Edge Overshoot | On / Off | **Off** | **On** | **On** | **Off** |
| Edge Hardness | **Soft** / Hard | | | | |
| Image Size | **Fill** / Integer / Integer+ | | | | |
| Image Fit | **Original** / Stretch / Cinema Zoom | | | | |

Clean mode:

| Option | Values |
| --- | --- |
| Interpolation Algorithm | **BC-Spline** / Bilinear / Blackman-Harris / Lanczos2 |
| Gamma Transfer Function | **Tube** / Modern |
| Sharpness | Very Soft / Soft / **Medium** / Sharp / Very Sharp |
| Image Size | **Fill** / Integer / Integer+ |
| Image Fit | **Original** / Stretch / Cinema Zoom |

3DOS 1.5.0 re-tuned the `Integer+` defaults across the library; existing custom
configurations were left alone, so a user with old per-game settings will not see the
improvement until they reset those games.

Display modes can be cycled in-game with the Cycle Display Modes hotkey, which is the
fastest way to let someone choose by eye rather than by description.

## Per-game hardware

Settings → Hardware, applied per cartridge.

| Option | Values | What it does |
| --- | --- | --- |
| Virtual Expansion Pak | on/off | Built-in Expansion Pak. Locked on for games that require it. |
| Region | **Auto** / NTSC / PAL | Auto picks per game. Forced PAL wants a 50 Hz HDMI mode. Forcing NTSC is also part of one EverDrive workaround. |
| De-blur | **On** / Off | On = removes the original VI blur filter for sharper pixels. Suits 2D-heavy games and Clean mode. |
| 32-bit Colour | **On** / Off | Forwards the full internal RGBA colour that original hardware truncated to 16-bit. Better gradients, less dithering. |
| Disable Texture Filtering | On / **Off** | Off keeps the original smooth look; on gives sharp blocky texels and exposes low-res assets. |
| Disable Antialiasing | On / **Off** | Off keeps the original coverage-mask AA; on gives sharper but jaggier edges. |

The naming is worth double-checking when reading `settings.json`: the UI says
"De-blur: On", the file stores `disableDeblur: false`.

## Advanced: overclock and experimental features

| Option | Values | Notes |
| --- | --- | --- |
| Force Original Hardware | On / **Off** | Disables *all* enhancements — overclock, 32-bit colour, progressive output, upscaling. The one-switch A/B test when a game misbehaves. |
| Overclock | **Auto** / Enhanced / Enhanced+ / Unleashed | Enhanced = RAM. Enhanced+ = RAM + video. Unleashed = RAM + video + CPU. Manual settings can cause increased game speed or instability. |
| Progressive Output (beta) | On / **Off** | Full framebuffer every frame instead of the interlaced CRT image. Better than de-interlacing, but breaks games and menus that use field rendering. Overclocking can help it. |
| Horizontal Upscaling | On / **Off** | Doubles horizontal resolution (640×480 → 1280×480) with no timing or performance cost and no effect on 2D. Works with all ODMs; Gallery screenshots capture it. Added in 3DOS 1.5.0. |

Overclock **Auto** adjusts per game compatibility and is the right default. If a user
is running an EverDrive in **Unleashed** mode, cart OS V3.10+ contains memory-timing
optimisations specifically for that combination.

## System settings

| Option | Notes |
| --- | --- |
| Version and Update | Shows the current 3DOS version; manual SD update |
| Date & Time | Timezone with automatic DST |
| Startup Action | Library / play inserted cartridge / load most recent Memory. Cartridge mode needs a controller connected on P1 at power-on. Recent Memory works with original cartridges only. |
| Enable Quick Load | Toggles the Memory quick-load hotkey |
| Global Reset | Factory settings + forgets paired controllers. **Leaves** Library, per-game configs, virtual Controller Paks, Memories and SD contents intact. |

Global Reset is a safe first step for controller and UI weirdness — it does not touch
the user's data.

## Suggested starting points

Offer these as starting points to taste, not as correct answers.

**Authentic CRT living-room look (4K OLED, HDR)**
ODM `CRT`, Edge Hardness Soft, Image Size Fill, HDR on, 125/400 nits, De-blur **off**
(keep the original filter), 32-bit colour on, Horizontal Upscaling on.

**Sharp modern look**
ODM `Clean`, BC-Spline, Gamma Tube, Sharpness Medium, De-blur on, 32-bit colour on,
Disable Texture Filtering off (leave the original filtering — turning it off is a taste
call, not an upgrade), Horizontal Upscaling on.

**Reference / broadcast**
ODM `BVM`, Professional convergence both axes, 200/650 nits, Image Size Integer+.

**Maximum performance in a struggling game**
Overclock `Enhanced+` first; only try `Unleashed` if that is not enough, and expect
some games to change speed. Turn Progressive Output off while testing.

**Something looks wrong**
Force Original Hardware on. If the problem disappears, re-enable settings one at a time.
