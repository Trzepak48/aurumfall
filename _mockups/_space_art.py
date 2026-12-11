"""Proceduralny renderer kosmosu — prototyp nowego systemu planet.

Wszystko liczone jest w PIL (te same narzędzia, które gra już używa), więc to,
co widać na mockupach, da się wygenerować i animować w Tkinterze bez nowych
bibliotek. Renderery zwracają obrazy RGBA (obiekt) i RGB (tło).

    python -u _mockups/_space_art.py        # podgląd pojedynczych renderów

Moduł używany też przez `_planet_mock.py`, który składa arkusze mockupów.
"""

from __future__ import annotations

import math
import random
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "_mockups" / "shots"
FONTS = ROOT / "assets" / "fonts"


# --------------------------------------------------------------- szum ---

def _noise(size: tuple[int, int], rng: random.Random) -> Image.Image:
    width, height = size
    data = bytes(rng.randrange(256) for _ in range(width * height))
    return Image.frombytes("L", size, data)


def fbm(
    size: tuple[int, int],
    seed: int,
    octaves: int = 5,
    base: int = 6,
    persistence: float = 0.55,
    blur: float = 0.0,
    contrast: float = 1.0,
) -> Image.Image:
    """Deterministyczny szum fraktalny (L) — podstawa tekstur i mgławic."""
    rng = random.Random(seed)
    acc: Image.Image | None = None
    norm = 0.0
    amp = 1.0
    # od najgrubszej warstwy do szczegółu: `base` to rozmiar kratki w pikselach,
    # więc duży `base` = duże kształty. Odwrotna kolejność dawała samo ziarno.
    steps = [max(1, base * (2 ** (octaves - 1 - index))) for index in range(octaves)]
    for step in steps:
        small = (max(2, size[0] // step), max(2, size[1] // step))
        layer = _noise(small, rng).resize(size, Image.BICUBIC)
        if acc is None:
            acc = layer
            norm = amp
        else:
            # średnia ważona zamiast sumy: `ImageChops.add` nasycało się na 255
            # i cała tekstura miała zakres ~25–100 zamiast pełnych 0–255
            acc = Image.blend(acc, layer, amp / (norm + amp))
            norm += amp
        amp *= persistence
    if acc is None:  # pragma: no cover - octaves >= 1 zawsze
        acc = Image.new("L", size, 128)
    if contrast != 1.0:
        acc = acc.point(
            lambda value: int(min(255, max(0, 128 + (value - 128) * contrast)))
        )
    if blur:
        acc = acc.filter(ImageFilter.GaussianBlur(blur))
    return acc


def _luts(stops: list[tuple[float, tuple[int, int, int]]]) -> list[list[int]]:
    stops = sorted(stops)
    out = [[0] * 256 for _ in range(3)]
    for index in range(256):
        t = index / 255
        prev, nxt = stops[0], stops[-1]
        for k in range(len(stops) - 1):
            if stops[k][0] <= t <= stops[k + 1][0]:
                prev, nxt = stops[k], stops[k + 1]
                break
        span = max(1e-6, nxt[0] - prev[0])
        frac = (t - prev[0]) / span
        for channel in range(3):
            out[channel][index] = int(
                prev[1][channel] + (nxt[1][channel] - prev[1][channel]) * frac
            )
    return out


def colorize(lum: Image.Image, stops: list[tuple[float, tuple[int, int, int]]]) -> Image.Image:
    """Mapuje luminancję na paletę (dowolna liczba przystanków)."""
    luts = _luts(stops)
    return Image.merge(
        "RGB", [lum.point(luts[0]), lum.point(luts[1]), lum.point(luts[2])]
    )


# ------------------------------------------------------- rzutowanie kuli ---

def mesh_quad(
    box: tuple[int, int, int, int], quad: tuple[float, ...]
) -> tuple[tuple[int, int, int, int], tuple[int, ...]]:
    return box, tuple(int(round(value)) for value in quad)


def sphere(tex: Image.Image, size: int, grid: int = 44) -> Image.Image:
    """Rzutuje teksturę 2:1 na kulę (odwrotna projekcja sferyczna)."""
    tw, th = tex.size
    data = []
    for row in range(grid):
        for col in range(grid):
            x0, y0 = size * col / grid, size * row / grid
            x1, y1 = size * (col + 1) / grid, size * (row + 1) / grid
            quad: list[float] = []
            for x, y in ((x0, y0), (x0, y1), (x1, y1), (x1, y0)):
                nx, ny = x / size * 2 - 1, y / size * 2 - 1
                rr = nx * nx + ny * ny
                if rr >= 0.9985:
                    u, v = 0.5, 0.5
                else:
                    nz = math.sqrt(max(0.0, 1 - rr))
                    u = 0.5 + math.atan2(nx, nz) / (2 * math.pi)
                    v = 0.5 - math.asin(max(-1.0, min(1.0, ny))) / math.pi
                quad.extend((u * (tw - 1), v * (th - 1)))
            box = (int(x0), int(y0), max(int(x1), int(x0) + 1), max(int(y1), int(y0) + 1))
            data.append(mesh_quad(box, tuple(quad)))
    return tex.transform((size, size), Image.MESH, data, Image.BICUBIC)


# ------------------------------------------------------------ światło ---

def disc(size: int, scale: float = 1.0) -> Image.Image:
    mask = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(mask)
    radius = size * scale / 2
    centre = size / 2
    draw.ellipse(
        [centre - radius, centre - radius, centre + radius, centre + radius], fill=255
    )
    return mask


def light_map(
    size: int,
    lx: float = -0.45,
    ly: float = -0.52,
    ambient: float = 0.10,
    power: float = 1.15,
    wrap: float = 0.16,
) -> Image.Image:
    """Lambert z miękkim terminatorem; liczone w 1/4 rozdzielczości i skalowane."""
    low = max(48, size // 4)
    lz = math.sqrt(max(0.0, 1 - lx * lx - ly * ly))
    mask = Image.new("L", (low, low), 0)
    pixels = mask.load()
    centre = low / 2
    for y in range(low):
        ny = (y - centre) / centre
        for x in range(low):
            nx = (x - centre) / centre
            rr = nx * nx + ny * ny
            if rr >= 1.0:
                pixels[x, y] = 0
                continue
            nz = math.sqrt(max(0.0, 1 - rr))
            dot = nx * lx + ny * ly + nz * lz
            lit = max(0.0, (dot + wrap) / (1 + wrap))
            pixels[x, y] = int(255 * min(1.0, ambient + (1 - ambient) * lit ** power))
    return mask.resize((size, size), Image.BICUBIC)


def shade(image: Image.Image, light: Image.Image, strength: float = 1.0) -> Image.Image:
    multiplied = ImageChops.multiply(image, Image.merge("RGB", [light] * 3))
    if strength >= 1.0:
        return multiplied
    return Image.blend(image, multiplied, strength)


def rim_light(
    size: int,
    colour: tuple[int, int, int],
    width: float = 0.055,
    strength: float = 1.0,
    blur: float = 0.006,
) -> Image.Image:
    outer = disc(size, 1.0)
    inner = disc(size, max(0.2, 1.0 - width))
    ring = ImageChops.subtract(outer, inner).filter(
        ImageFilter.GaussianBlur(max(1.0, size * blur))
    )
    if strength != 1.0:
        ring = ring.point(lambda value: int(value * strength))
    layer = Image.new("RGBA", (size, size), colour + (0,))
    layer.putalpha(ring)
    return layer


def atmosphere(
    size: int,
    colour: tuple[int, int, int],
    spread: float = 0.16,
    strength: float = 0.55,
    inner: float = 0.99,
) -> Image.Image:
    halo = disc(size, 1.0 + spread * 2).filter(
        ImageFilter.GaussianBlur(size * spread * 0.45)
    )
    halo = ImageChops.subtract(halo, disc(size, inner).filter(ImageFilter.GaussianBlur(1.5)))
    # rozmycie poświaty sięgało rogów płótna i zostawiało widoczny kwadrat
    fade = Image.radial_gradient("L").resize((size, size), Image.BICUBIC).point(
        lambda value: max(0, min(255, int(255 - (value - 96) * 3.2)))
    )
    halo = ImageChops.multiply(halo, fade)
    halo = halo.point(lambda value: int(value * strength))
    layer = Image.new("RGBA", (size, size), colour + (0,))
    layer.putalpha(halo)
    return layer


def soften_edge(image: Image.Image, feather: float = 1.4) -> Image.Image:
    alpha = image.getchannel("A").filter(ImageFilter.GaussianBlur(feather))
    out = image.copy()
    out.putalpha(alpha)
    return out


def compose_planet(
    tex: Image.Image,
    size: int,
    colour: tuple[int, int, int],
    light: tuple[float, float] = (-0.45, -0.52),
    ambient: float = 0.10,
    power: float = 1.15,
    rim: float = 0.9,
    atmo: float = 0.55,
    spread: float = 0.14,
    highlight: float = 0.0,
    grid: int = 44,
    limb: float = 0.55,
    rim_width: float = 0.022,
) -> Image.Image:
    """Kula + światło + ciemniejszy brzeg + wąska krawędź + atmosfera (RGBA)."""
    base = sphere(tex, size, grid=grid)
    mask = disc(size, 1.0).filter(ImageFilter.GaussianBlur(1.0))
    lit = light_map(size, *light, ambient=ambient, power=power)
    body = shade(base, lit)
    if highlight > 0:
        spec = light_map(size, *light, ambient=0.0, power=9.0, wrap=0.0)
        spec = spec.point(lambda value: int(value * highlight))
        body = ImageChops.add(body, Image.merge("RGB", [spec] * 3))
    if limb > 0:
        # realna kula ciemnieje przy krawędzi — bez tego wygląda jak naklejka
        edge = ImageChops.subtract(disc(size, 1.0), disc(size, 0.80)).filter(
            ImageFilter.GaussianBlur(size * 0.05)
        )
        factor = edge.point(lambda value: int(255 - value * limb))
        body = ImageChops.multiply(body, Image.merge("RGB", [factor] * 3))
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(body, (0, 0), mask)
    if rim > 0:
        out = Image.alpha_composite(
            out, rim_light(size, colour, width=rim_width, strength=rim, blur=0.004)
        )
    if atmo > 0:
        out = Image.alpha_composite(atmosphere(size, colour, spread, atmo), out)
    return soften_edge(out, 1.0)


# --------------------------------------------------------------- gwiazdy ---

def starfield(
    size: tuple[int, int],
    seed: int,
    count: int = 260,
    tint: tuple[int, int, int] = (206, 220, 255),
    spread: float = 1.0,
) -> Image.Image:
    image = Image.new("RGB", size, (0, 0, 0))
    draw = ImageDraw.Draw(image)
    rng = random.Random(seed)
    for _ in range(count):
        x = rng.uniform(0, size[0])
        y = rng.uniform(0, size[1])
        bright = rng.uniform(0.18, 1.0) ** 1.4
        radius = rng.choice([0, 0, 0, 1, 1, 2]) * spread
        colour = tuple(int(channel * bright) for channel in tint)
        if radius < 1:
            draw.point((x, y), fill=colour)
        else:
            draw.ellipse([x - radius, y - radius, x + radius, y + radius], fill=colour)
    glow = image.filter(ImageFilter.GaussianBlur(1.3))
    return ImageChops.add(image, glow.point(lambda value: int(value * 0.65)))


def nebula_layer(
    size: tuple[int, int],
    seed: int,
    colours: list[tuple[int, int, int]],
    scale: int = 5,
    octaves: int = 5,
    density: float = 1.0,
    blur: float = 0.0,
) -> Image.Image:
    """Kolorowa mgławica jako warstwa RGBA (albo RGB, gdy density=1)."""
    lum = fbm(size, seed, octaves=octaves, base=scale, persistence=0.58, blur=blur)
    ramp = [(0.0, colours[0]), (0.45, colours[1]), (0.72, colours[2]), (1.0, colours[3])]
    rgb = colorize(lum, ramp)
    if density >= 1.0:
        return rgb
    mask = lum.point(lambda value: int(min(255, max(0.0, (value - 96) * 2.6) * density)))
    layer = rgb.convert("RGBA")
    layer.putalpha(mask)
    return layer


def add_glow(
    image: Image.Image, centre: tuple[float, float], radius: float,
    colour: tuple[int, int, int], strength: float = 0.8,
) -> Image.Image:
    """Miękka poświata na obrazie RGB/RGBA."""
    layer = Image.new("RGB", image.size, (0, 0, 0))
    draw = ImageDraw.Draw(layer)
    x, y = centre
    draw.ellipse([x - radius, y - radius, x + radius, y + radius], fill=colour)
    layer = layer.filter(ImageFilter.GaussianBlur(radius * 0.55))
    layer = layer.point(lambda value: int(value * strength))
    base = image.convert("RGB")
    return ImageChops.add(base, layer)


def vignette(image: Image.Image, strength: float = 0.55) -> Image.Image:
    """Delikatne ściemnienie brzegów — spina całą scenę w jeden kadr."""
    width, height = image.size
    mask = Image.new("L", (width, height), 0)
    ImageDraw.Draw(mask).ellipse(
        [-width * 0.18, -height * 0.22, width * 1.18, height * 1.22], fill=255
    )
    mask = mask.filter(ImageFilter.GaussianBlur(min(width, height) * 0.12))
    factor = mask.point(lambda value: 255 - int((255 - value) * strength))
    factor_rgb = Image.merge("RGB", [factor] * 3)
    return ImageChops.multiply(image.convert("RGB"), factor_rgb)


# ---------------------------------------------------- tekstury planet ---

def band_texture(
    size: tuple[int, int],
    stops: list[tuple[float, tuple[int, int, int]]],
    bands: int = 16,
    seed: int = 1,
    warp: float = 0.025,
    detail: float = 0.5,
) -> Image.Image:
    """Pasy atmosferyczne: pionowy gradient + zaburzenie (mesh) + drobny szum."""
    width, height = size
    column = Image.new("L", (1, height))
    pixels = column.load()
    rng = random.Random(seed)
    offsets = [rng.uniform(-0.5, 0.5) for _ in range(bands + 2)]
    for y in range(height):
        v = y / max(1, height - 1)
        value = 0.5
        for index in range(bands):
            value += 0.5 / bands * math.sin(
                v * math.pi * bands * 1.1 + offsets[index] * 2.4
            )
        pixels[0, y] = int(max(0, min(255, value * 255)))
    stripes = colorize(column.resize((width, height), Image.BILINEAR), stops)

    if warp > 0:
        noise = fbm(size, seed + 7, octaves=4, base=8, persistence=0.5, blur=1.5)
        grid = 26
        data = []
        for row in range(grid):
            for col in range(grid):
                x0, y0 = width * col / grid, height * row / grid
                x1, y1 = width * (col + 1) / grid, height * (row + 1) / grid
                quad = []
                for x, y in ((x0, y0), (x0, y1), (x1, y1), (x1, y0)):
                    shift = (noise.getpixel((min(width - 1, int(x)), min(height - 1, int(y)))) - 128) / 128
                    quad.extend((x, max(0.0, min(height - 1.0, y + shift * height * warp))))
                box = (int(x0), int(y0), max(int(x1), int(x0) + 1), max(int(y1), int(y0) + 1))
                data.append(mesh_quad(box, tuple(quad)))
        stripes = stripes.transform(size, Image.MESH, data, Image.BICUBIC)

    if detail > 0:
        grain = fbm(size, seed + 3, octaves=4, base=5, persistence=0.55)
        grain = grain.point(lambda value: int((value - 128) * detail))
        stripes = ImageChops.add(
            stripes, Image.merge("RGB", [grain, grain, grain]), scale=1.0, offset=0
        )
    return stripes


def add_craters(
    texture: Image.Image,
    count: int,
    seed: int,
    rmin: float,
    rmax: float,
    strength: float = 1.0,
) -> Image.Image:
    """Kratery na teksturze 2:1: ciemne wnętrze, jasny rant od światła.

    Rysowane są jako wypełnione elipsy z delikatnym rantem, nie jako same
    okręgi — inaczej powierzchnia wygląda jak łańcuch obrączek.
    """
    width, height = texture.size
    rng = random.Random(seed)
    overlay = Image.new("RGBA", texture.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    placed: list[tuple[float, float, float]] = []
    for _ in range(count):
        radius = rng.uniform(rmin, rmax)
        x = rng.uniform(radius, width - radius)
        y = rng.uniform(radius, height - radius)
        if any((x - px) ** 2 + (y - py) ** 2 < (radius + pr) ** 2 * 0.55
               for px, py, pr in placed[-24:]):
            continue
        placed.append((x, y, radius))
        draw.ellipse(
            [x - radius, y - radius, x + radius, y + radius],
            fill=(0, 0, 0, int(34 * strength)),
        )
        draw.ellipse(
            [x - radius * 0.66, y - radius * 0.66, x + radius * 0.66, y + radius * 0.66],
            fill=(0, 0, 0, int(40 * strength)),
        )
        draw.arc(
            [x - radius, y - radius, x + radius, y + radius],
            176,
            356,
            fill=(255, 255, 255, int(150 * strength)),
            width=max(1, int(radius * 0.10)),
        )
        draw.arc(
            [x - radius * 0.92, y - radius * 0.92, x + radius * 0.92, y + radius * 0.92],
            6,
            174,
            fill=(0, 0, 0, int(90 * strength)),
            width=max(1, int(radius * 0.10)),
        )
    overlay = overlay.filter(ImageFilter.GaussianBlur(max(0.5, rmax * 0.022)))
    base = texture.convert("RGBA")
    return Image.alpha_composite(base, overlay).convert("RGB")


def polar_caps(
    texture: Image.Image, colour: tuple[int, int, int], size: float = 0.14
) -> Image.Image:
    width, height = texture.size
    mask = Image.new("L", (width, height), 0)
    pixels = mask.load()
    for y in range(height):
        v = y / max(1, height - 1)
        edge = size * (1 + 0.25 * math.sin(v * 33))
        value = 0
        if v < edge:
            value = int(255 * min(1.0, (edge - v) / max(1e-6, edge) * 2.4))
        elif v > 1 - edge:
            value = int(255 * min(1.0, (v - (1 - edge)) / max(1e-6, edge) * 2.4))
        for x in range(width):
            pixels[x, y] = value
    mask = mask.filter(ImageFilter.GaussianBlur(height * 0.012))
    frozen = Image.new("RGB", texture.size, colour)
    return Image.composite(frozen, texture, mask)


# ----------------------------------------------------- tekstury światów ---

def tex_earth(size: int = 1400) -> Image.Image:
    dims = (size, size // 2)
    # kontynenty muszą być duże: niska podstawa (base=3) daje kształty o skali
    # setek pikseli, dopiero drobny szum dokłada szczegół wnętrza lądu
    cont = fbm(dims, 21, octaves=6, base=96, persistence=0.62, blur=1.6)
    relief = fbm(dims, 11, octaves=5, base=20, persistence=0.6, blur=1.2)
    land_mask = cont.point(
        lambda v: 255 if v > 154 else (185 if v > 146 else 0)
    ).filter(ImageFilter.GaussianBlur(1.4))
    ocean = colorize(
        relief,
        [(0.0, (2, 9, 32)), (0.30, (5, 26, 74)), (0.48, (8, 52, 112)),
         (0.64, (14, 84, 146)), (0.82, (26, 118, 168)), (1.0, (60, 164, 196))],
    )
    land_tones = fbm(dims, 30, octaves=5, base=40, persistence=0.62, blur=2.0)
    land = colorize(
        land_tones,
        [(0.0, (34, 66, 38)), (0.26, (62, 98, 46)), (0.44, (104, 126, 60)),
         (0.58, (152, 136, 78)), (0.72, (182, 154, 100)), (0.86, (128, 110, 76)),
         (1.0, (212, 202, 178))],
    )
    land = Image.blend(land, colorize(relief, [(0.0, (26, 52, 30)),
                                               (0.5, (96, 118, 58)),
                                               (1.0, (206, 196, 168))]), 0.30)
    tex = Image.composite(land, ocean, land_mask)
    # miękka granica lądu: rozmyta maska zamiast ostrej krawędzi
    soft = land_mask.filter(ImageFilter.GaussianBlur(3.0))
    tex = Image.composite(tex, ocean, ImageChops.invert(soft))
    # jasna, wąska linia wybrzeża
    coast = ImageChops.subtract(
        land_mask.filter(ImageFilter.GaussianBlur(4.5)),
        land_mask.filter(ImageFilter.GaussianBlur(2.2)),
    ).point(lambda v: int(v * 1.2))
    tex = Image.composite(Image.new("RGB", dims, (108, 158, 176)), tex, coast)
    tex = polar_caps(tex, (236, 244, 255), 0.09)
    clouds = fbm(dims, 41, octaves=6, base=64, persistence=0.60, blur=1.6)
    cloud_mask = clouds.point(lambda v: 0 if v < 134 else int(min(255, (v - 134) * 4.4)))
    cloud_mask = cloud_mask.filter(ImageFilter.GaussianBlur(2.0))
    white = Image.new("RGB", dims, (240, 246, 254))
    tex = Image.composite(white, tex, cloud_mask)
    # drugi, cieńszy pokład chmur — struktura zamiast płaskiej bieli
    wisps = fbm(dims, 42, octaves=4, base=28, persistence=0.5, blur=2.0)
    wisp_mask = wisps.point(lambda v: 0 if v < 146 else int(min(120, (v - 146) * 2.4)))
    return Image.composite(Image.new("RGB", dims, (222, 232, 244)), tex, wisp_mask)


def tex_moon(size: int = 1400) -> Image.Image:
    dims = (size, size // 2)
    relief = fbm(dims, 51, octaves=5, base=28, persistence=0.55, blur=1.2)
    maria = fbm(dims, 52, octaves=4, base=110, persistence=0.5, blur=5)
    maria_mask = maria.point(lambda v: 0 if v < 128 else int(min(120, (v - 128) * 1.8)))
    tex = colorize(
        relief,
        [(0.0, (38, 38, 42)), (0.28, (82, 82, 88)), (0.52, (136, 135, 138)),
         (0.76, (188, 186, 188)), (0.92, (222, 220, 218)), (1.0, (244, 242, 238))],
    )
    dark = Image.new("RGB", dims, (46, 46, 54))
    tex = Image.composite(dark, tex, maria_mask)
    tex = add_craters(tex, 330, 53, 2.0, 9.0, 1.0)
    tex = add_craters(tex, 48, 54, 10.0, 26.0, 0.85)
    tex = add_craters(tex, 8, 55, 30.0, 52.0, 0.55)
    return tex


def tex_mars(size: int = 1400) -> Image.Image:
    dims = (size, size // 2)
    relief = fbm(dims, 61, octaves=5, base=22, persistence=0.55, blur=1.0)
    dust = fbm(dims, 62, octaves=4, base=90, persistence=0.5, blur=5)
    tex = colorize(
        relief,
        [(0.0, (64, 26, 14)), (0.24, (116, 48, 24)), (0.46, (162, 74, 34)),
         (0.64, (196, 106, 52)), (0.80, (220, 138, 78)), (0.92, (238, 170, 112)),
         (1.0, (248, 204, 154))],
    )
    tex = Image.blend(
        tex, colorize(dust, [(0.0, (92, 40, 22)), (0.5, (168, 82, 44)),
                             (1.0, (226, 146, 88))]), 0.38
    )
    tex = add_craters(tex, 150, 63, 2.5, 11.0, 0.55)
    # kaniony: kilka ciemnych, rozmytych smug
    overlay = Image.new("RGBA", dims, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    rng = random.Random(64)
    for _ in range(9):
        x = rng.uniform(0, size)
        y = rng.uniform(size * 0.12, size * 0.38)
        points = [(x, y)]
        for step in range(7):
            x += rng.uniform(18, 60)
            y += rng.uniform(-12, 12)
            points.append((x, y))
        draw.line(points, fill=(58, 24, 12, 150), width=int(rng.uniform(3, 7)), joint="curve")
    overlay = overlay.filter(ImageFilter.GaussianBlur(2.2))
    tex = Image.alpha_composite(tex.convert("RGBA"), overlay).convert("RGB")
    tex = polar_caps(tex, (238, 230, 226), 0.035)
    return tex


def tex_saturn(size: int = 1400) -> Image.Image:
    dims = (size, size // 2)
    return band_texture(
        dims,
        [(0.0, (132, 100, 62)), (0.18, (204, 172, 120)), (0.34, (238, 214, 172)),
         (0.48, (214, 178, 126)), (0.62, (248, 232, 200)), (0.78, (220, 188, 138)),
         (0.92, (246, 226, 190)), (1.0, (186, 154, 108))],
        bands=9,
        seed=71,
        warp=0.055,
        detail=0.14,
    )


def tex_dream(size: int = 1400) -> Image.Image:
    dims = (size, size // 2)
    # sen: miękkie, falujące pasma chmur zamiast ziarna
    tex = band_texture(
        dims,
        [(0.0, (46, 34, 92)), (0.22, (104, 74, 152)), (0.42, (168, 124, 186)),
         (0.58, (214, 162, 200)), (0.74, (242, 196, 218)), (0.88, (250, 224, 238)),
         (1.0, (254, 242, 250))],
        bands=7, seed=81, warp=0.045, detail=0.10,
    )
    relief = fbm(dims, 84, octaves=4, base=90, persistence=0.5, blur=6)
    # świetliste filamenty: cienkie, rozmyte smugi światła na powierzchni
    filaments = Image.new("RGBA", dims, (0, 0, 0, 0))
    draw = ImageDraw.Draw(filaments)
    rng = random.Random(83)
    for _ in range(26):
        x = rng.uniform(0, size)
        y = rng.uniform(0, dims[1])
        points = [(x, y)]
        for _step in range(5):
            x += rng.uniform(-70, 70)
            y += rng.uniform(-26, 26)
            points.append((x, y))
        draw.line(points, fill=(255, 236, 252, rng.randint(40, 110)),
                  width=rng.randint(1, 4), joint="curve")
    filaments = filaments.filter(ImageFilter.GaussianBlur(1.6))
    tex = Image.alpha_composite(tex.convert("RGBA"), filaments).convert("RGB")
    veils = fbm(dims, 82, octaves=5, base=6, persistence=0.55, blur=2.0)
    veil_mask = veils.point(lambda v: 0 if v < 132 else int(min(170, (v - 132) * 1.9)))
    return Image.composite(Image.new("RGB", dims, (246, 228, 248)), tex, veil_mask)


def tex_aurum(size: int = 1400) -> Image.Image:
    dims = (size, size // 2)
    relief = fbm(dims, 91, octaves=5, base=42, persistence=0.5, blur=2.0)
    tex = colorize(
        relief,
        [(0.0, (34, 20, 4)), (0.20, (86, 50, 8)), (0.40, (146, 92, 16)),
         (0.58, (198, 138, 32)), (0.74, (232, 176, 62)), (0.88, (248, 210, 112)),
         (1.0, (255, 240, 186))],
    )
    # pęknięcia skorupy: jasna, rozgałęziona sieć żył
    cracks = Image.new("RGBA", dims, (0, 0, 0, 0))
    draw = ImageDraw.Draw(cracks)
    rng = random.Random(93)
    for _ in range(84):
        x = rng.uniform(0, size)
        y = rng.uniform(0, dims[1])
        points = [(x, y)]
        for _step in range(rng.randint(3, 7)):
            x += rng.uniform(-90, 90)
            y += rng.uniform(-22, 22)
            points.append((x, y))
        draw.line(points, fill=(255, 244, 186, rng.randint(90, 180)),
                  width=rng.choice((1, 1, 2)), joint="curve")
    cracks = cracks.filter(ImageFilter.GaussianBlur(1.1))
    tex = Image.alpha_composite(tex.convert("RGBA"), cracks).convert("RGB")
    # ciepła poświata żył: bez niej złoto robi się zielonkawe
    warm = ImageChops.multiply(tex, Image.new("RGB", dims, (255, 236, 200)))
    glow = ImageChops.add(warm, warm.filter(ImageFilter.GaussianBlur(4)))
    return Image.blend(tex, glow, 0.40)


def tex_void(size: int = 1400) -> Image.Image:
    dims = (size, size // 2)
    relief = fbm(dims, 101, octaves=4, base=60, persistence=0.5, blur=3.0)
    return colorize(
        relief,
        [(0.0, (4, 7, 8)), (0.40, (10, 20, 18)), (0.70, (20, 40, 33)),
         (0.90, (34, 62, 50)), (1.0, (58, 92, 74))],
    )
