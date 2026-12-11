"""Planety z prawdziwych map (8K) + shadery — moduł wypiekający assety.

Źródła map: Solar System Scope (CC BY 4.0, opracowane na danych NASA).
Mapy leżą poza buildem gry (domyślnie `_mockups/source/`, można wskazać
katalog przez `AURUMFALL_MAPS`); do gry trafiają tylko gotowe PNG.

    python tools/make_assets.py space
"""

from __future__ import annotations

import math
import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageChops

ROOT = Path(__file__).resolve().parents[2]
SRC = Path(os.environ.get("AURUMFALL_MAPS", ROOT / "_mockups" / "source"))
CACHE = Path(os.environ.get("AURUMFALL_MAP_CACHE", ROOT / "_mockups" / "cache"))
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
    wrap: float = 0.0,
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
    lam = (n * lightv).sum(-1)
    # światło owijające: bez niego terminator tnie się piksel po pikselu i na
    # krawędzi cienia zostają czarne, postrzępione kolce
    if wrap > 0.0:
        lam = np.clip((lam + wrap) / (1.0 + wrap), 0.0, 1.0)
    else:
        lam = np.clip(lam, 0.0, 1.0)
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


def _relief(lum: np.ndarray, *, fine: float, broad: float, gain: float) -> np.ndarray:
    """Mapa normalnych z luminancji: różnica dwóch rozmyć to wysokość.

    Gradient liczony po surowej mapie dawał gęsty „piasek” i czarne kolce na
    terminatorze, więc relief powstaje z wygładzonej różnicy i jest jeszcze
    raz rozmyty — dopiero wtedy kratery i kaniony czytają się jako forma.
    """
    blurred_fine = np.asarray(
        Image.fromarray((lum * 255).astype(np.uint8), "L")
        .filter(ImageFilter.GaussianBlur(fine)), dtype=np.float32) / 255.0
    blurred_broad = np.asarray(
        Image.fromarray((blurred_fine * 255).astype(np.uint8), "L")
        .filter(ImageFilter.GaussianBlur(broad)), dtype=np.float32) / 255.0
    height = np.clip(0.5 + (blurred_fine - blurred_broad) * 1.8, 0.0, 1.0)
    nx = np.clip(np.gradient(height, axis=1) * gain, -1.0, 1.0)
    ny = np.clip(np.gradient(height, axis=0) * gain, -1.0, 1.0)
    nx = np.asarray(Image.fromarray(((nx * 0.5 + 0.5) * 255).astype(np.uint8), "L")
                    .filter(ImageFilter.GaussianBlur(2.0)), dtype=np.float32) / 255.0
    ny = np.asarray(Image.fromarray(((ny * 0.5 + 0.5) * 255).astype(np.uint8), "L")
                    .filter(ImageFilter.GaussianBlur(2.0)), dtype=np.float32) / 255.0
    return np.stack([nx, ny, np.full_like(nx, 1.0)], axis=-1)


def moon(size: int = 1000, spin: float = 0.0) -> Image.Image:
    albedo = load_map("moon.jpg")
    # Regolit jest ciemniejszy niż „biały” skan mapy: bez tego Księżyc wygląda
    # jak gipsowa kula, a nie jak ciało o albedo 0,12
    lum = albedo.mean(-1, keepdims=True)
    albedo = np.clip(lum * 0.80 + (albedo - lum) * 0.55 + 0.02, 0.0, 1.0)
    normal = _relief(albedo.mean(-1), fine=5, broad=22, gain=3.2)
    return render_planet(
        albedo, size, normal=normal, bump=1.05,
        light=(-0.58, -0.36, 0.56), ambient=0.014, terminator=0.11,
        rim=0.10, rim_colour=(0.85, 0.88, 1.0), rim_power=4.0,
        atmo=0.025, atmo_colour=(0.7, 0.74, 0.9), atmo_spread=0.03,
        spin=spin, ss=2, wrap=0.055,
    )


