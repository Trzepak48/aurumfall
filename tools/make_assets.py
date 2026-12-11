"""Generator grafik Aurumfall.

Narzędzie deweloperskie (nie jest częścią gry): tworzy ostre tła światów
w wysokiej rozdzielczości oraz emblemat w nagłówku. Wymaga Pillow + numpy.

    python tools/make_assets.py            # wszystko
    python tools/make_assets.py logo       # tylko emblemat
    python tools/make_assets.py bg         # tylko tła
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
W, H = 2880, 1920

# generator światów (mapy 8K, pola gęstości) leży w tools/spacegen
sys.path.insert(0, str(Path(__file__).resolve().parent))
from spacegen import WORLDS as SPACE_WORLDS  # noqa: E402
from spacegen import hero as space_hero  # noqa: E402


# ------------------------------------------------------------------ szum ---


def _smooth_noise(width: int, height: int, cells: int, rng: np.random.Generator) -> np.ndarray:
    """Miękki szum: losowa siatka rozciągnięta bikubicznie do pełnego rozmiaru."""
    small = rng.random((max(2, cells), max(2, int(cells * height / width)))).astype(np.float32)
    img = Image.fromarray((small * 255).astype(np.uint8), "L")
    img = img.resize((width, height), Image.BICUBIC)
    return np.asarray(img, dtype=np.float32) / 255.0


def fbm(width: int, height: int, octaves: int, rng: np.random.Generator, base: int = 3) -> np.ndarray:
    total = np.zeros((height, width), dtype=np.float32)
    amplitude = 0.5
    norm = 0.0
    for index in range(octaves):
        total += amplitude * _smooth_noise(width, height, base * (2**index), rng)
        norm += amplitude
        amplitude *= 0.52
    return total / norm


def rgb(*values: int) -> np.ndarray:
    return np.array(values, dtype=np.float32) / 255.0


# ------------------------------------------------------------------- tła ---


def _stars(width: int, height: int, count: int, rng: np.random.Generator) -> np.ndarray:
    """Warstwa gwiazd z poświatą - rysowana w rozmiarze 1/2 i powiększana.

    Gwiazdy są drobne i stonowane: tło ma być głęboką przestrzenią, a nie
    deszcz białych kropek, który przykrywa planety.
    """
    count = max(60, int(count * 0.72))
    layer = Image.new("L", (width // 2, height // 2), 0)
    draw = ImageDraw.Draw(layer)
    xs = rng.integers(0, width // 2 - 1, count)
    ys = rng.integers(0, height // 2 - 1, count)
    bright = rng.random(count)
    for x, y, b in zip(xs.tolist(), ys.tolist(), bright.tolist(), strict=False):
        radius = 0.22 + 0.78 * b**4
        draw.ellipse(
            (x - radius, y - radius, x + radius, y + radius),
            fill=int(60 + 150 * b),
        )
    # pojedyncze jaśniejsze gwiazdy z delikatną krzyżową poświatą
    for _ in range(max(2, count // 340)):
        x = int(rng.integers(8, width // 2 - 8))
        y = int(rng.integers(8, height // 2 - 8))
        length = int(rng.integers(2, 5))
        draw.line((x - length, y, x + length, y), fill=145, width=1)
        draw.line((x, y - length, x, y + length), fill=145, width=1)
    layer = layer.filter(ImageFilter.GaussianBlur(0.35))
    layer = layer.resize((width, height), Image.BICUBIC)
    return np.asarray(layer, dtype=np.float32) / 255.0


def _planet(
    width: int,
    height: int,
    cx: float,
    cy: float,
    radius: float,
    light: tuple[np.ndarray, np.ndarray],
    rng: np.random.Generator,
) -> tuple[np.ndarray, np.ndarray]:
    """Kula z cieniowaniem i poświatą. Zwraca (kolor, maska)."""
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    dx = (xx - cx) / radius
    dy = (yy - cy) / radius
    dist = np.sqrt(dx * dx + dy * dy)
    inside = dist <= 1.0
    # normalna kuli + miękkie światło z lewej-góry
    nz = np.sqrt(np.clip(1.0 - dist * dist, 0.0, 1.0))
    lx, ly, lz = -0.55, -0.45, 0.70
    lambert = np.clip(dx * lx + dy * ly + nz * lz, 0.0, 1.0)
    shade = (0.10 + 0.95 * lambert**1.25) * inside
    # pasy chmur i plamy na powierzchni, rzutowane na kulę
    bands = fbm(width, height, 5, rng, base=2) - 0.5
    streak = 0.5 + 0.5 * np.sin(dy * 16.0 + bands * 6.0)
    shade *= 0.82 + 0.30 * streak
    mottle = fbm(width, height, 6, rng, base=5)
    shade *= 0.88 + 0.26 * mottle
    # jaśniejsza krawędź od strony światła
    shade *= 1.0 + 0.18 * np.clip(-dx * 0.8 - dy * 0.6, 0.0, 1.0) * inside

    color = light[0][None, None, :] * shade[..., None]
    color += light[1][None, None, :] * (0.10 * nz[..., None] * inside[..., None])
    glow = np.exp(-np.clip(dist - 1.0, 0, None) * 9.0) * (dist > 0.98) * 0.35
    mask = np.clip(inside.astype(np.float32) + glow, 0.0, 1.0)
    return color, mask


def _rings(width: int, height: int, cx: float, cy: float, radius: float) -> np.ndarray:
    """Pierścienie Saturna: ciągła tarcza z przerwą Cassiniego, nie cztery cienkie kreski."""
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    dx = (xx - cx) / radius
    dy = (yy - cy) / (radius * 0.30)
    dist = np.sqrt(dx * dx + dy * dy)
    band = np.zeros_like(dist)
    # gęsty pierścień wewnętrzny
    band += (
        np.clip((dist - 1.10) * 26.0, 0, 1)
        * np.clip((1.42 - dist) * 22.0, 0, 1)
        * 0.78
    )
    # przerwa Cassiniego (1.42–1.50) zostaje ciemna, potem rzadszy pierścień zewnętrzny
    band += (
        np.clip((dist - 1.50) * 22.0, 0, 1)
        * np.clip((1.76 - dist) * 14.0, 0, 1)
        * 0.42
    )
    band += np.exp(-((dist - 1.82) ** 2) / 0.012) * 0.12
    # drobne prążki w tarczy
    band *= 0.86 + 0.14 * np.sin(dist * 58.0)
    return np.clip(band, 0.0, 1.0)


def _glow_blob(width: int, height: int, cx: float, cy: float, radius: float, strength: float) -> np.ndarray:
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / radius
    return (np.exp(-dist * dist * 2.2) * strength).astype(np.float32)


def _bloom(layer: np.ndarray, radius: float) -> np.ndarray:
    """Rozmyta kopia warstwy — daje gwiazdom miękką poświatę zamiast kropek."""
    img = Image.fromarray((np.clip(layer, 0.0, 1.0) * 255.0).astype(np.uint8), "L")
    img = img.filter(ImageFilter.GaussianBlur(radius))
    return np.asarray(img, dtype=np.float32) / 255.0


# Kompozycja kadru: każdy świat ma własny, duży obiekt w tle.
# pos = (x, y) w ułamkach kadru, size = średnica w ułamkach wysokości.
HEROES: dict[str, dict] = {
    "earth": {"pos": (0.880, 0.520), "size": 0.500, "blur": 1.5,
              "glow": (0.32, 0.58, 0.95, 0.55)},
    "moon": {"pos": (0.085, 0.470), "size": 0.420, "blur": 1.1,
             "glow": (0.70, 0.74, 0.88, 0.32)},
    "mars": {"pos": (0.095, 0.500), "size": 0.430, "blur": 1.0, "gain": 1.18,
             "glow": (0.95, 0.46, 0.26, 0.45)},
    "saturn": {"pos": (0.880, 0.500), "size": 0.470, "blur": 1.1, "gain": 1.12,
               "glow": (0.88, 0.82, 0.64, 0.38)},
    "galaxy": {"pos": (0.175, 0.430), "size": 0.500, "blur": 0.7, "gain": 1.25,
               "glow": (0.62, 0.46, 0.95, 0.50)},
    "nebula": {"pos": (0.860, 0.500), "size": 0.420, "blur": 1.3, "gain": 1.18,
               "glow": (0.32, 0.82, 0.75, 0.48)},
    "quasar": {"pos": (0.860, 0.450), "size": 0.460, "blur": 0.8,
               "glow": (0.58, 0.75, 1.0, 0.30)},
    "void": {"pos": (0.115, 0.550), "size": 0.380, "blur": 1.0, "gain": 1.30,
             "glow": (0.36, 0.78, 0.52, 0.34)},
    "singularity": {"pos": (0.860, 0.500), "size": 0.440, "blur": 0.8,
                    "glow": (1.0, 0.80, 0.40, 0.52)},
    "dream": {"pos": (0.120, 0.470), "size": 0.400, "blur": 1.3, "gain": 1.22,
              "glow": (0.72, 0.60, 1.0, 0.46)},
    "aurum": {"pos": (0.865, 0.500), "size": 0.460, "blur": 1.1, "gain": 1.30,
              "glow": (1.0, 0.78, 0.32, 0.52)},
}

# Mniejsze ciała nieba: księżyce, bliźniacze galaktyki i odległe światy.
# (plik, x, y, średnica w ułamkach wysokości, krycie, rozmycie)
SKY_MATES: dict[str, tuple[tuple[str, float, float, float, float, float], ...]] = {
    "earth": (("planet_moon.png", 0.620, 0.205, 0.032, 0.92, 0.4),),
    "moon": (("planet_earth.png", 0.840, 0.220, 0.072, 0.96, 0.5),),
    "mars": (
        ("planet_moon.png", 0.300, 0.190, 0.011, 0.70, 0.3),
        ("planet_moon.png", 0.690, 0.235, 0.007, 0.55, 0.3),
    ),
    "saturn": (("planet_moon.png", 0.700, 0.200, 0.026, 0.72, 0.4),),
    "galaxy": (("planet_galaxy.png", 0.780, 0.205, 0.062, 0.52, 1.2),),
    "void": (("planet_galaxy.png", 0.820, 0.200, 0.040, 0.34, 1.1),),
    "dream": (("planet_moon.png", 0.740, 0.205, 0.028, 0.55, 0.9),),
}


def _asset_sprite(name: str, diameter: int, blur: float) -> np.ndarray | None:
    """Gotowa grafika obiektu jako sprite RGBA w docelowej wielkości."""
    path = ASSETS / name
    if not path.is_file():
        return None
    art = Image.open(path).convert("RGBA")
    art = art.resize((max(8, diameter), max(8, diameter)), Image.LANCZOS)
    if blur > 0.0:
        art = art.filter(ImageFilter.GaussianBlur(blur))
    return np.asarray(art, dtype=np.float32) / 255.0


def _paint_sprite(
    image: np.ndarray, sprite: np.ndarray, cx: float, cy: float, alpha: float = 1.0
) -> None:
    """Wkleja sprite z przezroczystością, obcinając to, co poza kadrem."""
    height, width = image.shape[:2]
    diameter = sprite.shape[0]
    x0 = int(round(cx - diameter / 2.0))
    y0 = int(round(cy - diameter / 2.0))
    dx0, dy0 = max(0, x0), max(0, y0)
    dx1, dy1 = min(width, x0 + diameter), min(height, y0 + diameter)
    if dx1 <= dx0 or dy1 <= dy0:
        return
    sx0, sy0 = dx0 - x0, dy0 - y0
    sx1, sy1 = sx0 + (dx1 - dx0), sy0 + (dy1 - dy0)
    part = sprite[sy0:sy1, sx0:sx1]
    cover = part[..., 3:4] * alpha
    image[dy0:dy1, dx0:dx1] = (
        image[dy0:dy1, dx0:dx1] * (1.0 - cover) + part[..., :3] * cover
    )


def _paint_hero(
    image: np.ndarray, world: str, palette: dict, rng: np.random.Generator
) -> None:
    """Duży obiekt świata w kadrze: planeta, galaktyka, kwazar albo czarna dziura."""
    spec = HEROES.get(world)
    if spec is None:
        return
    cx, cy = spec["pos"]
    diameter = max(48, int(spec["size"] * H))
    sprite = _asset_sprite(f"planet_{world}.png", diameter, spec.get("blur", 1.0))
    if sprite is None:
        # brak pliku: awaryjnie rysujemy prostą kulę, żeby tło nie było puste
        if palette.get("planet"):
            _cx, _cy, radius, light, emissive = palette["planet"]
            color, mask = _planet(
                W, H, cx * W, cy * H, diameter * 0.5, (light, emissive), rng
            )
            image *= 1.0 - mask[..., None] * 0.90
            image += color * 0.78
        return
    glow_r, glow_g, glow_b, glow_gain = spec.get("glow", (1.0, 1.0, 1.0, 0.0))
    if glow_gain > 0.0:
        # poświata wokół obiektu: atmosfera i rozproszone światło w próżni
        bloom = _glow_blob(W, H, cx * W, cy * H, diameter * 0.56, glow_gain)
        image += np.array((glow_r, glow_g, glow_b), np.float32)[None, None, :] * (
            bloom[..., None]
        )
    gain = spec.get("gain", 1.0)
    if gain != 1.0:
        sprite = sprite.copy()
        sprite[..., :3] = np.clip(sprite[..., :3] * gain + (gain - 1.0) * 0.05, 0.0, 1.0)
    _paint_sprite(image, sprite, cx * W, cy * H, spec.get("alpha", 0.96))


def _paint_sky_mates(image: np.ndarray, world: str) -> None:
    """Drugi plan: księżyce i odległe obiekty, które budują głębię kadru."""
    for name, fx, fy, size, alpha, blur in SKY_MATES.get(world, ()):
        diameter = max(6, int(size * H))
        sprite = _asset_sprite(name, diameter, blur)
        if sprite is not None:
            # małe ciała są jaśniejsze, żeby nie znikały jako ciemne plamki
            sprite = sprite.copy()
            sprite[..., :3] = np.clip(sprite[..., :3] * 1.35 + 0.03, 0.0, 1.0)
            _paint_sprite(image, sprite, fx * W, fy * H, alpha)


def build_background(world: str, palette: dict) -> np.ndarray:
    rng = np.random.default_rng(abs(hash(world)) % 2**32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    ny = yy / H
    nx = xx / W

    top = np.array(palette["top"], dtype=np.float32) / 255.0
    bottom = np.array(palette["bottom"], dtype=np.float32) / 255.0
    ramp = (0.5 + 0.5 * np.cos((ny * 0.9 + 0.15) * math.pi))[..., None]
    image = bottom * (1 - ramp) + top * ramp

    accent = np.array(palette["accent"], dtype=np.float32) / 255.0
    accent2 = np.array(palette["accent2"], dtype=np.float32) / 255.0

    # zasłona zorzy: szeroka, falująca wstęga światła w górnej części kadru
    veil = fbm(W, H, 4, rng, base=2)
    wave = (
        0.30
        + 0.14 * np.sin(nx * 3.2 + 0.8)
        + 0.06 * np.sin(nx * 7.4 - 1.9)
        + 0.10 * (veil - 0.5)
    )
    band = np.exp(-((ny - wave) ** 2) / (2 * 0.075**2))
    ridge = np.clip((veil - 0.40) * 2.4, 0.0, 1.0) ** 1.4
    image += accent[None, None, :] * (
        band * ridge * palette.get("aurora_gain", 0.16)
    )[..., None]

    # mgławice: dwie warstwy szumu w kolorach akcentu. Wyższa częstotliwość
    # siatki rozbija chmury na strzępy — bez dużych, prostokątnych płatów.
    for color, gain, scale in (
        (accent, palette["accent_gain"], 8),
        (accent2, palette["accent2_gain"], 15),
    ):
        clouds = fbm(W, H, 6, rng, base=scale)
        clouds = np.clip((clouds - 0.46) * 2.4, 0.0, 1.0) ** 1.45
        image += color[None, None, :] * (clouds * gain * 0.85)[..., None]

    # włókna: drobny szum tylko tam, gdzie mgławica jest gęsta
    thread = fbm(W, H, 4, rng, base=13)
    thread = np.clip((thread - 0.54) * 3.2, 0.0, 1.0)
    image += accent2[None, None, :] * (
        thread * np.clip((veil - 0.42) * 2.2, 0.0, 1.0) * 0.06
    )[..., None]

    if "glow" in palette:
        gx, gy, gr, gs, gc = palette["glow"]
        image += np.array(gc, dtype=np.float32)[None, None, :] / 255.0 * _glow_blob(
            W, H, gx * W, gy * H, gr * W, gs
        )[..., None]

    # światło od horyzontu: dolna krawędź kadru nie jest już martwa
    image += accent[None, None, :] * _glow_blob(
        W, H, W * 0.5, H * 1.05, W * 0.62, palette.get("horizon", 0.16)
    )[..., None]

    # gwiazdy leżą pod planetą - kula musi je zasłaniać
    stars = _stars(W, H, palette.get("stars", 900), rng)
    tint = np.array(palette.get("star_tint", [255, 245, 225]), dtype=np.float32) / 255.0
    image += tint[None, None, :] * (stars * palette.get("star_gain", 0.85) * 0.72)[..., None]
    # druga, chłodniejsza warstwa gwiazd + poświata wokół najjaśniejszych
    dust = _stars(W, H, int(palette.get("stars", 900) * 0.32), rng)
    tint2 = np.array(palette.get("star_tint2", [186, 210, 255]), dtype=np.float32) / 255.0
    image += tint2[None, None, :] * (dust * 0.38)[..., None]
    image += tint[None, None, :] * (_bloom(stars, 5.0) * 0.22)[..., None]

    # Najpierw to, co leży za planetą (słońce, dżety, mgła), potem duży obiekt
    # świata, a na końcu plan pierwszy: grunt, wydmy, wyspy i pył.
    _apply_props(image, rng, world, palette, front=False)
    _paint_hero(image, world, palette, rng)
    _paint_sky_mates(image, world)
    _apply_props(image, rng, world, palette, front=True)

    # winieta
    radial = np.sqrt(((nx - 0.5) * 1.15) ** 2 + ((ny - 0.5) * 0.95) ** 2)
    vignette = np.clip(1.0 - 1.35 * radial**2, palette.get("min_light", 0.25), 1.0)
    image *= vignette[..., None]
    # Bez ziarna: szum w każdym pikselu sześciokrotnie powiększał pliki PNG,
    # a gradienty i tak są gładkie po resize z 2880 px.

    image = np.clip(image, 0.0, 1.0)
    out = Image.fromarray((image * 255.0 + 0.5).astype(np.uint8), "RGB")
    out = out.filter(ImageFilter.UnsharpMask(radius=1.6, percent=115, threshold=2))
    return out


PALETTES: dict[str, dict] = {
    "earth": {
        "top": (10, 22, 44), "bottom": (3, 7, 16),
        "accent": (70, 130, 190), "accent_gain": 0.30, "accent2": (210, 160, 70), "accent2_gain": 0.16,
        "planet": (0.12, 0.80, 0.26, rgb(190, 225, 255), rgb(40, 110, 190)),
        "stars": 1100, "star_gain": 0.85,
    },
    "moon": {
        "top": (16, 20, 30), "bottom": (4, 6, 10),
        "accent": (120, 140, 180), "accent_gain": 0.22, "accent2": (200, 210, 235), "accent2_gain": 0.10,
        "planet": (0.10, 0.30, 0.22, rgb(225, 232, 245), rgb(90, 100, 125)),
        "stars": 1300, "star_gain": 0.95, "star_tint": (235, 240, 255),
    },
    "mars": {
        "top": (38, 14, 12), "bottom": (8, 4, 5),
        "accent": (190, 90, 45), "accent_gain": 0.30, "accent2": (240, 160, 90), "accent2_gain": 0.14,
        "planet": (0.14, 0.66, 0.28, rgb(255, 190, 140), rgb(150, 60, 30)),
        "stars": 900, "star_gain": 0.8, "star_tint": (255, 220, 190),
    },
    "saturn": {
        "top": (14, 26, 52), "bottom": (4, 7, 16),
        "accent": (90, 140, 210), "accent_gain": 0.26, "accent2": (190, 220, 255), "accent2_gain": 0.14,
        "planet": (0.10, 0.70, 0.12, rgb(235, 220, 180), rgb(120, 140, 190)),
        "rings": (0.10, 0.70, 0.12),
        "stars": 1000, "star_gain": 0.85, "star_tint": (225, 240, 255),
    },
    "galaxy": {
        "top": (24, 18, 52), "bottom": (6, 5, 16),
        "accent": (130, 90, 220), "accent_gain": 0.07, "accent2": (220, 150, 255), "accent2_gain": 0.03,
        "glow": (0.78, 0.28, 0.42, 0.32, (200, 150, 255)),
        "mist_gain": 0.05,
        "stars": 1500, "star_gain": 0.9, "star_tint": (235, 220, 255),
    },
    "nebula": {
        "top": (10, 34, 44), "bottom": (3, 9, 14),
        "accent": (70, 210, 195), "accent_gain": 0.08, "accent2": (200, 120, 240), "accent2_gain": 0.03,
        "glow": (0.30, 0.42, 0.30, 0.26, (120, 240, 220)),
        "stars": 1400, "star_gain": 0.9, "star_tint": (215, 255, 250),
    },
    "quasar": {
        "top": (18, 26, 56), "bottom": (5, 7, 18),
        "accent": (110, 160, 255), "accent_gain": 0.06, "accent2": (235, 245, 255), "accent2_gain": 0.03,
        "glow": (0.5, 0.5, 0.26, 0.55, (200, 225, 255)),
        "mist_gain": 0.05,
        "stars": 1600, "star_gain": 1.0, "star_tint": (235, 245, 255),
    },
    "void": {
        "top": (8, 14, 16), "bottom": (2, 4, 5),
        "accent": (50, 160, 90), "accent_gain": 0.05, "accent2": (120, 255, 170), "accent2_gain": 0.02,
        "mist_gain": 0.03,
        "stars": 700, "star_gain": 0.75, "star_tint": (200, 255, 220), "min_light": 0.15,
    },
    "singularity": {
        "top": (46, 34, 8), "bottom": (10, 7, 3),
        "accent": (240, 190, 80), "accent_gain": 0.05, "accent2": (255, 235, 170), "accent2_gain": 0.02,
        "glow": (0.5, 0.5, 0.30, 0.38, (255, 210, 120)),
        "planet": (0.30, 0.62, 0.20, rgb(255, 240, 190), rgb(190, 130, 30)),
        "mist_gain": 0.05,
        "stars": 1200, "star_gain": 0.9, "star_tint": (255, 235, 200),
    },
    "dream": {
        "top": (28, 24, 58), "bottom": (7, 6, 18),
        "accent": (150, 130, 250), "accent_gain": 0.06, "accent2": (235, 200, 255), "accent2_gain": 0.03,
        "glow": (0.34, 0.36, 0.36, 0.26, (190, 170, 255)),
        "stars": 1500, "star_gain": 0.85, "star_tint": (230, 220, 255), "min_light": 0.2,
    },
    "aurum": {
        "top": (44, 30, 6), "bottom": (9, 6, 2),
        "accent": (245, 197, 66), "accent_gain": 0.06, "accent2": (255, 235, 160), "accent2_gain": 0.03,
        "glow": (0.5, 0.18, 0.34, 0.30, (255, 205, 90)),
        "mist_gain": 0.05,
        "stars": 1300, "star_gain": 0.95, "star_tint": (255, 240, 200),
    },
}


def write_backgrounds(only: list[str] | None = None) -> None:
    import time

    for world, palette in PALETTES.items():
        if only and world not in only:
            continue
        start = time.time()
        image = build_background(world, palette)
        target = ASSETS / f"bg_{world}.png"
        image.save(target, "PNG", optimize=True, compress_level=9)
        # wersja do gry: mniejsza bitmapa = błyskawiczna zmiana świata
        game = image.resize((1920, 1280), Image.LANCZOS)
        game_path = ASSETS / f"bg_{world}_game.png"
        game.save(game_path, "PNG", optimize=True)
        print(
            f"bg_{world}.png  {target.stat().st_size / 1024:.0f} KB  "
            f"(game {game_path.stat().st_size / 1024:.0f} KB, {time.time() - start:.1f}s)"
        )

    # tło pierwszej klatki (zanim wybierze się świat) ma być tak samo ostre
    default = ASSETS / "bg.png"
    default.write_bytes((ASSETS / "bg_earth.png").read_bytes())
    print(f"bg.png  {default.stat().st_size / 1024:.0f} KB")


# ------------------------------------------------------------- sceny ---

SCENES: dict[str, dict] = {
    "earth": {"style": "ocean", "props": ("hills",)},
    "moon": {"style": "rock", "props": ("craters",)},
    "mars": {"style": "rust", "props": ("sun", "dunes", "dust_horizon")},
    "saturn": {"style": "gas", "props": ("ice_ridge",)},
    "galaxy": {"style": "spiral", "props": ("dust_horizon",)},
    "nebula": {"style": "cloud", "props": ("dust_horizon",)},
    "quasar": {"style": "beam", "props": ("dust_horizon",)},
    "void": {"style": "void", "props": ("mist", "dust_horizon")},
    "singularity": {"style": "hole", "props": ("dust_horizon",)},
    "dream": {"style": "dream", "props": ("islands",)},
    "aurum": {"style": "gold", "props": ("dust", "dust_horizon")},
}


def _smoothstep(edge0: float, edge1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _horizon(
    image: np.ndarray,
    rng: np.random.Generator,
    color: tuple,
    y: float,
    amp: float,
    rim: tuple | None = None,
) -> None:
    """Ciemny grzbiet na dole kadru — grunt, wydmy albo wzgórza."""
    height, width = image.shape[:2]
    xs = np.linspace(0.0, 1.0, width, dtype=np.float32)
    wave = np.zeros_like(xs)
    for freq, weight in ((1.0, 1.0), (2.4, 0.5), (5.1, 0.25), (9.7, 0.12)):
        wave += weight * np.sin(xs * freq * 2.0 * math.pi + float(rng.random()) * 6.283)
    line = y + amp * wave
    yy = np.arange(height, dtype=np.float32)[:, None] / height
    mask = _smoothstep(-0.5, 0.5, (yy - line[None, :]) * 420.0)
    if rim is not None:
        # rozproszone światło atmosfery tuż nad grzbietem — krawędź nie jest czarna
        halo = np.exp(-(((yy - line[None, :]) * 26.0) ** 2)) * (yy < line[None, :])
        image += np.array(rim, dtype=np.float32)[None, None, :] * halo[..., None] * 0.45
    image *= 1.0 - mask[..., None] * 0.9
    image += np.array(color, dtype=np.float32)[None, None, :] * mask[..., None]
    # faktura gruntu: bez niej grzbiet jest płaskim, jednolitym pasem
    grain = fbm(width, height, 4, rng, base=18) - 0.5
    image += (grain * 0.035)[..., None] * mask[..., None]


def _sun(image: np.ndarray, cx: float = 0.70, cy: float = 0.33, radius: float = 0.14) -> None:
    """Gorące słońce nad horyzontem: miękkie, rozmyte w pyle, bez twardej tarczy."""
    height, width = image.shape[:2]
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    dist = np.sqrt((xx - cx * width) ** 2 + (yy - cy * height) ** 2) / (radius * width)
    corona = np.exp(-np.clip(dist - 0.85, 0.0, None) * 3.1) * 0.42
    disk = _smoothstep(1.06, 0.62, dist)
    core = np.exp(-(dist * dist) / 0.055) * 0.85
    warm = np.array((1.0, 0.60, 0.26), dtype=np.float32)
    white = np.array((1.0, 0.92, 0.74), dtype=np.float32)
    image += warm[None, None, :] * (corona + disk * 0.72)[..., None]
    image += white[None, None, :] * core[..., None]


def _craters(image: np.ndarray, rng: np.random.Generator, count: int = 30) -> None:
    """Kratery na księżycowym gruncie."""
    height, width = image.shape[:2]
    layer = Image.new("L", (width // 2, height // 2), 0)
    draw = ImageDraw.Draw(layer)
    for _ in range(count):
        cx = float(rng.uniform(0, width / 2))
        cy = float(rng.uniform(height * 0.45, height * 0.49))
        r = float(rng.uniform(3, 13))
        draw.ellipse((cx - r, cy - r * 0.45, cx + r, cy + r * 0.45), outline=180, width=1)
        draw.ellipse((cx - r * 0.7, cy - r * 0.3, cx + r * 0.7, cy + r * 0.3), fill=70)
    layer = layer.resize((width, height), Image.BICUBIC).filter(ImageFilter.GaussianBlur(1.4))
    mask = np.asarray(layer, dtype=np.float32)[..., None] / 255.0
    image += np.array((0.55, 0.58, 0.64), dtype=np.float32)[None, None, :] * mask * 0.5


def _islands(image: np.ndarray, rng: np.random.Generator, palette: dict) -> None:
    """Sen: świetlne łachy mgły unoszące się nad horyzontem.

    Wcześniej były tu ciemne, płaskie elipsy, które wyglądały jak spodki.
    Teraz to miękkie, prześwietlone obłoki z delikatnym cieniem od spodu.
    """
    height, width = image.shape[:2]
    small = fbm(max(24, width // 3), max(16, height // 3), 5, rng, base=4)
    layer = Image.fromarray((np.clip(small, 0.0, 1.0) * 255).astype(np.uint8), "L")
    layer = layer.resize((width, height), Image.BICUBIC).filter(
        ImageFilter.GaussianBlur(width * 0.0045)
    )
    noise = np.asarray(layer, dtype=np.float32) / 255.0
    yy = np.arange(height, dtype=np.float32)[:, None] / height
    envelope = np.exp(-(((yy - 0.44) / 0.19) ** 2))
    mask = np.clip((noise - 0.50) * 2.6, 0.0, 1.0) ** 1.35
    mask *= envelope
    accent = np.array(palette["accent2"], dtype=np.float32) / 255.0
    image *= 1.0 - mask[..., None] * 0.20
    image += accent[None, None, :] * (mask * 0.22)[..., None]


def _mist(
    image: np.ndarray,
    rng: np.random.Generator,
    palette: dict,
    gain: float | None = None,
) -> None:
    """Pustka: ledwo widoczna mgła wokół centrum kadru."""
    height, width = image.shape[:2]
    small = fbm(width // 4, height // 4, 5, rng, base=3)
    layer = Image.fromarray((np.clip(small, 0.0, 1.0) * 255).astype(np.uint8), "L")
    layer = layer.resize((width, height), Image.BICUBIC).filter(
        ImageFilter.GaussianBlur(width * 0.015)
    )
    mask = np.asarray(layer, dtype=np.float32) / 255.0
    accent = np.array(palette["accent"], dtype=np.float32) / 255.0
    if gain is None:
        gain = float(palette.get("mist_gain", 0.20))
    image += accent[None, None, :] * (mask * gain)[..., None]


def _beams(image: np.ndarray, rng: np.random.Generator, palette: dict) -> None:
    """Kwazar: jasne jądro i dwie strugi światła w poprzek kadru."""
    height, width = image.shape[:2]
    cx = width * 0.70
    cy = height * 0.34
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    dx = (xx - cx) / width
    dy = (yy - cy) / height
    core = np.exp(-(dx * dx * 3.0 + dy * dy * 3.0) * 60.0)
    beam = np.exp(-(dx * dx) / 0.0012) * np.exp(-np.abs(dy) * 2.4)
    accent = np.array(palette["accent"], dtype=np.float32) / 255.0
    hot = np.array((1.0, 1.0, 1.0), np.float32)
    image += accent[None, None, :] * (beam * 0.5)[..., None]
    image += hot[None, None, :] * (core * 0.9)[..., None]


def _gold_dust(image: np.ndarray, rng: np.random.Generator, palette: dict) -> None:
    """Złoty pył opadający przez kadr."""
    height, width = image.shape[:2]
    layer = Image.new("L", (width // 2, height // 2), 0)
    draw = ImageDraw.Draw(layer)
    for _ in range(260):
        x = float(rng.uniform(0, width / 2))
        y = float(rng.uniform(0, height / 2))
        r = float(rng.uniform(0.4, 1.4))
        draw.ellipse((x - r, y - r, x + r, y + r), fill=int(rng.uniform(90, 220)))
    layer = layer.resize((width, height), Image.BICUBIC).filter(ImageFilter.GaussianBlur(0.8))
    mask = np.asarray(layer, dtype=np.float32)[..., None] / 255.0
    accent = np.array(palette["accent"], dtype=np.float32) / 255.0
    # pył ma być akcentem, nie złotą mgłą na całym kadrze
    image += accent[None, None, :] * mask * 0.18


_BACK_PROPS = {"sun", "beams", "mist"}


def _apply_props(
    image: np.ndarray,
    rng: np.random.Generator,
    world: str,
    palette: dict,
    front: bool = True,
) -> None:
    """Elementy otoczenia, które odróżniają światy od siebie.

    `front=False` rysuje tylko to, co ma leżeć za planetą (słońce, dżety, mgła).
    """
    scene = SCENES.get(world, {})
    for prop in scene.get("props", ()):
        if (prop in _BACK_PROPS) != (not front):
            continue
        if prop == "hills":
            _horizon(image, rng, (0.010, 0.025, 0.050), 0.87, 0.045,
                     rim=(0.10, 0.20, 0.38))
            _horizon(image, rng, (0.020, 0.040, 0.070), 0.94, 0.030)
        elif prop == "dunes":
            _horizon(image, rng, (0.30, 0.10, 0.045), 0.80, 0.035)
            _horizon(image, rng, (0.16, 0.045, 0.025), 0.90, 0.045)
        elif prop == "craters":
            _horizon(image, rng, (0.055, 0.060, 0.072), 0.86, 0.020)
            _craters(image, rng)
        elif prop == "ice_ridge":
            # gładkie, lodowe grzbiety zamiast ostrych kryształów
            _horizon(image, rng, (0.09, 0.14, 0.21), 0.90, 0.022)
            _horizon(image, rng, (0.13, 0.20, 0.29), 0.965, 0.012)
        elif prop == "sun":
            # po stronie, z której oświetlona jest tarcza planety (górna-lewa)
            _sun(image, 0.130, 0.220, 0.048)
        elif prop == "dust_horizon":
            # miękka mgła i gaz na dole kadru — bez powtarzanego grzbietu gór
            height, width = image.shape[:2]
            yy = np.arange(height, dtype=np.float32)[:, None] / height
            band = _smoothstep(0.70, 1.02, yy)
            image *= 1.0 - band[..., None] * 0.38
            _mist(image, rng, palette)
            accent = np.array(palette["accent"], dtype=np.float32) / 255.0
            image += accent[None, None, :] * (band * 0.10)[..., None]
        elif prop == "islands":
            _islands(image, rng, palette)
        elif prop == "dust":
            _gold_dust(image, rng, palette)
        elif prop == "mist":
            _mist(image, rng, palette)
        elif prop == "beams":
            _beams(image, rng, palette)


ART_W, ART_H = 430, 120


# ------------------------------------------------------------- planety ---

PLANET_SIZE = 448
PLANET_SUPERSAMPLE = 3

# kierunek światła gwiazdy: z lewej-góry, lekko od widza
PLANET_LIGHT = (-0.52, -0.46, 0.72)


def _sphere(size: int, radius: float = 0.46, soft: float = 1.4):
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    c = (size - 1) / 2.0
    r = size * radius
    dx = (xx - c) / r
    dy = (yy - c) / r
    dist = np.sqrt(dx * dx + dy * dy)
    inside = np.clip((1.0 - dist) * r / soft, 0.0, 1.0)
    nz = np.sqrt(np.clip(1.0 - dist * dist, 0.0, 1.0))
    return dx, dy, dist, inside, nz


def _ridged(size: int, rng: np.random.Generator, octaves: int = 5, base: int = 6) -> np.ndarray:
    n = fbm(size, size, octaves, rng, base=base)
    return 1.0 - np.abs(2.0 * n - 1.0)


def _soft_mask(mask: np.ndarray, radius: float) -> np.ndarray:
    img = Image.fromarray((np.clip(mask, 0.0, 1.0) * 255.0).astype(np.uint8), "L")
    img = img.filter(ImageFilter.GaussianBlur(radius))
    return np.asarray(img, dtype=np.float32) / 255.0


def _crater_maps(
    size: int, rng: np.random.Generator, count: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Dno, pierścień i wyrzut kraterów — wysokość z masek daje cienie 3D."""
    floor = Image.new("L", (size, size), 0)
    rim = Image.new("L", (size, size), 0)
    rays = Image.new("L", (size, size), 0)
    df = ImageDraw.Draw(floor)
    dr = ImageDraw.Draw(rim)
    da = ImageDraw.Draw(rays)
    for _ in range(count):
        cx = float(rng.uniform(size * 0.01, size * 0.99))
        cy = float(rng.uniform(size * 0.01, size * 0.99))
        radius = float(rng.uniform(size * 0.0035, size * 0.020))
        # dno lekko mniejsze od pierścienia: krater ma realną głębokość
        df.ellipse(
            (cx - radius * 0.93, cy - radius * 0.93,
             cx + radius * 0.93, cy + radius * 0.93),
            fill=int(rng.uniform(180, 255)),
        )
        dr.ellipse(
            (cx - radius, cy - radius, cx + radius, cy + radius),
            outline=255,
            width=max(1, int(radius * 0.15)),
        )
        # jasna pokrywa wyrzutu wokół większych uderzeń: szeroka mgiełka,
        # nie cienki okrąg (cienki pierścień wyglądał jak narysowane kółko)
        if radius > size * 0.009:
            er = radius * float(rng.uniform(1.5, 2.2))
            da.ellipse(
                (cx - er, cy - er, cx + er, cy + er),
                fill=int(rng.uniform(35, 70)),
            )
        # centralny szczyt w dużych, świeżych kraterach
        if radius > size * 0.013 and rng.random() > 0.45:
            pr = radius * 0.15
            dr.ellipse((cx - pr, cy - pr, cx + pr, cy + pr), fill=235)
    return (
        _soft_mask(np.asarray(floor, dtype=np.float32) / 255.0, size * 0.0014),
        _soft_mask(np.asarray(rim, dtype=np.float32) / 255.0, size * 0.0011),
        _soft_mask(np.asarray(rays, dtype=np.float32) / 255.0, size * 0.0080),
    )


