"""Sceny dla nowych obiektów: tło świata, baner, cinematic zakupu i podróż.

Każdy element korzysta z tego samego renderera (`_v2_art.hero_v2`), więc baner,
cinematic i podróż pokazują dokładnie ten sam model co ekran świata.
"""

from __future__ import annotations

import math
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageChops, ImageFont

from _v2_art import (CACHE, FONTS, HEROES, ORDER, SHOTS, WORLD_INFO, fbm,
                     hero_v2)

ACCENT = {
    "earth": (78, 138, 232),
    "moon": (176, 182, 196),
    "mars": (206, 96, 54),
    "saturn": (224, 196, 132),
    "galaxy": (156, 138, 246),
    "quasar": (108, 176, 255),
    "void": (78, 168, 140),
    "singularity": (240, 152, 62),
    "dream": (232, 168, 236),
    "aurum": (236, 186, 96),
}


def _font(name: str, size: int):
    return ImageFont.truetype(str(FONTS / name), size)


def _tracked(draw: ImageDraw.ImageDraw, xy, text: str, font, fill, tracking: float):
    x, y = xy
    for char in text:
        draw.text((x, y), char, font=font, fill=fill)
        x += font.getlength(char) + tracking


def stars(size: tuple[int, int], count: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    w, h = size
    field = np.zeros((h, w), dtype=np.float32)
    xs = rng.integers(0, w, count)
    ys = rng.integers(0, h, count)
    values = rng.random(count) ** 1.8
    field[ys, xs] = values
    img = Image.fromarray((np.clip(field, 0, 1) * 255).astype(np.uint8), "L")
    glow = img.filter(ImageFilter.GaussianBlur(max(0.6, min(1.4, w / 900))))
    return np.asarray(img, dtype=np.float32) / 255.0, np.asarray(glow, dtype=np.float32) / 255.0


def background(world: str, size: tuple[int, int]) -> Image.Image:
    w, h = size
    accent = np.array(ACCENT[world], dtype=np.float32) / 255.0
    yy = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    grad = (0.03 + 0.30 * (1.0 - yy)[:, :, None] ** 2.2) * accent
    base = np.zeros((h, w, 3), dtype=np.float32) + grad
    base += np.array([0.010, 0.012, 0.018], dtype=np.float32)

    neb = fbm(h, w, hash(world) % 9999, octaves=5, base=3)
    neb = np.clip(neb - 0.55, 0, 1) * 2.2
    base += neb[..., None] * accent * 0.16

    # mniej i mniejsze gwiazdy: przy małym banerze gęste pole czytało się
    # jak szum/ziarno nałożone na planetę
    count = 320 if w >= 600 else 150
    sharp, glow = stars(size, count, hash(world) % 7000 + 5)
    base += (sharp * 0.85)[..., None] + (glow * 0.45)[..., None] * np.array([0.75, 0.82, 1.0])

    dist = np.sqrt(((np.arange(w)[None, :] / w - 0.5) * 2) ** 2 +
                   ((np.arange(h)[:, None] / h - 0.5) * 2) ** 2)
    vignette = np.clip(1.25 - dist * 0.85, 0, 1)
    base *= vignette[..., None]
    return Image.fromarray((np.clip(base, 0, 1) * 255).astype(np.uint8), "RGB")


def _panel(draw, box, radius, fill=None, outline=None, width=1):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def banner(world: str, size: tuple[int, int] = (320, 400),
           unlocked: bool = True, hover: bool = False) -> Image.Image:
    w, h = size
    accent = ACCENT[world]
    img = Image.new("RGB", size, (10, 11, 15))
    scene = background(world, size).convert("RGBA")
    scene.putalpha(150 if locked_fade(unlocked, hover) else 255)
    img.paste(scene.convert("RGB"), (0, 0))

    art = hero_v2(world, int(h * (0.66 if hover else 0.62)))
    art_x = (w - art.width) // 2
    art_y = int(h * 0.05 - art.height * (0.02 if hover else 0.0))
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    glow = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse(
        [art_x + art.width * 0.1, art_y + art.height * 0.12,
         art_x + art.width * 0.9, art_y + art.height * 0.92],
        fill=accent + (60 if unlocked else 26,),
    )
    layer.alpha_composite(glow.filter(ImageFilter.GaussianBlur(h * 0.06)))
    layer.alpha_composite(art, (art_x, art_y))
    img = Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")

    overlay = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    _panel(draw, [3, 3, w - 4, h - 4], 22, fill=None,
           outline=(accent + (200,)) if unlocked else (86, 92, 104, 150), width=2 if unlocked else 1)

    name, desc, mult = WORLD_INFO[world]
    draw.text((22, h - 92), name, font=_font("Inter-SemiBold.ttf", 26),
              fill=(250, 248, 242) if unlocked else (168, 176, 188))
    draw.text((22, h - 60), desc, font=_font("Inter-Regular.ttf", 13), fill=(154, 166, 184))

    chip_fill = (accent[0], accent[1], accent[2], 235) if unlocked else (40, 44, 52, 235)
    label = f"×{mult.split('×')[-1]}" if mult.startswith("×") else mult
    font = _font("IBMPlexMono-SemiBold.ttf", 15)
    tw = font.getlength(label)
    draw.rounded_rectangle([22, h - 40, 22 + tw + 26, h - 12], radius=14, fill=chip_fill)
    draw.text((22 + (tw + 26) / 2, h - 26), label, font=font,
              fill=(24, 20, 12) if unlocked else (150, 158, 172), anchor="mm")

    status = "ODBLOKOWANY" if unlocked else "ZABLOKOWANY"
    draw.text((w - 22, h - 26), status, font=_font("IBMPlexMono-SemiBold.ttf", 11),
              fill=(210, 190, 140) if unlocked else (120, 128, 142), anchor="rm")
    return Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")


def locked_fade(unlocked: bool, hover: bool) -> bool:
    return not unlocked and not hover


def reveal(world: str, size: tuple[int, int] = (1280, 720)) -> Image.Image:
    w, h = size
    accent = ACCENT[world]
    scene = background(world, size).convert("RGBA")
    scene = Image.eval(scene.convert("RGB"), lambda v: int(v * 0.55)).convert("RGBA")

    flare = Image.new("RGB", size, (0, 0, 0))
    ImageDraw.Draw(flare).ellipse([w * 0.30, -h * 0.2, w * 1.15, h * 1.2],
                                  fill=tuple(int(c * 0.35) for c in accent))
    scene = Image.alpha_composite(
        scene, flare.filter(ImageFilter.GaussianBlur(h * 0.18)).convert("RGBA")
    )

    art = hero_v2(world, int(h * 0.80))
    art_x = int(w * 0.52)
    art_y = int(h * 0.50 - art.height * 0.50)
    shadow = Image.new("RGBA", art.size, (0, 0, 0, 0))
    shadow.putalpha(art.getchannel("A").point(lambda v: int(v * 0.55)))
    scene.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(26)), (art_x + 16, art_y + 24))
    scene.alpha_composite(art, (art_x, art_y))

    draw = ImageDraw.Draw(scene)
    cx = art_x + art.width * 0.5
    cy = art_y + art.height * 0.5
    wave = Image.new("RGBA", size, (0, 0, 0, 0))
    wd = ImageDraw.Draw(wave)
    tint = tuple(int(c * 0.35 + 220 * 0.65) for c in accent)
    for step, alpha in enumerate((70, 44, 26, 14)):
        r = art.width * (0.56 + step * 0.08)
        wd.ellipse([cx - r, cy - r * 0.5, cx + r, cy + r * 0.5],
                   outline=tint + (alpha,), width=2)
    scene = Image.alpha_composite(scene, wave.filter(ImageFilter.GaussianBlur(2.0)))

    draw = ImageDraw.Draw(scene)
    rng = random.Random(hash(world) % 9000)
    for _ in range(150):
        angle = rng.uniform(0, 2 * math.pi)
        radius = art.width * rng.uniform(0.56, 0.95)
        x = cx + math.cos(angle) * radius
        y = cy + math.sin(angle) * radius * 0.55
        r = rng.uniform(0.7, 2.2)
        draw.ellipse([x - r, y - r, x + r, y + r],
                     fill=tint + (rng.randint(50, 190),))

    name, desc, mult = WORLD_INFO[world]
    _tracked(draw, (w * 0.058, h * 0.24), "O D K R Y C I E",
             _font("IBMPlexMono-SemiBold.ttf", 15), (230, 196, 120), 3.2)
    _tracked(draw, (w * 0.052, h * 0.30), name.upper(),
             _font("InterDisplay-Bold.ttf", 74), (250, 246, 236), 2.0)
    draw.text((w * 0.058, h * 0.545), "NOWY ŚWIAT ODBLOKOWANY",
              font=_font("IBMPlexMono-SemiBold.ttf", 15), fill=accent)
    draw.text((w * 0.058, h * 0.60), desc, font=_font("Inter-Regular.ttf", 18),
              fill=(176, 190, 208))
    chip = f"dochód {mult}"
    font = _font("Inter-SemiBold.ttf", 15)
    tw = font.getlength(chip)
    draw.rounded_rectangle([w * 0.058, h * 0.70, w * 0.058 + tw + 34, h * 0.70 + 34],
                           radius=17, fill=(252, 230, 168))
    draw.text((w * 0.058 + (tw + 34) / 2, h * 0.70 + 17), chip, font=font,
              fill=(38, 26, 4), anchor="mm")
    draw.text((w - 30, h - 22), "Pomiń  ·  Esc",
              font=_font("Inter-Medium.ttf", 13), fill=(150, 164, 184), anchor="rs")

    bar = int(h * 0.055)
    draw.rectangle([0, 0, w, bar], fill=(0, 0, 0))
    draw.rectangle([0, h - bar, w, h], fill=(0, 0, 0))
    return scene.convert("RGB")