def mars(size: int = 1000, spin: float = 0.0) -> Image.Image:
    albedo = load_map("mars.jpg")
    # Mapa Marsa ma „mydlany” zakres: bez podniesienia kontrastu ciemne bazalty
    # (Syrtis Major, Acidalia) zlewają się z tłem i planeta jest jednolitą plamą
    albedo = np.clip((albedo - 0.46) * 1.22 + 0.44, 0.0, 1.0)
    grey = albedo.mean(-1, keepdims=True)
    # nasycenie tylko lekko podniesione: pełna saturacja dawała „lawę”,
    # a prawdziwy Mars jest matową, przygaszoną rdzą
    albedo = np.clip(grey + (albedo - grey) * 1.06, 0.0, 1.0)
    albedo = np.clip(albedo * 0.93 + grey * 0.05, 0.0, 1.0)
    normal = _relief(albedo.mean(-1), fine=4, broad=26, gain=3.4)
    planet = render_planet(
        albedo, size, normal=normal, bump=1.15,
        light=(-0.60, -0.32, 0.58), ambient=0.020, terminator=0.10,
        rim=0.20, rim_colour=(1.0, 0.66, 0.42), rim_power=3.2,
        atmo=0.48, atmo_colour=(0.92, 0.52, 0.30), atmo_spread=0.05,
        spin=spin, ss=2, wrap=0.06,
    )
    # przyciemnienie brzegu: bez niego tarcza jest płaskim plackiem
    return _limb_darken(planet, size * 0.40, power=0.85, depth=0.24)


# ------------------------------------------------------------------ saturn ---

def _ring_profile(profile: np.ndarray, u: np.ndarray) -> np.ndarray:
    """Próbkowanie profilu promieniowego (0 = wewnętrzny brzeg, 1 = zewnętrzny)."""
    idx = np.clip(u, 0.0, 1.0) * (len(profile) - 1)
    lo = np.floor(idx).astype(np.int32)
    hi = np.minimum(lo + 1, len(profile) - 1)
    frac = idx - lo
    return profile[lo] * (1.0 - frac) + profile[hi] * frac


