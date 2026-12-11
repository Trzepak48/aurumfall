"""Światy fantastyczne v4 — przebudowa Pustki, Osobliwości, Snu, Aurumfallu i Kwazara.

Każdy obiekt ma inną „fizykę obrazu”:
  * Pustka      — czarna sylwetka z soczewkowaniem gwiazd tła i sierpem światła,
  * Osobliwość  — pełny lensing (Einstein ring, frame dragging), dysk Dopplera,
  * Sen         — warstwowe zorze, zasłony i świecące wyspy nad pastelową kulą,
  * Aurumfall   — metaliczne złoto: dwa światła, fresnel, odbicie horyzontu,
  * Kwazar      — dysk akrecyjny, stożkowe dżety z węzłami, galaktyka gospodarz.
"""

from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from _v2_art import fbm


# --------------------------------------------------------------- pomocnicze ---

def _stars(n: int, seed: int, count: int = 5000, sharp: float = 0.55) -> np.ndarray:
    """Pole gwiazd: miękkie halo + ostra iskra, bez pikselowego szumu."""
    rng = np.random.default_rng(seed)
    field = np.zeros((n, n), dtype=np.float32)
    xs = rng.integers(0, n, count)
    ys = rng.integers(0, n, count)
    values = rng.random(count) ** 2.6
    field[ys, xs] = values
    img = Image.fromarray((np.clip(field, 0, 1) * 255).astype(np.uint8), "L")
    halo = np.asarray(img.filter(ImageFilter.GaussianBlur(max(0.8, n * 0.0016))),
                      dtype=np.float32) / 255.0
    core = np.asarray(img.filter(ImageFilter.GaussianBlur(0.6)), dtype=np.float32) / 255.0
    return np.clip(halo * 1.15 + core * sharp, 0, 1.4)


def _grid(n: int):
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    c = n / 2.0
    return (xx - c) / c, (yy - c) / c, c


def _gather(field: np.ndarray, sx: np.ndarray, sy: np.ndarray) -> np.ndarray:
    n = field.shape[0]
    ix = np.clip(np.round(sx), 0, n - 1).astype(np.int32)
    iy = np.clip(np.round(sy), 0, n - 1).astype(np.int32)
    return field[iy, ix]


def _tonemap(rgb: np.ndarray, exposure: float = 1.0, knee: float = 0.55) -> np.ndarray:
    rgb = rgb * exposure
    return rgb / (1.0 + np.maximum(0.0, rgb - knee) * 1.6)


def _finish(rgb: np.ndarray, size: int, alpha_gain: float = 3.0,
            bloom: float = 0.020, bloom_gain: float = 1.1) -> Image.Image:
    rgb = np.clip(rgb, 0, None)
    lum = np.clip(rgb.max(-1) - 0.42, 0, None) ** 1.8
    img = Image.fromarray((np.clip(lum, 0, 1) * 255).astype(np.uint8), "L")
    halo = np.asarray(img.filter(ImageFilter.GaussianBlur(max(2, int(img.width * bloom)))),
                      dtype=np.float32) / 255.0
    rgb = rgb + halo[..., None] * np.array([1.0, 0.86, 0.72], np.float32) * bloom_gain
    rgb = np.clip(rgb, 0, 1.0)
    out = np.zeros((rgb.shape[0], rgb.shape[1], 4), np.float32)
    out[..., :3] = rgb
    out[..., 3] = np.clip(rgb.max(-1) * alpha_gain, 0, 1)
    return Image.fromarray((out * 255).astype(np.uint8), "RGBA").resize(
        (size, size), Image.LANCZOS)


# ------------------------------------------------------------------- PUSTKA ---

