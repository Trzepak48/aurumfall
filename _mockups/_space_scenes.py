"""Sceny światów: obiekty, tła, banery i klatki cinematiców (mockupy).

Każdy świat ma własny obiekt i własne tło — Galaktyka to spirala, Kwazar to
jądro ze strumieniami, Osobliwość to czarna dziura z soczewkowaniem, Pustka to
ledwo widoczna anomalia. Renderery korzystają tylko z PIL, więc to, co widać,
da się odtworzyć w grze (Tkinter + PIL) bez nowych bibliotek.
"""

from __future__ import annotations

import math
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from _space_art import (
    FONTS,
    atmosphere,
    colorize,
    compose_planet,
    fbm,
    nebula_layer,
    rim_light,
    soften_edge,
    starfield,
    tex_aurum,
    tex_dream,
    tex_earth,
    tex_mars,
    tex_moon,
    tex_saturn,
    tex_void,
    vignette,
)

# ----------------------------------------------------------- palety ---

PALETTE: dict[str, dict[str, tuple[int, int, int]]] = {
    "earth": {"glow": (92, 162, 255), "deep": (5, 10, 26), "accent": (130, 200, 255),
              "neb": (26, 56, 116)},
    "moon": {"glow": (198, 208, 228), "deep": (4, 6, 12), "accent": (216, 224, 242),
             "neb": (34, 40, 58)},
    "mars": {"glow": (240, 126, 66), "deep": (16, 7, 6), "accent": (255, 164, 110),
             "neb": (108, 44, 24)},
    "saturn": {"glow": (234, 204, 152), "deep": (7, 9, 18), "accent": (252, 228, 180),
               "neb": (54, 62, 100)},
    "galaxy": {"glow": (198, 158, 255), "deep": (8, 5, 22), "accent": (228, 204, 255),
               "neb": (78, 46, 138)},
    "quasar": {"glow": (142, 198, 255), "deep": (3, 7, 18), "accent": (210, 234, 255),
               "neb": (30, 72, 144)},
    "void": {"glow": (110, 228, 166), "deep": (2, 4, 5), "accent": (148, 250, 196),
             "neb": (12, 32, 26)},
    "singularity": {"glow": (255, 192, 100), "deep": (6, 4, 3), "accent": (255, 226, 162),
                    "neb": (76, 42, 14)},
    "dream": {"glow": (228, 172, 228), "deep": (14, 10, 30), "accent": (252, 214, 242),
              "neb": (96, 62, 130)},
    "aurum": {"glow": (255, 208, 98), "deep": (12, 8, 4), "accent": (255, 238, 176),
              "neb": (112, 76, 20)},
}

WORLD_ORDER = ["earth", "moon", "mars", "saturn", "galaxy",
               "quasar", "void", "singularity", "dream", "aurum"]

WORLD_INFO: dict[str, dict[str, str]] = {
    "earth": {"pl": "Ziemia", "en": "Earth", "desc": "Kolebka. Błękit, chmury i życie.",
              "mult": "×1", "drop": "miękkie światło z lewej, chmury w ruchu"},
    "moon": {"pl": "Księżyc", "en": "Moon", "desc": "Srebrny pył i cisza kraterów.",
             "mult": "×2", "drop": "odsłonięcie światłem, cisza przed zbliżeniem"},
    "mars": {"pl": "Mars", "en": "Mars", "desc": "Rdzawe kaniony i czerwony pył.",
             "mult": "×4", "drop": "wyłonienie z burzy pyłu"},
    "saturn": {"pl": "Saturn", "en": "Saturn", "desc": "Pierścienie z lodu i światła.",
               "mult": "×7", "drop": "pierścienie rozwijają się łukiem"},
    "galaxy": {"pl": "Galaktyka", "en": "Galaxy", "desc": "Miliony gwiazd w ramionach.",
               "mult": "×12", "drop": "ramiona rozświetlają się od jądra"},
    "quasar": {"pl": "Kwazar", "en": "Quasar", "desc": "Więcej światła niż w galaktyce.",
               "mult": "×32", "drop": "rozbłysk jądra i strumienie materii"},
    "void": {"pl": "Pustka", "en": "Void", "desc": "Kraniec mapy. Cisza i mrok.",
             "mult": "×50", "drop": "obiekt wyłania się z niemal całkowitej ciszy"},
    "singularity": {"pl": "Osobliwość", "en": "Singularity",
                    "desc": "Światło nie ma dokąd uciec.",
                    "mult": "×75", "drop": "przestrzeń zapada się wokół obiektu"},
    "dream": {"pl": "Sen", "en": "Dream", "desc": "Monety z mgły i wspomnień.",
              "mult": "×110", "drop": "mgła układa obiekt, światło faluje"},
    "aurum": {"pl": "Aurumfall", "en": "Aurumfall",
              "desc": "Ostatni świat — spada samo złoto.",
              "mult": "×160", "drop": "złoty deszcz i majestatyczny blask"},
}


def _arcs(
    size: int, count: int, kind: str, colour: tuple[int, int, int],
    seed: int, spread: float = 0.2, width: int = 1, blur: float = 2.0,
) -> Image.Image:
    """Pomocnik: łuki/pierścienie wokół środka (soczewkowanie, pierścienie)."""
    layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    rng = random.Random(seed)
    centre = size / 2
    for _ in range(count):
        radius = size * rng.uniform(0.30, 0.50)
        start = rng.uniform(0, 360)
        span = rng.uniform(30, 120)
        squash = 0.18 if kind == "flat" else rng.uniform(0.6, 1.0)
        alpha = rng.randint(40, 130)
        draw.arc(
            [centre - radius, centre - radius * squash,
             centre + radius, centre + radius * squash],
            start, start + span,
            fill=colour + (alpha,), width=width,
        )
    return layer.filter(ImageFilter.GaussianBlur(blur))


# ------------------------------------------------------- pierścienie ---

def ring_system(size: int, tilt: float = 0.0) -> Image.Image:
    """Pierścienie Saturna: pasma, przerwa Cassiniego, miękka krawędź.

    Profil liczony jest jako funkcja promienia (LUT), więc render jest
    natychmiastowy — pętla po pikselach byłaby zbyt wolna także w grze.
    """
    big = max(96, int(size))
    rng = random.Random(3)
    offsets = [rng.uniform(0, 6.28) for _ in range(9)]
    lut = [0] * 256
    for index in range(256):
        radius = index / 255
        value = 0.0
        if 0.44 <= radius <= 1.0:
            t = (radius - 0.44) / 0.56
            bands = 0.55
            for band in range(9):
                bands += 0.5 / 9 * math.sin(t * 16 + band * 1.7 + offsets[band])
            gap = 1.0
            if 0.60 <= t <= 0.655:
                gap = 0.10
            if 0.34 <= t <= 0.36:
                gap = 0.32
            edge = min(1.0, (1.0 - t) * 7) * min(1.0, t * 9)
            value = bands * gap * edge
        lut[index] = int(max(0, min(255, value * 188)))
    radial = Image.radial_gradient("L").resize((big, big), Image.BICUBIC)
    # PIL normalizuje gradient po przekątnej (255 w rogach, 181 na krawędzi),
    # więc przeliczamy na promień 0..1 mierzony od środka — inaczej pierścień
    # jest ściśnięty w środku i wychodzi placek z prostymi krawędziami
    radial = radial.point(lambda value: min(255, int(value * 1.4142)))
    ring = radial.point(lut)
    opaque = ring.point(lambda value: min(255, int(value * 2.1)))
    # lód jest jasny niezależnie od grubości pasma — kolor niesie struktura alfa,
    # inaczej ciemne pasma czytały się jako czarne obrysy na jasnym tle
    bands_rgb = colorize(
        ring,
        [(0.0, (188, 176, 158)), (0.45, (232, 220, 198)), (1.0, (255, 250, 232))],
    ).convert("RGBA")
    # przezroczyste piksele muszą mieć kolor pierścienia, inaczej obrót i
    # skalowanie mieszają czerń i na krawędziach zostają ciemne obrysy
    filled = Image.alpha_composite(
        Image.new("RGBA", bands_rgb.size, (236, 224, 200, 255)), bands_rgb
    )
    filled.putalpha(opaque)
    bands_rgb = filled
    squashed = bands_rgb.resize((big, int(big * 0.30)), Image.LANCZOS)
    return squashed.rotate(math.degrees(tilt), resample=Image.BICUBIC, expand=True)


