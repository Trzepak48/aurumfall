"""Eksperymenty z renderem Saturna: kilka wariantów w jednym przebiegu."""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tools.spacegen.real import SRC, load_map, render_planet  # noqa: E402

OUT = ROOT / "_mockups" / "shots"


def profile_sample(profile: np.ndarray, u: np.ndarray) -> np.ndarray:
    idx = np.clip(u, 0.0, 1.0) * (len(profile) - 1)
    lo = np.floor(idx).astype(np.int32)
    hi = np.minimum(lo + 1, len(profile) - 1)
    frac = idx - lo
    return profile[lo] * (1.0 - frac) + profile[hi] * frac


def rings(outer: float, inner: float, planet_radius: float, tilt: float,
          roll: float, variant: str = "v8") -> Image.Image:
    side = int(math.ceil(outer * 2)) + 8
    strip = np.asarray(Image.open(SRC / "saturn_ring.png").convert("RGBA"),
                       dtype=np.float32) / 255.0
    prof_a = strip[..., 3].mean(axis=0)
    prof_rgb = strip[..., :3].mean(axis=0)
    lum = prof_rgb @ np.array([0.30, 0.59, 0.11], np.float32)
    # nasycenie: prawdziwe pierścienie są szaro-beżowe, bez piaskowego żółtego
    sat = 0.35
    grey = lum.mean()
    prof_rgb = (grey + (prof_rgb - grey) * sat) * 1.02

    yy, xx = np.mgrid[0:side, 0:side].astype(np.float32)
    c = side / 2.0
    dx = (xx - c) / outer
    dy = (yy - c) / outer
    rr = np.hypot(dx, dy)
    u = (rr * outer - inner) / max(1e-3, outer - inner)
    alpha = profile_sample(prof_a, u)
    tint = np.stack([profile_sample(prof_rgb[:, ch], u) for ch in range(3)], axis=-1)
    inside = (rr <= 1.0) & (u > 0.0)
    alpha = np.where(inside, alpha, 0.0)
    # kontrast gęstości: przerwy mają być ciemne, nie mleczne
    alpha = np.clip((alpha - 0.015) * 2.4, 0.0, 1.0)
    alpha *= np.clip((1.0 - rr) / 0.012, 0.0, 1.0)
    alpha *= np.clip(u / 0.012, 0.0, 1.0)

    # światło: słońce z lewej-góry; pierścień po cieniu planety ciemniejszy
    shade = 0.34 + 0.92 * np.clip(-dx * 0.85 + 0.5, 0.0, 1.0)
    # gęste partie (B) jaśniejsze od rzadkich (C, A): czytelne przerwy
    shade *= 0.55 + 0.75 * alpha
    ratio = max(0.05, planet_radius / outer)
    if variant in ("v8", "v9"):
        across = np.clip((ratio * 0.99 - np.abs(dy)) / 0.04, 0.0, 1.0)
        along = np.clip((dx - ratio * 0.5) / 0.10, 0.0, 1.0)
        far = np.clip(-dy / 0.08, 0.0, 1.0)
        mask = Image.fromarray(np.clip(across * along * far * 255, 0, 255).astype(np.uint8), "L")
        mask = mask.filter(ImageFilter.GaussianBlur(max(1.0, side * 0.007)))
        shade *= 1.0 - 0.72 * (np.asarray(mask, np.float32) / 255.0)
    if variant == "v9":
        # pierścienie "świecą" mocniej w gęstych partiach
        shade *= 0.72 + 0.55 * alpha

    rgb = np.clip(tint * shade[..., None] * 255.0 * 1.16, 0, 255)
    flat = np.dstack([rgb, np.clip(alpha * 255.0, 0, 255)]).astype(np.uint8)
    image = Image.fromarray(flat, "RGBA")

    # połowa "za planetą" i "przed planetą" musi się obracać razem z obręczą,
    # inaczej granica wypada poziomo, a nie wzdłuż wielkiej osi elipsy
    half = Image.new("L", (side, side), 0)
    ImageDraw.Draw(half).rectangle([0, 0, side, side // 2], fill=255)

    squash = max(0.06, math.sin(math.radians(abs(tilt))))
    target = (side, max(6, int(round(side * squash))))
    image = image.resize(target, Image.LANCZOS).rotate(
        roll, resample=Image.BICUBIC, expand=True)
    half = half.resize(target, Image.NEAREST).rotate(
        roll, resample=Image.NEAREST, expand=True)
    return image, half, ImageChops.invert(half)


def saturn(size: int = 1000, variant: str = "v8") -> Image.Image:
    planet_d = int(size * 0.50)
    albedo = load_map("saturn.jpg", 2048, 1024)
    # mocniejsze pasy: kontrast i ciepły odcień jak na zdjęciach Cassini
    albedo = np.clip((albedo - 0.5) * 1.30 + 0.46, 0, 1) ** 0.92
    albedo = np.clip(albedo * np.array([1.02, 0.97, 0.88], np.float32), 0, 1)
    planet = render_planet(
        albedo, planet_d, bump=0.0,
        light=(-0.70, -0.24, 0.52), ambient=0.04, terminator=0.20,
        rim=0.22, rim_colour=(1.0, 0.94, 0.80), rim_power=2.0,
        atmo=0.16, atmo_colour=(1.0, 0.90, 0.70), atmo_spread=0.045,
        ss=3,
    )

    tilt, roll = -24.0, -6.0
    ring_layer, ring_upper, ring_lower = rings(outer=planet_d * 1.13, inner=planet_d * 0.52,
                       planet_radius=planet_d * 0.5, tilt=tilt, roll=roll,
                       variant=variant)

    big = max(ring_layer.width, int(planet_d * 1.4))
    big += big % 2
    canvas = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    offset = ((big - ring_layer.width) // 2, (big - ring_layer.height) // 2)

    # cień pierścieni na kuli: łuk w płaszczyźnie obręczy, nie prosty pas
    shadow = Image.new("RGBA", (planet_d, planet_d), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    centre_y = planet_d * 0.5
    slope = math.tan(math.radians(tilt)) * 0.5
    bow = math.sin(math.radians(abs(tilt)))
    for step in range(-60, 61):
        offset_y = step * planet_d * 0.0018
        alpha = int(150 * math.exp(-(step / 30.0) ** 2))
        if alpha <= 2:
            continue
        y = centre_y + offset_y - planet_d * 0.10 * (offset_y / (planet_d * 0.11)) ** 2 * bow
        sd.line([(-10, y - planet_d * slope), (planet_d + 10, y + planet_d * slope)],
                fill=(0, 0, 0, alpha), width=max(1, int(planet_d * 0.006)))
    shadow = shadow.filter(ImageFilter.GaussianBlur(planet_d * 0.020))
    shadow.putalpha(ImageChops.multiply(shadow.getchannel("A"), planet.getchannel("A")))
    planet = planet.copy()
    planet.alpha_composite(shadow)

    edge = (big - planet_d) / 2.0
    ring_alpha = ring_layer.getchannel("A")
    behind = ring_layer.copy()
    behind.putalpha(ImageChops.multiply(ring_alpha, ring_upper))
    canvas.alpha_composite(behind, offset)

    planet_layer = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    planet_layer.alpha_composite(planet, (int(edge), int(edge)))
    canvas.alpha_composite(planet_layer)

    front = ring_layer.copy()
    front.putalpha(ImageChops.multiply(ring_alpha, ring_lower))
    canvas.alpha_composite(front, offset)
    return canvas.resize((size, size), Image.LANCZOS)


if __name__ == "__main__":
    sheets = []
    for variant in ("v8",):
        art = saturn(900, variant)
        scene = Image.new("RGB", (900, 900), (7, 8, 12))
        scene.paste(art, (0, 0), art)
        scene.save(OUT / f"sat_{variant}.png")
        sheets.append(scene.resize((600, 600), Image.LANCZOS))
    both = Image.new("RGB", (600 * len(sheets), 600), (7, 8, 12))
    for index, sheet in enumerate(sheets):
        both.paste(sheet, (600 * index, 0))
    both.save(OUT / "_view" / "sat_compare.jpg", quality=92)
    print("ok")
