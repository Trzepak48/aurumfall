"""Światy fantastyczne v5 — złoty gigant, świat snu, Pustka, Osobliwość, Kwazar.

Każdy obiekt ma inną „fizykę obrazu”:
  * Aurumfall  — złoty gazowy gigant w aureoli zaćmienia i orbitujących monetach,
  * Sen        — pastelowy gigant z jedwabistymi pasmami i zorzą nad limbem,
  * Pustka     — nieprzezroczysta czarna kula: soczewkowanie gwiazd, wąska
                 aureola akrecyjna, opadający kurz i chromatyczny sierp,
  * Osobliwość — czarna dziura: dysk z dopplerem, pierścień fotonowy, cień,
  * Kwazar     — dysk akrecyjny, dżety z węzłami, galaktyka gospodarz.

Wszystko liczone tylko przy wypiekaniu assetów (numpy + Pillow).
"""

from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from .noise import fbm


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


def _ramp(t: np.ndarray, stops: list[tuple[float, tuple[float, float, float]]]) -> np.ndarray:
    """Mapowanie 0..1 na paletę (odcinki liniowe, bez pasów na styku)."""
    t = np.clip(t, 0.0, 1.0)
    out = np.zeros(t.shape + (3,), np.float32)
    for (p0, c0), (p1, c1) in zip(stops[:-1], stops[1:]):
        w = np.clip((t - p0) / max(1e-6, p1 - p0), 0.0, 1.0)[..., None]
        seg = np.array(c0, np.float32) * (1.0 - w) + np.array(c1, np.float32) * w
        out = np.where(((t >= p0) & (t <= p1))[..., None], seg, out)
    return out


def _tonemap(rgb: np.ndarray, exposure: float = 1.0, knee: float = 0.55) -> np.ndarray:
    rgb = rgb * exposure
    return rgb / (1.0 + np.maximum(0.0, rgb - knee) * 1.6)


def _blur(field: np.ndarray, radius: float) -> np.ndarray:
    img = Image.fromarray((np.clip(field, 0, 1) * 255).astype(np.uint8), "L")
    return np.asarray(img.filter(ImageFilter.GaussianBlur(radius)), dtype=np.float32) / 255.0


def _finish(rgb: np.ndarray, size: int, alpha_gain: float = 3.0,
            bloom: float = 0.020, bloom_gain: float = 1.1,
            alpha_mask: np.ndarray | None = None,
            saturation: float = 1.0) -> Image.Image:
    """Gotowy obraz RGBA: bloom, kanał alfa, skalowanie do `size`.

    `alpha_mask` wymusza nieprzezroczystość tam, gdzie obiekt jest ciałem
    (czarna kula, cień czarnej dziury) — inaczej alfa liczona z jasności
    robiłaby z nich dziurę w grafice.
    """
    rgb = np.clip(rgb, 0, None)
    lum = np.clip(rgb.max(-1) - 0.42, 0, None) ** 1.8
    img = Image.fromarray((np.clip(lum, 0, 1) * 255).astype(np.uint8), "L")
    halo = np.asarray(img.filter(ImageFilter.GaussianBlur(max(2, int(img.width * bloom)))),
                      dtype=np.float32) / 255.0
    rgb = rgb + halo[..., None] * np.array([1.0, 0.86, 0.72], np.float32) * bloom_gain
    rgb = np.clip(rgb, 0, 1.0)
    out = np.zeros((rgb.shape[0], rgb.shape[1], 4), np.float32)
    out[..., :3] = rgb
    if alpha_mask is None:
        out[..., 3] = np.clip(rgb.max(-1) * alpha_gain, 0, 1)
    else:
        out[..., 3] = np.clip(np.maximum(alpha_mask, rgb.max(-1) * alpha_gain), 0, 1)
    image = Image.fromarray((out * 255).astype(np.uint8), "RGBA").resize(
        (size, size), Image.LANCZOS)
    if saturation != 1.0:
        # bloom i gwiazdy rozjaśniają obraz do szarości; kolor przywracamy
        # dopiero na końcu, już po zmniejszeniu
        from PIL import ImageEnhance

        alpha = image.getchannel("A")
        boosted = ImageEnhance.Color(image.convert("RGB")).enhance(saturation)
        boosted = boosted.convert("RGBA")
        boosted.putalpha(alpha)
        image = boosted
    return image