def saturn_hero(size: int = 760) -> Image.Image:
    """Saturn z pierścieniami: tył, planeta, przód, cienie i refrakcja."""
    planet_size = int(size * 0.42)
    planet = compose_planet(
        tex_saturn(1200), planet_size, PALETTE["saturn"]["glow"],
        light=(-0.58, -0.38), ambient=0.18, power=1.00, rim=0.45, atmo=0.20,
        spread=0.05, rim_width=0.018,
    )
    # pierścienie muszą wykraczać daleko poza tarczę (u Saturna ~2,3 promienia),
    # inaczej chowają się za planetą i widać tylko ich wewnętrzny skrawek
    rings = ring_system(int(planet_size * 2.35))
    angle = math.radians(-13)
    rings = rings.rotate(-13, resample=Image.BICUBIC, expand=True)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    cx = cy = size / 2
    ring_x = int(cx - rings.width / 2)
    ring_y = int(cy - rings.height / 2)

    # podział na część za i przed planetą robimy półpłaszczyzną obróconą razem
    # z pierścieniami — cięcie poziome zostawiało widoczne krawędzie
    reach = rings.width * 2.0
    direction = (math.cos(angle), math.sin(angle))
    normal = (-math.sin(angle), math.cos(angle))

    rcx, rcy = rings.width / 2, rings.height / 2

    def half_plane(sign: float) -> Image.Image:
        mask = Image.new("L", rings.size, 0)
        md = ImageDraw.Draw(mask)
        pts = [
            (rcx + direction[0] * reach, rcy + direction[1] * reach),
            (rcx - direction[0] * reach, rcy - direction[1] * reach),
            (rcx - direction[0] * reach + normal[0] * reach * sign,
             rcy - direction[1] * reach + normal[1] * reach * sign),
            (rcx + direction[0] * reach + normal[0] * reach * sign,
             rcy + direction[1] * reach + normal[1] * reach * sign),
        ]
        md.polygon(pts, fill=255)
        return mask

    back = rings.copy()
    back.putalpha(ImageChops.multiply(rings.getchannel("A"), half_plane(-1.0)))
    canvas.alpha_composite(back, (ring_x, ring_y))

    band = Image.new("RGBA", (planet_size, planet_size), (0, 0, 0, 0))
    bd = ImageDraw.Draw(band)
    bd.polygon(
        [(0, planet_size * 0.26), (planet_size, planet_size * 0.17),
         (planet_size, planet_size * 0.31), (0, planet_size * 0.42)],
        fill=(0, 0, 0, 120),
    )
    band = band.filter(ImageFilter.GaussianBlur(planet_size * 0.02))
    # pas cienia musi być przycięty do tarczy planety, inaczej maluje prostokąt
    band.putalpha(ImageChops.multiply(band.getchannel("A"), planet.getchannel("A")))
    shadowed = planet.copy()
    shadowed.alpha_composite(band)
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    layer.alpha_composite(shadowed, (int(cx - planet_size / 2), int(cy - planet_size / 2)))
    canvas = Image.alpha_composite(canvas, layer)

    front = rings.copy()
    front.putalpha(ImageChops.multiply(rings.getchannel("A"), half_plane(1.0)))
    canvas.alpha_composite(front, (ring_x, ring_y))
    return canvas


# --------------------------------------------------- obiekty egzotyczne ---

def galaxy_hero(size: int = 760) -> Image.Image:
    """Spiralna galaktyka: gorące jądro, cztery ramiona, pył i halo."""
    big = max(600, size * 2)
    centre = big / 2
    additive = Image.new("RGB", (big, big), (0, 0, 0))

    # halo: duża, miękka poświata w kształcie dysku
    halo = Image.new("RGB", (big, big), (0, 0, 0))
    hd = ImageDraw.Draw(halo)
    for step in range(6):
        t = step / 5
        rx = big * (0.20 + 0.26 * t)
        hd.ellipse([centre - rx, centre - rx * 0.55, centre + rx, centre + rx * 0.55],
                   fill=(int(26 * (1 - t) + 6), int(20 * (1 - t) + 4), int(46 * (1 - t) + 8)))
    additive = ImageChops.add(additive, halo.filter(ImageFilter.GaussianBlur(big * 0.06)))

    arms = 4
    rng = random.Random(7)
    for arm in range(arms):
        base_angle = arm * (2 * math.pi / arms)
        for index in range(3400):
            t = rng.random() ** 0.55
            radius = t * (big * 0.45)
            angle = base_angle + t * 3.1 + rng.gauss(0, 0.09) - 0.6
            wobble = rng.gauss(0, 0.06)
            x = centre + math.cos(angle + wobble) * radius
            y = centre + math.sin(angle + wobble) * radius * 0.58
            if t < 0.18:
                colour = (255, 238, 206)
                bright = rng.uniform(0.55, 1.0)
            elif t < 0.48:
                colour = (236, 198, 255) if rng.random() > 0.4 else (255, 214, 196)
                bright = rng.uniform(0.35, 0.85)
            else:
                colour = (172, 202, 255)
                bright = rng.uniform(0.22, 0.7)
            dot = max(0.7, (1.5 - t) * 1.9)
            pixel = tuple(min(255, int(c * bright)) for c in colour)
            ImageDraw.Draw(additive).ellipse(
                [x - dot, y - dot, x + dot, y + dot], fill=pixel
            )

    additive = ImageChops.add(additive, additive.filter(ImageFilter.GaussianBlur(big * 0.010)))

    # gładkie ramiona: szerokie, rozmyte smugi pod gwiazdami — bez nich
    # spirala czyta się jak rozsypane kropki, a nie struktura galaktyki
    arms_glow = Image.new("RGB", (big, big), (0, 0, 0))
    ag = ImageDraw.Draw(arms_glow)
    rng_arms = random.Random(8)
    for arm in range(arms):
        phase = rng_arms.uniform(-0.35, 0.35)
        twist = rng_arms.uniform(2.7, 3.5)
        reach = rng_arms.uniform(0.34, 0.46)
        points = []
        for step in range(70):
            t = step / 69
            radius = t * big * reach
            angle = (arm * (2 * math.pi / arms) + phase + t * twist - 0.6
                     + math.sin(t * 4 + arm) * 0.10)
            points.append((centre + math.cos(angle) * radius,
                           centre + math.sin(angle) * radius * 0.58))
        for width, tone in ((int(big * 0.030), (40, 30, 70)),
                            (int(big * 0.013), (90, 68, 126))):
            ag.line(points, fill=tone, width=width, joint="curve")
    arms_glow = arms_glow.filter(ImageFilter.GaussianBlur(big * 0.026))
    additive = ImageChops.add(additive, arms_glow)

    # jądro z rozbłyskiem
    core = Image.new("RGB", (big, big), (0, 0, 0))
    cd = ImageDraw.Draw(core)
    cd.ellipse([centre - big * 0.095, centre - big * 0.055,
                centre + big * 0.095, centre + big * 0.055], fill=(255, 248, 226))
    cd.ellipse([centre - big * 0.030, centre - big * 0.018,
                centre + big * 0.030, centre + big * 0.018], fill=(255, 255, 255))
    core = core.filter(ImageFilter.GaussianBlur(big * 0.022))
    additive = ImageChops.add(additive, core)

    # pasma pyłu
    dust = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    dd = ImageDraw.Draw(dust)
    for arm in range(arms):
        base_angle = arm * (2 * math.pi / arms) + 0.20
        points = []
        for step in range(110):
            t = step / 109
            radius = t * big * 0.41
            angle = base_angle + t * 3.1 - 0.6
            points.append((centre + math.cos(angle) * radius,
                           centre + math.sin(angle) * radius * 0.58))
        dd.line(points, fill=(5, 3, 12, 135), width=int(big * 0.010), joint="curve")
    dust = dust.filter(ImageFilter.GaussianBlur(big * 0.007))

    galaxy = Image.alpha_composite(additive.convert("RGBA"), dust)
    # jasne węzły formowania gwiazd
    knots = Image.new("RGB", (big, big), (0, 0, 0))
    kd = ImageDraw.Draw(knots)
    rng = random.Random(19)
    for _ in range(9):
        t = rng.uniform(0.18, 0.8)
        arm = rng.randrange(arms)
        angle = arm * (2 * math.pi / arms) + t * 3.1 - 0.6 + rng.gauss(0, 0.08)
        radius = t * big * 0.42
        x = centre + math.cos(angle) * radius
        y = centre + math.sin(angle) * radius * 0.58
        r = big * rng.uniform(0.012, 0.028)
        kd.ellipse([x - r, y - r, x + r, y + r], fill=(255, 170, 208))
    knots = knots.filter(ImageFilter.GaussianBlur(big * 0.012))
    galaxy = ImageChops.add(galaxy.convert("RGB"), knots).convert("RGBA")

    alpha = galaxy.convert("L").point(lambda value: min(255, int(value * 2.0)))
    galaxy.putalpha(alpha)
    return galaxy.resize((size, size), Image.LANCZOS)


