"""Arkusz mockupów nowego systemu planet (podgląd przed implementacją).

    python -u _mockups/_planet_mock.py            # wszystko
    python -u _mockups/_planet_mock.py planets    # tylko arkusz planet

Wyniki: _mockups/shots/mock_*.png
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "_mockups"))

import _space_scenes as S  # noqa: E402
from _space_art import FONTS  # noqa: E402

SHOTS = ROOT / "_mockups" / "shots"
SHOTS.mkdir(parents=True, exist_ok=True)
BG = (7, 10, 17)


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / name), size)


def sheet_planets(cell: int = 520) -> None:
    cols, rows = 5, 2
    pad = 22
    label_h = 72
    width = cols * (cell + pad) + pad
    height = rows * (cell + label_h + pad) + pad
    sheet = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(sheet)
    name_font = font("InterDisplay-Bold.ttf", 28)
    meta_font = font("Inter-Regular.ttf", 15)
    num_font = font("IBMPlexMono-SemiBold.ttf", 12)
    for index, world in enumerate(S.WORLD_ORDER):
        col, row = index % cols, index // cols
        x = pad + col * (cell + pad)
        y = pad + row * (cell + label_h + pad)
        started = time.perf_counter()
        art = S.hero(world, cell)
        took = time.perf_counter() - started
        print(f"  {world:12s} {took:5.2f} s")
        glow = S.PALETTE[world]["glow"]
        halo = Image.new("RGB", (cell, cell), (0, 0, 0))
        ImageDraw.Draw(halo).ellipse(
            [cell * 0.18, cell * 0.18, cell * 0.82, cell * 0.82],
            fill=tuple(int(c * 0.10) for c in glow),
        )
        sheet.paste(halo.filter(ImageFilter.GaussianBlur(cell * 0.10)), (x, y))
        sheet.paste(art, (x, y), art)
        draw.text((x + 4, y + cell + 8), f"{index + 1:02d}", font=num_font,
                  fill=(150, 170, 196))
        draw.text((x + 34, y + cell + 2), S.WORLD_INFO[world]["pl"], font=name_font,
                  fill=(242, 236, 224))
        draw.text((x + 34, y + cell + 38), S.WORLD_INFO[world]["desc"], font=meta_font,
                  fill=(140, 158, 182))
    sheet = sheet.resize((1600, int(1600 * height / width)), Image.LANCZOS)
    sheet.save(SHOTS / "mock_planets.png")
    print("-> mock_planets.png", sheet.size)


def sheet_backgrounds() -> None:
    cols, rows = 5, 2
    thumb = (420, 236)
    pad = 18
    label_h = 46
    width = cols * (thumb[0] + pad) + pad
    height = rows * (thumb[1] + label_h + pad) + pad
    sheet = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(sheet)
    name_font = font("Inter-SemiBold.ttf", 19)
    meta_font = font("Inter-Regular.ttf", 12)
    for index, world in enumerate(S.WORLD_ORDER):
        col, row = index % cols, index // cols
        x = pad + col * (thumb[0] + pad)
        y = pad + row * (thumb[1] + label_h + pad)
        started = time.perf_counter()
        bg = S.background(world, (840, 472)).resize(thumb, Image.LANCZOS)
        print(f"  tło {world:12s} {time.perf_counter() - started:5.2f} s")
        sheet.paste(bg, (x, y))
        draw.rectangle([x, y, x + thumb[0] - 1, y + thumb[1] - 1],
                       outline=(34, 48, 68), width=1)
        draw.text((x + 2, y + thumb[1] + 6), S.WORLD_INFO[world]["pl"], font=name_font,
                  fill=(238, 232, 220))
        draw.text((x + 2, y + thumb[1] + 26), S.WORLD_INFO[world]["drop"], font=meta_font,
                  fill=(132, 150, 174))
    sheet = sheet.resize((1600, int(1600 * height / width)), Image.LANCZOS)
    sheet.save(SHOTS / "mock_backgrounds.png")
    print("-> mock_backgrounds.png", sheet.size)


def sheet_banners() -> None:
    picks = ["earth", "saturn", "galaxy"]
    pad = 26
    width = 900 + pad * 2
    height = len(picks) * (250 + pad) + pad
    sheet = Image.new("RGB", (width, height), BG)
    for index, world in enumerate(picks):
        card = S.banner(world, 900, 250, hover=(index == 0))
        sheet.paste(card, (pad, pad + index * (250 + pad)), card)
    sheet.save(SHOTS / "mock_banners.png")
    print("-> mock_banners.png", sheet.size)


def sheet_cinematics() -> None:
    reveal = S.cinematic_reveal("saturn", (1280, 720))
    reveal.save(SHOTS / "mock_reveal_saturn.png")
    print("-> mock_reveal_saturn.png", reveal.size)

    void = S.cinematic_reveal("void", (1280, 720))
    void.save(SHOTS / "mock_reveal_void.png")
    print("-> mock_reveal_void.png", void.size)

    warp = S.cinematic_warp("earth", "galaxy", (1280, 720))
    warp.save(SHOTS / "mock_warp.png")
    print("-> mock_warp.png", warp.size)


def main() -> None:
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    if what in ("all", "planets"):
        print("planety:")
        sheet_planets()
    if what in ("all", "backgrounds"):
        print("tła:")
        sheet_backgrounds()
    if what in ("all", "banners"):
        print("banery:")
        sheet_banners()
    if what in ("all", "cinematic"):
        print("cinematic:")
        sheet_cinematics()


if __name__ == "__main__":
    main()
