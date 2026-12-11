"""Zamienia zdjęcie Cassini w asset gry: wycina tło, kadruje, skaluje."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageChops

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "_mockups" / "source" / "saturn_photo.jpg"
OUT = ROOT / "_mockups" / "shots"


def cut_out(path: Path, width: int = 3000) -> Image.Image:
    image = Image.open(path).convert("RGB")
    scale = width / image.width
    image = image.resize((width, max(1, round(image.height * scale))), Image.LANCZOS)

    lum = image.convert("L")
    solid = lum.point(lambda v: 255 if v > 6 else 0)   # wszystko jaśniejsze od tła
    alpha = solid.filter(ImageFilter.GaussianBlur(1.0))
    alpha = alpha.point(lambda v: 0 if v < 24 else 255)

    rgba = image.convert("RGBA")
    rgba.putalpha(alpha)
    box = alpha.getbbox()
    if box is None:
        return rgba
    margin = 8
    box = (max(0, box[0] - margin), max(0, box[1] - margin),
           min(rgba.width, box[2] + margin), min(rgba.height, box[3] + margin))
    return rgba.crop(box)


def fit_square(image: Image.Image, size: int, margin: float = 0.04) -> Image.Image:
    inner = int(size * (1.0 - margin * 2))
    ratio = min(inner / image.width, inner / image.height)
    scaled = image.resize((max(1, int(image.width * ratio)),
                           max(1, int(image.height * ratio))), Image.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.alpha_composite(scaled, ((size - scaled.width) // 2,
                                    (size - scaled.height) // 2))
    return canvas


if __name__ == "__main__":
    art = cut_out(SRC)
    print("po wycięciu:", art.size)
    preview = fit_square(art, 1024)
    scene = Image.new("RGB", (1024, 1024), (9, 12, 20))
    scene.paste(preview, (0, 0), preview)
    scene.resize((760, 760), Image.LANCZOS).save(OUT / "_view" / "sat_photo_cut.jpg", quality=92)
    # podgląd alfy, żeby ocenić wycięcie
    alpha = preview.getchannel("A").point(lambda v: 255 if v > 100 else 0)
    alpha.resize((760, 760), Image.NEAREST).save(OUT / "_view" / "sat_photo_alpha.png")
    print("ok")
