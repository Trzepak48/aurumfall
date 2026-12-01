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
    """Warstwa gwiazd z poświatą - rysowana w rozmiarze 1/2 i powiększana."""
    layer = Image.new("L", (width // 2, height // 2), 0)
    draw = ImageDraw.Draw(layer)
    xs = rng.integers(0, width // 2 - 1, count)
    ys = rng.integers(0, height // 2 - 1, count)
    bright = rng.random(count)
    for x, y, b in zip(xs.tolist(), ys.tolist(), bright.tolist(), strict=False):
        radius = 0.4 + 1.5 * b**3
        draw.ellipse(
            (x - radius, y - radius, x + radius, y + radius),
            fill=int(140 + 115 * b),
        )
    # kilka jaśniejszych gwiazd z krzyżową poświatą
    for _ in range(max(6, count // 90)):
        x = int(rng.integers(8, width // 2 - 8))
        y = int(rng.integers(8, height // 2 - 8))
        length = int(rng.integers(3, 9))
        draw.line((x - length, y, x + length, y), fill=210, width=1)
        draw.line((x, y - length, x, y + length), fill=210, width=1)
    layer = layer.filter(ImageFilter.GaussianBlur(0.6))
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

    # mgławice: dwie warstwy szumu w kolorach akcentu
    for color, gain, scale in (
        (accent, palette["accent_gain"], 3),
        (accent2, palette["accent2_gain"], 6),
    ):
        clouds = fbm(W, H, 6, rng, base=scale)
        clouds = np.clip((clouds - 0.44) * 2.6, 0.0, 1.0) ** 1.5
        image += color[None, None, :] * (clouds * gain)[..., None]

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
    image += tint[None, None, :] * (stars * palette.get("star_gain", 0.85))[..., None]
    # druga, chłodniejsza warstwa gwiazd + poświata wokół najjaśniejszych
    dust = _stars(W, H, int(palette.get("stars", 900) * 0.45), rng)
    tint2 = np.array(palette.get("star_tint2", [186, 210, 255]), dtype=np.float32) / 255.0
    image += tint2[None, None, :] * (dust * 0.55)[..., None]
    image += tint[None, None, :] * (_bloom(stars, 5.0) * 0.30)[..., None]

    ring_alpha = None
    if palette.get("rings"):
        rcx, rcy, rr = palette["rings"]
        ring_alpha = _rings(W, H, rcx * W, (rcy - 0.05) * H, rr * W * 0.72)
        ring_color = np.array(
            palette.get("ring_color", [236, 226, 204]), dtype=np.float32
        ) / 255.0
        far = ring_alpha * (yy < rcy * H)
        image += ring_color[None, None, :] * (far * 0.55)[..., None]

    # kula tła mniejsza i wyżej - grunt oraz poświata mają własne miejsce w kadrze
    planet_scale = 0.72
    planet_lift = -0.05
    if palette.get("planet"):
        cx, cy, r, light, emissive = palette["planet"]
        pr = r * planet_scale
        # kula nie może wyjechać za kadr — kadr ma zostać czysty
        px = min(max(cx, pr + 0.02), 1.0 - pr - 0.02)
        py = min(max(cy + planet_lift, pr + 0.04), 1.0 - pr)
        color, mask = _planet(
            W, H, px * W, py * H, pr * W, (light, emissive), rng
        )
        image = image * (1 - mask[..., None]) + color

    if ring_alpha is not None and palette.get("rings"):
        rcx, rcy, _rr = palette["rings"]
        near = ring_alpha * (yy >= (rcy + planet_lift) * H)
        image += ring_color[None, None, :] * (near * 0.68)[..., None]

    # otoczenie planety: grunt, słońce, kryształy, pył
    _apply_props(image, rng, world, palette)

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
        "planet": (0.34, 0.60, 0.24, rgb(235, 220, 180), rgb(120, 140, 190)),
        "rings": (0.34, 0.60, 0.24),
        "stars": 1000, "star_gain": 0.85, "star_tint": (225, 240, 255),
    },
    "galaxy": {
        "top": (24, 18, 52), "bottom": (6, 5, 16),
        "accent": (130, 90, 220), "accent_gain": 0.34, "accent2": (220, 150, 255), "accent2_gain": 0.16,
        "glow": (0.78, 0.28, 0.42, 0.45, (200, 150, 255)),
        "stars": 1500, "star_gain": 0.9, "star_tint": (235, 220, 255),
    },
    "nebula": {
        "top": (10, 34, 44), "bottom": (3, 9, 14),
        "accent": (70, 210, 195), "accent_gain": 0.36, "accent2": (200, 120, 240), "accent2_gain": 0.18,
        "glow": (0.30, 0.42, 0.30, 0.30, (120, 240, 220)),
        "stars": 1400, "star_gain": 0.9, "star_tint": (215, 255, 250),
    },
    "quasar": {
        "top": (18, 26, 56), "bottom": (5, 7, 18),
        "accent": (110, 160, 255), "accent_gain": 0.32, "accent2": (235, 245, 255), "accent2_gain": 0.22,
        "glow": (0.5, 0.5, 0.26, 0.55, (200, 225, 255)),
        "stars": 1600, "star_gain": 1.0, "star_tint": (235, 245, 255),
    },
    "void": {
        "top": (8, 14, 16), "bottom": (2, 4, 5),
        "accent": (50, 160, 90), "accent_gain": 0.20, "accent2": (120, 255, 170), "accent2_gain": 0.08,
        "stars": 700, "star_gain": 0.75, "star_tint": (200, 255, 220), "min_light": 0.15,
    },
    "singularity": {
        "top": (46, 34, 8), "bottom": (10, 7, 3),
        "accent": (240, 190, 80), "accent_gain": 0.34, "accent2": (255, 235, 170), "accent2_gain": 0.18,
        "glow": (0.5, 0.5, 0.30, 0.55, (255, 210, 120)),
        "planet": (0.30, 0.62, 0.20, rgb(255, 240, 190), rgb(190, 130, 30)),
        "stars": 1200, "star_gain": 0.9, "star_tint": (255, 235, 200),
    },
    "dream": {
        "top": (28, 24, 58), "bottom": (7, 6, 18),
        "accent": (150, 130, 250), "accent_gain": 0.34, "accent2": (235, 200, 255), "accent2_gain": 0.20,
        "glow": (0.34, 0.36, 0.36, 0.34, (190, 170, 255)),
        "stars": 1500, "star_gain": 0.85, "star_tint": (230, 220, 255), "min_light": 0.2,
    },
    "aurum": {
        "top": (44, 30, 6), "bottom": (9, 6, 2),
        "accent": (245, 197, 66), "accent_gain": 0.36, "accent2": (255, 235, 160), "accent2_gain": 0.20,
        "glow": (0.5, 0.18, 0.34, 0.42, (255, 205, 90)),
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
        print(f"bg_{world}.png  {target.stat().st_size / 1024:.0f} KB  ({time.time() - start:.1f}s)")

    # tło pierwszej klatki (zanim wybierze się świat) ma być tak samo ostre
    default = ASSETS / "bg.png"
    default.write_bytes((ASSETS / "bg_earth.png").read_bytes())
    print(f"bg.png  {default.stat().st_size / 1024:.0f} KB")


# ------------------------------------------------------------- sceny ---

SCENES: dict[str, dict] = {
    "earth": {"style": "ocean", "props": ("hills",)},
    "moon": {"style": "rock", "props": ("craters",)},
    "mars": {"style": "rust", "props": ("sun", "dunes")},
    "saturn": {"style": "gas", "props": ("ice",)},
    "galaxy": {"style": "spiral", "props": ()},
    "nebula": {"style": "cloud", "props": ()},
    "quasar": {"style": "beam", "props": ("beams",)},
    "void": {"style": "void", "props": ("mist",)},
    "singularity": {"style": "hole", "props": ()},
    "dream": {"style": "dream", "props": ("islands",)},
    "aurum": {"style": "gold", "props": ("dust",)},
}


def _smoothstep(edge0: float, edge1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _horizon(image: np.ndarray, rng: np.random.Generator, color: tuple, y: float, amp: float) -> None:
    """Ciemny grzbiet na dole kadru — grunt, wydmy albo wzgórza."""
    height, width = image.shape[:2]
    xs = np.linspace(0.0, 1.0, width, dtype=np.float32)
    wave = np.zeros_like(xs)
    for freq, weight in ((1.0, 1.0), (2.4, 0.5), (5.1, 0.25), (9.7, 0.12)):
        wave += weight * np.sin(xs * freq * 2.0 * math.pi + float(rng.random()) * 6.283)
    line = y + amp * wave
    yy = np.arange(height, dtype=np.float32)[:, None] / height
    mask = _smoothstep(-0.5, 0.5, (yy - line[None, :]) * 420.0)
    image *= 1.0 - mask[..., None] * 0.9
    image += np.array(color, dtype=np.float32)[None, None, :] * mask[..., None]


def _sun(image: np.ndarray, cx: float = 0.70, cy: float = 0.33, radius: float = 0.14) -> None:
    """Ogromne, gorące słońce nad horyzontem."""
    height, width = image.shape[:2]
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    dist = np.sqrt((xx - cx * width) ** 2 + (yy - cy * height) ** 2) / (radius * width)
    glow = np.exp(-np.clip(dist - 1.0, 0.0, None) * 3.0)
    disk = _smoothstep(1.02, 0.96, dist)
    color = np.array((1.0, 0.62, 0.28), dtype=np.float32)
    image += color[None, None, :] * (glow * 0.55 + disk * 1.05)[..., None]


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


def _ice_spikes(image: np.ndarray, rng: np.random.Generator, count: int = 18) -> None:
    """Kryształy lodu wystające z dolnej krawędzi."""
    height, width = image.shape[:2]
    layer = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(layer)
    for _ in range(count):
        x = float(rng.uniform(0, width))
        peak = float(rng.uniform(height * 0.62, height * 0.82))
        half = float(rng.uniform(width * 0.012, width * 0.045))
        draw.polygon([(x - half, height), (x, peak), (x + half, height)], fill=190)
    layer = layer.filter(ImageFilter.GaussianBlur(1.6))
    mask = np.asarray(layer, dtype=np.float32)[..., None] / 255.0
    image *= 1.0 - mask * 0.55
    image += np.array((0.58, 0.78, 0.98), dtype=np.float32)[None, None, :] * mask * 0.35


def _islands(image: np.ndarray, rng: np.random.Generator, palette: dict) -> None:
    """Sen: ciemne wyspy wiszące w mgle, z jasną krawędzią od dołu."""
    height, width = image.shape[:2]
    layer = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(layer)
    for _ in range(9):
        cx = float(rng.uniform(0.04, 0.96)) * width
        cy = float(rng.uniform(0.26, 0.68)) * height
        rx = float(rng.uniform(0.035, 0.10)) * width
        ry = rx * float(rng.uniform(0.20, 0.30))
        draw.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=225)
        draw.ellipse((cx - rx * 0.9, cy + ry * 0.1, cx + rx * 0.9, cy + ry * 0.45), fill=255)
    layer = layer.filter(ImageFilter.GaussianBlur(1.6))
    mask = np.asarray(layer, dtype=np.float32)[..., None] / 255.0
    accent = np.array(palette["accent2"], dtype=np.float32) / 255.0
    image *= 1.0 - mask * 0.55
    image += accent[None, None, :] * mask * 0.30


def _mist(image: np.ndarray, rng: np.random.Generator, palette: dict) -> None:
    """Pustka: ledwo widoczna zielona mgła wokół centrum kadru."""
    height, width = image.shape[:2]
    small = fbm(width // 4, height // 4, 5, rng, base=3)
    layer = Image.fromarray((np.clip(small, 0.0, 1.0) * 255).astype(np.uint8), "L")
    layer = layer.resize((width, height), Image.BICUBIC).filter(
        ImageFilter.GaussianBlur(width * 0.015)
    )
    mask = np.asarray(layer, dtype=np.float32) / 255.0
    accent = np.array(palette["accent"], dtype=np.float32) / 255.0
    image += accent[None, None, :] * (mask * 0.20)[..., None]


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
    image += accent[None, None, :] * mask * 0.65


def _apply_props(image: np.ndarray, rng: np.random.Generator, world: str, palette: dict) -> None:
    """Elementy otoczenia, które odróżniają światy od siebie."""
    scene = SCENES.get(world, {})
    for prop in scene.get("props", ()):
        if prop == "hills":
            _horizon(image, rng, (0.010, 0.025, 0.050), 0.87, 0.045)
            _horizon(image, rng, (0.020, 0.040, 0.070), 0.94, 0.030)
        elif prop == "dunes":
            _horizon(image, rng, (0.30, 0.10, 0.045), 0.80, 0.035)
            _horizon(image, rng, (0.16, 0.045, 0.025), 0.90, 0.045)
        elif prop == "craters":
            _horizon(image, rng, (0.055, 0.060, 0.072), 0.86, 0.020)
            _craters(image, rng)
        elif prop == "ice":
            _ice_spikes(image, rng)
        elif prop == "sun":
            _sun(image)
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

PLANET_SIZE = 256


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


def _planet_texture(style: str, size: int, rng: np.random.Generator, palette: dict) -> np.ndarray:
    """Powierzchnia planety zależna od świata (ocean, skały, gaz, lód, złoto…)."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    nx = xx / size
    ny = yy / size

    if style == "ocean":
        land = _smoothstep(0.52, 0.58, fbm(size, size, 5, rng, base=3))
        sea = np.array((0.04, 0.15, 0.38), np.float32)
        land_color = np.array((0.17, 0.40, 0.18), np.float32) * 0.75 + np.array((0.60, 0.52, 0.30), np.float32) * 0.25
        surf = sea * (1 - land[..., None]) + land_color * land[..., None]
        polar = np.abs((yy - (size - 1) / 2) / (size * 0.46))
        cap = _smoothstep(0.70, 0.95, polar)
        surf = surf * (1 - cap[..., None]) + np.array((0.92, 0.96, 1.0), np.float32) * cap[..., None]
        clouds = _smoothstep(0.60, 0.76, fbm(size, size, 4, rng, base=6))
        surf = surf * (1 - clouds[..., None] * 0.38) + np.array((0.96, 0.98, 1.0), np.float32) * clouds[..., None] * 0.38
        return surf

    if style in ("rock", "rust"):
        rock = fbm(size, size, 6, rng, base=5)
        if style == "rock":
            tone = np.array((0.55, 0.58, 0.63), np.float32)
            dark = np.array((0.26, 0.28, 0.32), np.float32)
        else:
            tone = np.array((0.66, 0.30, 0.15), np.float32)
            dark = np.array((0.30, 0.11, 0.06), np.float32)
        surf = dark + (tone - dark) * _smoothstep(0.32, 0.72, rock)[..., None]
        streaks = 0.5 + 0.5 * np.sin(ny * 30 + rock * 7)
        surf *= (0.86 + 0.2 * streaks)[..., None]
        polar = np.abs((yy - (size - 1) / 2) / (size * 0.46))
        if style == "rust":
            cap = _smoothstep(0.78, 0.96, polar)
            surf = surf * (1 - cap[..., None]) + np.array((0.95, 0.93, 0.88), np.float32) * cap[..., None]
        else:
            # księżyc: kratery na powierzchni
            layer = Image.new("L", (size, size), 0)
            crater = ImageDraw.Draw(layer)
            for _ in range(80):
                cx = float(rng.uniform(size * 0.06, size * 0.94))
                cy = float(rng.uniform(size * 0.06, size * 0.94))
                radius = float(rng.uniform(size * 0.008, size * 0.034))
                crater.ellipse(
                    (cx - radius, cy - radius, cx + radius, cy + radius),
                    outline=210,
                    width=max(1, int(size * 0.0035)),
                )
                crater.ellipse(
                    (cx - radius * 0.55, cy - radius * 0.55, cx + radius * 0.55, cy + radius * 0.55),
                    fill=70,
                )
            marks = np.asarray(
                layer.filter(ImageFilter.GaussianBlur(size * 0.003)), dtype=np.float32
            )[..., None] / 255.0
            surf = surf * (1 - marks * 0.7) + np.array((0.82, 0.85, 0.90), np.float32) * marks * 0.45
        return surf

    if style == "gas":
        bands = 0.5 + 0.5 * np.sin(ny * 24 + fbm(size, size, 3, rng, base=2) * 5)
        light_band = np.array((0.92, 0.84, 0.64), np.float32)
        dark_band = np.array((0.58, 0.47, 0.32), np.float32)
        return dark_band + (light_band - dark_band) * bands[..., None]

    if style == "cloud":
        gas = fbm(size, size, 5, rng, base=4)
        base = np.array(palette["accent"], np.float32) / 255.0
        return base * (0.5 + 0.9 * gas[..., None])

    if style == "dream":
        mist = fbm(size, size, 5, rng, base=4)
        surf = np.array((0.52, 0.42, 0.86), np.float32) * (0.55 + 0.7 * mist[..., None])
        swirl = 0.5 + 0.5 * np.sin((nx + ny) * 14 + mist * 9)
        return surf + np.array((0.32, 0.22, 0.42), np.float32) * swirl[..., None] * 0.35

    if style == "gold":
        spec = fbm(size, size, 6, rng, base=5)
        surf = np.array((0.88, 0.64, 0.22), np.float32) * (0.68 + 0.55 * spec[..., None])
        sparks = _smoothstep(0.84, 0.96, fbm(size, size, 3, rng, base=11))
        return surf + sparks[..., None] * 0.45

    if style == "void":
        return np.array((0.02, 0.05, 0.04), np.float32) + fbm(size, size, 4, rng, base=4)[..., None] * 0.06

    if style == "beam":
        yy2, xx2 = np.mgrid[0:size, 0:size].astype(np.float32)
        dx = (xx2 - (size - 1) / 2) / (size * 0.46)
        dy = (yy2 - (size - 1) / 2) / (size * 0.46)
        core = np.exp(-(dx * dx + dy * dy) * 42.0)
        jet = np.exp(-((np.abs(dx) - 0.10) ** 2) / 0.0025) * np.exp(-np.abs(dy) * 1.5)
        return np.array((0.78, 0.88, 1.0), np.float32) * (
            0.42 + 1.15 * core[..., None] + 0.75 * jet[..., None]
        )

    return np.array((0.45, 0.48, 0.55), np.float32)


def _add_rings(image: Image.Image, palette: dict) -> Image.Image:
    size = image.size[0]
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    c = (size - 1) / 2.0
    dx = (xx - c) / (size * 0.46)
    dy = (yy - c) / (size * 0.46 * 0.30)
    dist = np.sqrt(dx * dx + dy * dy)
    band = _smoothstep(1.10, 1.18, dist) * (1 - _smoothstep(1.46, 1.54, dist)) * 0.72
    band += _smoothstep(1.60, 1.68, dist) * (1 - _smoothstep(1.80, 1.88, dist)) * 0.42
    band *= 0.80 + 0.20 * np.sin(dist * 34)
    band = np.clip(band, 0.0, 1.0)
    ring_rgba = np.zeros((size, size, 4), np.float32)
    ring_rgba[..., :3] = np.array((0.95, 0.90, 0.78), np.float32)
    ring_rgba[..., 3] = band
    ring = Image.fromarray((ring_rgba * 255).astype(np.uint8), "RGBA").rotate(
        -13.0, resample=Image.BICUBIC, center=(size / 2, size / 2)
    )
    arr = np.asarray(ring).copy()
    back = arr.copy()
    back[int(c) :] = 0
    front = arr.copy()
    front[: int(c)] = 0
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.alpha_composite(Image.fromarray(back, "RGBA"))
    out.alpha_composite(image)
    out.alpha_composite(Image.fromarray(front, "RGBA"))
    return out


def _spiral_galaxy(size: int, palette: dict, rng: np.random.Generator) -> Image.Image:
    big = size * 3
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    c = big / 2
    base = tuple(int(v) for v in palette["accent"])
    bright = tuple(int(v) for v in palette["accent2"])
    for arm in range(2):
        for i in range(1400):
            t = i / 1400 * 3.1
            angle = t * 3.4 + arm * math.pi
            r = (0.05 + 0.33 * t) * big
            jitter = float(rng.normal(0, big * 0.013))
            x = c + math.cos(angle) * r + jitter
            y = c + math.sin(angle) * r * 0.55 + jitter
            alpha = int(max(70, 235 - t * 45))
            color = base if rng.random() > 0.22 else bright
            draw.ellipse((x - 2.2, y - 2.2, x + 2.2, y + 2.2), fill=color + (alpha,))
    img = img.filter(ImageFilter.GaussianBlur(big * 0.003))
    core = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    cd = ImageDraw.Draw(core)
    for step in range(26, 0, -1):
        rr = big * 0.015 + step * big * 0.004
        cd.ellipse((c - rr, c - rr, c + rr, c + rr), fill=bright + (12,))
    core = core.filter(ImageFilter.GaussianBlur(big * 0.02))
    img.alpha_composite(core)
    return img.resize((size, size), Image.LANCZOS)


def _black_hole(size: int, palette: dict, rng: np.random.Generator) -> Image.Image:
    big = size * 3
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    c = (big - 1) / 2.0
    r = np.sqrt((xx - c) ** 2 + (yy - c) ** 2)
    horizon = _smoothstep(big * 0.205, big * 0.195, r)
    photon = np.exp(-((r - big * 0.225) ** 2) / (2 * (big * 0.010) ** 2))
    disk_r = np.sqrt((xx - c) ** 2 + ((yy - c) / 0.18) ** 2)
    disk = np.exp(-((disk_r - big * 0.32) ** 2) / (2 * (big * 0.055) ** 2)) * 0.55
    glow = np.exp(-np.clip(r / (big * 0.32) - 1.0, 0.0, None) * 2.3) * 0.35

    gold = np.array((1.0, 0.80, 0.36), np.float32)
    hot = np.array((1.0, 0.94, 0.74), np.float32)
    rgba = np.zeros((big, big, 4), np.float32)
    color = gold * (disk + glow)[..., None] + hot * photon[..., None]
    color *= (1 - horizon[..., None])
    rgba[..., :3] = np.clip(color, 0, 1)
    rgba[..., 3] = np.clip(disk + glow + photon + horizon * 0.98, 0, 1)
    img = Image.fromarray((rgba * 255).astype(np.uint8), "RGBA")
    img = img.filter(ImageFilter.GaussianBlur(big * 0.003))
    return img.resize((size, size), Image.LANCZOS)


def build_planet(world: str, palette: dict) -> Image.Image:
    """Grafika planety dla karty sklepu: kula z teksturą, światłem i atmosferą."""
    style = SCENES.get(world, {}).get("style", "rock")
    size = PLANET_SIZE * 3
    rng = np.random.default_rng(abs(hash(world + "planet")) % 2**32)
    if style == "spiral":
        return _spiral_galaxy(size // 3, palette, rng)
    if style == "hole":
        return _black_hole(size // 3, palette, rng)

    dx, dy, dist, inside, nz = _sphere(size)
    texture = _planet_texture(style, size, rng, palette)

    lx, ly, lz = -0.52, -0.48, 0.70
    lambert = np.clip(dx * lx + dy * ly + nz * lz, 0.0, 1.0)
    shade = 0.10 + 0.95 * lambert**1.25
    color = texture * shade[..., None]

    atmosphere = np.array(palette["accent"], np.float32) / 255.0
    halo_power = 0.95 if style == "void" else 0.6
    halo = np.exp(-np.clip(dist - 1.0, 0.0, None) * (3.4 if style == "void" else 7.0)) * (dist > 0.95) * halo_power
    color += atmosphere * halo[..., None]
    rim_power = 0.85 if style == "void" else 0.45
    rim = np.clip(-dx * 0.7 - dy * 0.6, 0.0, 1.0) * _smoothstep(0.86, 1.0, dist) * rim_power
    color += atmosphere * rim[..., None]

    rgba = np.zeros((size, size, 4), np.float32)
    rgba[..., :3] = np.clip(color, 0, 1)
    rgba[..., 3] = np.clip(inside + halo, 0, 1)
    image = Image.fromarray((rgba * 255).astype(np.uint8), "RGBA")
    if world == "saturn":
        image = _add_rings(image, palette)
    return image.resize((PLANET_SIZE, PLANET_SIZE), Image.LANCZOS)


def write_planets(only: list[str] | None = None) -> None:
    for world, palette in PALETTES.items():
        if only and world not in only:
            continue
        image = build_planet(world, palette)
        target = ASSETS / f"planet_{world}.png"
        image.save(target, "PNG", optimize=True)
        print(f"planet_{world}.png  {target.stat().st_size / 1024:.0f} KB")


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
WORDMARK_W, WORDMARK_H = 480, 104  # rysowane w 2x, w grze pokazywane w połowie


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
    """Złoty napis „Aurumfall”: rozstrzelone litery, gradient miodu, poświata i cień."""
    width, height = WORDMARK_W * 2, WORDMARK_H * 2
    font = _wordmark_font(int(height * 0.80))
    spacing = int(height * 0.05)

    mask = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(mask)
    widths = []
    for char in WORDMARK_TEXT:
        left, _top, right, _bottom = font.getbbox(char)
        widths.append(right - left)
    total = sum(widths) + spacing * (len(WORDMARK_TEXT) - 1)
    x = (width - total) / 2
    baseline = height * 0.76
    for char, advance in zip(WORDMARK_TEXT, widths, strict=False):
        draw.text((x, baseline), char, font=font, fill=255, anchor="lm")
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
        mask.filter(ImageFilter.GaussianBlur(height * 0.035)), dtype=np.float32
    ) * 0.55
    shadow = Image.new("RGBA", (width, height), (2, 5, 11, 255))
    shadow.putalpha(Image.fromarray((shadow_mask).astype(np.uint8), "L"))
    out.alpha_composite(shadow, (0, int(height * 0.06)))
    # złota poświata
    glow_mask = np.asarray(mask.filter(ImageFilter.GaussianBlur(height * 0.07)), dtype=np.float32) * 0.45
    glow = Image.new("RGBA", (width, height), (255, 197, 74, 255))
    glow.putalpha(Image.fromarray(glow_mask.astype(np.uint8), "L"))
    out.alpha_composite(glow)
    # samo złoto
    out.paste(body, (0, 0), mask)
    # refleks na górnej krawędzi liter
    band = np.exp(-(((np.arange(height, dtype=np.float32) / height) - 0.18) ** 2) / (2 * 0.09**2))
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
    if what in ("all", "bg"):
        write_backgrounds(only or None)
    if what in ("all", "planets"):
        write_planets(only or None)
    if what in ("all", "art"):
        write_art(only or None)
    if what in ("all", "logo"):
        write_logo()
    if what in ("all", "wordmark"):
        write_wordmark()