def warp(source: str, target: str, size: tuple[int, int] = (1280, 720)) -> Image.Image:
    w, h = size
    src, dst = ACCENT[source], ACCENT[target]
    cx, cy = w * 0.5, h * 0.47
    base = np.zeros((h, w, 3), dtype=np.float32)
    for value in range(14):
        t = value / 13
        r = w * (0.03 + 0.66 * t ** 2.1)
        mix = tuple(int(src[i] * (1 - t) + dst[i] * t) for i in range(3))
        layer = Image.new("RGB", size, (0, 0, 0))
        ImageDraw.Draw(layer).ellipse([cx - r, cy - r * 0.58, cx + r, cy + r * 0.58],
                                      outline=tuple(int(c * (0.06 + 0.30 * (1 - t))) for c in mix),
                                      width=2)
        base += np.asarray(layer.filter(ImageFilter.GaussianBlur(1.4)), dtype=np.float32) / 255.0
    scene = Image.fromarray((np.clip(base, 0, 1) * 255).astype(np.uint8), "RGB").convert("RGBA")

    rng = random.Random(hash((source, target)) % 90000)
    for count, reach, blur, gain in ((180, 0.22, 2.4, 0.5), (150, 0.44, 1.2, 0.7),
                                     (80, 0.65, 0.6, 1.0)):
        streaks = Image.new("RGB", size, (0, 0, 0))
        sd = ImageDraw.Draw(streaks)
        for _ in range(count):
            angle = rng.uniform(0, 2 * math.pi)
            inner = rng.uniform(w * 0.08, w * 0.30)
            length = rng.uniform(w * 0.03, w * reach)
            x0, y0 = cx + math.cos(angle) * inner, cy + math.sin(angle) * inner * 0.58
            x1 = cx + math.cos(angle) * (inner + length)
            y1 = cy + math.sin(angle) * (inner + length) * 0.58
            fade = rng.uniform(0.15, 1.0) * gain
            colour = tuple(int(c * fade) for c in (dst if rng.random() > 0.3 else src))
            sd.line([x0, y0, x1, y1], fill=colour, width=1)
        scene = Image.alpha_composite(
            scene, streaks.filter(ImageFilter.GaussianBlur(blur)).convert("RGBA")
        )

    art = hero_v2(target, int(h * 0.52))
    halo = Image.new("RGB", size, (0, 0, 0))
    hr = art.width * 0.62
    ImageDraw.Draw(halo).ellipse([cx - hr, cy - hr, cx + hr, cy + hr],
                                  fill=tuple(int(c * 0.32) for c in dst))
    halo = halo.filter(ImageFilter.GaussianBlur(h * 0.10))
    halo.putalpha(halo.convert("L"))
    scene = Image.alpha_composite(scene, halo)
    scene.alpha_composite(art, (int(cx - art.width / 2), int(cy - art.height / 2)))
    draw = ImageDraw.Draw(scene)
    draw.text((w - 30, h - 22), "Pomiń  ·  Esc",
              font=_font("Inter-Medium.ttf", 13), fill=(150, 164, 184), anchor="rs")
    bar = int(h * 0.055)
    draw.rectangle([0, 0, w, bar], fill=(0, 0, 0))
    draw.rectangle([0, h - bar, w, h], fill=(0, 0, 0))
    return scene.convert("RGB")