def quasar_hero(size: int = 760) -> Image.Image:
    """Kwazar: gorące jądro, dysk akrecyjny i dwa skolimowane strumienie."""
    big = max(600, size * 2)
    centre = big / 2
    layer = Image.new("RGB", (big, big), (0, 0, 0))

    # halo
    halo = Image.new("RGB", (big, big), (0, 0, 0))
    ImageDraw.Draw(halo).ellipse(
        [centre - big * 0.24, centre - big * 0.24, centre + big * 0.24, centre + big * 0.24],
        fill=(70, 120, 210),
    )
    layer = ImageChops.add(layer, halo.filter(ImageFilter.GaussianBlur(big * 0.09)))

    # strumienie: stożki z węzłami, lekko turbulentne
    jets = Image.new("RGB", (big, big), (0, 0, 0))
    jd = ImageDraw.Draw(jets)
    rng = random.Random(23)
    for direction in (-1, 1):
        for step in range(70):
            t = step / 69
            length = big * (0.04 + 0.34 * t)
            # stożek: przy jądrze wąski, dalej rozszerza się i rozmywa
            width = big * (0.004 + 0.034 * t ** 1.7)
            drift = (math.sin(t * 6 + direction) * big * 0.016 * t
                     + math.sin(t * 21) * big * 0.004 * t)
            x = centre + drift
            y = centre + direction * length
            fade = (1 - t) ** 1.5
            colour = (int(150 * fade + 26), int(188 * fade + 30), int(240 * fade + 36))
            jd.ellipse([x - width, y - width * 0.55, x + width, y + width * 0.55], fill=colour)
        for _ in range(4):  # węzły w dżecie
            t = rng.uniform(0.15, 0.8)
            width = big * 0.014 * (1 - t)
            y = centre + direction * big * (0.05 + 0.44 * t)
            jd.ellipse([centre - width, y - width, centre + width, y + width],
                       fill=(210, 232, 255))
    layer = ImageChops.add(layer, jets.filter(ImageFilter.GaussianBlur(big * 0.012)))

    # dysk akrecyjny (elipsa w perspektywie)
    disk = Image.new("RGB", (big, big), (0, 0, 0))
    dd = ImageDraw.Draw(disk)
    for step in range(34):
        t = step / 33
        rx = big * (0.085 + 0.155 * t)
        ry = rx * 0.24
        heat = 255 - int(t * 120)
        dd.ellipse([centre - rx, centre - ry, centre + rx, centre + ry],
                   outline=(heat, int(heat * 0.82), int(heat * 0.60)),
                   width=max(1, int(big * 0.0032)))
    layer = ImageChops.add(layer, disk.filter(ImageFilter.GaussianBlur(big * 0.004)))

    # gorące jądro
    core = Image.new("RGB", (big, big), (0, 0, 0))
    cd = ImageDraw.Draw(core)
    cd.ellipse([centre - big * 0.045, centre - big * 0.045,
                centre + big * 0.045, centre + big * 0.045], fill=(255, 255, 255))
    layer = ImageChops.add(layer, core.filter(ImageFilter.GaussianBlur(big * 0.014)))


    canvas = layer.convert("RGBA")
    canvas.putalpha(layer.convert("L").point(lambda value: min(255, int(value * 1.5))))
    return canvas.resize((size, size), Image.LANCZOS)


def singularity_hero(size: int = 760) -> Image.Image:
    """Osobliwość: horyzont, pierścień fotonowy, dysk i soczewkowanie gwiazd."""
    big = max(600, size * 2)
    centre = big / 2
    canvas = Image.new("RGBA", (big, big), (0, 0, 0, 0))

    stars = starfield((big, big), 77, count=190, tint=(206, 214, 240))
    canvas = Image.alpha_composite(canvas, stars.convert("RGBA").point(lambda v: v)
                                   if False else stars.convert("RGBA"))
    canvas.putalpha(stars.convert("L").point(lambda value: min(255, int(value * 1.6))))

    # poświata za horyzontem
    haze = Image.new("RGB", (big, big), (0, 0, 0))
    ImageDraw.Draw(haze).ellipse(
        [centre - big * 0.22, centre - big * 0.22, centre + big * 0.22, centre + big * 0.22],
        fill=(150, 88, 30),
    )
    haze = haze.filter(ImageFilter.GaussianBlur(big * 0.09))

    # dysk akrecyjny z gradientem temperatury
    disk = Image.new("RGB", (big, big), (0, 0, 0))
    dd = ImageDraw.Draw(disk)
    for step in range(44):
        t = step / 43
        rx = big * (0.115 + 0.215 * t)
        ry = rx * 0.20
        heat = int(255 * (1 - t * 0.72))
        dd.ellipse([centre - rx, centre - ry, centre + rx, centre + ry],
                   outline=(min(255, heat + 20), int(heat * 0.74), int(heat * 0.36)),
                   width=max(1, int(big * 0.0034)))
    disk = disk.filter(ImageFilter.GaussianBlur(big * 0.005))
    layer = ImageChops.add(haze, disk)

    # łuki soczewkowania: jasne nad i pod horyzontem, wygasające
    for scale, strength in ((0.255, 1.0), (0.30, 0.65), (0.36, 0.38), (0.42, 0.2)):
        arcs = Image.new("RGB", (big, big), (0, 0, 0))
        ad = ImageDraw.Draw(arcs)
        width = max(1, int(big * 0.0035))
        ad.arc([centre - big * scale, centre - big * scale,
                centre + big * scale, centre + big * scale], 200, 340,
               fill=(int(255 * strength), int(206 * strength), int(140 * strength)),
               width=width)
        ad.arc([centre - big * scale, centre - big * scale,
                centre + big * scale, centre + big * scale], 20, 160,
               fill=(int(190 * strength), int(120 * strength), int(64 * strength)),
               width=width)
        arcs = arcs.filter(ImageFilter.GaussianBlur(big * 0.004))
        layer = ImageChops.add(layer, arcs)

    # smugi gwiazd zniekształcone grawitacyjnie
    rng = random.Random(78)
    streaks = Image.new("RGB", (big, big), (0, 0, 0))
    sd = ImageDraw.Draw(streaks)
    for _ in range(70):
        angle = rng.uniform(0, 2 * math.pi)
        radius = rng.uniform(big * 0.24, big * 0.46)
        tangent = angle + math.pi / 2
        length = rng.uniform(big * 0.01, big * 0.05)
        x = centre + math.cos(angle) * radius
        y = centre + math.sin(angle) * radius * 0.9
        sd.line([x, y, x + math.cos(tangent) * length, y + math.sin(tangent) * length],
                fill=(120, 132, 168), width=1)
    layer = ImageChops.add(layer, streaks.filter(ImageFilter.GaussianBlur(0.7)))

    # horyzont zdarzeń
    horizon = Image.new("L", (big, big), 0)
    ImageDraw.Draw(horizon).ellipse(
        [centre - big * 0.135, centre - big * 0.135,
         centre + big * 0.135, centre + big * 0.135], fill=255,
    )
    layer = Image.composite(Image.new("RGB", (big, big), (0, 0, 0)), layer, horizon)

    # pierścień fotonowy
    photon = Image.new("RGB", (big, big), (0, 0, 0))
    ImageDraw.Draw(photon).ellipse(
        [centre - big * 0.142, centre - big * 0.142,
         centre + big * 0.142, centre + big * 0.142],
        outline=(255, 238, 196), width=max(2, int(big * 0.0035)),
    )
    layer = ImageChops.add(layer, photon.filter(ImageFilter.GaussianBlur(big * 0.0025)))

    canvas = canvas.convert("RGB")
    canvas = ImageChops.add(canvas, layer)
    canvas = canvas.convert("RGBA")
    alpha = canvas.convert("L").point(lambda value: min(255, int(value * 1.8)))
    canvas.putalpha(alpha)
    return canvas.resize((size, size), Image.LANCZOS)


