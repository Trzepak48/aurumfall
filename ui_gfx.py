"""Prerender powierzchni interfejsu: panele, przyciski, ikony, moneta.

Tkinter nie zna gradientów, cieni ani zaokrągleń z antyaliasingiem, więc
każdy taki element liczymy raz w Pillowie, konwertujemy do PhotoImage i
trzymamy w cache. Klucz cache to pełny zestaw parametrów, dzięki czemu
zmiana rozmiaru okna nie powoduje przecieków ani wielokrotnego liczenia
tych samych obrazów.

Moduł jest opcjonalny: bez Pillowa `available()` zwraca False, a gra
korzysta z płaskich kolorów.
"""

from __future__ import annotations

import math
import tkinter as tk
from collections.abc import Iterable

import ui_theme as T

try:  # Pillow jest opcjonalny — gra działa też bez niego
    from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageTk

    _PIL = True
except Exception:  # noqa: BLE001
    Image = None  # type: ignore[assignment]
    _PIL = False

_cache: dict[tuple, object] = {}
_bind_master: tk.Misc | None = None


def available() -> bool:
    return _PIL


def bind(master: tk.Misc) -> None:
    """Zapamiętuje widget-rodzica dla PhotoImage (potrzebny przed pierwszym Tk)."""
    global _bind_master
    _bind_master = master


def clear() -> None:
    _cache.clear()


def cache_size() -> int:
    return len(_cache)


# ------------------------------------------------------------- podstawy ---


def vertical_gradient(size: tuple[int, int], top: str, bottom: str):
    """Gradient pionowy: 256-pikselowa kolumna rozciągnięta do rozmiaru."""
    w, h = size
    column = Image.new("RGB", (1, 256))
    pixels = column.load()
    top_rgb, bottom_rgb = T.rgb(top), T.rgb(bottom)
    for y in range(256):
        t = y / 255.0
        pixels[0, y] = (
            round(top_rgb[0] + (bottom_rgb[0] - top_rgb[0]) * t),
            round(top_rgb[1] + (bottom_rgb[1] - top_rgb[1]) * t),
            round(top_rgb[2] + (bottom_rgb[2] - top_rgb[2]) * t),
        )
    return column.resize((w, h), Image.BILINEAR).convert("RGBA")


def rounded_mask(size: tuple[int, int], radius: int):
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, size[0] - 1, size[1] - 1), radius=max(0, radius), fill=255
    )
    return mask


def glow_layer(size: tuple[int, int], color: str, alpha: int, blur: int, radius: int):
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).rounded_rectangle(
        (1, 1, size[0] - 2, size[1] - 2), radius=max(0, radius), outline=T.rgba(color, alpha), width=2
    )
    return layer.filter(ImageFilter.GaussianBlur(blur))


def radial(size: int, color: str, alpha: int = 255, power: float = 2.2):
    """Miękka poświata kołowa (szybka: mały obraz + rozciągnięcie)."""
    small = 128
    img = Image.new("RGBA", (small, small), (0, 0, 0, 0))
    pixels = img.load()
    center = (small - 1) / 2
    r, g, b = T.rgb(color)
    for y in range(small):
        for x in range(small):
            dx = (x - center) / center
            dy = (y - center) / center
            dist = min(1.0, math.hypot(dx, dy))
            value = max(0.0, 1.0 - dist) ** power
            pixels[x, y] = (r, g, b, int(alpha * value))
    return img.resize((size, size), Image.BILINEAR)


def _photo(image) -> tk.PhotoImage | None:
    try:
        return ImageTk.PhotoImage(image, master=_bind_master)
    except Exception:  # noqa: BLE001
        return None


def _cached(key: tuple, build):
    if key in _cache:
        return _cache[key]
    photo = _photo(build())
    _cache[key] = photo
    return photo


# --------------------------------------------------------------- panele ---