def banner_sheet(path: Path, worlds: list[str], card: tuple[int, int] = (300, 380)) -> None:
    cols = 3
    pad = 16
    rows = math.ceil(len(worlds) / cols)
    w = cols * (card[0] + pad) + pad
    h = rows * (card[1] + pad) + pad
    sheet = Image.new("RGB", (w, h), (8, 9, 13))
    for index, world in enumerate(worlds):
        col, row = index % cols, index // cols
        x = pad + col * (card[0] + pad)
        y = pad + row * (card[1] + pad)
        sheet.paste(banner(world, card, unlocked=index % 4 != 2, hover=index == 1), (x, y))
    sheet.save(path)
    print("->", path.name, sheet.size)


if __name__ == "__main__":
    import sys

    SHOTS.mkdir(parents=True, exist_ok=True)
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    if cmd in ("banners", "all"):
        banner_sheet(SHOTS / "v2_banners.png", ["earth", "mars", "saturn",
                                                "galaxy", "dream", "aurum"])
    if cmd in ("cinematic", "all"):
        reveal("earth").save(SHOTS / "v2_reveal_earth.png")
        reveal("saturn").save(SHOTS / "v2_reveal_saturn.png")
        print("-> reveal earth/saturn")
    if cmd in ("warp", "all"):
        warp("moon", "saturn").save(SHOTS / "v2_warp.png")
        print("-> warp")
