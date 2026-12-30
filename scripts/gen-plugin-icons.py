#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow>=10"]
# ///
"""Generate plugins/<name>/assets/icon.png for every plugin.

Each icon is a 512x512 PNG: a rounded square in the plugin's color with a
short white monogram. Edit MONOGRAMS or COLORS and re-run to change one.

    uv run scripts/gen-plugin-icons.py            # all plugins
    uv run scripts/gen-plugin-icons.py bash herdr # only these
"""

from __future__ import annotations

import hashlib
from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFont  # ty: ignore[import-not-found] - inline dependency

ROOT = Path(__file__).resolve().parent.parent
PLUGINS = ROOT / "plugins"
SIZE = 512
SCALE = 2  # render at 2x, then downsample for smooth edges
SHORT_MONOGRAM = 2  # monograms longer than this get a wider text box
FONTS = [
    "/usr/share/fonts/google-noto/NotoSans-Bold.ttf",
    "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans-Bold.ttf",
]

# Palette: every color keeps white text above WCAG AA (4.5:1).
PALETTE = {
    "indigo": "#4338CA",
    "blue": "#1D4ED8",
    "sky": "#0369A1",
    "cyan": "#0E7490",
    "teal": "#0F766E",
    "green": "#15803D",
    "amber": "#B45309",
    "orange": "#C2410C",
    "red": "#B91C1C",
    "rose": "#BE123C",
    "pink": "#BE185D",
    "purple": "#7E22CE",
    "violet": "#6D28D9",
    "slate": "#334155",
    "stone": "#57534E",
}

MONOGRAMS = {
    "ai-driven-development": "AI",
    "amazon": "Am",
    "analogue": "An",
    "app-dev": ">_",
    "asd-ste100": "STE",
    "autohotkey": "AHK",
    "autohotkey-lsp": "Ah",
    "aws": "AWS",
    "bash": "$_",
    "bash-lsp": "sh",
    "bevy": "Bv",
    "borris-cherny-archetype": "BC",
    "bridge-crew": "Br",
    "builder": "Bu",
    "caddy": "Ca",
    "caveman": "Cv",
    "cedar-lsp": "Ce",
    "charmed": "Ch",
    "cisco-networking": "Ci",
    "database": "DB",
    "delegation": "De",
    "dilbert": "Di",
    "dogwood": "Dw",
    "dropbox": "Db",
    "economist-style": "Ec",
    "fedora-linux": "Lx",
    "ffmpeg": "FF",
    "gauntlet-loop": "GL",
    "golang": "Go",
    "herdr": "Hd",
    "home-assistant": "HA",
    "humanizer": "Hu",
    "i-have-adhd": "AD",
    "intent": "In",
    "karpathy": "Ka",
    "knap-lsp": "Kn",
    "linux-kernel": "LK",
    "macos": "Ma",
    "markdown": "M\u2193",
    "mcp-dev": "MCP",
    "obsidian": "Ob",
    "openspec": "Op",
    "oxlint": "Ox",
    "ponytail": "Po",
    "productivity": "Pr",
    "python": "Py",
    "reverse-engineer": "RE",
    "ruff-lsp": "Rf",
    "rumdl-lsp": "Md",
    "rust": "Rs",
    "ryl-lsp": "Ym",
    "simple-english": "SE",
    "strands": "St",
    "template": "Tp",
    "toyota": "Ty",
    "typescript7-lsp": "TS",
    "unifi": "Un",
    "userscript": "Us",
    "vale-lsp": "Va",
    "webdev": "</>",
    "weyland-yutani": "WY",
    "windows": "Wi",
    "writing": "Wr",
}