def void(size: int = 900, seed: int = 17) -> Image.Image:
    """Czarna sylwetka, która pożera światło: soczewkowanie tła + sierp poświaty."""
    n = size * 2
    x, y, c = _grid(n)
    r = np.sqrt(x * x + y * y) + 1e-6
    theta = np.arctan2(y, x)

    sky = _stars(n, seed, count=2600, sharp=0.75)
    sky = sky + 0.18 * (np.asarray(
        Image.fromarray((np.clip(fbm(n, n, seed + 3, octaves=5, base=9), 0, 1) * 255)
                        .astype(np.uint8), "L")
        .filter(ImageFilter.GaussianBlur(n * 0.004)), np.float32) / 255.0) * 0.35

    # soczewkowanie: gwiazdy ugięte wokół sylwetki
    rs = 0.34
    bend = 1.0 + 0.55 * np.exp(-((r - rs) / 0.30) ** 2) + 0.30 / np.maximum(r, 0.12)
    sx = c + np.cos(theta) * (r / bend) * c
    sy = c + np.sin(theta) * (r / bend) * c
    lensed = _gather(sky, sx, sy)

    rgb = lensed[..., None] * np.array([0.62, 0.86, 0.80], np.float32) * 0.85

    # czarna tarcza z bardzo miękkim brzegiem
    body = 1.0 - np.clip((r - rs) / 0.020, 0, 1)
    rgb *= (1.0 - body[..., None] * 0.995)

    # sierp światła tylko od strony „słońca” — obiekt czytelny, ale prawie bez światła
    light_angle = math.radians(205)
    facing = np.clip(np.cos(theta - light_angle), 0, 1) ** 1.6
    crescent = np.exp(-((r - rs * 1.005) / 0.012) ** 2) * facing
    rgb += (crescent * 1.25)[..., None] * np.array([0.30, 0.86, 0.70], np.float32)

    # rzadki pył i dwie słabe smugi materii wpadającej do środka
    rng = np.random.default_rng(seed + 5)
    dust = Image.new("RGB", (n, n), (0, 0, 0))
    dd = ImageDraw.Draw(dust)
    for _ in range(220):
        angle = rng.uniform(0, 2 * math.pi)
        dist = rng.uniform(rs * 1.1, 1.35) * c
        px = c + math.cos(angle) * dist
        py = c + math.sin(angle) * dist
        rr = rng.uniform(0.7, 2.1)
        shade = int(rng.uniform(40, 120))
        dd.ellipse([px - rr, py - rr, px + rr, py + rr], fill=(shade // 3, shade, shade - 20))
    dust = np.asarray(dust.filter(ImageFilter.GaussianBlur(1.0)), np.float32) / 255.0
    rgb += dust * 0.55

    for centre, spread, strength in ((0.5, 0.26, 0.16), (3.6, 0.20, 0.12)):
        delta = np.abs(np.mod(theta - centre + math.pi, 2 * math.pi) - math.pi)
        wisp = np.exp(-(delta / spread) ** 2) * np.exp(-((r - 0.55) / 0.28) ** 2)
        rgb += (wisp * strength)[..., None] * np.array([0.20, 0.62, 0.54], np.float32)

    return _finish(_tonemap(rgb, 1.15), size, alpha_gain=3.4, bloom_gain=0.9)


# --------------------------------------------------------------- OSOBLIWOŚĆ ---

def singularity(size: int = 900, seed: int = 23) -> Image.Image:
    """Czarna dziura: lensing z rotacją (frame dragging), dysk i pierścień fotonowy."""
    n = size * 2
    x, y, c = _grid(n)
    r = np.sqrt(x * x + y * y) + 1e-6
    theta = np.arctan2(y, x)

    sky = _stars(n, seed, count=9000, sharp=0.9)
    rs = 0.26

    # ugięcie promienia + skręt (efekt Lensego-Thirringa): im bliżej, tym większy obrót
    warp_r = r - (rs ** 2) / np.maximum(r, rs * 0.55) * 1.35
    swirl = 0.85 * (rs / np.maximum(r, rs)) ** 1.6
    sx = c + np.cos(theta + swirl) * np.maximum(warp_r, 0.02) * c
    sy = c + np.sin(theta + swirl) * np.maximum(warp_r, 0.02) * c
    lensed = _gather(sky, sx, sy)

    # pierścień Einsteina: gwiazdy rozmazane styczne do horyzontu
    crescent = np.exp(-((r - rs * 1.32) / 0.030) ** 2)
    rgb = lensed[..., None] * np.array([1.0, 0.95, 0.84], np.float32) * 2.2
    rgb += (crescent * 0.55)[..., None] * np.array([0.95, 0.86, 0.72], np.float32)

    # dysk akrecyjny: cienki annulus, gorący przy horyzoncie, z dopplerowskim
    # rozjaśnieniem po jednej stronie (bez niebieskiego „placka” na całą połówkę)
    tilt = math.radians(-15)
    xr = x * math.cos(tilt) - y * math.sin(tilt)
    yr = x * math.sin(tilt) + y * math.cos(tilt)
    rr = np.sqrt(xr * xr + yr * yr) + 1e-6
    inner, outer = rs * 1.18, rs * 3.4
    radial = np.clip((rr - inner) / (outer - inner), 0, 1)
    # cienki, płaski dysk: jasność ~ 1/r, grubość rośnie powoli z promieniem
    annulus = (1.0 - radial) ** 2.2 * np.clip((rr - inner) / (rs * 0.16), 0, 1)
    annulus *= np.exp(-((np.abs(yr) / (0.075 + 0.135 * radial)) ** 2))
    doppler = 0.88 + 0.42 * np.clip(-xr / (rr + 1e-6) * 1.4, -1, 1)
    heat = np.clip(1.0 - radial * 1.3, 0, 1)
    colour = (np.array([1.0, 0.86, 0.66], np.float32) * heat[..., None] +
              np.array([1.0, 0.52, 0.16], np.float32) * (1 - heat[..., None]))
    rgb += (annulus * 2.6 * doppler)[..., None] * colour

    # drugi obraz dysku: krótkie, wygięte łuki przylegające do pierścienia
    # fotonowego (proste linie przez cały kadr czytały się jak rysy na szkle)
    for sign in (-1, 1):
        arc_r = rs * 1.22
        band = np.exp(-((r - arc_r) / 0.030) ** 2)
        vertical = np.clip(sign * (y) / (r + 1e-6), 0, 1) ** 1.1
        spread = np.exp(-((np.abs(x) / (rs * 2.1)) ** 3))
        rgb += (band * vertical * spread * 2.3)[..., None] * np.array([1.0, 0.70, 0.30], np.float32)

    # pierścień fotonowy i cień
    photon = np.exp(-((r - rs * 1.045) / 0.006) ** 2) * 2.4
    rgb += photon[..., None] * np.array([1.0, 0.92, 0.78], np.float32)
    rgb *= (1.0 - (1.0 - np.clip((r - rs * 0.995) / 0.008, 0, 1))[..., None])

    return _finish(_tonemap(rgb, 1.0), size, alpha_gain=3.2, bloom_gain=1.1)


# --------------------------------------------------------------------- SEN ---

def dream(size: int = 900, seed: int = 29) -> Image.Image:
    """Sen: pastelowa kula w zorzach, z warstwowymi zasłonami i świetlnymi wyspami."""
    from _v3_art import render_planet

    w, h = 2048, 1024
    base = fbm(h, w, seed, octaves=6, base=6)
    swirl = fbm(h, w, seed + 1, octaves=7, base=22)
    ribbons = fbm(h, w, seed + 2, octaves=7, base=5, ridged=True)
    filaments = fbm(h, w, seed + 4, octaves=7, base=30, ridged=True)
    lat = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    banding = 0.5 + 0.5 * np.sin(lat * math.pi * 9.0 + base * 3.4 + swirl * 2.0)

    deep = np.array([0.10, 0.07, 0.20], np.float32)
    violet = np.array([0.34, 0.17, 0.46], np.float32)
    rose = np.array([0.62, 0.28, 0.48], np.float32)
    mint = np.array([0.55, 0.98, 0.88], np.float32)

    albedo = deep + (violet - deep) * banding[..., None]
    albedo = albedo * (1 - 0.35 * swirl[..., None]) + rose * (0.35 * swirl[..., None])
    glow = np.clip((ribbons - 0.55) * 2.6, 0, 1) * (0.35 + 0.65 * banding)
    albedo = albedo * (1 - glow[..., None] * 0.80) + mint * (glow[..., None] * 0.80)
    # cienkie, ostre włókna światła — bez nich powierzchnia była tylko mgłą
    veins = np.clip((filaments - 0.80) * 5.0, 0, 1)
    albedo = albedo * (1 - veins[..., None] * 0.75) + \
        np.array([0.80, 1.0, 0.96], np.float32) * (veins[..., None] * 0.75)
    albedo = np.clip(albedo * (0.78 + 0.42 * base[..., None]), 0, 1)

    sphere = render_planet(
        albedo, size, bump=0.0,
        light=(-0.44, -0.40, 0.62), ambient=0.06, terminator=0.34,
        rim=0.45, rim_colour=(0.82, 0.60, 1.0), rim_power=2.8,
        atmo=0.85, atmo_colour=(0.66, 0.46, 1.0), atmo_spread=0.10,
        spec=0.12, spec_mask=np.clip(glow, 0, 1),
    )

    # warstwy zórz i zasłon nad kulą — rysowane w przestrzeni ekranu, więc dają głębię
    n = size
    veil = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    vd = ImageDraw.Draw(veil)
    rng = np.random.default_rng(seed + 7)
    for layer, (width, alpha) in enumerate(((9, 34), (5, 44), (3, 52))):
        points = []
        for step in range(30):
            t = step / 29
            px = n * (0.01 + 0.98 * t)
            py = n * (0.30 + 0.20 * layer / 3) + math.sin(t * 4.6 + layer * 1.9) * n * 0.06
            points.append((px, py))
        vd.line(points, fill=(198, 246, 255, alpha), width=width, joint="curve")
        vd.line(points, fill=(255, 200, 248, alpha // 2), width=max(1, width // 3), joint="curve")
    veil = veil.filter(ImageFilter.GaussianBlur(n * 0.018))

    # poświata na krawędzi kuli: zorza oplata horyzont, zamiast wisieć w powietrzu
    limb = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    ld = ImageDraw.Draw(limb)
    for offset, colour, alpha in ((0, (170, 255, 236), 80), (int(n * 0.006), (255, 190, 245), 48)):
        rr = n * 0.5 + offset
        ld.arc([n / 2 - rr, n / 2 - rr, n / 2 + rr, n / 2 + rr], 186, 356,
               fill=colour + (alpha,), width=max(2, int(n * 0.012)))
    limb = limb.filter(ImageFilter.GaussianBlur(n * 0.012))

    # drobne świetlne wyspy: tylko miękkie rozbłyski, nie białe kółka
    orbs = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    od = ImageDraw.Draw(orbs)
    for _ in range(7):
        angle = rng.uniform(0, 2 * math.pi)
        dist = n * rng.uniform(0.33, 0.47)
        ox = n / 2 + math.cos(angle) * dist
        oy = n / 2 + math.sin(angle) * dist * 0.92
        rr = n * rng.uniform(0.003, 0.006)
        od.ellipse([ox - rr, oy - rr, ox + rr, oy + rr], fill=(255, 246, 255, 220))
    orbs = orbs.filter(ImageFilter.GaussianBlur(n * 0.006))
    orbs = Image.alpha_composite(
        orbs, orbs.filter(ImageFilter.GaussianBlur(n * 0.030)).point(
            lambda v: int(v * 0.55)))

    canvas = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    canvas = Image.alpha_composite(canvas, veil)
    canvas = Image.alpha_composite(canvas, sphere)
    canvas = Image.alpha_composite(canvas, limb)
    canvas = Image.alpha_composite(canvas, orbs)
    return canvas


# ---------------------------------------------------------------- AURUMFALL ---

def aurum(size: int = 900) -> Image.Image:
    """Aurumfall: metaliczna złota kula, roztrzaskane płyty, świecące obręcze."""
    from _v3_art import render_planet

    w, h = 1600, 800
    veins = fbm(h, w, 91, octaves=7, base=4, ridged=True)
    mottle = fbm(h, w, 93, octaves=6, base=14)
    fine = fbm(h, w, 95, octaves=8, base=40, ridged=True)
    cracks = np.clip((veins - 0.82) * 7.0, 0, 1)
    hairline = np.clip((fine - 0.84) * 8.0, 0, 1)

    dark = np.array([0.12, 0.07, 0.02], np.float32)
    bronze = np.array([0.34, 0.20, 0.05], np.float32)
    gold = np.array([0.78, 0.55, 0.18], np.float32)
    bright = np.array([1.0, 0.86, 0.52], np.float32)

    albedo = dark + (bronze - dark) * mottle[..., None]
    albedo = albedo * (1 - 0.62 * mottle[..., None]) + gold * (0.62 * mottle[..., None])
    albedo = albedo * (1 - cracks[..., None] * 0.95) + bright * (cracks[..., None] * 0.95)
    albedo = albedo * (1 - hairline[..., None] * 0.70) + \
        np.array([1.0, 0.90, 0.62], np.float32) * (hairline[..., None] * 0.70)

    sphere = render_planet(
        albedo, int(size * 0.70), bump=0.0,
        light=(-0.58, -0.44, 0.60), ambient=0.055, terminator=0.10,
        spec=1.3, spec_mask=np.clip(cracks * 0.9, 0, 1),
        rim=0.70, rim_colour=(1.0, 0.82, 0.42), rim_power=2.6,
        atmo=0.40, atmo_colour=(1.0, 0.74, 0.32), atmo_spread=0.05,
    )

    n = size
    canvas = Image.new("RGBA", (n, n), (0, 0, 0, 0))

    # obręcze: połowa za kulą, połowa przed — wcześniej wszystkie leżały na wierzchu
    def ring_layer(radius: float, thickness: float, tilt: float, alpha: int,
                   front: bool) -> Image.Image:
        rr = n * radius
        layer = Image.new("RGBA", (n, n), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        box = [n / 2 - rr, n / 2 - rr * 0.30, n / 2 + rr, n / 2 + rr * 0.30]
        ld.ellipse(box, outline=(255, 196, 104, alpha), width=max(3, int(n * thickness)))
        ld.ellipse(box, outline=(255, 232, 168, int(alpha * 0.85)),
                   width=max(2, int(n * thickness * 0.45)))
        layer = layer.rotate(tilt, resample=Image.BICUBIC, center=(n / 2, n / 2))
        mask = Image.new("L", (n, n), 0)
        md = ImageDraw.Draw(mask)
        if front:
            md.rectangle([0, n / 2, n, n], fill=255)
        else:
            md.rectangle([0, 0, n, n / 2], fill=255)
        layer.putalpha(ImageChops.multiply(layer.getchannel("A"), mask))
        return Image.alpha_composite(layer.filter(ImageFilter.GaussianBlur(n * 0.004)), layer)

    RINGS = ((0.335, 0.026, -12, 225), (0.398, 0.034, 5, 240), (0.455, 0.016, -20, 190))
    for radius, thickness, tilt, alpha in RINGS:
        canvas = Image.alpha_composite(canvas, ring_layer(radius, thickness, tilt, alpha, False))
    front_rings = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    for radius, thickness, tilt, alpha in RINGS:
        front_rings = Image.alpha_composite(
            front_rings, ring_layer(radius, thickness, tilt, alpha, True))

    # roztrzaskane płyty
    plates = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    rng = np.random.default_rng(97)
    for index in range(14):
        angle = rng.uniform(0, 2 * math.pi)
        dist = n * rng.uniform(0.34, 0.47)
        pw = int(n * rng.uniform(0.05, 0.13))
        ph = int(pw * rng.uniform(0.22, 0.55))
        piece = Image.new("RGBA", (pw, ph + 6), (0, 0, 0, 0))
        pd = ImageDraw.Draw(piece)
        # odłamki: kliny o ostrych krawędziach, nie prostokątne „kartki”
        pts = [(rng.uniform(0, pw * 0.10), ph * rng.uniform(0.1, 0.5)),
               (pw * rng.uniform(0.78, 1.0), rng.uniform(0, ph * 0.22)),
               (pw * rng.uniform(0.45, 0.75), ph * rng.uniform(0.85, 1.0))]
        pd.polygon([(x, y + 5) for x, y in pts], fill=(34, 20, 3, 255))
        pd.polygon(pts, fill=(132, 90, 22, 255))
        pd.polygon([pts[0], pts[1], ((pts[0][0] + pts[1][0]) / 2, (pts[0][1] + pts[1][1]) / 2)],
                   fill=(196, 138, 44, 255))
        pd.line(pts + [pts[0]], fill=(255, 234, 176, 220), width=max(1, pw // 30), joint="curve")
        piece = piece.rotate(rng.uniform(-60, 60), resample=Image.BICUBIC, expand=True)
        plates.alpha_composite(piece, (int(n / 2 + math.cos(angle) * dist - piece.width / 2),
                                       int(n / 2 + math.sin(angle) * dist * 0.55 - piece.height / 2)))
    canvas = Image.alpha_composite(canvas, plates)
    canvas.alpha_composite(sphere, ((n - sphere.width) // 2, (n - sphere.height) // 2))
    canvas = Image.alpha_composite(canvas, front_rings)

    # złoty pył
    dust = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    dd = ImageDraw.Draw(dust)
    for _ in range(260):
        px = rng.uniform(0, n)
        py = rng.uniform(0, n)
        length = n * rng.uniform(0.004, 0.030)
        dd.line([px, py, px - length * 0.2, py + length],
                fill=(255, 226, 156, int(rng.uniform(60, 190))),
                width=1 if rng.random() > 0.2 else 2)
    dust = dust.filter(ImageFilter.GaussianBlur(n * 0.0015))
    canvas = Image.alpha_composite(canvas, dust)
    return canvas


# ------------------------------------------------------------------ KWAZAR ---

def quasar(size: int = 900, seed: int = 11) -> Image.Image:
    """Kwazar: gorący dysk, stożkowe dżety z węzłami, płaty i galaktyka gospodarz."""
    n = size * 2
    x, y, c = _grid(n)
    r = np.sqrt(x * x + y * y) + 1e-6

    rgb = np.zeros((n, n, 3), np.float32)

    # galaktyka gospodarz: bardzo słaba eliptyczna poświata
    host = np.exp(-((x / 0.62) ** 2 + (y / 0.30) ** 2) * 2.2) * 0.10
    rgb += host[..., None] * np.array([0.42, 0.44, 0.72], np.float32)

    # dysk akrecyjny pochylony, z dołkiem w środku
    tilt = math.radians(-12)
    xr = x * math.cos(tilt) - y * math.sin(tilt)
    yr = x * math.sin(tilt) + y * math.cos(tilt)
    rr = np.sqrt(xr * xr + (yr / 0.235) ** 2) + 1e-6
    disc = np.clip(1.0 - np.abs(rr - 0.30) / 0.20, 0, 1) ** 1.6
    disc *= np.exp(-((np.abs(yr) / (0.045 + 0.05 * disc)) ** 2))
    rgb += (disc * 1.15)[..., None] * np.array([1.0, 0.62, 0.30], np.float32)

    # jądro + delikatne igły dyfrakcyjne
    core = np.exp(-(r ** 2) / 0.00035) * 2.6
    rgb += core[..., None] * np.array([1.0, 0.96, 0.88], np.float32)
    for angle in (0.0, math.pi / 2):
        axis = x * math.cos(angle) + y * math.sin(angle)
        spike = np.exp(-((np.abs(axis) * 120) ** 2)) * np.exp(-r * 5.5)
        rgb += (spike * 0.35)[..., None] * np.array([1.0, 0.90, 0.72], np.float32)

    # dżety: stożki rozszerzające się z odległością, z węzłami
    for sign in (-1, 1):
        length = 0.92
        for step in range(64):
            t = step / 63
            jy = sign * (0.05 + t * length)
            half_width = 0.007 + 0.030 * t ** 1.4
            falloff = np.exp(-((xr / half_width) ** 2)) * \
                np.exp(-((yr - jy) / (half_width * 1.5)) ** 2)
            knot = 0.45 + 3.2 * math.exp(-((t - 0.20) / 0.035) ** 2) + \
                2.4 * math.exp(-((t - 0.44) / 0.03) ** 2) + \
                1.8 * math.exp(-((t - 0.66) / 0.028) ** 2) + \
                1.2 * math.exp(-((t - 0.84) / 0.026) ** 2)
            rgb += (falloff * 0.26 * knot)[..., None] * np.array([0.56, 0.82, 1.0], np.float32)
        # płat na końcu dżetu
        lobe = np.exp(-((xr / 0.13) ** 2) - ((yr - sign * (length + 0.05)) / 0.055) ** 2)
        rgb += (lobe * 0.42)[..., None] * np.array([0.26, 0.48, 1.0], np.float32)

    sky = _stars(n, seed + 9, count=4200, sharp=0.5) * 0.5
    rgb += sky[..., None] * np.array([0.85, 0.90, 1.0], np.float32)

    return _finish(_tonemap(rgb, 1.0, knee=0.45), size, alpha_gain=3.2, bloom_gain=1.5)
