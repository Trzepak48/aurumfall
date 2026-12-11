"""Mgławica — chmura gazu z ciemnymi pasmami pyłu i gromadą młodych gwiazd.

Świat „Mgławica” nie jest kulą ani dyskiem, więc ma własny model: dwubarwna
emisyjna chmura (teal + magenta) z jasnym, zjonizowanym rdzeniem, ciemnymi
włóknami pyłu na wierzchu i gwiazdami osadzonymi w gazie.

Wersja 3: chmura ma Kształt, a nie wypełnia kadru. Poprzednia kopia sięgała
promieniem 0,86 kadru, więc po zmniejszeniu do karty czytała się jak
prostokątny płat gazu. Teraz to wydłużony obłok z ramionami, frontem
jonizacyjnym i pyłem — z wygaszeniem przed krawędzią obrazka.
"""

from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageFilter

from .fantasy import _finish, _grid, _stars, _tonemap
from .noise import fbm


def _rotate(x: np.ndarray, y: np.ndarray, degrees: float):
    a = math.radians(degrees)
    return x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)


def nebula(size: int = 900, seed: int = 41) -> Image.Image:
    n = size * 2
    x, y, _ = _grid(n)
    r = np.sqrt(x * x + y * y) + 1e-6

    # skale: bryła chmury (duże), włókna (średnie), delikatna faktura (drobne)
    body = fbm(n, n, seed, octaves=6, base=2)
    wisp = fbm(n, n, seed + 1, octaves=6, base=5, ridged=True)
    fine = fbm(n, n, seed + 2, octaves=7, base=13, ridged=True)
    lanes = fbm(n, n, seed + 3, octaves=5, base=4, ridged=True)

    # wydłużony obłok, przekręcony o -32°: kształt ma być czytelny, nie mgła
    ax, ay = _rotate(x, y, -34.0)
    ax = ax / 0.74
    ay = ay / 0.45
    shape_r = np.sqrt(ax * ax + ay * ay)

    # bryła: nieregularny kontur — szum wygina promień, więc brzeg nie jest elipsą
    carve = 0.16 * (body - 0.5) + 0.10 * (wisp - 0.5)
    dome = np.exp(-((shape_r + carve) / 0.62) ** 4)
    dome += 0.30 * np.exp(-((r / 0.86) ** 2))          # delikatna otoczka
    dome = np.clip(dome, 0, 1)

    density = 0.78 * body + 0.44 * wisp + 0.16 * fine
    density = np.clip((density - 0.56) * 2.4, 0, 1) ** 0.95
    cloud = density * dome
    cloud = cloud * (0.45 + 0.95 * fine)

    # kolor: zimny teal na obrzeżach, gorąca czerwień H-alfa w rdzeniu
    heat = np.clip(1.02 - shape_r * 0.62 + 0.60 * (body - 0.50) + 0.28 * (wisp - 0.5),
                   0, 1) ** 1.4
    teal = np.array([0.12, 0.62, 0.74], np.float32)
    halpha = np.array([0.88, 0.28, 0.38], np.float32)
    colour = teal * (1.0 - heat)[..., None] + halpha * heat[..., None]

    rgb = colour * (np.clip(cloud, 0, 1) ** 1.02)[..., None] * 2.05

    # zjonizowany rdzeń i jasny front jonizacyjny po jednej stronie obłoku
    core_d = np.sqrt((x + 0.10) ** 2 + (y - 0.05) ** 2)
    core = np.exp(-(core_d ** 2) / 0.020) * (0.40 + 0.60 * body)
    # rdzeń nie jest białą plamą: drobna faktura rozbija go na filamenty
    core *= 0.45 + 0.95 * fine
    rgb += core[..., None] * np.array([1.0, 0.78, 0.72], np.float32) * 0.62
    fx, fy = _rotate(x, y, -34.0)
    front = np.exp(-((fy + 0.30 + 0.06 * (body - 0.5)) / 0.055) ** 2) * \
        np.clip((0.55 - fx) * 2.2, 0, 1) * np.clip(cloud * 2.6, 0, 1)
    rgb += (front * 0.55)[..., None] * np.array([0.62, 0.96, 0.94], np.float32)

    # ciemne pasma pyłu kładą się NA gazie — dają głębię i kontrast
    lane = np.clip((lanes - 0.50) * 2.6, 0, 1)
    lane *= np.clip((1.02 - r) * 1.7, 0, 1) * np.clip(cloud * 3.0, 0, 1)
    rgb *= (1.0 - lane * 0.90)[..., None]
    # kurz ma własny, chłodny odcień zamiast czystej czerni
    rgb += (lane * 0.05)[..., None] * np.array([0.30, 0.26, 0.30], np.float32)

    # gwiazdy: gęsta gromada wokół rdzenia, rzadko w tle
    cluster = np.exp(-((shape_r / 0.50) ** 2))
    stars = _stars(n, seed + 5, 5200, 0.70)
    # poświata gwiazd nie może wypełniać kadru — inaczej karta dostaje kwadrat
    rgb += (stars * (0.10 + 0.95 * cluster) * dome)[..., None] * \
        np.array([0.90, 0.95, 1.0], np.float32) * 1.05

    # najjaśniejsze gwiazdy: miękkie rozbłyski, bez krzyży
    rng = np.random.default_rng(seed + 9)
    for _ in range(7):
        px, py = rng.uniform(-0.34, 0.34, 2)
        width = rng.uniform(0.0032, 0.0060)
        glow = np.exp(-(((x - px) ** 2 + (y - py) ** 2) / width ** 2))
        rgb += glow[..., None] * np.array([1.0, 0.96, 0.90], np.float32) * 1.5
        halo = np.exp(-(((x - px) ** 2 + (y - py) ** 2) / (width * 9.0) ** 2))
        rgb += (halo * 0.07)[..., None] * np.array([0.72, 0.86, 1.0], np.float32)

    # wygaszenie przed krawędzią obrazka: ikona nie może ciąć się na prosto
    edge = np.clip((1.0 - r) / 0.30, 0, 1) ** 1.15
    rgb *= edge[..., None]

    image = _finish(_tonemap(rgb, 1.0, 0.62), size, alpha_gain=2.4,
                    bloom=0.026, bloom_gain=0.85)
    # delikatne wyostrzenie: wypieczone włókna gazu muszą przetrwać zmniejszenie
    return image.filter(ImageFilter.UnsharpMask(radius=1.2, percent=45, threshold=2))