def panel_image(
    width: int,
    height: int,
    radius: int = T.RADIUS_PANEL,
    top: str = T.SURFACE_TOP,
    bottom: str = T.SURFACE_BOTTOM,
    border: str = T.LINE,
    glow: str | None = None,
    glow_blur: int = 16,
    glow_alpha: int = 70,
    sheen: float = 0.06,
):
    """Płyta jako obraz PIL — do PhotoImage albo do większych kompozycji."""
    body = vertical_gradient((width, height), top, bottom)
    body.putalpha(ImageChops.multiply(body.getchannel("A"), rounded_mask((width, height), radius)))
    if sheen > 0:
        light = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        ImageDraw.Draw(light).rounded_rectangle(
            (0, 0, width - 1, int(height * 0.42)),
            radius=radius,
            fill=(255, 255, 255, int(255 * sheen)),
        )
        body = Image.alpha_composite(body, light)
    if glow:
        body = Image.alpha_composite(glow_layer((width, height), glow, glow_alpha, glow_blur, radius), body)
    edge = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    ImageDraw.Draw(edge).rounded_rectangle(
        (0, 0, width - 1, height - 1), radius=radius, outline=T.rgba(border, 255), width=1
    )
    return Image.alpha_composite(body, edge)


def panel(
    width: int,
    height: int,
    radius: int = T.RADIUS_PANEL,
    top: str = T.SURFACE_TOP,
    bottom: str = T.SURFACE_BOTTOM,
    border: str = T.LINE,
    glow: str | None = None,
    glow_blur: int = 16,
    glow_alpha: int = 70,
    sheen: float = 0.06,
) -> tk.PhotoImage | None:
    """Płyta gotowa dla Tk: gradient, krawędź, światło u góry, opcjonalna poświata."""
    if not _PIL or width < 2 or height < 2:
        return None
    key = ("panel", width, height, radius, top, bottom, border, glow, glow_blur, glow_alpha, sheen)
    return _cached(
        key,
        lambda: panel_image(width, height, radius, top, bottom, border, glow, glow_blur, glow_alpha, sheen),
    )


def gradient_color_at(
    y: float,
    height: int,
    top: str = T.SURFACE_TOP,
    bottom: str = T.SURFACE_BOTTOM,
    light: float = 0.0,
) -> str:
    """Kolor gradientu pionowego na wysokości `y` (0 = góra płyty).

    Tk nie zna przezroczystych widgetów, więc tło każdej etykiety na płycie
    ustawiamy na kolor, który gradient ma dokładnie pod nią. Płaska etykieta
    znika wtedy w gradiencie i widać jedną, miękką płytę. `light` to ten sam
    refleks z góry, który dokłada `plate_image` — bez niego etykiety byłyby
    ciemniejsze od płyty i widać byłoby prostokąty.
    """
    if height <= 1:
        return top
    ratio = max(0.0, min(1.0, y / float(height - 1)))
    color = T.mix(top, bottom, ratio)
    if light > 0:
        # dokładnie ten refleks, który rysuje plate_image: biel o alfie
        # 255 * light * (1 - ratio) ** 1.7
        color = T.mix(color, "#ffffff", light * (1.0 - ratio) ** 1.7)
    return color


