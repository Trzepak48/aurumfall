"""Smoke-test systemu stylu: fonty, prerender, czasy i podgląd.

Uruchom: python -u tools/_ui_check.py
Tworzy okno Tk (ukryte), rejestruje fonty, mierzy generowanie powierzchni
i zapisuje `_mockups/_ui_smoke.png` do obejrzenia.
"""

from __future__ import annotations

import sys
import time
import tkinter as tk
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import ui_theme as T

failures: list[str] = []


def check(label: str, ok: bool, detail: str = "") -> None:
    print(f"{'OK  ' if ok else 'BŁĄD'} {label}{(' — ' + detail) if detail else ''}")
    if not ok:
        failures.append(label)


import ui_fonts

# Rejestracja musi być przed pierwszym oknem Tk — Tk buduje listę rodzin raz.
t0 = time.perf_counter()
ui_fonts.load(ROOT / "assets" / "fonts")

root = tk.Tk()
root.withdraw()

import tkinter.font as tkfont

text_family, mono_family = ui_fonts.resolve(lambda: tkfont.families(root))
print(f"fonty: {text_family!r} + {mono_family!r} (display: {ui_fonts.display_family()!r}) "
      f"w {1000 * (time.perf_counter() - t0):.1f} ms, plików: {len(ui_fonts.loaded_files())}")
check("font tekstu zarejestrowany", text_family == "Inter", f"jest {text_family!r}")
check("font mono zarejestrowany", mono_family == "IBM Plex Mono", f"jest {mono_family!r}")

import ui_gfx

check("Pillow dostępny", ui_gfx.available())
ui_gfx.bind(root)

if ui_gfx.available():
    from PIL import Image, ImageDraw

    def timed(label: str, func):
        start = time.perf_counter()
        result = func()
        print(f"  {label}: {1000 * (time.perf_counter() - start):.1f} ms")
        return result

    timed("panel 980x860", lambda: ui_gfx.panel(980, 860, glow=T.GOLD))
    timed("panel 980x860 (cache)", lambda: ui_gfx.panel(980, 860, glow=T.GOLD))
    timed("card 420x120", lambda: ui_gfx.card(420, 120))
    timed("przycisk 120x40", lambda: ui_gfx.button_background(120, 40, "primary"))
    timed("moneta 208", lambda: ui_gfx.coin(208))
    timed("moneta 208 (cache)", lambda: ui_gfx.coin(208))
    timed("7 ikon 20px", lambda: [ui_gfx.icon(n, 20, T.GOLD) for n in
                                  ("bolt", "planet", "scroll", "trophy", "users", "chart", "gear")])
    timed("sparkline 640x180", lambda: ui_gfx.sparkline(640, 180, [1, 2, 1.4, 2.6, 2.2, 3.4, 3.1, 4.0]))

    check("panel zwraca PhotoImage", ui_gfx.panel(200, 100) is not None)
    check("ikona zwraca PhotoImage", ui_gfx.icon("bolt", 20) is not None)
    check("moneta zwraca PhotoImage", ui_gfx.coin(96) is not None)

    # --- arkusz podglądu (te same prymitywy, co w grze)
    W, H = 1000, 620
    sheet = Image.new("RGBA", (W, H), T.rgba(T.BG_DEEP, 255))
    back = ui_gfx.vertical_gradient((W, H), T.BG, T.BG_DEEP)
    sheet.alpha_composite(back)
    body = ui_gfx.panel_image(940, 560, 16, T.SURFACE_TOP, T.SURFACE_BOTTOM, T.LINE_GOLD,
                              T.GOLD, 16, 60)
    sheet.alpha_composite(body, (30, 30))
    draw = ImageDraw.Draw(sheet)

    from PIL import ImageFont

    def face(name: str, size: int):
        return ImageFont.truetype(str(ROOT / "assets" / "fonts" / name), size)

    draw.text((60, 58), "Aurumfall — system stylu", font=face("InterDisplay-SemiBold.ttf", 30),
              fill=T.GOLD_SOFT)
    draw.text((60, 100), "Inter 17 / Inter 15 / IBM Plex Mono 16", font=face("Inter-Regular.ttf", 15),
              fill=T.TEXT_DIM)

    sheet.alpha_composite(ui_gfx.coin_image(150), (60, 132))
    for index, name in enumerate(("bolt", "planet", "scroll", "trophy", "users", "chart", "gear")):
        sheet.alpha_composite(ui_gfx.icon_image(name, 26, T.GOLD), (240 + index * 44, 150))

    for index, variant in enumerate(("primary", "ghost", "quiet", "danger")):
        button = ui_gfx.panel_image(120, 40, 11, *(("#ffe9b0", "#c08a24", T.GOLD_SOFT)
                                                   if variant == "primary"
                                                   else ("#3a1218", "#260a0f", "#a84452")
                                                   if variant == "danger"
                                                   else ("#132239", "#0c1728", T.LINE)))
        sheet.alpha_composite(button, (60 + index * 136, 300))

    row = ui_gfx.panel_image(860, 74, 11, T.CARD_TOP, T.CARD_BOTTOM, T.LINE_SOFT, T.GOLD, 10, 40)
    sheet.alpha_composite(row, (60, 360))
    sheet.alpha_composite(ui_gfx.icon_image("star", 30, T.GOLD), (78, 382))
    draw.text((124, 374), "Podwójny klik", font=face("Inter-SemiBold.ttf", 17), fill=T.TEXT)
    draw.text((124, 400), "+4 monety za kliknięcie", font=face("Inter-Regular.ttf", 12), fill=T.MUTED)
    draw.text((842, 376), "150", font=face("IBMPlexMono-SemiBold.ttf", 16), fill=T.TEXT, anchor="ra")

    track = ui_gfx.panel_image(300, 6, 3, "#1b2a44", "#1b2a44", "#1b2a44")
    sheet.alpha_composite(track, (60, 458))
    sheet.alpha_composite(ui_gfx.panel_image(186, 6, 3, T.GOLD_SOFT, T.GOLD_DEEP, T.GOLD), (60, 458))

    sheet.alpha_composite(ui_gfx.radial(180, T.GOLD, 90), (700, 420))
    sheet.alpha_composite(ui_gfx.coin_image(110), (735, 455))

    out = ROOT / "_mockups" / "_ui_smoke.png"
    out.parent.mkdir(exist_ok=True)
    sheet.convert("RGB").save(out)
    print(f"  arkusz: {out.relative_to(ROOT)}")

    check("cache nie rośnie bez końca", ui_gfx.cache_size() < 60, f"{ui_gfx.cache_size()} wpisów")

root.destroy()

print("\nWYNIK:", "OK" if not failures else f"BŁĘDY ({len(failures)}): " + ", ".join(failures))
sys.exit(0 if not failures else 1)