def void_hero(size: int = 760) -> Image.Image:
    """Pustka: prawie niewidoczny obiekt — tylko zimna krawędź i ślady."""

    planet = compose_planet(
        tex_void(1100), size, PALETTE["void"]["glow"],
        light=(-0.30, -0.66), ambient=0.025, power=1.9, rim=0.30,
        atmo=0.10, spread=0.11, limb=0.86, rim_width=0.007,
    )
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    # bardzo daleka, ledwo widoczna poświata wokół obiektu
    halo = atmosphere(size, (60, 140, 106), 0.42, 0.18, inner=1.02)
    canvas = Image.alpha_composite(canvas, halo)
    canvas = Image.alpha_composite(canvas, planet)

    # sam pył: żadnych pierścieni — Pustka nie może wyglądać jak Saturn
    draw = ImageDraw.Draw(canvas)
    rng = random.Random(92)
    for _ in range(16):
        x = rng.uniform(size * 0.1, size * 0.9)
        y = rng.uniform(size * 0.1, size * 0.9)
        alpha = rng.randint(30, 90)
        draw.point((x, y), fill=(170, 230, 200, alpha))
    return soften_edge(canvas, 1.4)


def dream_hero(size: int = 760) -> Image.Image:
    """Sen: pastelowa kula z mgłami, świecącymi orbs i delikatnym światłem."""
    planet = compose_planet(
        tex_dream(1400), size, PALETTE["dream"]["glow"],
        light=(-0.38, -0.54), ambient=0.20, power=0.95, rim=0.65,
        atmo=0.75, spread=0.15, limb=0.40, rim_width=0.020,
    )
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas = Image.alpha_composite(canvas, atmosphere(size, (238, 196, 246), 0.26, 0.35))

    # mgły przechodzące przez kulę (przycięte do jej obrysu)
    circle = Image.new("L", (size, size), 0)
    ImageDraw.Draw(circle).ellipse([0, 0, size - 1, size - 1], fill=255)
    veils = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    vd = ImageDraw.Draw(veils)
    rng = random.Random(31)
    for _ in range(4):
        y = rng.uniform(size * 0.25, size * 0.75)
        points = [(0, y)]
        for step in range(1, 8):
            points.append((size * step / 7, y + math.sin(step * 1.7) * size * 0.05))
        vd.line(points, fill=(255, 226, 250, rng.randint(30, 60)),
                width=int(size * rng.uniform(0.02, 0.05)), joint="curve")
    veils = veils.filter(ImageFilter.GaussianBlur(size * 0.02))
    veils.putalpha(ImageChops.multiply(veils.getchannel("A"), circle))
    canvas = Image.alpha_composite(canvas, veils)
    canvas = Image.alpha_composite(canvas, planet)

    # świecące orbs wokół
    orbs = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    od = ImageDraw.Draw(orbs)
    for _ in range(6):
        angle = rng.uniform(0, 2 * math.pi)
        radius = size * rng.uniform(0.40, 0.50)
        x = size / 2 + math.cos(angle) * radius
        y = size / 2 + math.sin(angle) * radius * 0.9
        r = size * rng.uniform(0.010, 0.022)
        od.ellipse([x - r * 3, y - r * 3, x + r * 3, y + r * 3],
                   fill=(250, 214, 246, 40))
        od.ellipse([x - r, y - r, x + r, y + r], fill=(255, 244, 255, 220))
    orbs = orbs.filter(ImageFilter.GaussianBlur(size * 0.004))
    canvas = Image.alpha_composite(canvas, orbs)
    return soften_edge(canvas, 1.0)