def _gas_albedo(w: int, h: int, seed: int, *, periods, stops, warp_gain: float,
                fine_gain: float, streak_gain: float, blur: float) -> np.ndarray:
    """Pasy gazowego giganta: sinusoide wyginane szumem + drobny filigran."""
    warp = fbm(h, w, seed, octaves=5, base=3)
    fine = fbm(h, w, seed + 1, octaves=7, base=34)
    streak = fbm(h, w, seed + 2, octaves=6, base=90)
    lat = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    bands = np.zeros((h, w), np.float32)
    for weight, period, phase in periods:
        bands += weight * np.sin((lat * period + warp * warp_gain) * math.pi + phase)
    t = 0.5 + 0.45 * bands + fine_gain * (fine - 0.5) + streak_gain * (streak - 0.5)
    albedo = _ramp(t, stops)
    # jedwabiste włókna wzdłuż równoleżników
    filigree = np.clip((streak - 0.60) * 2.4, 0, 1)
    pale = albedo * 0.45 + 0.55
    albedo = albedo * (1 - 0.34 * filigree[..., None]) + pale * (0.34 * filigree[..., None])
    albedo = np.asarray(
        Image.fromarray((np.clip(albedo, 0, 1) * 255).astype(np.uint8)).filter(
            ImageFilter.GaussianBlur(blur)), dtype=np.float32) / 255.0
    return np.asarray(albedo, np.float32)


# ---------------------------------------------------------------- AURUMFALL ---

