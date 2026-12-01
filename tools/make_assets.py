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
    for x, y, b in zip(xs.tolist(), ys.tolist(), bright.tolist()):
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
        ring_alpha = _rings(W, H, rcx * W, rcy * H, rr * W)
        ring_color = np.array(
            palette.get("ring_color", [236, 226, 204]), dtype=np.float32
        ) / 255.0
        far = ring_alpha * (yy < rcy * H)
        image += ring_color[None, None, :] * (far * 0.55)[..., None]

    if palette.get("planet"):
        cx, cy, r, light, emissive = palette["planet"]
        color, mask = _planet(W, H, cx * W, cy * H, r * W, (light, emissive), rng)
        image = image * (1 - mask[..., None]) + color

    if ring_alpha is not None and palette.get("rings"):
        rcx, rcy, _rr = palette["rings"]
        near = ring_alpha * (yy >= rcy * H)
        image += ring_color[None, None, :] * (near * 0.68)[..., None]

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
        "planet": (0.22, 0.60, 0.24, rgb(235, 220, 180), rgb(120, 140, 190)),
        "rings": (0.22, 0.60, 0.24),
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


ART_W, ART_H = 430, 120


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
    for char, advance in zip(WORDMARK_TEXT, widths):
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
    if what in ("all", "art"):
        write_art(only or None)
    if what in ("all", "logo"):
        write_logo()
    if what in ("all", "wordmark"):
        write_wordmark()