def aurum_hero(size: int = 760) -> Image.Image:
    """Aurumfall: roztrzaskany złoty rdzeń, grube świecące obręcze i deszcz złota.

    Sylwetka jest celowo niekolista: wyłamany fragment rdzenia, grube obręcze
    oraz płyty złotaj materii unoszące się wokół — świat musi być rozpoznawalny
    jako Aurumfall, a nie jako „żółta planeta z obrączką”.
    """
    big = size * 2
    canvas = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    centre = big / 2
    rng = random.Random(1212)

    core_size = int(big * 0.52)
    core = compose_planet(
        tex_aurum(1400), core_size, PALETTE["aurum"]["glow"],
        light=(-0.50, -0.55), ambient=0.10, power=1.22, rim=1.05,
        atmo=0.60, spread=0.12, highlight=0.30, limb=0.42, rim_width=0.022,
    )

    # --- wyrwany fragment: poszarpana krawędź, nie równy plaster ---
    bite = []
    for step in range(6):
        angle = math.radians(-102 + step * 15)
        radius = core_size * rng.uniform(0.28, 0.48)
        bite.append((centre + math.cos(angle) * radius,
                     centre + math.sin(angle) * radius))
    bite.append((centre + math.cos(math.radians(-62)) * core_size * 0.95,
                 centre + math.sin(math.radians(-62)) * core_size * 0.95))
    keeper = Image.new("L", core.size, 255)
    ImageDraw.Draw(keeper).polygon(
        [(x - (centre - core_size / 2), y - (centre - core_size / 2)) for x, y in bite],
        fill=0,
    )
    core.putalpha(ImageChops.multiply(core.getchannel("A"), keeper))

    core_layer = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    core_layer.alpha_composite(core, (int(centre - core_size / 2),
                                      int(centre - core_size / 2)))
    # żarzy się tylko sama krawędź wyrwy — wypełnienie wielokąta dawało
    # półprzezroczysty stożek wystający poza obrys planety
    core_mask = Image.new("L", (big, big), 0)
    core_mask.paste(core.getchannel("A"),
                    (int(centre - core_size / 2), int(centre - core_size / 2)))
    fracture = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fracture)
    fd.line(bite[:-1], fill=(255, 196, 96, 235),
            width=max(3, int(big * 0.009)), joint="curve")
    fd.line(bite[:-1], fill=(255, 250, 226, 240),
            width=max(1, int(big * 0.0025)), joint="curve")
    fracture.putalpha(ImageChops.multiply(
        fracture.filter(ImageFilter.GaussianBlur(big * 0.003)).getchannel("A"),
        core_mask,
    ))
    core_layer = Image.alpha_composite(core_layer, fracture)

    # mocniejsze przejście światła i cienia: kula nie może wyglądać jak żółta kula
    shade = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(shade).ellipse(
        [centre - core_size * 0.20, centre - core_size * 0.10,
         centre + core_size * 0.95, centre + core_size * 0.90],
        fill=(4, 2, 0, 190),
    )
    shade = shade.filter(ImageFilter.GaussianBlur(core_size * 0.16))
    shade.putalpha(ImageChops.multiply(shade.getchannel("A"), core_mask))
    core_layer = Image.alpha_composite(core_layer, shade)

    # --- grube, świecące obręcze ---
    def ring_band(radius: float, thickness: int, tilt: float) -> Image.Image:
        layer = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        box = [centre - radius, centre - radius * 0.30,
               centre + radius, centre + radius * 0.30]
        d = ImageDraw.Draw(layer)
        d.ellipse(box, outline=(255, 208, 122, 200), width=thickness)
        d.ellipse(box, outline=(255, 244, 198, 170), width=max(2, thickness // 3))
        layer = layer.rotate(tilt, resample=Image.BICUBIC, center=(centre, centre))
        bloom = layer.filter(ImageFilter.GaussianBlur(big * 0.014)).point(
            lambda value: min(255, int(value * 1.5))
        )
        return Image.alpha_composite(bloom, layer)

    bands = [ring_band(big * r, max(3, int(big * t)), tilt)
             for r, t, tilt in ((0.315, 0.012, -11), (0.375, 0.020, 6),
                                (0.435, 0.009, -19))]
    whole_rings = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    for band in bands:
        whole_rings = Image.alpha_composite(whole_rings, band)

    # przednia połowa obręczy przechodzi przed rdzeniem — daje głębię
    near = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(mask).polygon(
        [(0, centre + big * 0.02), (big, centre + big * 0.02),
         (big, big), (0, big)], fill=255
    )
    for band in bands:
        sliced = band.copy()
        sliced.putalpha(ImageChops.multiply(band.getchannel("A"), mask))
        near = Image.alpha_composite(near, sliced)

    # --- roztrzaskane płyty złotej materii ---
    def plate(pw: int, ph: int, tilt: float) -> Image.Image:
        ms = Image.new("L", (pw, ph), 0)
        md = ImageDraw.Draw(ms)
        j = lambda: rng.uniform(0.04, 0.20)
        pts = [(pw * j(), ph * j()),
               (pw * (1 - j() * 0.5), ph * j() * 0.7),
               (pw * (1 - j() * 0.8), ph * (1 - j() * 0.5)),
               (pw * j() * 0.9, ph * (1 - j()))]
        md.polygon(pts, fill=255)
        grad = Image.linear_gradient("L").resize((pw, ph)).rotate(
            rng.uniform(-40, 40), resample=Image.BILINEAR
        )
        fill = colorize(grad, [(0.0, (10, 6, 0)), (0.34, (48, 28, 3)),
                               (0.62, (104, 64, 9)), (0.86, (176, 118, 30)),
                               (1.0, (236, 198, 120))])
        # grubość bryły: ciemny bok pod powierzchnią, inaczej płyta to płaski karton
        depth = max(2, int(ph * 0.14))
        out = Image.new("RGBA", (pw, ph + depth), (0, 0, 0, 0))
        side = Image.new("RGBA", (pw, ph + depth), (0, 0, 0, 0))
        ImageDraw.Draw(side).polygon([(x, y + depth) for x, y in pts],
                                     fill=(58, 34, 4, 255))
        out = Image.alpha_composite(out, side)
        face = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
        face.paste(fill, (0, 0), ms)
        out.alpha_composite(face, (0, 0))
        # tylko oświetlona krawędź świeci — pełna obwódka robiła z płyt płaskie karty
        rim = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
        rd = ImageDraw.Draw(rim)
        rd.line([pts[0], pts[1], pts[2]], fill=(255, 236, 176, 190),
                width=max(1, int(pw * 0.016)), joint="curve")
        rim = rim.filter(ImageFilter.GaussianBlur(pw * 0.008))
        out.alpha_composite(rim, (0, 0))
        return out.rotate(tilt, resample=Image.BICUBIC, expand=True)

    def scatter(count: int, radius: tuple[float, float], sizes: tuple[float, float],
                start_angle: float, span: float) -> Image.Image:
        """Gruzy na orbicie: leżą w pasie, więc czytają się jak rozbita obręcz."""
        layer = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        for index in range(count):
            angle = start_angle + span * (index / max(1, count - 1)) + rng.uniform(-0.10, 0.10)
            dist = big * rng.uniform(*radius)
            pw = int(big * rng.uniform(*sizes))
            piece = plate(pw, int(pw * rng.uniform(0.26, 0.62)), rng.uniform(-42, 42))
            layer.alpha_composite(
                piece,
                (int(centre + math.cos(angle) * dist - piece.width / 2),
                 int(centre + math.sin(angle) * dist * 0.52 - piece.height / 2)),
            )
        return layer

    far_plates = scatter(9, (0.26, 0.38), (0.05, 0.10), -2.7, 5.4)
    near_plates = scatter(6, (0.36, 0.47), (0.09, 0.17), -1.5, 3.2)

    # --- rozżarzone pęknięcia na skorupie rdzenia ---
    veins = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    vd = ImageDraw.Draw(veins)
    # pęknięcia idą w jednym kierunku jak w rozpadającej się skorupie;
    # losowe zawracanie dawało zawijasy w stylu „bazgrołów w zeszycie”
    for _ in range(9):
        angle = rng.uniform(0, 2 * math.pi)
        radius = core_size * rng.uniform(0.06, 0.20)
        x = centre + math.cos(angle) * radius
        y = centre + math.sin(angle) * radius
        heading = angle + rng.uniform(-0.5, 0.5)
        points = [(x, y)]
        for _step in range(rng.randint(4, 8)):
            heading += rng.uniform(-0.28, 0.28)
            x += math.cos(heading) * core_size * rng.uniform(0.03, 0.07)
            y += math.sin(heading) * core_size * rng.uniform(0.03, 0.07)
            points.append((x, y))
        vd.line(points, fill=(255, 232, 160, rng.randint(70, 150)),
                width=max(1, int(core_size * 0.005)), joint="curve")
    veins = veins.filter(ImageFilter.GaussianBlur(core_size * 0.004))
    core_mask = Image.new("L", (big, big), 0)
    core_mask.paste(core.getchannel("A"),
                    (int(centre - core_size / 2), int(centre - core_size / 2)))
    veins.putalpha(ImageChops.multiply(veins.getchannel("A"), core_mask))
    core_layer = Image.alpha_composite(core_layer, veins)

    # --- deszcz złota ---
    dust = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    dd = ImageDraw.Draw(dust)
    for _ in range(240):
        x = rng.uniform(big * 0.06, big * 0.94)
        y = rng.uniform(big * 0.04, big * 0.96)
        length = big * rng.uniform(0.006, 0.055)
        dd.line([x, y, x - length * 0.22, y + length],
                fill=(255, 224, 150, rng.randint(70, 200)),
                width=1 if rng.random() > 0.25 else 2)
    for _ in range(90):
        x = rng.uniform(big * 0.05, big * 0.95)
        y = rng.uniform(big * 0.05, big * 0.95)
        r = rng.uniform(1.0, 3.0)
        dd.ellipse([x - r, y - r, x + r, y + r],
                   fill=(255, 240, 190, rng.randint(120, 245)))
    dust = dust.filter(ImageFilter.GaussianBlur(big * 0.0015))

    canvas = Image.alpha_composite(canvas, far_plates)
    canvas = Image.alpha_composite(canvas, whole_rings)
    canvas = Image.alpha_composite(canvas, core_layer)
    canvas = Image.alpha_composite(canvas, near)
    canvas = Image.alpha_composite(canvas, near_plates)
    canvas = Image.alpha_composite(canvas, dust)
    return soften_edge(canvas, 2.0).resize((size, size), Image.LANCZOS)


# ------------------------------------------------------ bohaterowie ---

def hero(world_id: str, size: int = 760) -> Image.Image:
    """Główny obiekt świata jako RGBA (do banerów, cinematiców i arkuszy)."""
    if world_id == "earth":
        return compose_planet(tex_earth(1500), size, PALETTE["earth"]["glow"],
                              light=(-0.52, -0.46), ambient=0.10, power=1.10,
                              rim=0.55, atmo=0.80, spread=0.13, highlight=0.12,
                              limb=0.50, rim_width=0.014)
    if world_id == "moon":
        return compose_planet(tex_moon(1500), size, PALETTE["moon"]["glow"],
                              light=(-0.42, -0.58), ambient=0.06, power=1.38,
                              rim=0.38, atmo=0.08, spread=0.04, limb=0.75,
                              rim_width=0.010)
    if world_id == "mars":
        return compose_planet(tex_mars(1500), size, PALETTE["mars"]["glow"],
                              light=(-0.52, -0.46), ambient=0.08, power=1.22,
                              rim=0.42, atmo=0.45, spread=0.10, limb=0.60,
                              rim_width=0.012)
    if world_id == "saturn":
        return saturn_hero(size)
    if world_id == "galaxy":
        return galaxy_hero(size)
    if world_id == "quasar":
        return quasar_hero(size)
    if world_id == "void":
        return void_hero(size)
    if world_id == "singularity":
        return singularity_hero(size)
    if world_id == "dream":
        return dream_hero(size)
    if world_id == "aurum":
        return aurum_hero(size)
    raise KeyError(world_id)


# --------------------------------------------------------------- tła ---

def background(world_id: str, size: tuple[int, int] = (1600, 900)) -> Image.Image:
    """Tło świata: gradient + mgławice + gwiazdy + akcent charakterystyczny."""
    width, height = size
    deep = PALETTE[world_id]["deep"]
    glow = PALETTE[world_id]["glow"]
    neb = PALETTE[world_id]["neb"]

    base = Image.new("RGB", size, deep)
    grad = Image.new("L", (1, height))
    gp = grad.load()
    for y in range(height):
        gp[0, y] = int(255 * (0.55 + 0.45 * (1 - y / max(1, height - 1))))
    gradient = grad.resize(size, Image.BILINEAR)
    tint = colorize(gradient, [(0.0, tuple(int(c * 0.35) for c in neb)),
                               (0.55, deep),
                               (1.0, tuple(min(255, int(c * 1.15 + 6)) for c in deep))])
    base = Image.blend(base, tint, 0.85)

    # jedno duże, miękkie pasmo mgławicy zamiast „zupy chmur”: tło ma być
    # głęboką przestrzenią z akcentem, nie jednolitą mgłą w innym kolorze
    clouds = nebula_layer(size, hash(world_id) % 9999, [deep, neb, glow, (255, 255, 255)],
                          scale=10, octaves=4, density=0.12, blur=7)
    base = Image.alpha_composite(base.convert("RGBA"), clouds).convert("RGB")

    stars = starfield(size, hash(world_id) % 5000 + 3,
                      count=420 if world_id not in ("void", "moon") else 200,
                      spread=0.9)
    base = ImageChops.add(base, stars)
    bright = starfield(size, hash(world_id) % 4000 + 11,
                       count=18 if world_id != "void" else 6, tint=(240, 246, 255))
    base = ImageChops.add(base, bright)

    if world_id == "earth":
        # daleka galaktyka i błękitna poświata atmosfery u dołu kadru
        far = galaxy_hero(360).rotate(-12, expand=False)
        far.putalpha(far.getchannel("A").point(lambda v: int(v * 0.35)))
        layer = Image.new("RGBA", size, (0, 0, 0, 0))
        layer.alpha_composite(far, (int(width * 0.62), int(height * 0.08)))
        base = Image.alpha_composite(base.convert("RGBA"), layer).convert("RGB")
        glow_band = Image.new("RGB", size, (0, 0, 0))
        ImageDraw.Draw(glow_band).ellipse(
            [-width * 0.2, height * 0.72, width * 1.2, height * 1.5],
            fill=(18, 44, 92),
        )
        base = ImageChops.add(base, glow_band.filter(ImageFilter.GaussianBlur(height * 0.12)))
    elif world_id == "moon":
        mist = Image.new("RGB", size, (0, 0, 0))
        ImageDraw.Draw(mist).ellipse(
            [-width * 0.3, height * 0.66, width * 1.3, height * 1.4],
            fill=(26, 30, 40),
        )
        base = ImageChops.add(base, mist.filter(ImageFilter.GaussianBlur(height * 0.10)))
    elif world_id == "mars":
        bands = Image.new("RGBA", size, (0, 0, 0, 0))
        bd = ImageDraw.Draw(bands)
        rng = random.Random(31)
        for _ in range(9):
            y = rng.uniform(0, height)
            bd.ellipse([-width * 0.2, y, width * 1.2, y + rng.uniform(26, 90)],
                       fill=(168, 74, 36, 42))
        base = Image.alpha_composite(
            base.convert("RGBA"), bands.filter(ImageFilter.GaussianBlur(22))
        ).convert("RGB")
        horizon = Image.new("RGB", size, (0, 0, 0))
        ImageDraw.Draw(horizon).ellipse(
            [-width * 0.2, height * 0.74, width * 1.2, height * 1.5],
            fill=(96, 32, 12),
        )
        base = ImageChops.add(base, horizon.filter(ImageFilter.GaussianBlur(height * 0.13)))
    elif world_id == "galaxy":
        arm = galaxy_hero(520).rotate(16, expand=False)
        arm.putalpha(arm.getchannel("A").point(lambda v: int(v * 0.60)))
        layer = Image.new("RGBA", size, (0, 0, 0, 0))
        layer.alpha_composite(arm, (int(width * 0.50), int(height * 0.10)))
        base = Image.alpha_composite(base.convert("RGBA"), layer).convert("RGB")
    elif world_id == "saturn":
        ring_bg = Image.new("RGBA", size, (0, 0, 0, 0))
        rd = ImageDraw.Draw(ring_bg)
        for step in range(3):
            rx = width * (0.42 + step * 0.06)
            rd.arc([width * 0.55 - rx, height * 0.52 - rx * 0.30,
                    width * 0.55 + rx, height * 0.52 + rx * 0.30],
                   196, 344, fill=(196, 176, 140, 60 - step * 14), width=2)
        base = Image.alpha_composite(
            base.convert("RGBA"), ring_bg.filter(ImageFilter.GaussianBlur(2.5))
        ).convert("RGB")
    elif world_id == "quasar":
        flare = Image.new("RGB", size, (0, 0, 0))
        fd = ImageDraw.Draw(flare)
        fd.line([width * 0.74, 0, width * 0.74, height], fill=(58, 108, 190),
                width=max(2, width // 360))
        fd.ellipse([width * 0.72, height * 0.44, width * 0.76, height * 0.52],
                   fill=(180, 216, 255))
        base = ImageChops.add(base, flare.filter(ImageFilter.GaussianBlur(14)))
    elif world_id == "singularity":
        rings = Image.new("RGB", size, (0, 0, 0))
        rd = ImageDraw.Draw(rings)
        for step in range(4):
            r = width * (0.16 + step * 0.075)
            rd.arc([width * 0.74 - r, height * 0.50 - r * 0.52,
                    width * 0.74 + r, height * 0.50 + r * 0.52],
                   192, 348, fill=(150, 92, 30), width=2)
            rd.arc([width * 0.74 - r, height * 0.50 - r * 0.52,
                    width * 0.74 + r, height * 0.50 + r * 0.52],
                   12, 168, fill=(96, 58, 20), width=1)
        base = ImageChops.add(base, rings.filter(ImageFilter.GaussianBlur(4)))
    elif world_id == "void":
        base = base.point(lambda value: int(value * 0.45))
        rim = Image.new("RGB", size, (0, 0, 0))
        ImageDraw.Draw(rim).ellipse(
            [-width * 0.3, height * 0.86, width * 1.3, height * 1.5],
            fill=(14, 42, 32),
        )
        base = ImageChops.add(base, rim.filter(ImageFilter.GaussianBlur(height * 0.09)))
    elif world_id == "dream":
        orbs = Image.new("RGB", size, (0, 0, 0))
        od = ImageDraw.Draw(orbs)
        rng = random.Random(41)
        for _ in range(16):
            x, y = rng.uniform(0, width), rng.uniform(0, height)
            r = rng.uniform(14, 48)
            od.ellipse([x - r, y - r, x + r, y + r], fill=(116, 76, 138))
        base = ImageChops.add(base, orbs.filter(ImageFilter.GaussianBlur(28)))
    elif world_id == "aurum":
        dust = Image.new("RGB", size, (0, 0, 0))
        dd = ImageDraw.Draw(dust)
        rng = random.Random(51)
        for _ in range(300):
            x, y = rng.uniform(0, width), rng.uniform(0, height)
            r = rng.uniform(0.6, 2.6)
            dd.ellipse([x - r, y - r, x + r, y + r], fill=(168, 118, 34))
        base = ImageChops.add(base, dust.filter(ImageFilter.GaussianBlur(4)))
        streams = Image.new("RGB", size, (0, 0, 0))
        sd = ImageDraw.Draw(streams)
        for index in range(5):
            y = height * (0.18 + index * 0.16)
            sd.line([-40, y, width + 40, y + height * 0.16],
                    fill=(72, 48, 12), width=int(height * 0.03))
        base = ImageChops.add(base, streams.filter(ImageFilter.GaussianBlur(height * 0.05)))

    return vignette(base, 0.58)


# ----------------------------------------------------------- typografia ---

def _font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / name), size)


def draw_tracked(
    draw: ImageDraw.ImageDraw, xy: tuple[float, float], text: str,
    font: ImageFont.FreeTypeFont, fill, tracking: float = 1.0,
) -> float:
    """Tekst z rozstrzeleniem liter (jak nagłówki w grze)."""
    x, y = xy
    for char in text:
        draw.text((x, y), char, font=font, fill=fill)
        x += font.getlength(char) + tracking
    return x


# ---------------------------------------------------------------- baner ---

def rounded_mask(size: tuple[int, int], radius: int) -> Image.Image:
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, size[0] - 1, size[1] - 1],
                                           radius=radius, fill=255)
    return mask


