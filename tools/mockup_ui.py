"""Mockupy nowego interfejsu Aurumfall (Etap 4).

Rysuje dwie koncepcje wizualne tym samym pipeline'em, którego użyje gra:
Inter / InterDisplay + IBM Plex Mono, panele z gradientem i cieniem, poświaty,
planety z istniejących assetów.

    python tools/mockup_ui.py
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
FONTS = ASSETS / "fonts"
OUT = ROOT / "_mockups"
W, H = 1920, 1080


# --------------------------------------------------------------- kolory ---


def hx(value: str, alpha: int = 255) -> tuple[int, int, int, int]:
    value = value.lstrip("#")
    return (int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16), alpha)


def mix(a: tuple, b: tuple, t: float) -> tuple[int, int, int, int]:
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(4))


# ---------------------------------------------------------------- fonty ---


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / name), size)


def text(
    draw: ImageDraw.ImageDraw,
    xy: tuple[float, float],
    value: str,
    fnt: ImageFont.FreeTypeFont,
    fill: tuple,
    anchor: str = "la",
) -> None:
    draw.text(xy, value, font=fnt, fill=fill, anchor=anchor)


def tracked(
    draw: ImageDraw.ImageDraw,
    xy: tuple[float, float],
    value: str,
    fnt: ImageFont.FreeTypeFont,
    fill: tuple,
    tracking: float,
    anchor: str = "la",
) -> float:
    """Tekst z rozstrzelonymi literami (Tk tego nie potrafi — tu rysujemy obraz)."""
    widths = [draw.textlength(ch, font=fnt) for ch in value]
    total = sum(widths) + tracking * max(0, len(value) - 1)
    x = xy[0]
    if anchor.startswith("m"):
        x -= total / 2
    elif anchor.startswith("r"):
        x -= total
    for ch, w in zip(value, widths, strict=False):
        draw.text((x, xy[1]), ch, font=fnt, fill=fill, anchor="l" + anchor[1])
        x += w + tracking
    return total


# ------------------------------------------------------------- kształty ---


def rounded_mask(size: tuple[int, int], radius: int) -> Image.Image:
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, size[0] - 1, size[1] - 1), radius=radius, fill=255
    )
    return mask


def vertical_gradient(size: tuple[int, int], top: tuple, bottom: tuple) -> Image.Image:
    grad = Image.new("RGBA", (1, size[1]))
    for y in range(size[1]):
        t = y / max(1, size[1] - 1)
        grad.putpixel((0, y), mix(top, bottom, t))
    return grad.resize(size, Image.BILINEAR)


def radial(size: int, color: tuple, inner: float = 0.0, power: float = 2.0) -> Image.Image:
    """Miękka poświata: kolor w środku, przezroczystość na brzegu."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    px = img.load()
    c = size / 2
    for y in range(size):
        for x in range(size):
            d = math.hypot(x - c, y - c) / c
            if d >= 1.0:
                continue
            a = (1.0 - d) ** power
            a = max(a, inner)
            px[x, y] = (color[0], color[1], color[2], int(color[3] * a))
    return img


def panel(
    size: tuple[int, int],
    radius: int,
    top: tuple,
    bottom: tuple,
    border: tuple,
    glow: tuple | None = None,
    glow_blur: int = 26,
) -> Image.Image:
    """Płyta: gradient + cienka krawędź + opcjonalna poświata na zewnątrz."""
    w, h = size
    body = vertical_gradient(size, top, bottom)
    # alfa gradientu × maska: putalpha(mask) kasowałby przezroczystość paneli
    body.putalpha(ImageChops.multiply(body.getchannel("A"), rounded_mask(size, radius)))
    # delikatne rozjaśnienie góry (światło padające z góry)
    sheen = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(sheen).rounded_rectangle(
        (0, 0, w - 1, int(h * 0.45)), radius=radius,
        fill=(255, 255, 255, 0),
    )
    body = Image.alpha_composite(body, sheen)
    edge = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(edge).rounded_rectangle(
        (0, 0, w - 1, h - 1), radius=radius, outline=border, width=1
    )
    body = Image.alpha_composite(body, edge)
    if glow is not None:
        halo = Image.new("RGBA", size, (0, 0, 0, 0))
        ImageDraw.Draw(halo).rounded_rectangle(
            (1, 1, w - 2, h - 2), radius=radius, outline=glow, width=2
        )
        halo = halo.filter(ImageFilter.GaussianBlur(glow_blur))
        body = Image.alpha_composite(halo, body)
    return body


def drop_shadow(layer: Image.Image, blur: int = 30, offset: tuple[int, int] = (0, 14),
                strength: float = 0.55) -> Image.Image:
    """Cień pod dowolnym RGBA (na podstawie jego kanału alfa)."""
    pad = blur * 3
    canvas = Image.new("RGBA", (layer.width + pad * 2, layer.height + pad * 2), (0, 0, 0, 0))
    alpha = layer.split()[3].point(lambda v: int(v * strength))
    shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    shadow.paste((0, 0, 0, 255), (pad + offset[0], pad + offset[1]), alpha)
    shadow = shadow.filter(ImageFilter.GaussianBlur(blur))
    shadow.alpha_composite(layer, (pad, pad))
    return shadow


def place(base: Image.Image, layer: Image.Image, xy: tuple[int, int], shadow: bool = True) -> None:
    if shadow:
        layer = drop_shadow(layer)
        base.alpha_composite(layer, (xy[0] - 90, xy[1] - 90))
    else:
        base.alpha_composite(layer, xy)


# -------------------------------------------------------------- planeta ---


def planet_art(name: str, size: int) -> Image.Image:
    art = Image.open(ASSETS / f"planet_{name}.png").convert("RGBA")
    return art.resize((size, size), Image.LANCZOS)


def planet_sprite(name: str, size: int, halo: tuple, halo_gain: float = 1.0) -> Image.Image:
    art = Image.open(ASSETS / f"planet_{name}.png").convert("RGBA")
    art = art.resize((size, size), Image.LANCZOS)
    pad = int(size * 0.42)
    canvas = Image.new("RGBA", (size + pad * 2, size + pad * 2), (0, 0, 0, 0))
    glow = radial(int(size + pad * 2), halo, power=2.6)
    glow.putalpha(glow.split()[3].point(lambda v: int(v * 0.55 * halo_gain)))
    canvas.alpha_composite(glow)
    canvas.alpha_composite(art, (pad, pad))
    return canvas