def plate_image(
    width: int,
    height: int,
    radius: int = 14,
    top: str = T.SURFACE_TOP,
    bottom: str = T.SURFACE_BOTTOM,
    border: str = T.GOLD,
    light: float = 0.055,
    glow_alpha: int = 70,
    glow_blur: int = 14,
    alpha: int = 255,
):
    """Płyta panelu: gradient, światło z góry, złota krawędź i jej poświata."""
    body = vertical_gradient((width, height), top, bottom)
    if light > 0:
        # refleks liczony piksel po pikselu — pasy o stałej alfie widać na płaskim tle
        ramp = Image.new("RGBA", (1, height))
        for y in range(height):
            ratio = y / max(1, height - 1)
            ramp.putpixel((0, y), (255, 255, 255, int(255 * light * (1.0 - ratio) ** 1.7)))
        body = Image.alpha_composite(body, ramp.resize((width, height)))
    if glow_alpha > 0 and glow_blur > 0:
        bloom = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        ImageDraw.Draw(bloom).rounded_rectangle(
            (1, 1, width - 2, height - 2),
            radius=max(1, radius),
            outline=T.rgba(border, glow_alpha),
            width=max(2, radius // 5),
        )
        body = Image.alpha_composite(body, bloom.filter(ImageFilter.GaussianBlur(glow_blur)))
    # poświata nie może wyjść poza zaokrąglenie płyty
    body.putalpha(ImageChops.multiply(body.getchannel("A"), rounded_mask((width, height), radius)))
    edge = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    painter = ImageDraw.Draw(edge)
    painter.rounded_rectangle(
        (0, 0, width - 1, height - 1),
        radius=max(1, radius),
        outline=T.rgba(border, 255),
        width=1,
    )
    # jaśniejszy refleks na górnej krawędzi — szkło odcina się od tła
    painter.line((radius, 1, width - radius, 1), fill=T.rgba(T.lighten(border, 0.45), 120), width=1)
    art = Image.alpha_composite(body, edge)
    if alpha < 255:
        # szkło: płyta przepuszcza tło, więc gwiazdy za nagłówkiem nadal migają
        art.putalpha(art.getchannel("A").point(lambda value: value * max(0, alpha) // 255))
    return art


def plate(
    width: int,
    height: int,
    radius: int = 14,
    top: str = T.SURFACE_TOP,
    bottom: str = T.SURFACE_BOTTOM,
    border: str = T.GOLD,
    light: float = 0.055,
    glow_alpha: int = 70,
    glow_blur: int = 14,
    alpha: int = 255,
) -> tk.PhotoImage | None:
    """Gradientowa płyta gotowa dla Tk (cache po rozmiarze i kolorach)."""
    if not _PIL or width < 4 or height < 4:
        return None
    key = ("plate", width, height, radius, top, bottom, border, light, glow_alpha, glow_blur, alpha)
    return _cached(
        key,
        lambda: plate_image(
            width, height, radius, top, bottom, border, light, glow_alpha, glow_blur, alpha
        ),
    )


def card(width: int, height: int, radius: int = T.RADIUS_CARD, hover: bool = False) -> tk.PhotoImage | None:
    return panel(
        width,
        height,
        radius,
        T.CARD_HOVER if hover else T.CARD_TOP,
        T.CARD_HOVER if hover else T.CARD_BOTTOM,
        T.GOLD if hover else T.LINE_SOFT,
        glow=T.GOLD if hover else None,
        glow_alpha=60,
        glow_blur=12,
    )


def chip(
    width: int,
    height: int,
    active: bool = False,
    radius: int | None = None,
) -> tk.PhotoImage | None:
    radius = T.RADIUS_CHIP if radius is None else radius
    if active:
        return panel(width, height, radius, "#3a2c0c", "#241a05", T.GOLD, sheen=0.12)
    return panel(width, height, radius, "#101c30", "#0b1524", T.LINE, sheen=0.04)


def button_background(
    width: int, height: int, variant: str = "ghost", radius: int | None = None
) -> tk.PhotoImage | None:
    """Tło przycisku; tekst rysuje Tk (ostry, bez renderowania napisów)."""
    if radius is None:
        radius = max(6, min(T.RADIUS_CARD, height // 2))
    if variant == "primary":
        return panel(width, height, radius, "#ffe9b0", "#c08a24", T.GOLD_SOFT, sheen=0.22)
    if variant == "primary_hover":
        return panel(width, height, radius, "#fff3cd", "#d29a2c", T.GOLD_PALE, sheen=0.26)
    if variant == "danger":
        return panel(width, height, radius, "#3a1218", "#260a0f", "#a84452", sheen=0.05)
    if variant == "quiet":
        return panel(width, height, radius, "#0e1a2c", "#0a1322", T.LINE_SOFT, sheen=0.03)
    if variant == "disabled":
        return panel(width, height, radius, "#0f1a2b", "#0a1220", T.LINE_SOFT, sheen=0.02)
    if variant == "ghost_hover":
        return panel(
            width, height, radius, "#1c2c48", "#12203a", T.mix(T.LINE, T.GOLD, 0.55), sheen=0.09
        )
    if variant == "chip":
        return panel(width, height, radius, "#101c30", "#0b1524", T.LINE, sheen=0.04)
    if variant == "chip_hover":
        return panel(
            width, height, radius, "#16243c", "#0e1a2c", T.mix(T.LINE, T.GOLD, 0.45), sheen=0.06
        )
    if variant == "chip_active":
        return panel(width, height, radius, "#ffe9b0", "#c08a24", T.GOLD_SOFT, sheen=0.20)
    return panel(width, height, radius, "#132239", "#0c1728", T.LINE, sheen=0.05)


def underline(width: int, height: int, color: str = T.GOLD) -> tk.PhotoImage | None:
    """Złoty pasek pod zakładką: gradient w poziomie i miękkie końce.

    Płaski prostokąt kończył się ostrym cięciem i wyglądał jak zaznaczenie
tekstu; pasek ma jasny rdzeń i przygasa ku brzegom, więc czyta się jak
    podświetlenie, nie jak kreska. Szerokość jest kwantyzowana po stronie
    wołającego, bo podkreślenie animuje się między zakładkami.
    """
    if not _PIL or width < 4 or height < 2:
        return None
    key = ("underline", width, height, color)

    def build():
        img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        r, g, b = T.rgb(color)
        centre = (width - 1) / 2
        mid_row = height // 2
        for x in range(width):
            fade = 1.0 - abs(x - centre) / max(1.0, centre)
            alpha = int(255 * (0.40 + 0.60 * fade))
            for y in range(height):
                if y == mid_row:
                    img.putpixel((x, y), (min(255, r + 30), min(255, g + 30), min(255, b + 30), alpha))
                else:
                    img.putpixel((x, y), (r, g, b, int(alpha * 0.62)))
        return img

    return _cached(key, build)


def progress_bar(width: int, height: int, ratio: float, gold: bool = True) -> tk.PhotoImage | None:
    """Pasek postępu jako gotowy obraz (tło + wypełnienie + refleks)."""
    if not _PIL or width < 4 or height < 2:
        return None
    ratio = max(0.0, min(1.0, ratio))
    key = ("bar", width, height, round(ratio, 3), gold)

    def build():
        img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        # rowek w kolorze linii paneli — na ciemnej płycie musi być widoczny
        d.rounded_rectangle((0, 0, width - 1, height - 1), radius=height // 2, fill=T.rgba(T.LINE, 240))
        if ratio > 0:
            fill_w = max(height, int(width * ratio))
            bar = Image.new("RGBA", (fill_w, height), (0, 0, 0, 0))
            bd = ImageDraw.Draw(bar)
            bd.rounded_rectangle((0, 0, fill_w - 1, height - 1), radius=height // 2,
                                 fill=T.rgba(T.GOLD if gold else T.INFO, 255))
            if height >= 6:
                bd.rounded_rectangle((1, 1, fill_w - 2, max(1, height // 2)), radius=height // 3,
                                     fill=(255, 255, 255, 46))
            img.alpha_composite(bar)
        return img

    return _cached(key, build)


# ---------------------------------------------------------------- ikony ---


def _icon_base(size: int):
    scale = 3
    img = Image.new("RGBA", (size * scale, size * scale), (0, 0, 0, 0))
    return img, ImageDraw.Draw(img), scale


def _icon_image(name: str, size: int, color: str):
    img, d, _scale = _icon_base(size)
    s = img.width
    c = s / 2
    w = max(2, int(s * 0.075))
    fill = T.rgba(color, 255)
    if name == "bolt":
        d.polygon([(c * 1.22, s * 0.12), (c * 0.60, c * 1.04), (c * 0.98, c * 1.04),
                   (c * 0.78, s * 0.88), (c * 1.30, c * 0.84), (c * 1.00, s * 0.86)], fill=fill)
    elif name == "planet":
        d.ellipse((s * 0.18, s * 0.18, s * 0.82, s * 0.82), outline=fill, width=w)
        d.arc((s * 0.04, s * 0.44, s * 0.96, s * 0.70), 190, 350, fill=fill, width=w)
    elif name == "trophy":
        d.rounded_rectangle((s * 0.32, s * 0.14, s * 0.68, s * 0.50), radius=s * 0.09, outline=fill, width=w)
        d.arc((s * 0.14, s * 0.18, s * 0.34, s * 0.50), 90, 270, fill=fill, width=w)
        d.arc((s * 0.66, s * 0.18, s * 0.86, s * 0.50), 270, 90, fill=fill, width=w)
        d.line((c, s * 0.50, c, s * 0.70), fill=fill, width=w)
        d.line((s * 0.34, s * 0.74, s * 0.66, s * 0.74), fill=fill, width=w)
        d.line((s * 0.26, s * 0.86, s * 0.74, s * 0.86), fill=fill, width=w)
    elif name == "chart":
        d.line((s * 0.12, s * 0.86, s * 0.88, s * 0.86), fill=fill, width=w)
        for i, hgt in enumerate((0.32, 0.54, 0.42, 0.68)):
            x = s * (0.19 + i * 0.17)
            d.rounded_rectangle((x, s * (0.86 - hgt), x + s * 0.10, s * 0.86), radius=s * 0.03, fill=fill)
    elif name == "users":
        d.ellipse((s * 0.14, s * 0.16, s * 0.40, s * 0.44), outline=fill, width=w)
        d.ellipse((s * 0.54, s * 0.22, s * 0.76, s * 0.46), outline=fill, width=w)
        d.arc((s * 0.06, s * 0.44, s * 0.48, s * 0.92), 180, 360, fill=fill, width=w)
        d.arc((s * 0.48, s * 0.46, s * 0.84, s * 0.92), 180, 360, fill=fill, width=w)
    elif name == "gear":
        d.ellipse((s * 0.34, s * 0.34, s * 0.66, s * 0.66), outline=fill, width=w)
        for i in range(8):
            ang = i * math.pi / 4
            d.line((c + math.cos(ang) * s * 0.24, c + math.sin(ang) * s * 0.24,
                    c + math.cos(ang) * s * 0.38, c + math.sin(ang) * s * 0.38), fill=fill, width=w)
    elif name == "scroll":
        d.rounded_rectangle((s * 0.24, s * 0.14, s * 0.76, s * 0.86), radius=s * 0.08, outline=fill, width=w)
        for i in range(3):
            y = s * (0.36 + i * 0.16)
            d.line((s * 0.34, y, s * 0.66, y), fill=fill, width=w)
    elif name == "lock":
        d.rounded_rectangle((s * 0.26, s * 0.44, s * 0.74, s * 0.86), radius=s * 0.07, outline=fill, width=w)
        d.arc((s * 0.36, s * 0.18, s * 0.64, s * 0.52), 180, 360, fill=fill, width=w)
    elif name == "check":
        d.line((s * 0.22, s * 0.52, s * 0.42, s * 0.72), fill=fill, width=w)
        d.line((s * 0.42, s * 0.72, s * 0.78, s * 0.26), fill=fill, width=w)
    elif name == "star":
        points = []
        for i in range(10):
            ang = -math.pi / 2 + i * math.pi / 5
            rad = s * (0.38 if i % 2 == 0 else 0.16)
            points.append((c + math.cos(ang) * rad, c + math.sin(ang) * rad))
        d.polygon(points, fill=fill)
    elif name == "coin":
        d.ellipse((s * 0.16, s * 0.16, s * 0.84, s * 0.84), outline=fill, width=w)
        d.ellipse((s * 0.34, s * 0.34, s * 0.66, s * 0.66), outline=fill, width=w)
    elif name == "target":
        d.ellipse((s * 0.14, s * 0.14, s * 0.86, s * 0.86), outline=fill, width=w)
        d.ellipse((s * 0.34, s * 0.34, s * 0.66, s * 0.66), outline=fill, width=w)
        d.ellipse((s * 0.46, s * 0.46, s * 0.54, s * 0.54), fill=fill)
    elif name == "flame":
        d.polygon([(c, s * 0.12), (s * 0.74, s * 0.52), (s * 0.66, s * 0.78),
                   (c, s * 0.90), (s * 0.34, s * 0.78), (s * 0.26, s * 0.52)], outline=fill)
        d.line((c, s * 0.40, c, s * 0.66), fill=fill, width=w)
    elif name == "arrow":
        d.line((s * 0.18, c, s * 0.78, c), fill=fill, width=w)
        d.line((s * 0.58, s * 0.32, s * 0.80, c), fill=fill, width=w)
        d.line((s * 0.58, s * 0.68, s * 0.80, c), fill=fill, width=w)
    elif name == "plus":
        d.line((c, s * 0.24, c, s * 0.76), fill=fill, width=w)
        d.line((s * 0.24, c, s * 0.76, c), fill=fill, width=w)
    elif name == "hourglass":
        d.polygon([(s * 0.28, s * 0.14), (s * 0.72, s * 0.14), (c, c), (s * 0.72, s * 0.86),
                   (s * 0.28, s * 0.86), (c, c)], outline=fill)
    elif name == "bank":
        d.polygon([(c, s * 0.16), (s * 0.84, s * 0.42), (s * 0.16, s * 0.42)], fill=fill)
        for i in range(4):
            x = s * (0.26 + i * 0.16)
            d.line((x, s * 0.48, x, s * 0.74), fill=fill, width=w)
        d.line((s * 0.14, s * 0.82, s * 0.86, s * 0.82), fill=fill, width=w)
    elif name == "speaker":
        d.rounded_rectangle((s * 0.12, s * 0.38, s * 0.30, s * 0.62), radius=s * 0.04, outline=fill, width=w)
        d.polygon([(s * 0.30, s * 0.50), (s * 0.48, s * 0.30), (s * 0.48, s * 0.70)], fill=fill)
        d.arc((s * 0.42, s * 0.32, s * 0.68, s * 0.68), -55, 55, fill=fill, width=w)
        d.arc((s * 0.46, s * 0.20, s * 0.84, s * 0.80), -52, 52, fill=fill, width=w)
    elif name == "music":
        d.line((s * 0.34, s * 0.71, s * 0.34, s * 0.24), fill=fill, width=w)
        d.line((s * 0.34, s * 0.24, s * 0.72, s * 0.18), fill=fill, width=w)
        d.line((s * 0.72, s * 0.18, s * 0.72, s * 0.64), fill=fill, width=w)
        d.ellipse((s * 0.16, s * 0.62, s * 0.36, s * 0.80), outline=fill, width=w)
        d.ellipse((s * 0.54, s * 0.56, s * 0.74, s * 0.74), outline=fill, width=w)
    elif name == "save":
        d.rounded_rectangle((s * 0.16, s * 0.16, s * 0.84, s * 0.84), radius=s * 0.08, outline=fill, width=w)
        d.rectangle((s * 0.34, s * 0.16, s * 0.66, s * 0.38), outline=fill, width=w)
        d.rounded_rectangle((s * 0.30, s * 0.56, s * 0.70, s * 0.84), radius=s * 0.04, outline=fill, width=w)
    elif name == "refresh":
        d.arc((s * 0.18, s * 0.18, s * 0.82, s * 0.82), 40, 330, fill=fill, width=w)
        d.polygon([(s * 0.60, s * 0.10), (s * 0.88, s * 0.22), (s * 0.60, s * 0.36)], fill=fill)
    elif name == "screen":
        d.rounded_rectangle((s * 0.12, s * 0.20, s * 0.88, s * 0.68), radius=s * 0.05, outline=fill, width=w)
        d.line((c, s * 0.68, c, s * 0.82), fill=fill, width=w)
        d.line((s * 0.34, s * 0.84, s * 0.66, s * 0.84), fill=fill, width=w)
    elif name == "gift":
        d.rounded_rectangle((s * 0.18, s * 0.40, s * 0.82, s * 0.84), radius=s * 0.05, outline=fill, width=w)
        d.line((s * 0.18, s * 0.58, s * 0.82, s * 0.58), fill=fill, width=w)
        d.line((c, s * 0.40, c, s * 0.84), fill=fill, width=w)
        d.arc((s * 0.26, s * 0.16, c, s * 0.44), 180, 360, fill=fill, width=w)
        d.arc((c, s * 0.16, s * 0.74, s * 0.44), 180, 360, fill=fill, width=w)
    elif name == "info":
        d.ellipse((s * 0.16, s * 0.16, s * 0.84, s * 0.84), outline=fill, width=w)
        d.line((c, s * 0.44, c, s * 0.70), fill=fill, width=w)
        d.ellipse((c - w / 2, s * 0.28, c + w / 2, s * 0.28 + w), fill=fill)
    elif name == "flask":
        d.line((s * 0.36, s * 0.14, s * 0.64, s * 0.14), fill=fill, width=w)
        d.line((s * 0.42, s * 0.14, s * 0.42, s * 0.34), fill=fill, width=w)
        d.line((s * 0.58, s * 0.14, s * 0.58, s * 0.34), fill=fill, width=w)
        d.polygon([(s * 0.42, s * 0.34), (s * 0.58, s * 0.34), (s * 0.80, s * 0.84),
                   (s * 0.20, s * 0.84)], outline=fill)
        d.line((s * 0.30, s * 0.64, s * 0.70, s * 0.64), fill=fill, width=w)
    elif name == "users":
        d.ellipse((s * 0.10, s * 0.20, s * 0.42, s * 0.52), outline=fill, width=w)
        d.arc((s * 0.02, s * 0.52, s * 0.50, s * 1.06), 180, 360, fill=fill, width=w)
        d.ellipse((s * 0.52, s * 0.26, s * 0.82, s * 0.56), outline=fill, width=w)
        d.arc((s * 0.46, s * 0.58, s * 0.92, s * 1.08), 180, 360, fill=fill, width=w)
    elif name == "key":
        d.ellipse((s * 0.08, s * 0.30, s * 0.44, s * 0.66), outline=fill, width=w)
        d.line((s * 0.42, s * 0.48, s * 0.90, s * 0.48), fill=fill, width=w)
        d.line((s * 0.80, s * 0.48, s * 0.80, s * 0.68), fill=fill, width=w)
        d.line((s * 0.64, s * 0.48, s * 0.64, s * 0.62), fill=fill, width=w)
    else:  # kropka awaryjna
        d.ellipse((c - w, c - w, c + w, c + w), fill=fill)
    return img.resize((size, size), Image.LANCZOS)


def icon(name: str, size: int, color: str = T.TEXT_DIM) -> tk.PhotoImage | None:
    if not _PIL or size < 2:
        return None
    return _cached(("icon", name, size, color), lambda: _icon_image(name, size, color))


def icon_image(name: str, size: int, color: str = T.TEXT_DIM):
    """Wersja PIL (do składania większych obrazów, np. tła przycisku)."""
    return _icon_image(name, size, color)


# --------------------------------------------------------------- moneta ---


def coin_image(size: int):
    """Moneta: rant, gradient, grawer, gwiazda, refleks i wewnętrzny cień."""
    s = size * 3
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = s / 2
    r = s * 0.40
    glow = radial(int(s * 1.0), T.GOLD, alpha=110, power=2.2)
    img.alpha_composite(glow, (0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((c - r * 1.04, c - r * 1.04, c + r * 1.04, c + r * 1.04), fill=T.rgba(T.GOLD_DEEP, 255))
    d.ellipse((c - r, c - r, c + r, c + r), fill=T.rgba(T.mix(T.GOLD_DEEP, T.GOLD, 0.55), 255))
    face = Image.new("RGBA", (int(r * 2), int(r * 2)), (0, 0, 0, 0))
    fd = ImageDraw.Draw(face)
    for i in range(int(r * 2)):
        t = i / (r * 2)
        fd.line((0, i, int(r * 2), i), fill=T.rgba(T.mix(T.GOLD_SOFT, T.GOLD_DEEP, min(1.0, 0.15 + t * 0.95)), 255))
    mask = Image.new("L", face.size, 0)
    ImageDraw.Draw(mask).ellipse((0, 0, face.width - 1, face.height - 1), fill=255)
    face.putalpha(mask)
    img.alpha_composite(face, (int(c - r), int(c - r)))
    d = ImageDraw.Draw(img)
    for k, a in ((0.86, 120), (0.78, 70)):
        d.ellipse((c - r * k, c - r * k, c + r * k, c + r * k), outline=T.rgba(T.GOLD, a), width=max(2, s // 160))
    star = []
    for i in range(10):
        ang = -math.pi / 2 + i * math.pi / 5
        rad = r * (0.52 if i % 2 == 0 else 0.22)
        star.append((c + math.cos(ang) * rad, c + math.sin(ang) * rad))
    d.polygon(star, fill=T.rgba(T.mix(T.GOLD_DEEP, T.GOLD, 0.72), 255))
    shine = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    ImageDraw.Draw(shine).ellipse((c - r * 0.92, c - r * 1.05, c + r * 0.2, c - r * 0.1),
                                  fill=(255, 255, 255, 46))
    img.alpha_composite(shine.filter(ImageFilter.GaussianBlur(s * 0.02)))
    inner = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    idraw = ImageDraw.Draw(inner)
    idraw.ellipse((c - r * 0.98, c - r * 0.62, c + r * 0.98, c + r * 1.04), fill=T.rgba(T.GOLD_DEEP, 70))
    idraw.ellipse((c - r * 0.98, c - r * 1.04, c + r * 0.98, c + r * 0.55), fill=(0, 0, 0, 0))
    img.alpha_composite(inner.filter(ImageFilter.GaussianBlur(s * 0.018)))
    return img.resize((size, size), Image.LANCZOS)


def coin(size: int) -> tk.PhotoImage | None:
    if not _PIL or size < 8:
        return None
    return _cached(("coin", size), lambda: coin_image(size))


def halo(size: int, color: str = T.GOLD, alpha: int = 90, power: float = 2.2) -> tk.PhotoImage | None:
    if not _PIL or size < 8:
        return None
    return _cached(("halo", size, color, alpha, power), lambda: radial(size, color, alpha, power))


def sparkline(width: int, height: int, values: Iterable[float], color: str = T.GOLD) -> tk.PhotoImage | None:
    """Wykres: gradient pod linią, siatka, świecąca linia i punkt na końcu."""
    if not _PIL or width < 8 or height < 8:
        return None
    data = [float(v) for v in values]
    if len(data) < 2:
        return None
    key = ("spark", width, height, tuple(round(v, 3) for v in data), color)

    def build():
        img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        lo, hi = min(data), max(data)
        span = (hi - lo) or 1.0
        points = [
            (i * (width - 1) / (len(data) - 1), height - 2 - (v - lo) / span * (height - 6))
            for i, v in enumerate(data)
        ]
        for gy in range(0, height, max(8, height // 4)):
            d.line((0, gy, width, gy), fill=T.rgba("#1b2a44", 70))
        area = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        ImageDraw.Draw(area).polygon(points + [(width - 1, height), (0, height)], fill=T.rgba(color, 200))
        fade = Image.new("L", (1, height))
        for y in range(height):
            fade.putpixel((0, y), int(66 * (1 - y / height)))
        area.putalpha(ImageChops.multiply(area.getchannel("A"), fade.resize((width, height))))
        img = Image.alpha_composite(img, area)
        d = ImageDraw.Draw(img)
        d.line(points, fill=T.rgba(T.lighten(color, 0.45), 255), width=2, joint="curve")
        lx, ly = points[-1]
        d.ellipse((lx - 4, ly - 4, lx + 4, ly + 4), fill=T.rgba(T.GOLD_PALE, 255))
        return img

    return _cached(key, build)


def avatar_ring(size: int, color: str = T.GOLD) -> tk.PhotoImage | None:
    """Złota obwódka wokół awatara (rysowana pod zdjęciem)."""
    if not _PIL or size < 8:
        return None
    key = ("ring", size, color)

    def build():
        scale = 2
        img = Image.new("RGBA", (size * scale, size * scale), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.ellipse((1, 1, size * scale - 2, size * scale - 2), outline=T.rgba(T.GOLD_DEEP, 255),
                  width=max(2, scale * 2))
        d.arc((1, 1, size * scale - 2, size * scale - 2), 200, 340,
              fill=T.rgba(T.GOLD_SOFT, 235), width=max(2, scale * 2))
        return img.resize((size, size), Image.LANCZOS)

    return _cached(key, build)