def banner(world_id: str, width: int = 900, height: int = 250, hover: bool = False) -> Image.Image:
    """Karta odkrycia świata: obiekt 3D, nazwa, mnożnik, status."""
    info = WORLD_INFO[world_id]
    glow = PALETTE[world_id]["glow"]
    radius = max(14, height // 11)

    card = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    bg = Image.new("RGB", (width, height), (10, 15, 26))
    grad = Image.new("L", (1, height))
    gp = grad.load()
    for y in range(height):
        gp[0, y] = int(255 * (y / max(1, height - 1)))
    tone = colorize(grad.resize((width, height), Image.BILINEAR),
                    [(0.0, (26, 40, 62)), (1.0, (9, 16, 27))])
    bg = Image.blend(bg, tone, 0.9)
    stars = starfield((width, height), hash(world_id) % 900 + 5, count=60,
                      tint=(176, 202, 238))
    bg = ImageChops.add(bg, stars.point(lambda v: int(v * 0.5)))
    halo = Image.new("RGB", (width, height), (0, 0, 0))
    ImageDraw.Draw(halo).ellipse(
        [width * (0.60 if not hover else 0.56), -height * 0.30,
         width * 1.20, height * 1.30],
        fill=tuple(int(c * (0.40 if hover else 0.28)) for c in glow),
    )
    bg = ImageChops.add(bg, halo.filter(ImageFilter.GaussianBlur(height * 0.15)))
    card.paste(bg, (0, 0), rounded_mask((width, height), radius))

    # obiekt: lekko wystaje poza kadr karty (efekt głębi)
    art = hero(world_id, size=int(height * 0.98))
    shadow = Image.new("RGBA", art.size, (0, 0, 0, 0))
    shadow.putalpha(art.getchannel("A").point(lambda v: int(v * 0.5)))
    art_x = int(width - art.width - int(height * 0.02))
    art_y = int(height * 0.5 - art.height * 0.5 - height * 0.04)
    card.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(height * 0.03)),
                         (art_x + int(height * 0.02), art_y + int(height * 0.04)))
    card.alpha_composite(art, (art_x, art_y))

    draw = ImageDraw.Draw(card)
    border = (255, 214, 128) if hover else (58, 84, 120)
    draw.rounded_rectangle([0, 0, width - 1, height - 1], radius=radius,
                           outline=border, width=2 if hover else 1)
    draw.line([radius, 1, width - radius, 1],
              fill=(255, 214, 128) if hover else (72, 102, 144), width=1)

    kicker = _font("IBMPlexMono-SemiBold.ttf", max(10, int(height * 0.050)))
    name = _font("InterDisplay-Bold.ttf", max(26, int(height * 0.175)))
    desc = _font("Inter-Regular.ttf", max(11, int(height * 0.060)))
    chip = _font("Inter-SemiBold.ttf", max(10, int(height * 0.054)))

    pad = int(height * 0.085)
    draw.text((pad, int(height * 0.125)), f"ŚWIAT {WORLD_ORDER.index(world_id) + 1:02d}",
              font=kicker, fill=(232, 196, 116))
    draw_tracked(draw, (pad - 1, int(height * 0.205)), info["pl"].upper(),
                 name, (246, 240, 228), tracking=1.2)
    draw.text((pad, int(height * 0.525)), info["desc"], font=desc, fill=(148, 166, 190))

    label = f"dochód {info['mult']}"
    tw = chip.getlength(label)
    cap_h = int(height * 0.125)
    cap_w = int(tw + height * 0.095)
    cap_y = int(height * 0.70)
    draw.rounded_rectangle([pad, cap_y, pad + cap_w, cap_y + cap_h],
                           radius=cap_h // 2, fill=(255, 232, 168),
                           outline=(255, 244, 206), width=1)
    draw.text((pad + cap_w / 2, cap_y + cap_h / 2), label, font=chip,
              fill=(38, 26, 4), anchor="mm")

    unlocked = world_id in ("earth", "moon", "mars")
    status = "ODBLOKOWANA" if unlocked else "DO KUPIENIA"
    draw.text((pad + cap_w + int(height * 0.045), cap_y + cap_h / 2), status,
              font=kicker, fill=(120, 220, 170) if unlocked else (140, 168, 200),
              anchor="lm")
    return card