def saturn_rings(outer: float, inner: float, planet_radius: float, tilt: float,
                 roll: float):
    """Pierścienie: płaski profil -> cień planety -> spłaszczenie -> obrót.

    Zwraca obraz RGBA oraz dwie maski w tej samej geometrii: część zasłoniętą
    przez kulę (dalej od widza) i część przed kulą. Maski obracają się razem
    z obręczą, więc granica biegnie wzdłuż wielkiej osi elipsy, a nie poziomo.
    """
    side = int(math.ceil(outer * 2)) + 8
    strip = np.asarray(Image.open(SRC / "saturn_ring.png").convert("RGBA"),
                       dtype=np.float32) / 255.0
    prof_a = strip[..., 3].mean(axis=0)
    prof_rgb = strip[..., :3].mean(axis=0)
    lum = prof_rgb @ np.array([0.30, 0.59, 0.11], np.float32)
    grey = float(lum.mean())
    # prawdziwe pierścienie są szaro-beżowe; pełne nasycenie mapy dawało piasek
    prof_rgb = (grey + (prof_rgb - grey) * 0.55) * np.array([1.04, 0.98, 0.90], np.float32)

    yy, xx = np.mgrid[0:side, 0:side].astype(np.float32)
    centre = side / 2.0
    dx = (xx - centre) / outer
    dy = (yy - centre) / outer
    rr = np.hypot(dx, dy)
    u = (rr * outer - inner) / max(1e-3, outer - inner)
    alpha = np.clip((_ring_profile(prof_a, u) - 0.015) * 2.4, 0.0, 1.0)
    tint = np.stack([_ring_profile(prof_rgb[:, ch], u) for ch in range(3)], axis=-1)
    inside = (rr <= 1.0) & (u > 0.0)
    alpha = np.where(inside, alpha, 0.0)
    # oba brzegi wygasają łagodnie, żeby nie było widocznego „kołnierza”
    alpha *= np.clip((1.0 - rr) / 0.012, 0.0, 1.0)
    alpha *= np.clip(u / 0.012, 0.0, 1.0)

    # światło z lewej-góry; strona odwrócona od słońca ciemniejsza.
    # Wcześniejsza wersja była zbyt ciemna: przednia część obręczy kładła się
    # na tarczy jak szara zasłona.
    shade = 0.62 + 0.72 * np.clip(-dx * 0.85 + 0.5, 0.0, 1.0)
    # gęste partie (pierścień B) świecą mocniej niż rzadkie (C i A)
    shade *= 0.68 + 0.62 * alpha

    # cień planety: pas w stronę odwrotną do słońca, tylko na dalszej połowie
    ratio = max(0.05, planet_radius / outer)
    across = np.clip((ratio * 0.99 - np.abs(dy)) / 0.04, 0.0, 1.0)
    along = np.clip((dx - ratio * 0.5) / 0.10, 0.0, 1.0)
    far = np.clip(-dy / 0.08, 0.0, 1.0)
    shadow = Image.fromarray(
        np.clip(across * along * far * 255.0, 0, 255).astype(np.uint8), "L"
    ).filter(ImageFilter.GaussianBlur(max(1.0, side * 0.007)))
    shade *= 1.0 - 0.30 * (np.asarray(shadow, dtype=np.float32) / 255.0)

    rgb = np.clip(tint * shade[..., None] * 255.0 * 0.86, 0, 255)
    flat = np.dstack([rgb, np.clip(alpha * 255.0, 0, 255)]).astype(np.uint8)
    image = Image.fromarray(flat, "RGBA")

    half = Image.new("L", (side, side), 0)
    ImageDraw.Draw(half).rectangle([0, 0, side, side // 2], fill=255)

    squash = max(0.06, math.sin(math.radians(abs(tilt))))
    target = (side, max(6, int(round(side * squash))))
    image = image.resize(target, Image.LANCZOS).rotate(
        roll, resample=Image.BICUBIC, expand=True)
    half = half.resize(target, Image.NEAREST).rotate(
        roll, resample=Image.NEAREST, expand=True)
    return image, half, ImageChops.invert(half)


def _limb_darken(image: Image.Image, disc: float, power: float = 0.75,
                 depth: float = 0.45) -> Image.Image:
    """Przyciemnienie brzegu kuli: bez tego planeta wygląda jak płaski placek."""
    arr = np.asarray(image, dtype=np.float32) / 255.0
    alpha = arr[..., 3]
    side = arr.shape[0]
    yy, xx = np.mgrid[0:side, 0:side].astype(np.float32)
    r = np.hypot(xx + 0.5 - side / 2.0, yy + 0.5 - side / 2.0) / disc
    z = np.sqrt(np.clip(1.0 - r * r, 0.0, 1.0))
    factor = 1.0 - depth + depth * z ** power
    arr[..., :3] *= factor[..., None] * (alpha > 0.02)[..., None] +         (alpha <= 0.02)[..., None]
    return Image.fromarray(np.clip(arr * 255.0, 0, 255).astype(np.uint8), "RGBA")


SATURN_PHOTO = SRC / "saturn_photo.jpg"


def saturn_photo(size: int, path: Path | None = None) -> Image.Image | None:
    """Saturn z mozaiki Cassini (NASA/JPL/SSI, domena publiczna).

    Zdjęcie ma czarne tło: alfa powstaje z jasności, a potem kadr jest
    przycinany do samej planety z pierścieniami. Render proceduralny zostaje
    jako zapas, gdy pliku nie ma.
    """
    path = path or SATURN_PHOTO
    if not path.is_file():
        return None
    image = Image.open(path).convert("RGB")
    width = 3000
    image = image.resize((width, max(1, round(image.height * width / image.width))),
                         Image.LANCZOS)
    alpha = image.convert("L").point(lambda v: 255 if v > 6 else 0)
    alpha = alpha.filter(ImageFilter.GaussianBlur(1.0))
    alpha = alpha.point(lambda v: 0 if v < 24 else 255)
    # zdjęcie ma czarny cień planety i pierścieni: delikatne podniesienie
    # czerni sprawia, że nie wygląda to jak dziura wycięta z planety
    boosted = np.asarray(image, dtype=np.float32) / 255.0
    boosted = np.clip(boosted * 1.05 + 0.055, 0.0, 1.0)
    boosted = np.clip((boosted - 0.5) * 1.05 + 0.5, 0.0, 1.0)
    image = Image.fromarray((boosted * 255.0).astype(np.uint8), "RGB")
    rgba = image.convert("RGBA")
    rgba.putalpha(alpha)
    box = alpha.getbbox()
    if box is None:
        return None
    margin = 6
    rgba = rgba.crop((max(0, box[0] - margin), max(0, box[1] - margin),
                      min(rgba.width, box[2] + margin),
                      min(rgba.height, box[3] + margin)))

    # kwadratowy kadr: obiekt zajmuje 92% boku, wyśrodkowany
    inner = int(size * 0.92)
    ratio = min(inner / rgba.width, inner / rgba.height)
    scaled = rgba.resize((max(1, int(rgba.width * ratio)),
                          max(1, int(rgba.height * ratio))), Image.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.alpha_composite(scaled, ((size - scaled.width) // 2,
                                    (size - scaled.height) // 2))
    return canvas


def saturn(size: int = 1000) -> Image.Image:
    """Saturn: kula z pasami, otwarte pierścienie, cień planety na obręczy.

    Kolejność składania jest jak w naturze: dalsza połowa obręczy, kula,
    bliższa połowa obręczy. Dzięki temu pierścienie wchodzą przed planetę
    wzdłuż wielkiej osi elipsy, a nie „przecinają” jej poziomo.
    """
    # Zdjęcie „Cassini” z źródła okazało się obrobionym zlepkiem: miało czarny
    # klin na tarczy i zdublowany łuk. Planeta idzie więc z prawdziwej mapy
    # (Solar System Scope), z pasmami i pierścieniami liczonymi z profilu.
    planet_d = int(size * 0.56)
    albedo = load_map("saturn.jpg", 2048, 1024)
    # mocniejsze pasy i mniej kremowy odcień: zdjęcia Cassini są bardziej
    # szaro-bursztynowe niż żółte
    albedo = np.clip((albedo - 0.5) * 1.22 + 0.46, 0, 1) ** 0.92
    # krem Saturna jest bledszy niż mapa: pełna saturacja dawała złoty plastik
    grey_sat = albedo.mean(-1, keepdims=True)
    albedo = np.clip(grey_sat + (albedo - grey_sat) * 0.88, 0, 1)
    albedo = np.clip(albedo * np.array([0.96, 0.92, 0.84], np.float32), 0, 1)
    # pasy zenitalne: wzmocnienie prawdziwych pasm z mapy (średnia po długości)
    lat_profile = albedo.mean(axis=(1, 2))
    lat_profile = lat_profile - lat_profile.mean()
    lat_profile /= max(1e-4, np.abs(lat_profile).max())
    albedo = np.clip(albedo * (1.0 + 0.22 * lat_profile[:, None, None]), 0, 1)

    planet = render_planet(
        albedo, planet_d, bump=0.0,
        light=(-0.62, -0.26, 0.62), ambient=0.03, terminator=0.30,
        rim=0.12, rim_colour=(1.0, 0.94, 0.82), rim_power=2.6,
        atmo=0.10, atmo_colour=(1.0, 0.90, 0.70), atmo_spread=0.038,
        ss=3,
    )
    planet = _limb_darken(planet, planet_d * 0.40, power=0.80, depth=0.42)

    tilt, roll = -24.0, -6.0
    ring_layer, ring_upper, ring_lower = saturn_rings(
        outer=planet_d * 1.14, inner=planet_d * 0.565,
        planet_radius=planet_d * 0.5, tilt=tilt, roll=roll,
    )

    # Warstwa pierścieni po obrocie `expand=True` nie jest wyśrodkowana w swoim
    # płótnie: bez przycięcia do bbox i ponownego wyśrodkowania wewnętrzna
    # krawędź obręczy przecinała tarczę planety ukośną, jasną smugą.
    box = ring_layer.getchannel("A").getbbox()
    if box is not None:
        ring_layer = ring_layer.crop(box)
        ring_upper = ring_upper.crop(box)
        ring_lower = ring_lower.crop(box)
    big = max(ring_layer.width, int(planet_d * 1.4))
    big += big % 2
    canvas = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    offset = ((big - ring_layer.width) // 2, (big - ring_layer.height) // 2)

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