def _crack_map(size: int, rng: np.random.Generator, width: float = 0.006) -> np.ndarray:
    n = fbm(size, size, 6, rng, base=8)
    lines = np.clip(1.0 - np.abs(n - 0.5) / width, 0.0, 1.0)
    return _soft_mask(lines, size * 0.0010)


def _planet_texture(
    style: str, size: int, rng: np.random.Generator, palette: dict
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """(kolor, emisja, połysk, wysokość) — inna struktura dla każdego świata."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    nx = xx / size
    ny = yy / size
    dx, dy, _dist, _inside, _nz = _sphere(size)
    ynorm = np.clip((ny - 0.5) * 2.0, -1.0, 1.0)
    zero = np.zeros((size, size), np.float32)
    emissive = np.zeros((size, size, 3), np.float32)
    spec = zero

    if style == "ocean":
        height = fbm(size, size, 5, rng, base=4)
        detail = fbm(size, size, 8, rng, base=14)
        micro = fbm(size, size, 7, rng, base=30)
        warp = fbm(size, size, 4, rng, base=9)
        # kontynenty z rozczłonkowaną linią brzegową i drobnymi wyspami
        land = (
            height
            + 0.15 * (detail - 0.5)
            + 0.05 * (micro - 0.5)
            + 0.03 * (warp - 0.5)
        )
        cont = _smoothstep(0.492, 0.510, land)
        islands = _smoothstep(0.505, 0.522, land + 0.05 * (micro - 0.5))
        land_mask = np.clip(cont + 0.55 * islands * (1.0 - cont), 0.0, 1.0)
        depth = _smoothstep(0.16, 0.492, height)
        deep = np.array((0.010, 0.055, 0.190), np.float32)
        mid = np.array((0.025, 0.190, 0.420), np.float32)
        shelf = np.array((0.075, 0.430, 0.520), np.float32)
        ocean = deep + (mid - deep) * depth[..., None]
        shelf_mask = _smoothstep(0.448, 0.492, land) * (1.0 - land_mask)
        ocean = ocean + (shelf - ocean) * shelf_mask[..., None]
        # drobna faktura fal na otwartym oceanie
        waves = 0.5 + 0.5 * np.sin(ynorm * 52.0 + detail * 24.0)
        ocean *= (0.94 + 0.10 * waves)[..., None]
        ridge = _ridged(size, rng, 6, 12)
        biome = _smoothstep(0.32, 0.74, fbm(size, size, 4, rng, base=6))
        green = np.array((0.120, 0.300, 0.115), np.float32)
        forest = np.array((0.055, 0.190, 0.075), np.float32)
        dry = np.array((0.620, 0.510, 0.290), np.float32)
        sand = np.array((0.780, 0.690, 0.470), np.float32)
        desert_band = np.exp(-(((np.abs(ynorm) - 0.33) / 0.20) ** 2))
        dryness = np.clip(biome * 0.75 + desert_band * 0.45, 0.0, 1.0)
        land_col = forest + (green - forest) * _smoothstep(0.18, 0.55, biome)[..., None]
        land_col = land_col + (dry - land_col) * _smoothstep(0.52, 0.88, dryness)[..., None]
        coast = _smoothstep(0.492, 0.505, land) * (
            1.0 - _smoothstep(0.505, 0.540, land)
        )
        land_col = land_col + (sand - land_col) * (0.55 * coast)[..., None]
        mountains = _smoothstep(0.60, 0.80, land + 0.18 * (ridge - 0.5))
        stone = np.array((0.55, 0.53, 0.50), np.float32)
        land_col = land_col * (1.0 - 0.62 * mountains[..., None]) + stone * (
            0.62 * mountains[..., None]
        )
        snow = _smoothstep(0.86, 0.97, land + 0.14 * ridge + 0.10 * np.abs(ynorm))
        land_col = land_col * (1.0 - snow[..., None]) + np.array(
            (0.94, 0.96, 0.99), np.float32
        ) * snow[..., None]
        surface = ocean * (1.0 - land_mask[..., None]) + land_col * land_mask[..., None]
        polar = _smoothstep(0.86, 0.95, np.abs(ynorm) + 0.04 * (micro - 0.5))
        surface = surface * (1.0 - polar[..., None]) + np.array(
            (0.93, 0.96, 1.0), np.float32
        ) * polar[..., None]
        # chmury: kłęby, wysokie cirrusy i ich cień na powierzchni
        cloud_noise = fbm(size, size, 7, rng, base=18)
        cloud_fine = fbm(size, size, 6, rng, base=38)
        warp2 = fbm(size, size, 4, rng, base=8)
        swirl = 0.5 + 0.5 * np.sin(ynorm * 26.0 + warp2 * 11.0 + nx * 3.0)
        cumulus = _smoothstep(0.55, 0.66, cloud_noise * 0.78 + swirl * 0.22)
        cirrus = _smoothstep(0.62, 0.73, cloud_fine) * 0.30
        clouds = _soft_mask(
            np.clip(cumulus + cirrus * (1.0 - cumulus), 0.0, 1.0), size * 0.0016
        )
        clouds *= 1.0 - polar
        clouds *= 0.78
        shadow = np.roll(
            np.roll(clouds, max(1, int(size * 0.014)), axis=0),
            max(1, int(size * 0.012)),
            axis=1,
        )
        surface *= (1.0 - 0.20 * shadow)[..., None]
        surface = surface * (1.0 - clouds[..., None]) + np.array(
            (0.975, 0.990, 1.0), np.float32
        ) * clouds[..., None]
        spec = np.clip((1.0 - land_mask) * (1.0 - clouds), 0.0, 1.0) * 0.85
        # nocne światła miast na odsłoniętym lądzie
        cities = _smoothstep(0.60, 0.74, fbm(size, size, 5, rng, base=42)) * land_mask
        cities *= (0.35 + 0.65 * (1.0 - np.abs(ynorm))) * (1.0 - polar) * (1.0 - clouds)
        emissive = np.array((1.0, 0.74, 0.38), np.float32) * (cities * 0.65)[..., None]
        return (
            surface,
            emissive,
            spec,
            height * 0.55 + 0.22 * clouds + 0.25 * mountains + 0.06 * micro,
        )

    if style == "rock":
        height = fbm(size, size, 6, rng, base=6) * 0.62 + _ridged(size, rng, 6, 9) * 0.38
        detail = fbm(size, size, 8, rng, base=15)
        micro = fbm(size, size, 7, rng, base=34)
        mare = _smoothstep(0.30, 0.46, fbm(size, size, 3, rng, base=3))
        highland = _smoothstep(0.52, 0.82, fbm(size, size, 4, rng, base=5))
        tone = np.array((0.60, 0.61, 0.63), np.float32)
        bright = np.array((0.78, 0.78, 0.79), np.float32)
        dark = np.array((0.190, 0.195, 0.210), np.float32)
        surface = dark + (tone - dark) * _smoothstep(0.20, 0.78, height)[..., None]
        surface = surface + (bright - surface) * (0.28 * highland)[..., None]
        surface *= 1.0 - 0.26 * mare[..., None]
        surface *= 0.90 + 0.17 * detail[..., None]
        surface *= 0.96 + 0.08 * micro[..., None]
        rille = _crack_map(size, rng, 0.0045)
        surface *= 1.0 - 0.13 * rille[..., None]
        floor, rim, rays = _crater_maps(size, rng, 190)
        surface *= 1.0 - 0.20 * floor[..., None]
        surface += rim[..., None] * 0.075 + rays[..., None] * 0.045
        return (
            surface,
            emissive,
            np.full((size, size), 0.07, np.float32),
            height - 0.58 * floor + 0.40 * rim + 0.08 * rays - 0.20 * rille,
        )

    if style == "rust":
        # skalista pustynia: wzgórza, kratery, kaniony i ciemne bazaltowe morza
        height = fbm(size, size, 6, rng, base=6) * 0.62 + _ridged(
            size, rng, 6, 10
        ) * 0.38
        detail = fbm(size, size, 8, rng, base=16)
        micro = fbm(size, size, 7, rng, base=36)
        basalt = _smoothstep(0.36, 0.55, fbm(size, size, 3, rng, base=3))
        dust = _smoothstep(0.44, 0.66, fbm(size, size, 4, rng, base=5)) * (1.0 - height)
        canyon = _crack_map(size, rng, 0.0038)
        floor, rim, rays = _crater_maps(size, rng, 95)
        dark_rust = np.array((0.170, 0.070, 0.045), np.float32)
        ochre = np.array((0.720, 0.360, 0.170), np.float32)
        pale = np.array((0.860, 0.580, 0.340), np.float32)
        surface = dark_rust + (ochre - dark_rust) * _smoothstep(
            0.20, 0.82, height
        )[..., None]
        # wydmy: drobne, równoległe prążki tylko na łagodnych obszarach
        dunes = 0.5 + 0.5 * np.sin(ynorm * 120.0 + micro * 34.0)
        flat = np.clip(1.0 - _smoothstep(0.54, 0.76, height), 0.0, 1.0)
        surface *= (1.0 - 0.10 * dunes * flat)[..., None]
        surface *= 1.0 - 0.32 * basalt[..., None]
        surface += pale * (0.12 * detail[..., None])
        surface = surface * (1.0 - 0.10 * dust[..., None]) + pale * (
            0.10 * dust[..., None]
        )
        surface *= 1.0 - 0.24 * canyon[..., None]
        surface *= 1.0 - 0.22 * floor[..., None]
        surface += rim[..., None] * 0.07 + rays[..., None] * 0.04
        polar = _smoothstep(0.90, 0.97, np.abs(ynorm) + 0.03 * (micro - 0.5))
        surface = surface * (1.0 - polar[..., None]) + np.array(
            (0.94, 0.91, 0.87), np.float32
        ) * polar[..., None]
        return (
            surface,
            emissive,
            np.full((size, size), 0.03, np.float32),
            height
            - 0.38 * floor
            + 0.28 * rim
            + 0.07 * rays
            - 0.28 * canyon
            - 0.16 * basalt
            + 0.10 * dust
            + 0.03 * dunes * flat,
        )

    if style == "gas":
        noise = fbm(size, size, 6, rng, base=6)
        turb = fbm(size, size, 5, rng, base=12)
        fine = fbm(size, size, 5, rng, base=30)
        lat = dy + 0.045 * (noise - 0.5) + 0.014 * (turb - 0.5)
        band = (
            0.50 * np.sin(lat * 40.0 + 1.2 * np.sin(lat * 7.0))
            + 0.28 * np.sin(lat * 18.0 + 0.6)
            + 0.12 * np.sin(lat * 92.0 + 2.0)
            + 0.10 * (fine - 0.5)
        )
        mixv = np.clip(0.5 + 0.32 * band + 0.18 * (noise - 0.5), 0.0, 1.0)
        c_deep = np.array((0.500, 0.380, 0.225), np.float32)
        c_mid = np.array((0.820, 0.705, 0.505), np.float32)
        c_light = np.array((0.960, 0.915, 0.790), np.float32)
        surface = c_deep + (c_mid - c_deep) * mixv[..., None]
        surface = surface + (c_light - surface) * _smoothstep(0.70, 1.0, mixv)[..., None]
        height = noise + 0.25 * band
        # wiry i owale w pasmach — planeta nie jest samymi prostymi paskami
        for vx, vy, vr, gain in (
            (0.30, -0.26, 0.11, 0.60),
            (-0.34, 0.12, 0.08, 0.50),
            (0.14, 0.30, 0.07, 0.35),
            (-0.16, -0.06, 0.05, 0.28),
        ):
            ex = (dx - vx) / vr
            ey = (dy - vy) / (vr * 0.42)
            vd = np.sqrt(ex * ex + ey * ey)
            vortex = np.exp(-vd * vd * 1.6) * gain
            angle = np.arctan2(dy - vy, dx - vx)
            stripes = 0.5 + 0.5 * np.sin(angle * 2.0 + vd * 15.0)
            vcol = np.array((0.93, 0.86, 0.73), np.float32) * (
                0.82 + 0.32 * stripes[..., None]
            )
            surface = surface * (1.0 - vortex[..., None]) + vcol * vortex[..., None]
            height = height + 0.30 * vortex
        # ciemniejsze, chłodne czapy biegunowe
        polar = _smoothstep(0.82, 0.99, np.abs(ynorm))
        surface *= 1.0 - 0.24 * polar[..., None]
        # główna burza z kontrastowym wirem
        sx, sy = 0.26, -0.24
        ex = (dx - sx) / 0.13
        ey = (dy - sy) / 0.055
        storm_d = np.sqrt(ex * ex + ey * ey)
        storm = np.exp(-storm_d * storm_d * 1.8) * 0.75
        angle = np.arctan2(dy - sy, dx - sx)
        swirl = 0.5 + 0.5 * np.sin(angle * 2.0 + storm_d * 18.0)
        storm_col = np.array((0.90, 0.60, 0.38), np.float32) * (
            0.80 + 0.32 * swirl[..., None]
        )
        surface = surface * (1.0 - storm[..., None]) + storm_col * storm[..., None]
        return (
            surface,
            emissive,
            np.full((size, size), 0.05, np.float32),
            height + 0.25 * storm,
        )

    if style == "cloud":
        base_col = np.array(palette["accent"], np.float32) / 255.0
        alt = np.array(palette.get("accent2", (255, 255, 255)), np.float32) / 255.0
        f1 = fbm(size, size, 6, rng, base=8)
        f2 = _ridged(size, rng, 5, 14)
        swirl = 0.5 + 0.5 * np.sin((nx * 3.0 + ny * 2.0) * 10.0 + f1 * 8.0)
        drapes = np.clip((f2 - 0.35) * 1.8, 0.0, 1.0) * swirl
        lanes = np.clip(1.0 - (f1 - 0.45) * 4.0, 0.0, 1.0)
        surface = base_col * (0.34 + 1.05 * f1[..., None]) + alt * (
            0.62 * drapes[..., None]
        )
        surface *= (0.75 + 0.35 * lanes)[..., None]
        fine = fbm(size, size, 6, rng, base=30)
        surface *= (0.90 + 0.16 * fine)[..., None]
        emissive = alt * _smoothstep(0.80, 0.96, f2)[..., None] * 0.55
        emissive += alt * (_smoothstep(0.90, 0.99, fine) * 0.35)[..., None]
        # jasne jądro po jednej stronie — mgławica nie jest jednolitą kulą
        core = np.exp(-(((dx + 0.18) ** 2 + (dy + 0.12) ** 2) / 0.10))
        emissive += np.array((0.75, 1.0, 0.95), np.float32) * core[..., None] * 0.42
        return surface, emissive, zero, f1 + 0.30 * f2

    if style == "dream":
        # gładki, pastelowy gazowy olbrzym — inna struktura niż mgławica
        f1 = fbm(size, size, 5, rng, base=7)
        lat = dy + 0.05 * (f1 - 0.5)
        band = 0.5 + 0.5 * np.sin(lat * 21.0 + 1.3 * np.sin(lat * 5.0))
        surface = np.array((0.58, 0.50, 0.86), np.float32) * (
            0.72 + 0.22 * band[..., None]
        )
        surface += np.array((0.90, 0.72, 0.98), np.float32) * (
            0.18 * _smoothstep(0.55, 0.85, f1)[..., None]
        )
        fine = fbm(size, size, 6, rng, base=28)
        surface *= (0.94 + 0.10 * fine)[..., None]
        sparkle = _smoothstep(0.955, 0.995, fbm(size, size, 3, rng, base=40))
        sparkle += _smoothstep(0.93, 0.99, fine) * 0.35
        emissive = np.array((0.96, 0.92, 1.0), np.float32) * sparkle[..., None] * 0.60
        return surface, emissive, zero, f1 + 0.15 * band + 0.10 * fine

    if style == "gold":
        # metaliczny gazowy olbrzym: pasma i ciemniejsze „morza”, bez żyłek
        height = fbm(size, size, 6, rng, base=5)
        bands = 0.5 + 0.5 * np.sin(dy * 26.0 + height * 3.0 + 0.5 * np.sin(dy * 7.0))
        maria = _smoothstep(0.30, 0.48, fbm(size, size, 3, rng, base=3))
        surface = np.array((0.86, 0.610, 0.200), np.float32) * (
            0.70 + 0.30 * bands[..., None]
        )
        surface += np.array((1.0, 0.86, 0.48), np.float32) * (
            0.17 * _smoothstep(0.52, 0.82, height)[..., None]
        )
        surface *= 1.0 - 0.28 * maria[..., None]
        # drobne smugi i złote refleksy w pasmach
        fine = fbm(size, size, 6, rng, base=34)
        surface *= (0.93 + 0.12 * fine)[..., None]
        surface += np.array((1.0, 0.88, 0.55), np.float32) * (
            0.08 * _smoothstep(0.70, 0.95, fine)[..., None]
        )
        return (
            surface,
            emissive,
            np.full((size, size), 0.42, np.float32),
            height + 0.2 * bands - 0.15 * maria + 0.15 * fine,
        )

    if style == "void":
        # ciemna skorupa: prawie czarna powierzchnia i świecące szczeliny
        height = fbm(size, size, 6, rng, base=4)
        mare = _smoothstep(0.28, 0.52, fbm(size, size, 3, rng, base=3))
        surface = np.array((0.016, 0.022, 0.034), np.float32) + height[..., None] * 0.030
        surface *= 1.0 - 0.40 * mare[..., None]
        rifts = _crack_map(size, rng, 0.0045)
        # szeroka poświata wokół szczelin: skorupa pęka, a nie tylko się rysuje
        halo = _soft_mask(rifts, size * 0.0075)
        surface += np.array((0.10, 0.18, 0.30), np.float32) * (halo * 0.45)[..., None]
        surface += np.array((0.22, 0.40, 0.62), np.float32) * (rifts * 0.30)[..., None]
        emissive = np.array((0.24, 0.78, 0.92), np.float32) * (
            rifts * 1.15 + halo * 0.22
        )[..., None]
        return (
            surface,
            emissive,
            np.full((size, size), 0.05, np.float32),
            height - 0.18 * rifts,
        )

    if style == "ice":
        height = fbm(size, size, 6, rng, base=6)
        cracks = _crack_map(size, rng, 0.006)
        frost = _smoothstep(0.48, 0.75, fbm(size, size, 5, rng, base=12))
        surface = np.array((0.55, 0.74, 0.90), np.float32) * (
            0.75 + 0.28 * height[..., None]
        )
        surface = surface * (1.0 - 0.45 * frost[..., None]) + np.array(
            (0.92, 0.97, 1.0), np.float32
        ) * (0.45 * frost[..., None])
        surface += np.array((0.40, 0.86, 1.0), np.float32) * cracks[..., None] * 0.35
        return surface, emissive, np.full((size, size), 0.80, np.float32), height + 0.2 * cracks

    return (
        np.array((0.45, 0.48, 0.55), np.float32) + np.zeros((size, size, 3), np.float32),
        emissive,
        zero,
        zero,
    )


def _add_rings(image: Image.Image, palette: dict, radius: float = 0.30) -> Image.Image:
    """Pierścienie Saturna: otwarty kadr, pasma C/B/A, przerwy i cień planety.

    Wcześniej pierścienie były cienkimi kreskami przy prawie krawędziowym
    widoku. Teraz mają realną szerokość, różne odcienie lodu i skalę, przerwę
    Cassiniego oraz cienki pierścień F.
    """
    size = image.size[0]
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    c = (size - 1) / 2.0
    dx = (xx - c) / (size * radius)
    dy = (yy - c) / (size * radius)
    angle = math.radians(-19.0)
    rx = dx * math.cos(angle) - dy * math.sin(angle)
    ry = dx * math.sin(angle) + dy * math.cos(angle)
    # 0.38 zamiast 0.26: pierścienie widziane pod kątem, a nie jak kreska
    rr = np.sqrt(rx * rx + (ry / 0.38) ** 2)
    dens = np.zeros_like(rr)
    tone = np.zeros((size, size, 3), np.float32)
    for r0, r1, alpha, shade in (
        (1.02, 1.075, 0.30, (0.50, 0.46, 0.40)),
        (1.075, 1.205, 0.90, (0.84, 0.78, 0.64)),
        (1.205, 1.275, 0.68, (0.70, 0.64, 0.53)),
        (1.315, 1.455, 0.96, (0.96, 0.92, 0.82)),
        (1.455, 1.525, 0.58, (0.79, 0.73, 0.61)),
        (1.545, 1.575, 0.72, (0.93, 0.91, 0.86)),
    ):
        band = _smoothstep(r0 - 0.007, r0 + 0.007, rr) * (
            1.0 - _smoothstep(r1 - 0.007, r1 + 0.007, rr)
        )
        dens += band * alpha
        tone += band[..., None] * np.array(shade, np.float32)
    norm = np.maximum(dens, 1e-4)
    tone = np.clip(tone / norm[..., None], 0.0, 1.0)
    # drobne prążki lodu: pierścienie mają fakturę, nie są jednolitym plastrem
    dens *= 0.84 + 0.12 * np.sin(rr * 150.0) + 0.05 * np.sin(rr * 470.0 + 1.7)
    dens *= 1.0 - 0.92 * np.exp(-((rr - 1.295) ** 2) / 0.00018)  # Cassini
    dens *= 1.0 - 0.55 * np.exp(-((rr - 1.532) ** 2) / 0.00007)  # Encke
    dens *= rr > 1.005
    # cień planety na pierścieniach po stronie odwrotnej do światła
    lx, ly = -0.52, -0.46
    ln = math.hypot(lx, ly)
    ax, ay = -lx / ln, -ly / ln
    along = dx * ax + dy * ay
    # cień rzuca tylko tarcza planety — zewnętrzne pierścienie zostają jasne
    disk = (dx * dx + dy * dy) < 1.0
    shadow = np.clip(1.0 - 0.60 * (disk & (along > -0.10)), 0.0, 1.0)
    dens *= shadow
    rgba = np.zeros((size, size, 4), np.float32)
    rgba[..., :3] = np.clip(
        tone * (0.90 + 0.18 * np.clip(dens, 0.0, 1.0))[..., None], 0.0, 1.0
    )
    rgba[..., 3] = np.clip(dens * 0.96, 0.0, 1.0)
    arr = Image.fromarray((rgba * 255).astype(np.uint8), "RGBA")
    back_arr = np.asarray(arr).copy()
    front_arr = np.asarray(arr).copy()
    back_arr[ry > 0] = 0
    front_arr[ry <= 0] = 0
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.alpha_composite(Image.fromarray(back_arr, "RGBA"))
    out.alpha_composite(image)
    out.alpha_composite(Image.fromarray(front_arr, "RGBA"))
    # miękkie krawędzie pasm: pierścienie nie mają być wycięte nożyczkami
    return out.filter(ImageFilter.GaussianBlur(size * 0.0008))


def _spiral_galaxy(size: int, palette: dict, rng: np.random.Generator) -> Image.Image:
    """Galaktyka: logarytmiczne ramiona, pył, gwiazdy i jasne jądro."""
    big = size * 3
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    c = (big - 1) / 2.0
    # współrzędne w promieniach dysku, lekko spłaszczone (widok pod kątem)
    dx = (xx - c) / (big * 0.50)
    dy = (yy - c) / (big * 0.50 * 0.66)
    r = np.sqrt(dx * dx + dy * dy) + 1e-4
    theta = np.arctan2(dy, dx)
    pitch = 2.55
    width = 0.34
    clump = fbm(big, big, 6, rng, base=5)
    fine = fbm(big, big, 5, rng, base=15)

    # dwa logarytmiczne ramiona; szum rozbija je na obłoki zamiast gładkiej linii
    arms = np.zeros_like(r)
    dust_lane = np.zeros_like(r)
    for arm in range(2):
        phase = (theta - (pitch * np.log(r) + arm * math.pi + 0.9)) % (2.0 * math.pi)
        dist = np.minimum(phase, 2.0 * math.pi - phase)
        arms += np.exp(-((dist / width) ** 2))
        # pył leży tuż za ramieniem, po wewnętrznej stronie
        dphase = (phase - 0.55) % (2.0 * math.pi)
        ddist = np.minimum(dphase, 2.0 * math.pi - dphase)
        dust_lane += np.exp(-((ddist / 0.17) ** 2))

    arms *= 0.35 + 1.25 * clump
    arms *= 0.80 + 0.35 * fine
    envelope = np.clip((r - 0.02) / 0.16, 0.0, 1.0) * np.exp(-((r / 0.80) ** 2))
    disk = np.exp(-((r / 0.52) ** 2)) * 0.55
    light = np.clip(arms * envelope * 1.35 + disk, 0.0, 1.8)

    # ciemne pasma pyłu przecinają ramiona — dodają głębi
    dust_lane *= np.clip((r - 0.10) / 0.18, 0.0, 1.0)
    dust_lane *= np.clip((1.00 - r) / 0.25, 0.0, 1.0) * (0.45 + 0.8 * fine)
    light *= 1.0 - 0.62 * np.clip(dust_lane, 0.0, 1.0)

    core = np.exp(-((r / 0.085) ** 2)) * 1.7 + np.exp(-((r / 0.025) ** 2)) * 1.4
    halo = np.exp(-((r / 0.42) ** 2)) * 0.30

    accent = np.array(palette["accent"], np.float32) / 255.0
    accent2 = np.array(palette["accent2"], np.float32) / 255.0
    warm = np.array((1.0, 0.93, 0.80), np.float32)
    core_mix = np.clip(core, 0.0, 1.0)
    color = accent[None, None, :] * (light * (1.0 - core_mix))[..., None]
    color += accent2[None, None, :] * (light * 0.45 * core_mix)[..., None]
    color += accent2[None, None, :] * (halo * 0.55)[..., None]
    color += warm[None, None, :] * (core * 0.85)[..., None]

    alpha = np.clip(light * 0.90 + halo * 0.50 + core * 0.55, 0.0, 1.0)
    # twarda krawędź dysku: żadnej przyciemnionej kwadratowej otoczki sprite'a
    edge = np.clip((1.00 - r) / 0.035, 0.0, 1.0)
    alpha *= edge
    color *= edge[..., None]
    rgba = np.zeros((big, big, 4), np.float32)
    rgba[..., :3] = np.clip(color, 0.0, 1.0)
    rgba[..., 3] = alpha
    img = Image.fromarray((rgba * 255).astype(np.uint8), "RGBA")
    draw = ImageDraw.Draw(img)

    # różowe mgławice HII wzdłuż ramion i kilka jasnych gwiazd w dysku
    for _ in range(190):
        t = float(rng.random())
        arm = int(rng.integers(0, 2))
        angle = t * 3.0 + arm * math.pi + 0.9
        rad = (0.04 + 0.40 * t) * big * 0.5
        x = c + math.cos(angle) * rad + float(rng.normal(0, big * 0.012))
        y = c + math.sin(angle) * rad * 0.66 + float(rng.normal(0, big * 0.012))
        radius = big * (0.0020 + 0.0026 * float(rng.random()))
        draw.ellipse(
            (x - radius, y - radius, x + radius, y + radius),
            fill=(255, 178, 210, 120),
        )
    for _ in range(420):
        angle = float(rng.uniform(0.0, 2.0 * math.pi))
        rad = (float(rng.random()) ** 0.55) * big * 0.46
        x = c + math.cos(angle) * rad
        y = c + math.sin(angle) * rad * 0.66
        radius = 0.9 + 1.6 * float(rng.random()) ** 3
        draw.ellipse(
            (x - radius, y - radius, x + radius, y + radius),
            fill=(245, 240, 255, 150),
        )
    draw.ellipse((c - 2.4, c - 2.4, c + 2.4, c + 2.4), fill=(255, 252, 244, 235))

    img = img.filter(ImageFilter.GaussianBlur(big * 0.0012))
    # drobne gwiazdy tła poza dyskiem
    for _ in range(320):
        sx = float(rng.uniform(0, big))
        sy = float(rng.uniform(0, big))
        radius = 0.6 + 1.2 * float(rng.random()) ** 3
        draw.ellipse(
            (sx - radius, sy - radius, sx + radius, sy + radius),
            fill=(232, 238, 255, 90),
        )
    return img.resize((size, size), Image.LANCZOS)


def _black_hole(size: int, palette: dict, rng: np.random.Generator) -> Image.Image:
    """Czarna dziura: horyzont, pierścień fotonów, dysk z dopplerem i soczewka."""
    big = size * 3
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    c = (big - 1) / 2.0
    px0 = xx - c
    py0 = yy - c
    r = np.sqrt(px0 * px0 + py0 * py0)
    horizon = _smoothstep(big * 0.215, big * 0.200, r)
    photon = np.exp(-((r - big * 0.232) ** 2) / (2 * (big * 0.007) ** 2))

    # dysk akrecyjny: lekko pochylony, z jaśniejszą stroną "do nas"
    ca, sa = math.cos(math.radians(-9.0)), math.sin(math.radians(-9.0))
    px = px0 * ca - py0 * sa
    py = px0 * sa + py0 * ca
    disk_r = np.sqrt(px * px + (py / 0.17) ** 2)
    theta = np.arctan2(py, px)
    turb = 0.78 + 0.16 * np.sin(theta * 11.0 + disk_r / (big * 0.018))
    turb += 0.10 * np.sin(theta * 23.0 - disk_r / (big * 0.010))
    beam = 0.70 + 0.35 * np.clip(-px / (disk_r + 1.0), -1.0, 1.0)
    disk = (
        np.exp(-((disk_r - big * 0.375) ** 2) / (2 * (big * 0.070) ** 2))
        * 0.85
        * np.clip(turb, 0.4, 1.15)
        * beam
    )
    hot = (
        np.exp(-((disk_r - big * 0.305) ** 2) / (2 * (big * 0.035) ** 2))
        * 0.65
        * beam
    )
    # soczewkowanie grawitacyjne: jasny łuk nad i pod horyzontem
    arc = np.exp(-((r - big * 0.288) ** 2) / (2 * (big * 0.013) ** 2))
    arc *= np.clip((np.abs(py0) - big * 0.055) / (big * 0.045), 0.0, 1.0)
    arc *= 0.55 + 0.45 * np.cos(np.arctan2(py0, px0))

    glow = np.exp(-((r / (big * 0.38)) ** 2)) * 0.30
    glow *= np.clip((big * 0.50 - r) / (big * 0.09), 0.0, 1.0)

    gold = np.array((1.0, 0.72, 0.30), np.float32)
    white = np.array((1.0, 0.96, 0.84), np.float32)
    blue = np.array((0.72, 0.86, 1.0), np.float32)
    rgba = np.zeros((big, big, 4), np.float32)
    color = gold * (disk + glow * 0.9)[..., None] + white * (hot + photon)[..., None]
    color += blue * (arc * 0.55)[..., None]
    color *= 1.0 - horizon[..., None]
    rgba[..., :3] = np.clip(color, 0, 1)
    rgba[..., 3] = np.clip(
        disk + hot + photon + arc * 0.55 + glow + horizon * 0.995, 0, 1
    )
    img = Image.fromarray((rgba * 255).astype(np.uint8), "RGBA")
    img = img.filter(ImageFilter.GaussianBlur(big * 0.0018))
    return img.resize((size, size), Image.LANCZOS)


def _quasar(size: int, palette: dict, rng: np.random.Generator) -> Image.Image:
    """Kwazar: jasne jądro, cienki dysk i dwa dżety — bez kuli i obwódki."""
    big = size * 3
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    c = (big - 1) / 2.0
    dx = (xx - c) / (big * 0.46)
    dy = (yy - c) / (big * 0.46)
    r = np.sqrt(dx * dx + dy * dy)
    core = np.exp(-(r * r) / 0.009)
    jets = np.exp(-((dx / 0.045) ** 2)) * np.exp(-np.abs(dy) * 0.55) * 1.0
    disk_r = np.sqrt(dx * dx + (dy / 0.07) ** 2)
    disk = np.exp(-((disk_r - 0.52) ** 2) / 0.010) * 0.90
    host = np.exp(-((r / 0.80) ** 2)) * 0.35
    halo = np.exp(-r * 1.8) * 0.35 + host
    # otoczka nie może sięgać rogów sprite'a (kwadratowa poświata)
    halo *= np.clip((1.02 - r) / 0.22, 0.0, 1.0)
    blue = np.array((0.62, 0.80, 1.0), np.float32)
    white = np.array((0.97, 0.99, 1.0), np.float32)
    rgba = np.zeros((big, big, 4), np.float32)
    color = blue * (jets + disk + halo)[..., None] + white * (core * 1.8)[..., None]
    rgba[..., :3] = np.clip(color, 0, 1)
    rgba[..., 3] = np.clip(core * 2.2 + jets * 1.2 + disk + halo, 0, 1)
    img = Image.fromarray((rgba * 255).astype(np.uint8), "RGBA")
    img = img.filter(ImageFilter.GaussianBlur(big * 0.0025))
    return img.resize((size, size), Image.LANCZOS)


# ------------------------------------------------ rzeczywiste planety ---

TEXTURE_DIR = ROOT / "tools" / "textures"

# Mapy equirectangular (NASA/Blue Marble, CCS BY 4.0 — patrz tools/textures).
# lon = długość geograficzna w środku tarczy, tilt = przechylenie osi na ekranie.
REAL_PLANETS: dict[str, dict] = {
    "earth": {
        "map": "2k_earth_daymap.jpg",
        "clouds": "2k_earth_clouds.jpg",
        "night": "2k_earth_nightmap.jpg",
        "specular": "2k_earth_specular_map.tif",
        "lon": 4.0, "tilt": -22.0, "radius": 0.455,
        "atmosphere": (0.24, 0.48, 0.98), "atmo_gain": 0.55, "halo_gain": 0.30,
        "light_power": 1.02,
    },
    "mars": {
        "map": "2k_mars.jpg",
        "lon": -62.0, "tilt": -13.0, "radius": 0.455,
        "atmosphere": (0.62, 0.72, 0.92), "atmo_gain": 0.11, "halo_gain": 0.045,
        "light_power": 1.18,
    },
    "moon": {
        "map": "2k_moon.jpg",
        "lon": 6.0, "tilt": 5.0, "radius": 0.455,
        "atmosphere": None, "atmo_gain": 0.0, "halo_gain": 0.0,
        "light_power": 1.12,
    },
    "saturn": {
        "map": "2k_saturn.jpg",
        "lon": 0.0, "tilt": -19.0, "radius": 0.205,
        "atmosphere": (0.95, 0.89, 0.72), "atmo_gain": 0.07, "halo_gain": 0.06,
        "light_power": 0.95, "rings": True,
    },
}

_TEXTURES: dict[str, np.ndarray] = {}


def _texture(name: str) -> np.ndarray | None:
    """Mapa equirectangular wczytana raz; zwraca sRGB float 0..1 (H, W, 3)."""
    tex = _TEXTURES.get(name)
    if tex is None:
        path = TEXTURE_DIR / name
        if not path.is_file():
            return None
        tex = np.asarray(Image.open(path).convert("RGB"), dtype=np.float32) / 255.0
        _TEXTURES[name] = tex
    return tex


def _srgb_to_linear(color: np.ndarray) -> np.ndarray:
    return np.where(
        color <= 0.04045, color / 12.92, ((color + 0.055) / 1.055) ** 2.4
    )


def _linear_to_srgb(color: np.ndarray) -> np.ndarray:
    color = np.clip(color, 0.0, 1.0)
    return np.where(
        color <= 0.0031308, color * 12.92, 1.055 * color ** (1.0 / 2.4) - 0.055
    )


def _luminance(rgb: np.ndarray) -> np.ndarray:
    return rgb[..., 0] * 0.2126 + rgb[..., 1] * 0.7152 + rgb[..., 2] * 0.0722


def _sample_map(tex: np.ndarray, u: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Bilinearne próbkowanie mapy equirectangular z zawijaniem długości."""
    height, width = tex.shape[:2]
    x = np.mod(u, 1.0) * width - 0.5
    y = np.clip(v, 0.0, 1.0) * (height - 1)
    x0 = np.floor(x).astype(np.int32)
    y0 = np.clip(np.floor(y).astype(np.int32), 0, height - 1)
    x1 = (x0 + 1) % width
    y1 = np.minimum(y0 + 1, height - 1)
    fx = (x - x0)[..., None]
    fy = (y - np.floor(y))[..., None]
    x0 %= width
    top = tex[y0, x0] * (1.0 - fx) + tex[y0, x1] * fx
    bottom = tex[y1, x0] * (1.0 - fx) + tex[y1, x1] * fx
    return top * (1.0 - fy) + bottom * fy


def _sphere_coords(
    size: int, radius: float, lon_deg: float, tilt_deg: float
) -> tuple[np.ndarray, ...]:
    """Pola kuli: pozycja na ekranie, normalna i współrzędne mapy (u, v)."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    center = (size - 1) / 2.0
    pixel_radius = size * radius
    dx = (xx - center) / pixel_radius
    dy = (yy - center) / pixel_radius
    dist = np.sqrt(dx * dx + dy * dy)
    inside = np.clip((1.0 - dist) * pixel_radius / 1.4, 0.0, 1.0)
    nz = np.sqrt(np.clip(1.0 - dist * dist, 0.0, 1.0))
    # obrót kuli wokół osi pionowej: wybór widocznej długości geograficznej
    lon = math.radians(lon_deg)
    ax = dx * math.cos(lon) + nz * math.sin(lon)
    az = -dx * math.sin(lon) + nz * math.cos(lon)
    # przechylenie osi (roll): planety nie stoją idealnie prosto
    tilt = math.radians(tilt_deg)
    bx = ax * math.cos(tilt) - dy * math.sin(tilt)
    by = ax * math.sin(tilt) + dy * math.cos(tilt)
    lat = np.arcsin(np.clip(-by, -1.0, 1.0))
    lonp = np.arctan2(bx, az)
    u = lonp / (2.0 * math.pi) + 0.5
    v = 0.5 - lat / math.pi
    return dx, dy, nz, dist, inside, u, v


def _sharpen_rgba(image: Image.Image, percent: int) -> Image.Image:
    """Wyostrza tylko wnętrze tarczy — bez jasnej obwódki na krawędzi alfy."""
    alpha = image.getchannel("A")
    base = image.convert("RGB")
    sharp = base.filter(
        ImageFilter.UnsharpMask(radius=1.0, percent=percent, threshold=2)
    )
    cover = np.asarray(alpha, dtype=np.float32) / 255.0
    weight = np.clip((cover - 0.25) / 0.50, 0.0, 1.0)[..., None]
    merged = (
        np.asarray(base, dtype=np.float32) * (1.0 - weight)
        + np.asarray(sharp, dtype=np.float32) * weight
    )
    out = Image.fromarray(merged.astype(np.uint8), "RGB").convert("RGBA")
    out.putalpha(alpha)
    return out


def _ring_profile() -> np.ndarray | None:
    """Profil pierścieni Saturna: kolor i krycie w zależności od promienia."""
    path = TEXTURE_DIR / "2k_saturn_ring_alpha.png"
    if not path.is_file():
        return None
    rgba = np.asarray(Image.open(path).convert("RGBA"), dtype=np.float32) / 255.0
    return rgba.mean(axis=0)


def _add_textured_rings(image: Image.Image, planet_radius: float) -> Image.Image:
    """Pierścienie z profilu tekstury: pasma, przerwy, cień planety i kolejność."""
    profile = _ring_profile()
    if profile is None:
        return _add_rings(image, {}, planet_radius)
    size = image.size[0]
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    center = (size - 1) / 2.0
    dx = (xx - center) / (size * planet_radius)
    dy = (yy - center) / (size * planet_radius)
    angle = math.radians(-19.0)
    rx = dx * math.cos(angle) - dy * math.sin(angle)
    ry = dx * math.sin(angle) + dy * math.cos(angle)
    rr = np.sqrt(rx * rx + (ry / 0.36) ** 2)
    t = np.clip((rr - 1.22) / (2.32 - 1.22), 0.0, 1.0)
    tex_x = t * (profile.shape[0] - 1)
    x0 = np.floor(tex_x).astype(np.int32)
    x1 = np.minimum(x0 + 1, profile.shape[0] - 1)
    fx = (tex_x - x0)[..., None]
    sample = profile[x0] * (1.0 - fx) + profile[x1] * fx
    # miękkie krawędzie: żadnych wyciętych nożyczkami pasm
    band = _smoothstep(1.20, 1.25, rr) * (1.0 - _smoothstep(2.29, 2.34, rr))
    alpha = sample[..., 3] * band
    color = sample[..., :3] * 1.75
    # delikatne zróżnicowanie blasku wzdłuż pierścieni (nie jednolita wstęga)
    color *= (0.92 + 0.08 * np.sin(np.arctan2(ry, rx) * 5.0 + rr * 2.0))[..., None]
    # cień planety pada tylko na dalszą połowę pierścieni (za planetą)
    lx, ly = -0.58, -0.42
    ln = math.hypot(lx, ly)
    ax, ay = -lx / ln, -ly / ln
    along = dx * ax + dy * ay
    across = np.abs(dx * ay - dy * ax)
    shadow = 1.0 - 0.60 * (
        _smoothstep(-0.02, 0.20, along)
        * (1.0 - _smoothstep(0.78, 1.00, across))
    )
    color *= shadow[..., None]
    rgba = np.zeros((size, size, 4), np.float32)
    rgba[..., :3] = np.where(
        alpha[..., None] > 0.004, np.clip(color, 0.0, 1.0), 0.0
    )
    rgba[..., 3] = np.clip(alpha * 0.97, 0.0, 1.0)
    arr = Image.fromarray((rgba * 255.0).astype(np.uint8), "RGBA")
    back = np.asarray(arr).copy()
    front = np.asarray(arr).copy()
    back[ry > 0] = 0
    front[ry <= 0] = 0
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.alpha_composite(Image.fromarray(back, "RGBA"))
    out.alpha_composite(image)
    out.alpha_composite(Image.fromarray(front, "RGBA"))
    return out.filter(ImageFilter.GaussianBlur(size * 0.0006))


def _build_real_planet(world: str, spec: dict) -> Image.Image | None:
    """Planeta z prawdziwej mapy: sfera, światło liniowe, chmury i atmosfera."""
    tex = _texture(spec["map"])
    if tex is None:
        return None
    size = PLANET_SIZE * PLANET_SUPERSAMPLE
    radius = spec.get("radius", 0.455)
    dx, dy, nz, dist, inside, u, v = _sphere_coords(
        size, radius, spec["lon"], spec["tilt"]
    )
    albedo = _srgb_to_linear(_sample_map(tex, u, v))

    light = np.array((-0.58, -0.42, 0.70), np.float32)
    light /= np.linalg.norm(light)
    dot = dx * light[0] + dy * light[1] + nz * light[2]
    lambert = np.clip((dot + 0.035) / 1.035, 0.0, 1.0)
    shade = 0.006 + 1.05 * lambert ** spec.get("light_power", 1.05)
    surface = albedo * shade[..., None]

    # chmury: rzucają cień na powierzchnię i są oświetlone tym samym słońcem
    clouds_name = spec.get("clouds")
    if clouds_name:
        cloud_tex = _texture(clouds_name)
        if cloud_tex is not None:
            cloud_rgb = _sample_map(cloud_tex, u + 0.004, v)
            cloud_a = np.clip(_luminance(cloud_rgb) * 1.55 - 0.06, 0.0, 1.0) ** 0.85
            shadow_a = np.clip(
                _luminance(_sample_map(cloud_tex, u + 0.020, v + 0.004)) * 1.4, 0.0, 1.0
            )
            surface *= 1.0 - 0.32 * shadow_a[..., None]
            cloud_lit = 0.05 + 0.95 * lambert ** 0.85
            cloud_col = np.array((0.94, 0.96, 1.0), np.float32) * cloud_lit[..., None]
            a = (cloud_a * 0.94 * inside)[..., None]
            surface = surface * (1.0 - a) + cloud_col * a

    # nocne światła miast po ciemnej stronie
    night_name = spec.get("night")
    if night_name:
        night_tex = _texture(night_name)
        if night_tex is not None:
            lights = _srgb_to_linear(_sample_map(night_tex, u, v))
            visible = np.clip(1.0 - lambert / 0.18, 0.0, 1.0) ** 1.4
            surface += lights * (visible * 1.8)[..., None]

    # odbicie słońca na oceanach; ląd pozostaje matowy
    spec_name = spec.get("specular")
    if spec_name:
        spec_tex = _texture(spec_name)
        if spec_tex is not None:
            mask = np.clip(_luminance(_sample_map(spec_tex, u, v)) * 1.25, 0.0, 1.0)
            half = light + np.array((0.0, 0.0, 1.0), np.float32)
            half /= np.linalg.norm(half)
            ndoth = np.clip(dx * half[0] + dy * half[1] + nz * half[2], 0.0, 1.0)
            gloss = mask * (ndoth ** 200) * 0.55 * lambert
            surface += np.array((1.0, 0.97, 0.92), np.float32) * gloss[..., None]

    # kolor istnieje tylko na tarczy — poza nią liczy się wyłącznie poświata
    surface *= inside[..., None]
    color = _linear_to_srgb(surface)

    atmo = spec.get("atmosphere")
    halo = None
    if atmo:
        atmo_col = np.array(atmo, np.float32)
        rim = np.exp(-(((1.0 - dist) / 0.045) ** 2)) * inside
        haze = np.exp(-(((1.0 - dist) / 0.140) ** 2)) * inside
        color = color + atmo_col * (
            (rim * 0.45 + haze * 0.55) * (0.10 + 0.90 * lambert) * spec.get("atmo_gain", 0.5)
        )[..., None]
        halo = np.exp(-np.clip(dist - 1.0, 0.0, None) * 11.0) * (dist > 0.982)
        # poświata musi wygasnąć przed krawędzią obrazka (bez kwadratowej obwódki)
        halo *= 1.0 - _smoothstep(1.0, 1.085, dist)
        # jaśniejsza po stronie słońca — tak wygląda prawdziwa atmosfera
        halo_light = 0.30 + 0.70 * lambert
        color = color + atmo_col * (
            halo * spec.get("halo_gain", 0.2) * halo_light
        )[..., None]

    halo_alpha = 0.0
    if halo is not None:
        halo_alpha = halo * spec.get("halo_gain", 0.0) * (0.30 + 0.70 * lambert)
    alpha = np.clip(inside + halo_alpha, 0.0, 1.0)
    # bez koloru w pikselach całkowicie przezroczystych — koniec kolorowych frędzli
    color = np.where(alpha[..., None] > 0.004, color, 0.0)
    rgba = np.zeros((size, size, 4), np.float32)
    rgba[..., :3] = np.clip(color, 0.0, 1.0)
    rgba[..., 3] = alpha
    image = Image.fromarray((rgba * 255.0).astype(np.uint8), "RGBA")
    if spec.get("rings"):
        image = _add_textured_rings(image, radius)
    # BOX (średnia z supersamplingu) zamiast Lanczosa — bez jasnej obwódki
    # powstającej z ujemnych płatków filtra na krawędzi alfy.
    image = image.resize((PLANET_SIZE, PLANET_SIZE), Image.BOX)
    return _sharpen_rgba(image, 115)


def build_planet(world: str, palette: dict) -> Image.Image:
    """Tekstura, normal-mapping, terminator i atmosfera planety."""
    real = REAL_PLANETS.get(world)
    if real is not None:
        built = _build_real_planet(world, real)
        if built is not None:
            return built
    style = SCENES.get(world, {}).get("style", "rock")
    size = PLANET_SIZE * PLANET_SUPERSAMPLE
    rng = np.random.default_rng(abs(hash(world + "planet")) % 2**32)
    if style == "spiral":
        return _spiral_galaxy(PLANET_SIZE, palette, rng)
    if style == "hole":
        return _black_hole(PLANET_SIZE, palette, rng)
    if style == "beam":
        return _quasar(PLANET_SIZE, palette, rng)

    # Saturn musi zmieścić w kadrze pierścienie, więc jego tarcza jest mniejsza
    radius = 0.32 if style == "gas" else 0.46
    dx, dy, dist, inside, nz = _sphere(size, radius=radius)
    texture, emissive, spec_mask, height = _planet_texture(style, size, rng, palette)

    # każde ciało ma lekko inne położenie gwiazdy — terminator się nie powtarza
    tilt = ((abs(hash(world)) % 31) - 15) * math.pi / 180.0
    lx0, ly0, lz0 = PLANET_LIGHT
    lx = lx0 * math.cos(tilt) - ly0 * math.sin(tilt)
    ly = lx0 * math.sin(tilt) + ly0 * math.cos(tilt)
    lz = lz0

    # normal-mapping: kratery i góry naprawdę rzucają cień
    grad_y, grad_x = np.gradient(height)
    nx_s = dx - grad_x * 10.0
    ny_s = dy - grad_y * 10.0
    nz_s = np.maximum(nz, 0.06)
    inv = 1.0 / np.sqrt(nx_s * nx_s + ny_s * ny_s + nz_s * nz_s)
    dot = (nx_s * lx + ny_s * ly + nz_s * lz) * inv
    # miękkie, „zawijane” światło: terminator nie jest ostrą linią
    lambert = np.clip((dot + 0.06) / 1.06, 0.0, 1.0)
    power = 1.55 if style == "rust" else 1.30
    shade = 0.020 + 1.02 * lambert**power
    color = texture * shade[..., None]
    color += texture * 0.020
    night = np.clip(1.0 - lambert * 2.4, 0.0, 1.0)
    color += emissive * (0.30 + 0.70 * night)[..., None]
    # rozproszenie światła w atmosferze: ciepły pas zmierzchu przy terminatorze
    dusk = np.exp(-(((lambert - 0.05) / 0.07) ** 2)) * inside
    color += np.array(palette["accent"], np.float32) / 255.0 * (0.06 * dusk)[..., None]
    if style == "void":
        # tylko cienki sierp na krawędzi — skorupa ma zostać ciemna
        crescent = _smoothstep(0.62, 0.98, lambert)
        color += np.array((0.16, 0.22, 0.34), np.float32) * (0.45 * crescent)[..., None]

    # połysk (ocean, lód, metal)
    view = np.array((0.0, 0.0, 1.0), np.float32)
    light = np.array((lx, ly, lz), np.float32)
    light /= np.linalg.norm(light)
    half = light + view
    half /= np.linalg.norm(half)
    ndoth = np.clip(nx_s * half[0] + ny_s * half[1] + nz_s * half[2], 0.0, 1.0) * inv
    # przy krawędzi normalna jest prawie prostopadła do widza — bez błysku na obwódce
    specular = (ndoth**52 + 0.22 * ndoth**10) * spec_mask * inside
    specular *= np.clip(nz, 0.0, 1.0)
    color += np.array((1.0, 0.99, 0.96), np.float32) * (specular * 0.85)[..., None]

    # kolor tylko na tarczy — poza nią zostaje sama poświata atmosfery
    color *= inside[..., None]
    atmosphere = np.array(palette["accent"], np.float32) / 255.0
    if style == "rock":
        atmosphere = np.array((0.72, 0.76, 0.84), np.float32)
    elif style == "gas":
        atmosphere = np.array((0.95, 0.87, 0.70), np.float32)
    elif style == "rust":
        atmosphere = np.array((0.90, 0.58, 0.38), np.float32)
    elif style == "void":
        atmosphere = np.array((0.42, 0.62, 0.86), np.float32)
    elif style == "ocean":
        atmosphere = np.array((0.36, 0.62, 0.95), np.float32)
    elif style == "gold":
        atmosphere = np.array((1.0, 0.82, 0.42), np.float32)

    # atmosfera tylko po stronie światła: cienki łuk, nie neonowa obwódka
    rim_gain = 0.16
    if style == "void":
        rim_gain = 0.30
    elif style == "ocean":
        rim_gain = 0.24
    elif style in ("cloud", "dream", "gas", "gold"):
        rim_gain = 0.08
    elif style in ("rock", "rust"):
        rim_gain = 0.10
    limb = np.exp(-(((1.0 - dist) / 0.085) ** 2)) * inside
    color += atmosphere * limb[..., None] * (
        rim_gain * (0.02 + 0.98 * lambert) ** 1.2
    )[..., None]

    halo_power = 0.10 if style == "void" else (0.18 if style == "rock" else 0.28)
    halo = (
        np.exp(-np.clip(dist - 1.0, 0.0, None) * 16.0)
        * (dist > 0.99)
        * halo_power
    )
    halo *= 1.0 - _smoothstep(1.0, 1.10, dist)
    # poświata też jest oświetlona: na nocnej krawędzi nie ma jasnej obwódki
    halo *= 0.12 + 0.88 * lambert
    # tylko POZA tarczą — inaczej halo rysuje jasną obwódkę na powierzchni
    halo *= 1.0 - inside
    color += atmosphere * halo[..., None]

    color = np.clip(np.clip(color, 0.0, 1.0) ** 0.96 * 1.04, 0.0, 1.0)
    alpha = np.clip(inside + halo, 0.0, 1.0)
    color = np.where(alpha[..., None] > 0.004, color, 0.0)
    rgba = np.zeros((size, size, 4), np.float32)
    rgba[..., :3] = color
    rgba[..., 3] = alpha
    image = Image.fromarray((rgba * 255).astype(np.uint8), "RGBA")
    if world == "saturn":
        image = _add_rings(image, palette, 0.30)
    image = image.resize((PLANET_SIZE, PLANET_SIZE), Image.BOX)
    # lekkie wyostrzenie po zmniejszeniu: detale nie rozmywają się na miniaturze
    return _sharpen_rgba(image, 140)


SPACE_HERO = 1024


def write_planets(only: list[str] | None = None) -> None:
    """Planety z nowego generatora: mapy 8K dla Układu, pola gęstości dla reszty.

    Stary `build_planet` został w pliku jako odniesienie, ale miniatury,
    banery i karta zakupu korzystają już wyłącznie z tych modeli.
    """
    for world in SPACE_WORLDS:
        if only and world not in only:
            continue
        image = space_hero(world, PLANET_SIZE)
        target = ASSETS / f"planet_{world}.png"
        image.save(target, "PNG", optimize=True)
        print(f"planet_{world}.png  {target.stat().st_size / 1024:.0f} KB")


def write_space_heroes(only: list[str] | None = None) -> None:
    """Większe klatki do cinematicu zakupu i animacji podróży."""
    for world in SPACE_WORLDS:
        if only and world not in only:
            continue
        image = space_hero(world, SPACE_HERO)
        target = ASSETS / f"space_hero_{world}.png"
        image.save(target, "PNG", optimize=True)
        print(f"space_hero_{world}.png  {target.stat().st_size / 1024:.0f} KB")




def write_art(only: list[str] | None = None) -> None:
    """Baner świata do nagłówka areny: wycinek tła przycięty do proporcji 430×120."""
    for world in PALETTES:
        if only and world not in only:
            continue
        source = ASSETS / f"bg_{world}.png"
        if not source.is_file():
            continue
        image = Image.open(source).convert("RGB")
        width, height = image.size
        ratio = ART_W / ART_H
        if width / height > ratio:
            new_w = int(height * ratio)
            box = ((width - new_w) // 2, 0, (width + new_w) // 2, height)
        else:
            new_h = int(width / ratio)
            box = (0, (height - new_h) // 2, width, (height + new_h) // 2)
        target = ASSETS / f"art_{world}.png"
        image.crop(box).resize((ART_W, ART_H), Image.LANCZOS).save(target, "PNG", optimize=True)
        print(f"art_{world}.png  {target.stat().st_size / 1024:.0f} KB")


# --------------------------------------------------------------- emblemat ---


def build_logo(size: int = 288) -> Image.Image:
    """Złota moneta z gwiazdą - ten sam motyw co ikona gry, bez prostokątnego tła."""
    scale = 4
    big = size * scale
    cx = cy = big / 2
    r = big * 0.40

    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    dx = (xx - cx) / r
    dy = (yy - cy) / r
    dist = np.sqrt(dx * dx + dy * dy)
    inside = np.clip((1.0 - dist) * r * 0.55, 0.0, 1.0)  # miękkie AA krawędzi

    # światło z lewej-góry: rozjaśnienie + refleks + przyciemniona dolna krawędź
    light = np.clip(1.02 - 0.46 * (dx * 0.60 + dy * 0.68), 0.42, 1.42)
    rim = np.clip((dist - 0.90) * 9.0, 0.0, 1.0) * np.clip((1.0 - dist) * 14.0, 0.0, 1.0)
    spec = np.clip(1.0 - np.sqrt((dx + 0.36) ** 2 + (dy + 0.42) ** 2) * 2.1, 0.0, 1.0) ** 2
    inner_ring = np.clip(1.0 - np.abs(dist - 0.80) * 34.0, 0.0, 1.0)

    base = np.array([236.0, 192.0, 92.0], dtype=np.float32)
    highlight = np.array([255.0, 246.0, 202.0], dtype=np.float32)

    tone = base[None, None, :] * light[..., None] ** 1.35
    tone += (highlight - base)[None, None, :] * (spec * 0.85 + rim * 0.55)[..., None]
    tone += (highlight - base)[None, None, :] * (inner_ring * 0.12)[..., None]

    rgba = np.zeros((big, big, 4), dtype=np.float32)
    rgba[..., :3] = np.clip(tone, 0.0, 255.0)
    rgba[..., 3] = inside * 255.0
    body = Image.fromarray(rgba.astype(np.uint8), "RGBA")

    # poświata pod monetą
    glow = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    for step in range(14, 0, -1):
        alpha = int(8 + 3 * step)
        gr = r * (1.03 + step * 0.05)
        gdraw.ellipse((cx - gr, cy - gr, cx + gr, cy + gr), fill=(255, 198, 96, alpha))
    glow = glow.filter(ImageFilter.GaussianBlur(big * 0.035))

    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    img.alpha_composite(glow)
    img.alpha_composite(body)
    draw = ImageDraw.Draw(img)

    # obręcz zewnętrzna
    draw.ellipse(
        (cx - r * 0.97, cy - r * 0.97, cx + r * 0.97, cy + r * 0.97),
        outline=(255, 226, 150, 210), width=max(1, int(big * 0.007)),
    )

    # gwiazda: ciemniejszy spód + jasny wierzch, żeby miała grubość
    star_r = r * 0.50
    inner = star_r * 0.45
    points = []
    for i in range(10):
        angle = -math.pi / 2 + i * math.pi / 5
        radius = star_r if i % 2 == 0 else inner
        points.append((cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
    off = big * 0.012
    draw.polygon([(x + off * 0.4, y + off) for x, y in points], fill=(150, 100, 26, 235))
    draw.polygon(points, fill=(255, 248, 220, 255))
    draw.line(points + [points[0]], fill=(255, 255, 240, 255), width=max(1, int(big * 0.004)), joint="curve")

    # refleks na szkle monety
    shine = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shine)
    sdraw.ellipse((cx - r * 0.80, cy - r * 0.92, cx - r * 0.02, cy - r * 0.16), fill=(255, 255, 255, 34))
    shine = shine.filter(ImageFilter.GaussianBlur(big * 0.022))
    img.alpha_composite(Image.composite(shine, Image.new("RGBA", (big, big), (0, 0, 0, 0)), img.getchannel("A")))

    return img.resize((size, size), Image.LANCZOS)


def write_logo() -> None:
    logo = build_logo(288)
    target = ASSETS / "logo.png"
    logo.save(target, "PNG", optimize=True)
    print(f"logo.png  {logo.size[0]}x{logo.size[1]}  {target.stat().st_size / 1024:.1f} KB")


# ------------------------------------------------------------- wordmark ---

WORDMARK_TEXT = "Aurumfall"
WORDMARK_W, WORDMARK_H = 640, 140  # rysowane w 2x, w grze pokazywane w połowie


def _wordmark_font(size: int) -> ImageFont.FreeTypeFont:
    """Najładniejsza dostępna gruba czcionka systemowa (tylko przy generowaniu)."""
    for name in ("seguisb.ttf", "segoeuib.ttf", "bahnschrift.ttf", "arialbd.ttf"):
        path = Path("C:/Windows/Fonts") / name
        if path.is_file():
            try:
                return ImageFont.truetype(str(path), size)
            except OSError:
                continue
    return ImageFont.load_default()


def build_wordmark() -> Image.Image:
    """Złoty napis „Aurumfall”: gradient miodu, poświata i cień.

    Litery są wyśrodkowane w pionie z zapasem na poświatę — wcześniej dolna
    krawędź liter była ucinana przez krawędź obrazka.
    """
    width, height = WORDMARK_W * 2, WORDMARK_H * 2
    font = _wordmark_font(int(height * 0.66))
    spacing = int(height * 0.035)

    mask = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(mask)
    advances = [font.getlength(char) for char in WORDMARK_TEXT]
    total = sum(advances) + spacing * (len(WORDMARK_TEXT) - 1)
    x = (width - total) / 2
    ascent, descent = font.getmetrics()
    baseline = (height - (ascent + descent)) / 2 + ascent
    for char, advance in zip(WORDMARK_TEXT, advances, strict=False):
        draw.text((x, baseline), char, font=font, fill=255, anchor="ls")
        x += advance + spacing
    mask = mask.filter(ImageFilter.GaussianBlur(0.7))

    # gradient: jasny miód u góry, głębokie złoto u dołu
    pixels = np.asarray(mask, dtype=np.float32) / 255.0
    top = np.array([255, 246, 206], dtype=np.float32)
    bottom = np.array([206, 138, 30], dtype=np.float32)
    ramp = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None, None]
    grad = top[None, None, :] * (1 - ramp) + bottom[None, None, :] * ramp
    grad = np.repeat(grad, width, axis=1)
    body = Image.fromarray(np.clip(grad, 0, 255).astype(np.uint8), "RGB")

    out = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    # cień pod literami
    shadow_mask = np.asarray(
        mask.filter(ImageFilter.GaussianBlur(height * 0.022)), dtype=np.float32
    ) * 0.55
    shadow = Image.new("RGBA", (width, height), (2, 5, 11, 255))
    shadow.putalpha(Image.fromarray(shadow_mask.astype(np.uint8), "L"))
    out.alpha_composite(shadow, (0, int(height * 0.035)))
    # złota poświata
    glow_mask = np.asarray(mask.filter(ImageFilter.GaussianBlur(height * 0.05)), dtype=np.float32) * 0.45
    glow = Image.new("RGBA", (width, height), (255, 197, 74, 255))
    glow.putalpha(Image.fromarray(glow_mask.astype(np.uint8), "L"))
    out.alpha_composite(glow)
    # samo złoto
    out.paste(body, (0, 0), mask)
    # refleks na górnej krawędzi liter
    band = np.exp(-(((np.arange(height, dtype=np.float32) / height) - 0.30) ** 2) / (2 * 0.08**2))
    highlight_mask = pixels * band[:, None] * 0.75
    highlight = Image.new("RGBA", (width, height), (255, 252, 235, 255))
    highlight.putalpha(Image.fromarray((highlight_mask * 255.0).astype(np.uint8), "L"))
    out.alpha_composite(highlight)
    return out.resize((WORDMARK_W, WORDMARK_H), Image.LANCZOS)


def write_wordmark() -> None:
    image = build_wordmark()
    target = ASSETS / "wordmark.png"
    image.save(target, "PNG", optimize=True)
    print(f"wordmark.png  {image.size[0]}x{image.size[1]}  {target.stat().st_size / 1024:.1f} KB")


# ------------------------------------------------------------ kosmetyki ---

COSMETIC_SIZE = 192          # portret, nakładka i klatka tła awatara
AVATAR_BG_FRAMES = 6
_PORTRAIT_R = 0.355          # promień portretu (tło widać jako obrączkę wokół)

AVATAR_STYLES: dict[str, dict[str, tuple[int, int, int]]] = {
    "explorer": {
        "sky": (18, 32, 62), "glow": (64, 128, 220), "suit": (42, 58, 92),
        "helmet": (226, 234, 250), "visor": (14, 28, 54), "accent": (255, 198, 96),
    },
    "comet": {
        "sky": (34, 18, 52), "glow": (255, 150, 70), "suit": (92, 52, 30),
        "helmet": (255, 226, 170), "visor": (66, 30, 26), "accent": (255, 214, 120),
    },
    "fox": {
        "sky": (18, 40, 52), "glow": (60, 190, 170), "suit": (196, 108, 56),
        "helmet": (240, 214, 188), "visor": (34, 26, 30), "accent": (255, 206, 122),
    },
    "owl": {
        "sky": (16, 26, 46), "glow": (120, 96, 210), "suit": (96, 84, 148),
        "helmet": (206, 198, 232), "visor": (30, 24, 52), "accent": (255, 214, 130),
    },
    "bot": {
        "sky": (16, 34, 44), "glow": (72, 214, 196), "suit": (70, 96, 112),
        "helmet": (198, 220, 232), "visor": (12, 30, 40), "accent": (126, 244, 220),
    },
    "queen": {
        "sky": (38, 24, 46), "glow": (232, 140, 190), "suit": (110, 60, 96),
        "helmet": (248, 222, 208), "visor": (44, 22, 40), "accent": (255, 208, 116),
    },
    "panda": {
        "sky": (24, 32, 44), "glow": (200, 214, 232), "suit": (54, 60, 72),
        "helmet": (240, 240, 244), "visor": (32, 34, 40), "accent": (255, 214, 150),
    },
    "alien": {
        "sky": (16, 38, 36), "glow": (110, 240, 190), "suit": (26, 74, 66),
        "helmet": (150, 224, 190), "visor": (18, 30, 32), "accent": (198, 255, 120),
    },
    "wizard": {
        "sky": (26, 22, 56), "glow": (150, 130, 255), "suit": (58, 48, 110),
        "helmet": (240, 222, 198), "visor": (30, 22, 52), "accent": (255, 206, 110),
    },
    "knight": {
        "sky": (20, 28, 44), "glow": (140, 180, 240), "suit": (74, 86, 108),
        "helmet": (198, 208, 224), "visor": (22, 28, 38), "accent": (236, 90, 90),
    },
    "slime": {
        "sky": (20, 36, 26), "glow": (140, 255, 130), "suit": (72, 160, 84),
        "helmet": (170, 240, 150), "visor": (24, 44, 28), "accent": (232, 255, 170),
    },
    "dragon": {
        "sky": (32, 22, 26), "glow": (255, 140, 90), "suit": (96, 158, 110),
        "helmet": (140, 208, 150), "visor": (26, 34, 26), "accent": (255, 196, 96),
    },
    "bee": {
        "sky": (40, 34, 12), "glow": (255, 220, 90), "suit": (92, 72, 30),
        "helmet": (255, 214, 90), "visor": (34, 28, 16), "accent": (255, 240, 180),
    },
    "phantom": {
        "sky": (22, 24, 40), "glow": (150, 190, 255), "suit": (70, 90, 130),
        "helmet": (228, 238, 252), "visor": (28, 34, 52), "accent": (180, 220, 255),
    },
    "ninja": {
        "sky": (16, 22, 34), "glow": (120, 150, 220), "suit": (34, 40, 56),
        "helmet": (206, 214, 228), "visor": (20, 24, 34), "accent": (232, 96, 96),
    },
    "yeti": {
        "sky": (20, 32, 46), "glow": (170, 220, 255), "suit": (110, 138, 168),
        "helmet": (238, 246, 252), "visor": (34, 44, 58), "accent": (150, 220, 255),
    },
    "pirate": {
        "sky": (18, 34, 48), "glow": (240, 190, 120), "suit": (70, 44, 40),
        "helmet": (238, 206, 178), "visor": (30, 26, 30), "accent": (255, 198, 96),
    },
    "vampire": {
        "sky": (34, 18, 30), "glow": (230, 110, 130), "suit": (58, 26, 40),
        "helmet": (238, 224, 228), "visor": (34, 14, 24), "accent": (240, 90, 100),
    },
    "pharaoh": {
        "sky": (36, 26, 16), "glow": (255, 204, 110), "suit": (120, 84, 42),
        "helmet": (200, 160, 110), "visor": (36, 26, 18), "accent": (255, 212, 90),
    },
    "unicorn": {
        "sky": (34, 26, 54), "glow": (255, 190, 240), "suit": (120, 96, 150),
        "helmet": (250, 244, 252), "visor": (44, 32, 58), "accent": (255, 214, 140),
    },
    # kosmetyki z betatestów: neonowy, hakerski motyw
    "hacker": {
        "sky": (8, 24, 16), "glow": (60, 255, 140), "suit": (26, 46, 34),
        "helmet": (206, 214, 228), "visor": (12, 20, 16), "accent": (96, 255, 150),
    },
    "glitch": {
        "sky": (20, 14, 34), "glow": (255, 90, 210), "suit": (52, 40, 76),
        "helmet": (214, 226, 240), "visor": (14, 20, 34), "accent": (110, 255, 236),
    },
}

# portrety bety rysujemy sylwetką bazowego awatara, ale w ich własnej palecie
_AVATAR_BASE = {"hacker": "ninja", "glitch": "bot"}

OVERLAY_STYLES = (
    "cat", "crown", "halo", "horns", "phones", "tiara",
    "hat", "party", "flower", "visor", "antenna", "laurel",
    "glasses", "mustache", "beanie", "chef", "bunny", "santa",
    "tophat", "antlers", "flamecrown", "thorncrown",
    "headset", "vr",
)

# przedmioty, które awatar trzyma w dłoni (osobna warstwa nad portretem)
HELD_STYLES = (
    "coin", "wand", "sword", "lantern", "balloon", "bouquet", "crystal", "rocket",
    "key", "cocoa", "lollipop", "pizza", "flag", "umbrella", "orb", "hammer", "fishbowl", "saber",
    "terminal", "usb",
)

# aury: warstwa światła rysowana pod twarzą awatara, widać ją wokół sylwetki
AURA_STYLES: dict[str, dict[str, tuple[int, int, int]]] = {
    "sparks": {"glow": (255, 190, 90), "spark": (255, 248, 214)},
    "hearts": {"glow": (255, 110, 150), "spark": (255, 206, 220)},
    "sunbeam": {"glow": (255, 206, 110), "spark": (255, 244, 198)},
    "butterflies": {"glow": (255, 160, 220), "spark": (255, 226, 246)},
    "frost": {"glow": (140, 214, 255), "spark": (236, 250, 255)},
    "blaze": {"glow": (255, 132, 56), "spark": (255, 216, 148)},
    "shadow": {"glow": (140, 100, 200), "spark": (198, 166, 240)},
    "thunder": {"glow": (140, 180, 255), "spark": (238, 246, 255)},
    "code": {"glow": (60, 255, 140), "spark": (206, 255, 220)},
    "scan": {"glow": (90, 230, 255), "spark": (226, 250, 255)},
}

# maskotki: mały towarzysz na lewym ramieniu awatara
PET_STYLES: dict[str, dict[str, tuple[int, int, int]]] = {
    "star": {"body": (255, 208, 96), "shade": (206, 148, 40), "light": (255, 244, 196)},
    "kitty": {"body": (146, 152, 172), "shade": (104, 110, 132), "light": (236, 240, 250)},
    "parrot": {"body": (72, 200, 190), "shade": (40, 148, 150), "light": (188, 246, 240), "beak": (255, 196, 88)},
    "spirit": {"body": (206, 226, 255), "shade": (150, 176, 214), "light": (250, 253, 255)},
    "microbot": {"body": (168, 184, 206), "shade": (52, 70, 96), "light": (140, 240, 226), "horn": (255, 176, 96)},
    "drakeling": {"body": (122, 190, 128), "shade": (74, 140, 90), "light": (198, 240, 186), "horn": (255, 214, 150)},
    "drone": {"body": (62, 78, 100), "shade": (26, 34, 48), "light": (120, 255, 226)},
    "byte": {"body": (54, 74, 96), "shade": (26, 36, 52), "light": (150, 255, 170)},
}

BG_STYLES: dict[str, dict[str, tuple[int, int, int]]] = {
    "stars": {"top": (16, 22, 56), "bottom": (48, 26, 88), "glow": (120, 156, 255), "accent": (198, 214, 255)},
    "aurora": {"top": (6, 30, 36), "bottom": (10, 58, 58), "glow": (70, 230, 180), "accent": (150, 255, 224)},
    "nebula": {"top": (30, 12, 44), "bottom": (66, 20, 72), "glow": (232, 108, 220), "accent": (255, 170, 240)},
    "gold": {"top": (34, 22, 10), "bottom": (76, 48, 14), "glow": (255, 190, 74), "accent": (255, 226, 158)},
    "ice": {"top": (10, 30, 52), "bottom": (26, 66, 96), "glow": (130, 220, 255), "accent": (214, 246, 255)},
    "fire": {"top": (40, 12, 10), "bottom": (96, 34, 12), "glow": (255, 140, 50), "accent": (255, 196, 90)},
    "ocean": {"top": (6, 22, 44), "bottom": (10, 54, 84), "glow": (70, 170, 240), "accent": (150, 230, 255)},
    "storm": {"top": (18, 20, 34), "bottom": (40, 44, 70), "glow": (120, 140, 200), "accent": (232, 240, 255)},
    "candy": {"top": (48, 16, 38), "bottom": (92, 30, 64), "glow": (255, 150, 200), "accent": (255, 214, 236)},
    "blizzard": {"top": (18, 30, 52), "bottom": (58, 76, 104), "glow": (170, 210, 255), "accent": (236, 248, 255)},
    "rainbow": {"top": (28, 20, 48), "bottom": (58, 44, 92), "glow": (255, 180, 200), "accent": (255, 236, 180)},
    "meteor": {"top": (14, 18, 40), "bottom": (40, 32, 58), "glow": (255, 176, 90), "accent": (255, 224, 170)},
    "amber": {"top": (40, 22, 8), "bottom": (96, 58, 18), "glow": (255, 190, 90), "accent": (255, 232, 176)},
    "lava": {"top": (36, 8, 8), "bottom": (110, 30, 10), "glow": (255, 120, 40), "accent": (255, 208, 120)},
    "blackhole": {"top": (6, 8, 16), "bottom": (18, 14, 34), "glow": (150, 170, 255), "accent": (222, 230, 255)},
    "matrix": {"top": (2, 14, 8), "bottom": (6, 40, 22), "glow": (60, 255, 140), "accent": (130, 255, 170)},
    "cyber": {"top": (10, 8, 32), "bottom": (30, 10, 56), "glow": (255, 90, 210), "accent": (110, 245, 255)},
}


def _disc_mask(size: int, radius: float) -> Image.Image:
    """Miękka maska koła (alpha), używana do portretów i klatek tła."""
    center = (size - 1) / 2.0
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    dist = np.hypot(xx - center, yy - center) / (size * radius)
    alpha = np.clip((1.0 - dist) * size * 0.30, 0.0, 1.0)
    return Image.fromarray((alpha * 255.0).astype(np.uint8), "L")


def _star_points(cx: float, cy: float, outer: float, inner: float, points: int = 5) -> list[tuple[float, float]]:
    path: list[tuple[float, float]] = []
    for index in range(points * 2):
        angle = -math.pi / 2 + index * math.pi / points
        radius = outer if index % 2 == 0 else inner
        path.append((cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
    return path


def _ribbon_points(
    points: list[tuple[float, float]], widths: list[float]
) -> list[tuple[float, float]]:
    """Kontur wstęgi o zmiennej szerokości wzdłuż łamanej (wąsy, poroże, ciernie)."""
    left: list[tuple[float, float]] = []
    right: list[tuple[float, float]] = []
    count = len(points)
    for index, (x, y) in enumerate(points):
        if index == 0:
            tx, ty = points[1][0] - x, points[1][1] - y
        elif index == count - 1:
            tx, ty = x - points[index - 1][0], y - points[index - 1][1]
        else:
            tx, ty = points[index + 1][0] - points[index - 1][0], points[index + 1][1] - points[index - 1][1]
        length = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / length, tx / length
        half = widths[index] * 0.5
        left.append((x + nx * half, y + ny * half))
        right.append((x - nx * half, y - ny * half))
    return left + right[::-1]


def _ribbon(
    draw: ImageDraw.ImageDraw,
    points: list[tuple[float, float]],
    widths: list[float],
    color: tuple[int, ...],
) -> None:
    """Rysuje wstęgę i zaokrągla złącza, żeby łamana nie miała ostrych kantów."""
    draw.polygon(_ribbon_points(points, widths), fill=color)
    for (x, y), width in zip(points, widths, strict=False):
        radius = width * 0.5
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=color)


def _glow_spot(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    radius: float,
    color: tuple[int, ...],
    alpha: int = 220,
) -> None:
    """Miękka poświata pod drobnym motywem (kilka współśrodkowych kół)."""
    for step in range(4, 0, -1):
        pad = radius * (1.0 + step * 0.85)
        draw.ellipse(
            (cx - pad, cy - pad, cx + pad, cy + pad),
            fill=color[:3] + (max(1, int(alpha * 0.07 * (5 - step))),),
        )
    draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill=color[:3] + (alpha,))


def _heart_points(cx: float, cy: float, half: float) -> list[tuple[float, float]]:
    """Gładkie serce z krzywej parametrycznej (zamiast dwóch kółek i trójkąta)."""
    path: list[tuple[float, float]] = []
    for step in range(44):
        t = math.tau * step / 44
        x = 16.0 * math.sin(t) ** 3
        y = 13.0 * math.cos(t) - 5.0 * math.cos(2 * t) - 2.0 * math.cos(3 * t) - math.cos(4 * t)
        path.append((cx + x / 17.0 * half, cy - y / 17.0 * half))
    return path


def _butterfly_tile(half: float, wing: tuple[int, ...], edge: tuple[int, ...]) -> Image.Image:
    """Motyl w osobnym kafelku: skośne skrzydła, ciało i czułki."""
    width = int(math.ceil(half * 2.9)) | 1
    height = int(math.ceil(half * 2.8)) | 1
    tile = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    mx, my = width / 2.0, height / 2.0

    def wing_patch(cx: float, cy: float, rx: float, ry: float, angle: float, fill: tuple[int, ...]) -> None:
        box_w = int(math.ceil(rx * 2)) + 2
        box_h = int(math.ceil(ry * 2)) + 2
        patch = Image.new("RGBA", (box_w, box_h), (0, 0, 0, 0))
        ImageDraw.Draw(patch).ellipse((1, 1, box_w - 2, box_h - 2), fill=fill)
        patch = patch.rotate(angle, expand=True, resample=Image.BICUBIC)
        tile.alpha_composite(patch, (int(cx - patch.width / 2.0), int(cy - patch.height / 2.0)))

    for side in (-1, 1):
        # duże, rozpostarte skrzydła górne i mniejsze dolne
        wing_patch(mx + side * half * 0.54, my - half * 0.16, half * 0.52, half * 0.30, -14 * side, edge)
        wing_patch(mx + side * half * 0.40, my + half * 0.42, half * 0.32, half * 0.23, 22 * side, edge)
        wing_patch(mx + side * half * 0.54, my - half * 0.16, half * 0.44, half * 0.21, -14 * side, wing)
        wing_patch(mx + side * half * 0.40, my + half * 0.42, half * 0.24, half * 0.15, 22 * side, wing)
        wing_patch(mx + side * half * 0.62, my - half * 0.24, half * 0.13, half * 0.09, -14 * side, (255, 255, 255, 175))
    draw = ImageDraw.Draw(tile)
    body = (56, 34, 66, 250)
    draw.ellipse((mx - half * 0.10, my - half * 0.30, mx + half * 0.10, my + half * 0.54), fill=body)
    draw.ellipse((mx - half * 0.09, my - half * 0.62, mx + half * 0.09, my - half * 0.24), fill=body)
    for side in (-1, 1):
        draw.line(
            (mx, my - half * 0.56, mx + side * half * 0.34, my - half * 0.96),
            fill=(56, 34, 66, 225),
            width=max(1, int(half * 0.07)),
        )
    return tile


def _flame(
    draw: ImageDraw.ImageDraw,
    x: float,
    base_y: float,
    height: float,
    half: float,
    outer: tuple[int, ...],
    inner: tuple[int, ...],
) -> None:
    """Płomyk: zewnętrzny kształt i mniejszy, jaśniejszy rdzeń."""
    for scale, color in ((1.0, outer), (0.56, inner)):
        h = height * scale
        hw = half * scale
        draw.polygon([
            (x - hw, base_y),
            (x - hw * 0.86, base_y - h * 0.40),
            (x - hw * 0.36, base_y - h * 0.76),
            (x + hw * 0.04, base_y - h),
            (x + hw * 0.44, base_y - h * 0.66),
            (x + hw * 0.90, base_y - h * 0.30),
            (x + hw, base_y),
        ], fill=color)


def _avatar_backdrop(pal: dict[str, tuple[int, int, int]], size: int) -> Image.Image:
    """Wewnętrzne tło portretu: gradient, poświata i delikatna obrączka."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    dx, dy = xx - 0.5, yy - 0.5
    dist = np.hypot(dx, dy) * 2.0
    sky = np.array(pal["sky"], dtype=np.float32)
    glow = np.array(pal["glow"], dtype=np.float32)
    tone = sky[None, None, :] * (0.55 + 0.75 * (1.0 - yy)[..., None])
    tone += glow[None, None, :] * (np.exp(-(dist**2) / 0.85) * 0.55)[..., None]
    tone *= (1.0 - 0.30 * np.clip(dist - 0.30, 0.0, 1.0))[..., None]
    img = Image.fromarray(np.clip(tone, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    draw = ImageDraw.Draw(img)
    accent = pal["accent"]
    draw.ellipse(
        (size * 0.10, size * 0.10, size * 0.90, size * 0.90),
        outline=accent + (70,), width=max(1, size // 96),
    )
    rng = np.random.default_rng(sum(ord(c) for c in pal["sky"].__str__()))
    for _ in range(16):
        x = float(rng.uniform(0.12, 0.88)) * size
        y = float(rng.uniform(0.12, 0.88)) * size
        radius = float(rng.uniform(0.4, 1.3)) * size / 192
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=(255, 255, 255, 90))
    return img


def build_avatar(style: str, size: int = COSMETIC_SIZE) -> Image.Image:
    """Portret gracza: postać na tle, przycięta do koła (bez emoji, bez PIL w grze)."""
    wanted = style
    pal = AVATAR_STYLES[style]
    style = _AVATAR_BASE.get(style, style)
    big = size * 2
    u = big / 192.0  # rysujemy w siatce 192, potem zmniejszamy dla wygładzenia
    layer = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx = cy = 96.0 * u
    head = 62.0 * u

    if style == "explorer":
        d.ellipse((cx - head * 1.30, cy + head * 0.72, cx + head * 1.30, cy + head * 2.1), fill=pal["suit"] + (255,))
        d.ellipse((cx - head * 1.02, cy + head * 0.70, cx + head * 1.02, cy + head * 1.35), fill=pal["helmet"] + (255,))
        d.ellipse((cx - head, cy - head, cx + head, cy + head), fill=pal["helmet"] + (255,))
        d.ellipse((cx - head * 0.80, cy - head * 0.74, cx + head * 0.80, cy + head * 0.70), fill=pal["visor"] + (255,))
        d.ellipse((cx - head * 0.58, cy - head * 0.56, cx - head * 0.02, cy - head * 0.08), fill=(255, 255, 255, 42))
        d.ellipse((cx - head * 0.30, cy - head * 0.34, cx - head * 0.14, cy - head * 0.20), fill=(255, 255, 255, 190))
        for gx, gy, gr in ((-0.46, 0.30, 0.035), (0.30, 0.42, 0.026), (0.05, 0.14, 0.020)):
            px, py, pr = cx + gx * head, cy + gy * head, gr * head
            d.ellipse((px - pr, py - pr, px + pr, py + pr), fill=(200, 228, 255, 200))
        d.arc((cx - head * 0.99, cy - head * 0.99, cx + head * 0.99, cy + head * 0.99), 150, 390, fill=pal["accent"] + (230,), width=max(1, int(3 * u)))
        d.rounded_rectangle((cx - head * 0.34, cy + head * 0.88, cx + head * 0.34, cy + head * 1.06), radius=4 * u, fill=pal["accent"] + (220,))
    elif style == "comet":
        # ogon komety: szerokie smugi schodzące w lewo-dół, w kadrze portretu
        for angle_deg, length, spread, alpha in (
            (152, 1.02, 0.30, 70), (168, 1.08, 0.22, 55),
            (188, 0.92, 0.16, 40), (140, 0.80, 0.14, 45),
        ):
            angle = math.radians(angle_deg)
            tip = (cx + math.cos(angle) * head * length, cy + math.sin(angle) * head * length)
            d.polygon([
                (cx + head * 0.20, cy - head * spread),
                (tip[0], tip[1]),
                (cx + head * 0.20, cy + head * spread),
            ], fill=(255, 168, 86, alpha))
        for radius, alpha in ((0.98, 35), (0.84, 60), (0.68, 110), (0.54, 225)):
            d.ellipse((cx - head * radius, cy - head * radius, cx + head * radius, cy + head * radius), fill=(255, 196, 118, alpha))
        d.ellipse((cx - head * 0.38, cy - head * 0.38, cx + head * 0.38, cy + head * 0.38), fill=(255, 250, 226, 255))
        d.ellipse((cx - head * 0.22, cy - head * 0.28, cx - head * 0.04, cy - head * 0.08), fill=(255, 255, 255, 235))
        for gx, gy, gr in ((-0.34, 0.46, 0.05), (0.48, 0.34, 0.04), (0.30, 0.60, 0.035), (-0.10, 0.66, 0.03)):
            px, py, pr = cx + gx * head, cy + gy * head, gr * head
            d.ellipse((px - pr, py - pr, px + pr, py + pr), fill=(255, 236, 186, 220))
    elif style == "fox":
        for side in (-1, 1):
            d.polygon([
                (cx + side * head * 0.92, cy - head * 0.18),
                (cx + side * head * 1.22, cy - head * 1.24),
                (cx + side * head * 0.30, cy - head * 0.80),
            ], fill=pal["suit"] + (255,))
            d.polygon([
                (cx + side * head * 0.86, cy - head * 0.32),
                (cx + side * head * 1.04, cy - head * 0.97),
                (cx + side * head * 0.50, cy - head * 0.74),
            ], fill=(255, 176, 148, 235))
        d.ellipse((cx - head * 0.92, cy - head * 0.92, cx + head * 0.92, cy + head * 0.98), fill=pal["suit"] + (255,))
        d.polygon([
            (cx - head * 0.92, cy - head * 0.10), (cx, cy + head * 0.44),
            (cx, cy + head * 0.86), (cx - head * 0.46, cy + head * 0.70),
        ], fill=pal["helmet"] + (255,))
        d.polygon([
            (cx + head * 0.92, cy - head * 0.10), (cx, cy + head * 0.44),
            (cx, cy + head * 0.86), (cx + head * 0.46, cy + head * 0.70),
        ], fill=pal["helmet"] + (255,))
        for side in (-1, 1):
            ex = cx + side * head * 0.38
            d.ellipse((ex - head * 0.20, cy - head * 0.16, ex + head * 0.20, cy + head * 0.10), fill=pal["accent"] + (255,))
            d.ellipse((ex - head * 0.055, cy - head * 0.10, ex + head * 0.055, cy + head * 0.04), fill=(32, 18, 14, 255))
        d.polygon([(cx - head * 0.12, cy + head * 0.34), (cx + head * 0.12, cy + head * 0.34), (cx, cy + head * 0.50)], fill=(38, 22, 26, 255))
        d.arc((cx - head * 0.34, cy + head * 0.34, cx + head * 0.34, cy + head * 0.66), 20, 160, fill=(60, 30, 30, 180), width=max(1, int(2 * u)))
    elif style == "owl":
        for side in (-1, 1):
            d.polygon([
                (cx + side * head * 0.42, cy - head * 0.86),
                (cx + side * head * 1.06, cy - head * 1.18),
                (cx + side * head * 0.86, cy - head * 0.48),
            ], fill=pal["suit"] + (255,))
        d.ellipse((cx - head, cy - head * 0.98, cx + head, cy + head * 1.04), fill=pal["suit"] + (255,))
        d.ellipse((cx - head * 0.60, cy + head * 0.12, cx + head * 0.60, cy + head * 1.02), fill=pal["helmet"] + (150,))
        for side in (-1, 1):
            ex = cx + side * head * 0.36
            ey = cy - head * 0.24
            d.ellipse((ex - head * 0.30, ey - head * 0.30, ex + head * 0.30, ey + head * 0.30), fill=(250, 246, 238, 240))
            d.ellipse((ex - head * 0.17, ey - head * 0.17, ex + head * 0.17, ey + head * 0.17), fill=pal["accent"] + (255,))
            d.ellipse((ex - head * 0.075, ey - head * 0.075, ex + head * 0.075, ey + head * 0.075), fill=(24, 18, 34, 255))
        d.polygon([(cx - head * 0.12, cy + head * 0.06), (cx + head * 0.12, cy + head * 0.06), (cx, cy + head * 0.34)], fill=pal["accent"] + (255,))
        for dy in (0.48, 0.66):
            d.arc((cx - head * 0.42, cy + head * dy - head * 0.10, cx + head * 0.42, cy + head * dy + head * 0.16), 200, 340, fill=(40, 30, 60, 160), width=max(1, int(2 * u)))
    elif style == "bot":
        d.line((cx, cy - head * 0.90, cx, cy - head * 1.32), fill=pal["suit"] + (255,), width=max(2, int(4 * u)))
        d.ellipse((cx - head * 0.13, cy - head * 1.48, cx + head * 0.13, cy - head * 1.22), fill=pal["accent"] + (255,))
        d.rounded_rectangle((cx - head * 0.90, cy - head * 0.94, cx + head * 0.90, cy + head * 0.92), radius=int(22 * u), fill=pal["helmet"] + (255,))
        d.rounded_rectangle((cx - head * 0.70, cy - head * 0.62, cx + head * 0.70, cy + head * 0.16), radius=int(16 * u), fill=pal["visor"] + (255,))
        for side in (-1, 1):
            ex = cx + side * head * 0.30
            d.ellipse((ex - head * 0.12, cy - head * 0.34, ex + head * 0.12, cy - head * 0.10), fill=pal["accent"] + (255,))
        d.rounded_rectangle((cx - head * 0.34, cy + head * 0.36, cx + head * 0.34, cy + head * 0.54), radius=int(8 * u), fill=pal["accent"] + (210,))
        for side in (-1, 1):
            d.rounded_rectangle((cx + side * head * 0.94 - head * 0.10, cy - head * 0.36, cx + side * head * 0.94 + head * 0.10, cy + head * 0.40), radius=int(6 * u), fill=pal["suit"] + (255,))
    elif style == "panda":
        for side in (-1, 1):
            ex = cx + side * head * 0.78
            d.ellipse((ex - head * 0.42, cy - head * 1.16, ex + head * 0.42, cy - head * 0.32), fill=(40, 42, 52, 255))
        d.ellipse((cx - head * 0.98, cy - head * 0.94, cx + head * 0.98, cy + head * 1.00), fill=pal["helmet"] + (255,))
        for side in (-1, 1):
            ex = cx + side * head * 0.36
            d.ellipse((ex - head * 0.30, cy - head * 0.36, ex + head * 0.30, cy + head * 0.08), fill=(38, 40, 50, 255))
            d.ellipse((ex - head * 0.13, cy - head * 0.20, ex + head * 0.13, cy), fill=(252, 252, 254, 255))
            d.ellipse((ex - head * 0.065, cy - head * 0.15, ex + head * 0.065, cy - head * 0.03), fill=(24, 24, 32, 255))
        d.ellipse((cx - head * 0.13, cy + head * 0.22, cx + head * 0.13, cy + head * 0.36), fill=(34, 34, 42, 255))
        d.arc((cx - head * 0.26, cy + head * 0.30, cx + head * 0.26, cy + head * 0.60), 15, 165, fill=(60, 62, 72, 220), width=max(1, int(2 * u)))
    elif style == "alien":
        d.ellipse((cx - head * 1.06, cy - head * 1.14, cx + head * 1.06, cy + head * 0.94), fill=pal["helmet"] + (255,))
        d.ellipse((cx - head * 0.54, cy + head * 0.38, cx + head * 0.54, cy + head * 0.98), fill=pal["suit"] + (255,))
        for side in (-1, 1):
            ex = cx + side * head * 0.38
            d.ellipse((ex - head * 0.32, cy - head * 0.32, ex + head * 0.32, cy + head * 0.14), fill=(12, 20, 26, 255))
            d.ellipse((ex + side * head * 0.10 - head * 0.09, cy - head * 0.24, ex + side * head * 0.10 + head * 0.09, cy - head * 0.02), fill=(190, 255, 242, 235))
        d.arc((cx - head * 0.24, cy + head * 0.36, cx + head * 0.24, cy + head * 0.60), 15, 165, fill=(30, 64, 54, 200), width=max(1, int(2 * u)))
        for gx, gy, gr in ((-0.62, 0.20, 0.05), (0.56, 0.10, 0.04), (0.18, -0.62, 0.035)):
            px, py, pr = cx + gx * head, cy + gy * head, gr * head
            d.ellipse((px - pr, py - pr, px + pr, py + pr), fill=(214, 255, 234, 170))
    elif style == "wizard":
        d.ellipse((cx - head * 1.00, cy + head * 0.42, cx + head * 1.00, cy + head * 1.30), fill=pal["suit"] + (255,))
        d.ellipse((cx - head * 0.80, cy - head * 0.98, cx + head * 0.80, cy + head * 0.88), fill=pal["helmet"] + (255,))
        d.pieslice((cx - head * 0.86, cy - head * 1.04, cx + head * 0.86, cy + head * 0.10), 180, 360, fill=(74, 66, 104, 255))
        d.polygon([(cx - head * 0.58, cy + head * 0.24), (cx + head * 0.58, cy + head * 0.24), (cx, cy + head * 1.08)], fill=(242, 244, 250, 255))
        for side in (-1, 1):
            ex = cx + side * head * 0.24
            d.ellipse((ex - head * 0.09, cy - head * 0.22, ex + head * 0.09, cy + head * 0.02), fill=(250, 248, 244, 255))
            d.ellipse((ex - head * 0.045, cy - head * 0.16, ex + head * 0.045, cy - head * 0.02), fill=(52, 38, 72, 255))
        d.arc((cx - head * 0.20, cy + head * 0.10, cx + head * 0.20, cy + head * 0.30), 20, 160, fill=(196, 120, 120, 210), width=max(1, int(2 * u)))
    elif style == "knight":
        d.ellipse((cx - head * 1.02, cy + head * 0.66, cx + head * 1.02, cy + head * 1.34), fill=pal["suit"] + (255,))
        d.polygon([(cx + head * 0.02, cy - head * 1.00), (cx - head * 0.18, cy - head * 1.34), (cx + head * 0.52, cy - head * 1.46), (cx + head * 0.34, cy - head * 0.98)], fill=pal["accent"] + (255,))
        d.rounded_rectangle((cx - head * 0.86, cy - head * 0.98, cx + head * 0.86, cy + head * 0.90), radius=int(30 * u), fill=pal["helmet"] + (255,))
        d.rectangle((cx - head * 0.64, cy - head * 0.26, cx + head * 0.64, cy + head * 0.08), fill=pal["visor"] + (255,))
        d.line((cx, cy - head * 0.98, cx, cy - head * 0.30), fill=(122, 134, 154, 255), width=max(1, int(2 * u)))
        d.line((cx - head * 0.60, cy + head * 0.34, cx + head * 0.60, cy + head * 0.34), fill=(122, 134, 154, 255), width=max(1, int(2 * u)))
        d.line((cx - head * 0.30, cy - head * 0.09, cx + head * 0.30, cy - head * 0.09), fill=pal["accent"] + (200,), width=max(1, int(2 * u)))
        for gx, gy in ((-0.66, -0.62), (0.66, -0.62), (-0.66, 0.58), (0.66, 0.58)):
            px, py, pr = cx + gx * head, cy + gy * head, head * 0.05
            d.ellipse((px - pr, py - pr, px + pr, py + pr), fill=(150, 162, 182, 220))
    elif style == "slime":
        d.ellipse((cx - head * 1.06, cy - head * 0.72, cx + head * 1.06, cy + head * 1.14), fill=pal["helmet"] + (255,))
        d.ellipse((cx - head * 0.74, cy + head * 0.10, cx + head * 0.74, cy + head * 0.70), fill=pal["suit"] + (80,))
        for gx, gr in ((-0.88, 0.18), (0.82, 0.15)):
            d.ellipse((cx + gx * head - head * gr, cy + head * 0.86, cx + gx * head + head * gr, cy + head * 1.16), fill=pal["helmet"] + (255,))
        d.ellipse((cx - head * 0.58, cy - head * 0.54, cx - head * 0.14, cy - head * 0.14), fill=(255, 255, 255, 90))
        for side in (-1, 1):
            ex = cx + side * head * 0.34
            d.ellipse((ex - head * 0.16, cy - head * 0.24, ex + head * 0.16, cy + head * 0.06), fill=(250, 252, 240, 255))
            d.ellipse((ex - head * 0.07, cy - head * 0.16, ex + head * 0.07, cy), fill=(30, 62, 34, 255))
        d.arc((cx - head * 0.26, cy + head * 0.16, cx + head * 0.26, cy + head * 0.46), 15, 165, fill=(30, 62, 34, 190), width=max(1, int(2 * u)))
    elif style == "dragon":
        for side in (-1, 1):
            d.polygon([(cx + side * head * 0.44, cy - head * 0.74), (cx + side * head * 0.88, cy - head * 1.34), (cx + side * head * 0.92, cy - head * 0.48)], fill=pal["accent"] + (255,))
        d.ellipse((cx - head * 0.94, cy - head * 0.92, cx + head * 0.94, cy + head * 1.00), fill=pal["helmet"] + (255,))
        d.ellipse((cx - head * 0.56, cy + head * 0.14, cx + head * 0.56, cy + head * 0.84), fill=pal["suit"] + (255,))
        for side in (-1, 1):
            ex = cx + side * head * 0.34
            ey = cy - head * 0.26
            d.ellipse((ex - head * 0.24, ey - head * 0.18, ex + head * 0.24, ey + head * 0.18), fill=(250, 248, 220, 240))
            d.ellipse((ex - head * 0.06, ey - head * 0.16, ex + head * 0.06, ey + head * 0.16), fill=(34, 40, 30, 255))
            nx = cx + side * head * 0.22
            d.ellipse((nx - head * 0.06, cy + head * 0.28, nx + head * 0.06, cy + head * 0.38), fill=(28, 36, 28, 255))
        d.line((cx - head * 0.30, cy + head * 0.56, cx + head * 0.30, cy + head * 0.56), fill=(40, 52, 40, 220), width=max(1, int(2 * u)))
        for side in (-1, 1):
            d.polygon([(cx + side * head * 0.30, cy + head * 0.58), (cx + side * head * 0.16, cy + head * 0.58), (cx + side * head * 0.23, cy + head * 0.80)], fill=(248, 250, 244, 255))
    elif style == "bee":
        d.ellipse((cx - head, cy - head, cx + head, cy + head * 1.02), fill=pal["helmet"] + (255,))
        for yy0 in (-0.34, 0.22):
            d.rectangle((
                cx - head * 0.92, cy + head * yy0 - head * 0.10,
                cx + head * 0.92, cy + head * yy0 + head * 0.10,
            ), fill=(52, 44, 26, 255))
        for side in (-1, 1):
            ex = cx + side * head * 0.34
            d.ellipse((ex - head * 0.26, cy - head * 0.34, ex + head * 0.26, cy + head * 0.06), fill=(28, 24, 18, 255))
            d.ellipse((ex - head * 0.10, cy - head * 0.24, ex + head * 0.04, cy - head * 0.10), fill=(255, 255, 255, 235))
            tip_x, tip_y = cx + side * head * 0.34, cy - head * 0.92
            d.line((cx + side * head * 0.16, cy - head * 0.74, tip_x, tip_y), fill=(60, 50, 30, 255), width=max(1, int(2 * u)))
            d.ellipse((tip_x - head * 0.07, tip_y - head * 0.07, tip_x + head * 0.07, tip_y + head * 0.07), fill=pal["accent"] + (255,))
        d.arc((cx - head * 0.22, cy + head * 0.30, cx + head * 0.22, cy + head * 0.56), 20, 160, fill=(60, 48, 26, 235), width=max(1, int(2 * u)))
    elif style == "phantom":
        d.ellipse((cx - head * 0.92, cy + head * 0.40, cx + head * 0.92, cy + head * 1.90), fill=pal["suit"] + (200,))
        d.ellipse((cx - head * 0.86, cy - head * 0.98, cx + head * 0.86, cy + head * 0.62), fill=pal["helmet"] + (235,))
        for side in (-1, 1):
            ex = cx + side * head * 0.32
            d.ellipse((ex - head * 0.20, cy - head * 0.34, ex + head * 0.16, cy + head * 0.12), fill=(36, 46, 66, 255))
            d.ellipse((ex - head * 0.10, cy - head * 0.24, ex + head * 0.06, cy - head * 0.04), fill=pal["glow"] + (230,))
        d.ellipse((cx - head * 0.14, cy + head * 0.30, cx + head * 0.14, cy + head * 0.48), fill=(46, 58, 82, 210))
        d.arc((cx - head * 0.34, cy + head * 0.06, cx + head * 0.34, cy + head * 0.46), 200, 340, fill=(60, 74, 104, 160), width=max(1, int(2 * u)))
    elif style == "ninja":
        d.ellipse((cx - head * 1.02, cy - head * 1.02, cx + head * 1.02, cy + head * 1.04), fill=(30, 36, 52, 255))
        d.ellipse((cx - head * 0.96, cy + head * 0.58, cx + head * 0.96, cy + head * 1.90), fill=(24, 30, 44, 255))
        d.rectangle((cx - head * 0.94, cy - head * 0.28, cx + head * 0.94, cy + head * 0.18), fill=pal["helmet"] + (255,))
        for side in (-1, 1):
            ex = cx + side * head * 0.34
            d.ellipse((ex - head * 0.16, cy - head * 0.18, ex + head * 0.16, cy + head * 0.08), fill=(28, 32, 46, 255))
            d.ellipse((ex - head * 0.06, cy - head * 0.12, ex + head * 0.04, cy - head * 0.02), fill=(240, 246, 255, 235))
        d.rectangle((cx - head * 0.94, cy - head * 0.28, cx + head * 0.94, cy - head * 0.20), fill=pal["accent"] + (235,))
        d.arc((cx - head * 0.30, cy - head * 0.12, cx + head * 0.30, cy + head * 0.22), 20, 160, fill=(120, 130, 150, 180), width=max(1, int(2 * u)))
    elif style == "yeti":
        d.ellipse((cx - head * 1.04, cy - head * 1.02, cx + head * 1.04, cy + head * 1.06), fill=pal["helmet"] + (255,))
        for gx, gy, gr in ((-0.62, -0.72, 0.22), (0.60, -0.74, 0.20), (-0.86, -0.24, 0.18), (0.86, -0.20, 0.17), (0.0, -0.94, 0.20)):
            px, py, pr = cx + gx * head, cy + gy * head, gr * head
            d.ellipse((px - pr, py - pr, px + pr, py + pr), fill=pal["helmet"] + (255,))
        for side in (-1, 1):
            ex = cx + side * head * 0.36
            d.ellipse((ex - head * 0.18, cy - head * 0.26, ex + head * 0.18, cy + head * 0.10), fill=(38, 50, 66, 255))
            d.ellipse((ex - head * 0.07, cy - head * 0.18, ex + head * 0.03, cy - head * 0.06), fill=(235, 248, 255, 235))
        d.ellipse((cx - head * 0.18, cy + head * 0.30, cx + head * 0.18, cy + head * 0.46), fill=(58, 74, 96, 235))
        for side in (-1, 1):
            d.polygon([
                (cx + side * head * 0.34, cy + head * 0.42),
                (cx + side * head * 0.46, cy + head * 0.62),
                (cx + side * head * 0.22, cy + head * 0.52),
            ], fill=(246, 252, 255, 235))
    elif style == "pirate":
        d.ellipse((cx - head, cy + head * 0.52, cx + head, cy + head * 1.90), fill=pal["suit"] + (255,))
        d.ellipse((cx - head * 0.94, cy - head * 0.96, cx + head * 0.94, cy + head * 0.94), fill=pal["helmet"] + (255,))
        d.pieslice((cx - head, cy - head * 1.12, cx + head, cy + head * 0.02), 180, 360, fill=(188, 64, 70, 255))
        d.rectangle((cx - head * 0.92, cy - head * 0.18, cx + head * 0.92, cy - head * 0.02), fill=(150, 44, 52, 255))
        d.line((cx - head * 0.70, cy - head * 0.22, cx + head * 0.78, cy + head * 0.04), fill=(34, 30, 36, 255), width=max(1, int(3 * u)))
        d.ellipse((cx + head * 0.10, cy - head * 0.24, cx + head * 0.60, cy + head * 0.16), fill=(34, 30, 36, 255))
        d.ellipse((cx - head * 0.48, cy - head * 0.16, cx - head * 0.14, cy + head * 0.10), fill=(250, 248, 244, 255))
        d.ellipse((cx - head * 0.40, cy - head * 0.10, cx - head * 0.24, cy + head * 0.04), fill=(52, 34, 28, 255))
        d.ellipse((cx - head * 0.20, cy + head * 0.30, cx + head * 0.20, cy + head * 0.50), fill=(120, 66, 54, 220))
        d.ellipse((cx + head * 0.78, cy + head * 0.20, cx + head * 0.92, cy + head * 0.42), outline=pal["accent"] + (255,), width=max(1, int(3 * u)))
    elif style == "vampire":
        d.ellipse((cx - head * 1.02, cy + head * 0.50, cx + head * 1.02, cy + head * 1.90), fill=pal["suit"] + (255,))
        d.ellipse((cx - head * 0.92, cy - head * 0.96, cx + head * 0.92, cy + head * 0.96), fill=pal["helmet"] + (255,))
        d.pieslice((cx - head * 0.98, cy - head * 1.05, cx + head * 0.98, cy + head * 0.10), 170, 370, fill=(32, 18, 28, 255))
        d.polygon([(cx - head * 0.24, cy - head * 0.86), (cx, cy - head * 0.44), (cx + head * 0.24, cy - head * 0.86)], fill=(32, 18, 28, 255))
        for side in (-1, 1):
            ex = cx + side * head * 0.32
            d.ellipse((ex - head * 0.16, cy - head * 0.18, ex + head * 0.16, cy + head * 0.08), fill=(196, 40, 56, 255))
            d.ellipse((ex - head * 0.05, cy - head * 0.12, ex + head * 0.05, cy), fill=(40, 10, 16, 255))
        d.arc((cx - head * 0.28, cy + head * 0.24, cx + head * 0.28, cy + head * 0.54), 200, 340, fill=(120, 36, 48, 235), width=max(1, int(2 * u)))
        for side in (-1, 1):
            d.polygon([
                (cx + side * head * 0.16, cy + head * 0.34),
                (cx + side * head * 0.08, cy + head * 0.34),
                (cx + side * head * 0.12, cy + head * 0.52),
            ], fill=(255, 252, 248, 255))
    elif style == "pharaoh":
        d.ellipse((cx - head * 1.02, cy + head * 0.54, cx + head * 1.02, cy + head * 1.90), fill=pal["suit"] + (255,))
        for side in (-1, 1):
            d.polygon([
                (cx + side * head * 0.60, cy - head * 0.86),
                (cx + side * head * 1.06, cy + head * 0.30),
                (cx + side * head * 1.02, cy + head * 0.82),
                (cx + side * head * 0.58, cy + head * 0.60),
            ], fill=(64, 96, 168, 255))
            for step in range(3):
                d.line((
                    cx + side * (0.66 + step * 0.12) * head, cy - head * 0.78,
                    cx + side * (0.70 + step * 0.12) * head, cy + head * 0.72,
                ), fill=pal["accent"] + (235,), width=max(1, int(3 * u)))
        d.ellipse((cx - head * 0.64, cy - head * 0.78, cx + head * 0.64, cy + head * 0.72), fill=pal["helmet"] + (255,))
        d.rectangle((cx - head * 0.62, cy - head * 0.88, cx + head * 0.62, cy - head * 0.58), fill=(64, 96, 168, 255))
        d.rectangle((cx - head * 0.62, cy - head * 0.74, cx + head * 0.62, cy - head * 0.64), fill=pal["accent"] + (255,))
        for side in (-1, 1):
            ex = cx + side * head * 0.24
            d.ellipse((ex - head * 0.15, cy - head * 0.20, ex + head * 0.15, cy + head * 0.06), fill=(250, 248, 240, 255))
            d.ellipse((ex - head * 0.07, cy - head * 0.14, ex + head * 0.07, cy), fill=(48, 36, 24, 255))
            d.line((ex - head * 0.15, cy - head * 0.28, ex + head * 0.15, cy - head * 0.28), fill=(48, 36, 24, 255), width=max(1, int(2 * u)))
        d.arc((cx - head * 0.22, cy + head * 0.26, cx + head * 0.22, cy + head * 0.52), 200, 340, fill=(120, 82, 52, 235), width=max(1, int(2 * u)))
        d.rectangle((cx - head * 0.08, cy + head * 0.44, cx + head * 0.08, cy + head * 0.78), fill=(58, 42, 28, 235))
    elif style == "unicorn":
        d.ellipse((cx - head * 0.98, cy - head * 0.94, cx + head * 0.98, cy + head * 1.02), fill=pal["helmet"] + (255,))
        d.polygon([
            (cx - head * 0.20, cy - head * 0.78), (cx + head * 0.16, cy - head * 0.78),
            (cx - head * 0.02, cy - head * 1.44),
        ], fill=pal["accent"] + (255,))
        for step in range(4):
            yy0 = cy - head * (0.94 + step * 0.12)
            d.line((cx - head * 0.12, yy0, cx + head * 0.08, yy0 + head * 0.05), fill=(250, 226, 176, 235), width=max(1, int(1.4 * u)))
        for side in (-1, 1):
            ex = cx + side * head * 0.56
            d.polygon([
                (ex - head * 0.16, cy - head * 0.82), (ex + head * 0.04, cy - head * 1.18),
                (ex + head * 0.20, cy - head * 0.76),
            ], fill=pal["helmet"] + (255,))
            d.polygon([
                (ex - head * 0.05, cy - head * 0.86), (ex + head * 0.04, cy - head * 1.06),
                (ex + head * 0.12, cy - head * 0.84),
            ], fill=(246, 176, 208, 255))
        for step in range(4):
            yy0 = cy - head * (0.10 + step * 0.26)
            d.ellipse((
                cx - head * (0.96 - step * 0.04), yy0 - head * 0.16,
                cx - head * 0.50, yy0 + head * 0.16,
            ), fill=(246, 168, 226, 210))
        for side in (-1, 1):
            ex = cx + side * head * 0.32
            d.ellipse((ex - head * 0.13, cy - head * 0.22, ex + head * 0.13, cy + head * 0.04), fill=(70, 52, 88, 255))
            d.ellipse((ex - head * 0.06, cy - head * 0.16, ex + head * 0.02, cy - head * 0.06), fill=(255, 255, 255, 240))
        d.ellipse((cx - head * 0.10, cy + head * 0.30, cx + head * 0.10, cy + head * 0.40), fill=(246, 186, 210, 235))
    else:  # queen
        # ramiona i peleryna
        d.ellipse((cx - head * 1.22, cy + head * 0.62, cx + head * 1.22, cy + head * 2.0), fill=pal["suit"] + (255,))
        d.ellipse((cx - head * 0.90, cy + head * 0.80, cx + head * 0.90, cy + head * 1.90), fill=(48, 26, 52, 255))
        # włosy za twarzą, z miękkimi pasmami po bokach
        d.ellipse((cx - head * 0.86, cy - head * 1.10, cx + head * 0.86, cy + head * 0.90), fill=(58, 30, 58, 255))
        for side in (-1, 1):
            d.ellipse((
                cx + side * head * 0.60 - head * 0.30, cy - head * 0.30,
                cx + side * head * 0.60 + head * 0.30, cy + head * 0.98,
            ), fill=(58, 30, 58, 255))
        # twarz
        d.ellipse((cx - head * 0.56, cy - head * 0.72, cx + head * 0.56, cy + head * 0.62), fill=pal["helmet"] + (255,))
        # grzywka i złoty diadem
        d.pieslice((cx - head * 0.58, cy - head * 0.86, cx + head * 0.58, cy + head * 0.16), 190, 350, fill=(74, 36, 68, 255))
        d.arc((cx - head * 0.56, cy - head * 0.74, cx + head * 0.56, cy - head * 0.02), 200, 340, fill=pal["accent"] + (255,), width=max(2, int(4 * u)))
        # oczy i uśmiech
        for side in (-1, 1):
            ex = cx + side * head * 0.22
            d.ellipse((ex - head * 0.10, cy - head * 0.16, ex + head * 0.10, cy + head * 0.04), fill=(250, 246, 240, 255))
            d.ellipse((ex - head * 0.05, cy - head * 0.10, ex + head * 0.05, cy + head * 0.02), fill=(56, 30, 52, 255))
        d.arc((cx - head * 0.16, cy + head * 0.14, cx + head * 0.16, cy + head * 0.38), 20, 160, fill=(214, 96, 124, 220), width=max(1, int(2 * u)))
        # kolczyki
        for side in (-1, 1):
            ex = cx + side * head * 0.58
            d.ellipse((ex - head * 0.06, cy + head * 0.14, ex + head * 0.06, cy + head * 0.26), fill=pal["accent"] + (255,))

    if wanted == "glitch":
        # rozjechane pasy RGB, jak przy uszkodzonym sygnale
        for offset_y, width, alpha in ((58, 92, 70), (104, 128, 60), (142, 72, 66)):
            d.rectangle((
                cx - width * u / 2 + 6 * u, offset_y * u,
                cx + width * u / 2 - 6 * u, (offset_y + 3.4) * u,
            ), fill=(255, 70, 200, alpha))
            d.rectangle((
                cx - width * u / 2 - 4 * u, (offset_y + 4.6) * u,
                cx + width * u / 2 + 4 * u, (offset_y + 6.4) * u,
            ), fill=(70, 255, 236, alpha))
    elif wanted == "hacker":
        # zielone linijki kodu przy prawej krawędzi portretu
        for index in range(5):
            top = (58 + index * 10) * u
            right = (40 + (index % 3) * 9) * u
            d.rectangle((
                cx + 24 * u, top, cx + right, top + 2.2 * u,
            ), fill=(96, 255, 150, 145))

    portrait = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    portrait.alpha_composite(_avatar_backdrop(pal, big))
    portrait.alpha_composite(layer)
    # poświata pod portretem, widoczna na zewnątrz koła
    glow = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for step in range(10, 0, -1):
        gr = (96.0 * _PORTRAIT_R + step * 1.6) * u
        gd.ellipse((cx - gr, cy - gr, cx + gr, cy + gr), fill=pal["glow"] + (10,))
    glow = glow.filter(ImageFilter.GaussianBlur(big * 0.02))
    out = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    out.alpha_composite(glow)
    out.alpha_composite(portrait)
    # przycięcie do koła (bez dodatkowej obrączki - rysowała się w środku twarzy)
    out.putalpha(Image.composite(out.getchannel("A"), Image.new("L", (big, big), 0), _disc_mask(big, _PORTRAIT_R + 0.012)))
    return out.resize((size, size), Image.LANCZOS)


def build_overlay(style: str, size: int = COSMETIC_SIZE) -> Image.Image:
    """Nakładka na portret: uszy, korona, aureola, rogi, słuchawki albo tiara."""
    big = size * 2
    u = big / 192.0
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx = 96.0 * u
    gold = (255, 204, 108)
    gold_light = (255, 242, 200)

    if style == "cat":
        for side in (-1, 1):
            base_x = cx + side * 26 * u
            d.polygon([
                (base_x - 20 * u, 62 * u), (base_x - 4 * u, 12 * u), (base_x + 22 * u, 50 * u),
            ], fill=(52, 42, 62, 255))
            d.polygon([
                (base_x - 15 * u, 56 * u), (base_x - 4 * u, 24 * u), (base_x + 15 * u, 48 * u),
            ], fill=(255, 170, 190, 255))
        d.arc((cx - 50 * u, 34 * u, cx + 50 * u, 96 * u), 200, 340, fill=(52, 42, 62, 255), width=int(6 * u))
    elif style == "crown":
        d.polygon([
            (cx - 40 * u, 52 * u), (cx - 40 * u, 16 * u), (cx - 22 * u, 32 * u),
            (cx - 8 * u, 8 * u), (cx + 8 * u, 30 * u), (cx + 24 * u, 10 * u),
            (cx + 40 * u, 34 * u), (cx + 40 * u, 52 * u),
        ], fill=gold + (255,))
        d.rectangle((cx - 40 * u, 50 * u, cx + 40 * u, 62 * u), fill=(214, 152, 52, 255))
        for gx in (-40, -8, 24, 40):
            d.ellipse((cx + gx * u - 4 * u, 20 * u, cx + gx * u + 4 * u, 28 * u), fill=gold_light + (255,))
        d.ellipse((cx - 5 * u, 46 * u, cx + 5 * u, 56 * u), fill=(255, 96, 128, 255))
        d.line((cx - 40 * u, 52 * u, cx + 40 * u, 52 * u), fill=gold_light + (255,), width=max(1, int(1.5 * u)))
    elif style == "halo":
        cy_halo = 34 * u
        for step in range(6, 0, -1):
            pad = step * 1.8 * u
            d.ellipse((cx - 34 * u - pad, cy_halo - 7 * u - pad * 0.4, cx + 34 * u + pad, cy_halo + 7 * u + pad * 0.4), outline=(255, 224, 140, 22), width=int(2 * u))
        d.ellipse((cx - 32 * u, cy_halo - 6 * u, cx + 32 * u, cy_halo + 6 * u), outline=gold_light + (240,), width=int(3.2 * u))
    elif style == "horns":
        for side in (-1, 1):
            d.polygon([
                (cx + side * 20 * u, 58 * u), (cx + side * 46 * u, 22 * u),
                (cx + side * 34 * u, 12 * u), (cx + side * 12 * u, 50 * u),
            ], fill=(70, 40, 56, 255))
            d.ellipse((cx + side * 32 * u - 5 * u, 10 * u, cx + side * 32 * u + 5 * u, 20 * u), fill=(255, 140, 170, 200))
    elif style == "phones":
        d.arc((cx - 52 * u, 24 * u, cx + 52 * u, 112 * u), 190, 350, fill=(48, 58, 88, 255), width=int(8 * u))
        for side in (-1, 1):
            d.rounded_rectangle((
                cx + side * 50 * u - 11 * u, 52 * u,
                cx + side * 50 * u + 11 * u, 86 * u,
            ), radius=int(8 * u), fill=(38, 46, 72, 255))
            d.rounded_rectangle((
                cx + side * 50 * u - 7 * u, 57 * u,
                cx + side * 50 * u + 7 * u, 81 * u,
            ), radius=int(6 * u), fill=(120, 224, 255, 220))
    elif style == "tiara":
        d.arc((cx - 46 * u, 30 * u, cx + 46 * u, 78 * u), 202, 338, fill=gold + (255,), width=int(4 * u))
        for gx, gy, gr in ((-36, 46, 7.0), (-19, 34, 6.0), (0, 28, 9.0), (19, 34, 6.0), (36, 46, 7.0)):
            d.polygon(_star_points(cx + gx * u, gy * u, gr * u, gr * 0.44 * u), fill=gold_light + (255,))
            if gr > 8:
                d.ellipse((cx + gx * u - 2.6 * u, gy * u - 2.6 * u, cx + gx * u + 2.6 * u, gy * u + 2.6 * u), fill=(140, 220, 255, 255))
    elif style == "hat":
        # spiczasty kapelusz z szerokim rondem i gwiazdką
        d.polygon([(cx + 4 * u, 4 * u), (cx - 40 * u, 62 * u), (cx + 46 * u, 62 * u)], fill=(54, 42, 92, 255))
        d.polygon([(cx + 4 * u, 14 * u), (cx - 24 * u, 56 * u), (cx + 26 * u, 56 * u)], fill=(76, 60, 124, 255))
        d.ellipse((cx - 58 * u, 54 * u, cx + 56 * u, 74 * u), fill=(60, 46, 100, 255))
        d.rectangle((cx - 30 * u, 50 * u, cx + 32 * u, 60 * u), fill=gold + (255,))
        d.polygon(_star_points(cx + 22 * u, 32 * u, 7 * u, 3 * u), fill=gold_light + (255,))
    elif style == "party":
        d.polygon([(cx + 2 * u, 6 * u), (cx - 42 * u, 62 * u), (cx + 44 * u, 62 * u)], fill=(255, 148, 168, 255))
        for step, color in ((0, (255, 226, 150)), (1, (140, 208, 255)), (2, (200, 160, 255))):
            y = 24 + step * 13
            half = 8 + step * 11
            d.polygon([
                (cx - half * u, y * u), (cx + (half + 2) * u, (y + 7) * u),
                (cx + (half + 6) * u, (y + 16) * u), (cx - (half - 6) * u, (y + 9) * u),
            ], fill=color + (215,))
        d.ellipse((cx - 12 * u, 0 * u, cx + 16 * u, 22 * u), fill=gold_light + (255,))
    elif style == "flower":
        for angle in range(0, 360, 45):
            rad = math.radians(angle)
            px = cx + 40 * u + math.cos(rad) * 12 * u
            py = 44 * u + math.sin(rad) * 12 * u
            d.ellipse((px - 8 * u, py - 8 * u, px + 8 * u, py + 8 * u), fill=(255, 180, 200, 230))
        d.ellipse((cx + 30 * u, 34 * u, cx + 50 * u, 54 * u), fill=gold + (255,))
        d.arc((cx - 6 * u, 52 * u, cx + 52 * u, 100 * u), 20, 160, fill=(110, 210, 150, 215), width=int(3 * u))
    elif style == "visor":
        d.rounded_rectangle((cx - 54 * u, 54 * u, cx + 54 * u, 88 * u), radius=int(14 * u), fill=(26, 40, 62, 235))
        d.rounded_rectangle((cx - 48 * u, 58 * u, cx + 48 * u, 84 * u), radius=int(11 * u), fill=(90, 216, 255, 170))
        d.line((cx - 44 * u, 66 * u, cx + 44 * u, 66 * u), fill=(255, 255, 255, 150), width=max(1, int(2 * u)))
        for side in (-1, 1):
            d.rounded_rectangle((
                cx + side * 56 * u - 7 * u, 60 * u,
                cx + side * 56 * u + 7 * u, 82 * u,
            ), radius=int(5 * u), fill=(30, 44, 70, 255))
    elif style == "antenna":
        for side in (-1, 1):
            tip_x, tip_y = cx + side * 30 * u, 8 * u
            d.line((cx + side * 14 * u, 58 * u, tip_x, tip_y), fill=(92, 102, 132, 255), width=max(2, int(3 * u)))
            d.ellipse((tip_x - 8 * u, tip_y - 8 * u, tip_x + 8 * u, tip_y + 8 * u), fill=(255, 214, 120, 255))
            d.ellipse((tip_x - 4 * u, tip_y - 5 * u, tip_x + 2 * u, tip_y + 1 * u), fill=(255, 250, 232, 220))
    elif style == "glasses":
        for side in (-1, 1):
            ex = cx + side * 24 * u
            d.rounded_rectangle((ex - 18 * u, 60 * u, ex + 18 * u, 82 * u), radius=int(8 * u), outline=(28, 32, 46, 235), width=max(1, int(3 * u)))
            d.rounded_rectangle((ex - 14 * u, 64 * u, ex + 14 * u, 78 * u), radius=int(6 * u), fill=(150, 220, 255, 55))
        d.line((cx - 6 * u, 70 * u, cx + 6 * u, 70 * u), fill=(28, 32, 46, 235), width=max(1, int(3 * u)))
        d.line((cx - 42 * u, 68 * u, cx - 52 * u, 62 * u), fill=(28, 32, 46, 200), width=max(1, int(2 * u)))
        d.line((cx + 42 * u, 68 * u, cx + 52 * u, 62 * u), fill=(28, 32, 46, 200), width=max(1, int(2 * u)))
    elif style == "mustache":
        # podkręcony wąs: wstęga o zmiennej grubości z zadartymi końcówkami
        for side in (-1, 1):
            curve = [
                (cx + side * 2 * u, 86 * u),
                (cx + side * 11 * u, 80 * u),
                (cx + side * 24 * u, 78 * u),
                (cx + side * 36 * u, 82 * u),
                (cx + side * 44 * u, 90 * u),
                (cx + side * 42 * u, 98 * u),
            ]
            widths = [8 * u, 11 * u, 12 * u, 10 * u, 6.5 * u, 2.4 * u]
            _ribbon(d, curve, widths, (56, 38, 28, 245))
            _ribbon(
                d,
                [(x, y - 1.6 * u) for x, y in curve[:-1]],
                [w * 0.30 for w in widths[:-1]],
                (112, 78, 56, 185),
            )
        d.ellipse((cx - 4 * u, 83 * u, cx + 4 * u, 91 * u), fill=(64, 44, 34, 245))
    elif style == "beanie":
        d.pieslice((cx - 48 * u, 22 * u, cx + 48 * u, 92 * u), 180, 360, fill=(206, 72, 92, 255))
        for step in range(3):
            yy0 = 36 + step * 12
            d.line((cx - 44 * u, yy0 * u, cx + 44 * u, yy0 * u), fill=(236, 108, 128, 190), width=max(1, int(3 * u)))
        d.rounded_rectangle((cx - 50 * u, 62 * u, cx + 50 * u, 78 * u), radius=int(6 * u), fill=(240, 240, 248, 255))
        d.ellipse((cx - 12 * u, 6 * u, cx + 12 * u, 30 * u), fill=(246, 246, 252, 255))
    elif style == "chef":
        for puff_x, puff_y, puff_r in (
            (cx - 24 * u, 34 * u, 19 * u), (cx + 24 * u, 34 * u, 19 * u), (cx, 22 * u, 23 * u),
        ):
            d.ellipse((puff_x - puff_r, puff_y - puff_r, puff_x + puff_r, puff_y + puff_r), fill=(250, 250, 254, 255))
        d.rounded_rectangle((cx - 36 * u, 46 * u, cx + 36 * u, 68 * u), radius=int(7 * u), fill=(238, 238, 246, 255))
        d.rounded_rectangle((cx - 34 * u, 56 * u, cx + 34 * u, 66 * u), radius=int(5 * u), fill=(250, 250, 254, 255))
        d.line((cx - 28 * u, 51 * u, cx + 28 * u, 51 * u), fill=(206, 208, 226, 190), width=max(1, int(2 * u)))
    elif style == "bunny":
        for side in (-1, 1):
            ex = cx + side * 22 * u
            d.ellipse((ex - 14 * u, 4 * u, ex + 14 * u, 56 * u), fill=(248, 214, 226, 255))
            d.ellipse((ex - 7 * u, 12 * u, ex + 7 * u, 48 * u), fill=(238, 168, 190, 255))
        d.rounded_rectangle((cx - 34 * u, 46 * u, cx + 34 * u, 60 * u), radius=int(6 * u), fill=(240, 200, 214, 235))
    elif style == "santa":
        # czapka: przechylony stożek, puszysty otok i pompon na czubku
        d.polygon([
            (cx - 38 * u, 62 * u), (cx - 30 * u, 36 * u), (cx - 12 * u, 20 * u),
            (cx + 10 * u, 14 * u), (cx + 26 * u, 18 * u), (cx + 34 * u, 34 * u),
            (cx + 42 * u, 62 * u),
        ], fill=(208, 48, 60, 255))
        d.polygon([
            (cx - 38 * u, 62 * u), (cx - 30 * u, 38 * u), (cx - 14 * u, 26 * u), (cx - 8 * u, 62 * u),
        ], fill=(176, 34, 50, 200))
        d.polygon([
            (cx + 8 * u, 15 * u), (cx + 26 * u, 19 * u), (cx + 24 * u, 36 * u),
        ], fill=(240, 104, 112, 165))
        d.rounded_rectangle((cx - 44 * u, 56 * u, cx + 44 * u, 74 * u), radius=int(8 * u), fill=(248, 248, 252, 255))
        for index in range(5):
            fx = cx + (-34 + index * 17) * u
            d.ellipse((fx - 5 * u, 68 * u, fx + 5 * u, 78 * u), fill=(234, 234, 242, 255))
        d.ellipse((cx + 12 * u, 6 * u, cx + 40 * u, 34 * u), fill=(250, 250, 254, 255))
        d.ellipse((cx + 17 * u, 10 * u, cx + 29 * u, 22 * u), fill=(255, 255, 255, 255))
    elif style == "tophat":
        d.rounded_rectangle((cx - 30 * u, 8 * u, cx + 30 * u, 58 * u), radius=int(4 * u), fill=(36, 36, 48, 255))
        d.rectangle((cx - 30 * u, 42 * u, cx + 30 * u, 54 * u), fill=gold + (255,))
        d.ellipse((cx - 56 * u, 52 * u, cx + 56 * u, 72 * u), fill=(30, 30, 42, 255))
        d.ellipse((cx - 50 * u, 56 * u, cx + 50 * u, 68 * u), fill=(52, 52, 68, 255))
    elif style == "antlers":
        # rozgałęzione poroże: gruba podstawa zwęża się ku końcom
        for side in (-1, 1):
            beam = [
                (cx + side * 23 * u, 56 * u),
                (cx + side * 27 * u, 42 * u),
                (cx + side * 31 * u, 28 * u),
                (cx + side * 37 * u, 13 * u),
            ]
            _ribbon(d, beam, [9 * u, 7.5 * u, 5.5 * u, 2.2 * u], (176, 130, 84, 255))
            reach = [
                (cx + side * 28 * u, 40 * u),
                (cx + side * 41 * u, 31 * u),
                (cx + side * 53 * u, 21 * u),
            ]
            _ribbon(d, reach, [6.5 * u, 4.6 * u, 1.8 * u], (166, 120, 76, 255))
            inner = [
                (cx + side * 31 * u, 28 * u),
                (cx + side * 21 * u, 18 * u),
                (cx + side * 11 * u, 9 * u),
            ]
            _ribbon(d, inner, [5.5 * u, 3.8 * u, 1.7 * u], (166, 120, 76, 255))
            d.line(
                (cx + side * 24 * u, 52 * u, cx + side * 34 * u, 18 * u),
                fill=(214, 176, 130, 150),
                width=max(1, int(1.6 * u)),
            )
        d.arc((cx - 24 * u, 50 * u, cx + 24 * u, 62 * u), 200, 340, fill=(148, 106, 68, 255), width=max(2, int(4 * u)))
    elif style == "flamecrown":
        # obręcz z ciepłego metalu i języki ognia o różnej wysokości
        d.rounded_rectangle((cx - 40 * u, 54 * u, cx + 40 * u, 70 * u), radius=int(6 * u), fill=(126, 44, 26, 255))
        d.rounded_rectangle((cx - 40 * u, 58 * u, cx + 40 * u, 64 * u), radius=int(3 * u), fill=(216, 138, 56, 255))
        for gx, gh, hw in ((-32, 30, 10), (-18, 45, 13), (0, 54, 15), (16, 41, 12), (31, 27, 9)):
            x = cx + gx * u
            _glow_spot(d, x, 46 * u, hw * 0.9, (255, 148, 58), 60)
            _flame(d, x, 58 * u, gh * u, hw * u, (250, 132, 40, 245), (255, 232, 152, 240))
        d.ellipse((cx - 5 * u, 50 * u, cx + 5 * u, 60 * u), fill=(255, 246, 200, 235))
    elif style == "thorncrown":
        # ciasno spleciona obręcz, z której wyrastają kolce różnej długości
        d.rounded_rectangle((cx - 34 * u, 52 * u, cx + 34 * u, 68 * u), radius=int(8 * u), fill=(70, 58, 82, 255))
        for index in range(7):
            t = index / 6.0
            bx = cx + (-28 + 56 * t) * u
            by = (56 - 5 * (1 - abs(2 * t - 1))) * u
            tilt = (-12 + 24 * t) * u
            length = (19 if index % 2 == 0 else 13) * u
            _ribbon(
                d,
                [(bx, by), (bx + tilt * 0.45, by - length * 0.55), (bx + tilt, by - length)],
                [8 * u, 5 * u, 1.4 * u],
                (58, 48, 68, 255),
            )
        d.rounded_rectangle((cx - 30 * u, 55 * u, cx + 30 * u, 60 * u), radius=int(3 * u), fill=(112, 92, 126, 255))
        d.line((cx - 26 * u, 62 * u, cx + 26 * u, 62 * u), fill=(46, 38, 56, 210), width=max(1, int(2 * u)))
    elif style == "headset":
        # słuchawki z mikrofonem: pałąk, muszle i wysięgnik
        d.arc((cx - 54 * u, 22 * u, cx + 54 * u, 116 * u), 190, 350, fill=(26, 34, 48, 255), width=int(9 * u))
        d.arc((cx - 54 * u, 22 * u, cx + 54 * u, 116 * u), 190, 350, fill=(90, 255, 150, 235), width=int(2.4 * u))
        for side in (-1, 1):
            x = cx + side * 52 * u
            d.rounded_rectangle((x - 12 * u, 54 * u, x + 12 * u, 88 * u), radius=int(9 * u), fill=(22, 30, 44, 255))
            d.rounded_rectangle((x - 7 * u, 59 * u, x + 7 * u, 83 * u), radius=int(6 * u), fill=(64, 232, 150, 225))
        d.line((cx + 52 * u, 82 * u, cx + 40 * u, 100 * u, cx + 24 * u, 104 * u), fill=(22, 30, 44, 255), width=int(4 * u))
        d.ellipse((cx + 16 * u, 100 * u, cx + 28 * u, 110 * u), fill=(96, 255, 160, 235))
    elif style == "vr":
        # gogle wirtualnej rzeczywistości
        d.rounded_rectangle((cx - 60 * u, 58 * u, cx + 60 * u, 94 * u), radius=int(16 * u), fill=(24, 30, 46, 255))
        d.rounded_rectangle((cx - 54 * u, 63 * u, cx + 54 * u, 89 * u), radius=int(12 * u), fill=(10, 16, 26, 255))
        for side in (-1, 1):
            ex = cx + side * 26 * u
            d.rounded_rectangle((ex - 22 * u, 66 * u, ex + 22 * u, 86 * u), radius=int(8 * u), fill=(60, 240, 220, 220))
            d.ellipse((ex - 12 * u, 69 * u, ex - 2 * u, 79 * u), fill=(226, 255, 252, 230))
            d.line((cx + side * 60 * u, 72 * u, cx + side * 72 * u, 66 * u), fill=(24, 30, 46, 255), width=int(5 * u))
        d.rectangle((cx - 9 * u, 88 * u, cx + 9 * u, 92 * u), fill=(255, 90, 210, 220))

    else:  # laurel
        for side in (-1, 1):
            for index in range(4):
                px = cx + side * (44 + index * 3) * u
                py = (54 + index * 14) * u
                d.ellipse((px - 8 * u, py - 13 * u, px + 8 * u, py + 13 * u), fill=(104, 200, 128, 235))
                d.ellipse((px - 4 * u, py - 8 * u, px + 3 * u, py + 3 * u), fill=(176, 244, 190, 200))

    return img.resize((size, size), Image.LANCZOS)


def build_held(style: str, size: int = COSMETIC_SIZE) -> Image.Image:
    """Przedmiot w dłoni awatara: dolny prawy fragment portretu, dłoń na uchwycie."""
    big = size * 2
    u = big / 192.0
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    gold = (255, 204, 108)
    gold_light = (255, 242, 200)
    skin, skin_shadow = (240, 214, 190), (194, 158, 136)
    hand_x, hand_y = 118.0 * u, 152.0 * u

    def hand(px: float, py: float) -> None:
        d.ellipse((px - 14 * u, py - 12 * u, px + 13 * u, py + 14 * u), fill=skin + (255,))
        d.arc((px - 14 * u, py - 12 * u, px + 13 * u, py + 14 * u), 300, 60, fill=skin_shadow + (210,), width=max(1, int(2 * u)))
        for offset in (-6, 0, 6):
            d.arc((px + offset * u - 5 * u, py - 7 * u, px + offset * u + 5 * u, py + 7 * u), 180, 360, fill=skin_shadow + (160,), width=max(1, int(1.4 * u)))

    if style == "coin":
        d.ellipse((108 * u, 108 * u, 150 * u, 150 * u), fill=gold + (255,))
        d.ellipse((113 * u, 113 * u, 145 * u, 145 * u), outline=(204, 140, 32, 255), width=max(1, int(2.4 * u)))
        d.polygon(_star_points(129 * u, 129 * u, 12 * u, 5.2 * u), fill=gold_light + (255,))
        d.ellipse((116 * u, 114 * u, 130 * u, 126 * u), fill=(255, 250, 226, 95))
        hand(hand_x, hand_y)
    elif style == "wand":
        d.line((hand_x, hand_y - 2 * u, 138 * u, 116 * u), fill=(122, 84, 54, 255), width=max(2, int(5 * u)))
        for step in range(4, 0, -1):
            pad = step * 2.4 * u
            d.ellipse((140 * u - 12 * u - pad, 110 * u - 12 * u - pad, 140 * u + 12 * u + pad, 110 * u + 12 * u + pad), outline=(255, 236, 170, 32), width=max(1, int(2 * u)))
        d.polygon(_star_points(140 * u, 110 * u, 13 * u, 5.2 * u), fill=gold_light + (255,))
        d.ellipse((136 * u, 106 * u, 144 * u, 114 * u), fill=(255, 214, 120, 255))
        hand(hand_x, hand_y)
    elif style == "sword":
        d.polygon([(132 * u, 106 * u), (142 * u, 116 * u), (138 * u, 146 * u), (128 * u, 148 * u), (126 * u, 116 * u)], fill=(206, 216, 236, 255))
        d.line((132 * u, 111 * u, 132 * u, 142 * u), fill=(246, 250, 255, 205), width=max(1, int(2 * u)))
        d.polygon([(112 * u, 144 * u), (152 * u, 140 * u), (152 * u, 148 * u), (112 * u, 152 * u)], fill=gold + (255,))
        d.rounded_rectangle((126 * u, 148 * u, 138 * u, 164 * u), radius=int(3 * u), fill=(122, 84, 54, 255))
        d.ellipse((126 * u, 158 * u, 138 * u, 168 * u), fill=gold_light + (255,))
        hand(hand_x, hand_y)
    elif style == "lantern":
        d.arc((118 * u, 104 * u, 142 * u, 122 * u), 180, 360, fill=(94, 102, 122, 255), width=max(2, int(3 * u)))
        d.rounded_rectangle((114 * u, 112 * u, 146 * u, 120 * u), radius=int(3 * u), fill=(94, 102, 122, 255))
        d.rounded_rectangle((116 * u, 118 * u, 144 * u, 154 * u), radius=int(6 * u), fill=(58, 66, 86, 255))
        for step in range(5, 0, -1):
            pad = step * 2.0 * u
            d.ellipse((120 * u - pad, 124 * u - pad, 140 * u + pad, 148 * u + pad), fill=(255, 206, 120, 26))
        d.rounded_rectangle((121 * u, 124 * u, 139 * u, 148 * u), radius=int(4 * u), fill=(255, 226, 160, 235))
        d.ellipse((127 * u, 129 * u, 135 * u, 143 * u), fill=(255, 252, 226, 255))
        hand(hand_x, hand_y)
    elif style == "balloon":
        d.line([(hand_x, hand_y - 4 * u), (128 * u, 140 * u), (134 * u, 132 * u)], fill=(232, 236, 248, 225), width=max(1, int(1.6 * u)))
        d.ellipse((124 * u, 102 * u, 154 * u, 136 * u), fill=(255, 138, 158, 255))
        d.ellipse((128 * u, 108 * u, 140 * u, 118 * u), fill=(255, 230, 236, 185))
        d.polygon([(136 * u, 136 * u), (142 * u, 136 * u), (139 * u, 144 * u)], fill=(226, 86, 112, 255))
        hand(hand_x, hand_y)
    elif style == "bouquet":
        for offset, color in ((-6, (255, 176, 198)), (8, (255, 226, 142)), (20, (192, 176, 255))):
            d.line((hand_x + 2 * u, hand_y - 4 * u, (124 + offset) * u, 118 * u), fill=(96, 168, 110, 255), width=max(1, int(2 * u)))
            for angle in range(0, 360, 60):
                rad = math.radians(angle)
                px = (124 + offset) * u + math.cos(rad) * 8 * u
                py = 116 * u + math.sin(rad) * 8 * u
                d.ellipse((px - 5 * u, py - 5 * u, px + 5 * u, py + 5 * u), fill=color + (235,))
            d.ellipse(((124 + offset) * u - 4 * u, 111 * u, (124 + offset) * u + 4 * u, 121 * u), fill=gold_light + (255,))
        hand(hand_x, hand_y)
    elif style == "crystal":
        d.polygon([(136 * u, 104 * u), (150 * u, 126 * u), (142 * u, 150 * u), (124 * u, 138 * u), (122 * u, 114 * u)], fill=(126, 214, 255, 255))
        d.polygon([(136 * u, 104 * u), (150 * u, 126 * u), (136 * u, 132 * u)], fill=(188, 240, 255, 255))
        d.polygon([(136 * u, 104 * u), (122 * u, 114 * u), (136 * u, 132 * u)], fill=(86, 186, 240, 255))
        d.line((136 * u, 108 * u, 136 * u, 146 * u), fill=(226, 250, 255, 200), width=max(1, int(1.6 * u)))
        hand(hand_x, hand_y)
    elif style == "key":
        d.ellipse((122 * u, 104 * u, 150 * u, 132 * u), outline=gold + (255,), width=max(2, int(5 * u)))
        d.line((136 * u, 130 * u, 136 * u, 158 * u), fill=gold + (255,), width=max(2, int(5 * u)))
        d.line((136 * u, 148 * u, 146 * u, 148 * u), fill=gold + (255,), width=max(2, int(4 * u)))
        d.line((136 * u, 154 * u, 144 * u, 154 * u), fill=gold + (255,), width=max(2, int(4 * u)))
        d.ellipse((128 * u, 110 * u, 136 * u, 118 * u), fill=gold_light + (235,))
        hand(hand_x, hand_y)
    elif style == "cocoa":
        d.rounded_rectangle((116 * u, 116 * u, 146 * u, 152 * u), radius=int(6 * u), fill=(238, 240, 248, 255))
        d.rounded_rectangle((120 * u, 120 * u, 142 * u, 138 * u), radius=int(4 * u), fill=(120, 72, 44, 255))
        d.arc((142 * u, 124 * u, 158 * u, 144 * u), 290, 110, fill=(228, 232, 242, 255), width=max(2, int(4 * u)))
        for offset in (-6, 4):
            d.arc((126 * u + offset * u, 98 * u, 138 * u + offset * u, 118 * u), 200, 340, fill=(240, 244, 255, 150), width=max(1, int(2 * u)))
        hand(hand_x, hand_y)
    elif style == "lollipop":
        d.line((134 * u, 128 * u, 126 * u, 166 * u), fill=(236, 232, 240, 255), width=max(2, int(4 * u)))
        d.ellipse((116 * u, 96 * u, 156 * u, 136 * u), fill=(255, 138, 168, 255))
        for step in range(3):
            pad = step * 6 * u
            d.arc((118 * u + pad, 98 * u + pad, 154 * u - pad, 134 * u - pad), 30, 300, fill=(255, 240, 246, 235), width=max(1, int(3 * u)))
        hand(hand_x, hand_y)
    elif style == "pizza":
        d.polygon([(122 * u, 108 * u), (150 * u, 108 * u), (136 * u, 156 * u)], fill=(246, 206, 128, 255))
        d.polygon([(124 * u, 106 * u), (148 * u, 106 * u), (136 * u, 112 * u)], fill=(206, 132, 62, 255))
        for px, py in ((131, 122), (141, 128), (135, 140)):
            d.ellipse((px * u - 4 * u, py * u - 4 * u, px * u + 4 * u, py * u + 4 * u), fill=(206, 78, 64, 255))
        hand(hand_x, hand_y)
    elif style == "flag":
        d.line((124 * u, 104 * u, 124 * u, 164 * u), fill=(198, 204, 220, 255), width=max(2, int(4 * u)))
        d.polygon([(126 * u, 106 * u), (154 * u, 116 * u), (126 * u, 130 * u)], fill=(238, 92, 96, 245))
        d.line((128 * u, 116 * u, 148 * u, 118 * u), fill=(255, 226, 150, 235), width=max(1, int(3 * u)))
        hand(hand_x, hand_y)
    elif style == "umbrella":
        canopy = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        cd = ImageDraw.Draw(canopy)
        cd.pieslice((106 * u, 88 * u, 162 * u, 136 * u), 180, 360, fill=(236, 96, 128, 250))
        for index in range(3):
            fx = (116 + index * 18) * u
            cd.ellipse((fx - 9 * u, 122 * u, fx + 9 * u, 140 * u), fill=(0, 0, 0, 0))
        cd.line((134 * u, 96 * u, 110 * u, 114 * u), fill=(206, 66, 100, 200), width=max(1, int(2 * u)))
        cd.line((134 * u, 96 * u, 158 * u, 114 * u), fill=(206, 66, 100, 200), width=max(1, int(2 * u)))
        cd.line((134 * u, 96 * u, 134 * u, 112 * u), fill=(206, 66, 100, 200), width=max(1, int(2 * u)))
        cd.ellipse((130 * u, 89 * u, 138 * u, 97 * u), fill=(255, 210, 224, 240))
        img.alpha_composite(canopy)
        d.line((134 * u, 112 * u, 134 * u, 154 * u), fill=(214, 218, 232, 255), width=max(2, int(3 * u)))
        d.arc((122 * u, 146 * u, 136 * u, 160 * u), 0, 180, fill=(214, 218, 232, 255), width=max(2, int(3 * u)))
        hand(hand_x, hand_y)
    elif style == "orb":
        for step in range(5, 0, -1):
            pad = step * 3.0 * u
            d.ellipse((120 * u - pad, 106 * u - pad, 152 * u + pad, 138 * u + pad), fill=(120, 210, 255, 8 * (6 - step)))
        d.ellipse((118 * u, 104 * u, 154 * u, 140 * u), fill=(104, 178, 240, 165))
        d.ellipse((121 * u, 107 * u, 151 * u, 137 * u), fill=(170, 228, 255, 225))
        d.arc((126 * u, 112 * u, 146 * u, 132 * u), 20, 300, fill=(252, 253, 255, 235), width=max(1, int(2.2 * u)))
        d.arc((130 * u, 116 * u, 142 * u, 128 * u), 120, 40, fill=(226, 248, 255, 240), width=max(1, int(2 * u)))
        d.ellipse((126 * u, 110 * u, 136 * u, 120 * u), fill=(255, 255, 255, 215))
        for px, py, rr in ((131, 129, 1.7), (143, 121, 1.2), (137, 135, 1.0)):
            d.ellipse((px * u - rr * u, py * u - rr * u, px * u + rr * u, py * u + rr * u), fill=(255, 255, 255, 235))
        d.ellipse((118 * u, 104 * u, 154 * u, 140 * u), outline=(206, 242, 255, 235), width=max(1, int(2 * u)))
        hand(hand_x, hand_y)
    elif style == "hammer":
        d.line((124 * u, 148 * u, 138 * u, 110 * u), fill=(150, 104, 62, 255), width=max(3, int(6 * u)))
        d.rounded_rectangle((124 * u, 96 * u, 154 * u, 116 * u), radius=int(4 * u), fill=(158, 168, 188, 255))
        d.rounded_rectangle((126 * u, 98 * u, 152 * u, 106 * u), radius=int(3 * u), fill=(200, 210, 228, 255))
        hand(hand_x, hand_y)
    elif style == "fishbowl":
        d.ellipse((116 * u, 104 * u, 156 * u, 150 * u), fill=(140, 208, 240, 80))
        d.ellipse((116 * u, 104 * u, 156 * u, 150 * u), outline=(196, 236, 250, 225), width=max(1, int(2 * u)))
        d.ellipse((128 * u, 120 * u, 146 * u, 132 * u), fill=(255, 168, 96, 255))
        d.polygon([(146 * u, 126 * u), (154 * u, 120 * u), (154 * u, 132 * u)], fill=(255, 168, 96, 255))
        d.ellipse((136 * u, 122 * u, 141 * u, 127 * u), fill=(40, 40, 48, 255))
        d.ellipse((130 * u, 108 * u, 154 * u, 116 * u), fill=(150, 214, 246, 110))
        hand(hand_x, hand_y)
    elif style == "saber":
        grip = (127 * u, 154 * u)
        tip = (142 * u, 88 * u)
        for step in range(4, 0, -1):
            d.line(grip + tip, fill=(118, 236, 255, 26), width=int((3 + step * 4.5) * u))
        d.line(grip + tip, fill=(148, 240, 255, 215), width=max(2, int(5.5 * u)))
        d.line(grip + tip, fill=(240, 254, 255, 255), width=max(1, int(2 * u)))
        _glow_spot(d, tip[0], tip[1], 3.0 * u, (216, 252, 255), 150)
        d.rounded_rectangle((120 * u, 144 * u, 134 * u, 158 * u), radius=int(3 * u), fill=(96, 100, 118, 255))
        d.rectangle((120 * u, 148 * u, 134 * u, 154 * u), fill=(184, 188, 204, 255))
        d.ellipse((126 * u, 158 * u, 136 * u, 168 * u), fill=(150, 154, 172, 255))
        hand(hand_x, hand_y)
    elif style == "terminal":
        # przenośny terminal z zielonym promptem
        d.rounded_rectangle((100 * u, 106 * u, 156 * u, 146 * u), radius=int(5 * u), fill=(18, 26, 34, 255))
        d.rounded_rectangle((104 * u, 110 * u, 152 * u, 136 * u), radius=int(3 * u), fill=(6, 20, 14, 255))
        for index, width in enumerate((26, 34, 20, 30)):
            line_y = (114 + index * 5.2) * u
            d.rectangle((108 * u, line_y, (108 + width) * u, line_y + 2.4 * u), fill=(96, 255, 150, 220))
        d.rectangle((108 * u, 124 * u, 116 * u, 126.4 * u), fill=(255, 226, 120, 235))
        d.rounded_rectangle((112 * u, 136 * u, 144 * u, 142 * u), radius=int(2 * u), fill=(40, 52, 66, 255))
        hand(hand_x, hand_y)
    elif style == "usb":
        # pendrive z metalowym złączem
        d.polygon([
            (104 * u, 150 * u), (116 * u, 128 * u), (144 * u, 112 * u), (152 * u, 124 * u), (124 * u, 146 * u),
        ], fill=(30, 44, 62, 255))
        d.polygon([
            (140 * u, 116 * u), (150 * u, 110 * u), (158 * u, 120 * u), (148 * u, 126 * u),
        ], fill=(196, 208, 226, 255))
        d.line((110 * u, 144 * u, 128 * u, 132 * u), fill=(96, 255, 160, 230), width=max(1, int(2.4 * u)))
        d.ellipse((118 * u, 134 * u, 124 * u, 140 * u), fill=(255, 90, 210, 230))
        hand(hand_x, hand_y)

    else:  # rocket
        d.polygon([(134 * u, 104 * u), (144 * u, 126 * u), (142 * u, 146 * u), (126 * u, 146 * u), (124 * u, 126 * u)], fill=(226, 234, 248, 255))
        d.ellipse((130 * u, 116 * u, 140 * u, 132 * u), fill=(70, 150, 220, 255))
        d.ellipse((132 * u, 119 * u, 138 * u, 129 * u), fill=(196, 236, 255, 220))
        d.polygon([(126 * u, 138 * u), (116 * u, 154 * u), (128 * u, 150 * u)], fill=(232, 96, 96, 255))
        d.polygon([(142 * u, 138 * u), (152 * u, 154 * u), (140 * u, 150 * u)], fill=(232, 96, 96, 255))
        d.polygon([(131 * u, 146 * u), (138 * u, 146 * u), (134 * u, 162 * u)], fill=(255, 208, 120, 225))
        hand(hand_x, hand_y)

    # przedmiot trochę większy niż rysowany, żeby był czytelny także przy 48 px
    scale = 1.22
    pivot_x, pivot_y = 118.0 * u, 152.0 * u
    img = img.transform(
        (big, big),
        Image.AFFINE,
        (1 / scale, 0, pivot_x * (1 - 1 / scale), 0, 1 / scale, pivot_y * (1 - 1 / scale)),
        resample=Image.BICUBIC,
    )
    return img.resize((size, size), Image.LANCZOS)


def build_aura(style: str, size: int = COSMETIC_SIZE) -> Image.Image:
    """Miękka aura wokół portretu: łuna za sylwetką i drobne motywy dookoła."""
    pal = AURA_STYLES[style]
    big = size * 2
    u = big / 192.0
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    centre = (big - 1) / 2.0
    dx = (xx - centre) / u
    dy = (yy - centre) / u
    dist = np.hypot(dx, dy)
    angle = np.arctan2(dy, dx)

    def band(radius: float, spread: float, gain: float) -> np.ndarray:
        return np.exp(-(((dist - radius) / spread) ** 2)) * gain

    # łuna zaczyna się dopiero za sylwetką i wygasa przy krawędzi kafla
    inner = np.clip((dist - 58.0) / 14.0, 0.0, 1.0)
    edge = np.clip((95.0 - dist) / 15.0, 0.0, 1.0) ** 1.4
    halo = inner * edge * (band(80.0, 14.0, 0.42) + band(92.0, 10.0, 0.12))
    if style == "sunbeam":
        rays = np.clip(np.cos(angle * 5.0 + 0.30), 0.0, 1.0) ** 3.0
        halo += rays * inner * edge * band(84.0, 20.0, 0.34)
    elif style == "blaze":
        for index in range(7):
            spoke = math.tau * index / 7.0 + 0.55
            reach = 93.0 + 7.0 * math.sin(index * 1.9)
            lobe = np.exp(-((((angle - spoke + math.pi) % math.tau) - math.pi) ** 2) / 0.16)
            halo += lobe * edge * band(reach, 15.0, 0.26)
        halo += inner * edge * band(78.0, 10.0, 0.10)
    elif style == "shadow":
        swirl = 0.50 + 0.50 * np.sin(angle * 2.0 + dist * 0.055)
        halo += inner * edge * band(84.0, 18.0, 0.22) * swirl
        halo += inner * edge * band(72.0, 9.0, 0.08)
    elif style == "thunder":
        halo += inner * edge * band(88.0, 8.0, 0.20)
        halo += inner * edge * band(74.0, 12.0, 0.14)
    elif style == "frost":
        halo += inner * edge * band(88.0, 8.0, 0.20)
    elif style == "hearts":
        halo += inner * edge * band(84.0, 13.0, 0.12)
    elif style == "butterflies":
        halo += inner * edge * band(84.0, 15.0, 0.11)
    elif style == "code":
        # spadające kolumny znaków: pionowe smugi o różnej wysokości
        columns = 0.5 + 0.5 * np.sin(np.floor(dx / 7.0) * 2.3 + 1.1)
        fall = np.clip(np.sin(dy * 0.12 + np.floor(dx / 7.0) * 1.7), 0.0, 1.0) ** 2.0
        halo += inner * edge * band(84.0, 17.0, 0.20) * columns * (0.35 + 0.65 * fall)
        halo += inner * edge * band(90.0, 7.0, 0.10)
    elif style == "scan":
        # poziomy skan i cienka obręcz
        sweep = np.clip(np.cos(dy * 0.085 - 1.6), 0.0, 1.0) ** 2.5
        halo += sweep * inner * edge * band(84.0, 22.0, 0.34)
        halo += inner * edge * band(89.0, 5.0, 0.14)

    glow = np.array(pal["glow"], dtype=np.float32)
    spark = np.array(pal["spark"], dtype=np.float32)
    level = np.clip(halo, 0.0, 1.0)
    blend = (level * 0.62)[..., None]
    tone = glow[None, None, :] * (1.0 - blend) + spark[None, None, :] * blend
    rgba = np.zeros((big, big, 4), dtype=np.float32)
    rgba[..., :3] = np.clip(tone, 0.0, 255.0)
    rgba[..., 3] = np.clip(level * 226.0, 0.0, 255.0)
    img = Image.fromarray(rgba.astype(np.uint8), "RGBA")
    # motywy na osobnej warstwie — rysowanie ich wprost na łunie robiłoby dziury w kryciu
    art = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(art)
    spark_color = tuple(pal["spark"])
    glow_color = tuple(pal["glow"])

    def spot(index: int, count: int, radius: float, spread: float, phase: float = 0.4) -> tuple[float, float]:
        a = math.tau * index / count + phase
        r = (radius + spread * math.sin(index * 2.3)) * u
        return centre + math.cos(a) * r, centre + math.sin(a) * r

    def twinkle(px: float, py: float, radius: float) -> None:
        _glow_spot(d, px, py, radius * 0.6, spark_color, 190)
        d.polygon([
            (px, py - radius * 2.4), (px + radius * 0.46, py),
            (px, py + radius * 2.4), (px - radius * 0.46, py),
        ], fill=spark_color + (240,))
        d.polygon([
            (px - radius * 2.4, py), (px, py - radius * 0.46),
            (px + radius * 2.4, py), (px, py + radius * 0.46),
        ], fill=spark_color + (240,))

    def snowflake(px: float, py: float, radius: float) -> None:
        _glow_spot(d, px, py, radius * 0.45, spark_color, 130)
        arm = max(1, int(1.4 * u))
        for step in range(6):
            a = math.radians(step * 60 + 15)
            ex, ey = px + math.cos(a) * radius, py + math.sin(a) * radius
            d.line((px, py, ex, ey), fill=spark_color + (238,), width=arm)
            for branch, size in ((0.55, 0.30), (0.78, 0.22)):
                bx, by = px + math.cos(a) * radius * branch, py + math.sin(a) * radius * branch
                for side in (-1, 1):
                    ba = a + side * math.radians(42)
                    d.line(
                        (bx, by, bx + math.cos(ba) * radius * size, by + math.sin(ba) * radius * size),
                        fill=spark_color + (220,),
                        width=max(1, int(1.1 * u)),
                    )

    def bolt(px: float, py: float, scale: float) -> None:
        shape = [(0.0, -1.05), (0.46, -0.16), (0.12, -0.08), (0.40, 1.05), (-0.12, 0.10), (-0.36, 0.02)]
        _glow_spot(d, px, py, scale * 0.55, spark_color, 120)
        d.polygon([(px + sx * scale, py + sy * scale) for sx, sy in shape], fill=spark_color + (246,))

    def heart(px: float, py: float, half: float) -> None:
        _glow_spot(d, px, py, half * 0.9, spark_color, 90)
        d.polygon(_heart_points(px, py, half), fill=glow_color + (240,))
        d.ellipse(
            (px - half * 0.62, py - half * 0.52, px - half * 0.16, py - half * 0.12),
            fill=spark_color + (215,),
        )

    def butterfly(px: float, py: float, half: float, tilt: float) -> None:
        _glow_spot(d, px, py, half * 0.85, spark_color, 36)
        tile = _butterfly_tile(half, glow_color + (245,), (164, 88, 150, 235))
        tile = tile.rotate(tilt, resample=Image.BICUBIC)
        img.alpha_composite(tile, (int(px - tile.width / 2), int(py - tile.height / 2)))

    if style == "sparks":
        for index in range(14):
            px, py = spot(index, 14, 78.0, 4.5)
            d.ellipse(
                (px - 2.0 * u, py - 2.0 * u, px + 2.0 * u, py + 2.0 * u),
                fill=spark_color + (245,),
            )
        for index in range(3):
            px, py = spot(index, 3, 80.0, 3.0, 1.7)
            twinkle(px, py, 1.5 * u)
    elif style == "sunbeam":
        for index in range(9):
            px, py = spot(index, 9, 79.0, 4.0)
            d.ellipse(
                (px - 1.8 * u, py - 1.8 * u, px + 1.8 * u, py + 1.8 * u),
                fill=spark_color + (225,),
            )
        for index in range(2):
            px, py = spot(index, 2, 82.0, 0.0, 2.2)
            twinkle(px, py, 1.6 * u)
    elif style == "thunder":
        for index in range(3):
            px, py = spot(index, 3, 78.0, 3.0, 0.9)
            bolt(px, py, 9.5 * u)
        for index in range(5):
            px, py = spot(index, 5, 73.0, 3.5, 2.0)
            d.ellipse(
                (px - 1.7 * u, py - 1.7 * u, px + 1.7 * u, py + 1.7 * u),
                fill=spark_color + (220,),
            )
    elif style == "frost":
        for index in range(6):
            px, py = spot(index, 6, 78.0, 4.0)
            snowflake(px, py, (6.0 + index % 2 * 1.6) * u)
    elif style == "hearts":
        for index in range(5):
            px, py = spot(index, 5, 78.0, 4.0, 0.8)
            heart(px, py, (5.2 + index % 2 * 1.4) * u)
    elif style == "butterflies":
        tilts = (-24, 18, -12, 26)
        for index in range(4):
            px, py = spot(index, 4, 74.0, 3.5, 1.2)
            butterfly(px, py, (8.0 + index % 2 * 1.5) * u, tilts[index])
    elif style == "blaze":
        for index in range(7):
            px, py = spot(index, 7, 80.0, 4.0, 0.5)
            d.ellipse(
                (px - 1.9 * u, py - 1.9 * u, px + 1.9 * u, py + 1.9 * u),
                fill=spark_color + (235,),
            )
        for index in range(3):
            px, py = spot(index, 3, 73.0, 3.0, 1.9)
            _glow_spot(d, px, py, 1.6 * u, glow_color, 190)
    elif style == "code":
        # świecące fragmenty "kodu" rozsypane po obręczy
        for index in range(12):
            px, py = spot(index, 12, 80.0, 5.0, 0.4)
            width = (2.6 + (index % 3) * 1.5) * u
            d.rectangle((px - width, py - 0.9 * u, px + width, py + 0.9 * u), fill=(22, 96, 54, 235))
            d.rectangle((px - width, py - 0.9 * u, px + width, py - 0.2 * u), fill=spark_color + (200,))
        for index in range(5):
            px, py = spot(index, 5, 88.0, 2.0, 1.9)
            d.rectangle((px - 0.7 * u, py - 2.4 * u, px + 0.7 * u, py + 2.4 * u), fill=(22, 96, 54, 210))
    elif style == "scan":
        # znaczniki skanera i cienka obręcz pomiarowa
        for index in range(16):
            px, py = spot(index, 16, 87.0, 1.6)
            d.ellipse((px - 1.2 * u, py - 1.2 * u, px + 1.2 * u, py + 1.2 * u), fill=(18, 84, 108, 230))
        for index in range(4):
            px, py = spot(index, 4, 80.0, 3.0, 0.8)
            d.line((px - 3.4 * u, py, px + 3.4 * u, py), fill=(18, 84, 108, 215), width=max(1, int(1.6 * u)))
    else:  # shadow
        for index in range(4):
            px, py = spot(index, 4, 80.0, 4.0, 0.3)
            _glow_spot(d, px, py, 6.0 * u, glow_color, 55)
        for index in range(4):
            px, py = spot(index, 4, 73.0, 3.0, 2.1)
            d.ellipse(
                (px - 1.6 * u, py - 1.6 * u, px + 1.6 * u, py + 1.6 * u),
                fill=spark_color + (210,),
            )
    img.alpha_composite(art)
    return img.resize((size, size), Image.LANCZOS)


def build_pet(style: str, size: int = COSMETIC_SIZE) -> Image.Image:
    """Mała maskotka na lewym ramieniu awatara: miękki cień, obłości i wyrazisty pyszczek."""
    pal = PET_STYLES[style]
    big = size * 2
    u = big / 192.0
    art = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(art)
    body, shade, light = pal["body"], pal["shade"], pal["light"]
    px, py = 53.0 * u, 126.0 * u
    r = 20.0 * u
    blush = (255, 148, 168, 110)

    def ell(cx: float, cy: float, rx: float, ry: float, fill: tuple[int, ...]) -> None:
        d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=fill)

    def eyes(ex: float, ey: float, rr: float, pupil: tuple[int, int, int], gap: float = 0.60) -> None:
        for side in (-1, 1):
            ex0 = ex + side * rr * gap
            ell(ex0, ey, rr * 0.36, rr * 0.42, (252, 252, 255, 255))
            ell(ex0, ey + rr * 0.02, rr * 0.20, rr * 0.25, pupil + (255,))
            ell(ex0 - rr * 0.06, ey - rr * 0.11, rr * 0.08, rr * 0.09, (255, 255, 255, 240))

    def cheeks(ey: float, rr: float) -> None:
        for side in (-1, 1):
            ell(px + side * rr * 1.05, ey, rr * 0.26, rr * 0.15, blush)

    if style == "kitty":
        ell(px, py + r * 1.02, r * 0.74, r * 0.46, shade + (250,))
        ell(px, py + r * 0.98, r * 0.62, r * 0.36, body + (255,))
        for side in (-1, 1):
            d.polygon([
                (px + side * r * 0.74, py - r * 0.44), (px + side * r * 1.02, py - r * 1.32),
                (px + side * r * 0.22, py - r * 1.04),
            ], fill=body + (255,))
            d.polygon([
                (px + side * r * 0.68, py - r * 0.56), (px + side * r * 0.90, py - r * 1.14),
                (px + side * r * 0.36, py - r * 0.96),
            ], fill=(255, 176, 196, 235))
        ell(px, py - r * 0.08, r * 0.96, r * 0.86, body + (255,))
        ell(px, py + r * 0.22, r * 0.60, r * 0.48, light + (205,))
        eyes(px, py - r * 0.18, r * 0.60, (44, 42, 56))
        d.polygon([
            (px - r * 0.11, py + r * 0.12), (px + r * 0.11, py + r * 0.12), (px, py + r * 0.26),
        ], fill=(236, 122, 148, 255))
        d.arc((px - r * 0.26, py + r * 0.20, px + r * 0.26, py + r * 0.46), 20, 160, fill=(120, 74, 88, 235), width=max(1, int(1.5 * u)))
        for side in (-1, 1):
            for step in range(2):
                wy = py + r * (0.10 + step * 0.15)
                d.line((px + side * r * 0.34, wy, px + side * r * 0.98, wy - r * 0.10), fill=(248, 248, 252, 200), width=max(1, int(1.3 * u)))
        cheeks(py + r * 0.16, r * 0.52)
    elif style == "parrot":
        for index, tone in enumerate((shade, body, light)):
            d.polygon([
                (px + r * 0.16 + index * r * 0.17, py + r * 0.42),
                (px + r * 0.52 + index * r * 0.20, py + r * 1.62),
                (px + r * 0.74 + index * r * 0.18, py + r * 1.44),
            ], fill=tone + (235,))
        ell(px - r * 0.34, py + r * 0.48, r * 0.54, r * 0.82, shade + (245,))
        ell(px, py + r * 0.34, r * 0.80, r * 0.92, body + (255,))
        ell(px + r * 0.22, py + r * 0.46, r * 0.40, r * 0.60, light + (230,))
        ell(px - r * 0.06, py - r * 0.60, r * 0.64, r * 0.58, body + (255,))
        d.polygon([
            (px + r * 0.30, py - r * 0.74), (px + r * 0.96, py - r * 0.46), (px + r * 0.32, py - r * 0.28),
        ], fill=pal["beak"] + (255,))
        d.polygon([
            (px - r * 0.34, py - r * 1.02), (px - r * 0.06, py - r * 1.56), (px + r * 0.16, py - r * 0.98),
        ], fill=shade + (255,))
        ell(px - r * 0.10, py - r * 0.66, r * 0.34, r * 0.34, (252, 252, 255, 255))
        ell(px - r * 0.06, py - r * 0.70, r * 0.16, r * 0.18, (34, 32, 40, 255))
        ell(px - r * 0.10, py - r * 0.76, r * 0.06, r * 0.07, (255, 255, 255, 240))
        ell(px - r * 0.34, py - r * 0.36, r * 0.20, r * 0.12, blush)
    elif style == "drakeling":
        d.polygon([
            (px + r * 0.30, py + r * 0.72), (px + r * 1.10, py + r * 1.28), (px + r * 0.62, py + r * 1.34),
        ], fill=shade + (240,))
        for side in (-1, 1):
            d.polygon([
                (px + side * r * 0.52, py + r * 0.02), (px + side * r * 1.16, py - r * 0.30),
                (px + side * r * 0.86, py + r * 0.52),
            ], fill=light + (200,))
        ell(px, py + r * 0.38, r * 0.78, r * 0.82, body + (255,))
        ell(px, py + r * 0.52, r * 0.44, r * 0.58, light + (235,))
        for step in range(3):
            d.line(
                [
                    (px - r * 0.30, py + r * (0.28 + step * 0.20)),
                    (px + r * 0.30, py + r * (0.28 + step * 0.20)),
                ],
                fill=shade + (150,),
                width=max(1, int(1.3 * u)),
            )
        ell(px, py - r * 0.54, r * 0.78, r * 0.70, body + (255,))
        ell(px + r * 0.30, py - r * 0.34, r * 0.44, r * 0.30, light + (245,))
        for side in (-1, 1):
            d.polygon([
                (px + side * r * 0.28, py - r * 0.94), (px + side * r * 0.46, py - r * 1.52),
                (px + side * r * 0.10, py - r * 1.06),
            ], fill=pal["horn"] + (255,))
        d.polygon([
            (px - r * 0.90, py - r * 0.44), (px - r * 1.16, py - r * 0.86), (px - r * 0.60, py - r * 0.70),
        ], fill=light + (215,))
        eyes(px - r * 0.16, py - r * 0.60, r * 0.50, (44, 32, 24), 0.72)
        ell(px + r * 0.52, py - r * 0.26, r * 0.05, r * 0.05, (58, 42, 32, 210))
        d.arc((px + r * 0.18, py - r * 0.22, px + r * 0.66, py + r * 0.06), 200, 340, fill=(70, 50, 40, 220), width=max(1, int(1.4 * u)))
        ell(px - r * 0.56, py - r * 0.32, r * 0.20, r * 0.12, blush)
    elif style == "spirit":
        for step in range(3):
            ell(px - r * 0.62 + step * r * 0.62, py + r * 0.78, r * 0.40, r * 0.40, body + (185,))
        ell(px, py - r * 0.18, r * 0.88, r * 0.96, body + (198,))
        ell(px - r * 0.28, py - r * 0.32, r * 0.30, r * 0.40, light + (150,))
        ell(px, py + r * 0.28, r * 0.52, r * 0.34, light + (95,))
        eyes(px, py - r * 0.34, r * 0.54, (34, 44, 68), 0.58)
        ell(px - r * 0.30, py + r * 0.04, r * 0.16, r * 0.10, blush)
        ell(px + r * 0.30, py + r * 0.04, r * 0.16, r * 0.10, blush)
        d.arc((px - r * 0.20, py - r * 0.02, px + r * 0.20, py + r * 0.28), 20, 160, fill=(86, 106, 142, 220), width=max(1, int(1.5 * u)))
        for index in range(2):
            _glow_spot(d, px + (r * 0.9 if index else -r * 1.05), py - r * (0.9 + index * 0.5), 2.0 * u, light, 150)
    elif style == "microbot":
        d.rounded_rectangle((px - r, py - r * 0.90, px + r, py + r * 0.96), radius=int(r * 0.36), fill=shade + (255,))
        d.rounded_rectangle((px - r * 0.92, py - r * 0.82, px + r * 0.92, py + r * 0.88), radius=int(r * 0.32), fill=body + (255,))
        d.rounded_rectangle((px - r * 0.68, py - r * 0.54, px + r * 0.68, py + r * 0.30), radius=int(r * 0.24), fill=(28, 38, 54, 255))
        for side in (-1, 1):
            ell(px + side * r * 0.28, py - r * 0.12, r * 0.12, r * 0.16, light + (255,))
            d.rounded_rectangle((
                px + side * r * 0.94 - r * 0.20, py + r * 0.10,
                px + side * r * 0.94 + r * 0.20, py + r * 0.56,
            ), radius=int(r * 0.16), fill=shade + (255,))
        d.arc((px - r * 0.26, py - r * 0.16, px + r * 0.26, py + r * 0.16), 20, 160, fill=light + (220,), width=max(1, int(1.6 * u)))
        d.line((px, py - r * 0.90, px, py - r * 1.30), fill=shade + (255,), width=max(2, int(2.2 * u)))
        _glow_spot(d, px, py - r * 1.42, r * 0.14, pal["horn"], 240)
        d.rounded_rectangle((px - r * 0.34, py + r * 0.56, px + r * 0.34, py + r * 0.72), radius=int(r * 0.08), fill=light + (220,))
    elif style == "drone":
        # mały dron: ramiona ze śmigłami i oko kamery
        _glow_spot(d, px, py + r * 0.10, r * 0.50, light, 55)
        for side in (-1, 1):
            d.line((px, py - r * 0.10, px + side * r * 1.64, py - r * 0.72), fill=shade + (255,), width=max(2, int(3.4 * u)))
            ell(px + side * r * 1.64, py - r * 0.74, r * 0.50, r * 0.13, light + (200,))
            ell(px + side * r * 1.64, py - r * 0.74, r * 0.14, r * 0.14, shade + (255,))
        d.rounded_rectangle((px - r * 0.92, py - r * 0.56, px + r * 0.92, py + r * 0.72), radius=int(r * 0.40), fill=shade + (255,))
        d.rounded_rectangle((px - r * 0.84, py - r * 0.50, px + r * 0.84, py + r * 0.64), radius=int(r * 0.34), fill=body + (255,))
        ell(px, py + r * 0.10, r * 0.36, r * 0.36, (12, 20, 28, 255))
        ell(px, py + r * 0.10, r * 0.22, r * 0.22, light + (255,))
        ell(px - r * 0.08, py, r * 0.07, r * 0.07, (255, 255, 255, 235))
        d.rectangle((px - r * 0.20, py - r * 0.46, px + r * 0.20, py - r * 0.34), fill=light + (190,))
    elif style == "byte":
        # pikselowy robaczek z bety
        d.rounded_rectangle((px - r * 0.90, py - r * 0.80, px + r * 0.90, py + r * 0.94), radius=int(r * 0.26), fill=shade + (255,))
        d.rounded_rectangle((px - r * 0.82, py - r * 0.72, px + r * 0.82, py + r * 0.86), radius=int(r * 0.20), fill=body + (255,))
        for side in (-1, 1):
            d.rectangle((
                px + side * r * 0.52 - r * 0.20, py - r * 0.30,
                px + side * r * 0.52 + r * 0.20, py + r * 0.04,
            ), fill=(18, 26, 34, 255))
            d.rectangle((
                px + side * r * 0.52 - r * 0.08, py - r * 0.26,
                px + side * r * 0.52 + r * 0.08, py - r * 0.10,
            ), fill=light + (255,))
        for index in range(3):
            y0 = py + r * (0.26 + index * 0.18)
            d.rectangle((px - r * 0.36 + index * r * 0.06, y0, px + r * 0.36 - index * r * 0.06, y0 + r * 0.09), fill=light + (200,))
        d.line((px, py - r * 0.82, px, py - r * 1.12), fill=shade + (255,), width=max(2, int(2.4 * u)))
        ell(px, py - r * 1.20, r * 0.12, r * 0.12, light + (235,))
    else:  # star
        d.polygon(_star_points(px, py, r * 1.44, r * 0.68), fill=shade + (255,))
        d.polygon(_star_points(px, py - r * 0.05, r * 1.30, r * 0.60), fill=body + (255,))
        d.polygon(_star_points(px + r * 0.10, py - r * 0.12, r * 0.70, r * 0.34), fill=light + (95,))
        eyes(px, py - r * 0.04, r * 0.52, (74, 52, 20), 0.58)
        ell(px - r * 0.60, py + r * 0.24, r * 0.20, r * 0.12, blush)
        ell(px + r * 0.60, py + r * 0.24, r * 0.20, r * 0.12, blush)
        d.arc((px - r * 0.22, py + r * 0.10, px + r * 0.22, py + r * 0.40), 20, 160, fill=(150, 100, 34, 235), width=max(1, int(1.6 * u)))
        for sx, sy, sr in ((-0.95, -0.95, 1.5), (1.05, -0.55, 1.1), (0.85, 0.95, 0.9)):
            _glow_spot(d, px + sx * r, py + sy * r, sr * u, light, 200)

    alpha = art.getchannel("A").filter(ImageFilter.GaussianBlur(4.5 * u / 2))
    shadow = Image.new("RGBA", (big, big), (14, 10, 22, 0))
    shadow.putalpha(alpha.point(lambda value: min(255, int(value * 0.34))))
    out = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    out.alpha_composite(shadow, (int(2.4 * u), int(3.4 * u)))
    out.alpha_composite(art)
    return out.resize((size, size), Image.LANCZOS)


def build_avatar_bg(style: str, phase: float, size: int = COSMETIC_SIZE) -> Image.Image:
    """Klatka animowanego tła awatara. `phase` w 0..1 przesuwa ruch animacji."""
    pal = BG_STYLES[style]
    tau = math.tau
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    dx, dy = xx - 0.5, yy - 0.5
    dist = np.hypot(dx, dy) * 2.0
    top = np.array(pal["top"], dtype=np.float32)
    bottom = np.array(pal["bottom"], dtype=np.float32)
    glow = np.array(pal["glow"], dtype=np.float32)
    tone = top[None, None, :] * (1.0 - yy[..., None]) + bottom[None, None, :] * yy[..., None]
    tone += glow[None, None, :] * (np.exp(-(dist**2) / 1.0) * 0.50)[..., None]

    if style == "stars":
        rng = np.random.default_rng(11)
        xs, ys, br = rng.random(46), rng.random(46), rng.random(46)
        tone *= (0.88 + 0.18 * np.sin(xx * 5.0 + tau * phase))[..., None]
    elif style == "aurora":
        wave = 0.40 + 0.10 * np.sin(xx * 6.5 + tau * phase)
        ribbon = np.exp(-((yy - wave) ** 2) / 0.010)
        ribbon += 0.65 * np.exp(-((yy - wave - 0.15) ** 2) / 0.016)
        ribbon += 0.35 * np.exp(-((yy - wave + 0.14) ** 2) / 0.012)
        col = np.array(pal["accent"], dtype=np.float32)
        tone += col[None, None, :] * (ribbon * 0.55)[..., None]
        tone *= (0.90 + 0.16 * np.sin(yy * 9.0 - tau * phase))[..., None]
    elif style == "nebula":
        # chmury z sinusów: gładkie i bez szwu przy animacji
        swirl = 0.5 + 0.5 * np.sin(xx * 7.0 + np.sin(yy * 5.0 + tau * phase) * 2.2)
        swirl2 = 0.5 + 0.5 * np.sin(xx * 11.0 - yy * 8.0 + tau * phase * 1.3)
        cloud = np.clip(swirl * 0.62 + swirl2 * 0.38 - 0.18, 0.0, 1.0)
        col = np.array(pal["accent"], dtype=np.float32)
        tone += col[None, None, :] * (cloud * 0.45)[..., None]
        tone *= (0.82 + 0.34 * cloud)[..., None]
    elif style == "gold":
        rng = np.random.default_rng(31)
        xs, ys, br = rng.random(36), rng.random(36), rng.random(36)
        col = np.array(pal["accent"], dtype=np.float32)
        shine = 0.5 + 0.5 * np.sin(np.arctan2(dy, dx) * 3.0 + tau * phase)
        tone += col[None, None, :] * (shine**3 * 0.22)[..., None]
    elif style == "ice":
        sweep = np.exp(-(((xx + yy * 0.4) - ((phase * 1.6) % 1.4) + 0.2) ** 2) / 0.02)
        col = np.array(pal["accent"], dtype=np.float32)
        tone += col[None, None, :] * (sweep * 0.45)[..., None]
        rng = np.random.default_rng(41)
        xs, ys, br = rng.random(40), rng.random(40), rng.random(40)
    elif style == "fire":
        heat = 0.5 + 0.5 * np.sin(xx * 9.0 + yy * 6.0 + tau * phase)
        col = np.array(pal["glow"], dtype=np.float32)
        tone += col[None, None, :] * (heat * 0.30)[..., None]
        tone *= (0.86 + 0.26 * (1.0 - yy))[..., None]
    elif style == "ocean":
        offset = 0.05 * np.sin(xx * 8.0 + tau * phase)
        for band in (0.30, 0.52, 0.74):
            line = np.exp(-(((yy - band - offset) ** 2) / 0.0014))
            tone += np.array(pal["glow"], dtype=np.float32)[None, None, :] * (line * 0.32)[..., None]
        col = np.array(pal["accent"], dtype=np.float32)
        tone += col[None, None, :] * (np.exp(-((xx - 0.5) ** 2) / 0.04) * 0.24)[..., None]
    elif style == "storm":
        flash = 0.5 + 0.5 * math.sin(tau * phase)
        bolt = np.exp(-(((xx - 0.58 - 0.10 * np.sin(yy * 9.0)) ** 2)) / 0.0022)
        col = np.array(pal["accent"], dtype=np.float32)
        tone += col[None, None, :] * (bolt * (0.10 + 0.30 * flash))[..., None]
        tone *= (0.88 + 0.14 * np.sin(xx * 7.0 + yy * 5.0 + tau * phase))[..., None]
    elif style == "blizzard":
        streak = 0.5 + 0.5 * np.sin(xx * 9.0 + yy * 14.0 + tau * phase)
        tone += np.array(pal["accent"], dtype=np.float32)[None, None, :] * (streak**6 * 0.22)[..., None]
        tone *= (0.86 + 0.20 * (1.0 - yy))[..., None]
    elif style == "rainbow":
        for index, col in enumerate(((255, 120, 120), (255, 206, 110), (150, 240, 150), (140, 200, 255), (200, 160, 255))):
            ring = np.exp(-(((dist - (0.28 + index * 0.10)) / 0.034) ** 2))
            tone += np.array(col, dtype=np.float32)[None, None, :] * (ring * 0.30)[..., None]
        tone *= (0.88 + 0.12 * np.sin(tau * phase))[..., None]
    elif style == "meteor":
        streak = np.exp(-((xx * 0.8 + yy - 1.05 - 0.15 * np.sin(phase * tau)) ** 2) / 0.004)
        tone += np.array(pal["glow"], dtype=np.float32)[None, None, :] * (streak * 0.35)[..., None]
    elif style == "amber":
        swirl = 0.5 + 0.5 * np.sin(np.arctan2(dy, dx) * 2.0 + dist * 7.0 - tau * phase)
        tone += np.array(pal["glow"], dtype=np.float32)[None, None, :] * (swirl * 0.24)[..., None]
    elif style == "lava":
        crack = np.abs(np.sin(xx * 11.0 + np.sin(yy * 7.0 + tau * phase) * 2.4))
        glow_crack = np.exp(-((crack - 0.10) ** 2) / 0.002)
        tone += np.array(pal["accent"], dtype=np.float32)[None, None, :] * (glow_crack * 0.42)[..., None]
    elif style == "blackhole":
        hole = np.clip((dist - 0.16) / 0.05, 0.0, 1.0)
        tone *= (0.20 + 0.80 * hole)[..., None]
        ring = np.exp(-(((dist - 0.30) / 0.035) ** 2))
        tone += np.array(pal["glow"], dtype=np.float32)[None, None, :] * (ring * 0.60)[..., None]
    else:  # candy
        angle = np.arctan2(dy, dx)
        swirl = 0.5 + 0.5 * np.sin(angle * 4.0 - dist * 5.0 + tau * phase)
        col = np.array(pal["accent"], dtype=np.float32)
        tone += col[None, None, :] * (swirl * 0.26)[..., None]

    img = Image.fromarray(np.clip(tone, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    d = ImageDraw.Draw(img)
    if style in ("stars", "gold", "ice"):
        for x, y, b in zip(xs.tolist(), ys.tolist(), br.tolist(), strict=False):
            py = ((y - phase * (0.35 if style == "gold" else 0.15)) % 1.0) * size
            twinkle = 0.45 + 0.55 * math.sin(tau * (phase * 1.0 + b))
            radius = (0.6 + 1.8 * b**2) * size / 192
            alpha = int(90 + 150 * max(0.0, twinkle))
            color = (255, 255, 255) if style != "gold" else (255, 226, 160)
            d.ellipse((x * size - radius, py - radius, x * size + radius, py + radius), fill=color + (alpha,))
    if style == "fire":
        for index in range(26):
            px = (0.06 + 0.88 * ((index * 37) % 100) / 100.0) * size
            py = (0.94 - ((phase * 1.4 + index * 0.13) % 1.0) * 0.86) * size
            radius = (0.7 + 1.4 * ((index * 13) % 7) / 7.0) * size / 192
            d.ellipse((px - radius, py - radius, px + radius, py + radius), fill=(255, 198, 104, 190))
    elif style == "ocean":
        for index in range(14):
            px = size * (0.08 + 0.84 * ((index * 29) % 100) / 100.0)
            py = size * (0.14 + 0.82 * ((phase + index * 0.11) % 1.0))
            radius = (0.8 + 1.1 * ((index * 7) % 5) / 5.0) * size / 192
            d.ellipse((px - radius, py - radius, px + radius, py + radius), fill=(214, 246, 255, 120))
    elif style == "storm":
        if (phase % 0.5) < 0.14:
            d.line([
                (size * 0.60, 0.0), (size * 0.46, size * 0.38),
                (size * 0.62, size * 0.36), (size * 0.44, size * 0.72),
            ], fill=(228, 242, 255, 205), width=max(1, size // 96))
    elif style == "candy":
        for index in range(16):
            angle = index * 0.9 + phase * tau
            radius = size * (0.10 + 0.03 * (index % 5))
            px = size * 0.5 + math.cos(angle) * radius
            py = size * 0.5 + math.sin(angle) * radius
            dot = (1.4 + 1.2 * ((index * 5) % 4) / 4.0) * size / 192
            d.ellipse((px - dot, py - dot, px + dot, py + dot), fill=(255, 236, 246, 150))
    if style == "meteor":
        for index in range(6):
            progress = (phase + index * 0.17) % 1.0
            sx = size * (0.08 + 0.80 * ((index * 29) % 100) / 100.0)
            sy = size * (0.04 + 0.72 * progress)
            step = 2 * size / 192
            d.line((sx, sy, sx + 7 * step, sy - 9 * step), fill=(255, 214, 150, 210), width=max(1, int(2 * step)))
            d.ellipse((sx - 2 * step, sy - 2 * step, sx + 2 * step, sy + 2 * step), fill=(255, 240, 210, 230))
    elif style == "blizzard":
        for index in range(30):
            sx = size * ((index * 37) % 100) / 100.0
            sy = size * ((index * 53 + phase * 100) % 100) / 100.0
            radius = (1.0 + (index % 3) * 0.5) * size / 192
            d.ellipse((sx - radius, sy - radius, sx + radius, sy + radius), fill=(255, 255, 255, 170))
    elif style == "amber":
        for index in range(12):
            sx = size * (0.12 + 0.76 * ((index * 29) % 100) / 100.0)
            sy = size * (0.92 - ((phase * 0.6 + index * 0.09) % 0.9))
            radius = (0.8 + (index % 4) * 0.4) * size / 192
            d.ellipse((sx - radius, sy - radius, sx + radius, sy + radius), fill=(255, 226, 160, 200))
    elif style == "lava":
        for index in range(10):
            sx = size * (0.10 + 0.80 * ((index * 41) % 100) / 100.0)
            sy = size * (0.95 - ((phase * 0.8 + index * 0.11) % 0.9))
            radius = (1.0 + (index % 4) * 0.6) * size / 192
            d.ellipse((sx - radius, sy - radius, sx + radius, sy + radius), fill=(255, 176, 90, 210))
    elif style == "rainbow":
        for index in range(9):
            angle = index * 0.7 + phase * tau
            radius = size * (0.34 + 0.05 * (index % 3))
            sx = size * 0.5 + math.cos(angle) * radius
            sy = size * 0.5 + math.sin(angle) * radius
            dot = (1.2 + (index % 3) * 0.6) * size / 192
            d.ellipse((sx - dot, sy - dot, sx + dot, sy + dot), fill=(255, 255, 255, 190))
    elif style == "blackhole":
        for index in range(18):
            angle = index * 0.35 + phase * tau * 0.5
            radius = size * (0.30 + 0.06 * (index % 4))
            sx = size * 0.5 + math.cos(angle) * radius
            sy = size * 0.5 + math.sin(angle) * radius * 0.35
            dot = (0.9 + (index % 3) * 0.5) * size / 192
            d.ellipse((sx - dot, sy - dot, sx + dot, sy + dot), fill=(226, 234, 255, 200))
    elif style == "matrix":
        # deszcz kodu: pionowe kolumny o różnym rytmie
        col = np.array(pal["accent"], dtype=np.float32)
        columns = np.floor(xx * 14.0)
        rhythm = 0.5 + 0.5 * np.sin(columns * 2.1 + 0.7)
        fall = np.clip(np.sin(yy * 7.0 - tau * phase * 1.5 + columns * 1.7), 0.0, 1.0) ** 3.0
        tone += col[None, None, :] * (rhythm * fall * 0.70)[..., None]
        tone *= (0.62 + 0.55 * rhythm * fall)[..., None]
    elif style == "cyber":
        # neonowa siatka przesuwająca się w rytm animacji
        col = np.array(pal["accent"], dtype=np.float32)
        grid_x = np.exp(-((((xx * 9.0 + phase) % 1.0) - 0.5) ** 2) / 0.0022)
        grid_y = np.exp(-((((yy * 9.0 - phase) % 1.0) - 0.5) ** 2) / 0.0022)
        grid = np.clip(grid_x * 0.55 + grid_y * 0.55, 0.0, 1.0)
        tone += col[None, None, :] * (grid * (0.30 + 0.55 * yy))[..., None]
        tone += np.array(pal["glow"], dtype=np.float32)[None, None, :] * (np.exp(-(dist ** 2) / 1.4) * 0.30)[..., None]

    if style == "matrix":
        # pionowe kolumny "kodu" opadające w rytm animacji
        step = 1.9 * size / 192
        for index in range(22):
            sx = ((index * 41) % 100) / 100.0 * size
            length = (0.10 + 0.22 * ((index * 17) % 7) / 7.0) * size
            top = ((phase * 1.4 + index * 0.13) % 1.0) * size - length * 0.4
            cursor = top
            while cursor < top + length:
                if 0.0 < cursor < size:
                    d.rectangle(
                        (sx, cursor, sx + step * 1.6, cursor + step),
                        fill=(140, 255, 175, 210),
                    )
                cursor += step * 2.1
    elif style == "cyber":
        # neonowa siatka i przesuwający się pasek skanowania
        width = max(1, int(1.4 * size / 192))
        for index in range(7):
            y = size * (0.12 + 0.13 * index)
            d.line((0, y, size, y), fill=(110, 245, 255, 85), width=width)
            x = size * (0.10 + 0.133 * index)
            d.line((x, 0, x, size), fill=(255, 90, 210, 70), width=width)
        sweep = ((phase * 2.0) % 1.0) * size
        d.line((0, sweep, size, sweep), fill=(190, 255, 255, 130), width=max(1, width * 2))

    # obrączka i winieta, żeby tło ładnie sąsiadowało z portretem
    accent = pal["accent"]
    d.ellipse((size * 0.035, size * 0.035, size * 0.965, size * 0.965), outline=accent + (150,), width=max(1, size // 96))
    d.ellipse((size * 0.18, size * 0.18, size * 0.82, size * 0.82), outline=accent + (26,), width=max(1, size // 128))
    img.putalpha(Image.composite(img.getchannel("A"), Image.new("L", (size, size), 0), _disc_mask(size, 0.492)))
    return img


def write_cosmetics(only: list[str] | None = None) -> None:
    """Zapisuje portrety, nakładki i klatki animowanych teł awatarów."""
    for style in AVATAR_STYLES:
        if only and style not in only:
            continue
        target = ASSETS / f"avatar_{style}.png"
        build_avatar(style).save(target, "PNG", optimize=True)
        print(f"avatar_{style}.png  {target.stat().st_size / 1024:.1f} KB")
    for style in OVERLAY_STYLES:
        target = ASSETS / f"overlay_{style}.png"
        build_overlay(style).save(target, "PNG", optimize=True)
        print(f"overlay_{style}.png  {target.stat().st_size / 1024:.1f} KB")
    for style in HELD_STYLES:
        target = ASSETS / f"held_{style}.png"
        build_held(style).save(target, "PNG", optimize=True)
        print(f"held_{style}.png  {target.stat().st_size / 1024:.1f} KB")
    for style in AURA_STYLES:
        target = ASSETS / f"aura_{style}.png"
        build_aura(style).save(target, "PNG", optimize=True)
        print(f"aura_{style}.png  {target.stat().st_size / 1024:.1f} KB")
    for style in PET_STYLES:
        target = ASSETS / f"pet_{style}.png"
        build_pet(style).save(target, "PNG", optimize=True)
        print(f"pet_{style}.png  {target.stat().st_size / 1024:.1f} KB")
    default = build_avatar_bg("stars", 0.0)
    target = ASSETS / "avatar_bg_default.png"
    default.save(target, "PNG", optimize=True)
    print(f"avatar_bg_default.png  {target.stat().st_size / 1024:.1f} KB")
    for style in BG_STYLES:
        if only and style not in only:
            continue
        for frame in range(AVATAR_BG_FRAMES):
            art = build_avatar_bg(style, frame / AVATAR_BG_FRAMES)
            target = ASSETS / f"avatar_bg_{style}_{frame}.png"
            art.save(target, "PNG", optimize=True)
        print(f"avatar_bg_{style}_0..{AVATAR_BG_FRAMES - 1}.png  gotowe")


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    only = [name for name in sys.argv[2:] if name]
    if what == "bgpreview":
        # szybki podgląd w połowie rozdzielczości, do %TEMP% (nie rusza assetów)
        import tempfile
        import time

        globals()["W"], globals()["H"] = 1440, 960
        out = Path(tempfile.gettempdir()) / "aurum_bgpreview"
        out.mkdir(exist_ok=True)
        for world in only or list(PALETTES):
            start = time.time()
            image = build_background(world, PALETTES[world])
            target = out / f"bg_{world}.png"
            image.save(target, "PNG")
            print(f"{target}  {time.time() - start:.1f}s")
    # Najpierw planety: tła korzystają z ich realistycznych grafik.
    if what in ("all", "planets", "space"):
        write_planets(only or None)
    if what in ("all", "space"):
        write_space_heroes(only or None)
    if what in ("all", "bg"):
        write_backgrounds(only or None)
    if what in ("all", "art"):
        write_art(only or None)
    if what in ("all", "logo"):
        write_logo()
    if what in ("all", "wordmark"):
        write_wordmark()
    if what in ("all", "cosmetics"):
        write_cosmetics(only or None)