# ------------------------------------------------------------- cinematic ---

def _letterbox(image: Image.Image, strength: int = 54) -> Image.Image:
    """Kinowe pasy góra/dół — domykają kadr bez zasłaniania treści."""
    width, height = image.size
    layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    draw.rectangle([0, 0, width, height * 0.055], fill=(0, 0, 0, strength))
    draw.rectangle([0, height * 0.945, width, height], fill=(0, 0, 0, strength))
    return Image.alpha_composite(image.convert("RGBA"), layer).convert("RGB")


def cinematic_reveal(world_id: str, size: tuple[int, int] = (1280, 720)) -> Image.Image:
    """Kulminacyjna klatka odkrycia: obiekt, energia, nazwa i komunikat."""
    width, height = size
    info = WORLD_INFO[world_id]
    glow = PALETTE[world_id]["glow"]
    # Aurumfall ma bardzo jasną poświatę, więc jego tło musi być ciemniejsze
    # i przygaszone — inaczej cała klatka robi się beżową mgłą
    bg_mul = 0.22 if world_id == "aurum" else 0.50
    scene = background(world_id, size).point(lambda v: int(v * bg_mul))

    # Pustka odsłania się z niemal całkowitej ciemności, więc jej poświata
    # jest znacznie słabsza niż u pozostałych światów
    strength = 0.18 if world_id == "void" else (0.36 if world_id == "singularity" else 0.60)
    if world_id == "aurum":
        strength = 0.22
    flare = Image.new("RGB", size, (0, 0, 0))
    ImageDraw.Draw(flare).ellipse(
        [width * 0.28, height * 0.02, width * 1.10, height * 1.10],
        fill=tuple(int(c * strength) for c in glow),
    )
    scene = ImageChops.add(scene, flare.filter(ImageFilter.GaussianBlur(height * 0.20)))

    art = hero(world_id, size=int(height * 0.76))
    art_x = int(width * 0.585)
    art_y = int(height * 0.50 - art.height * 0.50)
    scene_rgba = scene.convert("RGBA")
    shadow = Image.new("RGBA", art.size, (0, 0, 0, 0))
    shadow.putalpha(art.getchannel("A").point(lambda v: int(v * 0.55)))
    scene_rgba.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(28)),
                               (art_x + 20, art_y + 30))
    scene_rgba.alpha_composite(art, (art_x, art_y))

    draw = ImageDraw.Draw(scene_rgba)
    cx, cy = art_x + art.width * 0.50, art_y + art.height * 0.50
    # fala energii rozchodząca się od obiektu — jasna i miękka; ciemny kolor
    # na jasnym tle czytał się jako czarne obrysy wokół obiektu
    wave = Image.new("RGBA", size, (0, 0, 0, 0))
    wd = ImageDraw.Draw(wave)
    tint = tuple(int(c * 0.30 + 226 * 0.70) for c in glow)
    for step, alpha in enumerate((80, 52, 30, 18)):
        r = art.width * (0.58 + step * 0.075)
        wd.ellipse([cx - r, cy - r * 0.46, cx + r, cy + r * 0.46],
                   outline=tint + (alpha,), width=2)
    scene_rgba = Image.alpha_composite(
        scene_rgba, wave.filter(ImageFilter.GaussianBlur(1.8))
    )
    draw = ImageDraw.Draw(scene_rgba)
    rng = random.Random(hash(world_id) % 9000)
    for _ in range(120):
        angle = rng.uniform(0, 2 * math.pi)
        radius = art.width * rng.uniform(0.58, 0.92)
        x = cx + math.cos(angle) * radius
        y = cy + math.sin(angle) * radius * 0.52
        r = rng.uniform(0.8, 2.4)
        draw.ellipse([x - r, y - r, x + r, y + r],
                     fill=tuple(glow) + (rng.randint(60, 210),))

    kicker = _font("IBMPlexMono-SemiBold.ttf", 15)
    big = _font("InterDisplay-Bold.ttf", 76)
    sub = _font("Inter-Regular.ttf", 18)
    chip_font = _font("Inter-SemiBold.ttf", 15)

    draw.text((width * 0.058, height * 0.255), "O D K R Y C I E", font=kicker,
              fill=(232, 196, 116))
    draw_tracked(draw, (width * 0.054, height * 0.315), info["pl"].upper(), big,
                 (250, 244, 232), tracking=2.0)
    draw.text((width * 0.058, height * 0.545), "NOWY ŚWIAT ODBLOKOWANY", font=kicker,
              fill=tuple(glow))
    draw.text((width * 0.058, height * 0.598), info["desc"], font=sub,
              fill=(170, 186, 208))

    label = f"dochód {info['mult']}"
    tw = chip_font.getlength(label)
    draw.rounded_rectangle([width * 0.058, height * 0.688,
                            width * 0.058 + tw + 36, height * 0.688 + 34],
                           radius=17, fill=(255, 232, 168))
    draw.text((width * 0.058 + (tw + 36) / 2, height * 0.688 + 17), label,
              font=chip_font, fill=(38, 26, 4), anchor="mm")

    draw.text((width - 34, height - 26), "Pomiń  ·  Esc",
              font=_font("Inter-Medium.ttf", 13), fill=(150, 164, 184), anchor="rs")
    return _letterbox(vignette(scene_rgba.convert("RGB"), 0.55))


