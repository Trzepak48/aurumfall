"""Galaktyka — dysk z ramionami liczony z pól gęstości.

Model: ramiona jako fala spiralna (kosinus fazy z logarytmem promienia) gięta
szumem — sinusoidalny profil nie ma jasnej krawędzi, więc ramię czyta się jak
strumień gwiazd, a nie świecąca rura. Do tego gładki dysk starych gwiazd,
jądro otoczone pyłem, pas pyłu przez jądro, gwiazdy próbkowane z gęstości
i węzły HII. Obraz składa się w HDR, tonemapping idzie na końcu.
"""

from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageFilter

from .fantasy import _finish, _grid, _tonemap
from .noise import fbm


def galaxy(size: int = 900, seed: int = 7) -> Image.Image:
    n = size * 2
    rng = np.random.default_rng(seed)
    x, y, _c = _grid(n)
    ri = np.hypot(x, y) + 1e-6                      # promień w płaszczyźnie kadru

    # dysk widziany pod kątem: druga oś ściśnięta, więc ramiona biegną po elipsie
    tilt = math.radians(-36.0)
    xr = x * math.cos(tilt) - y * math.sin(tilt)
    yr = (x * math.sin(tilt) + y * math.cos(tilt)) / 0.44
    radius = np.hypot(xr, yr) + 1e-6
    theta = np.arctan2(yr, xr)

    floc = fbm(n, n, seed + 1, octaves=6, base=9)
    spur = fbm(n, n, seed + 2, octaves=6, base=26, ridged=True)
    dust_noise = fbm(n, n, seed + 3, octaves=6, base=14)
    clumps = fbm(n, n, seed + 4, octaves=5, base=18)

    log_r = np.log(np.maximum(radius, 0.055))
    # faza spirali: dwa ramiona na obrót, gięte szumem (ramię nie jest linią)
    swirl = theta - 1.62 * log_r - 1.15 * (floc - 0.5)

    def spiral(phase_shift: float, sharp: float) -> np.ndarray:
        wave = 0.5 + 0.5 * np.cos(2.0 * (swirl + phase_shift))
        return np.clip(wave, 0.0, 1.0) ** sharp

    inner_cut = np.clip((radius - 0.12) / 0.24, 0.0, 1.0) ** 1.2
    arm = spiral(0.0, 1.7) * inner_cut * np.exp(-radius * 1.12)
    # grudki i ostrogi: ramię jest strumieniem gromad, nie gładką wstęgą
    arm = arm * (0.45 + 0.95 * clumps + 0.35 * (spur - 0.5))
    arm = np.clip(arm, 0.0, None)

    disc = 0.26 * np.exp(-radius * 1.70) * (0.60 + 0.80 * clumps)
    bulge = np.exp(-((ri / 0.080) ** 2)) + 0.26 * np.exp(-((ri / 0.225) ** 2))
    nucleus = np.exp(-((ri / 0.011) ** 2)) * 1.30

    rgb = np.zeros((n, n, 3), np.float32)
    rgb += arm[..., None] * np.array([0.58, 0.70, 1.00], np.float32) * 0.62
    rgb += disc[..., None] * np.array([0.44, 0.42, 0.60], np.float32) * 0.42
    rgb += bulge[..., None] * np.array([1.00, 0.76, 0.46], np.float32) * 0.66
    rgb += nucleus[..., None] * np.array([1.00, 0.90, 0.70], np.float32) * 0.95
    # słaba otoczka: dysk nie może kończyć się nagle w czerni
    rgb += (0.055 * np.exp(-((radius / 0.92) ** 2)))[..., None] * \
        np.array([0.60, 0.62, 0.86], np.float32)

    # pył leży po wewnętrznej stronie ramion i przecina jądro
    dust_wave = np.clip(spiral(0.42, 2.8), 0.0, 1.0)
    dust_arms = dust_wave * inner_cut * np.exp(-radius * 1.05)
    dust_arms = np.clip(dust_arms * (0.50 + 1.00 * dust_noise), 0.0, 1.0)
    lane = np.exp(-((yr / 0.042) ** 2)) * np.exp(-((ri / 0.28) ** 2))
    dust = np.clip(dust_arms * 0.62 + lane * 0.85, 0.0, 1.0)
    rgb *= (1.0 - 0.70 * dust)[..., None]
    rgb += (dust * 0.10)[..., None] * np.array([0.26, 0.15, 0.12], np.float32)

    # --- gwiazdy: próbkowane z gęstości ---
    weight = np.clip((arm * 2.4 + disc * 0.55 + bulge * 0.22)
                     * np.exp(-radius * 0.70), 0.0, None).ravel()
    weight /= weight.sum()
    count = 230000
    picks = rng.choice(weight.size, size=count, p=weight)
    sx = (picks % n).astype(np.float32)
    sy = (picks // n).astype(np.float32)
    rr = radius.ravel()[picks]
    bright = rng.random(count) ** 2.6 * 0.55
    warm = np.clip(1.0 - rr * 1.9, 0.0, 1.0)
    tint = np.stack([
        0.58 + 0.42 * warm,
        0.70 + 0.26 * warm,
        np.ones_like(rr) * 0.98,
    ], axis=-1)

    buf = np.zeros((n, n, 3), np.float32)
    ix = sx.astype(np.int32)
    iy = sy.astype(np.int32)
    np.add.at(buf, (iy, ix), tint * bright[:, None])
    np.add.at(buf, (iy, np.clip(ix + 1, 0, n - 1)), tint * bright[:, None] * 0.45)
    np.add.at(buf, (np.clip(iy + 1, 0, n - 1), ix), tint * bright[:, None] * 0.45)
    splat = Image.fromarray((np.clip(buf, 0, 1) * 255).astype(np.uint8), "RGB")
    buf = np.asarray(splat.filter(ImageFilter.GaussianBlur(n * 0.0018)),
                     dtype=np.float32) / 255.0
    rgb += np.clip(buf, 0.0, 0.85) * 0.95
    # nierozdzielone światło pod gwiazdami: dysk to świecąca mgła, nie kropki
    rgb += (arm * 0.30 + disc * 0.16)[..., None] * np.array([0.50, 0.64, 1.0], np.float32)

    # --- węzły HII: różowe gniazda gwiazd w ramionach ---
    for _ in range(150):
        anchor = rng.choice(weight.size, p=weight)
        px, py = anchor % n, anchor // n
        blob_r = rng.uniform(1.6, 5.2)
        patch = max(4, int(blob_r * 4))
        x0, x1 = max(0, px - patch), min(n, px + patch)
        y0, y1 = max(0, py - patch), min(n, py + patch)
        gy, gx = np.mgrid[y0:y1, x0:x1]
        blob = np.exp(-(((gx - px) ** 2 + (gy - py) ** 2) / (blob_r * blob_r)) * 1.5)
        rgb[y0:y1, x0:x1] += (blob * 0.30)[..., None] * \
            np.array([1.0, 0.44, 0.62], np.float32)
        if rng.random() > 0.55:
            core_r = max(0.7, blob_r * 0.22)
            core = np.exp(-(((gx - px) ** 2 + (gy - py) ** 2) / (core_r * core_r)))
            rgb[y0:y1, x0:x1] += (core * 0.55)[..., None] * \
                np.array([1.0, 0.86, 0.90], np.float32)

    sky = (rng.random((n, n)) > 0.99985).astype(np.float32)
    rgb += (sky * 0.35 * np.clip((ri - 0.45) * 2.0, 0, 1))[..., None]

    # wygaszenie przed krawędzią kadru: dysk nie może ciąć się na prosto
    edge = np.clip((1.0 - ri) / 0.16, 0.0, 1.0) ** 1.2
    rgb *= edge[..., None]

    return _finish(_tonemap(rgb, 1.10, knee=0.70), size, alpha_gain=2.4,
                   bloom=0.014, bloom_gain=0.30, saturation=1.22)
