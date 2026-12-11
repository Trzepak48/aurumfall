"""Renderer v3 — planety z prawdziwych map planetarnych (8K) + shadery.

Źródła map: Solar System Scope (CC BY 4.0, opracowane na danych NASA).
Pliki trzymamy w `_mockups/source/` i nigdy nie trafiają do buildu gry —
z tego modułu powstają gotowe, wypieczone klatki PNG.

    python -u _mockups/_v3_art.py probe
    python -u _mockups/_v3_art.py sheet
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageChops

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "_mockups" / "source"
SHOTS = ROOT / "_mockups" / "shots"
CACHE = ROOT / "_mockups" / "cache"
FONTS = ROOT / "assets" / "fonts"

_CACHE: dict[tuple[str, int], np.ndarray] = {}


def load_map(name: str, w: int = 4096, h: int = 2048, grey: bool = False) -> np.ndarray:
    """Mapy equirectangular 2:1, przeskalowane raz i trzymane w pamięci."""
    key = (name, w)
    if key in _CACHE:
        return _CACHE[key]
    image = Image.open(SRC / name)
    image = image.convert("L" if grey else "RGB")
    if image.size != (w, h):
        image = image.resize((w, h), Image.LANCZOS)
    data = np.asarray(image, dtype=np.float32) / 255.0
    _CACHE[key] = data
    return data


def smooth(a: np.ndarray, start: float, end: float) -> np.ndarray:
    t = np.clip((a - start) / max(1e-6, end - start), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def sample(tex: np.ndarray, u: np.ndarray, v: np.ndarray) -> np.ndarray:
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
    c00, c01 = tex[y0, x0], tex[y0, x1]
    c10, c11 = tex[y1, x0], tex[y1, x1]
    top = c00 * (1 - tx) + c01 * tx
    bottom = c10 * (1 - tx) + c11 * tx
    return top * (1 - ty) + bottom * ty


def render_planet(
    albedo: np.ndarray,
    size: int,
    *,
    normal: np.ndarray | None = None,
    bump: float = 1.0,
    light: tuple[float, float, float] = (-0.58, -0.30, 0.76),
    ambient: float = 0.015,
    terminator: float = 0.10,
    spec: float = 0.0,
    spec_mask: np.ndarray | None = None,
    clouds: np.ndarray | None = None,
    cloud_spin: float = 0.0,
    cloud_gain: float = 1.0,
    cloud_shadow: float = 0.0,
    night: np.ndarray | None = None,
    rim: float = 0.0,
    rim_colour: tuple[float, float, float] = (0.33, 0.58, 1.0),
    rim_power: float = 3.0,
    atmo: float = 0.0,
    atmo_colour: tuple[float, float, float] = (0.30, 0.52, 1.0),
    atmo_spread: float = 0.05,
    ss: int = 2,
    spin: float = 0.0,
    tilt_light: bool = False,
) -> Image.Image:
    """Rzut sferyczny z normal mappingiem, chmurami, nocnymi światłami i atmosferą."""
    total = max(64, size * ss)
    canvas_px = total
    # kula zajmuje 80% kadru: poświata atmosfery ma miejsce, żeby wygasnąć
    # PRZED krawędzią obrazka (wcześniej cięła się w widoczny kwadrat)
    half = total * 0.5 * 0.80
    yy, xx = np.mgrid[0:canvas_px, 0:canvas_px].astype(np.float32)
    x = (xx + 0.5 - canvas_px / 2.0) / half
    y = (yy + 0.5 - canvas_px / 2.0) / half
    r2 = x * x + y * y
    inside = r2 <= 1.0
    z = np.sqrt(np.clip(1.0 - r2, 0.0, 1.0))
    lon = np.arctan2(x, z)
    lat = np.arcsin(np.clip(y, -1.0, 1.0))
    u = 0.5 + lon / (2.0 * np.pi) + spin
    v = 0.5 - lat / np.pi
    coslat = np.maximum(0.12, np.cos(lat))

    colour = sample(albedo, u, v)
    n = np.stack([x, y, z], axis=-1)
    east = np.stack([-np.sin(lon), np.zeros_like(lon), np.cos(lon)], axis=-1)
    north = np.stack([-np.sin(lat) * np.cos(lon), np.cos(lat),
                      -np.sin(lat) * np.sin(lon)], axis=-1)

    if normal is not None:
        nx = sample(normal[..., 0], u, v) * 2.0 - 1.0
        ny = sample(normal[..., 1], u, v) * 2.0 - 1.0
        n = n + (east * (nx / coslat)[..., None] + north * ny[..., None]) * bump
        n /= np.maximum(1e-6, np.linalg.norm(n, axis=-1, keepdims=True))

    lightv = np.array(light, dtype=np.float32)
    if tilt_light:
        ang = math.radians(18)
        lightv = np.array([lightv[0] * math.cos(ang) - lightv[1] * math.sin(ang),
                           lightv[0] * math.sin(ang) + lightv[1] * math.cos(ang),
                           lightv[2]], dtype=np.float32)
    lightv /= np.linalg.norm(lightv)
    lam = np.clip((n * lightv).sum(-1), 0.0, 1.0)
    lit = smooth(lam, 0.0, terminator)
    shade = ambient + lit
    rgb = colour * shade[..., None]

    if clouds is not None:
        cu = np.mod(u + cloud_spin, 1.0)
        alpha = np.asarray(sample(clouds, cu, v))
        if alpha.ndim == 3:
            alpha = alpha.max(-1)
        alpha = np.clip(alpha * cloud_gain, 0.0, 1.0)
        if cloud_shadow:
            shadow_src = np.roll(alpha, 3, axis=1)
            rgb *= (1.0 - shadow_src[..., None] * cloud_shadow * lit[..., None])
        cloud_rgb = 0.95 * (ambient + lit)[..., None] * np.array([1.0, 0.99, 0.97])
        rgb = rgb * (1 - alpha[..., None]) + cloud_rgb * alpha[..., None]

    if spec and spec_mask is not None:
        view = np.array([0.0, 0.0, 1.0], dtype=np.float32)
        half = lightv + view
        half /= np.linalg.norm(half)
        gloss = np.clip((n * half).sum(-1), 0.0, 1.0) ** 240
        mask = np.asarray(sample(spec_mask, u, v))
        if mask.ndim == 3:
            mask = mask[..., 0]
        rgb += (gloss * mask * spec * lit)[..., None]

    if night is not None:
        lights = np.asarray(sample(night, u, v))
        if lights.ndim == 3:
            lights = lights.max(-1)
        rgb += (lights * (1.0 - lit) * 0.9)[..., None] * np.array([1.0, 0.86, 0.58])

    if rim:
        edge = np.clip(1.0 - z, 0.0, 1.0) ** rim_power
        rgb += (edge * rim)[..., None] * np.array(rim_colour, dtype=np.float32)

    rgb = np.clip(rgb, 0.0, 1.0)
    out = np.zeros((canvas_px, canvas_px, 4), dtype=np.float32)
    out[..., :3] = rgb
    out[..., 3] = inside.astype(np.float32)

    if atmo:
        col = np.array(atmo_colour, dtype=np.float32)
        dist = np.sqrt(r2)
        halo = np.exp(-np.abs(dist - 1.0) / max(1e-4, atmo_spread)) * (dist > 1.0)
        inner = np.exp(-np.abs(dist - 0.975) / (atmo_spread * 0.5)) * (dist <= 1.0)
        ring = halo * 0.9 + inner * 0.35
        # okno radialne: poświata musi zniknąć PRZED krawędzią obrazka,
        # inaczej kończy się ostrą linią i wokół planety widać kwadrat
        ring = ring * (1.0 - smooth(dist, 1.02, 1.26))
        out[..., :3] = np.clip(out[..., :3] + (ring * atmo)[..., None] * col, 0.0, 1.0)
        out[..., 3] = np.clip(out[..., 3] + ring * atmo * 0.8, 0.0, 1.0)

    return Image.fromarray((out * 255).astype(np.uint8), "RGBA").resize(
        (size, size), Image.LANCZOS)


# ------------------------------------------------------------------ ziemia ---

def earth(size: int = 1000, spin: float = 0.30, clouds_at: float = 0.006) -> Image.Image:
    day = load_map("earth_day.jpg")
    clouds = load_map("earth_clouds.jpg", grey=True)
    night = load_map("earth_night.jpg", grey=True)
    normal = load_map("earth_normal.tif")

    water = np.clip((day[..., 2] - day[..., 0] * 1.05) * 3.0, 0.0, 1.0)
    water = np.asarray(Image.fromarray((water * 255).astype(np.uint8), "L")
                       .filter(ImageFilter.GaussianBlur(3)), dtype=np.float32) / 255.0
    return render_planet(
        day, size, normal=normal, bump=1.55,
        light=(-0.66, -0.30, 0.60), ambient=0.010, terminator=0.08,
        spec=0.55, spec_mask=water,
        clouds=clouds, cloud_spin=clouds_at, cloud_gain=1.20, cloud_shadow=0.28,
        night=night,
        rim=0.50, rim_colour=(0.42, 0.66, 1.0), rim_power=2.4,
        atmo=0.95, atmo_colour=(0.33, 0.56, 1.0), atmo_spread=0.042,
        spin=spin, ss=2,
    )


def moon(size: int = 1000, spin: float = 0.0) -> Image.Image:
    albedo = load_map("moon.jpg")
    lum = albedo.mean(-1)
    # relief liczony z wygładzonej luminancji: gradient po surowym 8K dawał
    # gęsty biały „piasek” zamiast kraterów
    smooth_lum = np.asarray(Image.fromarray((lum * 255).astype(np.uint8), "L")
                            .filter(ImageFilter.GaussianBlur(6)), dtype=np.float32) / 255.0
    height = np.clip(0.5 + (smooth_lum - np.asarray(
        Image.fromarray((smooth_lum * 255).astype(np.uint8), "L")
        .filter(ImageFilter.GaussianBlur(26)), dtype=np.float32) / 255.0) * 1.6, 0, 1)
    nx = np.clip(np.gradient(height, axis=1) * 7.0, -1, 1)
    ny = np.clip(np.gradient(height, axis=0) * 7.0, -1, 1)
    nx = np.asarray(Image.fromarray(((nx * 0.5 + 0.5) * 255).astype(np.uint8), "L")
                    .filter(ImageFilter.GaussianBlur(1.2)), dtype=np.float32) / 255.0
    ny = np.asarray(Image.fromarray(((ny * 0.5 + 0.5) * 255).astype(np.uint8), "L")
                    .filter(ImageFilter.GaussianBlur(1.2)), dtype=np.float32) / 255.0
    normal = np.stack([nx, ny, np.full_like(nx, 1.0)], axis=-1)
    return render_planet(
        albedo, size, normal=normal, bump=1.9,
        light=(-0.58, -0.36, 0.56), ambient=0.006, terminator=0.06,
        rim=0.12, rim_colour=(0.85, 0.88, 1.0), rim_power=4.0,
        atmo=0.03, atmo_colour=(0.7, 0.74, 0.9), atmo_spread=0.03,
        spin=spin, ss=2,
    )


def mars(size: int = 1000, spin: float = 0.0) -> Image.Image:
    albedo = load_map("mars.jpg")
    lum = albedo.mean(-1)
    smooth_lum = np.asarray(Image.fromarray((lum * 255).astype(np.uint8), "L")
                            .filter(ImageFilter.GaussianBlur(5)), dtype=np.float32) / 255.0
    height = np.clip(0.5 + (smooth_lum - np.asarray(
        Image.fromarray((smooth_lum * 255).astype(np.uint8), "L")
        .filter(ImageFilter.GaussianBlur(22)), dtype=np.float32) / 255.0) * 1.8, 0, 1)
    nx = np.clip(np.gradient(height, axis=1) * 6.5, -1, 1)
    ny = np.clip(np.gradient(height, axis=0) * 6.5, -1, 1)
    nx = np.asarray(Image.fromarray(((nx * 0.5 + 0.5) * 255).astype(np.uint8), "L")
                    .filter(ImageFilter.GaussianBlur(1.4)), dtype=np.float32) / 255.0
    ny = np.asarray(Image.fromarray(((ny * 0.5 + 0.5) * 255).astype(np.uint8), "L")
                    .filter(ImageFilter.GaussianBlur(1.4)), dtype=np.float32) / 255.0
    normal = np.stack([nx, ny, np.full_like(nx, 1.0)], axis=-1)
    return render_planet(
        albedo, size, normal=normal, bump=2.0,
        light=(-0.60, -0.32, 0.58), ambient=0.010, terminator=0.07,
        rim=0.28, rim_colour=(1.0, 0.66, 0.42), rim_power=3.0,
        atmo=0.55, atmo_colour=(0.92, 0.52, 0.30), atmo_spread=0.05,
        spin=spin, ss=2,
    )


# ------------------------------------------------------------------ saturn ---

def saturn(size: int = 1000) -> Image.Image:
    planet_size = int(size * 0.44)
    albedo = load_map("saturn.jpg", 2048, 1024)
    lum = albedo.mean(-1)
    bands = 0.5 + (lum - 0.5) * 1.25
    planet = render_planet(
        albedo, planet_size, bump=0.0,
        light=(-0.68, -0.28, 0.55), ambient=0.03, terminator=0.14,
        rim=0.28, rim_colour=(1.0, 0.94, 0.80), rim_power=2.6,
        atmo=0.20, atmo_colour=(1.0, 0.92, 0.74), atmo_spread=0.035,
        ss=2,
    )

    ring_strip = np.asarray(Image.open(SRC / "saturn_ring.png").convert("RGBA"),
                            dtype=np.float32) / 255.0
    strip_alpha = ring_strip[..., 3].mean(axis=0)
    strip_tint = ring_strip[..., :3].mean(axis=0)
    if strip_tint.max() < 0.05:
        strip_tint = np.ones_like(strip_tint) * 0.85
    strip_alpha = np.clip(strip_alpha * 1.15, 0, 1)

    tilt = -13.0
    band_w = int(planet_size * 2.0 * 2.4)
    band_h = max(8, int(band_w * math.sin(math.radians(abs(tilt)))))
    nx = ((np.arange(band_w) + 0.5) / band_w * 2 - 1).astype(np.float32)
    ny = ((np.arange(band_h) + 0.5) / band_h * 2 - 1).astype(np.float32)
    NX, NY = np.meshgrid(nx, ny)
    RR = np.sqrt(NX ** 2 + NY ** 2)
    index = np.clip(RR, 0, 1) * (len(strip_alpha) - 1)
    lo = np.floor(index).astype(np.int32)
    hi = np.minimum(lo + 1, len(strip_alpha) - 1)
    frac = index - lo
    alpha = strip_alpha[lo] * (1 - frac) + strip_alpha[hi] * frac
    tint = strip_tint[lo] * (1 - frac)[..., None] + strip_tint[hi] * frac[..., None]
    # rozjaśnienie: pierścienie mocniej świecą po stronie słońca
    shade = 0.75 + 0.55 * np.clip(-NX * 0.8 + 0.4, 0, 1)
    arr = np.zeros((band_h, band_w, 4), dtype=np.uint8)
    arr[..., :3] = np.clip(tint * shade[..., None] * 255 * 1.15, 0, 255).astype(np.uint8)
    arr[..., 3] = np.clip(alpha * 250, 0, 255).astype(np.uint8)
    layer = Image.fromarray(arr, "RGBA").rotate(tilt, resample=Image.BICUBIC, expand=True)

    big = size * 2
    canvas = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    cx = cy = big / 2
    mask_front = Image.new("L", layer.size, 0)
    ImageDraw.Draw(mask_front).polygon(
        [(0, layer.height * 0.52), (layer.width, layer.height * 0.48),
         (layer.width, layer.height), (0, layer.height)], fill=255)
    back = layer.copy()
    back.putalpha(ImageChops.multiply(layer.getchannel("A"), ImageChops.invert(mask_front)))
    front = layer.copy()
    front.putalpha(ImageChops.multiply(layer.getchannel("A"), mask_front))

    canvas.alpha_composite(back, (int(cx - layer.width / 2), int(cy - layer.height / 2)))
    planet_layer = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    planet_layer.alpha_composite(planet, (int(cx - planet_size / 2), int(cy - planet_size / 2)))

    # cień pierścieni na planecie: przyciemniony pas w płaszczyźnie obręczy
    # cień pierścieni: miękki pas złożony z wielu cienkich linii w płaszczyźnie
    # obręczy — jeden wypełniony czworokąt dawał twardą poziomą krawędź
    shadow = Image.new("RGBA", (planet_size, planet_size), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    centre_y = planet_size * 0.52
    slope = math.tan(math.radians(tilt))
    for step in range(-40, 41):
        offset = step * planet_size * 0.0026
        alpha = int(95 * math.exp(-(step / 26.0) ** 2))
        if alpha <= 2:
            continue
        y = centre_y + offset
        sd.line([(-10, y - planet_size * slope * 0.5),
                 (planet_size + 10, y + planet_size * slope * 0.5)],
                fill=(0, 0, 0, alpha), width=max(1, int(planet_size * 0.006)))
    shadow = shadow.filter(ImageFilter.GaussianBlur(planet_size * 0.045))
    shadow.putalpha(ImageChops.multiply(shadow.getchannel("A"), planet.getchannel("A")))
    shaded = planet.copy()
    shaded.alpha_composite(shadow)
    planet_layer = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    planet_layer.alpha_composite(shaded, (int(cx - planet_size / 2), int(cy - planet_size / 2)))

    canvas = Image.alpha_composite(canvas, planet_layer)
    canvas.alpha_composite(front, (int(cx - layer.width / 2), int(cy - layer.height / 2)))
    return canvas.resize((size, size), Image.LANCZOS)


if __name__ == "__main__":
    import sys

    SHOTS.mkdir(parents=True, exist_ok=True)
    cmd = sys.argv[1] if len(sys.argv) > 1 else "probe"
    if cmd in ("probe", "all"):
        for name, fn in (("earth", earth), ("moon", moon), ("mars", mars), ("saturn", saturn)):
            art = fn(1000)
            scene = Image.new("RGB", (1060, 1060), (6, 7, 10))
            scene.paste(art, (30, 30), art)
            scene.save(SHOTS / f"v3_{name}.png")
            print("->", name, art.size)
