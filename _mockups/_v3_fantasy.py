"""Obiekty fantastyczne v3 — liczone z pól gęstości, nie z gradientów.

Galaktyka: logarytmiczne ramiona + rozkład wykładniczy + pasy pyłu + obszary HII.
Kwazar: dysk akrecyjny, dżety z węzłami, płaty i rozbłysk jądra.
Osobliwość: soczewkowanie gwiazd tła + pierścień fotonowy + dysk.
"""

from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SHOTS = None  # ustawiane przez konsumenta


def _bloom(rgb: np.ndarray, power: float = 2.2, radius: float = 0.02) -> np.ndarray:
    lum = np.clip(rgb.max(-1) - 0.55, 0, None) ** power
    img = Image.fromarray((np.clip(lum, 0, 1) * 255).astype(np.uint8), "L")
    blurred = img.filter(ImageFilter.GaussianBlur(int(img.width * radius)))
    halo = np.asarray(blurred, dtype=np.float32) / 255.0
    return rgb + halo[..., None] * np.array([1.0, 0.86, 0.72], dtype=np.float32) * 1.4


def _finish(rgb: np.ndarray, size: int, alpha_gain: float = 2.6) -> Image.Image:
    rgb = _bloom(rgb)
    rgb = np.clip(rgb, 0, 1.4)
    rgb = rgb / (1.0 + np.maximum(0.0, rgb - 1.0) * 0.6)
    out = np.zeros((rgb.shape[0], rgb.shape[1], 4), dtype=np.float32)
    out[..., :3] = np.clip(rgb, 0, 1)
    out[..., 3] = np.clip(rgb.max(-1) * alpha_gain, 0, 1)
    img = Image.fromarray((out * 255).astype(np.uint8), "RGBA")
    return img.resize((size, size), Image.LANCZOS)


