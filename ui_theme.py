"""Tokeny wyglądu Aurumfall — jedno źródło prawdy dla kolorów i miar.

Wartości pochodzą z zaakceptowanych mockupów (kierunek „Hybrid”: szkło
Aurora + gęstość Imperial). Moduł nie importuje Tk ani gry, więc może go
użyć każdy element interfejsu bez ryzyka cyklicznych importów.
"""

from __future__ import annotations

# --- tło i powierzchnie ----------------------------------------------------

BG = "#05070f"
BG_DEEP = "#03050c"
SURFACE = "#0a1220"
SURFACE_TOP = "#0d1929"
SURFACE_BOTTOM = "#080f1c"
CARD = "#0c1526"
CARD_TOP = "#0e1a2c"
CARD_BOTTOM = "#091120"
CARD_HOVER = "#14213a"

# --- linie ----------------------------------------------------------------

LINE = "#1f2f4e"
LINE_SOFT = "#16233a"
LINE_GOLD = "#3a3220"

# --- tekst ----------------------------------------------------------------

TEXT = "#eef2ff"
TEXT_DIM = "#aab7d5"
MUTED = "#7488aa"
MUTED_DEEP = "#5a6a8a"

# --- złoto ----------------------------------------------------------------

GOLD = "#f4c95d"
GOLD_SOFT = "#ffe6a6"
GOLD_PALE = "#fff6dc"
GOLD_DEEP = "#a8791f"
GOLD_DARK = "#7a5a10"

# --- stany ----------------------------------------------------------------

DANGER = "#ff9a9a"
INFO = "#9fd0ff"
SUCCESS = "#7ef0a8"

# --- miary ----------------------------------------------------------------

RADIUS_PANEL = 16
RADIUS_CARD = 11
RADIUS_CHIP = 8
PAD = 24
PAD_SMALL = 14
GAP = 12
GAP_SMALL = 8

# --- typografia (w pikselach przy skali 100%) -----------------------------

SIZE_MICRO = 10
SIZE_TINY = 11
SIZE_SMALL = 12
SIZE_BODY = 13
SIZE_LABEL = 14
SIZE_ROW = 17
SIZE_HEADING = 22
SIZE_TITLE = 30
SIZE_NUMBER = 44
SIZE_HERO = 62

MONO_SIZE_BODY = 13
MONO_SIZE_ROW = 16
MONO_SIZE_NUMBER = 40


def rgb(value: str) -> tuple[int, int, int]:
    """'#rrggbb' -> (r, g, b)."""
    value = value.lstrip("#")
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def rgba(value: str, alpha: int) -> tuple[int, int, int, int]:
    r, g, b = rgb(value)
    return r, g, b, max(0, min(255, int(alpha)))


def to_hex(color: tuple[int, int, int] | tuple[int, int, int, int]) -> str:
    return f"#{color[0]:02x}{color[1]:02x}{color[2]:02x}"


def mix(color_a: str, color_b: str, ratio: float) -> str:
    """Mieszanie dwóch kolorów HEX (0 = a, 1 = b), jak w grze."""
    ratio = max(0.0, min(1.0, ratio))
    ra, ga, ba = rgb(color_a)
    rb, gb, bb = rgb(color_b)
    return to_hex(
        (
            round(ra + (rb - ra) * ratio),
            round(ga + (gb - ga) * ratio),
            round(ba + (bb - ba) * ratio),
        )
    )


def lighten(color: str, amount: float) -> str:
    return mix(color, "#ffffff", amount)


def darken(color: str, amount: float) -> str:
    return mix(color, "#000000", amount)


def alpha_hex(color: str, alpha: int) -> str:
    """Kolor z przyciemnieniem zamiast przezroczystości (Tk nie ma alfy)."""
    return mix(BG, color, max(0.0, min(1.0, alpha / 255.0)))


def gold_ramp() -> tuple[str, ...]:
    return (GOLD_DARK, GOLD_DEEP, GOLD, GOLD_SOFT, GOLD_PALE)


def world_palette(accent: str) -> dict[str, str]:
    """Pochodne kolory świata (akcent, poświata, obramowanie)."""
    return {
        "accent": accent,
        "accent_soft": lighten(accent, 0.35),
        "accent_deep": darken(accent, 0.35),
        "accent_dim": mix(BG, accent, 0.35),
    }
