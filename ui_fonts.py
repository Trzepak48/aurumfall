"""Fonty gry: Inter, Inter Display i IBM Plex Mono.

Tkinter widzi tylko czcionki zainstalowane w systemie, więc pliki TTF z
`assets/fonts` rejestrujemy w procesie przez GDI (`AddFontResourceExW` z
flagą FR_PRIVATE). Dzięki temu gra nie wymaga instalowania fontów, a gdy
rejestracja się nie uda (brak plików, inny system), zostaje bezpieczny
fallback do Segoe UI/Consolas.

Moduł nie zależy od reszty gry — można go użyć w każdym programie Tk.
"""

from __future__ import annotations

import ctypes
import sys
from collections.abc import Callable, Iterable
from pathlib import Path

FALLBACK_TEXT = "Segoe UI"
FALLBACK_MONO = "Consolas"

FR_PRIVATE = 0x10
FR_NOT_ENUM = 0x20

TEXT_FILES = (
    "Inter-Regular.ttf",
    "Inter-Medium.ttf",
    "Inter-SemiBold.ttf",
    "Inter-Bold.ttf",
)
DISPLAY_FILES = ("InterDisplay-SemiBold.ttf", "InterDisplay-Bold.ttf")
MONO_FILES = (
    "IBMPlexMono-Regular.ttf",
    "IBMPlexMono-Medium.ttf",
    "IBMPlexMono-SemiBold.ttf",
)

_resolved: tuple[str, str] | None = None
_resolved_display = FALLBACK_TEXT
_loaded: list[str] = []
_FONTS_DIR = Path("assets") / "fonts"


def register(
    fonts_dir: Path,
    probe: Callable[[], Iterable[str]] | None = None,
) -> tuple[str, str]:
    """Wygodny skrót: rejestracja + wybór rodzin (gdy Tk już istnieje)."""
    global _FONTS_DIR
    _FONTS_DIR = fonts_dir
    load(fonts_dir)
    return resolve(probe, fonts_dir)


def _family_of(path: Path) -> str | None:
    """Nazwa rodziny z pliku TTF (przez Pillow; bez Pillowa zwraca None)."""
    try:
        from PIL import ImageFont

        with ImageFont.truetype(str(path), 12) as face:
            return str(face.getname()[0])
    except Exception:  # noqa: BLE001 - brak Pillowa nie może psuć startu
        return None


def _load_one(gdi, path: Path) -> bool:
    try:
        # Bez FR_NOT_ENUM: Tk szuka rodzin przez EnumFontFamilies, a ta flaga
        # ukrywałaby nasze fonty przed tą listą.
        return bool(gdi.AddFontResourceExW(str(path), FR_PRIVATE, 0))
    except Exception:  # noqa: BLE001
        return False


def _load_private(paths: Iterable[Path]) -> None:
    """Rejestruje pliki w procesie (Windows). Inne systemy: brak akcji."""
    if sys.platform != "win32":
        return
    try:
        gdi = ctypes.windll.gdi32
    except Exception:  # noqa: BLE001
        return
    for path in paths:
        if path.is_file() and str(path) not in _loaded and _load_one(gdi, path):
            _loaded.append(str(path))


def load(fonts_dir: Path) -> int:
    """Rejestruje pliki TTF w procesie. Wywołaj **przed** `tk.Tk()`, bo Tk
    buduje listę rodzin przy pierwszym użyciu i nie odświeża jej później.

    Zwraca liczbę plików widzianych przez system.
    """
    wanted = [fonts_dir / name for name in TEXT_FILES + DISPLAY_FILES + MONO_FILES]
    _load_private(wanted)
    return len(_loaded)


def resolve(
    probe: Callable[[], Iterable[str]] | None = None,
    fonts_dir: Path | None = None,
) -> tuple[str, str]:
    """Wybiera rodziny widoczne dla Tk; bez `probe` ufa rejestracji."""
    global _resolved, _resolved_display
    if _resolved is not None:
        return _resolved

    fonts_dir = fonts_dir or _FONTS_DIR
    known = set(probe()) if probe is not None else None
    text_name = _family_of(fonts_dir / "Inter-Regular.ttf") or "Inter"
    display_name = _family_of(fonts_dir / "InterDisplay-SemiBold.ttf") or "Inter Display"
    mono_name = _family_of(fonts_dir / "IBMPlexMono-Medium.ttf") or "IBM Plex Mono"

    visible = known is None
    text = text_name if (fonts_dir / "Inter-Regular.ttf").is_file() and (visible or text_name in known) else FALLBACK_TEXT
    mono = (
        mono_name
        if (fonts_dir / "IBMPlexMono-Medium.ttf").is_file() and (visible or mono_name in known)
        else FALLBACK_MONO
    )
    display = display_name if (visible or display_name in known) else text

    _resolved = (text, mono)
    _resolved_display = display
    return _resolved


def display_family() -> str:
    """Rodzina nagłówków (Inter Display, jeśli dostępna)."""
    return _resolved_display


def loaded_files() -> list[str]:
    """Pliki faktycznie zarejestrowane w procesie (do diagnostyki)."""
    return list(_loaded)


def reset() -> None:
    """Zapomina rejestrację (testy, zmiana katalogu assets)."""
    global _resolved, _resolved_display
    _resolved = None
    _resolved_display = FALLBACK_TEXT
    _loaded.clear()

    if sys.platform != "win32" or not _loaded:
        return
    try:
        gdi = ctypes.windll.gdi32
    except Exception:  # noqa: BLE001
        return
    for path in _loaded:
        gdi.RemoveFontResourceExW(path, FR_PRIVATE, 0)
