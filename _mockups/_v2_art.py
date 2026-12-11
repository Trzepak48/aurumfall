"""Renderer planet v2 — sferyczne mapowanie tekstur z oświetleniem i bumpem.

Narzędzie mockupowe: liczy tekstury equirectangular + mapy wysokości i rzutuje
je na kulę z normal mappingiem, terminatora, specular i poświatą atmosfery.
Wynik zapisujemy raz jako PNG („pre-bake”), więc gra nie potrzebuje numpy —
wczytuje gotowe klatki tak samo jak każdy inny asset.

    python -u _mockups/_v2_art.py planets     # arkusz 10 obiektów
    python -u _mockups/_v2_art.py probe       # pojedyncze duże rendery
"""

from __future__ import annotations

import math
import os
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageChops

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "_mockups" / "shots"
CACHE = ROOT / "_mockups" / "cache"
FONTS = ROOT / "assets" / "fonts"

REBUILD = os.environ.get("V2_REBUILD") == "1"


# ------------------------------------------------------------------ szum ---

def _lattice(gy: int, gx: int, rng: np.random.Generator) -> np.ndarray:
    return rng.random((gy + 1, gx + 1), dtype=np.float32)


def _smooth(t: np.ndarray) -> np.ndarray:
    return t * t * (3.0 - 2.0 * t)


def value_noise(h: int, w: int, gy: int, gx: int, rng: np.random.Generator) -> np.ndarray:
    """Szum wartościowy zawijany w poziomie (tekstura sfery nie ma szwu)."""
    grid = _lattice(gy, gx, rng)
    ys = np.linspace(0, gy, h, endpoint=False, dtype=np.float32)
    xs = np.linspace(0, gx, w, endpoint=False, dtype=np.float32)
    y0 = np.floor(ys).astype(np.int32)
    x0 = np.floor(xs).astype(np.int32)
    ty = _smooth(ys - y0)[:, None]
    tx = _smooth(xs - x0)[None, :]
    y1 = np.minimum(y0 + 1, gy)
    x1 = np.mod(x0 + 1, gx)
    c00 = grid[np.ix_(y0, x0)]
    c01 = grid[np.ix_(y0, x1)]
    c10 = grid[np.ix_(y1, x0)]
    c11 = grid[np.ix_(y1, x1)]
    top = c00 * (1 - tx) + c01 * tx
    bottom = c10 * (1 - tx) + c11 * tx
    return top * (1 - ty) + bottom * ty


def fbm(h: int, w: int, seed: int, octaves: int = 6, base: int = 4,
        persistence: float = 0.5, ridged: bool = False) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    norm = 0.0
    amp = 1.0
    for index in range(octaves):
        gy = base * (2 ** index)
        gx = max(2, gy * 2)
        layer = value_noise(h, w, gy, gx, rng)
        if ridged:
            layer = 1.0 - np.abs(layer * 2.0 - 1.0)
        acc += layer * amp
        norm += amp
        amp *= persistence
    acc /= max(norm, 1e-6)
    return np.clip(acc, 0.0, 1.0)


def warp(field: np.ndarray, dx: np.ndarray, dy: np.ndarray, amount: float) -> np.ndarray:
    """Zakłócenie dziedzinowe: przesuwa piksele o mapę szumu (zawijane w x)."""
    h, w = field.shape
    ys, xs = np.mgrid[0:h, 0:w]
    sx = np.mod(xs + (dx - 0.5) * amount * w, w).astype(np.int32)
    sy = np.clip(ys + (dy - 0.5) * amount * h, 0, h - 1).astype(np.int32)
    return field[sy, sx]