# Colors per plugin; a plugin not listed gets one picked from a hash of its name.
COLORS = {
    "ai-driven-development": "purple",
    "amazon": "orange",
    "analogue": "violet",
    "app-dev": "indigo",
    "asd-ste100": "sky",
    "autohotkey": "green",
    "autohotkey-lsp": "green",
    "aws": "amber",
    "bash": "slate",
    "bash-lsp": "slate",
    "bevy": "green",
    "borris-cherny-archetype": "indigo",
    "bridge-crew": "blue",
    "builder": "teal",
    "caddy": "teal",
    "caveman": "stone",
    "cedar-lsp": "green",
    "charmed": "pink",
    "cisco-networking": "sky",
    "database": "cyan",
    "delegation": "purple",
    "dilbert": "rose",
    "dogwood": "pink",
    "dropbox": "blue",
    "economist-style": "red",
    "fedora-linux": "stone",
    "ffmpeg": "green",
    "gauntlet-loop": "orange",
    "golang": "cyan",
    "herdr": "teal",
    "home-assistant": "sky",
    "humanizer": "rose",
    "i-have-adhd": "violet",
    "intent": "violet",
    "karpathy": "cyan",
    "knap-lsp": "amber",
    "linux-kernel": "slate",
    "macos": "indigo",
    "markdown": "slate",
    "mcp-dev": "red",
    "obsidian": "violet",
    "openspec": "orange",
    "oxlint": "cyan",
    "ponytail": "purple",
    "productivity": "green",
    "python": "blue",
    "reverse-engineer": "red",
    "ruff-lsp": "red",
    "rumdl-lsp": "slate",
    "rust": "orange",
    "ryl-lsp": "rose",
    "simple-english": "green",
    "strands": "teal",
    "template": "stone",
    "toyota": "red",
    "typescript7-lsp": "blue",
    "unifi": "sky",
    "userscript": "amber",
    "vale-lsp": "purple",
    "webdev": "indigo",
    "weyland-yutani": "amber",
    "windows": "blue",
    "writing": "pink",
}


def color_for(name: str) -> str:
    """Return the plugin's background color as a hex string."""
    key = COLORS.get(name)
    if key is None:
        keys = list(PALETTE)
        key = keys[int(hashlib.sha256(name.encode()).hexdigest(), 16) % len(keys)]
    return PALETTE[key]


def monogram_for(name: str) -> str:
    """Return the plugin's monogram: an override, or initials from its name."""
    if name in MONOGRAMS:
        return MONOGRAMS[name]
    parts = name.split("-")
    return (parts[0][0] + parts[1][0]).upper() if len(parts) > 1 else name[:2].title()


def glyph(font: ImageFont.FreeTypeFont, char: str) -> bytes:
    """Render one character and return the raw pixels, for comparing glyphs."""
    img = Image.new("L", (140, 140))
    ImageDraw.Draw(img).text((20, 0), char, font=font, fill=255)
    return img.tobytes()


def font_path(text: str) -> str:
    """Return the first font with a real glyph (not the missing-glyph box) for every character."""
    for path in FONTS:
        font = ImageFont.truetype(path, 100)
        missing = glyph(font, "\U0010fffd")
        if all(glyph(font, char) != missing for char in text if not char.isspace()):
            return path
    return FONTS[-1]


def fit_font(
    draw: ImageDraw.ImageDraw, text: str, *, path: str, box: tuple[float, float]
) -> tuple[ImageFont.FreeTypeFont, tuple[float, float, float, float]]:
    """Return the largest font at which text fits in box (width, height), and its bbox."""
    for size in range(400, 10, -4):
        font = ImageFont.truetype(path, size)
        bbox = draw.textbbox((0, 0), text, font=font)
        if bbox[2] - bbox[0] <= box[0] and bbox[3] - bbox[1] <= box[1]:
            return font, bbox
    font = ImageFont.truetype(path, 10)
    return font, draw.textbbox((0, 0), text, font=font)


def text_box(text: str, side: int) -> tuple[float, float]:
    """Return the (width, height) the monogram may fill; longer monograms get more width."""
    width = 0.66 if len(text) > SHORT_MONOGRAM else 0.58
    return side * width, side * 0.44


def render(name: str) -> Image.Image:
    """Draw the icon for one plugin."""
    side = SIZE * SCALE
    img = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    pad = round(side * 0.06)
    draw.rounded_rectangle(
        (pad, pad, side - pad, side - pad), radius=round(side * 0.2), fill=color_for(name)
    )

    text = monogram_for(name)
    font, (left, top, right, _) = fit_font(
        draw, text, path=font_path(text), box=text_box(text, side)
    )
    # Center between the top of the ink and the baseline, so descenders (p, y) hang below.
    baseline = draw.textbbox((0, 0), "H", font=font)[3]
    origin = ((side - (right - left)) / 2 - left, (side - (baseline - top)) / 2 - top)
    draw.text(origin, text, font=font, fill="#FFFFFF")
    return img.resize((SIZE, SIZE), Image.Resampling.LANCZOS)


def main(argv: list[str]) -> int:
    """Write icons for the named plugins, or for all of them."""
    names = argv or sorted(p.name for p in PLUGINS.iterdir() if p.is_dir())
    for name in names:
        out = PLUGINS / name / "assets" / "icon.png"
        out.parent.mkdir(parents=True, exist_ok=True)
        render(name).save(out, optimize=True)
        print(f"{out.relative_to(ROOT)}  {monogram_for(name)}  {color_for(name)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