def cinematic_warp(source: str, target: str,
                   size: tuple[int, int] = (1280, 720)) -> Image.Image:
    """Klatka podróży: smugi warp, tunel i obiekt docelowy w centrum."""
    width, height = size
    src_glow = PALETTE[source]["glow"]
    dst_glow = PALETTE[target]["glow"]
    cx, cy = width * 0.5, height * 0.47

    scene = Image.new("RGB", size, (2, 3, 8))
    tunnel = Image.new("RGB", size, (0, 0, 0))
    td = ImageDraw.Draw(tunnel)
    for step in range(18):
        t = step / 17
        r = width * (0.030 + 0.66 * (t ** 2.1))
        mix = tuple(int(src_glow[i] * (1 - t) + dst_glow[i] * t) for i in range(3))
        td.ellipse([cx - r, cy - r * 0.60, cx + r, cy + r * 0.60],
                   outline=tuple(int(c * (0.08 + 0.34 * (1 - t))) for c in mix), width=2)
    scene = ImageChops.add(scene, tunnel.filter(ImageFilter.GaussianBlur(1.4)))

    # smugi: trzy warstwy o różnej długości i jasności, każda rozmyta osobno —
    # równo długie linie dawały efekt „gwiazdy starburst”, nie tunelu warp
    rng = random.Random(hash((source, target)) % 100000)
    for count, length_scale, blur, gain in ((160, 0.22, 2.4, 0.55),
                                            (150, 0.42, 1.4, 0.75),
                                            (90, 0.62, 0.8, 1.0)):
        streaks = Image.new("RGB", size, (0, 0, 0))
        sd = ImageDraw.Draw(streaks)
        for _ in range(count):
            angle = rng.uniform(0, 2 * math.pi)
            inner = rng.uniform(width * 0.10, width * 0.34)
            length = rng.uniform(width * 0.03, width * length_scale)
            x0 = cx + math.cos(angle) * inner
            y0 = cy + math.sin(angle) * inner * 0.60
            x1 = cx + math.cos(angle) * (inner + length)
            y1 = cy + math.sin(angle) * (inner + length) * 0.60
            fade = rng.uniform(0.18, 1.0) * gain
            colour = tuple(int(c * fade) for c in
                           (dst_glow if rng.random() > 0.3 else src_glow))
            sd.line([x0, y0, x1, y1], fill=colour, width=1)
        scene = ImageChops.add(scene, streaks.filter(ImageFilter.GaussianBlur(blur)))

    target_art = hero(target, size=int(height * 0.52))
    scene_rgba = scene.convert("RGBA")
    # poświata za celem podróży, żeby obiekt nie wisiał na czystej czerni
    halo = Image.new("RGB", size, (0, 0, 0))
    hr = target_art.width * 0.60
    ImageDraw.Draw(halo).ellipse([cx - hr, cy - hr, cx + hr, cy + hr],
                                 fill=tuple(int(c * 0.35) for c in dst_glow))
    halo = halo.filter(ImageFilter.GaussianBlur(height * 0.10))
    halo.putalpha(halo.convert("L"))  # bez alfy poświata zasłoniłaby całą scenę
    scene_rgba = Image.alpha_composite(scene_rgba, halo)
    scene_rgba.alpha_composite(target_art, (int(cx - target_art.width / 2),
                                            int(cy - target_art.height / 2)))
    draw = ImageDraw.Draw(scene_rgba)
    draw.text((width - 34, height - 26), "Pomiń  ·  Esc",
              font=_font("Inter-Medium.ttf", 13), fill=(150, 164, 184), anchor="rs")
    return _letterbox(vignette(scene_rgba.convert("RGB"), 0.5))
