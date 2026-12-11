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
    prof_rgb = (grey + (prof_rgb - grey) * 0.35) * 1.02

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

    # światło z lewej-góry; strona odwrócona od słońca ciemniejsza
    shade = 0.34 + 0.92 * np.clip(-dx * 0.85 + 0.5, 0.0, 1.0)
    # gęste partie (pierścień B) świecą mocniej niż rzadkie (C i A)
    shade *= 0.55 + 0.75 * alpha

    # cień planety: pas w stronę odwrotną do słońca, tylko na dalszej połowie
    ratio = max(0.05, planet_radius / outer)
    across = np.clip((ratio * 0.99 - np.abs(dy)) / 0.04, 0.0, 1.0)
    along = np.clip((dx - ratio * 0.5) / 0.10, 0.0, 1.0)
    far = np.clip(-dy / 0.08, 0.0, 1.0)
    shadow = Image.fromarray(
        np.clip(across * along * far * 255.0, 0, 255).astype(np.uint8), "L"
    ).filter(ImageFilter.GaussianBlur(max(1.0, side * 0.007)))
    shade *= 1.0 - 0.72 * (np.asarray(shadow, dtype=np.float32) / 255.0)

    rgb = np.clip(tint * shade[..., None] * 255.0 * 1.16, 0, 255)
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


def saturn(size: int = 1000) -> Image.Image:
    """Saturn: kula z pasami, otwarte pierścienie, cień planety na obręczy.

    Kolejność składania jest jak w naturze: dalsza połowa obręczy, kula,
    bliższa połowa obręczy. Dzięki temu pierścienie wchodzą przed planetę
    wzdłuż wielkiej osi elipsy, a nie „przecinają” jej poziomo.
    """
    planet_d = int(size * 0.50)
    albedo = load_map("saturn.jpg", 2048, 1024)
    # mocniejsze pasy i mniej kremowy odcień: zdjęcia Cassini są bardziej
    # szaro-bursztynowe niż żółte
    albedo = np.clip((albedo - 0.5) * 1.30 + 0.46, 0, 1) ** 0.92
    albedo = np.clip(albedo * np.array([1.02, 0.97, 0.88], np.float32), 0, 1)

    planet = render_planet(
        albedo, planet_d, bump=0.0,
        light=(-0.70, -0.24, 0.52), ambient=0.04, terminator=0.20,
        rim=0.22, rim_colour=(1.0, 0.94, 0.80), rim_power=2.0,
        atmo=0.16, atmo_colour=(1.0, 0.90, 0.70), atmo_spread=0.045,
        ss=3,
    )

    tilt, roll = -24.0, -6.0
    ring_layer, ring_upper, ring_lower = saturn_rings(
        outer=planet_d * 1.13, inner=planet_d * 0.52,
        planet_radius=planet_d * 0.5, tilt=tilt, roll=roll,
    )

    big = max(ring_layer.width, int(planet_d * 1.4))
    big += big % 2
    canvas = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    offset = ((big - ring_layer.width) // 2, (big - ring_layer.height) // 2)

    # cień pierścieni na kuli: łuk w płaszczyźnie obręczy, nie prosty pas
    shadow = Image.new("RGBA", (planet_d, planet_d), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    centre_y = planet_d * 0.5
    slope = math.tan(math.radians(tilt)) * 0.5
    bow = math.sin(math.radians(abs(tilt)))
    for step in range(-60, 61):
        offset_y = step * planet_d * 0.0018
        alpha = int(150 * math.exp(-(step / 30.0) ** 2))
        if alpha <= 2:
            continue
        y = centre_y + offset_y - planet_d * 0.10 * (offset_y / (planet_d * 0.11)) ** 2 * bow
        sd.line([(-10, y - planet_d * slope), (planet_d + 10, y + planet_d * slope)],
                fill=(0, 0, 0, alpha), width=max(1, int(planet_d * 0.006)))
    shadow = shadow.filter(ImageFilter.GaussianBlur(planet_d * 0.020))
    shadow.putalpha(ImageChops.multiply(shadow.getchannel("A"), planet.getchannel("A")))
    planet = planet.copy()
    planet.alpha_composite(shadow)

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