def smoothstep(edge0: float, edge1: float, value: np.ndarray) -> np.ndarray:
    t = np.clip((value - edge0) / max(1e-6, edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def normalise(field: np.ndarray) -> np.ndarray:
    lo, hi = float(field.min()), float(field.max())
    return (field - lo) / max(1e-6, hi - lo)


# ------------------------------------------------------ próbkowanie tekstur ---

def sample(tex: np.ndarray, u: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Bilinearne próbkowanie tekstury equirectangular (u zawija się)."""
    h, w = tex.shape[:2]
    x = np.mod(u, 1.0) * w
    y = np.clip(v, 0.0, 1.0) * (h - 1)
    x0 = np.floor(x).astype(np.int32) % w
    x1 = (x0 + 1) % w
    y0 = np.floor(y).astype(np.int32)
    y1 = np.minimum(y0 + 1, h - 1)
    tx = (x - np.floor(x))[..., None]
    ty = (y - np.floor(y))[..., None]
    if tex.ndim == 2:
        tx, ty = tx[..., 0], ty[..., 0]
    c00 = tex[y0, x0]
    c01 = tex[y0, x1]
    c10 = tex[y1, x0]
    c11 = tex[y1, x1]
    top = c00 * (1 - tx) + c01 * tx
    bottom = c10 * (1 - tx) + c11 * tx
    return top * (1 - ty) + bottom * ty


# ------------------------------------------------------------- render kuli ---

def render_sphere(
    albedo: np.ndarray,
    size: int,
    *,
    height: np.ndarray | None = None,
    bump: float = 2.5,
    light: tuple[float, float, float] = (-0.55, -0.36, 0.75),
    ambient: float = 0.055,
    diffuse_power: float = 1.0,
    terminator: float = 0.18,
    spec: float = 0.0,
    spec_mask: np.ndarray | None = None,
    fresnel: float = 0.0,
    rim: float = 0.0,
    rim_colour: tuple[float, float, float] = (0.42, 0.62, 1.0),
    rim_power: float = 3.2,
    atmo: float = 0.0,
    atmo_colour: tuple[float, float, float] | None = None,
    atmo_spread: float = 0.10,
    clouds: np.ndarray | None = None,
    cloud_lift: float = 0.0,
    night: np.ndarray | None = None,
    ss: int = 2,
    spin: float = 0.0,
) -> Image.Image:
    """Rzutuje teksturę na kulę z oświetleniem, bumpem, specular i poświatą."""
    total = max(64, size * ss)
    yy, xx = np.mgrid[0:total, 0:total].astype(np.float32)
    x = (xx + 0.5) / total * 2.0 - 1.0
    y = (yy + 0.5) / total * 2.0 - 1.0
    r2 = x * x + y * y
    inside = r2 <= 1.0
    z = np.sqrt(np.clip(1.0 - r2, 0.0, 1.0))
    lon = np.arctan2(x, z)          # widoczna półkula: -90°..90°
    lat = np.arcsin(np.clip(y, -1.0, 1.0))
    u = 0.5 + lon / (2.0 * np.pi) + spin
    v = 0.5 - lat / np.pi

    colour = sample(albedo, u, v)
    n = np.stack([x, y, z], axis=-1)

    if height is not None and bump:
        du, dv = 1.0 / albedo.shape[1], 1.0 / albedo.shape[0]
        h0 = sample(height, u, v)
        hu = sample(height, u + du, v)
        hv = sample(height, u, v + dv)
        dlon = (hu - h0) * 2.0 * np.pi
        dlat = (hv - h0) * np.pi
        east = np.stack([-np.sin(lon), np.zeros_like(lon), np.cos(lon)], axis=-1)
        north = np.stack([-np.sin(lat) * np.cos(lon), np.cos(lat),
                          -np.sin(lat) * np.sin(lon)], axis=-1)
        coslat = np.maximum(0.10, np.cos(lat))
        # gradient tekstury jest liczony na teksel, więc mnożnik trzeba
        # znormalizować — inaczej bump 5 dawał pionowe ściany i czarne obwódki
        shift = (-east * (dlon / coslat)[..., None] + north * dlat[..., None]) * (bump * 0.05)
        n = n + shift
        n /= np.maximum(1e-6, np.linalg.norm(n, axis=-1, keepdims=True))

    lightv = np.array(light, dtype=np.float32)
    lightv /= np.linalg.norm(lightv)
    lam = np.clip((n * lightv).sum(-1), 0.0, 1.0)
    lit = smoothstep(0.0, terminator, lam) ** diffuse_power

    shade = ambient + lit
    rgb = colour * shade[..., None]

    if clouds is not None:
        cu = np.mod(u + cloud_lift, 1.0)
        calpha = np.asarray(sample(clouds, cu, v))
        if calpha.ndim == 3:
            calpha = calpha[..., 0]
        ccloud = calpha[..., None]
        rgb = rgb * (1 - ccloud) + ccloud * (0.92 * (ambient + lit))[..., None]

    if spec and spec_mask is not None:
        view = np.array([0.0, 0.0, 1.0], dtype=np.float32)
        half = lightv + view
        half /= np.linalg.norm(half)
        specular = np.clip((n * half).sum(-1), 0.0, 1.0) ** 90
        mask = sample(spec_mask, u, v)
        rgb += (specular * mask * spec * lit)[..., None]

    if fresnel:
        edge = (1.0 - np.clip(z, 0.0, 1.0)) ** 4.0
        rgb += (edge * fresnel)[..., None]

    if rim:
        edge = np.clip(1.0 - z, 0.0, 1.0) ** rim_power
        rgb += (edge * rim)[..., None] * np.array(rim_colour, dtype=np.float32)

    if night is not None:
        lights = sample(night, u, v)
        if lights.ndim == 3:
            lights = lights[..., 0]
        darkness = 1.0 - lit
        rgb += (lights * darkness)[..., None] * np.array([1.0, 0.82, 0.52], dtype=np.float32)

    alpha = inside.astype(np.float32)
    rgb = np.clip(rgb, 0.0, 1.0)

    out = np.zeros((total, total, 4), dtype=np.float32)
    out[..., :3] = rgb
    out[..., 3] = alpha

    if atmo:
        col = np.array(atmo_colour or rim_colour, dtype=np.float32)
        dist = np.sqrt(r2)
        # wykładnik musi być ujemny po OBU stronach krawędzi — bez wartości
        # bezwzględnej poświata rosła wykładniczo w środku tarczy i wypalała planetę
        halo = np.exp(-np.abs(dist - 1.0) / max(1e-4, atmo_spread)) * (dist > 1.0)
        glow = np.exp(-np.abs(dist - 0.985) / (atmo_spread * 0.55)) * (dist <= 1.0)
        ring = (halo * 0.85 + glow * 0.45) * atmo
        add = ring[..., None] * col
        out[..., :3] = np.clip(out[..., :3] + add * (1.0 - out[..., 3:4] * 0.5), 0.0, 1.0)
        out[..., 3] = np.clip(out[..., 3] + ring * 0.85, 0.0, 1.0)

    image = Image.fromarray((out * 255.0).astype(np.uint8), "RGBA")
    return image.resize((size, size), Image.LANCZOS)


# ---------------------------------------------------------------- ziemia ---

CONTINENTS: dict[str, list[tuple[float, float]]] = {
    "north_america": [
        (-168, 66), (-162, 71), (-140, 70), (-124, 70), (-100, 73), (-85, 70),
        (-75, 63), (-60, 58), (-55, 50), (-66, 45), (-71, 42), (-76, 35),
        (-81, 25), (-90, 29), (-97, 26), (-105, 22), (-110, 24), (-115, 30),
        (-124, 40), (-124, 48), (-135, 58), (-150, 60),
    ],
    "south_america": [
        (-81, 8), (-70, 12), (-60, 10), (-50, 0), (-35, -5), (-38, -15),
        (-48, -25), (-58, -35), (-62, -40), (-65, -48), (-70, -55), (-75, -50),
        (-72, -40), (-71, -30), (-70, -18), (-78, -5),
    ],
    "africa": [
        (-17, 15), (-10, 28), (0, 32), (10, 34), (20, 32), (32, 31), (35, 24),
        (38, 18), (43, 12), (51, 11), (48, 2), (41, -8), (40, -16), (35, -24),
        (32, -32), (25, -34), (18, -34), (12, -18), (9, -1), (9, 4), (-5, 5),
        (-10, 8),
    ],
    "eurasia": [
        (-10, 36), (-9, 43), (-2, 49), (2, 51), (8, 54), (12, 56), (20, 55),
        (28, 60), (30, 66), (28, 71), (40, 68), (60, 70), (75, 73), (95, 76),
        (115, 74), (130, 71), (145, 72), (160, 68), (172, 65), (178, 63),
        (172, 58), (160, 56), (152, 50), (145, 45), (135, 40), (130, 35),
        (122, 31), (120, 23), (110, 20), (105, 10), (100, 5), (98, 10),
        (92, 20), (88, 22), (80, 15), (77, 8), (72, 20), (68, 24), (60, 25),
        (57, 22), (50, 29), (45, 37), (40, 42), (35, 36), (28, 37), (24, 40),
        (19, 42), (14, 38), (12, 45), (8, 44), (3, 42), (-2, 37),
    ],
    "australia": [
        (113, -22), (114, -33), (118, -35), (129, -32), (138, -35), (147, -38),
        (153, -30), (153, -25), (146, -19), (142, -11), (132, -11), (126, -14),
        (122, -17),
    ],
    "greenland": [
        (-45, 60), (-20, 70), (-20, 82), (-45, 83), (-60, 80), (-55, 68),
    ],
    "madagascar": [(43, -12), (50, -15), (47, -25), (44, -22)],
    "britain": [(-6, 50), (-2, 53), (-3, 58), (-6, 58), (-8, 54)],
    "ireland": [(-10, 52), (-6, 55), (-10, 55)],
    "japan": [(130, 32), (141, 36), (145, 44), (141, 41), (136, 35)],
    "indonesia": [(95, 5), (120, 2), (140, -3), (150, -9), (135, -9), (115, -8), (100, 0)],
    "new_zealand": [(172, -34), (178, -38), (174, -41), (168, -46), (166, -45)],
    "cuba": [(-85, 22), (-74, 20), (-77, 23)],
    "iceland": [(-24, 64), (-14, 65), (-18, 67)],
}


def _polygon_mask(w: int, h: int, points: list[tuple[float, float]]) -> np.ndarray:
    image = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(image)
    coords = [((lon + 180) / 360 * w, (90 - lat) / 180 * h) for lon, lat in points]
    draw.polygon(coords, fill=255)
    return np.asarray(image, dtype=np.float32) / 255.0


def earth_maps(w: int = 2048, h: int = 1024) -> dict[str, np.ndarray]:
    cache = CACHE / f"earth_{w}.npz"
    if cache.exists() and not REBUILD:
        data = np.load(cache)
        return {key: data[key].astype(np.float32)
                for key in ("albedo", "height", "clouds", "night", "spec")}

    lat = 1.0 - np.linspace(0, 1, h, dtype=np.float32)[:, None] * 2.0

    land = np.zeros((h, w), dtype=np.float32)
    for points in CONTINENTS.values():
        land = np.maximum(land, _polygon_mask(w, h, points))
    land_img = Image.fromarray((land * 255).astype(np.uint8), "L")
    land = np.asarray(land_img.filter(ImageFilter.GaussianBlur(w / 520)),
                      dtype=np.float32) / 255.0

    fine = fbm(h, w, 11, octaves=7, base=6, persistence=0.55)
    medium = fbm(h, w, 23, octaves=6, base=14, persistence=0.52)
    huge = fbm(h, w, 29, octaves=4, base=3)

    # wybrzeże: rozmyta maska + silny warp + szum = poszarpane kontury, fiordy
    warped = warp(land, fbm(h, w, 31, 5, 8), fbm(h, w, 32, 5, 8), 0.075)
    crenel = fbm(h, w, 33, octaves=6, base=40, persistence=0.6)
    coastline = warped + (medium - 0.5) * 0.32 + (fine - 0.5) * 0.14 + (crenel - 0.5) * 0.07
    coast = smoothstep(0.46, 0.54, coastline)

    ridges = fbm(h, w, 53, octaves=6, base=7, ridged=True)
    plates = fbm(h, w, 57, octaves=4, base=4)
    # góry: wąskie łańcuchy w głębi kontynentów, niziny przy wybrzeżu.
    # Luźny próg zamieniał cały ląd w śnieg — stąd wcześniejsze białe plamy.
    inland = np.asarray(Image.fromarray((coast * 255).astype(np.uint8), "L")
                        .filter(ImageFilter.GaussianBlur(w / 55)), dtype=np.float32) / 255.0
    belts = smoothstep(0.66, 0.88, ridges) * np.clip(0.25 + inland, 0, 1.15)
    mountains = belts * coast
    elevation = np.clip(mountains * 0.85 + plates * 0.12 * coast, 0.0, 1.0)

    desert_band = np.exp(-((np.abs(lat) - 0.26) ** 2) / 0.010)
    monsoon = fbm(h, w, 47, octaves=5, base=9)
    desert = np.clip(desert_band * (1.25 - monsoon * 1.1) + (medium - 0.5) * 0.35, 0, 1)
    tropical = np.exp(-(lat ** 2) / 0.045) * (0.35 + monsoon * 0.9)
    temperate = np.exp(-((np.abs(lat) - 0.45) ** 2) / 0.030)
    boreal = np.exp(-((np.abs(lat) - 0.63) ** 2) / 0.015)
    tundra = smoothstep(0.72, 0.86, np.abs(lat))

    deep_blue = np.array([0.010, 0.038, 0.100], dtype=np.float32)
    mid_blue = np.array([0.018, 0.090, 0.205], dtype=np.float32)
    shelf_blue = np.array([0.040, 0.200, 0.330], dtype=np.float32)
    swirl = fbm(h, w, 37, octaves=5, base=18)
    ocean = deep_blue + (mid_blue - deep_blue) * (0.25 + huge[..., None] * 0.85)
    ocean = ocean * (0.90 + 0.20 * swirl[..., None])
    rim_water = smoothstep(0.0, 0.22, coast) * (1.0 - coast)
    ocean = ocean * (1 - rim_water[..., None] * 0.70) + shelf_blue * (rim_water[..., None] * 0.70)
    # głębokość: im dalej od brzegu, tym ciemniej
    distance = np.asarray(Image.fromarray((coast * 255).astype(np.uint8), "L")
                          .filter(ImageFilter.GaussianBlur(w / 40)), dtype=np.float32) / 255.0
    depth = smoothstep(0.06, 0.42, distance)
    ocean = ocean * (1.0 - depth[..., None] * 0.55)

    forest = np.array([0.115, 0.235, 0.095], dtype=np.float32)
    jungle = np.array([0.075, 0.205, 0.075], dtype=np.float32)
    savanna = np.array([0.380, 0.360, 0.180], dtype=np.float32)
    sand = np.array([0.720, 0.585, 0.360], dtype=np.float32)
    taiga = np.array([0.135, 0.205, 0.140], dtype=np.float32)
    tundra_col = np.array([0.360, 0.340, 0.280], dtype=np.float32)
    rock = np.array([0.400, 0.360, 0.305], dtype=np.float32)
    snow = np.array([0.930, 0.950, 0.975], dtype=np.float32)
    ice = np.array([0.880, 0.920, 0.950], dtype=np.float32)

    biome = forest * (0.72 + 0.55 * fine[..., None])
    biome = biome * (1 - (tropical * 0.75)[..., None]) + jungle * (tropical * 0.75)[..., None]
    biome = biome * (1 - (temperate * 0.35)[..., None]) + savanna * (temperate * 0.35)[..., None]
    biome = biome * (1 - (boreal * 0.70)[..., None]) + taiga * (boreal * 0.70)[..., None]
    biome = biome * (1 - (tundra * 0.75)[..., None]) + tundra_col * (tundra * 0.75)[..., None]
    dry = np.clip(desert * 0.95, 0, 1)
    biome = biome * (1 - dry[..., None]) + sand * dry[..., None]

    high = smoothstep(0.40, 0.78, elevation)
    biome = biome * (1 - (high * 0.80)[..., None]) + rock * (high * 0.80)[..., None]
    cold = smoothstep(0.30, 0.80, np.abs(lat))
    peaks = smoothstep(0.84, 0.97, elevation) * (0.25 + 0.75 * cold)
    biome = biome * (1 - (peaks * 0.90)[..., None]) + snow * (peaks * 0.90)[..., None]
    # cieniowanie rzeźby: doliny ciemniejsze, granie jaśniejsze
    relief_shade = 0.86 + 0.30 * (1.0 - np.clip(elevation, 0, 1))
    biome = biome * relief_shade[..., None]

    polar = smoothstep(0.88, 0.97, np.abs(lat) + (medium - 0.5) * 0.10)
    antarctica = smoothstep(0.80, 0.90, (-lat) + (medium - 0.5) * 0.12)
    icy = np.clip(np.maximum(polar, antarctica), 0, 1)
    biome = biome * (1 - icy[..., None]) + ice * icy[..., None]
    land_icy = np.maximum(icy, antarctica)
    coast = np.maximum(coast, antarctica * 0.95)

    micro = fbm(h, w, 43, octaves=8, base=95, persistence=0.62)
    speck = fbm(h, w, 49, octaves=6, base=190, persistence=0.6)
    rocky = smoothstep(0.42, 0.78, micro) * (1.0 - dry * 0.6)
    biome = biome * (1.0 - rocky[..., None] * 0.10) + \
        np.array([0.30, 0.27, 0.22], dtype=np.float32) * (rocky[..., None] * 0.10)
    albedo = ocean * (1 - coast[..., None]) + biome * coast[..., None]
    albedo = np.clip(albedo * (0.78 + 0.42 * fine[..., None]) *
                     (0.90 + 0.20 * micro[..., None]) *
                     (0.94 + 0.12 * speck[..., None]), 0.0, 1.0)

    # chmury: zawijane pasma strefowe, cyklony i cienkie cirrusy
    flow = fbm(h, w, 61, octaves=7, base=10, persistence=0.55)
    swirl = warp(flow, fbm(h, w, 62, 5, 6), fbm(h, w, 63, 5, 6), 0.035)
    zones = 0.5 + 0.5 * np.cos(np.linspace(0, math.pi * 11, h, dtype=np.float32))[:, None]
    wisp = fbm(h, w, 64, octaves=7, base=26, persistence=0.6)
    cloud_density = swirl * 0.70 + zones * 0.18 + (wisp - 0.5) * 0.34
    clouds = smoothstep(0.50, 0.74, cloud_density) * 0.92
    clouds *= (1.0 - smoothstep(0.90, 1.00, np.abs(lat)) * 0.55)
    clouds = clouds.astype(np.float32)

    pop = fbm(h, w, 71, 6, 16)
    populated = np.clip(pop - 0.62, 0, 1) * 3.2 * coast * (1 - land_icy) * (1 - dry * 0.7)
    night = smoothstep(0.30, 0.85, populated) * 0.85

    spec = (1.0 - coast) * (1.0 - clouds)
    data = {
        "albedo": albedo.astype(np.float16),
        "height": (elevation * coast).astype(np.float16),
        "clouds": clouds.astype(np.float16),
        "night": night.astype(np.float16),
        "spec": spec.astype(np.float16),
    }
    CACHE.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(cache, **data)
    return {key: value.astype(np.float32) for key, value in data.items()}


# ----------------------------------------------------------------- księżyc ---

def _crater_field(w: int, h: int, count: int, seed: int, scale: float
                  ) -> tuple[np.ndarray, np.ndarray]:
    """Rysuje kratery: misa + jasny wał + ciemne dno; zwraca wysokość i albedo."""
    height = Image.new("L", (w, h), 128)
    shade = Image.new("L", (w, h), 128)
    hd, sd = ImageDraw.Draw(height), ImageDraw.Draw(shade)
    rng = random.Random(seed)
    for _ in range(count):
        radius = (rng.random() ** 2.4) * scale * w * 0.055 + 1.5
        x = rng.uniform(-radius, w + radius)
        y = rng.uniform(0, h)
        for offset in (-w, 0, w):
            cx = x + offset
            box = [cx - radius, y - radius, cx + radius, y + radius]
            hd.ellipse(box, fill=96 if radius > 4 else 120)
            hd.arc(box, 0, 360, fill=225, width=max(1, int(radius * 0.28)))
            sd.ellipse([cx - radius * 1.5, y - radius * 1.5,
                        cx + radius * 1.5, y + radius * 1.5], fill=150)
            sd.ellipse(box, fill=104)
            if radius > scale * w * 0.012:
                for ray in range(rng.randint(3, 8)):
                    angle = rng.uniform(0, 2 * math.pi)
                    length = radius * rng.uniform(2.0, 6.0)
                    sd.line([cx, y, cx + math.cos(angle) * length,
                             y + math.sin(angle) * length],
                            fill=rng.randint(150, 190),
                            width=max(1, int(radius * 0.25)))
    height = np.asarray(height.filter(ImageFilter.GaussianBlur(1.0)), dtype=np.float32) / 255.0
    shade = np.asarray(shade.filter(ImageFilter.GaussianBlur(1.2)), dtype=np.float32) / 255.0
    return height, shade


def crater_relief(h: int, w: int, count: int, seed: int,
                  rmin: float, rmax: float, amp: float = 0.35) -> np.ndarray:
    """Pole wysokości kraterów: misa + wał, liczone jako gładki profil radialny.

    Rysowanie samych okręgów dawało siatkę przecinających się łuków, która przy
    bumpie czytała się jak wielościenne łaty — tutaj każdy krater ma własną
    misę i wał, więc powierzchnia wygląda jak prawdziwy regolit.
    """
    rng = np.random.default_rng(seed)
    field = np.zeros((h, w), dtype=np.float32)
    for _ in range(count):
        radius = rmin + (rmax - rmin) * rng.random() ** 2.2
        cx = rng.uniform(0, w)
        cy = rng.uniform(0, h)
        span = int(radius * 1.6) + 2
        x0, x1 = int(cx) - span, int(cx) + span
        y0, y1 = int(cy) - span, int(cy) + span
        if x1 < 0 or x0 >= w or y1 < 0 or y0 >= h:
            continue
        xs = np.arange(x0, x1, dtype=np.float32)
        ys = np.arange(y0, y1, dtype=np.float32)
        # zawijanie w poziomie, żeby krater nie urywał się na szwie tekstury
        dx = (xs[None, :] - cx + w * 0.5) % w - w * 0.5
        dy = ys[:, None] - cy
        dist = np.sqrt(dx * dx + dy * dy) / max(radius, 0.6)
        # misa + wąski wał + płaszcz wyrzutowy: szeroki „pączek” czytał się
        # jak narysowane okręgi, a nie jak krater
        floor = -0.90 * (1.0 - smoothstep(0.55, 1.0, dist))
        rim = 0.62 * np.exp(-((dist - 1.0) / 0.11) ** 2)
        ejecta = 0.10 * np.exp(-((dist - 1.2) / 0.40) ** 2)
        profile = floor + rim + ejecta
        patch = field[max(0, y0):min(h, y1), :]
        lo = max(0, x0)
        hi = min(w, x1)
        if hi <= lo or patch.size == 0:
            continue
        src_y0 = max(0, -y0)
        src_y1 = src_y0 + (patch.shape[0])
        src_x0 = lo - x0
        src_x1 = src_x0 + (hi - lo)
        field[max(0, y0):min(h, y1), lo:hi] += \
            profile[src_y0:src_y1, src_x0:src_x1] * amp * (radius / max(rmax, 1.0)) ** 0.6
    return field


def moon_maps(w: int = 1536, h: int = 768) -> dict[str, np.ndarray]:
    cache = CACHE / f"moon_{w}.npz"
    if cache.exists() and not REBUILD:
        data = np.load(cache)
        return {key: data[key].astype(np.float32) for key in ("albedo", "height")}

    base = fbm(h, w, 101, octaves=6, base=4)
    fine = fbm(h, w, 103, octaves=7, base=22)
    craters = crater_relief(h, w, 170, 107, 4.0, w * 0.030, amp=0.60)
    small = crater_relief(h, w, 2200, 113, 1.0, 5.0, amp=0.25)
    height = np.clip(0.5 + base * 0.16 + craters + small, 0, 1)

    maria = Image.new("L", (w, h), 0)
    md = ImageDraw.Draw(maria)
    rng = random.Random(109)
    for _ in range(9):
        cx = rng.uniform(w * 0.1, w * 0.9)
        cy = rng.uniform(h * 0.18, h * 0.82)
        rx = rng.uniform(w * 0.04, w * 0.12)
        ry = rx * rng.uniform(0.5, 0.9)
        md.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=255)
    maria = np.asarray(maria.filter(ImageFilter.GaussianBlur(w / 90)), dtype=np.float32) / 255.0
    maria = smoothstep(0.25, 0.75, maria + (base - 0.5) * 0.4)

    rim = np.clip((height - 0.55) * 3.0, 0, 1)
    tone = (0.30 + 0.14 * base + 0.10 * rim)[..., None]
    albedo = tone * np.array([1.0, 0.99, 0.95])
    # morza księżycowe są CIEMNIEJSZE od wyżyn; wcześniej dodatek je rozjaśniał
    albedo = albedo * (1.0 - maria[..., None] * 0.58)
    albedo = np.clip(albedo * (0.86 + 0.30 * fine[..., None]), 0, 1)

    data = {"albedo": albedo.astype(np.float16), "height": height.astype(np.float16)}
    CACHE.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(cache, **data)
    return {key: value.astype(np.float32) for key, value in data.items()}


# --------------------------------------------------------------------- mars ---

def mars_maps(w: int = 1536, h: int = 768) -> dict[str, np.ndarray]:
    cache = CACHE / f"mars_{w}.npz"
    if cache.exists() and not REBUILD:
        data = np.load(cache)
        return {key: data[key].astype(np.float32) for key in ("albedo", "height")}

    lat = 1.0 - np.linspace(0, 1, h, dtype=np.float32)[:, None] * 2.0
    base = fbm(h, w, 201, octaves=6, base=4)
    detail = fbm(h, w, 203, octaves=6, base=18)
    dark = fbm(h, w, 205, octaves=5, base=6)
    craters = crater_relief(h, w, 150, 207, 3.0, w * 0.022, amp=0.34)
    craters += crater_relief(h, w, 1600, 213, 1.0, 5.0, amp=0.18)

    # ciemne regiony albedo (Syrtis Major, Acidalia) i jasny pył
    albedo = np.zeros((h, w, 3), dtype=np.float32)
    rust = np.array([0.62, 0.30, 0.16])
    ochre = np.array([0.78, 0.46, 0.26])
    basalt = np.array([0.34, 0.19, 0.13])
    dust = np.array([0.86, 0.62, 0.42])
    tone = (base - 0.45) * 2.2
    albedo[:] = rust
    albedo = albedo * (1 - np.clip(tone, 0, 1)[..., None]) + ochre * np.clip(tone, 0, 1)[..., None]
    mottling = smoothstep(0.48, 0.72, dark)
    albedo = albedo * (1 - mottling[..., None] * 0.88) + basalt * (mottling[..., None] * 0.88)
    dusty = smoothstep(0.58, 0.90, fbm(h, w, 209, 5, 5))
    albedo = albedo * (1 - dusty[..., None] * 0.55) + dust * (dusty[..., None] * 0.55)

    # Valles Marineris: długa, rozgałęziona rozpadlina w pobliżu równika
    canyon = Image.new("L", (w, h), 0)
    cd = ImageDraw.Draw(canyon)
    rng = random.Random(211)
    x, y = w * 0.18, h * 0.55
    points = [(x, y)]
    while x < w * 0.52:
        x += w * rng.uniform(0.012, 0.028)
        y += h * rng.uniform(-0.03, 0.03)
        points.append((x, y))
    cd.line(points, fill=255, width=int(h * 0.020), joint="curve")
    cd.line(points, fill=140, width=int(h * 0.010), joint="curve")
    canyon = np.asarray(canyon.filter(ImageFilter.GaussianBlur(h * 0.004)),
                        dtype=np.float32) / 255.0

    # Olympus Mons: tarcza z kalderą
    volcano = Image.new("L", (w, h), 0)
    vd = ImageDraw.Draw(volcano)
    vx, vy = w * 0.62, h * 0.42
    for step in range(7, 0, -1):
        rr = h * 0.055 * step / 7
        vd.ellipse([vx - rr, vy - rr * 0.85, vx + rr, vy + rr * 0.85],
                   fill=int(60 + (7 - step) * 22))
    vd.ellipse([vx - h * 0.012, vy - h * 0.010, vx + h * 0.012, vy + h * 0.010], fill=20)
    volcano = np.asarray(volcano.filter(ImageFilter.GaussianBlur(3)), dtype=np.float32) / 255.0

    poles = smoothstep(0.88, 0.96, np.abs(lat) + (detail - 0.5) * 0.12)
    albedo = albedo * (1 - poles[..., None] * 0.92) + np.array([0.93, 0.94, 0.96]) * (poles[..., None] * 0.92)
    albedo = albedo * (1 - canyon[..., None] * 0.70) + np.array([0.26, 0.13, 0.085]) * (canyon[..., None] * 0.70)
    crater_rim = np.clip((craters - 0.06) * 2.2, 0, 1)
    albedo = albedo * (1.0 + crater_rim[..., None] * 0.14)

    heightmap = np.clip(0.5 + craters + volcano * 0.35 - canyon * 0.45
                        + fbm(h, w, 215, 5, 6) * 0.20, 0, 1)
    albedo = np.clip(albedo * (0.90 + 0.22 * detail[..., None]), 0, 1)

    data = {"albedo": albedo.astype(np.float16), "height": heightmap.astype(np.float16)}
    CACHE.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(cache, **data)
    return {key: value.astype(np.float32) for key, value in data.items()}


# --------------------------------------------------------------- saturn ---

def saturn_maps(w: int = 1536, h: int = 768) -> dict[str, np.ndarray]:
    cache = CACHE / f"saturn_{w}.npz"
    if cache.exists() and not REBUILD:
        data = np.load(cache)
        return {key: data[key].astype(np.float32) for key in ("albedo", "height")}

    lat = (0.5 - np.linspace(0, 1, h, dtype=np.float32)) * 2.0
    turbulence = fbm(h, w, 301, octaves=6, base=5)
    stretched = fbm(h, w, 303, octaves=5, base=3)
    profile = np.zeros(h, dtype=np.float32)
    for index in range(1, 26):
        profile += (0.42 / index) * np.sin(lat * math.pi * index * 1.4 + index * 0.7)
    profile = 0.5 + profile * 0.55
    bands = profile[:, None] * 0.75 + turbulence * 0.25
    bands = np.clip(bands + (stretched - 0.5) * 0.10, 0, 1)

    cream = np.array([0.86, 0.80, 0.66])
    sand = np.array([0.72, 0.62, 0.46])
    olive = np.array([0.52, 0.46, 0.34])
    albedo = cream * (0.55 + 0.55 * bands[..., None])
    albedo = albedo * (1 - smoothstep(0.55, 0.85, bands)[..., None] * 0.35) + \
        olive * (smoothstep(0.55, 0.85, bands)[..., None] * 0.35)
    albedo = albedo * (1 - smoothstep(0.25, 0.05, bands)[..., None] * 0.25) + \
        sand * (smoothstep(0.25, 0.05, bands)[..., None] * 0.25)
    # ciemniejsze polarne czapy
    pole = smoothstep(0.86, 0.99, np.abs(lat))[:, None, None]
    albedo = albedo * (1 - pole * 0.45) + np.array([0.42, 0.46, 0.48]) * (pole * 0.45)
    albedo = np.clip(albedo, 0, 1)

    data = {"albedo": albedo.astype(np.float16),
            "height": (bands * 0.35).astype(np.float16)}
    CACHE.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(cache, **data)
    return {key: value.astype(np.float32) for key, value in data.items()}


def ring_profile(size: int = 2048) -> np.ndarray:
    """Profil gęstości pierścieni Saturna jako funkcja promienia 0..1."""
    rng = np.random.default_rng(311)
    radius = np.linspace(0.0, 1.0, size, dtype=np.float32)
    density = np.zeros_like(radius)
    # C ring 0.46-0.58, B ring 0.60-0.78, Cassini 0.78-0.82, A ring 0.82-0.96
    regions = [(0.44, 0.56, 0.42), (0.57, 0.77, 1.0), (0.79, 0.815, 0.12),
               (0.82, 0.945, 0.72), (0.95, 0.975, 0.16)]
    for start, end, strength in regions:
        density += strength * smoothstep(start, start + 0.012, radius) * \
            (1 - smoothstep(end - 0.012, end, radius))
    # drobna struktura: prążki i fale gęstości
    for _ in range(24):
        centre = rng.uniform(0.45, 0.96)
        width = rng.uniform(0.002, 0.010)
        density *= 1.0 - rng.uniform(0.1, 0.45) * np.exp(-((radius - centre) / width) ** 2)
    wave = 0.08 * np.sin(radius * 260) * smoothstep(0.6, 0.95, radius)
    density = np.clip(density + wave * density, 0, 1)
    density *= smoothstep(0.42, 0.47, radius)
    return density.astype(np.float32)


def saturn_object(size: int = 760, planet_ratio: float = 0.46) -> Image.Image:
    maps = saturn_maps()
    planet_size = int(size * planet_ratio)
    planet = render_sphere(
        maps["albedo"], planet_size,
        height=maps["height"], bump=1.2,
        light=(-0.55, -0.30, 0.78), ambient=0.10, terminator=0.30,
        rim=0.30, rim_colour=(1.0, 0.92, 0.76), rim_power=2.4,
        atmo=0.16, atmo_colour=(1.0, 0.90, 0.72), atmo_spread=0.045,
    )

    big = size * 2
    canvas = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    tilt = -13.0
    ring = ring_profile(2048)

    band_w = int(planet_size * 2.0 * 2.35)
    # płaszczyznę pierścienia widzimy pod kątem, więc jej wysokość to
    # średnica * sin(kąt) — bez tego anulus miał złą proporcję i wyglądał
    # jak dwie deski po bokach planety
    tilt_rad = math.radians(-tilt)
    band_h = max(6, int(band_w * math.sin(tilt_rad)))
    nx = ((np.arange(band_w) + 0.5) / band_w * 2 - 1).astype(np.float32)
    ny = ((np.arange(band_h) + 0.5) / band_h * 2 - 1).astype(np.float32)
    NX, NY = np.meshgrid(nx, ny)
    RR = np.sqrt(NX ** 2 + NY ** 2)
    value = np.interp(RR, np.linspace(0, 1, 2048, dtype=np.float32), ring)
    shade = 0.55 + 0.55 * np.clip(1.0 - np.abs(NX + 0.35) * 0.8, 0.0, 1.0)
    ring_arr = np.zeros((band_h, band_w, 4), dtype=np.uint8)
    ring_arr[..., 0] = np.clip(238 * shade, 0, 255).astype(np.uint8)
    ring_arr[..., 1] = np.clip(224 * shade, 0, 255).astype(np.uint8)
    ring_arr[..., 2] = np.clip(198 * shade, 0, 255).astype(np.uint8)
    ring_arr[..., 3] = np.clip(value * 240, 0, 255).astype(np.uint8)
    layer = Image.fromarray(ring_arr, "RGBA").rotate(tilt, resample=Image.BICUBIC, expand=True)

    cx = cy = big / 2
    # cień planety na pierścieniach (po stronie przeciwnej do światła)
    mask_front = Image.new("L", layer.size, 0)
    md = ImageDraw.Draw(mask_front)
    md.polygon([(0, layer.height * 0.5), (layer.width, layer.height * 0.5 - 0.02 * layer.height),
                (layer.width, layer.height), (0, layer.height)], fill=255)
    front = layer.copy()
    front.putalpha(ImageChops.multiply(layer.getchannel("A"), mask_front))
    back = layer.copy()
    back.putalpha(ImageChops.multiply(layer.getchannel("A"),
                                      ImageChops.invert(mask_front)))

    canvas.alpha_composite(back, (int(cx - layer.width / 2), int(cy - layer.height / 2)))
    planet_layer = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    planet_layer.alpha_composite(planet, (int(cx - planet_size / 2), int(cy - planet_size / 2)))
    canvas = Image.alpha_composite(canvas, planet_layer)
    canvas.alpha_composite(front, (int(cx - layer.width / 2), int(cy - layer.height / 2)))
    return canvas.resize((size, size), Image.LANCZOS)


# ------------------------------------------------------------ obiekty fantazyjne ---

def galaxy_object(size: int = 760) -> Image.Image:
    big = size * 2
    rng = np.random.default_rng(401)
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    cx = cy = big / 2
    x = (xx - cx) / (big / 2)
    y = (yy - cy) / (big / 2)
    # dysk galaktyki pochylony i większy w kadrze — wcześniej był małym kleksem
    tilt = math.radians(-24)
    xr = x * math.cos(tilt) - y * math.sin(tilt)
    yr = x * math.sin(tilt) + y * math.cos(tilt)
    radius = np.sqrt(xr * xr + (yr * 2.15) ** 2) / 0.82
    angle = np.arctan2(yr, xr)

    img = np.zeros((big, big, 3), dtype=np.float32)
    arms = 2
    for arm in range(arms):
        phase = angle - arm * math.pi - radius * 3.6
        spiral = np.exp(-((np.mod(phase + math.pi, 2 * math.pi) - math.pi) ** 2) / 0.42)
        knot = 0.65 + 0.7 * np.sin(radius * 18 + arm * 2.0) ** 2
        density = spiral * np.exp(-radius * 2.6) * knot
        img += density[..., None] * np.array([0.62, 0.46, 0.95]) * 2.1
    core = np.exp(-(radius ** 2) / 0.010)
    img += core[..., None] * np.array([1.0, 0.90, 0.70]) * 2.2
    bulge = np.exp(-(radius ** 2) / 0.06) * 0.55
    img += bulge[..., None] * np.array([0.85, 0.70, 0.55])
    disc = np.exp(-radius * 3.0) * 0.45
    img += disc[..., None] * np.array([0.30, 0.26, 0.52])

    stars = rng.random((big, big)) > 0.9975
    star_energy = stars * (0.6 + rng.random((big, big)) * 2.4)
    img += star_energy[..., None] * np.array([1.0, 0.96, 0.90])

    pink = rng.random((big, big)) > 0.9985
    img += (pink * 1.6)[..., None] * np.array([1.0, 0.42, 0.62])

    img = np.clip(img, 0, 2.4)
    img = img / (1.0 + img * 0.30)
    out = np.zeros((big, big, 4), dtype=np.float32)
    out[..., :3] = np.clip(img, 0, 1)
    out[..., 3] = np.clip(img.mean(-1) * 2.2, 0, 1)
    return Image.fromarray((out * 255).astype(np.uint8), "RGBA").resize((size, size), Image.LANCZOS)


def quasar_object(size: int = 760) -> Image.Image:
    big = size * 2
    rng = np.random.default_rng(501)
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    cx = cy = big / 2
    x = (xx - cx) / (big / 2) * 1.55  # dysk musi zmieścić się w kadrze
    y = (yy - cy) / (big / 2)
    r = np.sqrt(x * x + y * y)

    img = np.zeros((big, big, 3), dtype=np.float32)
    # dysk akrecyjny: cienki, wygięty, gorący przy centrum
    bend = y - 0.22 * x * x
    disc = np.exp(-((np.abs(bend) * 11.0) ** 2)) * np.exp(-(np.abs(x) * 1.35) ** 2)
    img += disc[..., None] * np.array([1.0, 0.80, 0.52]) * 1.5
    hot = np.exp(-((np.abs(bend) * 26.0) ** 2)) * np.exp(-(np.abs(x) * 3.2) ** 2)
    img += hot[..., None] * np.array([1.0, 0.95, 0.85]) * 1.2
    core = np.exp(-(r ** 2) / 0.0022) * 2.6
    img += core[..., None] * np.array([1.0, 0.97, 0.90])

    # dżety: wiązki plazmy z węzłami (knots) i płatami na końcach
    for sign in (-1, 1):
        for step in range(30):
            t = step / 29
            jy = sign * (0.10 + t * 1.15)
            width = 0.034 - t * 0.020
            knot = 1.0 + 1.4 * math.exp(-((t - 0.35) / 0.06) ** 2) + \
                0.9 * math.exp(-((t - 0.68) / 0.05) ** 2)
            blob = np.exp(-((x + 0.05 * t) ** 2) / (width ** 2) -
                          ((y - jy) ** 2) / (width * 2.4) ** 2)
            img += (blob * 0.5 * knot)[..., None] * np.array([0.62, 0.84, 1.0])
        lobe = np.exp(-((x) ** 2) / 0.055 - ((y - sign * 1.18) ** 2) / 0.030)
        img += (lobe * 0.55)[..., None] * np.array([0.42, 0.66, 1.0])

    noise = rng.random((big, big)).astype(np.float32)
    img += (noise > 0.9990)[..., None] * 0.8
    img = np.clip(img, 0, 2.2)
    img = img / (1.0 + img * 0.35)
    out = np.zeros((big, big, 4), dtype=np.float32)
    out[..., :3] = np.clip(img, 0, 1)
    out[..., 3] = np.clip(img.max(-1) * 2.4, 0, 1)
    return Image.fromarray((out * 255).astype(np.uint8), "RGBA").resize((size, size), Image.LANCZOS)


def void_object(size: int = 760) -> Image.Image:
    big = size * 2
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    cx = cy = big / 2
    x = (xx - cx) / (big / 2)
    y = (yy - cy) / (big / 2)
    r = np.sqrt(x * x + y * y)

    img = np.zeros((big, big, 3), dtype=np.float32)
    # włókna materii, ciemna tarcza i zimna obwódka: Pustka ma być czytelna,
    # ale wciąż prawie pozbawiona światła
    fil = fbm(big, big, 601, octaves=6, base=5)
    fil = smoothstep(0.52, 0.82, fil)
    img += fil[..., None] * np.array([0.10, 0.36, 0.28]) * 0.85
    img *= np.exp(-(r ** 2) / 1.6)[..., None]
    disc = 1.0 - smoothstep(0.30, 0.33, r)
    img *= (1.0 - disc[..., None] * 0.92)
    rim = np.exp(-((r - 0.325) / 0.018) ** 2) * 0.45
    img += rim[..., None] * np.array([0.22, 0.72, 0.54])
    anomaly = np.exp(-((np.abs(x) * 16) ** 2) - (np.abs(y) * 2.2) ** 2) * 0.16
    img += anomaly[..., None] * np.array([0.16, 0.62, 0.46])

    rng = np.random.default_rng(603)
    stars = rng.random((big, big)) > 0.99965
    img += stars[..., None] * 0.7
    img = np.clip(img, 0, 1.0)
    out = np.zeros((big, big, 4), dtype=np.float32)
    out[..., :3] = img
    out[..., 3] = np.clip(img.max(-1) * 3.4, 0, 1)
    return Image.fromarray((out * 255).astype(np.uint8), "RGBA").resize((size, size), Image.LANCZOS)


def singularity_object(size: int = 760) -> Image.Image:
    big = size * 2
    rng = np.random.default_rng(701)
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    cx = cy = big / 2
    x = (xx - cx) / (big / 2)
    y = (yy - cy) / (big / 2)
    r = np.sqrt(x * x + y * y) + 1e-5
    angle = np.arctan2(y, x)

    # soczewkowanie: przesunięcie promienia ku centrum (r' = r - rs²/r)
    rs = 0.36
    warped_r = np.clip(r - (rs ** 2) / np.maximum(r, 0.05), 0.001, 3.0)
    sx = np.clip((cx + np.cos(angle) * warped_r * big / 2), 0, big - 1).astype(np.int32)
    sy = np.clip((cy + np.sin(angle) * warped_r * big / 2), 0, big - 1).astype(np.int32)

    stars = (rng.random((big, big)) > 0.9988).astype(np.float32)
    stars *= 0.5 + rng.random((big, big))
    stars = np.array(Image.fromarray((np.clip(stars, 0, 1) * 255).astype(np.uint8), "L")
                     .filter(ImageFilter.GaussianBlur(0.6)), dtype=np.float32) / 255.0
    lensed = stars[sy, sx]
    streak = lensed * (1.0 + 5.0 * np.exp(-((r - rs) ** 2) / 0.006))
    img = np.zeros((big, big, 3), dtype=np.float32)
    img += streak[..., None] * np.array([1.0, 0.92, 0.72]) * 1.6
    # pierścień fotonowy i rozciągnięte łuki materii wokół horyzontu
    arcs = Image.new("RGB", (big, big), (0, 0, 0))
    ad = ImageDraw.Draw(arcs)
    for step in range(5):
        rr = (rs + 0.012 + step * 0.022) * big / 2
        ad.arc([cx - rr, cy - rr * 0.30, cx + rr, cy + rr * 0.30],
               200 - step * 6, 340 + step * 6,
               fill=tuple(int(210 * (1 - step * 0.16)) for _ in range(3)), width=3)
    img += np.asarray(arcs.filter(ImageFilter.GaussianBlur(2.0)), dtype=np.float32) / 255.0
    halo = np.exp(-((r - rs) ** 2) / 0.0075) * 0.95
    img += halo[..., None] * np.array([1.0, 0.58, 0.24])
    outer = np.exp(-((r - rs * 2.4) ** 2) / 0.02) * 0.18
    img += outer[..., None] * np.array([0.55, 0.30, 0.85])
    shadow = 1.0 - smoothstep(rs * 0.55, rs * 0.98, r)
    img *= shadow[..., None]
    img = np.clip(img, 0, 1.2)
    out = np.zeros((big, big, 4), dtype=np.float32)
    out[..., :3] = np.clip(img, 0, 1)
    out[..., 3] = np.clip(img.max(-1) * 3.0, 0, 1)
    return Image.fromarray((out * 255).astype(np.uint8), "RGBA").resize((size, size), Image.LANCZOS)


def dream_object(size: int = 760) -> Image.Image:
    maps = dream_maps()
    return render_sphere(
        maps["albedo"], size, height=maps["height"], bump=2.2,
        light=(-0.50, -0.42, 0.75), ambient=0.10, terminator=0.28,
        rim=0.45, rim_colour=(0.90, 0.68, 1.0), rim_power=3.0,
        atmo=0.38, atmo_colour=(0.80, 0.58, 1.0), atmo_spread=0.07,
        spec=0.18, spec_mask=maps["spec"],
    )


def dream_maps(w: int = 1280, h: int = 640) -> dict[str, np.ndarray]:
    cache = CACHE / f"dream_{w}.npz"
    if cache.exists() and not REBUILD:
        data = np.load(cache)
        return {key: data[key].astype(np.float32) for key in ("albedo", "height", "spec")}
    base = fbm(h, w, 801, octaves=6, base=4)
    swirl = warp(base, fbm(h, w, 803, 4, 5), fbm(h, w, 805, 4, 5), 0.05)
    veins = fbm(h, w, 807, octaves=6, base=3, ridged=True)
    bands = 0.5 + 0.5 * np.sin(np.linspace(0, math.pi * 5, h, dtype=np.float32))[:, None]
    tone = np.clip(swirl * 0.65 + bands * 0.35, 0, 1)

    lavender = np.array([0.34, 0.24, 0.52])
    pink = np.array([0.62, 0.38, 0.56])
    mint = np.array([0.72, 0.95, 0.86])
    albedo = lavender * (1 - tone[..., None]) + pink * tone[..., None]
    glow = smoothstep(0.62, 0.92, veins)
    albedo = albedo * (1 - glow[..., None] * 0.75) + mint * (glow[..., None] * 0.75)
    data = {"albedo": albedo.astype(np.float16),
            "height": np.clip(veins * 0.7 + base * 0.3, 0, 1).astype(np.float16),
            "spec": (glow * 0.8).astype(np.float16)}
    CACHE.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(cache, **data)
    return {key: value.astype(np.float32) for key, value in data.items()}


# -------------------------------------------------------------- ziemia/ksiezyc ---

def earth_object(size: int = 760, spin: float = 0.16) -> Image.Image:
    maps = earth_maps()
    sphere = render_sphere(
        maps["albedo"], size, height=maps["height"], bump=3.2,
        light=(-0.52, -0.30, 0.80), ambient=0.045, terminator=0.16,
        spec=0.55, spec_mask=maps["spec"],
        clouds=maps["clouds"], cloud_lift=0.004,
        night=maps["night"],
        rim=0.55, rim_colour=(0.32, 0.55, 1.0), rim_power=2.6,
        atmo=0.95, atmo_colour=(0.28, 0.50, 1.0), atmo_spread=0.055,
        spin=spin,
    )
    return sphere


def moon_object(size: int = 760) -> Image.Image:
    maps = moon_maps()
    return render_sphere(
        maps["albedo"], size, height=maps["height"], bump=6.0,
        light=(-0.48, -0.32, 0.80), ambient=0.035, terminator=0.10,
        rim=0.18, rim_colour=(0.85, 0.86, 0.95), rim_power=4.0,
        atmo=0.05, atmo_colour=(0.7, 0.72, 0.8), atmo_spread=0.03,
    )


def mars_object(size: int = 760) -> Image.Image:
    maps = mars_maps()
    return render_sphere(
        maps["albedo"], size, height=maps["height"], bump=3.4,
        light=(-0.52, -0.28, 0.80), ambient=0.05, terminator=0.14,
        rim=0.35, rim_colour=(1.0, 0.62, 0.36), rim_power=3.0,
        atmo=0.42, atmo_colour=(0.92, 0.46, 0.24), atmo_spread=0.05,
        spec=0.05, spec_mask=np.zeros_like(maps["height"]) + 0.2,
    )


HEROES = {
    "earth": earth_object,
    "moon": moon_object,
    "mars": mars_object,
    "saturn": saturn_object,
    "galaxy": galaxy_object,
    "quasar": quasar_object,
    "void": void_object,
    "singularity": singularity_object,
    "dream": dream_object,
}


def hero_v2(world: str, size: int = 760) -> Image.Image:
    if world == "aurum":
        from _space_scenes import aurum_hero  # styl złotych formacji z poprzedniej rundy
        return aurum_hero(size)
    return HEROES[world](size)


WORLD_INFO = {
    "earth": ("Ziemia", "Kontynenty, oceany, chmury i cywilizacja.", "×1"),
    "moon": ("Księżyc", "Srebrny pył i cisza kraterów.", "×3"),
    "mars": ("Mars", "Rdzewiejące kaniony i czerwony pył.", "×12"),
    "saturn": ("Saturn", "Pierścienie z lodu i światła.", "×7"),
    "galaxy": ("Galaktyka", "Miliony gwiazd w ramionach.", "×30"),
    "quasar": ("Kwazar", "Więcej światła niż w galaktyce.", "×45"),
    "void": ("Pustka", "Granice mapy. Cisza i mrok.", "×75"),
    "singularity": ("Osobliwość", "Światło nie ma dokąd uciec.", "×75"),
    "dream": ("Sen", "Monety z mgły i wspomnień.", "×110"),
    "aurum": ("Aurumfall", "Ostatni świat — spada samo złoto.", "×160"),
}
ORDER = ["earth", "moon", "mars", "saturn", "galaxy",
         "quasar", "void", "singularity", "dream", "aurum"]


def _font(name: str, size: int):
    from PIL import ImageFont
    return ImageFont.truetype(str(FONTS / name), size)


def sheet(path: Path, worlds: list[str], cell: int = 300, cols: int = 5) -> None:
    pad = 14
    label_h = 62
    rows = math.ceil(len(worlds) / cols)
    width = cols * (cell + pad) + pad
    height = rows * (cell + label_h + pad) + pad
    sheet_img = Image.new("RGB", (width, height), (9, 11, 16))
    for index, world in enumerate(worlds):
        col, row = index % cols, index // cols
        x = pad + col * (cell + pad)
        y = pad + row * (cell + label_h + pad)
        art = hero_v2(world, cell * 2)
        panel = Image.new("RGBA", (cell, cell), (5, 6, 9, 255))
        panel.alpha_composite(art.resize((cell, cell), Image.LANCZOS))
        sheet_img.paste(panel.convert("RGB"), (x, y))
        draw = ImageDraw.Draw(sheet_img)
        name, desc, mult = WORLD_INFO[world]
        draw.text((x, y + cell + 8), f"{index + 1:02d}  {name}", font=_font("Inter-SemiBold.ttf", 19),
                  fill=(240, 238, 232))
        draw.text((x, y + cell + 32), desc, font=_font("Inter-Regular.ttf", 13),
                  fill=(140, 152, 170))
        draw.text((x + cell - 4, y + cell + 8), mult, font=_font("IBMPlexMono-SemiBold.ttf", 14),
                  fill=(210, 176, 96), anchor="ra")
    sheet_img.save(path)
    print(f"-> {path.name} {sheet_img.size}")


if __name__ == "__main__":
    import sys

    CACHE.mkdir(parents=True, exist_ok=True)
    SHOTS.mkdir(parents=True, exist_ok=True)
    cmd = sys.argv[1] if len(sys.argv) > 1 else "planets"
    if cmd in ("planets", "all"):
        sheet(SHOTS / "v2_planets.png", ORDER)
    if cmd in ("probe", "all"):
        for world in ("earth", "moon", "mars", "saturn"):
            art = hero_v2(world, 700)
            scene = Image.new("RGB", (760, 760), (8, 9, 12))
            scene.paste(art, (30, 30), art)
            scene.save(SHOTS / f"v2_{world}.png")
            print("->", world)