def galaxy(size: int = 900, seed: int = 7) -> Image.Image:
    n = size * 2
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    c = n / 2
    tilt = math.radians(-26)
    x = (xx - c) / c
    y = (yy - c) / c
    xr = x * math.cos(tilt) - y * math.sin(tilt)
    yr = (x * math.sin(tilt) + y * math.cos(tilt)) / 0.36   # dysk widziany pod kątem
    radius = np.sqrt(xr * xr + yr * yr)
    theta = np.arctan2(yr, xr)

    arms = 2
    winding = 2.55
    width = 0.62
    spiral = np.zeros_like(radius)
    for arm in range(arms):
        phase = theta - arm * math.pi / arms + winding * np.log(np.maximum(radius, 0.05))
        delta = np.mod(phase + math.pi, 2 * math.pi) - math.pi
        spiral += np.exp(-(delta ** 2) / (width ** 2)) * np.exp(-radius * 2.0)
    bulge = np.exp(-(radius ** 2) / 0.0085) * 3.4
    disc = np.exp(-radius * 2.6) * 0.42
    density = spiral * 1.35 + disc + bulge

    # pasy pyłu: przesunięte względem ramion, przyciemniają gwiazdy
    dust = np.zeros_like(radius)
    for arm in range(arms):
        phase = theta - arm * math.pi / arms + winding * np.log(np.maximum(radius, 0.05)) + 0.19
        delta = np.mod(phase + math.pi, 2 * math.pi) - math.pi
        dust += np.exp(-(delta ** 2) / (0.055)) * np.exp(-radius * 2.3)
    dust = np.clip(dust, 0, 1)

    rgb = np.zeros((n, n, 3), dtype=np.float32)
    rgb += (spiral * 1.5)[..., None] * np.array([0.55, 0.68, 1.0])
    rgb += disc[..., None] * np.array([0.40, 0.40, 0.62])
    rgb += bulge[..., None] * np.array([1.0, 0.86, 0.62]) * 1.25
    rgb *= (1.0 - dust[..., None] * 0.65)

    # gwiazdy: próbkowanie gęstości, jaśniejsze w ramionach
    weight = np.clip(density, 0, None).ravel()
    weight /= weight.sum()
    count = 120000
    picks = rng.choice(weight.size, size=count, p=weight)
    sx = (picks % n).astype(np.float32)
    sy = (picks // n).astype(np.float32)
    rr = radius.ravel()[picks]
    bright = rng.random(count) ** 3.0 * 0.45
    tint = np.stack([
        0.55 + 0.45 * np.clip(rr * 2.2, 0, 1),
        0.68 + 0.32 * np.clip(rr * 2.0, 0, 1),
        np.ones_like(rr),
    ], axis=-1)

    buf = np.zeros((n, n, 3), dtype=np.float32)
    ix = sx.astype(np.int32)
    iy = sy.astype(np.int32)
    warm = rng.random(count) > 0.86
    colours = np.where(warm[:, None], np.array([1.0, 0.86, 0.62]), tint)
    np.add.at(buf, (iy, ix), colours * bright[:, None])
    np.add.at(buf, (iy, np.clip(ix + 1, 0, n - 1)), colours * bright[:, None] * 0.5)
    np.add.at(buf, (np.clip(iy + 1, 0, n - 1), ix), colours * bright[:, None] * 0.5)
    # rozmycie splatów: bez tego gwiazdy były pojedynczymi pikselami-szumem
    buf_img = Image.fromarray((np.clip(buf, 0, 1) * 255).astype(np.uint8), "RGB")
    buf = np.asarray(buf_img.filter(ImageFilter.GaussianBlur(n * 0.0016)),
                     dtype=np.float32) / 255.0
    rgb += buf * 2.9

    # obszary HII: różowe węzły w ramionach
    for _ in range(120):
        anchor = rng.choice(weight.size, p=weight)
        cx, cy = anchor % n, anchor // n
        r = rng.uniform(1.5, 5.0)
        xx0, xx1 = max(0, cx - 8), min(n, cx + 8)
        yy0, yy1 = max(0, cy - 8), min(n, cy + 8)
        gy, gx = np.mgrid[yy0:yy1, xx0:xx1]
        blob = np.exp(-(((gx - cx) ** 2 + (gy - cy) ** 2) / (r * r)) * 1.4)
        rgb[yy0:yy1, xx0:xx1] += (blob * 0.35)[..., None] * np.array([1.0, 0.40, 0.62])

    # gwiazdy tła poza dyskiem
    bg = (rng.random((n, n)) > 0.99975).astype(np.float32)
    rgb += (bg * 0.55)[..., None]
    return _finish(rgb, size, alpha_gain=3.0)


def quasar(size: int = 900, seed: int = 11) -> Image.Image:
    n = size * 2
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    c = n / 2
    x = (xx - c) / c
    y = (yy - c) / c
    r = np.sqrt(x * x + y * y) + 1e-6

    rgb = np.zeros((n, n, 3), dtype=np.float32)
    tilt = math.radians(-8)
    xr = x * math.cos(tilt) - y * math.sin(tilt)
    yr = x * math.sin(tilt) + y * math.cos(tilt)
    bend = yr - 0.28 * xr * xr

    inner = np.exp(-((np.abs(bend) * 7.0) ** 2))
    disc = inner * np.exp(-(np.abs(xr) * 1.15) ** 2) * (1.0 - np.exp(-(np.abs(xr) * 12.0) ** 2))
    rgb += disc[..., None] * np.array([1.0, 0.66, 0.36]) * 0.95
    hot = np.exp(-((np.abs(bend) * 18.0) ** 2)) * np.exp(-(np.abs(xr) * 2.8) ** 2)
    rgb += hot[..., None] * np.array([1.0, 0.90, 0.74]) * 0.55

    core = np.exp(-(r ** 2) / 0.0012) * 1.9
    rgb += core[..., None] * np.array([1.0, 0.96, 0.88])
    spike = np.exp(-((np.abs(x) * 90) ** 2)) * np.exp(-r * 5.0)
    rgb += (spike * 0.55)[..., None] * np.array([1.0, 0.90, 0.74])

    for sign in (-1, 1):
        for step in range(48):
            t = step / 47
            jy = sign * (0.06 + t * 1.25)
            width = 0.020 - t * 0.011
            knot = 1.0 + 2.4 * math.exp(-((t - 0.28) / 0.045) ** 2) + \
                1.6 * math.exp(-((t - 0.60) / 0.04) ** 2)
            jet = np.exp(-((xr + 0.04 * t) ** 2) / (width ** 2) -
                         ((yr - jy) ** 2) / (width * 2.4) ** 2)
            rgb += (jet * 0.30 * knot)[..., None] * np.array([0.60, 0.82, 1.0])
        lobe = np.exp(-((xr) ** 2) / 0.070 - ((yr - sign * 1.28) ** 2) / 0.026)
        rgb += (lobe * 0.50)[..., None] * np.array([0.36, 0.60, 1.0])
        halo = np.exp(-((xr) ** 2) / 0.30 - ((yr - sign * 0.9) ** 2) / 0.20)
        rgb += (halo * 0.10)[..., None] * np.array([0.30, 0.48, 0.90])

    stars = (rng.random((n, n)) > 0.9995).astype(np.float32) * 0.6
    rgb += stars[..., None]
    # kwazar jest jasny, ale nie może wypalać się w biały krzyż
    rgb *= 0.55
    return _finish(rgb, size, alpha_gain=3.2)


def void(size: int = 900, seed: int = 17) -> Image.Image:
    n = size * 2
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    c = n / 2
    x = (xx - c) / c
    y = (yy - c) / c
    r = np.sqrt(x * x + y * y)

    from _v2_art import fbm
    fil = fbm(n, n, seed, octaves=6, base=6)
    fil = np.clip((fil - 0.55) * 2.6, 0, 1)
    rgb = (fil * 0.22)[..., None] * np.array([0.30, 0.80, 0.66])

    # obiekt widoczny tylko jako czarna sylwetka na tle słabych włókien:
    # pełna, jasna obwódka czytała się jak narysowany okrąg
    body = 1.0 - np.clip((r - 0.30) / 0.06, 0, 1)
    rgb *= (1.0 - body[..., None] * 0.97)
    rgb += (body * 0.030)[..., None] * np.array([0.16, 0.42, 0.36])
    rim = np.exp(-((r - 0.305) / 0.020) ** 2) * 0.30
    rgb += rim[..., None] * np.array([0.22, 0.72, 0.54])

    # rzadkie anomalie: krótkie, słabo widoczne smugi materii, nie obręcze
    theta = np.arctan2(y, x)
    for centre, spread in ((0.55, 0.30), (2.35, 0.22), (4.10, 0.26)):
        delta = np.abs(np.mod(theta - centre + math.pi, 2 * math.pi) - math.pi)
        wisp = np.exp(-(delta / spread) ** 2) * np.exp(-((r - 0.44) / 0.16) ** 2)
        rgb += (wisp * 0.22)[..., None] * np.array([0.30, 0.78, 0.66])

    stars = (rng.random((n, n)) > 0.9996).astype(np.float32)
    rgb += (stars * 0.9)[..., None]
    return _finish(rgb, size, alpha_gain=3.0)


def singularity(size: int = 900, seed: int = 23) -> Image.Image:
    n = size * 2
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    c = n / 2
    x = (xx - c) / c
    y = (yy - c) / c
    r = np.sqrt(x * x + y * y) + 1e-6
    theta = np.arctan2(y, x)

    # gwiazdy tła, potem mapa soczewkowania: promień ugięty ku horyzontowi
    stars = (rng.random((n, n)) > 0.9986).astype(np.float32)
    stars *= 0.5 + rng.random((n, n)) * 1.2
    rs = 0.30
    warped = r - (rs ** 2) / np.maximum(r, 0.06) * 1.15
    sxp = np.clip(c + np.cos(theta) * warped * c, 0, n - 1).astype(np.int32)
    syp = np.clip(c + np.sin(theta) * warped * c, 0, n - 1).astype(np.int32)
    lensed = stars[syp, sxp]
    streak = lensed * (1.0 + 9.0 * np.exp(-((r - rs) ** 2) / 0.0035))

    rgb = streak[..., None] * np.array([1.0, 0.94, 0.80]) * 4.0

    # dysk akrecyjny: jasny, cienki, z przesunięciem dopplerowskim
    tilt = math.radians(-18)
    xr = x * math.cos(tilt) - y * math.sin(tilt)
    yr = x * math.sin(tilt) + y * math.cos(tilt)
    disk = np.exp(-((np.abs(yr) * 26.0) ** 2)) * np.exp(-(np.abs(xr) * 1.4) ** 2) * \
        (1.0 - np.clip(rs / np.maximum(r, 1e-4), 0, 1))
    doppler = 0.65 + 0.65 * np.clip(-xr * 2.5, -1, 1)
    rgb += (disk * doppler)[..., None] * np.array([1.0, 0.78, 0.48]) * 6.0

    ring = np.exp(-((r - rs * 1.06) / 0.018) ** 2) * 4.0
    rgb += ring[..., None] * np.array([1.0, 0.86, 0.62])
    shadow = 1.0 - np.clip((rs - r) / 0.012, 0, 1)
    rgb *= (1.0 - shadow[..., None])
    return _finish(rgb, size, alpha_gain=3.4)


def dream(size: int = 900, seed: int = 29) -> Image.Image:
    """Sen: ciemna, satynowa kula z pasmami zorzy i świecącymi żyłami."""
    from _v3_art import render_planet
    from _v2_art import fbm

    w, h = 2048, 1024
    base = fbm(h, w, seed, octaves=6, base=5)
    ribbons = fbm(h, w, seed + 1, octaves=6, base=3, ridged=True)
    lat = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    banding = 0.5 + 0.5 * np.sin(lat * math.pi * 7.0 + base * 2.0)

    deep = np.array([0.16, 0.10, 0.26], dtype=np.float32)
    violet = np.array([0.42, 0.22, 0.52], dtype=np.float32)
    mint = np.array([0.55, 0.95, 0.86], dtype=np.float32)

    albedo = deep + (violet - deep) * banding[..., None]
    glow = np.clip((ribbons - 0.62) * 3.0, 0, 1)
    albedo = albedo * (1 - glow[..., None] * 0.85) + mint * (glow[..., None] * 0.85)
    albedo *= (0.85 + 0.3 * base[..., None])

    return render_planet(
        albedo, size, bump=0.0,
        light=(-0.50, -0.40, 0.62), ambient=0.05, terminator=0.30,
        rim=0.55, rim_colour=(0.85, 0.62, 1.0), rim_power=2.6,
        atmo=0.75, atmo_colour=(0.72, 0.52, 1.0), atmo_spread=0.08,
        spec=0.10, spec_mask=np.clip(glow, 0, 1),
    )
