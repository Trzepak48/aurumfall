"""Nowy render Saturna — pierścienie w prawdziwej geometrii.

Wywoływane przez tools/make_assets.py jako build-time generator.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter


def _lerp_profile(profile: np.ndarray, u: np.ndarray) -> np.ndarray:
    idx = np.clip(u, 0.0, 1.0) * (len(profile) - 1)
    lo = np.floor(idx).astype(np.int32)
    hi = np.minimum(lo + 1, len(profile) - 1)
    frac = idx - lo
    return profile[lo] * (1.0 - frac) + profile[hi] * frac


def ring_layer(strip_path: Path, outer: float, inner: float, planet_radius: float,
               tilt: float, roll: float) -> Image.Image:
    """Płaski pierścień -> spłaszczony elipsą -> obrócony; z cieniem planety."""
    side = int(math.ceil(outer * 2)) + 8
    strip = np.asarray(Image.open(strip_path).convert("RGBA"), dtype=np.float32) / 255.0
    prof_a = strip[..., 3].mean(axis=0)
    prof_c = strip[..., :3].mean(axis=0)
    if prof_c.max() < 0.05:
        prof_c = np.full_like(prof_c, 0.86)
    # kontrast: przerwy między pierścieniami muszą być widoczne, ale nie czarne
    prof_a = np.clip((prof_a - 0.04) * 1.55, 0.0, 1.0)
    prof_c = np.clip((prof_c - prof_c.min()) / max(1e-3, prof_c.max() - prof_c.min()), 0, 1)
    prof_c = 0.52 + prof_c * 0.48

    yy, xx = np.mgrid[0:side, 0:side].astype(np.float32)
    centre = side / 2.0
    dx = (xx - centre) / outer
    dy = (yy - centre) / outer
    rr = np.hypot(dx, dy)
    u = (rr * outer - inner) / max(1e-3, outer - inner)
    alpha = _lerp_profile(prof_a, u)
    tint = _lerp_profile(prof_c, u)
    inside = (rr <= 1.0) & (u > 0.0)
    alpha = np.where(inside, alpha, 0.0)
    # brzeg zewnętrzny miękko wygasa, żeby nie było widocznego "kołnierza"
    alpha *= np.clip((1.0 - rr) / 0.02, 0.0, 1.0)
    alpha *= np.clip(u / 0.02, 0.0, 1.0)

    # światło z lewej-góry: strona odwrócona od słońca ciemniejsza
    shade = 0.62 + 0.62 * np.clip(-dx * 0.75 + 0.45, 0.0, 1.0)

    # cień planety na pierścieniu: pas rozciągnięty w stronę odwrotną do słońca
    r_pl = max(0.05, planet_radius / outer)
    across = np.clip((r_pl * 1.02 - np.abs(dy)) / 0.06, 0.0, 1.0)
    along = np.clip((dx - r_pl * 0.55) / 0.10, 0.0, 1.0)
    shade *= 1.0 - 0.80 * (across * along)

    colour = np.array([1.0, 0.93, 0.80], dtype=np.float32)[None, None, :]
    rgb = np.clip(tint[..., None] * colour * shade[..., None] * 255.0, 0, 255)
    flat = np.dstack([rgb, np.clip(alpha * 252.0, 0, 255)]).astype(np.uint8)
    image = Image.fromarray(flat, "RGBA")

    squash = max(0.06, math.sin(math.radians(abs(tilt))))
    squashed = image.resize((side, max(6, int(round(side * squash)))), Image.LANCZOS)
    return squashed.rotate(roll, resample=Image.BICUBIC, expand=True)


def saturn(size: int = 1000) -> Image.Image:
    """Saturn: kula z pasami, otwarte pierścienie, cień planety i cień na kuli."""
    from .real import SRC, render_planet, load_map  # noqa: WPS433 - cykl build-time

    planet_d = int(size * 0.46)
    albedo = load_map("saturn.jpg", 2048, 1024)
    planet = render_planet(
        albedo, planet_d, bump=0.0,
        light=(-0.68, -0.28, 0.55), ambient=0.03, terminator=0.14,
        rim=0.30, rim_colour=(1.0, 0.94, 0.80), rim_power=2.6,
        atmo=0.22, atmo_colour=(1.0, 0.92, 0.74), atmo_spread=0.035,
        ss=2,
    )

    tilt = -22.0
    rings = ring_layer(SRC / "saturn_ring.png", outer=planet_d * 1.16,
                       inner=planet_d * 0.31, planet_radius=planet_d * 0.5,
                       tilt=tilt, roll=-7.0)

    big = max(rings.width, int(planet_d * 1.35))
    big += big % 2
    canvas = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    offset = ((big - rings.width) // 2, (big - rings.height) // 2)

    # cień pierścieni na kuli: miękki pas w płaszczyźnie obręczy
    shadow = Image.new("RGBA", (planet_d, planet_d), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    slope = math.tan(math.radians(tilt)) * 0.5
    centre_y = planet_d * 0.50
    for step in range(-46, 47):
        offset_y = step * planet_d * 0.0024
        alpha = int(105 * math.exp(-(step / 26.0) ** 2))
        if alpha <= 2:
            continue
        y = centre_y + offset_y
        sd.line([(-10, y - planet_d * slope), (planet_d + 10, y + planet_d * slope)],
                fill=(0, 0, 0, alpha), width=max(1, int(planet_d * 0.005)))
    shadow = shadow.filter(ImageFilter.GaussianBlur(planet_d * 0.035))
    shadow.putalpha(ImageChops.multiply(shadow.getchannel("A"), planet.getchannel("A")))
    planet = planet.copy()
    planet.alpha_composite(shadow)

    # maska kuli na płótnie: górna połowa chowa pierścień za planetą
    planet_mask = Image.new("L", (big, big), 0)
    px0 = (big - planet_d) / 2.0
    ImageDraw.Draw(planet_mask).ellipse(
        [px0, px0, px0 + planet_d, px0 + planet_d], fill=255
    )
    upper = Image.new("L", (big, big), 0)
    ImageDraw.Draw(upper).rectangle([0, 0, big, int(px0 + planet_d * 0.5)], fill=255)
    lower = ImageChops.invert(upper)

    ring_alpha = rings.getchannel("A")
    behind = rings.copy()
    behind.putalpha(ImageChops.multiply(
        ring_alpha, ImageChops.invert(ImageChops.multiply(planet_mask, upper))
    ))
    canvas.alpha_composite(behind, offset)

    planet_layer = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    planet_layer.alpha_composite(planet, (int(px0), int(px0)))
    canvas.alpha_composite(planet_layer)

    front = rings.copy()
    front.putalpha(ImageChops.multiply(ring_alpha,
                                       ImageChops.multiply(planet_mask, lower)))
    canvas.alpha_composite(front, offset)

    return canvas.resize((size, size), Image.LANCZOS)