def coin_sprite(size: int, gold: tuple, deep: tuple, soft: tuple) -> Image.Image:
    """Moneta: cień, rant, gradient, grawer, gwiazda i refleks."""
    s = size * 3  # supersampling
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = s / 2
    r = s * 0.40
    # cień / poświata
    halo = radial(int(s * 1.0), gold, power=2.2)
    img.alpha_composite(halo, (0, 0))
    d = ImageDraw.Draw(img)
    # rant
    d.ellipse((c - r * 1.04, c - r * 1.04, c + r * 1.04, c + r * 1.04), fill=deep)
    d.ellipse((c - r, c - r, c + r, c + r), fill=mix(deep, gold, 0.55))
    # tarcza z gradientem
    face = Image.new("RGBA", (int(r * 2), int(r * 2)), (0, 0, 0, 0))
    fd = ImageDraw.Draw(face)
    for i in range(int(r * 2)):
        t = i / (r * 2)
        col = mix(soft, deep, min(1.0, 0.15 + t * 0.95))
        fd.line((0, i, int(r * 2), i), fill=col)
    mask = Image.new("L", face.size, 0)
    ImageDraw.Draw(mask).ellipse((0, 0, face.width - 1, face.height - 1), fill=255)
    face.putalpha(mask)
    img.alpha_composite(face, (int(c - r), int(c - r)))
    d = ImageDraw.Draw(img)
    # grawer: dwa pierścienie
    for k, a in ((0.86, 120), (0.78, 70)):
        d.ellipse((c - r * k, c - r * k, c + r * k, c + r * k),
                  outline=(*gold[:3], a), width=max(2, s // 160))
    # gwiazda
    star = []
    for i in range(10):
        ang = -math.pi / 2 + i * math.pi / 5
        rad = r * (0.52 if i % 2 == 0 else 0.22)
        star.append((c + math.cos(ang) * rad, c + math.sin(ang) * rad))
    d.polygon(star, fill=mix(deep, gold, 0.72))
    d.polygon([(c + (x - c) * 0.97, c + (y - c) * 0.97) for x, y in star],
              outline=(*soft[:3], 90))
    # refleks górny (miękki) + cienki luk rantu
    shine = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    ImageDraw.Draw(shine).ellipse(
        (c - r * 0.92, c - r * 1.05, c + r * 0.2, c - r * 0.1),
        fill=(255, 255, 255, 46),
    )
    shine = shine.filter(ImageFilter.GaussianBlur(s * 0.02))
    img.alpha_composite(shine)
    # cień wewnętrzny u dołu — moneta ma grubość
    inner = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    idraw = ImageDraw.Draw(inner)
    idraw.ellipse((c - r * 0.98, c - r * 0.62, c + r * 0.98, c + r * 1.04),
                  fill=(*deep[:3], 70))
    idraw.ellipse((c - r * 0.98, c - r * 1.04, c + r * 0.98, c + r * 0.55), fill=(0, 0, 0, 0))
    inner = inner.filter(ImageFilter.GaussianBlur(s * 0.018))
    img.alpha_composite(inner)
    d = ImageDraw.Draw(img)
    # jasny luk na rancie od strony światła
    d.arc((c - r * 1.02, c - r * 1.02, c + r * 1.02, c + r * 1.02), 186, 336,
          fill=(*soft[:3], 190), width=max(3, s // 130))
    # refleks punktowy i dwie iskry
    spec = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    sd = ImageDraw.Draw(spec)
    sd.ellipse((c - r * 0.68, c - r * 0.92, c - r * 0.30, c - r * 0.54), fill=(255, 255, 255, 120))
    spec = spec.filter(ImageFilter.GaussianBlur(s * 0.012))
    img.alpha_composite(spec)
    d = ImageDraw.Draw(img)
    for sx, sy, sr in ((-0.86, -0.52, 0.035), (0.72, 0.60, 0.024), (0.58, -0.72, 0.018)):
        px, py, pr = c + sx * r, c + sy * r, sr * r
        d.line((px - pr * 2.4, py, px + pr * 2.4, py), fill=(255, 255, 255, 200),
               width=max(2, s // 300))
        d.line((px, py - pr * 2.4, px, py + pr * 2.4), fill=(255, 255, 255, 200),
               width=max(2, s // 300))
    return img.resize((size, size), Image.LANCZOS)


# ----------------------------------------------------------------- ikony ---


def icon_base(size: int) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    s = size * 3
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    return img, ImageDraw.Draw(img)


def draw_icon(name: str, size: int, color: tuple) -> Image.Image:
    img, d = icon_base(size)
    s = img.width
    c = s / 2
    w = max(2, int(s * 0.075))
    if name == "bolt":
        d.polygon([(c * 1.25, s * 0.14), (c * 0.62, c * 1.02),
                   (c * 0.98, c * 1.02), (c * 0.72, s * 0.88),
                   (c * 1.32, c * 0.86), (c * 1.02, s * 0.86)],
                  fill=color)
        d.polygon([(c * 1.06, s * 0.16), (c * 0.72, c * 0.86),
                   (c * 0.96, c * 0.86), (c * 0.84, s * 0.86),
                   (c * 1.18, c * 1.02), (c * 1.10, s * 0.92)], fill=color)
    elif name == "planet":
        d.ellipse((s * 0.16, s * 0.16, s * 0.84, s * 0.84), outline=color, width=w)
        d.arc((s * 0.04, s * 0.42, s * 0.96, s * 0.72), 190, 350, fill=color, width=w)
    elif name == "trophy":
        d.rounded_rectangle((s * 0.30, s * 0.14, s * 0.70, s * 0.52), radius=s * 0.10,
                            outline=color, width=w)
        d.arc((s * 0.12, s * 0.18, s * 0.34, s * 0.52), 90, 270, fill=color, width=w)
        d.arc((s * 0.66, s * 0.18, s * 0.88, s * 0.52), 270, 90, fill=color, width=w)
        d.line((c, s * 0.52, c, s * 0.68), fill=color, width=w)
        d.line((s * 0.36, s * 0.72, s * 0.64, s * 0.72), fill=color, width=w)
    elif name == "chart":
        d.line((s * 0.14, s * 0.86, s * 0.86, s * 0.86), fill=color, width=w)
        for i, hgt in enumerate((0.34, 0.56, 0.44, 0.70)):
            x = s * (0.20 + i * 0.17)
            d.rounded_rectangle((x, s * (0.86 - hgt), x + s * 0.10, s * 0.86),
                                radius=s * 0.03, fill=color)
    elif name == "users":
        d.ellipse((s * 0.16, s * 0.18, s * 0.40, s * 0.44), outline=color, width=w)
        d.ellipse((s * 0.52, s * 0.24, s * 0.72, s * 0.46), outline=color, width=w)
        d.arc((s * 0.08, s * 0.44, s * 0.48, s * 0.90), 180, 360, fill=color, width=w)
        d.arc((s * 0.46, s * 0.46, s * 0.80, s * 0.90), 180, 360, fill=color, width=w)
    elif name == "gear":
        d.ellipse((s * 0.32, s * 0.32, s * 0.68, s * 0.68), outline=color, width=w)
        for i in range(8):
            ang = i * math.pi / 4
            x1 = c + math.cos(ang) * s * 0.24
            y1 = c + math.sin(ang) * s * 0.24
            x2 = c + math.cos(ang) * s * 0.38
            y2 = c + math.sin(ang) * s * 0.38
            d.line((x1, y1, x2, y2), fill=color, width=w)
    elif name == "scroll":
        d.rounded_rectangle((s * 0.24, s * 0.16, s * 0.76, s * 0.84), radius=s * 0.08,
                            outline=color, width=w)
        for i in range(3):
            y = s * (0.36 + i * 0.16)
            d.line((s * 0.34, y, s * 0.66, y), fill=color, width=w)
    elif name == "lock":
        d.rounded_rectangle((s * 0.26, s * 0.44, s * 0.74, s * 0.84), radius=s * 0.07,
                            outline=color, width=w)
        d.arc((s * 0.36, s * 0.20, s * 0.64, s * 0.52), 180, 360, fill=color, width=w)
    elif name == "check":
        d.line((s * 0.22, s * 0.52, s * 0.42, s * 0.72), fill=color, width=w)
        d.line((s * 0.42, s * 0.72, s * 0.78, s * 0.28), fill=color, width=w)
    elif name == "star":
        pts = []
        for i in range(10):
            ang = -math.pi / 2 + i * math.pi / 5
            rad = s * (0.36 if i % 2 == 0 else 0.15)
            pts.append((c + math.cos(ang) * rad, c + math.sin(ang) * rad))
        d.polygon(pts, fill=color)
    elif name == "coin":
        d.ellipse((s * 0.18, s * 0.18, s * 0.82, s * 0.82), outline=color, width=w)
        d.ellipse((s * 0.40, s * 0.40, s * 0.60, s * 0.60), fill=color)
    elif name == "chevron":
        d.line((s * 0.36, s * 0.30, s * 0.62, s * 0.50), fill=color, width=w)
        d.line((s * 0.62, s * 0.50, s * 0.36, s * 0.70), fill=color, width=w)
    return img.resize((size, size), Image.LANCZOS)


def icon(name: str, size: int, color: tuple) -> Image.Image:
    return draw_icon(name, size, color)


# --------------------------------------------------------------- motywy ---


@dataclass
class Theme:
    key: str
    title: str
    note: str
    bg_top: str
    bg_bottom: str
    panel_top: str
    panel_bottom: str
    panel_alpha: int
    border: int
    hairline: int
    radius: int
    pad: int
    radius_row: int
    text: str
    dim: str
    muted: str
    gold: str
    gold_soft: str
    gold_deep: str
    accent: str
    glow_gain: float
    chip_alpha: int


IMPERIAL = Theme(
    key="imperial",
    title="Aurum Imperial",
    note="edytorski, gęsty, złote hairline'y, grawer",
    bg_top="#070d1a", bg_bottom="#03050c",
    panel_top="#0c1626", panel_bottom="#070e1a", panel_alpha=246,
    border=70, hairline=38, radius=12, pad=22, radius_row=10,
    text="#eef2ff", dim="#a9b6d4", muted="#7286a8",
    gold="#f4c95d", gold_soft="#ffe6a6", gold_deep="#a8791f",
    accent="#e2703a", glow_gain=0.55, chip_alpha=40,
)

AURORA = Theme(
    key="aurora",
    title="Aurora Glass",
    note="przestronny, szkło, miękkie poświaty, pill-chipy",
    bg_top="#080f20", bg_bottom="#04060f",
    panel_top="#101c31", panel_bottom="#0a1222", panel_alpha=228,
    border=90, hairline=30, radius=22, pad=30, radius_row=16,
    text="#f2f6ff", dim="#b3c0dd", muted="#7d8db0",
    gold="#f6ce6a", gold_soft="#ffeec0", gold_deep="#b98b28",
    accent="#ff8a5c", glow_gain=1.15, chip_alpha=52,
)


# ----------------------------------------------------------- tło i rama ---


def background(theme: Theme, world: str = "mars") -> Image.Image:
    src = Image.open(ASSETS / f"bg_{world}.png").convert("RGB")
    src = src.resize((W, int(src.height * W / src.width)), Image.LANCZOS)
    top = max(0, (src.height - H) // 2 - 40)
    bg = src.crop((0, top, W, top + H)).convert("RGBA")
    # przygaszenie pod panele + winieta
    shade = Image.new("RGBA", (W, H), hx(theme.bg_bottom, 96))
    bg = Image.alpha_composite(bg, shade)
    mask = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(mask)
    md.ellipse((-W * 0.25, -H * 0.45, W * 1.25, H * 1.45), fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(240))
    dark = Image.new("RGBA", (W, H), hx("#02040a", 190))
    dark.putalpha(mask.point(lambda v: 190 - int(v * 0.55)))
    bg = Image.alpha_composite(bg, dark)
    return bg


def header(img: Image.Image, theme: Theme, x0: int, width: int) -> int:
    d = ImageDraw.Draw(img)
    logo = Image.open(ASSETS / "logo.png").convert("RGBA").resize((74, 74), Image.LANCZOS)
    halo = radial(150, hx(theme.gold, 90), power=2.2)
    img.alpha_composite(halo, (x0 - 38, 14))
    img.alpha_composite(logo, (x0, 26))
    title_font = font("InterDisplay-SemiBold.ttf", 40)
    tracked(d, (x0 + 96, 26), "AURUMFALL", title_font, hx(theme.gold_soft), 2.2)
    text(d, (x0 + 98, 78), "Klikaj monetę, kupuj ulepszenia i podróżuj przez kolejne światy.",
         font("Inter-Regular.ttf", 16), hx(theme.dim))
    # prawa strona: konto i język
    chip_font = font("Inter-Medium.ttf", 14)
    cx = x0 + width
    for label, wch in (("PL", 46), ("Konto", 92)):
        cx -= wch
        box = panel((wch, 34), 10, hx(theme.panel_top, 200), hx(theme.panel_bottom, 200),
                    hx(theme.gold, 60))
        place(img, box, (cx, 44), shadow=False)
        text(d, (cx + wch / 2, 56), label, chip_font, hx(theme.dim), anchor="ma")
        cx -= 12
    d.line((x0, 118, x0 + width, 118), fill=hx(theme.gold, theme.hairline), width=1)
    return 118


def footer(img: Image.Image, theme: Theme, x0: int, width: int) -> None:
    d = ImageDraw.Draw(img)
    f = font("Inter-Regular.ttf", 13)
    text(d, (x0 + 4, H - 34), "Zebrano łącznie 2,41 mln  ·  kliknięć 7 647  ·  2,15 tys. / s",
         f, hx(theme.muted))
    text(d, (x0 + width - 4, H - 34), "Aurumfall 2.8  ·  F11 pełny ekran",
         f, hx(theme.muted), anchor="ra")


def chip(
    img: Image.Image,
    theme: Theme,
    xy: tuple[int, int],
    label: str,
    active: bool = False,
    icon_name: str | None = None,
    size: tuple[int, int] | None = None,
) -> tuple[int, int]:
    f = font("Inter-SemiBold.ttf", 14)
    w = size[0] if size else int(ImageDraw.Draw(img).textlength(label, font=f)) + 34
    h = size[1] if size else 32
    top = hx(theme.gold, 46) if active else hx(theme.panel_top, 210)
    bottom = hx(theme.gold_deep, 60) if active else hx(theme.panel_bottom, 210)
    box = panel((w, h), min(theme.radius_row, h // 2), top, bottom,
                hx(theme.gold, 150 if active else 55))
    place(img, box, xy, shadow=False)
    d = ImageDraw.Draw(img)
    tx = xy[0] + w / 2
    if icon_name:
        ic = icon(icon_name, 16, hx(theme.gold_soft if active else theme.dim))
        img.alpha_composite(ic, (int(xy[0] + 12), int(xy[1] + (h - 16) / 2)))
        tx = xy[0] + 12 + 16 + (w - 28) / 2 + 2
    text(d, (tx, xy[1] + h / 2), label, f,
         hx(theme.gold_soft if active else theme.dim), anchor="mm")
    return w, h


def progress(img: Image.Image, xy: tuple[int, int], size: tuple[int, int],
             ratio: float, theme: Theme, gold: bool = True) -> None:
    w, h = size
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((xy[0], xy[1], xy[0] + w, xy[1] + h), radius=h // 2,
                        fill=hx("#1b2a44", 120))
    if ratio > 0:
        fill_w = max(h, int(w * min(1.0, ratio)))
        bar = Image.new("RGBA", (fill_w, h), (0, 0, 0, 0))
        bd = ImageDraw.Draw(bar)
        bd.rounded_rectangle((0, 0, fill_w - 1, h - 1), radius=h // 2,
                             fill=hx(theme.gold if gold else theme.accent))
        img.alpha_composite(bar, xy)


# ------------------------------------------------------------- ekran gry ---


def arena_panel(theme: Theme, width: int, height: int) -> Image.Image:
    pad = theme.pad
    card = panel((width, height), theme.radius,
                 hx(theme.panel_top, theme.panel_alpha),
                 hx(theme.panel_bottom, theme.panel_alpha),
                 hx(theme.gold, theme.border), hx(theme.gold, 55), int(18 * theme.glow_gain))
    img = card.copy()
    d = ImageDraw.Draw(img)

    # --- baner świata z planetą
    banner_h = 150
    banner = panel((width - pad * 2, banner_h), theme.radius_row,
                   hx("#0b1830", 255), hx("#060d18", 255), hx(theme.gold, 40))
    img.alpha_composite(banner, (pad, pad))
    planet = planet_sprite("mars", 108, hx(theme.accent, 120), theme.glow_gain)
    img.alpha_composite(planet, (width - pad - 128, pad - 14))
    text(d, (pad + 22, pad + 28), "MARS", font("InterDisplay-SemiBold.ttf", 30),
         hx(theme.gold_soft), anchor="la")
    text(d, (pad + 22, pad + 70), "Rdzawe pustynie i czerwony pył.",
         font("Inter-Regular.ttf", 15), hx(theme.dim))
    box = panel((96, 28), 14, hx(theme.accent, 120), hx(theme.accent, 60), hx(theme.accent, 170))
    place(img, box, (pad + 22, pad + 104), shadow=False)
    text(d, (pad + 70, pad + 118), "×4", font("IBMPlexMono-SemiBold.ttf", 15),
         hx("#ffd9c7"), anchor="mm")

    # --- licznik
    y = pad + banner_h + 26
    text(d, (width / 2, y + 6), "2 413 902", font("IBMPlexMono-SemiBold.ttf", 62),
         hx(theme.text), anchor="ma")
    text(d, (width / 2, y + 78), "monet", font("Inter-Medium.ttf", 16), hx(theme.muted), anchor="ma")
    text(d, (width / 2, y + 104), "+2,15 tys. / s   ·   klik +41", font("Inter-Regular.ttf", 15),
         hx(theme.dim), anchor="ma")

    # --- moneta
    coin_size = 208
    coin = coin_sprite(coin_size, hx(theme.gold), hx(theme.gold_deep), hx(theme.gold_soft))
    img.alpha_composite(coin, (int(width / 2 - coin_size / 2), y + 132))

    # --- przyciski
    by = y + 132 + coin_size + 26
    bw = (width - pad * 2 - 12) / 2
    for index, (label, primary) in enumerate((("Szał ×5", True), ("Rebirth", False))):
        bx = pad + index * (bw + 12)
        top = hx(theme.gold, 210) if primary else hx(theme.panel_top, 235)
        bottom = hx(theme.gold_deep, 190) if primary else hx(theme.panel_bottom, 235)
        box = panel((int(bw), 46), theme.radius_row, top, bottom,
                    hx(theme.gold_soft if primary else theme.gold, 140 if primary else 55))
        place(img, box, (int(bx), int(by)), shadow=False)
        text(d, (int(bx + bw / 2), int(by + 23)), label, font("Inter-SemiBold.ttf", 16),
             hx("#241703" if primary else theme.text), anchor="mm")

    # --- pasek rebirthu
    py = by + 64
    text(d, (pad, py), "Postęp rebirthu", font("Inter-Medium.ttf", 13), hx(theme.muted))
    text(d, (width - pad, py), "1 / 25,0 mln", font("IBMPlexMono-Medium.ttf", 13),
         hx(theme.dim), anchor="ra")
    progress(img, (pad, int(py + 22)), (width - pad * 2, 8), 0.18, theme, gold=False)

    # --- karta dziennej nagrody
    dy = py + 52
    daily = panel((width - pad * 2, 62), theme.radius_row,
                  hx(theme.gold, 34), hx(theme.panel_bottom, 230), hx(theme.gold, 90))
    place(img, daily, (pad, int(dy)), shadow=False)
    ico = icon("star", 26, hx(theme.gold_soft))
    img.alpha_composite(ico, (pad + 16, int(dy + 18)))
    text(d, (pad + 54, int(dy + 14)), "Nagroda dzienna — dzień 1", font("Inter-SemiBold.ttf", 15),
         hx(theme.gold_soft))
    text(d, (pad + 54, int(dy + 34)), "Odbierz 12,5 tys. monet", font("Inter-Regular.ttf", 13),
         hx(theme.muted))
    box = panel((78, 30), 15, hx(theme.gold, 220), hx(theme.gold_deep, 200), hx(theme.gold_soft, 200))
    place(img, box, (width - pad - 94, int(dy + 16)), shadow=False)
    text(d, (width - pad - 55, int(dy + 31)), "Odbierz", font("Inter-SemiBold.ttf", 12),
         hx("#241703"), anchor="mm")

    # --- następny świat (wypełnia dół panelu i daje cel)
    ny = dy + 78
    if ny + 52 < height - pad:
        nxt = panel((width - pad * 2, 56), theme.radius_row,
                    hx(theme.panel_top, 200), hx(theme.panel_bottom, 200), hx(theme.gold, 40))
        place(img, nxt, (pad, int(ny)), shadow=False)
        mini = planet_art("saturn", 34)
        img.alpha_composite(mini, (pad + 12, int(ny + 11)))
        text(d, (pad + 56, int(ny + 12)), "Następny świat: Saturn",
             font("Inter-SemiBold.ttf", 13), hx(theme.dim))
        text(d, (pad + 56, int(ny + 32)), "2,41 / 5,00 mln monet",
             font("IBMPlexMono-Medium.ttf", 11), hx(theme.muted))
        progress(img, (width - pad - 128, int(ny + 26)), (112, 4), 0.48, theme)
    return img


def upgrade_row(theme: Theme, width: int, name: str, bonus: str, price: str,
                ratio: float, affordable: bool, icon_name: str,
                last: bool = False) -> Image.Image:
    card = theme.key == "aurora"
    h = 76 if card else 78
    if card:
        row = panel((width, h), theme.radius_row,
                    hx(theme.panel_top, 235 if affordable else 190),
                    hx(theme.panel_bottom, 235 if affordable else 190),
                    hx(theme.gold, 120 if affordable else 26),
                    hx(theme.gold, 40) if affordable else None, 22)
        img = row.copy()
    else:
        img = Image.new("RGBA", (width, h), (0, 0, 0, 0))
        if affordable:
            glowline = Image.new("RGBA", (width, h), (0, 0, 0, 0))
            gd = ImageDraw.Draw(glowline)
            gd.rectangle((0, 8, width, h - 8), fill=hx(theme.gold, 16))
            img.alpha_composite(glowline.filter(ImageFilter.GaussianBlur(10)))
    d = ImageDraw.Draw(img)
    # medalion z ikoną
    med = 44
    top = hx(theme.gold, 70) if affordable else hx("#1b2a44", 110)
    bot = hx(theme.gold_deep, 50) if affordable else hx("#0a1220", 200)
    box = panel((med, med), 12, top, bot, hx(theme.gold, 120 if affordable else 40))
    place(img, box, (16, (h - med) // 2), shadow=False)
    ico = icon(icon_name, 22, hx(theme.gold_soft if affordable else theme.muted))
    img.alpha_composite(ico, (16 + (med - 22) // 2, (h - 22) // 2))
    # nazwa i bonus
    text(d, (74, 16), name, font("Inter-SemiBold.ttf", 17),
         hx(theme.text if affordable else theme.dim))
    text(d, (74, 40), bonus, font("Inter-Regular.ttf", 13), hx(theme.muted))
    # cena
    text(d, (width - 96, h / 2 - 8), price, font("IBMPlexMono-SemiBold.ttf", 17),
         hx(theme.gold_soft if affordable else theme.muted), anchor="ra")
    text(d, (width - 96, h / 2 + 12), "monet", font("Inter-Regular.ttf", 11),
         hx(theme.muted), anchor="ra")
    # przycisk kup
    bw, bh = 68, 30
    bx, by = width - 82, (h - bh) // 2
    active = affordable
    box = panel((bw, bh), 8 if theme.key == "imperial" else 12,
                hx(theme.gold, 220) if active else hx("#0b1524", 235),
                hx(theme.gold_deep, 200) if active else hx("#070e18", 235),
                hx(theme.gold_soft, 180) if active else hx("#24344f", 200))
    place(img, box, (bx, by), shadow=False)
    text(d, (bx + bw / 2, by + bh / 2), "KUP", font("Inter-SemiBold.ttf", 12),
         hx("#241703" if active else theme.muted), anchor="mm")
    # pasek dostępności (krótki, pod bonusem — nie udaje podkreślenia wiersza)
    progress(img, (74, h - 11), (150, 3), ratio, theme, gold=affordable)
    if not card:
        d.line((0, h - 1, width, h - 1), fill=hx("#1b2a44", 105 if not last else 0))
        d.line((22, 0, width - 22, 0), fill=hx(theme.gold, 22))
    return img


TABS = [("bolt", "Ulepszenia"), ("planet", "Światy"), ("scroll", "Questy"),
        ("trophy", "Osiągnięcia"), ("users", "Gracze"), ("chart", "Statystyki"),
        ("gear", "Ustawienia")]


def tab_bar(img: Image.Image, theme: Theme, pad: int, active: str) -> int:
    """Pasek zakładek: ikona + etykieta, aktywna podświetlona."""
    d = ImageDraw.Draw(img)
    fnt = font("Inter-SemiBold.ttf", 15)
    x, ty = pad, pad - 4
    for key, label in TABS:
        on = label == active
        wid = int(d.textlength(label, font=fnt)) + 34
        if on:
            if theme.key == "aurora":
                box = panel((wid + 16, 38), 19, hx(theme.gold, 46), hx(theme.gold_deep, 40),
                            hx(theme.gold, 130))
                place(img, box, (x - 8, ty - 6), shadow=False)
            else:
                d.rectangle((x - 2, ty + 32, x + wid, ty + 33), fill=hx(theme.gold, 210))
        ico = icon(key, 17, hx(theme.gold_soft if on else theme.muted))
        img.alpha_composite(ico, (x + 2, ty + 6))
        text(d, (x + 26, ty), label, fnt, hx(theme.gold_soft if on else theme.dim))
        if label == "Ulepszenia":
            bx = x + 26 + int(d.textlength(label, font=fnt)) + 9
            d.ellipse((bx, ty + 3, bx + 16, ty + 19), fill=hx(theme.gold, 215))
            text(d, (bx + 8, ty + 11), "3", font("Inter-Bold.ttf", 10), hx("#241703"), anchor="mm")
        x += wid + (18 if theme.key == "aurora" else 10)
    return ty + 40


def shop_panel(theme: Theme, width: int, height: int) -> Image.Image:
    pad = theme.pad
    card = panel((width, height), theme.radius,
                 hx(theme.panel_top, theme.panel_alpha),
                 hx(theme.panel_bottom, theme.panel_alpha),
                 hx(theme.gold, theme.border), hx(theme.gold, 55), int(18 * theme.glow_gain))
    img = card.copy()
    base = tab_bar(img, theme, pad, "Ulepszenia")
    d = ImageDraw.Draw(img)

    # pasek kupowania
    my = base + 10
    text(d, (pad, my + 8), "Kup:", font("Inter-Medium.ttf", 14), hx(theme.muted))
    cx = pad + 48
    for label, act in (("×1", True), ("×10", False), ("Max", False)):
        w, _h = chip(img, theme, (cx, my), label, active=act)
        cx += w + 8
    chip(img, theme, (width - pad - 186, my), "Kup na co stać", icon_name="coin")
    d = ImageDraw.Draw(img)

    rows = [
        ("bolt", "Więższy klik", "+1 moneta za kliknięcie", "10", 0.92, True),
        ("coin", "Autoklik", "+0,5 monety na sekundę", "60", 0.74, True),
        ("star", "Podwójny klik", "+4 monety za kliknięcie", "150", 0.41, True),
        ("gear", "Kopalnia", "+8 monet na sekundę", "800", 0.22, False),
        ("chart", "Fabryka", "+25 monet na sekundę", "5,0 tys.", 0.12, False),
        ("trophy", "Bank", "+12 za klik +120 na sekundę", "20,0 tys.", 0.05, False),
        ("planet", "Giełda", "+80 monet na sekundę", "120 tys.", 0.02, False),
        ("users", "Wieżowiec", "+250 monet na sekundę", "800 tys.", 0.01, False),
    ]
    if theme.key == "aurora":
        rows = rows[:7]
    gap = 8 if theme.key == "aurora" else 6
    ry = my + 46
    for index, (icon_name, name, bonus, price, ratio, ok) in enumerate(rows):
        row = upgrade_row(theme, width - pad * 2, name, bonus, price, ratio, ok, icon_name,
                          last=index == len(rows) - 1)
        img.alpha_composite(row, (pad, int(ry)))
        ry += row.height + gap

    # stopka: postęp sklepu i następny próg
    fy = height - pad - 22
    d = ImageDraw.Draw(img)
    text(d, (pad, fy - 4), "Kupiono 12 z 18 ulepszeń", font("Inter-Regular.ttf", 13), hx(theme.muted))
    text(d, (width - pad, fy - 4), "Następny tier: 3,2 tys. monet",
         font("IBMPlexMono-Medium.ttf", 13), hx(theme.dim), anchor="ra")
    progress(img, (pad, fy + 18), (width - pad * 2, 4), 0.66, theme)
    return img


WORLD_CARDS = [
    ("mars", "Mars", "Rdzawe pustynie i czerwony pył.", "×4", "aktywny", ""),
    ("saturn", "Saturn", "Pierścienie z lodu i światła.", "×7", "kup", "5,0 mln"),
    ("galaxy", "Galaktyka", "Monety krążą jak gwiazdy.", "×12", "zamknięty", "3 pkt rebirth"),
    ("nebula", "Mgławica", "Kolorowe gazy i młode gwiazdy.", "×20", "zamknięty", "6 pkt rebirth"),
    ("quasar", "Kwazar", "Światło jaśniejsze niż galaktyka.", "×32", "zamknięty", "9 pkt rebirth"),
    ("void", "Pustka", "Kraniec mapy i ciężkie monety.", "×50", "zamknięty", "12 pkt rebirth"),
]


def fit(d: ImageDraw.ImageDraw, value: str, fnt: ImageFont.FreeTypeFont, max_w: float) -> str:
    if d.textlength(value, font=fnt) <= max_w:
        return value
    while value and d.textlength(value + "…", font=fnt) > max_w:
        value = value[:-1]
    return value + "…"


def world_card(theme: Theme, width: int, height: int, spec: tuple) -> Image.Image:
    world, name, desc, mult, state, cost = spec
    card = panel((width, height), theme.radius_row,
                 hx(theme.panel_top, 235), hx(theme.panel_bottom, 235),
                 hx(theme.gold, 120 if state == "kup" else (64 if state == "aktywny" else 24)),
                 hx(theme.gold, 45) if state == "kup" else None, 20)
    img = card.copy()
    d = ImageDraw.Draw(img)
    size = 118
    px = 22
    py = int(height / 2 - size / 2)
    halo = radial(size * 2, hx(theme.accent if world == "mars" else theme.gold, 90),
                  power=2.4)
    if state == "zamknięty":
        halo.putalpha(halo.split()[3].point(lambda v: int(v * 0.35)))
    img.alpha_composite(halo, (px + size // 2 - size, py + size // 2 - size))
    planet = planet_art(world, size)
    if state == "zamknięty":
        planet.putalpha(planet.split()[3].point(lambda v: int(v * 0.45)))
    img.alpha_composite(planet, (px, py))
    if state == "zamknięty":
        lock = icon("lock", 26, hx(theme.gold_soft, 220))
        img.alpha_composite(lock, (px + size // 2 - 13, py + size // 2 - 13))
    tx = px + size + 18
    right = 88 if state == "aktywny" else 128
    top = int(height / 2 - 52)
    title_font = font("InterDisplay-SemiBold.ttf", 25)
    text(d, (tx, top), name, title_font, hx(theme.text if state != "zamknięty" else theme.dim))
    desc_font = font("Inter-Regular.ttf", 13)
    text(d, (tx, top + 38), fit(d, desc, desc_font, width - tx - right), desc_font,
         hx(theme.muted))
    box = panel((62, 24), 12, hx(theme.gold, 60), hx(theme.gold_deep, 40), hx(theme.gold, 110))
    place(img, box, (tx, top + 66), shadow=False)
    text(d, (tx + 31, top + 78), mult, font("IBMPlexMono-SemiBold.ttf", 13),
         hx(theme.gold_soft), anchor="mm")
    # prawa kolumna: stan i akcja
    if state == "aktywny":
        badge = panel((84, 22), 11, hx(theme.gold, 40), hx(theme.gold_deep, 30),
                      hx(theme.gold, 120))
        place(img, badge, (width - 22 - 84, 22), shadow=False)
        text(d, (width - 22 - 42, 33), "AKTYWNY", font("Inter-Bold.ttf", 10),
             hx(theme.gold_soft), anchor="mm")
    else:
        bw, bh = 104, 32
        bx, by = width - 22 - bw, height - 20 - bh
        active = state == "kup"
        box = panel((bw, bh), 9, hx(theme.gold, 210 if active else 20),
                    hx(theme.gold_deep, 190 if active else 20),
                    hx(theme.gold_soft, 160 if active else 26))
        place(img, box, (bx, by), shadow=False)
        text(d, (bx + bw / 2, by + bh / 2), "ODBLOK" if active else "ZAMKNIĘTY",
             font("Inter-SemiBold.ttf", 11), hx("#241703" if active else theme.muted), anchor="mm")
        text(d, (width - 22, 24), cost, font("IBMPlexMono-Medium.ttf", 13),
             hx(theme.gold_soft if active else theme.dim), anchor="ra")
    return img


def worlds_panel(theme: Theme, width: int, height: int) -> Image.Image:
    pad = theme.pad
    card = panel((width, height), theme.radius,
                 hx(theme.panel_top, theme.panel_alpha),
                 hx(theme.panel_bottom, theme.panel_alpha),
                 hx(theme.gold, theme.border), hx(theme.gold, 55), int(18 * theme.glow_gain))
    img = card.copy()
    base = tab_bar(img, theme, pad, "Światy")
    d = ImageDraw.Draw(img)
    text(d, (pad, base + 8), "11 światów  ·  odblokowano 1", font("Inter-Regular.ttf", 13),
         hx(theme.muted))
    chip(img, theme, (width - pad - 172, base + 4), "Sklep prestiżu",
         icon_name="star", size=(172, 32))
    d = ImageDraw.Draw(img)
    cols = 2
    grid_w = (width - pad * 2 - 14) // cols
    card_h = 196 if theme.key == "imperial" else 188
    top = base + 44
    for index, spec in enumerate(WORLD_CARDS):
        wx = pad + (index % cols) * (grid_w + 14)
        wy = top + (index // cols) * (card_h + 12)
        img.alpha_composite(world_card(theme, grid_w, card_h, spec), (wx, int(wy)))
    # pasek postępu do następnego świata
    fy = height - pad - 26
    d = ImageDraw.Draw(img)
    text(d, (pad, fy - 6), "Do Saturna brakuje 2,6 mln monet",
         font("Inter-Regular.ttf", 13), hx(theme.muted))
    text(d, (width - pad, fy - 6), "2,41 / 5,00 mln", font("IBMPlexMono-Medium.ttf", 13),
         hx(theme.dim), anchor="ra")
    progress(img, (pad, fy + 16), (width - pad * 2, 4), 0.48, theme)
    return img


def render_main(theme: Theme) -> Image.Image:
    img = background(theme)
    width, height = 1500, 880
    x0 = (W - width) // 2
    y0 = 136
    header(img, theme, x0, width)
    arena_w = 470 if theme.key == "imperial" else 486
    gap = 26
    arena = arena_panel(theme, arena_w, height)
    shop = shop_panel(theme, width - arena_w - gap, height)
    place(img, arena, (x0, y0))
    place(img, shop, (x0 + arena_w + gap, y0))
    footer(img, theme, x0, width)
    return img


def render_worlds(theme: Theme) -> Image.Image:
    img = background(theme)
    width, height = 1500, 880
    x0 = (W - width) // 2
    y0 = 136
    header(img, theme, x0, width)
    arena_w = 430
    gap = 26
    arena = arena_panel(theme, arena_w, height)
    panel_w = width - arena_w - gap
    arena_art = arena
    worlds = worlds_panel(theme, panel_w, height)
    place(img, arena_art, (x0, y0))
    place(img, worlds, (x0 + arena_w + gap, y0))
    footer(img, theme, x0, width)
    return img


# ------------------------------------------------------- arkusz stylu ---


def render_style(theme: Theme) -> Image.Image:
    img = Image.new("RGBA", (1400, 1000), hx("#05080f"))
    d = ImageDraw.Draw(img)
    text(d, (48, 40), theme.title, font("InterDisplay-Bold.ttf", 40), hx(theme.gold_soft))
    text(d, (48, 92), theme.note, font("Inter-Regular.ttf", 17), hx(theme.dim))
    # paleta
    swatches = [
        ("tło", theme.bg_bottom), ("płyta", theme.panel_top), ("linia", "#1f2f4e"),
        ("złoto ciemne", theme.gold_deep), ("złoto", theme.gold), ("złoto jasne", theme.gold_soft),
        ("tekst", theme.text), ("tekst dim", theme.dim), ("akcent świata", theme.accent),
    ]
    x = 48
    for label, color in swatches:
        box = panel((128, 96), 12, hx(color, 255), hx(color, 255), hx("#ffffff", 30))
        place(img, box, (x, 150), shadow=False)
        text(d, (x + 6, 256), label, font("Inter-Regular.ttf", 12), hx(theme.muted))
        x += 140
    # typografia
    text(d, (48, 310), "Typografia", font("Inter-SemiBold.ttf", 15), hx(theme.muted))
    text(d, (48, 336), "2 413 902", font("IBMPlexMono-SemiBold.ttf", 54), hx(theme.text))
    text(d, (48, 400), "InterDisplay SemiBold 40 — nagłówki", font("InterDisplay-SemiBold.ttf", 28),
         hx(theme.text))
    text(d, (48, 440), "Inter SemiBold 17 — nazwy, akcje", font("Inter-SemiBold.ttf", 17),
         hx(theme.gold_soft))
    text(d, (48, 470), "Inter Regular 15 — opisy, treść", font("Inter-Regular.ttf", 15),
         hx(theme.dim))
    text(d, (48, 496), "IBM Plex Mono 17 — liczby, ceny, timery",
         font("IBMPlexMono-Medium.ttf", 17), hx(theme.text))
    # przyciski
    text(d, (48, 548), "Przyciski i chipy", font("Inter-SemiBold.ttf", 15), hx(theme.muted))
    bx = 48
    for label, primary in (("KUP", True), ("Anuluj", False)):
        box = panel((132, 46), theme.radius_row, hx(theme.gold, 210) if primary else hx(theme.panel_top, 235),
                    hx(theme.gold_deep, 190) if primary else hx(theme.panel_bottom, 235),
                    hx(theme.gold_soft if primary else theme.gold, 150 if primary else 55))
        place(img, box, (bx, 578), shadow=False)
        text(d, (bx + 66, 601), label, font("Inter-SemiBold.ttf", 16),
             hx("#241703" if primary else theme.text), anchor="mm")
        bx += 148
    chip(img, theme, (bx, 584), "×10", active=True)
    chip(img, theme, (bx + 70, 584), "Max", active=False)
    # panel + wiersz + pasek
    text(d, (48, 660), "Płyta, wiersz, pasek", font("Inter-SemiBold.ttf", 15), hx(theme.muted))
    sample = upgrade_row(theme, 620, "Podwójny klik", "+4 monety za kliknięcie", "150", 0.62, True, "star")
    img.alpha_composite(sample, (48, 690))
    sample2 = upgrade_row(theme, 620, "Bank", "+12 za klik +120 na sekundę", "20,0 tys.", 0.08, False, "trophy")
    img.alpha_composite(sample2, (48, 690 + sample.height + 10))
    # ikony
    text(d, (700, 310), "Ikony (liniowe, 2 px, jedna grubość)", font("Inter-SemiBold.ttf", 15),
         hx(theme.muted))
    names = ["bolt", "planet", "scroll", "trophy", "users", "chart", "gear", "coin", "star",
             "lock", "check", "chevron"]
    for i, name in enumerate(names):
        ix = 700 + (i % 6) * 78
        iy = 344 + (i // 6) * 78
        box = panel((64, 64), 14, hx(theme.panel_top, 230), hx(theme.panel_bottom, 230),
                    hx(theme.gold, 40))
        place(img, box, (ix, iy), shadow=False)
        img.alpha_composite(icon(name, 28, hx(theme.gold_soft)), (ix + 18, iy + 18))
    # planeta
    text(d, (700, 500), "Planeta (1024 px, halo, terminатор)", font("Inter-SemiBold.ttf", 15),
         hx(theme.muted))
    planet = planet_sprite("mars", 300, hx(theme.accent, 110), theme.glow_gain)
    img.alpha_composite(planet.resize((360, 360), Image.LANCZOS), (690, 530))
    return img.convert("RGB")


HYBRID = Theme(
    key="hybrid",
    title="Aurumfall — Hybrid",
    note="szkło Aurora + gęstość Imperial: poświata bez rozwlekłości",
    bg_top="#070d1a", bg_bottom="#03050c",
    panel_top="#0d1929", panel_bottom="#080f1c", panel_alpha=236,
    border=78, hairline=36, radius=16, pad=24, radius_row=11,
    text="#eef2ff", dim="#aab7d5", muted="#7488aa",
    gold="#f4c95d", gold_soft="#ffe6a6", gold_deep="#a8791f",
    accent="#e2703a", glow_gain=0.85, chip_alpha=44,
)


def avatar_circle(name: str, size: int, theme: Theme, ring: bool = True) -> Image.Image:
    img = Image.open(ASSETS / f"avatar_{name}.png").convert("RGBA").resize((size, size),
                                                                          Image.LANCZOS)
    mask = Image.new("L", (size * 3, size * 3), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size * 3 - 1, size * 3 - 1), fill=255)
    mask = mask.resize((size, size), Image.LANCZOS)
    out = Image.new("RGBA", (size + 8, size + 8), (0, 0, 0, 0))
    if ring:
        d = ImageDraw.Draw(out)
        d.ellipse((0, 0, size + 7, size + 7), fill=hx(theme.gold_deep, 180))
        d.ellipse((1, 1, size + 6, size + 6), fill=hx("#0a1220", 255))
    img.putalpha(mask)
    out.alpha_composite(img, (4, 4))
    return out


def toggle_widget(img: Image.Image, theme: Theme, x: int, y: int, on: bool) -> None:
    w, h = 46, 24
    box = panel((w, h), 12, hx(theme.gold, 210 if on else 30), hx(theme.gold_deep, 190 if on else 30),
                hx(theme.gold_soft, 150 if on else 40))
    place(img, box, (x, y), shadow=False)
    knob = 18
    kx = x + (w - knob - 3 if on else 3)
    d = ImageDraw.Draw(img)
    d.ellipse((kx, y + 3, kx + knob, y + 3 + knob),
              fill=hx("#fff6dc") if on else hx(theme.muted))


def slider_widget(img: Image.Image, theme: Theme, x: int, y: int, width: int, value: float) -> None:
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((x, y, x + width, y + 6), radius=3, fill=hx("#1b2a44", 150))
    fill_w = int(width * value)
    if fill_w > 6:
        d.rounded_rectangle((x, y, x + fill_w, y + 6), radius=3, fill=hx(theme.gold))
    kx = x + fill_w
    glow = radial(46, hx(theme.gold, 120), power=2.0)
    img.alpha_composite(glow, (kx - 23, y + 3 - 23))
    d.ellipse((kx - 9, y - 6, kx + 9, y + 12), fill=hx(theme.gold_soft),
              outline=hx(theme.gold_deep), width=2)


def panel_shell(theme: Theme, width: int, height: int) -> Image.Image:
    card = panel((width, height), theme.radius,
                 hx(theme.panel_top, theme.panel_alpha),
                 hx(theme.panel_bottom, theme.panel_alpha),
                 hx(theme.gold, theme.border), hx(theme.gold, 50), int(18 * theme.glow_gain))
    return card.copy()


def section_label(img: Image.Image, x: int, y: int, value: str, theme: Theme,
                  action: str | None = None) -> None:
    d = ImageDraw.Draw(img)
    tracked(d, (x, y), value.upper(), font("Inter-SemiBold.ttf", 11), hx(theme.muted), 1.6)
    if action:
        text(d, (img.width - 24, y - 1), action, font("Inter-Medium.ttf", 12), hx(theme.gold_soft),
             anchor="ra")


def task_row(theme: Theme, width: int, name: str, desc: str, ratio: float, reward: str,
             done: bool = False) -> Image.Image:
    h = 74
    img = Image.new("RGBA", (width, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    text(d, (0, 8), name, font("Inter-SemiBold.ttf", 16), hx(theme.text if not done else theme.dim))
    text(d, (0, 32), desc, font("Inter-Regular.ttf", 12), hx(theme.muted))
    if done:
        chip(img, theme, (width - 92, 12), "GOTOWE", active=True, size=(92, 26))
    else:
        cw = int(d.textlength(reward, font=font("Inter-SemiBold.ttf", 13))) + 26
        chip(img, theme, (width - cw, 12), reward, size=(cw, 26))
        bar_w = 260
        progress(img, (0, 58), (bar_w, 4), ratio, theme)
        text(d, (bar_w + 12, 52), f"{int(ratio * 100)}%",
             font("IBMPlexMono-Medium.ttf", 12), hx(theme.dim))
    d.line((0, h - 1, width, h - 1), fill=hx("#1b2a44", 90))
    return img


def quests_panel(theme: Theme, width: int, height: int) -> Image.Image:
    pad = theme.pad
    img = panel_shell(theme, width, height)
    base = tab_bar(img, theme, pad, "Questy")
    d = ImageDraw.Draw(img)
    text(d, (pad, base + 10), "Na dziś — 1 z 3 gotowe, nowa pula po północy",
         font("Inter-Regular.ttf", 13), hx(theme.muted))
    section_label(img, pad, base + 44, "Zadania dnia", theme, "3 / 3")
    y = base + 68
    for name, desc, ratio, reward, done in (
        ("Kliknij 250 razy", "Zostały 92 kliknięcia", 0.63, "+1 800", False),
        ("Kup 3 ulepszenia", "Wykonane", 1.0, "+2 400", True),
        ("Zagraj 10 minut", "Zostało 6 min 30 s", 0.35, "+3 000", False),
    ):
        row = task_row(theme, width - pad * 2, name, desc, ratio, reward, done)
        img.alpha_composite(row, (pad, int(y)))
        y += row.height + 4
    section_label(img, pad, int(y + 16), "Kamienie milowe", theme, "3 / 18")
    y += 40
    for name, desc, ratio, reward in (
        ("Pierwsze 10 tys. monet", "+0,5% dochodu na zawsze", 1.0, "+0,5%"),
        ("Odkryj Księżyc", "+0,5% dochodu na zawsze", 1.0, "+0,5%"),
        ("Sto rebirthów", "Postęp 24 / 100", 0.24, "+0,5%"),
    ):
        row = task_row(theme, width - pad * 2, name, desc, ratio, reward, ratio >= 1.0)
        img.alpha_composite(row, (pad, int(y)))
        y += row.height + 4
    text(d, (pad, height - 42), "Quest tygodniowy: zarób 25 mln monet — 12 / 25 mln",
         font("Inter-Regular.ttf", 13), hx(theme.dim))
    progress(img, (pad, height - 20), (width - pad * 2, 4), 0.48, theme)
    return img


ACHIEVEMENTS = [
    ("star", "Pierwszy klik", "Zacznij przygodę", 1.0),
    ("bolt", "Setka", "100 kliknięć", 1.0),
    ("coin", "Tysiąc monet", "Zbierz 1 000 monet", 1.0),
    ("trophy", "Prestiż", "Pierwszy rebirth", 1.0),
    ("scroll", "Kolekcjoner", "Kup 10 ulepszeń", 0.70),
    ("planet", "Podróżnik", "Odwiedź 5 światów", 0.40),
    ("chart", "Milioner", "Zbierz 1 mln monet", 0.55),
    ("gear", "Maratończyk", "Graj 5 godzin", 0.32),
]


def achievement_card(theme: Theme, width: int, height: int, spec: tuple) -> Image.Image:
    icon_name, name, desc, ratio = spec
    done = ratio >= 1.0
    card = panel((width, height), theme.radius_row,
                 hx(theme.panel_top, 235), hx(theme.panel_bottom, 235),
                 hx(theme.gold, 110 if done else 26),
                 hx(theme.gold, 40) if done else None, 18)
    img = card.copy()
    d = ImageDraw.Draw(img)
    med = 52
    top = hx(theme.gold, 90) if done else hx("#101d31", 220)
    bot = hx(theme.gold_deep, 60) if done else hx("#0a1220", 220)
    box = panel((med, med), 14, top, bot, hx(theme.gold, 130 if done else 30))
    place(img, box, (18, (height - med) // 2 - 8), shadow=False)
    ico = icon(icon_name, 26, hx(theme.gold_soft if done else theme.muted))
    img.alpha_composite(ico, (18 + (med - 26) // 2, (height - med) // 2 - 8 + (med - 26) // 2))
    tx = 18 + med + 16
    top_text = int(height / 2 - 34)
    text(d, (tx, top_text), name, font("Inter-SemiBold.ttf", 16),
         hx(theme.text if done else theme.dim))
    text(d, (tx, top_text + 26), desc, font("Inter-Regular.ttf", 12), hx(theme.muted))
    if done:
        chip(img, theme, (width - 96, top_text - 8), "+1%", active=True, size=(78, 24))
    else:
        progress(img, (tx, top_text + 52), (width - tx - 54, 4), ratio, theme, gold=False)
        text(d, (width - 22, top_text + 44), f"{int(ratio * 100)}%",
             font("IBMPlexMono-Medium.ttf", 11), hx(theme.dim), anchor="ra")
    return img


def achievements_panel(theme: Theme, width: int, height: int) -> Image.Image:
    pad = theme.pad
    img = panel_shell(theme, width, height)
    base = tab_bar(img, theme, pad, "Osiągnięcia")
    d = ImageDraw.Draw(img)
    text(d, (pad, base + 10), "22 osiągnięcia  ·  odblokowano 14  ·  każde daje +1% dochodu",
         font("Inter-Regular.ttf", 13), hx(theme.muted))
    cols = 2
    gap = 14
    cw = (width - pad * 2 - gap) // cols
    ch = 128
    top = base + 44
    for index, spec in enumerate(ACHIEVEMENTS):
        cx = pad + (index % cols) * (cw + gap)
        cy = top + (index // cols) * (ch + gap)
        img.alpha_composite(achievement_card(theme, cw, ch, spec), (cx, int(cy)))
    return img


PLAYERS = [
    ("dragon", "Aurumfall", "2,41 mln", 1, True),
    ("fox", "KosmicznyLis", "18,7 mln", 4, False),
    ("owl", "NocnySowa", "15,2 mln", 3, False),
    ("wizard", "MagMonet", "11,9 mln", 3, False),
    ("bot", "Autoklik", "9,4 mln", 2, False),
    ("ninja", "CichyZysk", "7,8 mln", 2, False),
    ("panda", "Bambus", "6,1 mln", 1, False),
    ("queen", "Królowa", "5,3 mln", 1, False),
    ("alien", "Zielony", "4,8 mln", 1, False),
    ("pirate", "Kapitan", "4,1 mln", 1, False),
    ("yeti", "Mróz", "3,7 mln", 1, False),
    ("phantom", "Feniks", "3,2 mln", 1, False),
]


def players_panel(theme: Theme, width: int, height: int) -> Image.Image:
    pad = theme.pad
    img = panel_shell(theme, width, height)
    base = tab_bar(img, theme, pad, "Gracze")
    d = ImageDraw.Draw(img)
    text(d, (pad, base + 10), "Ranking globalny  ·  sezon 3  ·  1 284 graczy",
         font("Inter-Regular.ttf", 13), hx(theme.muted))
    chip(img, theme, (width - pad - 132, base + 4), "Odśwież", icon_name="chevron", size=(132, 28))
    d = ImageDraw.Draw(img)
    header_y = base + 46
    for label, x, anchor in (("#", pad + 4, "la"), ("GRACZ", pad + 62, "la"),
                             ("MONETY", width - pad - 150, "ra"),
                             ("REBIRTH", width - pad - 20, "ra")):
        tracked(d, (x, header_y), label, font("Inter-SemiBold.ttf", 10), hx(theme.muted), 1.4,
                anchor)
    d.line((pad, header_y + 20, width - pad, header_y + 20), fill=hx("#1b2a44", 120))
    y = header_y + 28
    for index, (avatar, name, coins, rebirths, me) in enumerate(PLAYERS):
        row_h = 60
        if me:
            box = panel((width - pad * 2, row_h), theme.radius_row, hx(theme.gold, 40),
                        hx(theme.gold_deep, 24), hx(theme.gold, 130))
            place(img, box, (pad, int(y)), shadow=False)
            d = ImageDraw.Draw(img)
        rank_font = font("Inter-Bold.ttf", 15)
        rank_color = {1: "#ffd76a", 2: "#cfd8ea", 3: "#e0a06a"}.get(index + 1, theme.muted)
        text(d, (pad + 8, int(y + 30)), str(index + 1), rank_font, hx(rank_color), anchor="lm")
        av = avatar_circle(avatar, 38, theme, ring=me or index < 3)
        img.alpha_composite(av, (pad + 28, int(y + 11)))
        text(d, (pad + 96, int(y + 20)), name + ("  (Ty)" if me else ""),
             font("Inter-SemiBold.ttf", 15), hx(theme.text if me else theme.dim))
        text(d, (width - pad - 150, int(y + 20)), coins, font("IBMPlexMono-SemiBold.ttf", 15),
             hx(theme.gold_soft if me else theme.text), anchor="ra")
        text(d, (width - pad - 20, int(y + 20)), str(rebirths),
             font("IBMPlexMono-Medium.ttf", 14), hx(theme.dim), anchor="ra")
        y += row_h + 4
    return img


def sparkline(theme: Theme, width: int, height: int, values: list[float]) -> Image.Image:
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    step = width / (len(values) - 1)
    pts = [(i * step, height - 10 - v * (height - 26)) for i, v in enumerate(values)]
    glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.line(pts, fill=hx(theme.gold, 150), width=6, joint="curve")
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(8)))
    d = ImageDraw.Draw(img)
    d.line(pts, fill=hx(theme.gold_soft), width=2, joint="curve")
    area = pts + [(width, height), (0, height)]
    shade = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    ImageDraw.Draw(shade).polygon(area, fill=hx(theme.gold, 255))
    # wypełnienie pod linią: gradient od złota do przezroczystości
    fade = Image.new("L", (1, height))
    for yy in range(height):
        fade.putpixel((0, yy), int(70 * (1 - yy / height)))
    shade.putalpha(ImageChops.multiply(shade.getchannel("A"), fade.resize((width, height))))
    img.alpha_composite(shade)
    d = ImageDraw.Draw(img)
    for gy in range(0, height, 34):
        d.line((0, gy, width, gy), fill=hx("#1b2a44", 80))
    d.line(pts, fill=hx(theme.gold_soft), width=2, joint="curve")
    d.ellipse((pts[-1][0] - 4, pts[-1][1] - 4, pts[-1][0] + 4, pts[-1][1] + 4),
              fill=hx(theme.gold_soft))
    return img


def kpi_card(theme: Theme, width: int, label: str, value: str, delta: str) -> Image.Image:
    img = panel((width, 96), theme.radius_row, hx(theme.panel_top, 235),
                hx(theme.panel_bottom, 235), hx(theme.gold, 40))
    d = ImageDraw.Draw(img)
    tracked(d, (16, 14), label.upper(), font("Inter-SemiBold.ttf", 10), hx(theme.muted), 1.4)
    text(d, (16, 36), value, font("IBMPlexMono-SemiBold.ttf", 28), hx(theme.text))
    text(d, (16, 72), delta, font("Inter-Regular.ttf", 11), hx(theme.gold_soft))
    return img


def stats_panel(theme: Theme, width: int, height: int) -> Image.Image:
    pad = theme.pad
    img = panel_shell(theme, width, height)
    base = tab_bar(img, theme, pad, "Statystyki")
    d = ImageDraw.Draw(img)
    kpis = [("Zebrano łącznie", "2,41 mln", "+18% od wczoraj"),
            ("Kliknięcia", "7 647", "+412 dziś"),
            ("Dochód", "2,15 tys./s", "+0,08 tys."),
            ("Czas gry", "4 h 12 min", "sesja: 26 min")]
    kw = (width - pad * 2 - 36) // 4
    for index, (label, value, delta) in enumerate(kpis):
        img.alpha_composite(kpi_card(theme, kw, label, value, delta), (pad + index * (kw + 12),
                                                                       base + 40))
    section_label(img, pad, base + 156, "Dochód w ostatnich 7 dniach", theme, "7 dni")
    img.alpha_composite(sparkline(theme, width - pad * 2, 150,
                                  [0.18, 0.22, 0.20, 0.34, 0.31, 0.46, 0.52, 0.49, 0.62, 0.58,
                                   0.71, 0.78]),
                        (pad, base + 182))
    # lista statystyk
    rows = [("Największy dochód", "3,80 tys./s"), ("Światy odblokowane", "1 z 11"),
            ("Ulepszenia", "12 z 18"), ("Rebirthy", "1"), ("Złote monety zebrane", "37"),
            ("Szał aktywowany", "64 razy"), ("Awatary odblokowane", "7 z 125"),
            ("Rekord kliknięć", "412 / min")]
    y = base + 360
    col_w = (width - pad * 2 - 20) // 2
    for index, (label, value) in enumerate(rows):
        cx = pad + (index % 2) * (col_w + 20)
        cy = y + (index // 2) * 44
        d.line((cx, cy + 38, cx + col_w, cy + 38), fill=hx("#1b2a44", 90))
        text(d, (cx, cy + 8), label, font("Inter-Regular.ttf", 13), hx(theme.muted))
        text(d, (cx + col_w, cy + 8), value, font("IBMPlexMono-Medium.ttf", 14), hx(theme.text),
             anchor="ra")
    # rozkład dochodu: klik vs pasywny vs szał
    section_label(img, pad, y + 196, "Skąd pochodzi dochód", theme)
    parts = (("Kliknięcia", 0.28), ("Ulepszenia", 0.52), ("Światy", 0.20))
    bx = pad
    for label, share in parts:
        bar_w = int((width - pad * 2) * share)
        bar = panel((bar_w - 6, 26), 8, hx(theme.gold, 170), hx(theme.gold_deep, 150),
                    hx(theme.gold_soft, 90))
        place(img, bar, (bx, y + 224), shadow=False)
        text(d, (bx + 10, y + 231), label, font("Inter-SemiBold.ttf", 12), hx("#241703"))
        text(d, (bx + bar_w - 16, y + 231), f"{int(share * 100)}%",
             font("IBMPlexMono-SemiBold.ttf", 12), hx("#241703"), anchor="ra")
        bx += bar_w
    return img


def profile_card(theme: Theme, width: int) -> Image.Image:
    h = 560
    img = panel((width, h), theme.radius, hx(theme.panel_top, 238), hx(theme.panel_bottom, 238),
                hx(theme.gold, 70), hx(theme.gold, 40), 20)
    d = ImageDraw.Draw(img)
    av = avatar_circle("dragon", 120, theme)
    halo = radial(200, hx(theme.gold, 90), power=2.2)
    img.alpha_composite(halo, (int(width / 2 - 100), 26))
    img.alpha_composite(av, (int(width / 2 - 64), 26))
    d = ImageDraw.Draw(img)
    text(d, (width / 2, 170), "Aurum", font("InterDisplay-SemiBold.ttf", 26), hx(theme.text),
         anchor="ma")
    chip(img, theme, (int(width / 2 - 54), 206), "RANGA: OBSERWATOR", size=(108, 24))
    d = ImageDraw.Draw(img)
    text(d, (width / 2, 246), "konto od 12 listopada 2026", font("Inter-Regular.ttf", 12),
         hx(theme.muted), anchor="ma")
    section_label(img, 18, 276, "Kosmetyki", theme, "6 / 40")
    names = ["aura_sunbeam", "aura_frost", "pet_star", "pet_kitty"]
    for index, name in enumerate(names):
        art = Image.open(ASSETS / f"{name}.png").convert("RGBA").resize((46, 46), Image.LANCZOS)
        bx = 18 + index * 58
        box = panel((52, 52), 12, hx(theme.panel_top, 230), hx(theme.panel_bottom, 230),
                    hx(theme.gold, 60))
        place(img, box, (bx, 300), shadow=False)
        img.alpha_composite(art, (bx + 3, 303))
    # ostatnie zdarzenia
    section_label(img, 18, 372, "Ostatnie zdarzenia", theme)
    events = [("Osiągnięcie", "Tysiąc monet", "2 min temu"),
              ("Świat", "Mars odblokowany", "1 h temu"),
              ("Rebirth", "Punkt prestiżu", "wczoraj")]
    ey = 400
    for kind, title, when in events:
        d.line((18, ey + 40, width - 18, ey + 40), fill=hx("#1b2a44", 80))
        text(d, (18, ey + 6), kind.upper(), font("Inter-SemiBold.ttf", 9), hx(theme.gold_soft))
        text(d, (18, ey + 20), title, font("Inter-Regular.ttf", 12), hx(theme.dim))
        text(d, (width - 18, ey + 16), when, font("Inter-Regular.ttf", 11), hx(theme.muted),
             anchor="ra")
        ey += 48
    return img


def settings_panel(theme: Theme, width: int, height: int) -> Image.Image:
    pad = theme.pad
    img = panel_shell(theme, width, height)
    base = tab_bar(img, theme, pad, "Ustawienia")
    d = ImageDraw.Draw(img)
    y = base + 34

    def block(title: str, yy: int, items: list[tuple]) -> int:
        section_label(img, pad, yy, title, theme)
        yy += 26
        for label, kind, extra in items:
            text(d, (pad, yy + 4), label, font("Inter-Regular.ttf", 14), hx(theme.dim))
            if kind == "toggle":
                toggle_widget(img, theme, width - pad - 46, yy, extra)
            elif kind == "slider":
                slider_widget(img, theme, width - pad - 190, yy + 4, 150, extra)
                text(d, (width - pad - 30, yy + 2), f"{int(extra * 100)}%",
                     font("IBMPlexMono-Medium.ttf", 12), hx(theme.muted), anchor="ra")
            elif kind == "value":
                text(d, (width - pad, yy + 4), extra, font("Inter-Medium.ttf", 13),
                     hx(theme.gold_soft), anchor="ra")
            d.line((pad, yy + 30, width - pad, yy + 30), fill=hx("#1b2a44", 80))
            yy += 38
        return yy + 10

    y = block("Audio", y, [
        ("Muzyka", "toggle", True),
        ("Muzyka — głośność", "slider", 0.45),
        ("Efekty dźwiękowe", "toggle", True),
        ("Efekty — głośność", "slider", 0.70),
    ])
    y = block("Wygląd", y, [
        ("Motyw", "value", "Aurumfall — Hybrid"),
        ("Skala interfejsu", "value", "100%   ·   80  90  100  110  125"),
        ("Język", "value", "Polski  /  English"),
        ("Ograniczone animacje", "toggle", False),
    ])
    y = block("Rozgrywka", y, [
        ("Animacje i efekty", "toggle", True),
        ("Potwierdzenie rebirthu", "toggle", True),
        ("Autozapis", "toggle", True),
    ])
    y = block("Konto", y, [
        ("Zalogowany jako", "value", "Aurum  ·  aurum@aurumfall.app"),
        ("Synchronizacja", "value", "zsynchronizowano 2 min temu"),
    ])
    block("Aktualizacje", y, [
        ("Aktualizacje automatyczne", "toggle", True),
        ("Sprawdź teraz", "value", "wersja 2.8  ·  najnowsza"),
    ])
    return img


def render_screen(theme: Theme, builder, arena_w: int = 470, panel_fn=None) -> Image.Image:
    img = background(theme)
    width, height = 1500, 880
    x0 = (W - width) // 2
    y0 = 136
    header(img, theme, x0, width)
    gap = 26
    arena = arena_panel(theme, arena_w, height)
    right = (panel_fn or builder)(theme, width - arena_w - gap, height)
    place(img, arena, (x0, y0))
    place(img, right, (x0 + arena_w + gap, y0))
    footer(img, theme, x0, width)
    return img


def render_stats_screen(theme: Theme) -> Image.Image:
    img = background(theme)
    width, height = 1500, 880
    x0, y0 = (W - width) // 2, 136
    header(img, theme, x0, width)
    gap = 26
    left_w = 340
    prof = profile_card(theme, left_w)
    stats = stats_panel(theme, width - left_w - gap, height)
    place(img, prof, (x0, y0))
    place(img, stats, (x0 + left_w + gap, y0))
    footer(img, theme, x0, width)
    return img


def main() -> None:
    OUT.mkdir(exist_ok=True)
    preview = OUT / "preview"
    preview.mkdir(exist_ok=True)
    screens = (
        ("main", render_main),
        ("worlds", render_worlds),
        ("quests", lambda t: render_screen(t, quests_panel, 400)),
        ("achievements", lambda t: render_screen(t, achievements_panel, 400)),
        ("players", lambda t: render_screen(t, players_panel, 400)),
        ("stats", render_stats_screen),
        ("settings", lambda t: render_screen(t, settings_panel, 400)),
        ("style", render_style),
    )
    for theme in (HYBRID,):
        for name, renderer in screens:
            image = renderer(theme)
            target = OUT / f"{theme.key}_{name}.png"
            image.save(target, optimize=True)
            small = image.copy()
            small.thumbnail((1280, 720), Image.LANCZOS)
            small.save(preview / f"{theme.key}_{name}.png", optimize=True)
            print(f"{target.name}: {target.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
