"""Zestaw mockupów v3: arkusze, banery, cinematic i podróż na nowych planetach."""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import _v2_scene as S
from _v2_art import ORDER, SHOTS, WORLD_INFO, FONTS
import _v3_art as V3
import _v3_fantasy as F
import _v4_fantasy as F4

REAL = ("earth", "moon", "mars", "saturn")
_BUILDERS = {"earth": V3.earth, "moon": V3.moon, "mars": V3.mars, "saturn": V3.saturn,
             "galaxy": F.galaxy, "quasar": F4.quasar, "void": F4.void,
             "singularity": F4.singularity, "dream": F4.dream, "aurum": F4.aurum}


_ORIGINAL = S.hero_v2


def hero(world: str, size: int = 760) -> Image.Image:
    if world in _BUILDERS:
        return _BUILDERS[world](size)
    return _ORIGINAL(world, size)


S.hero_v2 = hero  # banery, cinematic i warp korzystają z tych samych modeli


def _font(name: str, size: int):
    return ImageFont.truetype(str(FONTS / name), size)


def sheet(path: Path, cell: int = 330, cols: int = 5) -> None:
    pad, label_h = 14, 64
    rows = math.ceil(len(ORDER) / cols)
    width = cols * (cell + pad) + pad
    height = rows * (cell + label_h + pad) + pad
    canvas = Image.new("RGB", (width, height), (7, 8, 12))
    draw = ImageDraw.Draw(canvas)
    for index, world in enumerate(ORDER):
        col, row = index % cols, index // cols
        x = pad + col * (cell + pad)
        y = pad + row * (cell + label_h + pad)
        art = hero(world, cell * 2)
        panel = Image.new("RGBA", (cell, cell), (4, 5, 8, 255))
        panel.alpha_composite(art.resize((cell, cell), Image.LANCZOS))
        canvas.paste(panel.convert("RGB"), (x, y))
        name, desc, mult = WORLD_INFO[world]
        draw.text((x, y + cell + 10), f"{index + 1:02d}  {name}",
                  font=_font("Inter-SemiBold.ttf", 20), fill=(242, 240, 234))
        draw.text((x, y + cell + 34), desc, font=_font("Inter-Regular.ttf", 13),
                  fill=(142, 154, 172))
        draw.text((x + cell - 4, y + cell + 10), mult,
                  font=_font("IBMPlexMono-SemiBold.ttf", 14),
                  fill=(212, 178, 98), anchor="ra")
    canvas.save(path)
    print("->", path.name, canvas.size)


def spin_strip(world: str, path: Path, frames: int = 4, size: int = 420) -> None:
    images = []
    for index in range(frames):
        spin = 0.30 + index * 0.055
        images.append(_BUILDERS[world](size, spin=spin) if world in ("earth", "moon", "mars")
                      else _BUILDERS[world](size))
    strip = Image.new("RGB", (frames * (size + 8) + 8, size + 8), (7, 8, 12))
    for index, art in enumerate(images):
        strip.paste(art, (8 + index * (size + 8), 4), art)
    strip.save(path)
    print("->", path.name, strip.size)


if __name__ == "__main__":
    SHOTS.mkdir(parents=True, exist_ok=True)
    sheet(SHOTS / "v3_planets.png")
    S.banner_sheet(SHOTS / "v3_banners.png",
                   ["earth", "moon", "mars", "saturn", "galaxy", "aurum"],
                   card=(300, 380))
    S.reveal("earth").save(SHOTS / "v3_reveal_earth.png")
    S.reveal("saturn").save(SHOTS / "v3_reveal_saturn.png")
    S.warp("moon", "saturn").save(SHOTS / "v3_warp.png")
    spin_strip("earth", SHOTS / "v3_earth_spin.png")
    for world in ("galaxy", "quasar", "void", "singularity", "dream"):
        art = hero(world, 900)
        scene = Image.new("RGB", (960, 960), (6, 7, 10))
        scene.paste(art, (30, 30), art)
        scene.save(SHOTS / f"v3_{world}.png")
    print("-> reveal/warp/spin/fantasy")