def aurum(size: int = 900) -> Image.Image:
    """Aurumfall: złoty gazowy gigant w aureoli zaćmienia i orbitujących monetach.

    Pierścienie Saturna czyniły z tego świata kopię Saturna w innym kolorze,
    więc planeta dostaje cienką, świecącą aureolę w płaszczyźnie ekliptyki
    (jak korona przy zaćmieniu) i kilka złotych monet-księżyców.
    """
    from .real import _limb_darken, render_planet

    albedo = _gas_albedo(
        2048, 1024, 41,
        periods=((0.55, 21.0, 0.0), (0.30, 8.0, 1.9), (0.15, 46.0, 0.7)),
        stops=[(0.00, (0.11, 0.06, 0.015)), (0.26, (0.34, 0.18, 0.040)),
               (0.52, (0.70, 0.44, 0.115)), (0.76, (0.95, 0.75, 0.32)),
               (1.00, (1.00, 0.95, 0.76))],
        warp_gain=4.6, fine_gain=0.16, streak_gain=0.10, blur=1.1,
    )
    # pasma gazowego giganta nie są czarno-białe: bez kompresji zakresu
    # planeta wyglądała jak tygrysie prążki
    albedo = 0.22 + albedo * 0.70

    n = size * 2
    planet_d = max(64, int(n * 0.60))
    planet = render_planet(
        albedo, planet_d, bump=0.0,
        light=(-0.62, -0.30, 0.64), ambient=0.045, terminator=0.34,
        spec=0.55, spec_mask=np.clip((albedo.mean(-1) - 0.62) * 2.4, 0, 1),
        rim=0.55, rim_colour=(1.0, 0.86, 0.50), rim_power=2.5,
        atmo=0.55, atmo_colour=(1.0, 0.78, 0.40), atmo_spread=0.055, ss=3,
        wrap=0.12,
    )
    planet = _limb_darken(planet, planet_d * 0.40, power=0.78, depth=0.42)

    # korona zaćmienia: radialna łuna i cienki rozżarzony brzeg. Trzy rysowane
    # elipsy czytały się jak splątane druciki, a nie jak światło wokół tarczy.
    x, y, _c = _grid(n)
    ri = np.hypot(x, y) + 1e-6
    # render_planet kładzie kulę na 80% kadru, więc promień tarczy to 0,40 * planet_d
    plate = (planet_d * 0.40) / (n * 0.5)
    dist = ri / plate
    filaments = fbm(n, n, 43, octaves=5, base=22, ridged=True)
    shell = np.exp(-np.clip(dist - 1.0, 0.0, None) * 3.4) * (dist > 0.985)
    shell *= 0.62 + 0.45 * np.clip((filaments - 0.35) * 1.8, 0.0, 1.0)
    limb = np.exp(-((dist - 1.010) / 0.012) ** 2) * 0.80
    corona = np.clip(shell * 0.60 + limb, 0.0, 1.6)
    glow = np.zeros((n, n, 4), np.float32)
    glow[..., 0] = corona * 1.00
    glow[..., 1] = corona * 0.78
    glow[..., 2] = corona * 0.42
    glow[..., 3] = np.clip(corona * 0.95, 0.0, 1.0)
    canvas = Image.fromarray((np.clip(glow, 0, 1) * 255).astype(np.uint8), "RGBA")
    canvas.alpha_composite(planet, ((n - planet_d) // 2, (n - planet_d) // 2))

    # orbitujące monety: małe, wybijane krążki z fazą i błyskiem
    rng = np.random.default_rng(47)
    moons = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    for angle_deg, dist, face in ((28, 0.46, 0.86), (152, 0.44, 1.0),
                                  (208, 0.49, 0.72), (330, 0.45, 0.92)):
        angle = math.radians(angle_deg)
        px = n / 2 + math.cos(angle) * n * dist
        py = n / 2 + math.sin(angle) * n * dist * 0.30
        rr = n * rng.uniform(0.017, 0.026)
        side = int(rr * 2) + 10
        sprite = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        sd = ImageDraw.Draw(sprite)
        ox, oy = side / 2, side / 2
        # krążek: pełne wypełnienie z metalicznym przejściem światła
        for step in range(48):
            f = step / 47.0
            r_step = rr * (1.0 - f * 0.985)
            light = 0.42 + 0.66 * (1.0 - f) * (0.55 + 0.45 * f)
            tone = (int(255 * min(1.0, light * 1.02)),
                    int(232 * min(1.0, light)),
                    int(150 * min(1.0, light * 0.92)), 255)
            sd.ellipse([ox - r_step, oy - r_step * face, ox + r_step, oy + r_step * face],
                       fill=tone)
        # rant i błysk
        sd.ellipse([ox - rr, oy - rr * face, ox + rr, oy + rr * face],
                   outline=(255, 236, 178, 210), width=max(1, int(rr * 0.09)))
        spark_r = max(1.0, rr * 0.16)
        sd.ellipse([ox - rr * 0.42 - spark_r, oy - rr * 0.46 * face - spark_r,
                    ox - rr * 0.42 + spark_r, oy - rr * 0.46 * face + spark_r],
                   fill=(255, 252, 230, 220))
        moons.alpha_composite(sprite, (int(px - ox), int(py - oy)))
    canvas = Image.alpha_composite(canvas, moons)

    # drobne iskry złota
    spark = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    sd = ImageDraw.Draw(spark)
    for _ in range(30):
        angle = rng.uniform(0, 2 * math.pi)
        dist = n * rng.uniform(0.34, 0.50)
        px = n / 2 + math.cos(angle) * dist
        py = n / 2 + math.sin(angle) * dist * 0.44
        rr = n * rng.uniform(0.0018, 0.0042)
        sd.ellipse([px - rr, py - rr, px + rr, py + rr],
                   fill=(255, 226, 158, int(rng.uniform(80, 180))))
    spark = spark.filter(ImageFilter.GaussianBlur(n * 0.0035))
    spark = Image.alpha_composite(
        spark, spark.filter(ImageFilter.GaussianBlur(n * 0.014)).point(
            lambda v: int(v * 0.6)))
    canvas.alpha_composite(spark)
    return canvas.resize((size, size), Image.LANCZOS)


# --------------------------------------------------------------------- SEN ---

def dream(size: int = 900, seed: int = 29) -> Image.Image:
    """Sen: pastelowy gazowy gigant, jedwabiste pasma i zorza nad limbem."""
    from .real import _limb_darken, render_planet

    albedo = _gas_albedo(
        2048, 1024, seed,
        periods=((0.62, 13.0, 0.0), (0.38, 4.5, 1.2)),
        stops=[(0.00, (0.34, 0.29, 0.60)), (0.28, (0.53, 0.45, 0.80)),
               (0.52, (0.74, 0.63, 0.90)), (0.74, (0.90, 0.78, 0.90)),
               (1.00, (0.99, 0.94, 0.93))],
        warp_gain=3.0, fine_gain=0.20, streak_gain=0.18, blur=1.6,
    )
    albedo = 0.24 + albedo * 0.72
    swirl = fbm(1024, 2048, seed + 7, octaves=6, base=9)
    rose = np.clip((swirl - 0.56) * 2.0, 0, 1)
    albedo = albedo * (1 - 0.26 * rose[..., None]) + \
        np.array([0.96, 0.72, 0.80], np.float32) * (0.26 * rose[..., None])
    # szerokie, miękkie smugi światła na górnych chmurach
    mist = np.clip(_blur(fbm(1024, 2048, seed + 8, octaves=6, base=16), 9) - 0.56, 0, 1)
    albedo = albedo * (1 - 0.20 * mist[..., None]) + \
        np.array([1.0, 0.99, 1.0], np.float32) * (0.20 * mist[..., None])

    n = size * 2
    planet_d = max(64, int(n * 0.80))
    sphere = render_planet(
        np.clip(albedo, 0, 1), planet_d, bump=0.0,
        light=(-0.46, -0.42, 0.70), ambient=0.055, terminator=0.38,
        spec=0.20, spec_mask=np.clip(mist * 1.4, 0, 1),
        rim=0.30, rim_colour=(0.88, 0.76, 1.0), rim_power=2.5,
        atmo=0.58, atmo_colour=(0.74, 0.60, 1.0), atmo_spread=0.072, ss=3,
        wrap=0.14,
    )
    sphere = _limb_darken(sphere, planet_d * 0.42, power=0.62, depth=0.26)

    # miękka aura wokół kuli zamiast rysowanego okręgu
    x, y, _c = _grid(n)
    ri = np.hypot(x, y) + 1e-6
    plate = (sphere.width * 0.40) / (n * 0.5)
    halo_f = np.exp(-np.clip(ri / plate - 1.0, 0.0, None) * 2.8) * (ri / plate > 0.96)
    aura = np.zeros((n, n, 4), np.float32)
    aura[..., 0] = halo_f * 0.70
    aura[..., 1] = halo_f * 0.60
    aura[..., 2] = halo_f * 1.00
    aura[..., 3] = np.clip(halo_f * 0.45, 0.0, 1.0)
    # aura musi wygasnąć PRZED krawędzią obrazka, inaczej karta ma kwadrat
    window = np.clip((1.0 - ri) / 0.26, 0.0, 1.0) ** 1.15
    aura *= window[..., None]
    canvas = Image.fromarray((np.clip(aura, 0, 1) * 255).astype(np.uint8), "RGBA")
    canvas.alpha_composite(sphere, ((n - sphere.width) // 2, (n - sphere.height) // 2))

    # świetlne pyłki unoszące się nad kulą
    rng = np.random.default_rng(seed + 11)
    motes = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    md = ImageDraw.Draw(motes)
    for _ in range(16):
        angle = rng.uniform(0, 2 * math.pi)
        dist = n * rng.uniform(0.28, 0.44)
        mx = n / 2 + math.cos(angle) * dist
        my = n / 2 + math.sin(angle) * dist * 0.88
        mr = n * rng.uniform(0.0022, 0.0048)
        md.ellipse([mx - mr, my - mr, mx + mr, my + mr], fill=(255, 250, 255, 210))
    motes = motes.filter(ImageFilter.GaussianBlur(n * 0.004))
    canvas.alpha_composite(motes)
    return canvas.resize((size, size), Image.LANCZOS)


# ------------------------------------------------------------------- PUSTKA ---

def void(size: int = 900, seed: int = 17) -> Image.Image:
    """Pustka: nieprzezroczysty cień, pierścień akrecyjny i soczewkowanie gwiazd.

    Kolejność jest fizyczna: tło, soczewkowane gwiazdy, cień, dalsza połowa
    pierścienia, cień jeszcze raz (zasłania dalszą połowę), bliższa połowa
    pierścienia i na końcu pierścień fotonowy na krawędzi cienia. Dzięki temu
    obiekt czyta się jak bryła, a nie jak narysowany okrąg.
    """
    n = size * 2
    x, y, c = _grid(n)
    ri = np.hypot(x, y) + 1e-6
    theta = np.arctan2(y, x)
    # cień jest MAŁY wobec dysku: proporcja „kula z obręczą” brała się z tego,
    # że cień był prawie tak duży jak pierścień
    rs = 0.200

    # tło: rzadkie gwiazdy i chłodna mgła
    sky = _stars(n, seed, count=2600, sharp=0.72)
    haze = fbm(n, n, seed + 3, octaves=5, base=6)
    haze_rgb = (np.clip(haze - 0.42, 0, 1) ** 2)[..., None] * \
        np.array([0.05, 0.20, 0.19], np.float32) * 0.45

    # soczewkowanie: gwiazdy uciekają od cienia i skręcają wokół niego
    bend = 1.0 + 1.15 * np.exp(-((ri - rs) / 0.22) ** 2) + 0.22 / np.maximum(ri, 0.14)
    swirl = 1.10 * np.exp(-((ri - rs * 1.12) / 0.10) ** 2)
    sx = c + np.cos(theta + swirl) * (ri / bend) * c
    sy = c + np.sin(theta + swirl) * (ri / bend) * c
    warped = _gather(sky, sx, sy)
    rgb = (warped ** 0.88)[..., None] * np.array([0.84, 0.97, 0.98], np.float32) * 2.10
    rgb += haze_rgb

    # (łuki Einsteina usunięte: cienkie linie przechodziły przez cień i czytały
    # się jak rysy na obrazie, a nie jak światło ugięte na grawitacji)

    # cień: pełne, nieprzezroczyste czarne ciało
    disc = np.clip((rs - ri) / 0.004, 0.0, 1.0)
    rgb *= (1.0 - disc * 0.999)[..., None]

    # --- pierścień akrecyjny: elipsa w płaszczyźnie dysku ---
    tilt = math.radians(-15.0)
    xr = x * math.cos(tilt) - y * math.sin(tilt)
    yr = x * math.sin(tilt) + y * math.cos(tilt)
    ring_r = 0.62
    squash = 0.255
    er = np.hypot(xr, yr / squash)
    grain = fbm(n, n, seed + 6, octaves=6, base=14)
    # włókna o niższej częstotliwości: drobny szum dawał „ bazgroły” zamiast gazu
    filament = np.clip((fbm(n, n, seed + 8, octaves=5, base=11, ridged=True) - 0.34)
                       * 1.9, 0.0, 1.0)
    # dysk jest CIENKI i jasny: gruba obręcz czytała się jak pierścienie planety
    # dysk jest gruby i świecący, rozszerza się na zewnątrz — cienka wstążka
    # czytała się jak druciana obręcz, a nie jak gaz
    flare = 0.026 + 0.055 * np.clip((er - rs) / (ring_r - rs), 0.0, 1.0)
    band = np.exp(-((er - ring_r) / (flare * (0.65 + 0.75 * grain))) ** 2)
    band *= np.clip((ring_r * 1.34 - er) / 0.16, 0.0, 1.0)
    band *= 0.45 + 0.85 * filament
    doppler = 1.0 + 0.95 * np.clip(-xr / ring_r, -1.0, 1.0)
    near = np.clip(yr / 0.06, 0.0, 1.0)
    ring = band * (0.40 + 0.95 * near) * doppler
    # dalsza połowa jest zasłonięta przez cień, a poza nim świeci słabiej
    hidden = (ri < rs * 1.02) & (yr < 0.0)
    ring = np.where(hidden, 0.0, ring)
    ring = np.where((yr < 0.0) & ~hidden, ring * 0.55, ring)
    rgb += (ring * 1.85)[..., None] * np.array([0.20, 0.78, 0.76], np.float32)
    rgb += (ring ** 2 * 1.35)[..., None] * np.array([0.74, 0.98, 0.94], np.float32)

    # GÓRNY ŁUK: soczewkowany obraz dalszej połowy pierścienia, który biegnie
    # NAD cieniem. Bez niego obiekt czyta się jak planeta z obręczą.
    # Świetlista otoczka wokół cienia: gruby, miękki pierścień plus gorąca
    # krawędź. Cienka linia czytała się jak obwódka kuli, gruby blask czyta
    # się jak światło ugięte wokół horyzontu.
    # otoczka jest wąska: szeroka mgła wokół cienia dawała wrażenie atmosfery
    # planety, a nie światła ugiętego wokół horyzontu
    ring_glow = np.exp(-((ri - rs * 1.06) / (rs * 0.14)) ** 2)
    ring_glow += 0.22 * np.exp(-((ri - rs * 1.22) / (rs * 0.24)) ** 2)
    ring_glow *= (0.62 + 0.55 * (0.5 + 0.5 * np.cos(theta - 2.3))) * (ri > rs * 0.99)
    rgb += (ring_glow * 1.05)[..., None] * np.array([0.26, 0.88, 0.84], np.float32)
    rim_hot = np.exp(-((ri - rs * 1.025) / (rs * 0.05)) ** 2) * (ri > rs * 0.99)
    rgb += (rim_hot * 1.35)[..., None] * np.array([0.88, 1.00, 0.96], np.float32)

    # pierścień fotonowy: cienki, jasny łuk tuż nad krawędzią cienia, jaśniejszy
    # od strony, z której nadchodzi światło
    facing = np.clip(np.cos(theta - math.radians(196)), 0, 1) ** 1.6
    photo = np.exp(-((ri - rs) / 0.0035) ** 2)
    # jasność pierścienia fotonowego zależy od azymutu — pełny, równy okrąg
    # był czytany jako narysowana obwódka kuli
    rgb += (photo * (0.10 + 1.05 * facing))[..., None] * \
        np.array([0.86, 1.00, 0.96], np.float32)
    glow = np.exp(-((ri - rs) / 0.045) ** 2) * (0.04 + 0.16 * facing)
    rgb += glow[..., None] * np.array([0.14, 0.42, 0.40], np.float32)

    # opadający kurz: drobne ziarna wokół gardła, tylko poza cieniem
    dust = Image.new("RGB", (n, n), (0, 0, 0))
    dd = ImageDraw.Draw(dust)
    rng = np.random.default_rng(seed + 7)
    for _ in range(420):
        angle = rng.uniform(0, 2 * math.pi)
        dist = rng.uniform(rs * 1.05, 1.05) * c
        px = c + math.cos(angle) * dist
        py = c + math.sin(angle) * dist * 0.62
        grain = rng.uniform(0.5, 1.5)
        tone = int(rng.uniform(80, 200))
        dd.ellipse([px - grain, py - grain, px + grain, py + grain],
                   fill=(tone // 4, tone, tone - 24))
    dust = np.asarray(dust.filter(ImageFilter.GaussianBlur(0.7)), np.float32) / 255.0
    rgb += dust * 0.70

    # wygaszenie ku krawędzi kadru: gwiazdy tła nie mogą się ucinać na prosto
    rgb *= (np.clip((1.02 - ri) / 0.30, 0.0, 1.0) ** 1.1)[..., None]

    alpha = np.maximum(disc, np.clip(rgb.max(-1) * 2.6, 0, 1))
    return _finish(_tonemap(rgb, 1.05, knee=0.62), size, alpha_gain=3.0,
                   bloom=0.018, bloom_gain=0.55, alpha_mask=alpha, saturation=1.15)


# --------------------------------------------------------------- OSOBLIWOŚĆ ---

def singularity(size: int = 900, seed: int = 23) -> Image.Image:
    """Czarna dziura: dysk z dopplerem i temperaturą, pierścień fotonowy, cień."""
    n = size * 2
    x, y, c = _grid(n)
    r = np.sqrt(x * x + y * y) + 1e-6
    theta = np.arctan2(y, x)

    sky = _stars(n, seed, count=11000, sharp=0.95)
    rs = 0.27

    warp_r = r - (rs ** 2) / np.maximum(r, rs * 0.55) * 1.45
    swirl = 0.95 * (rs / np.maximum(r, rs)) ** 1.5
    sx = c + np.cos(theta + swirl) * np.maximum(warp_r, 0.02) * c
    sy = c + np.sin(theta + swirl) * np.maximum(warp_r, 0.02) * c
    lensed = _gather(sky, sx, sy)
    rgb = lensed[..., None] * np.array([1.0, 0.96, 0.90], np.float32) * 1.6

    ring_stars = np.exp(-((r - rs * 1.30) / 0.028) ** 2)
    rgb += (ring_stars * 0.50)[..., None] * np.array([0.98, 0.92, 0.82], np.float32)

    # dysk: cienki, gorący od środka, z jawnym dopplerem (lewa strona jaśniejsza)
    tilt = math.radians(-13)
    xr = x * math.cos(tilt) - y * math.sin(tilt)
    yr = x * math.sin(tilt) + y * math.cos(tilt)
    rr = np.sqrt(xr * xr + yr * yr) + 1e-6
    inner, outer = rs * 1.16, rs * 3.6
    radial = np.clip((rr - inner) / (outer - inner), 0, 1)
    annulus = (1.0 - radial) ** 1.9 * np.clip((rr - inner) / (rs * 0.10), 0, 1)
    annulus *= np.exp(-((np.abs(yr) / (0.030 + 0.070 * radial)) ** 2))
    # przedni pas nie może zakrywać cienia grubą, białą rurą
    annulus *= np.where(yr > 0,
                        np.exp(-((yr - rs * 1.02) / (rs * 0.55)) ** 2) * 0.55 + 0.45,
                        1.0)
    grain = fbm(n, n, seed + 4, octaves=6, base=18)
    annulus *= 0.72 + 0.55 * grain
    approach = np.clip(-xr / (rr + 1e-6), -1, 1)
    doppler = 0.62 + 0.75 * (approach * 0.5 + 0.5) ** 1.4
    heat = np.clip(1.0 - radial * 1.25, 0, 1)
    colour = np.array([0.86, 0.94, 1.0], np.float32) * (heat ** 2.1)[..., None] + \
        np.array([1.0, 0.72, 0.34], np.float32) * (1 - heat ** 2.1)[..., None]
    rgb += (annulus * 1.55 * doppler)[..., None] * colour

    # drugi obraz dysku: krótkie łuki tuż nad pierścieniem fotonowym
    for sign in (-1, 1):
        band = np.exp(-((r - rs * 1.19) / 0.026) ** 2)
        vertical = np.clip(sign * y / (r + 1e-6), 0, 1) ** 1.2
        spread = np.exp(-((np.abs(x) / (rs * 2.0)) ** 3))
        rgb += (band * vertical * spread * 0.85)[..., None] * \
            np.array([1.0, 0.78, 0.40], np.float32)

    # pierścień fotonowy oraz cień (alfa 1, inaczej byłby dziurą)
    photon = np.exp(-((r - rs * 1.038) / 0.0032) ** 2) * 1.7
    rgb += photon[..., None] * np.array([1.0, 0.95, 0.86], np.float32)
    shadow = np.clip((rs * 0.998 - r) / 0.006, 0, 1.0)
    rgb *= (1.0 - shadow * 0.999)[..., None]

    # gwiazdy tła nie mogą dochodzić do krawędzi kadru — ucinały się na prosto
    rgb *= (np.clip((1.02 - r) / 0.28, 0.0, 1.0) ** 1.1)[..., None]
    alpha = np.maximum(shadow, np.clip(rgb.max(-1) * 2.2, 0, 1))
    return _finish(_tonemap(rgb, 1.0, knee=0.62), size, alpha_gain=3.0, bloom_gain=1.05,
                   alpha_mask=alpha)


# ------------------------------------------------------------------ KWAZAR ---

def quasar(size: int = 900, seed: int = 11) -> Image.Image:
    """Kwazar: gorący dysk, dżety z węzłami, płaty i galaktyka gospodarz.

    Jądro nie może być białym rombem: poprzednia wersja dodawała cztery kolce,
    które po bloomie zlewały się w diament. Tutaj jądro to mały, gorący punkt,
    a światło idzie w dysk i w dżety.
    """
    n = size * 2
    x, y, c = _grid(n)
    ri = np.hypot(x, y) + 1e-6
    rng = np.random.default_rng(seed + 4)

    rgb = np.zeros((n, n, 3), np.float32)

    # galaktyka gospodarz: ukośny, słaby dysk z pyłem — daje kontekst i głębię
    tilt = math.radians(-18.0)
    xr = x * math.cos(tilt) - y * math.sin(tilt)
    yr = x * math.sin(tilt) + y * math.cos(tilt)
    host_r = np.hypot(xr, yr / 0.42)
    host = np.exp(-((host_r / 0.78) ** 2)) * (0.55 + 0.55 * fbm(n, n, seed + 1,
                                                               octaves=5, base=9))
    rgb += (host * 0.20)[..., None] * np.array([0.46, 0.48, 0.78], np.float32)
    host_bulge = np.exp(-((ri / 0.10) ** 2)) * 0.22
    rgb += host_bulge[..., None] * np.array([0.86, 0.78, 0.66], np.float32)
    host_lane = np.exp(-((yr / 0.035) ** 2)) * np.exp(-((host_r / 0.55) ** 2))
    rgb *= (1.0 - 0.55 * host_lane)[..., None]

    # --- dysk akrecyjny: gorący, cienki, z gradientem temperatury ---
    disk_tilt = math.radians(-26.0)
    dx = x * math.cos(disk_tilt) - y * math.sin(disk_tilt)
    dy = x * math.sin(disk_tilt) + y * math.cos(disk_tilt)
    dr = np.hypot(dx, dy / 0.300)
    inner, outer = 0.055, 0.78
    radial = np.clip((dr - inner) / (outer - inner), 0.0, 1.0)
    annulus = np.clip((dr - inner) / 0.045, 0.0, 1.0) * (1.0 - radial) ** 0.85
    annulus *= np.exp(-((np.abs(dy) / (0.055 + 0.105 * radial)) ** 2))
    turbo = fbm(n, n, seed + 2, octaves=6, base=16)
    # włókna w dysku: bez nich dysk jest gładkim, rozmazanym pasem
    fibres = np.clip((fbm(n, n, seed + 5, octaves=6, base=34, ridged=True) - 0.40)
                     * 2.0, 0.0, 1.0)
    annulus *= 0.55 + 0.70 * turbo + 0.40 * fibres
    approach = np.clip(-dx / (dr + 1e-6), -1.0, 1.0)
    doppler = 0.70 + 0.62 * (approach * 0.5 + 0.5) ** 1.3
    heat = np.clip(1.0 - radial * 1.15, 0.0, 1.0)
    disk_colour = np.array([0.96, 0.98, 1.00], np.float32) * (heat ** 1.7)[..., None] + \
        np.array([1.00, 0.62, 0.26], np.float32) * (1.0 - heat ** 1.7)[..., None]
    rgb += (annulus * 0.78 * doppler)[..., None] * disk_colour

    # --- dżety: wąskie u podstawy, rozszerzające się, z węzłami ---
    ax = dy          # oś dżetu jest prostopadła do dysku
    cross = dx
    for sign in (-1, 1):
        length = 0.80
        for step in range(80):
            t = step / 79.0
            pos = 0.050 + t * length
            half_width = 0.011 + 0.032 * t ** 1.3
            falloff = np.exp(-((cross / half_width) ** 2)) * \
                np.exp(-((ax - sign * pos) / (half_width * 1.25)) ** 2)
            knot = (0.30
                    + 0.55 * math.exp(-((t - 0.13) / 0.035) ** 2)
                    + 0.38 * math.exp(-((t - 0.32) / 0.035) ** 2)
                    + 0.26 * math.exp(-((t - 0.52) / 0.040) ** 2)
                    + 0.16 * math.exp(-((t - 0.72) / 0.040) ** 2))
            fade = (1.0 - t) ** 0.75
            rgb += (falloff * 0.30 * knot * fade)[..., None] * \
                np.array([0.52, 0.80, 1.0], np.float32)
        # płat: szeroka, słaba chmura na końcu dżetu
        lobe = np.exp(-((cross / 0.13) ** 2) - ((ax - sign * (length + 0.10)) / 0.075) ** 2)
        rgb += (lobe * 0.28)[..., None] * np.array([0.34, 0.55, 1.0], np.float32)

    # --- jądro: mały, gorący punkt; halo zamiast kolców ---
    core = np.exp(-(ri ** 2) / 0.00016) * 1.15
    rgb += core[..., None] * np.array([1.0, 0.97, 0.90], np.float32)
    halo = np.exp(-((ri / 0.060) ** 2)) * 0.22
    rgb += halo[..., None] * np.array([1.0, 0.86, 0.68], np.float32)

    # gwiazdy gospodarza i tła
    sky = _stars(n, seed + 9, count=4600, sharp=0.6)
    rgb += (sky * 0.40 * np.clip((ri - 0.30) * 1.6, 0, 1))[..., None] * \
        np.array([0.86, 0.92, 1.0], np.float32)

    rgb *= (np.clip((1.05 - ri) / 0.22, 0.0, 1.0) ** 1.1)[..., None]
    return _finish(_tonemap(rgb, 1.10, knee=0.55), size, alpha_gain=3.2,
                   bloom=0.010, bloom_gain=0.45, saturation=1.18)
