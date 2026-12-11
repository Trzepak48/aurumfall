"""Aurumfall - gra klikerska w Tkinterze.

Uruchamianie w PyCharm:
    otworz ten plik i kliknij Run (Shift+F10), albo prawy klik -> Run 'main'.

Bez zewnetrznych bibliotek (tkinter jest w standardzie Pythona).
Postep zapisuje sie w pliku aurumfall_save.json obok tego pliku.

Co jest w grze:
  * 18 poziomow ulepszen (klik + dochod pasywny), zakup x1 / x10 / Max
  * 8 swiatow: kazdy daje mnoznik dochodu, wlasny kolor monety i grafike
  * szal klikania: x5 dochodu na 20 s, co 2 minuty
  * rebirth (prestiz) z paskiem i dokladnym licznikiem do kolejnego punktu
  * rebirth cofa swiaty: po odrodzeniu znow odblokowujesz je w nowym zyciu
  * 18 questow: nagroda w monetach i +0,5% dochodu na zawsze za kazdy
  * 22 osiagniec, kazde odblokowane daje +1% dochodu
  * dochod offline (35% wydajnosci przez maksymalnie 2 h)
  * zakladki: ulepszenia, swiaty, questy, osiagniecia, statystyki, ustawienia
  * gra startuje na pelnym ekranie (F11 albo Esc przelacza tryb okienkowy)
  * grafiki (logo, tla swiatow, tapeta) leza w katalogu assets (Tk czyta PNG sam)
  * tlo zmienia sie razem ze swiatem: assets/bg_<swiat>.png (earth, moon, mars, ...)
  * dzwieki i muzyka w tle generowane lokalnie do assets/audio (MCI/winsound)
  * auto-aktualizacja: gra czyta version.json i sama pobiera oraz podmienia .exe
    (nowe wydanie buduje release.py, adres wpisujesz w Ustawieniach)
  * konto (opcjonalne): nazwa + hasło, ten sam zapis na kazdym urzadzeniu
    (serwer w sync_server/); na swoim PC logujesz sie raz, dalej token z zapisu

Ekonomia:
  * kazde ulepszenie drozeje o 18% za poziom, a kazdy kolejny tier kosztuje
    ok. 1,25x wiecej za 1 monete/s (dlugi, rowny ogon zamiast skoku na koncu)
  * swiaty daja mnozniki x1 / x2 / x4 / x7 / x12 / x20 / x32 / x50 / x75 / x110 / x160
  * rebirth: +5% dochodu za punkt, pierwszy punkt za 25 mln monet na koncie
    (liczy sie aktualny balans, wiec wydawanie monet cofa tez pasek progresu)
"""

from __future__ import annotations

import array
import ctypes
import hashlib
import io
import json
import math
import os
import queue
import random
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import tkinter as tk
import tkinter.font as tkfont
import urllib.error
import urllib.parse
import urllib.request
import wave
import webbrowser
from dataclasses import dataclass, field
from collections.abc import Callable
from pathlib import Path
from tkinter import filedialog

import ui_cinematic
import ui_fonts
import ui_gfx
import ui_rows
from ui_rows import (
    AchievementCard,
    BoardRow,
    CardRow,
    PillButton,
    QuestCard,
    SlimScrollbar,
    StatCard,
    TabButton,
    UpgradeRow,
    WorldCard,
)

try:  # MP3 dla muzyki: MCI potrafi wtedy zmieniać głośność w trakcie grania
    import lameenc
except Exception:  # pragma: no cover - bez lameenc gra działa jak dawniej
    lameenc = None

# ---------------------------------------------------------------- wyglad ---

BG = "#05070f"
PANEL = "#0a1220"
# Płyta areny: gradient od góry do dołu plus złota krawędź z poświatą (mockup).
ARENA_TOP = "#132039"
ARENA_BOTTOM = "#070c18"
ARENA_RADIUS = 14
ARENA_LIGHT = 0.055  # refleks z góry: tyle samo w płycie i w tle etykiet
CARD = "#0c1526"
CARD_HOVER = "#14213a"
PANEL_HOVER = "#16243c"
PANEL_READY = "#101c30"
LINE = "#1f2f4e"
TEXT = "#eef2ff"
TEXT_DIM = "#aab6d6"
MUTED = "#8b9ac1"
GOLD = "#f4c95d"
GOLD_SOFT = "#ffe6a6"
DANGER = "#ff9a9a"
CHIP_BG = "#17263f"
BUTTON_BG = "#152238"
BUTTON_BG_ACTIVE = "#1e3050"
ROW_READY = "#122340"
ROW_HOVER = "#172b4d"
INFO = "#9fd0ff"

FONT = "Segoe UI"
FONT_MONO = "Consolas"
FONT_DISPLAY = "Segoe UI"

# Skala interfejsu (0.8-1.0). Zmienia czcionki, panele i grafiki, ale NIE
# rozmiar okna ani tryb pełnoekranowy.
UI_SCALE = 1.0


def ui_font(size: int | float, weight: str | None = None) -> tuple:
    """Font przeliczony przez aktualną skalę interfejsu."""
    scaled = max(6, int(round(float(size) * UI_SCALE)))
    return (FONT, scaled, weight) if weight else (FONT, scaled)


def ui_mono(size: float, weight: str | None = None) -> tuple:
    """Font liczb: stała szerokość cyfr, żeby licznik nie drgał."""
    scaled = max(6, round(float(size) * UI_SCALE))
    if weight == "bold":
        return (FONT_MONO, scaled, "bold")
    return (FONT_MONO, scaled, weight) if weight else (FONT_MONO, scaled)


def ui_display(size: float, weight: str | None = None) -> tuple:
    """Font nagłówków (Inter Display, gdy dostępny)."""
    scaled = max(6, round(float(size) * UI_SCALE))
    family = FONT_DISPLAY or FONT
    return (family, scaled, weight) if weight else (family, scaled)


def apply_font_family(root: tk.Misc) -> None:
    """Wybiera rodziny widoczne dla Tk (wywołać raz, po powstaniu okna)."""
    global FONT, FONT_MONO, FONT_DISPLAY
    try:
        FONT, FONT_MONO = ui_fonts.resolve(lambda: tkfont.families(root))
        FONT_DISPLAY = ui_fonts.display_family()
    except Exception:  # noqa: BLE001 - brak fontów nie może psuć gry
        return


def set_timer_resolution(high: bool) -> None:
    """Windows domyślnie ma timer 15,6 ms — after(16) dawał ~20-31 ms.

    Podniesienie rozdzielczości do 1 ms pozwala animacjom trafiać w 60 FPS.
    """
    if sys.platform != "win32":
        return
    try:
        winmm = ctypes.windll.winmm
        if high:
            winmm.timeBeginPeriod(1)
        else:
            winmm.timeEndPeriod(1)
    except Exception:  # noqa: BLE001 - brak winmm nie może psuć startu gry
        pass


# --- centralny zegar animacji ----------------------------------------------
# Jedna klatka ~60 Hz dla całej gry. Wszystkie efekty (moneta, iskry, gwiazdy,
# podkreślenie zakładki, toast, przejście tła, celebracja) zgłaszają tu swój
# krok i dostają dt w sekundach. Dzięki temu animacje startują w tej samej
# klatce, nie nakładają się i nie zostawiają po sobie zaplanowanych wywołań.

FRAME_MS = 16
FRAME_S = FRAME_MS / 1000.0
# scena rusza po jednej klatce pulsowania karty świata: wypiek tła, karty i
# smug trwa część sekundy i blokuje wątek, a gracz ma najpierw zobaczyć
# odpowiedź na kliknięcie
CINEMA_BUILD_MS = 16
_PERF_TRACE = bool(os.environ.get("AURUMFALL_PERF"))


class _AnimEntry:
    """Jedna animacja: funkcja kroku, kadencja i terminy następnych klatek."""

    __slots__ = ("step", "every", "next_at", "last", "owner", "tag", "failed")

    def __init__(
        self,
        step: Callable[[float], bool],
        every: float,
        now: float,
        owner: tk.Misc | None,
        tag: str,
    ) -> None:
        self.step = step
        self.every = every
        self.next_at = now
        self.last = now
        self.owner = owner
        self.tag = tag
        self.failed = False


class Animator:
    """Jeden zegar animacji dla całej gry.

    * dokładnie jedna zaplanowana klatka (`after`) na całą aplikację,
    * stały rytm klatek — opóźniona klatka nie przesuwa kolejnych,
    * dt w sekundach, więc animacja nie przyspiesza przy zgubionej klatce,
    * ten sam klucz nie może biec dwa razy (koniec zdublowanych pętli),
    * animacja właściciela, którego widget zniknął, jest usuwana automatycznie,
    * krok zwraca False, żeby zakończyć animację — nic nie zostaje w kolejce.
    """

    def __init__(self, root: tk.Misc) -> None:
        self._root = root
        self._entries: dict[str, _AnimEntry] = {}
        self._order: list[str] = []
        self._job: str | None = None
        self._next_at = 0.0
        self._in_pump = False
        self._frames = 0
        self._gaps: list[float] = []
        self._durations: list[float] = []
        self._entry_cost: dict[str, float] = {}
        self._last_frame = 0.0

    # --- rejestracja ------------------------------------------------------

    def track(
        self,
        key: str,
        step: Callable[[float], bool],
        every_ms: int = FRAME_MS,
        owner: tk.Misc | None = None,
        tag: str = "",
    ) -> str:
        """Dodaje animację (albo podmienia krok już istniejącej).

        Ten sam `key` nigdy nie utworzy drugiej pętli — to gwarantuje, że np.
        ponowne wejście na zakładkę nie zdubluje animacji awatara.
        """
        now = time.perf_counter()
        every = max(FRAME_MS, int(every_ms)) / 1000.0
        entry = self._entries.get(key)
        if entry is None:
            self._entries[key] = _AnimEntry(step, every, now, owner, tag)
            self._order.append(key)
        else:
            entry.step = step
            entry.every = every
            entry.owner = owner
            entry.tag = tag
            entry.failed = False
        self._wake()
        return key

    def running(self, key: str) -> bool:
        return key in self._entries

    def stop(self, key: str) -> None:
        if self._entries.pop(key, None) is not None:
            try:
                self._order.remove(key)
            except ValueError:
                pass
        if not self._entries:
            self._cancel()

    def stop_owner(self, owner: tk.Misc) -> None:
        for key in [k for k, e in self._entries.items() if e.owner is owner]:
            self.stop(key)

    def stop_tag(self, tag: str) -> None:
        for key in [k for k, e in self._entries.items() if e.tag == tag]:
            self.stop(key)

    def stop_all(self) -> None:
        self._entries.clear()
        self._order.clear()
        self._cancel()

    # --- zegar ------------------------------------------------------------

    def _wake(self) -> None:
        if self._job is None and not self._in_pump:
            self._next_at = time.perf_counter() + FRAME_S
            self._job = self._root.after(FRAME_MS, self._pump)

    def _cancel(self) -> None:
        if self._job is not None:
            try:
                self._root.after_cancel(self._job)
            except (tk.TclError, ValueError):
                pass
            self._job = None
        self._next_at = 0.0

    def _pump(self) -> None:
        self._job = None
        self._in_pump = True
        try:
            self._run_frame()
        finally:
            self._in_pump = False
            if self._entries:
                self._schedule_next()

    def _run_frame(self) -> None:
        try:
            if not self._root.winfo_exists():
                return
        except tk.TclError:
            return
        now = time.perf_counter()
        if self._last_frame:
            self._gaps.append(now - self._last_frame)
            del self._gaps[:-240]
        self._last_frame = now

        for key in list(self._order):
            entry = self._entries.get(key)
            if entry is None:
                continue
            if entry.owner is not None:
                try:
                    if not entry.owner.winfo_exists():
                        self.stop(key)
                        continue
                except tk.TclError:
                    self.stop(key)
                    continue
            if entry.next_at > now:
                continue
            # stały rytm: kolejna klatka liczona od terminu, nie od „teraz”
            entry.next_at += entry.every
            if entry.next_at <= now:
                entry.next_at = now + entry.every
            dt = now - entry.last
            entry.last = now
            step_started = time.perf_counter() if _PERF_TRACE else 0.0
            try:
                keep = entry.step(dt)
            except tk.TclError:
                keep = False  # widget zniknął w trakcie klatki
            except Exception:  # noqa: BLE001 - jedna animacja nie może zabić zegara
                keep = False
                if not entry.failed:
                    entry.failed = True
                    try:
                        append_error_log(
                            f"animacja {key}:\n{traceback.format_exc()}"
                        )
                    except Exception:  # noqa: BLE001
                        pass
            if _PERF_TRACE:
                self._entry_cost[key] = self._entry_cost.get(key, 0.0) + (
                    time.perf_counter() - step_started
                )
            if not keep:
                self.stop(key)

        self._frames += 1
        self._durations.append(time.perf_counter() - now)
        del self._durations[:-240]
        if _PERF_TRACE and self._frames % 300 == 0:
            self._trace()

    def _schedule_next(self) -> None:
        self._next_at += FRAME_S
        delay = (self._next_at - time.perf_counter()) * 1000.0
        if delay < 1.0:
            self._next_at = time.perf_counter() + FRAME_S
            delay = FRAME_MS
        try:
            self._job = self._root.after(max(1, int(round(delay))), self._pump)
        except tk.TclError:
            self._job = None

    def _trace(self) -> None:
        """Diagnostyka (AURUMFALL_PERF=1): rozrzut klatek i koszt callbacków."""
        def pct(values: list[float], ratio: float) -> float:
            if not values:
                return 0.0
            ordered = sorted(values)
            return ordered[min(len(ordered) - 1, int(len(ordered) * ratio))]

        gaps = [g * 1000.0 for g in self._gaps]
        work = [d * 1000.0 for d in self._durations]
        shared = max(1e-6, sum(self._entry_cost.values()))
        worst = sorted(self._entry_cost.items(), key=lambda kv: kv[1], reverse=True)[:4]
        detail = " ".join(
            f"{k.split(':')[0]}={v / shared * 100:.0f}%" for k, v in worst
        )
        print(
            f"[anim] klatki p50={pct(gaps, 0.5):.1f} p95={pct(gaps, 0.95):.1f} "
            f"max={max(gaps or [0.0]):.1f} ms | krok p50={pct(work, 0.5):.1f} "
            f"p95={pct(work, 0.95):.1f} max={max(work or [0.0]):.1f} ms | "
            f"animacje={len(self._entries)} | udzial: {detail}",
            file=sys.stderr,
        )
        self._entry_cost.clear()


def animator_for(widget: tk.Misc) -> "Animator | None":
    """Znajduje zegar animacji przez łańcuch rodziców (jedno na okno)."""
    node: tk.Misc | None = widget
    while node is not None:
        anim = getattr(node, "_animator", None)
        if isinstance(anim, Animator):
            return anim
        node = getattr(node, "master", None)
    return None


# W wersji .exe (PyInstaller) pliki gry lądują w katalogu tymczasowym, ale zapis
# musi leżeć obok .exe, żeby postęp przetrwał zamknięcie gry.
BUNDLE_DIR = Path(__file__).resolve().parent
APP_DIR = (
    Path(sys.executable).resolve().parent
    if getattr(sys, "frozen", False)
    else BUNDLE_DIR
)
SAVE_FILE = APP_DIR / "aurumfall_save.json"
# Zapis sprzed zmiany nazwy gry - czytamy go, gdy nowego pliku jeszcze nie ma.
LEGACY_SAVE_FILE = APP_DIR / "klikacz_save.json"
ASSETS_DIR = APP_DIR / "assets" if (APP_DIR / "assets").is_dir() else BUNDLE_DIR / "assets"

_IMAGES: dict[str, tk.PhotoImage | None] = {}


def prepare_fonts() -> None:
    """Rejestruje fonty z `assets/fonts` w procesie.

    Musi się stać **przed** pierwszym `tk.Tk()`: Tk buduje listę rodzin przy
    starcie i nie zauważy plików dołożonych później.
    """
    try:
        ui_fonts.load(ASSETS_DIR / "fonts")
    except Exception:  # noqa: BLE001 - brak fontów nie może psuć gry
        return


prepare_fonts()


def load_image(name: str, cache: bool = True) -> tk.PhotoImage | None:
    """Wczytuje PNG z katalogu assets (domyslnie raz na plik). Brak pliku nie psuje gry."""
    if cache and name in _IMAGES:
        return _IMAGES[name]
    image: tk.PhotoImage | None = None
    path = ASSETS_DIR / name
    if path.is_file():
        try:
            image = tk.PhotoImage(file=str(path))
        except tk.TclError:
            image = None
    if cache:
        _IMAGES[name] = image
    return image


_SCALED_IMAGES: dict[tuple[str, int, int], tk.PhotoImage | None] = {}
_PIL_IMAGE = None
_PIL_READY = False


def _pil_image():
    """Pillow jest opcjonalne: bez niego zostaje skalowanie Tk (subsample)."""
    global _PIL_IMAGE, _PIL_READY
    if not _PIL_READY:
        _PIL_READY = True
        try:
            from PIL import Image
        except Exception:
            Image = None
        _PIL_IMAGE = Image
    return _PIL_IMAGE


def scaled_image(name: str, factor: int = 1, width: int | None = None) -> tk.PhotoImage | None:
    """PNG zmniejszony z wygładzaniem (Pillow/LANCZOS) i lekkim wyostrzeniem.

    `subsample` w Tk bierze co n-ty piksel, więc krawędzie i tekstury planety
    się rozsypują. Tutaj liczymy średnią z całego obszaru, a wynik trzymamy
    w cache — każde zdjęcie skalujemy raz na rozmiar.
    """
    factor = max(1, int(factor))
    key = (name, factor, int(width or 0))
    if key in _SCALED_IMAGES:
        return _SCALED_IMAGES[key]
    path = ASSETS_DIR / name
    photo: tk.PhotoImage | None = None
    image_module = _pil_image()
    if image_module is not None and path.is_file():
        try:
            from PIL import ImageFilter, ImageTk

            with image_module.open(path) as source:
                image = source.convert("RGBA")
            if width and width > 0 and width != image.width:
                target = (int(width), max(1, round(image.height * width / image.width)))
            elif factor > 1:
                target = (
                    max(1, image.width // factor),
                    max(1, image.height // factor),
                )
            else:
                target = None
            if target is not None:
                if factor > 1 and image.width % factor == 0 and image.height % factor == 0:
                    # Dokładny podział: reduce() uśrednia całe bloki i jest
                    # kilkukrotnie szybszy od LANCZOS przy tym samym detalu.
                    image = image.reduce(factor)
                else:
                    image = image.resize(target, image_module.LANCZOS)
                if factor >= 2:
                    image = image.filter(
                        ImageFilter.UnsharpMask(radius=0.8, percent=40, threshold=2)
                    )
            photo = ImageTk.PhotoImage(image)
        except Exception:
            photo = None
    if photo is None:
        base = load_image(name)
        if base is not None:
            # Bez Pillowa i tak trzeba trafić w docelowy rozmiar — inaczej
            # logo/wordmark wracają w pełnej rozdzielczości i rozwalają nagłówek.
            shrink = factor
            if width and width > 0:
                shrink = max(1, round(base.width() / width))
            photo = base.subsample(shrink, shrink) if shrink > 1 else base
    _SCALED_IMAGES[key] = photo
    return photo

# --------------------------------------------------------------- balans ---

BOOST_DURATION = 20.0
BOOST_COOLDOWN = 120.0
BOOST_MULTIPLIER = 3.0

PRESTIGE_DIVISOR = 25_000_000.0
PRESTIGE_BONUS = 0.05
PRESTIGE_MAX_GAIN = 3  # maksymalnie tyle punktów za jedno życie

# --- sklep prestiżu -------------------------------------------------------
# Punkty prestiżu są walutą: kupują trwałe ulepszenia, które zostają po
# rebirthcie. `prestige` to suma zdobytych punktów, a wydane punkty siedzą
# w `prestige_spent`, więc bonus +5% i progi światów liczą się dalej od
# sumy - kupno nie osłabia gracza, tylko zużywa punkty.
PERK_INCOME_STEP = 0.05  # „Żyła złota”: +5% całego dochodu za poziom
PERK_CLICK_STEP = 0.20   # „Złote palce”: +20% wartości kliknięcia
PERK_GOLDEN_STEP = 0.10  # krótsza przerwa między złotymi monetami
PERK_WORLD_STEP = 0.06   # zniżka na światy

# Klik daje też ułamek dochodu, więc trzymanie spacji nie rozwala ekonomii:
# 30 kliknięć/s to najwyżej +60% tempa, a nie wielokrotność dochodu.
CLICK_INCOME_SHARE = 0.01

# Kod twórcy: +10% do kliknięć na pierwsze 10 minut. Zniżka -10% w sklepie
# dojdzie później — serwer trzyma bonus i zniżkę pod jedną wartością.
CREATOR_TAP_BONUS = 0.10
CREATOR_BONUS_SECONDS = 600.0

ACHIEVEMENT_BONUS = 0.01
QUEST_BONUS = 0.005

# --- gemy i kosmetyki -----------------------------------------------------
# Gemy to druga waluta: nie kupuje się nimi ulepszeń, tylko wygląd profilu.
# Źródła są ograniczone (rebirth, osiągnięcia, złote monety), więc ceny
# kosmetyków są małe, a zdobyte przedmioty zostają na stałe.
GEM_START = 30        # startowa sakiewka, żeby sklep nie był pusty na starcie
GEM_REBIRTH = 1       # za każdy punkt prestiżu zdobyty w rebirthcie
GEM_ACHIEVEMENT = 2   # za każde odblokowane osiągnięcie
GEM_GOLDEN = 1        # za każdą złotą monetę
DEFAULT_AVATAR = "explorer"
AVATAR_BG_FRAMES = 6

OFFLINE_EFFICIENCY = 0.35
OFFLINE_MAX_SECONDS = 2 * 3600

TICK_MS = 33
AUTOSAVE_MS = 3000

# --- złota moneta na arenie ------------------------------------------------
# Limit jest sztywny: maksymalnie jedna moneta na ~75 s i zawsze ulotna.
GOLDEN_MIN_GAP = 110.0
GOLDEN_MAX_GAP = 240.0
GOLDEN_LIFETIME = 10.0
GOLDEN_INCOME_MINUTES = 1.5
GOLDEN_MULTIPLIER = 2.0
GOLDEN_MULTIPLIER_SECONDS = 15.0

# --- codzienna nagroda ----------------------------------------------------
# Nagroda za dzień 1, 2, 3... w minutach dochodu; od 7. dnia zostaje 6 minut.
DAILY_MINUTES: tuple[float, ...] = (0.5, 0.75, 1.0, 1.5, 2.0, 2.5, 4.0)

# --- codzienne questy -----------------------------------------------------
DAILY_QUEST_COUNT = 3
WEEKLY_GOLDEN_TARGET = 10

# --- skalowanie interfejsu ------------------------------------------------
UI_SCALES: tuple[int, ...] = (80, 90, 100)

# Jakość efektów tła: (liczba drobinek pyłu, ms między klatkami sceny).
# „high” to dotychczasowy wygląd — pozostałe poziomy są dla słabszych komputerów.
EFFECT_QUALITY: dict[str, tuple[int, int]] = {
    "low": (0, 100),
    "medium": (6, 50),
    "high": (10, 33),
}

# --- onboarding pierwszych 60 sekund --------------------------------------
ONBOARD_STEPS: tuple[tuple[str, str], ...] = (
    ("Kliknij monetę kilka razy — tak zarabiasz.", "Click the coin a few times — that is how you earn."),
    ("Kup pierwsze ulepszenie po prawej.", "Buy your first upgrade on the right."),
    ("Włącz szał (przycisk albo klawisz R).", "Start the frenzy (the button or the R key)."),
    ("Załóż konto, żeby postęp nigdy nie zniknął.", "Create an account so progress is never lost."),
)

WINDOW_W = 1130
WINDOW_H = 790

GAME_VERSION = "2.9.1"
BUILD_DATE = "2026-12-11"
# Adres version.json z opisem najnowszego wydania (np. GitHub Releases).
UPDATE_FEED = (
    "https://github.com/Trzepak48/aurumfall/releases/latest/download/version.json"
)

# Kanal beta: wydanie oznaczone jako pre-release z tagiem "beta" w tym samym repo.
# GitHub pomija pre-release w adresie releases/latest, wiec stabilni gracze go nie dostana.
UPDATE_FEED_BETA = (
    "https://github.com/Trzepak48/aurumfall/releases/download/beta/version.json"
)
# Strona wydania - ratunek, gdy pobranie w grze zawiedzie (antywirus, brak miejsca).
DOWNLOAD_PAGE = "https://github.com/Trzepak48/aurumfall/releases/latest"

# Serwer kont: rejestracja, logowanie i kopia zapisu. Kod serwera lezy w sync_server/.
SYNC_URL = "https://klikacz-monet-konta-lp5gcm.freebuff.site"
# Serwer spolecznosci gry - przycisk w naglowku okna.
DISCORD_URL = "https://discord.gg/j5yNeBjNDJ"
DISCORD_BG = "#5865f2"
DISCORD_BG_HOVER = "#4752c4"
# TikTok gry - przycisk obok Discorda w naglowku okna.
TIKTOK_URL = "https://www.tiktok.com/@aurumfall?is_from_webapp=1&sender_device=pc"
TIKTOK_BG = "#111117"
TIKTOK_BG_HOVER = "#2b2b38"

# --- jezyk interfejsu -------------------------------------------------
# Kazdy tekst widoczny dla gracza idzie przez tr(pl, en); LANG ustawia zapis.
LANG = "pl"
LANGUAGES: tuple[tuple[str, str], ...] = (("pl", "Polski"), ("en", "English"))


def set_language(code: str) -> None:
    """Ustawia jezyk interfejsu: "pl" albo "en"."""
    global LANG
    LANG = "en" if str(code).strip().lower().startswith("en") else "pl"


def tr(pl: str, en: str) -> str:
    """Zwraca tekst w aktualnym jezyku interfejsu."""
    return en if LANG == "en" else pl


def loc(pl: str, en: str) -> str:
    """Jak tr(), ale dla danych gry (nazwy i opisy ulepszen, swiatow itd.)."""
    return en if LANG == "en" and en else pl


DEFAULT_SETTINGS: dict[str, bool | int | str] = {
    "sound": True,
    "music": True,
    "volume": 45,
    "sfx_volume": 70,
    "beta": False,
    "animations": True,
    "effects": "high",  # jakość efektów tła: low / medium / high
    "autosave": True,
    "auto_update": True,
    "update_feed": UPDATE_FEED,
    "lang": "pl",
    "ui_scale": 100,
}


# --------------------------------------------------------------- audio ---

try:
    import winsound  # dostępne tylko na Windows
except ImportError:  # pragma: no cover - inne systemy
    winsound = None

AUDIO_DIR = ASSETS_DIR / "audio"
SAMPLE_RATE = 22050
MUSIC_VERSION = 3
MUSIC_VERSION_TAG = f"{MUSIC_VERSION}:{SAMPLE_RATE}:mp3"
# Muzyka per świat: (bpm, podstawa basu w Hz, barwa prowadzącej, głośność werbla).
MUSIC_PROFILES: dict[str, tuple[float, float, str, float]] = {
    "earth": (112.0, 55.0, "sine", 1.0),
    "moon": (92.0, 49.0, "sine", 0.7),
    "mars": (124.0, 58.27, "tri", 1.15),
    "saturn": (104.0, 65.41, "sine", 0.85),
    "galaxy": (118.0, 43.65, "tri", 0.95),
    "nebula": (86.0, 61.74, "sine", 0.6),
    "quasar": (132.0, 73.42, "saw", 1.2),
    "void": (76.0, 41.2, "sine", 0.5),
    "singularity": (138.0, 82.41, "saw", 1.25),
    "dream": (80.0, 51.91, "sine", 0.45),
    "aurum": (126.0, 69.3, "tri", 1.1),
}
SFX_VERSION = 6
SFX_VOICES = 6  # ile kliknięć może brzmieć naraz (osobne głosy waveOut)
_WINMM = None
if sys.platform == "win32":
    try:
        _WINMM = ctypes.windll.winmm
    except (AttributeError, OSError):  # pragma: no cover
        _WINMM = None

# Efekty grają przez waveOut, a nie MCI: MCI muzyki blokował `play` efektów
# na 150-400 ms (współdzielone urządzenie), przez co kliki wychodziły nierówno.
# waveOut pisze gotowy bufor z pamięci i wraca od razu.
_WAVE_MAPPER = 0xFFFFFFFF
_WHDR_DONE = 0x00000001


class _WaveFormat(ctypes.Structure):
    """WAVEFORMATEX — format bufora dla waveOut."""

    _fields_ = [
        ("wFormatTag", ctypes.c_ushort),
        ("nChannels", ctypes.c_ushort),
        ("nSamplesPerSec", ctypes.c_uint32),
        ("nAvgBytesPerSec", ctypes.c_uint32),
        ("nBlockAlign", ctypes.c_ushort),
        ("wBitsPerSample", ctypes.c_ushort),
        ("cbSize", ctypes.c_ushort),
    ]


class _WaveHdr(ctypes.Structure):
    """WAVEHDR — nagłówek jednego bufora waveOut."""

    _fields_ = [
        ("lpData", ctypes.POINTER(ctypes.c_char)),
        ("dwBufferLength", ctypes.c_uint32),
        ("dwBytesRecorded", ctypes.c_uint32),
        ("dwUser", ctypes.c_void_p),
        ("dwFlags", ctypes.c_uint32),
        ("dwLoops", ctypes.c_uint32),
        ("lpNext", ctypes.c_void_p),
        ("reserved", ctypes.c_void_p),
    ]


class _SfxVoice:
    """Jeden głos efektu: uchwyt waveOut z buforem trzymanym w pamięci."""

    __slots__ = ("handle", "header", "buffer")

    def __init__(
        self, handle: ctypes.c_void_p, header: _WaveHdr, buffer: ctypes.Array[ctypes.c_char]
    ) -> None:
        self.handle = handle
        self.header = header
        self.buffer = buffer


if _WINMM is not None:
    _WINMM.waveOutOpen.argtypes = [
        ctypes.POINTER(ctypes.c_void_p),
        ctypes.c_uint,
        ctypes.POINTER(_WaveFormat),
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_uint,
    ]
    _WINMM.waveOutOpen.restype = ctypes.c_uint
    _WINMM.waveOutPrepareHeader.argtypes = [
        ctypes.c_void_p, ctypes.POINTER(_WaveHdr), ctypes.c_uint
    ]
    _WINMM.waveOutPrepareHeader.restype = ctypes.c_uint
    _WINMM.waveOutWrite.argtypes = [ctypes.c_void_p, ctypes.POINTER(_WaveHdr), ctypes.c_uint]
    _WINMM.waveOutWrite.restype = ctypes.c_uint
    _WINMM.waveOutReset.argtypes = [ctypes.c_void_p]
    _WINMM.waveOutReset.restype = ctypes.c_uint
    _WINMM.waveOutUnprepareHeader.argtypes = [
        ctypes.c_void_p, ctypes.POINTER(_WaveHdr), ctypes.c_uint
    ]
    _WINMM.waveOutUnprepareHeader.restype = ctypes.c_uint
    _WINMM.waveOutClose.argtypes = [ctypes.c_void_p]
    _WINMM.waveOutClose.restype = ctypes.c_uint


def _osc(shape: str, phase: float) -> float:
    """Prosty oscylator: sine / tri / saw / square."""
    value = math.sin(2.0 * math.pi * phase)
    if shape == "tri":
        return 2.0 * abs(2.0 * (phase % 1.0) - 1.0) - 1.0
    if shape == "saw":
        return 2.0 * (phase % 1.0) - 1.0
    if shape == "square":
        return 0.55 if value >= 0.0 else -0.55
    return value


def _tone(
    freq: float,
    seconds: float,
    volume: float = 0.4,
    shape: str = "sine",
    sweep: float | None = None,
    noise: float = 0.0,
    decay: float = 3.0,
) -> list[float]:
    """Pojedynczy dźwięk: nuta, przesunięcie częstotliwości, szum i wybrzmienie."""
    total = max(1, int(SAMPLE_RATE * seconds))
    samples: list[float] = []
    phase = 0.0
    for index in range(total):
        progress = index / total
        current = freq if sweep is None else freq + (sweep - freq) * progress
        phase += current / SAMPLE_RATE
        envelope = math.exp(-decay * progress) * min(1.0, (1.0 - progress) * 18.0)
        value = _osc(shape, phase) * envelope
        if noise:
            value += random.uniform(-1.0, 1.0) * noise * math.exp(-7.0 * progress)
        samples.append(value * volume)
    return samples


def _add(buffer: list[float], samples: list[float], at: float) -> None:
    """Dokłada dźwięk do bufora z opóźnieniem (w sekundach)."""
    start = int(at * SAMPLE_RATE)
    needed = start + len(samples)
    if needed > len(buffer):
        buffer.extend([0.0] * (needed - len(buffer)))
    for index, value in enumerate(samples):
        buffer[start + index] += value


def _normalize(samples: list[float], peak: float = 0.9) -> list[float]:
    loudest = max((abs(value) for value in samples), default=0.0)
    if loudest <= peak or loudest == 0.0:
        return samples
    scale = peak / loudest
    return [value * scale for value in samples]


def _encode_mp3(source: Path, target: Path) -> Path | None:
    """Przerabia muzykę na MP3 (raz na wersję) - tylko MP3 pozwala zmieniać głośność w MCI."""
    if lameenc is None or not source.is_file():
        return None
    try:
        fresh = (
            target.is_file()
            and target.stat().st_size > 2000
            and target.stat().st_mtime >= source.stat().st_mtime
        )
        if fresh:
            return target
        with wave.open(str(source)) as handle:
            frames = handle.readframes(handle.getnframes())
            rate = handle.getframerate()
            channels = handle.getnchannels()
        encoder = lameenc.Encoder()
        encoder.set_bit_rate(96)
        encoder.set_in_sample_rate(rate)
        encoder.set_channels(channels)
        encoder.set_quality(5)
        data = encoder.encode(frames) + encoder.flush()
        temp = target.with_suffix(".part")
        temp.write_bytes(data)
        temp.replace(target)
        return target
    except (OSError, wave.Error, ValueError):
        return None


def _write_wav(path: Path, samples: list[float]) -> None:
    data = array.array("h")
    for value in samples:
        data.append(int(max(-1.0, min(1.0, value)) * 32767))
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(SAMPLE_RATE)
        handle.writeframes(data.tobytes())


def _wav_bytes(samples: list[float]) -> bytes:
    """Te same próbki co _write_wav, ale w pamięci — do natychmiastowego podglądu."""
    data = array.array("h")
    for value in samples:
        data.append(int(max(-1.0, min(1.0, value)) * 32767))
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(SAMPLE_RATE)
        handle.writeframes(data.tobytes())
    return buffer.getvalue()


def _build_sfx() -> dict[str, list[float]]:
    """Krótkie efekty: klik, zakup, quest, rebirth, szał, błąd."""
    sounds: dict[str, list[float]] = {}

    # jasne, wznoszace sie "dzyn" monety - wyraznie wyzsze i dluzsze niz stary klik
    # krótszy klik: przy szybkim klikaniu dłuższy dźwięk był ucinany w połowie
    # i zlewał się w trzask
    sounds["click"] = _mix_tracks(
        _tone(1500, 0.11, 0.34, "sine", sweep=1680, decay=7.5),
        _tone(3000, 0.07, 0.13, "sine", decay=10.0),
        _tone(4500, 0.04, 0.05, "sine", decay=13.0),
        _tone(0, 0.015, 0.12, "sine", noise=1.0, decay=20.0),
    )

    buy: list[float] = []
    _add(buy, _tone(660, 0.08, 0.24, "tri", decay=6.0), 0.0)
    _add(buy, _tone(990, 0.11, 0.22, "tri", decay=5.0), 0.06)
    sounds["buy"] = buy

    quest: list[float] = []
    for index, note in enumerate((523.3, 659.3, 784.0, 1046.5)):
        _add(quest, _tone(note, 0.20, 0.20, "tri", decay=4.2), index * 0.075)
    sounds["quest"] = quest

    sounds["prestige"] = _mix_tracks(
        _tone(180, 0.70, 0.26, "sine", sweep=880, decay=1.7),
        _tone(360, 0.70, 0.11, "sine", sweep=1760, decay=2.0),
    )
    world_sound: list[float] = []
    for index, note in enumerate((392.0, 523.3, 659.3, 784.0, 1046.5)):
        _add(world_sound, _tone(note, 0.36, 0.20, "tri", decay=3.0), index * 0.085)
    _add(world_sound, _tone(1568.0, 0.55, 0.09, "sine", decay=2.2), 0.42)
    sounds["world"] = world_sound
    sounds["boost"] = _tone(420, 0.36, 0.22, "saw", sweep=1500, decay=1.9)
    sounds["error"] = _tone(190, 0.15, 0.22, "square", decay=5.0)

    # osiągnięcie: wznoszące się, dzwoniące arpeggio z iskrą na końcu
    achieve: list[float] = []
    for index, note in enumerate((659.3, 830.6, 987.8, 1318.5)):
        _add(achieve, _tone(note, 0.30, 0.17, "sine", decay=3.4), index * 0.09)
    _add(achieve, _tone(2637.0, 0.45, 0.07, "sine", decay=2.0), 0.36)
    sounds["achieve"] = achieve

    # złota moneta: krótki, jasny błysk z szumem iskier
    sounds["golden"] = _mix_tracks(
        _tone(1174.7, 0.22, 0.22, "sine", sweep=2349.3, decay=4.5),
        _tone(1760.0, 0.30, 0.11, "tri", decay=3.2),
        _tone(0, 0.10, 0.09, "sine", noise=1.0, decay=9.0),
    )

    # przełączanie zakładki: cichutki „pik”, żeby klikanie miało swój dźwięk
    sounds["tab"] = _mix_tracks(
        _tone(880.0, 0.07, 0.10, "sine", decay=9.0),
        _tone(1320.0, 0.05, 0.05, "sine", decay=12.0),
    )
    return sounds


def _mix_tracks(*tracks: list[float]) -> list[float]:
    length = max((len(track) for track in tracks), default=0)
    buffer = [0.0] * length
    for track in tracks:
        for index, value in enumerate(track):
            buffer[index] += value
    return buffer


def _build_music(world_id: str = "earth") -> list[float]:
    """Osiem taktów bitu dopasowanego do świata: tempo, wysokość i barwa z MUSIC_PROFILES."""
    bpm, root, lead_shape, snare_gain = MUSIC_PROFILES.get(world_id, MUSIC_PROFILES["earth"])
    transpose = root / 55.0
    step = 60.0 / bpm / 4.0  # szesnastka
    bars = 8
    buffer = [0.0] * int(step * 16 * bars * SAMPLE_RATE)

    kick = _tone(root * 0.95, 0.24, 0.55, "sine", sweep=root * 1.9, decay=6.5)
    hat = _tone(0, 0.03, 0.13, "sine", noise=0.9, decay=2.0)
    snare = _tone(0, 0.13, 0.20 * snare_gain, "sine", noise=0.7, decay=4.2)

    # mnożniki wysokości przy 55 Hz - ten sam motyw, inna tonacja dla każdego świata
    bass_a = (1.0, 1.0, 1.19, 1.0, 1.33, 1.33, 1.50, 1.19)
    bass_b = (1.0, 1.19, 1.33, 1.19, 1.0, 1.50, 1.33, 1.0)
    lead_a = (5.99, 7.13, 5.34, 8.0, 7.13, 5.99, 5.34, 4.76)
    lead_b = (8.0, 7.13, 5.99, 5.34, 4.76, 5.99, 7.13, 8.0)

    for bar in range(bars):
        section = bar // 4
        bass_notes = bass_a if section == 0 else bass_b
        lead_notes = lead_a if section == 0 else lead_b
        bar_start = bar * 16 * step

        for beat in (0, 4, 8, 12):
            _add(buffer, kick, bar_start + beat * step)
        _add(buffer, kick, bar_start + 14 * step)
        for eighth in range(8):
            _add(buffer, hat, bar_start + eighth * 2 * step)
        if section == 1:
            _add(buffer, snare, bar_start + 8 * step)

        for index, factor in enumerate(bass_notes):
            note = 55.0 * factor * transpose
            _add(buffer, _tone(note, step * 1.7, 0.19, "tri", decay=3.2), bar_start + index * 2 * step)

        for index in (0, 3, 6):
            note = 55.0 * lead_notes[(bar + index) % len(lead_notes)] * transpose
            at = bar_start + index * 2 * step
            _add(buffer, _tone(note, 0.32, 0.09, lead_shape, decay=2.4), at)
            _add(buffer, _tone(note * 1.5, 0.24, 0.035, lead_shape, decay=3.4), at + step)

        chord = (2.0, 3.0, 4.0) if bar % 2 == 0 else (1.78, 2.67, 3.56)
        for factor in chord:
            _add(buffer, _tone(55.0 * factor * transpose, step * 16, 0.03, "sine", decay=0.0), bar_start)

    return _normalize(buffer, 0.72)


def when_text(stamp: object, pattern: str) -> str:
    """Data ze znacznika czasu bez wywrotki — śmieci z serwera dają pusty tekst."""
    value = as_number(stamp)
    if value <= 0:
        return ""
    try:
        return time.strftime(pattern, time.localtime(min(value, 4102444800.0)))
    except (OSError, OverflowError, ValueError):
        return ""


class Audio:
    """Odtwarzanie efektów i muzyki w tle (winsound + MCI, bez dodatków)."""

    def __init__(self, settings: dict[str, bool | int], root: tk.Misc | None = None) -> None:
        self.settings = settings
        self.root = root
        self._alias = "aurumfallmusic"
        self._music_open = False
        self._mci_ok = False
        self._closed = False
        self._restart: threading.Timer | None = None
        self.sfx: dict[str, Path] = {}
        self.music_path: Path | None = None
        self._music_seconds = 0.0
        self._loop_job: str | None = None
        self._level = max(0, min(100, int(settings.get("volume", 45))))
        self._sfx_level = max(0, min(100, int(settings.get("sfx_volume", 70))))
        self.music_mp3: Path | None = None
        self._world = "earth"
        self._pending_world = ""
        self._ready_world: str | None = None
        self._volume_reload = False
        self._sfx_job: threading.Thread | None = None
        self._raw_sfx: dict[str, list[float]] = {}
        self._pristine_path: Path | None = None
        self._track_frames = None
        self._track_params = None
        self._rendered_level = 100
        self._resume_ms = 0
        # efekty grają w swoim wątku, na puli głosów waveOut — UI nigdy nie czeka
        # na odtwarzacz ani na zwolnienie poprzedniego dźwięku
        self._sfx_queue: queue.Queue[object] = queue.Queue(maxsize=24)
        self._sfx_worker: threading.Thread | None = None
        self._sfx_pools: dict[str, list[_SfxVoice]] = {}
        self._sfx_next: dict[str, int] = {}
        self._sfx_pool_lock = threading.Lock()
        self._sfx_paused = False
        self._preview_files: list[Path] = []
        self._preview_threads: set[threading.Thread] = set()
        self._preview_lock = threading.Lock()
        # waveOut i MCI otwierają to samo urządzenie: równoczesne `open`
        # z dwóch wątków zakleszczało start gry, więc otwieramy je po kolei
        self._device_lock = threading.RLock()
        self._lock = threading.Lock()
        self._prepare_files()
        self.sync()

    # --- pliki ---

    def _music_samples(self, level: int | None = None, world: str = "earth") -> list[float]:
        """Muzyka liczona przy pełnej głośności - głośność ustawia odtwarzacz."""
        volume = self._level if level is None else level
        peak = 0.72 * max(0, min(100, volume)) / 100.0
        return _normalize(_build_music(world), max(peak, 0.0001))

    def _track_files(self, world: str) -> tuple[Path, Path]:
        return AUDIO_DIR / f"music_{world}.wav", AUDIO_DIR / f"music_{world}.mp3"

    def _track_ready(self, world: str) -> bool:
        """Czy utwór świata jest już wygenerowany w tej wersji generatora."""
        wav, _mp3 = self._track_files(world)
        version_file = AUDIO_DIR / f"music_{world}.version"
        try:
            stored = version_file.read_text(encoding="utf-8").strip()
        except OSError:
            stored = ""
        try:
            return stored == MUSIC_VERSION_TAG and wav.is_file() and wav.stat().st_size >= 2000
        except OSError:
            return False

    def _build_track(self, world: str) -> bool:
        """Generuje utwór świata - wolne, więc nigdy w wątku interfejsu."""
        wav, mp3 = self._track_files(world)
        try:
            AUDIO_DIR.mkdir(parents=True, exist_ok=True)
            _write_wav(wav, self._music_samples(100, world))
            (AUDIO_DIR / f"music_{world}.version").write_text(MUSIC_VERSION_TAG, encoding="utf-8")
            mp3.unlink(missing_ok=True)
        except (OSError, wave.Error):
            return False
        return True

    def _load_track(self, world: str) -> bool:
        wav, _mp3 = self._track_files(world)
        try:
            with wave.open(str(wav)) as handle:
                seconds = handle.getnframes() / float(handle.getframerate())
                self._track_params = handle.getparams()
                # próbki w pełnej skali trzymamy w pamięci: zmiana głośności
                # to już tylko mnożenie, bez ponownej syntezy utworu
                self._track_frames = array.array("h", handle.readframes(handle.getnframes()))
        except (OSError, wave.Error, ValueError):
            return False
        self._pristine_path = wav
        self.music_path = wav
        self._rendered_level = 100
        self._music_seconds = seconds
        # MP3 nie jest już potrzebne: głośność ustawiamy przepisując próbki,
        # bo MCI nie umie zmieniać głośności WAV (setaudio → błąd 261)
        self.music_mp3 = None
        self._world = world
        return True

    def set_world(self, world_id: str) -> None:
        """Przełącza muzykę na utwór świata; generowanie idzie w tle."""
        if world_id == self._world or world_id == self._pending_world:
            return
        if world_id not in MUSIC_PROFILES:
            return
        self._pending_world = world_id
        threading.Thread(target=self._switch_world, args=(world_id,), daemon=True).start()

    def _switch_world(self, world_id: str) -> None:
        """Wątek roboczy: tylko generuje plik i oddaje go do odebrania w pętli Tk."""
        if self._closed:
            return
        if not self._track_ready(world_id) and not self._build_track(world_id):
            with self._lock:
                self._pending_world = ""
            return
        if self._closed:
            return
        with self._lock:
            self._ready_world = world_id

    def poll(self) -> None:
        """Wywoływane z pętli interfejsu: przełącza gotowy utwór świata."""
        if self._closed:
            return
        with self._lock:
            ready = self._ready_world
            self._ready_world = None
            reload_track = self._volume_reload
            self._volume_reload = False
        if ready:
            self._apply_world_track(ready)
        if reload_track and not self._closed and self.settings.get("music"):
            # nowa głośność jest już w pliku — wznawiamy muzykę z pętli Tk
            self._music_open = False
            self._start_music()

    def _apply_world_track(self, world_id: str) -> None:
        """Podmienia utwór w odtwarzaczu; przy błędzie wraca poprzedni."""
        with self._lock:
            self._pending_world = ""
        if self._closed:
            return
        previous = self._world
        # nowy świat gra od początku - zapisana pozycja dotyczy starego utworu
        self._resume_ms = 0
        self._stop_music()
        if self._mci_ok:
            with self._device_lock:
                self._mci(f"close {self._alias}")
            self._mci_ok = False
            self._music_open = False
        self.music_path = None
        self.music_mp3 = None
        self._music_seconds = 0.0
        if not self._load_track(world_id) and not self._load_track(previous):
            return
        self._music_open = False
        if self.settings.get("music"):
            self._start_music()

    def _prepare_files(self) -> None:
        try:
            AUDIO_DIR.mkdir(parents=True, exist_ok=True)
        except OSError:
            return

        # pierwszy świat gra od razu; pozostałe generują się przy wejściu do nich
        if not self._track_ready("earth"):
            self._build_track("earth")
        if not self._load_track("earth"):
            self.music_path = None
            self.music_mp3 = None
            self._music_seconds = 0.0

        self._write_sfx()

    def _sfx_peak(self) -> float:
        return max(0.02, 0.85 * self._sfx_level / 100.0)

    def _write_sfx(self) -> None:
        """Pliki efektów w bieżącej głośności.

        winsound nie zna pojęcia głośności, więc jedyny sposób to zapisać próbki
        ciszej - dlatego zmiana suwaka efektów przepisuje pliki .wav.
        """
        self._sfx_paused = True
        version_file = AUDIO_DIR / "sfx.version"
        level_file = AUDIO_DIR / "sfx.level"
        while not self._closed:
            level = self._sfx_level
            try:
                stored_version = int(version_file.read_text(encoding="utf-8").strip())
            except (OSError, ValueError):
                stored_version = -1
            try:
                stored_level = int(level_file.read_text(encoding="utf-8").strip())
            except (OSError, ValueError):
                stored_level = -1
            rebuild = stored_version != SFX_VERSION or stored_level != level
            peak = max(0.0, 0.85 * level / 100.0)
            if not self._raw_sfx:
                # generowanie tonów to najdroższa część — raz na proces
                self._raw_sfx = _build_sfx()

            if rebuild:
                # Windows nie podmieni pliku trzymanego przez MCI
                self._close_sfx_pools()

            for name, samples in self._raw_sfx.items():
                path = AUDIO_DIR / f"{name}.wav"
                self.sfx[name] = path
                if path.is_file() and not rebuild:
                    continue
                # zapis do pliku tymczasowego i podmiana: nikt nie odtworzy połówki
                temp = path.with_name(f"{name}.part")
                try:
                    _write_wav(temp, _normalize(samples, max(peak, 0.0001)))
                    os.replace(temp, path)
                except OSError:
                    try:
                        temp.unlink()
                    except OSError:
                        pass

            if rebuild:
                try:
                    version_file.write_text(str(SFX_VERSION), encoding="utf-8")
                    level_file.write_text(str(level), encoding="utf-8")
                except OSError:
                    pass
            if level == self._sfx_level:
                self._sfx_paused = False
                # otwórz głosy zawczasu: pierwszy klik nie może czekać ~100 ms
                self._queue_warm()
                break

    def set_sfx_level(self, level: int) -> None:
        """Głośność efektów: przepisuje pliki .wav ciszej albo głośniej."""
        level = max(0, min(100, int(level)))
        if level == self._sfx_level:
            return
        self._sfx_level = level
        if self._closed:
            return
        # wątek zapisu sam zwolni uchwyty MCI przed podmianą plików
        self._sfx_paused = True
        # przepisywanie dziesięciu plików WAV trwa — robimy je w tle
        if self._sfx_job is None or not self._sfx_job.is_alive():
            self._sfx_job = threading.Thread(target=self._write_sfx, daemon=True)
            self._sfx_job.start()

    # --- MCI ---

    def _mci(self, command: str) -> int:
        if _WINMM is None:
            return -1
        try:
            return int(_WINMM.mciSendStringW(command, None, 0, None))
        except (OSError, ValueError):  # pragma: no cover
            return -1

    # --- sterowanie ---

    def sync(self) -> None:
        if self.settings.get("music"):
            self._start_music()
        else:
            # wyłączona muzyka nie ma czego wznawiać
            self._resume_ms = 0
            self._stop_music()

    def _take_resume_ms(self) -> int:
        """Pozycja zapisana przy zmianie głośności; po niej wznawiamy utwór."""
        offset = max(0, self._resume_ms)
        self._resume_ms = 0
        if self._music_seconds > 0.5 and offset >= int(self._music_seconds * 1000) - 400:
            # utwór i tak dobiegł końca - start od początku jest naturalny
            return 0
        return offset

    def _start_music(self) -> None:
        if self._closed or self._music_open or self.music_path is None:
            return
        self._ensure_volume_file()
        start_ms = self._take_resume_ms()
        if self._mci_ok:
            # alias jest już otwarty (np. po pauzie) - gramy dalej od zapisanej pozycji
            self._apply_volume()
            self._mci(f"play {self._alias} from {start_ms}")
            self._music_open = True
            self._schedule_loop(start_ms)
            return
        source = self.music_mp3 or self.music_path
        kind = "mpegvideo" if self.music_mp3 is not None else "waveaudio"
        if _WINMM is not None:
            with self._device_lock:
                opened = self._mci(f'open "{source}" type {kind} alias {self._alias}') == 0
            if opened:
                self._mci_ok = True
                self._music_open = True
                self._apply_volume()
                self._mci(f"play {self._alias} from {start_ms}")
                if self.music_mp3 is not None:
                    try:
                        millis = int(self._mci_get(f"status {self._alias} length"))
                        if millis > 800:
                            self._music_seconds = millis / 1000.0
                    except ValueError:
                        pass
                self._schedule_loop(start_ms)
                return
        if winsound is None:
            return
        try:
            winsound.PlaySound(
                str(self.music_path),
                winsound.SND_FILENAME | winsound.SND_LOOP | winsound.SND_ASYNC | winsound.SND_NODEFAULT,
            )
            self._music_open = True
        except RuntimeError:
            self._music_open = False

    def _stop_music(self) -> None:
        self._cancel_loop()
        if not self._music_open:
            return
        if self._mci_ok:
            self._mci(f"stop {self._alias}")
        elif winsound is not None:
            winsound.PlaySound(None, 0)
        self._music_open = False

    def set_level(self, level: int) -> None:
        """Głośność muzyki. Przy MP3 MCI zmienia ją w locie - utwór nie przerywa."""
        level = max(0, min(100, int(level)))
        if level == self._level:
            return
        self._level = level
        if self._closed:
            return
        if not self.settings.get("music"):
            # nic nie gra: plik powstanie przy włączeniu muzyki
            return
        # Głośność niesie plik WAV, więc trzeba go przepisać. Alias MCI trzyma
        # plik otwarty (na Windows nie da się go wtedy podmienić), więc zamykamy
        # odtwarzacz, a nowy plik zapisujemy w wątku i wznawiamy z pętli Tk.
        # Pozycję zapamiętujemy przed zatrzymaniem: zmiana głośności nie może
        # cofać utworu do początku.
        if self._mci_ok and self._music_open:
            position = self._mci_get(f"status {self._alias} position")
            try:
                self._resume_ms = max(0, int(position))
            except ValueError:
                self._resume_ms = 0
        else:
            self._resume_ms = 0
        self._stop_music()
        if self._mci_ok:
            with self._device_lock:
                self._mci(f"close {self._alias}")
            self._mci_ok = False
        threading.Thread(target=self._rebuild_track, daemon=True).start()

    def _render_track(self) -> None:
        """Zapisuje utwór w bieżącej głośności — z gotowych próbek, nie z syntezy."""
        source = self._pristine_path
        if source is None or self._track_frames is None or self._track_params is None:
            return
        factor = max(0.0, min(1.0, self._level / 100.0))
        frames = array.array("h", (int(value * factor) for value in self._track_frames))
        target = source.with_name(source.stem + "_level.wav")
        temp = source.with_name(source.stem + "_level.part")
        try:
            with wave.open(str(temp), "wb") as handle:
                handle.setparams(self._track_params)
                handle.writeframes(frames.tobytes())
            try:
                os.replace(temp, target)
            except PermissionError:
                # odtwarzacz mógł jeszcze trzymać plik — jedna próba po chwili
                time.sleep(0.15)
                os.replace(temp, target)
        except (OSError, wave.Error):
            try:
                temp.unlink()
            except OSError:
                pass
            return
        self.music_path = target
        self._rendered_level = self._level

    def _ensure_volume_file(self) -> None:
        """Plik odtwarzany musi mieć aktualną głośność (dotyczy ścieżki z WAV)."""
        if self._rendered_level == self._level:
            return
        self._render_track()

    def _rebuild_track(self) -> None:
        """Wątek roboczy: zapisuje utwór w nowej głośności."""
        if self._closed:
            return
        self._render_track()
        if self._closed:
            return
        with self._lock:
            self._volume_reload = True

    def _apply_volume(self) -> None:
        """Głośność niesie plik WAV — MCI nie umie jej zmienić dla waveaudio.

        `setaudio ... volume` zwraca na tej ścieżce błąd 261 (funkcja
        nieobsługiwana), więc nie ruszamy głośności urządzenia i nie udajemy,
        że coś się zmieniło: liczy się poziom zapisany w próbkach.
        """
        return

    def _mci_get(self, command: str) -> str:
        if _WINMM is None:
            return ""
        buffer = ctypes.create_unicode_buffer(256)
        try:
            if _WINMM.mciSendStringW(command, buffer, 256, None) != 0:
                return ""
        except (OSError, ValueError):  # pragma: no cover
            return ""
        return buffer.value

    def _schedule_loop(self, start_ms: int = 0) -> None:
        """Planuje restart utworu, gdy tylko się skończy (timer w głównej pętli Tk)."""
        self._cancel_loop()
        if self.root is None or not self._mci_ok or self._music_seconds <= 0.5:
            return
        remaining = max(0.2, self._music_seconds - start_ms / 1000.0)
        delay = int(remaining * 1000) + 150
        try:
            self._loop_job = self.root.after(delay, self._loop_music)
        except tk.TclError:  # pragma: no cover - okno już zamknięte
            self._loop_job = None

    def _loop_music(self) -> None:
        self._loop_job = None
        if self._closed or not (self._mci_ok and self._music_open):
            return
        if not self.settings.get("music"):
            return
        # waveaudio nie ma opcji "repeat", więc odtwarzamy od początku
        self._mci(f"play {self._alias} from 0")
        self._schedule_loop()

    def _cancel_loop(self) -> None:
        if self._loop_job is not None and self.root is not None:
            try:
                self.root.after_cancel(self._loop_job)
            except (tk.TclError, ValueError):  # pragma: no cover
                pass
        self._loop_job = None

    @property
    def live_volume(self) -> bool:
        """Czy głośność da się zmieniać w locie (MCI), bez przepisywania plików WAV."""
        return self._mci_ok

    def preview_sfx(self, level: int) -> None:
        """Próbka głośności w tle — suwak nie czeka na zapis ani odtwarzanie."""
        if self._closed or not self.settings.get("sound") or winsound is None or level <= 0:
            return
        samples = self._raw_sfx.get("buy")
        if not samples:
            self.play("buy")
            return
        # PlaySound nie gra asynchronicznie z pamięci, więc pisze tymczasowy
        # WAV i gra z pliku. Robi to wątek, żeby puszczenie suwaka było natychmiastowe.
        with self._preview_lock:
            if self._closed:
                return
            thread = threading.Thread(
                target=self._preview_worker, args=(samples, int(level)), daemon=True
            )
            # rejestracja przed startem: close() zdąży poczekać na ten wątek
            self._preview_threads.add(thread)
            thread.start()

    @staticmethod
    def _remove_preview(path: Path) -> None:
        """Plik może być jeszcze trzymany przez odtwarzacz — próbujemy chwilę."""
        for _ in range(6):
            try:
                path.unlink()
                return
            except FileNotFoundError:
                return
            except OSError:
                time.sleep(0.05)

    def _preview_worker(self, samples: list[float], level: int) -> None:
        current = threading.current_thread()
        path: Path | None = None
        try:
            with self._preview_lock:
                if self._closed:
                    return
            peak = max(0.0001, 0.85 * max(0, min(100, level)) / 100.0)
            with tempfile.NamedTemporaryFile(
                prefix="aurumfall_preview_", suffix=".wav", delete=False
            ) as handle:
                # ścieżka przed zapisem: błąd zapisu też ma co sprzątnąć
                path = Path(handle.name)
                handle.write(_wav_bytes(_normalize(samples, peak)))
            # zapis i start odtwarzania pod zamkiem: close() nie może
            # zamknąć listy między dopisaniem pliku a zagraniem próbki
            closed_after_write = False
            old_files: list[Path] = []
            with self._preview_lock:
                if self._closed:
                    closed_after_write = True
                else:
                    winsound.PlaySound(
                        str(path),
                        winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT,
                    )
                    self._preview_files.append(path)
                    # poprzednia próbka mogła jeszcze grać — zostawiamy jedną
                    while len(self._preview_files) > 2:
                        old_files.append(self._preview_files.pop(0))
            if closed_after_write:
                self._remove_preview(path)
                return
            for old in old_files:
                self._remove_preview(old)
        except (OSError, RuntimeError, ValueError):
            if path is not None:
                self._remove_preview(path)
        finally:
            with self._preview_lock:
                self._preview_threads.discard(current)

    def play(self, name: str) -> None:
        """Kolejkuje efekt — wywołanie z UI jest natychmiastowe (bez I/O)."""
        if self._closed or not self.settings.get("sound") or self._sfx_level <= 0:
            return
        if winsound is None and _WINMM is None:
            return
        self._ensure_sfx_worker()
        # skrajny spam (autoklik): przy przepełnieniu wypada najstarszy klik
        self._sfx_post(name)

    def _warm_sfx(self) -> None:
        """Otwiera pulę głosów — wyłącznie na wątku efektów (wspólny lock puli)."""
        if _WINMM is None or self._closed:
            return
        with self._sfx_pool_lock:
            if self._sfx_paused or self._sfx_pools.get("click"):
                return
            path = self.sfx.get("click")
            if path is None or not path.is_file():
                return
            self._open_sfx_pool("click", path)

    def _queue_warm(self) -> None:
        """Zleca wątkowi efektów otwarcie puli zawczasu."""
        if _WINMM is None or self._closed or self._sfx_paused:
            return
        self._ensure_sfx_worker()
        self._sfx_post(("warm", None))

    def _sfx_post(self, item: object) -> bool:
        """Wrzuca polecenie do kolejki; przy przepełnieniu usuwa najstarsze."""
        for _ in range(4):
            try:
                self._sfx_queue.put_nowait(item)
                return True
            except queue.Full:
                try:
                    self._sfx_queue.get_nowait()
                except queue.Empty:
                    pass
        return False

    def _ensure_sfx_worker(self) -> None:
        worker = self._sfx_worker
        if worker is not None and worker.is_alive():
            return
        with self._sfx_pool_lock:
            worker = self._sfx_worker
            if worker is not None and worker.is_alive():
                return
            self._sfx_worker = threading.Thread(
                target=self._sfx_loop, name="aurumfall-sfx", daemon=True
            )
            self._sfx_worker.start()

    def _sfx_loop(self) -> None:
        try:
            while not self._closed:
                try:
                    item = self._sfx_queue.get(timeout=0.4)
                except queue.Empty:
                    continue
                if item is None:
                    break
                if isinstance(item, tuple):
                    kind, done = item
                    if kind == "warm":
                        self._warm_sfx()
                    elif kind == "close":
                        self._close_pools_here()
                        if done is not None:
                            done.set()
                    continue
                if not isinstance(item, str):
                    continue
                try:
                    self._play_sfx_now(item)
                except (OSError, RuntimeError, ValueError):
                    continue
        finally:
            # głosy zamyka ten sam wątek, który je otwierał i zapisywał
            self._close_pools_here()

    @staticmethod
    def _load_sfx_voice(path: Path) -> tuple[bytes, _WaveFormat] | None:
        """Wczytuje cały efekt do pamięci — odtwarzanie nie dotknie już dysku."""
        try:
            with wave.open(str(path)) as handle:
                channels = handle.getnchannels()
                width = handle.getsampwidth()
                rate = handle.getframerate()
                frames = handle.readframes(handle.getnframes())
        except (OSError, EOFError, wave.Error):
            return None
        if not frames or channels < 1 or width not in (1, 2):
            return None
        fmt = _WaveFormat(
            1, channels, rate, rate * channels * width, channels * width, width * 8, 0
        )
        return frames, fmt

    def _open_sfx_pool(self, name: str, path: Path) -> list[_SfxVoice]:
        """Otwiera kilka głosów waveOut z buforem w pamięci (wywołanie pod lockiem)."""
        self._sfx_pools[name] = []
        loaded = self._load_sfx_voice(path)
        if loaded is None or _WINMM is None:
            return []
        frames, fmt = loaded
        voices: list[_SfxVoice] = []
        count = SFX_VOICES if name == "click" else 2
        with self._device_lock:
            for _ in range(count):
                handle = ctypes.c_void_p()
                if (
                    _WINMM.waveOutOpen(
                        ctypes.byref(handle), _WAVE_MAPPER, ctypes.byref(fmt), None, None, 0
                    )
                    != 0
                ):
                    break
                buffer = ctypes.create_string_buffer(frames, len(frames))
                header = _WaveHdr(
                    ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char)),
                    len(frames),
                    0,
                    None,
                    0,
                    0,
                    None,
                    None,
                )
                if (
                    _WINMM.waveOutPrepareHeader(
                        handle, ctypes.byref(header), ctypes.sizeof(header)
                    )
                    != 0
                ):
                    _WINMM.waveOutClose(handle)
                    break
                voices.append(_SfxVoice(handle, header, buffer))
        self._sfx_pools[name] = voices
        return voices

    def _close_pool(self, name: str) -> None:
        """Zamyka głosy jednego efektu (wywołanie pod lockiem)."""
        voices = self._sfx_pools.pop(name, ())
        if _WINMM is None:
            return
        with self._device_lock:
            for voice in voices:
                _WINMM.waveOutReset(voice.handle)
                _WINMM.waveOutUnprepareHeader(
                    voice.handle, ctypes.byref(voice.header), ctypes.sizeof(voice.header)
                )
                _WINMM.waveOutClose(voice.handle)

    def _close_pools_here(self) -> None:
        """Zamyka głosy na wątku efektów (wywołanie pod lockiem)."""
        with self._sfx_pool_lock:
            for name in list(self._sfx_pools):
                self._close_pool(name)

    def _close_sfx_pools(self) -> None:
        """Zamyka pulę zdalnie, na wątku efektów (tam trafiają wszystkie zapisy)."""
        if _WINMM is None:
            with self._sfx_pool_lock:
                self._sfx_pools.clear()
            return
        worker = self._sfx_worker
        if worker is None or not worker.is_alive():
            with self._sfx_pool_lock:
                self._sfx_pools.clear()
            return
        if threading.current_thread() is worker:
            self._close_pools_here()
            return
        done = threading.Event()
        if not self._sfx_post(("close", done)):
            return
        done.wait(timeout=1.5)

    def _play_sfx_now(self, name: str) -> None:
        """Wątek efektów: gra na wolnym głosie, bez przerywania poprzedniego."""
        path = self.sfx.get(name)
        if path is None or not path.is_file():
            return
        if _WINMM is not None:
            if self._sfx_paused:
                # trwa przepisywanie plików po zmianie głośności: lepiej pominąć
                # ten klik, niż doganiać go po zakończeniu zapisu
                return
            with self._sfx_pool_lock:
                voices = self._sfx_pools.get(name)
                if voices is None:
                    voices = self._open_sfx_pool(name, path)
                if voices:
                    index = self._sfx_next.get(name, 0) % len(voices)
                    self._sfx_next[name] = index + 1
                    voice = voices[index]
                    if not (voice.header.dwFlags & _WHDR_DONE):
                        # ten głos jeszcze gra — zaczynamy go od początku
                        _WINMM.waveOutReset(voice.handle)
                    # osobny głos na klik: dźwięki się nie ucinają, a zapis
                    # bufora z pamięci wraca w ~0,2 ms nawet przy muzyce MCI
                    if (
                        _WINMM.waveOutWrite(
                            voice.handle,
                            ctypes.byref(voice.header),
                            ctypes.sizeof(voice.header),
                        )
                        == 0
                    ):
                        return
                    # usuń wpis: następny klik spróbuje otworzyć pulę od nowa
                    self._close_pool(name)
        # awaryjnie: pojedynczy kanał winsound (starsze systemy bez waveOut)
        if winsound is None:
            return
        try:
            winsound.PlaySound(
                str(path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT
            )
        except RuntimeError:
            return
        if self._music_open and not self._mci_ok and self.settings.get("music"):
            # winsound przerywa pętlę muzyki - wznawiamy ją po efekcie
            if self._restart is not None:
                self._restart.cancel()
            self._restart = threading.Timer(0.28, self._resume_music)
            self._restart.daemon = True
            self._restart.start()

    def _resume_music(self) -> None:
        self._music_open = False
        self._start_music()

    def close(self) -> None:
        with self._preview_lock:
            self._closed = True
            files = list(self._preview_files)
            self._preview_files.clear()
            threads = list(self._preview_threads)
        with self._lock:
            self._ready_world = None
            self._pending_world = ""
        self._cancel_loop()
        self._sfx_post(None)
        worker = self._sfx_worker
        if worker is not None:
            worker.join(timeout=1.0)
            self._sfx_worker = None
        if self._restart is not None:
            self._restart.cancel()
        if self._mci_ok:
            with self._device_lock:
                self._mci(f"close {self._alias}")
            self._mci_ok = False
            self._music_open = False
        # zatrzymaj też efekty winsound: puszczony plik podglądu musi być wolny,
        # zanim spróbujemy go usunąć
        if winsound is not None:
            try:
                winsound.PlaySound(None, 0)
            except RuntimeError:
                pass
            self._music_open = False
        # wątki podglądu same usuną swoje pliki, gdy zobaczą _closed
        for thread in threads:
            if thread is not threading.current_thread():
                thread.join(timeout=1.0)
        for path in files:
            self._remove_preview(path)
        # na wszelki wypadek: pliki dopisane tuż przed zamkiem
        with self._preview_lock:
            leftovers = list(self._preview_files)
            self._preview_files.clear()
        for path in leftovers:
            self._remove_preview(path)


# --------------------------------------------------------------- model ---


@dataclass(frozen=True)
class Upgrade:
    id: str
    name: str
    desc: str
    base: int
    growth: float
    click: float = 0.0
    cps: float = 0.0
    en: str = ""       # nazwa po angielsku (puste = pokazujemy polska)
    en_desc: str = ""



# Wszystkie ulepszenia drozeja o 18% za poziom. Kazdy kolejny tier jest tez
# ok. 1,25x drozszy za 1 monete/s, wiec dochód rosnie rowno zamiast strzelac
# w gore na ostatnich tierach (tam stara krzywa dawala 2 mln monet za 1 cps).
UPGRADES: tuple[Upgrade, ...] = (
    Upgrade("click", "Większy klik", "+1 moneta za kliknięcie", 10, 1.18, click=1,
            en="Bigger click", en_desc="+1 coin per click"),
    Upgrade("auto", "Autoklik", "+0,5 monety na sekundę", 60, 1.18, cps=0.5,
            en="Autoclicker", en_desc="+0.5 coins per second"),
    Upgrade("double", "Podwójny klik", "+4 monety za kliknięcie", 150, 1.18, click=4,
            en="Double click", en_desc="+4 coins per click"),
    Upgrade("mine", "Kopalnia", "+4 monety na sekundę", 800, 1.18, cps=4,
            en="Mine", en_desc="+4 coins per second"),
    Upgrade("factory", "Fabryka", "+25 monet na sekundę", 5_000, 1.18, cps=25,
            en="Factory", en_desc="+25 coins per second"),
    Upgrade("bank", "Bank", "+12 za klik i +70 na sekundę", 20_000, 1.18, click=12, cps=70,
            en="Bank", en_desc="+12 per click and +70 per second"),
    Upgrade("exchange", "Giełda", "+40 za klik i +220 na sekundę", 80_000, 1.18, click=40, cps=220,
            en="Stock exchange", en_desc="+40 per click and +220 per second"),
    Upgrade("farm", "Kryptofarma", "+900 monet na sekundę", 400_000, 1.18, cps=900,
            en="Crypto farm", en_desc="+900 coins per second"),
    Upgrade("server", "Serwerownia", "+5 tys. monet na sekundę", 2_250_000, 1.18, cps=5_000,
            en="Server room", en_desc="+5k coins per second"),
    Upgrade("port", "Port kosmiczny", "+28 tys. monet na sekundę", 15_800_000, 1.18, cps=28_000,
            en="Spaceport", en_desc="+28k coins per second"),
    Upgrade("printer", "Drukarnia", "+160 tys. monet na sekundę", 112_000_000, 1.18, cps=160_000,
            en="Mint", en_desc="+160k coins per second"),
    Upgrade("fusion", "Fuzja", "+900 tys. monet na sekundę", 790_000_000, 1.18, cps=900_000,
            en="Fusion", en_desc="+900k coins per second"),
    Upgrade("orbit", "Stacja orbitalna", "+5 mln monet na sekundę", 5_500_000_000, 1.18, cps=5_000_000,
            en="Orbital station", en_desc="+5M coins per second"),
    Upgrade("blackhole", "Czarna dziura", "+30 mln monet na sekundę", 41_000_000_000, 1.18, cps=30_000_000,
            en="Black hole", en_desc="+30M coins per second"),
    Upgrade("universe", "Wszechświat", "+200 mln monet na sekundę", 343_000_000_000, 1.18, cps=200_000_000,
            en="Universe", en_desc="+200M coins per second"),
    Upgrade("constellation", "Gwiazdozbiór", "+1,2 mld monet na sekundę", 2_570_000_000_000, 1.18, cps=1_200_000_000,
            en="Constellation", en_desc="+1.2B coins per second"),
    Upgrade("network", "Sieć galaktyczna", "+8 mld monet na sekundę", 21_500_000_000_000, 1.18, cps=8_000_000_000,
            en="Galactic network", en_desc="+8B coins per second"),
    Upgrade("multiverse", "Multiwersum", "+60 mld monet na sekundę", 201_000_000_000_000, 1.18, cps=60_000_000_000,
            en="Multiverse", en_desc="+60B coins per second"),
    Upgrade("quantum", "Mennica kwantowa", "+400 mld monet na sekundę", 1_680_000_000_000_000, 1.18,
            cps=400_000_000_000,
            en="Quantum mint", en_desc="+400B coins per second"),
    Upgrade("cathedral", "Złota katedra", "+2,5 bln monet na sekundę", 13_100_000_000_000_000, 1.18,
            cps=2_500_000_000_000,
            en="Golden cathedral", en_desc="+2.5T coins per second"),
    Upgrade("starengine", "Silnik gwiezdny", "+15 bln monet na sekundę", 98_200_000_000_000_000, 1.18,
            cps=15_000_000_000_000,
            en="Star engine", en_desc="+15T coins per second"),
    Upgrade("photosphere", "Fotosfera", "+100 bln monet na sekundę", 819_000_000_000_000_000, 1.18,
            cps=100_000_000_000_000,
            en="Photosphere", en_desc="+100T coins per second"),
    Upgrade("aurumcore", "Rdzeń Aurumfall", "+600 bln monet na sekundę", 6_140_000_000_000_000_000, 1.18,
            cps=600_000_000_000_000,
            en="Aurumfall core", en_desc="+600T coins per second"),
)


@dataclass(frozen=True)
class World:
    id: str
    name: str
    desc: str
    multiplier: float
    cost: float
    coin: str
    edge: str
    star: str
    shine: str
    dark: str
    rebirths: int = 0  # ile punktów prestiżu trzeba mieć, żeby kupić świat
    en: str = ""
    en_desc: str = ""


WORLDS: tuple[World, ...] = (
    World(
        "earth", "Ziemia", "Spokojny start, bez bonusu.", 1.0, 0,
        "#f5c542", "#ddab1d", "#b8860b", "#ffe38f", "#a8750a", 0,
        en="Earth", en_desc="A calm start, no bonus.",
    ),
    World(
        "moon", "Księżyc", "Srebrny pył i niższa grawitacja.", 2.0, 20_000,
        "#cfd8ea", "#8f9cba", "#6c7794", "#f2f6ff", "#7b869c", 0,
        en="Moon", en_desc="Silver dust and lower gravity.",
    ),
    World(
        "mars", "Mars", "Rdzawe pustynie i czerwony pył.", 4.0, 250_000,
        "#e2703a", "#a3461f", "#7a2f12", "#ffb08a", "#8a3a1a", 0,
        en="Mars", en_desc="Rusty deserts and red dust.",
    ),
    World(
        "saturn", "Saturn", "Pierścienie z lodu i światła.", 7.0, 5_000_000,
        "#9fd0ff", "#3b6ea8", "#2b5480", "#d6ecff", "#2f5a86", 1,
        en="Saturn", en_desc="Rings of ice and light.",
    ),
    World(
        "galaxy", "Galaktyka", "Monety krążą jak gwiazdy.", 12.0, 350_000_000,
        "#c9a7ff", "#6a4bc4", "#4c3590", "#e6d6ff", "#553a9e", 3,
        en="Galaxy", en_desc="Coins orbit like stars.",
    ),
    World(
        "nebula", "Mgławica", "Kolorowe gazy i młode gwiazdy.", 20.0, 9_000_000_000_000,
        "#7ef0d8", "#2f9c8a", "#1f6f63", "#d8fff6", "#2a8c7c", 6,
        en="Nebula", en_desc="Colorful gases and young stars.",
    ),
    World(
        "quasar", "Kwazar", "Więcej światła niż w całej galaktyce.", 32.0, 10_000_000_000_000_000,
        "#cfe4ff", "#5b8ee8", "#3d6bc4", "#f2f8ff", "#4f7fd4", 9,
        en="Quasar", en_desc="More light than a whole galaxy.",
    ),
    World(
        "void", "Pustka", "Kraniec mapy. Tu monety ważą najwięcej.", 50.0, 50_000_000_000_000_000,
        "#7ff0a8", "#2f9c58", "#1f6f43", "#d8ffe6", "#2a8c53", 12,
        en="Void", en_desc="The edge of the map. Coins weigh the most here.",
    ),
    World(
        "singularity", "Osobliwość", "Światło nie ma tu dokąd uciec.", 75.0,
        2_000_000_000_000_000_000,
        "#ffd479", "#c98f1f", "#8a5f0f", "#fff0c2", "#a87418", 15,
        en="Singularity", en_desc="Light has nowhere left to run.",
    ),
    World(
        "dream", "Sen", "Monety z mgły i wspomnień.", 110.0,
        8_000_000_000_000_000_000_000,
        "#b9a7ff", "#6a58c8", "#4b3d94", "#e8deff", "#5b49ae", 18,
        en="Dream", en_desc="Coins made of mist and memories.",
    ),
    World(
        "aurum", "Aurumfall", "Ostatni świat — tu spada samo złoto.", 160.0,
        3_000_000_000_000_000_000_000_000,
        "#f5c542", "#b8860b", "#7a5a08", "#fff3c4", "#a8750a", 22,
        en="Aurumfall", en_desc="The last world — pure gold falls here.",
    ),
)
WORLD_BY_ID = {world.id: world for world in WORLDS}


@dataclass(frozen=True)
class Perk:
    """Trwałe ulepszenie kupowane za punkty prestiżu."""

    id: str
    name: str
    desc: str
    costs: tuple[int, ...]
    en: str = ""
    en_desc: str = ""

    def cost(self, level: int) -> int:
        """Cena kolejnego poziomu; 0 = poziom jest już maksymalny."""
        if level < 0 or level >= len(self.costs):
            return 0
        return self.costs[level]


PERKS: tuple[Perk, ...] = (
    Perk(
        "income",
        "Żyła złota",
        "Cały dochód +5% za poziom (dochód, kliknięcia i nagrody)",
        (4, 7, 11, 15),
        en="Gold vein",
        en_desc="All income +5% per level (income, clicks and rewards)",
    ),
    Perk(
        "headstart",
        "Zalążek",
        "Nowe życie: +2 poziomy autoklika i +1 kopalni za poziom",
        (3, 6, 10, 15),
        en="Head start",
        en_desc="Each new life: +2 autoclicker and +1 mine levels",
    ),
    Perk(
        "clicks",
        "Złote palce",
        "Kliknięcia dają +20% za poziom",
        (2, 3, 5, 8),
        en="Golden fingers",
        en_desc="Clicks give +20% per level",
    ),
    Perk(
        "goldcoin",
        "Złoty magnes",
        "Złota moneta pojawia się o 10% szybciej za poziom",
        (2, 4, 6, 9),
        en="Gold magnet",
        en_desc="Golden coins appear 10% sooner per level",
    ),
    Perk(
        "cheapworlds",
        "Targowanie",
        "Światy kosztują o 6% mniej za poziom",
        (3, 5, 8, 11),
        en="Bargaining",
        en_desc="Worlds cost 6% less per level",
    ),
)
PERK_BY_ID = {perk.id: perk for perk in PERKS}

# glif okienka modalnego -> ikona z ui_gfx (nagłówek płyty)
MODAL_ICONS = {
    "★": "star",
    "◆": "bank",
    "▲": "bolt",
    "✦": "star",
    "⧉": "refresh",
    "!": "info",
}

# ikona medalika w wierszu sklepu prestiżu
PERK_ICONS = {
    "income": "coin",
    "headstart": "arrow",
    "clicks": "star",
    "goldcoin": "hourglass",
    "cheapworlds": "planet",
}


def perk_effect(perk_id: str, level: int) -> str:
    """Co daje dany poziom sklepu prestiżu - sklep pokazuje stan i podgląd."""
    level = max(0, level)
    def percent(step: float) -> int:
        return round(step * level * 100)

    if perk_id == "income":
        return tr(f"dochód +{percent(PERK_INCOME_STEP)}%",
                  f"income +{percent(PERK_INCOME_STEP)}%")
    if perk_id == "headstart":
        if level == 0:
            return tr("start bez bonusu", "no head start")
        return tr(f"start: +{2 * level} autoklika i +{level} kopalni",
                  f"start: +{2 * level} autoclicker and +{level} mine")
    if perk_id == "clicks":
        return tr(f"kliknięcia +{percent(PERK_CLICK_STEP)}%",
                  f"clicks +{percent(PERK_CLICK_STEP)}%")
    if perk_id == "goldcoin":
        return tr(f"przerwa między monetami -{percent(PERK_GOLDEN_STEP)}%",
                  f"coin gap -{percent(PERK_GOLDEN_STEP)}%")
    if perk_id == "cheapworlds":
        return tr(f"cena światów -{percent(PERK_WORLD_STEP)}%",
                  f"world price -{percent(PERK_WORLD_STEP)}%")
    return ""


@dataclass(frozen=True)
class Achievement:
    id: str
    name: str
    desc: str
    test: Callable[["GameState"], bool]
    en: str = ""
    en_desc: str = ""


@dataclass(frozen=True)
class Quest:
    id: str
    name: str
    desc: str
    target: float
    reward: int
    progress: Callable[["GameState"], float]
    en: str = ""
    en_desc: str = ""


@dataclass(frozen=True)
class DailyQuest:
    """Zadanie na dziś albo na tydzień - liczone od stanu liczników o północy."""

    id: str
    name: str
    desc: str
    stat: str
    target: float
    minutes: float
    en: str = ""
    en_desc: str = ""
    need_clicks: int = 0


@dataclass
class GameState:
    coins: float = 0.0
    run_earned: float = 0.0
    total_earned: float = 0.0
    clicks: int = 0
    purchases: int = 0
    prestige: int = 0
    prestige_spent: int = 0
    perks: dict[str, int] = field(default_factory=dict)
    boost_uses: int = 0
    playtime: float = 0.0
    boost_until: float = 0.0
    boost_ready_at: float = 0.0
    # kod twórcy: użyty kod i do kiedy trwa jego bonus do kliknięć
    creator_code: str = ""
    creator_until: float = 0.0
    last_seen: float = 0.0
    world_id: str = "earth"
    worlds: list[str] = field(default_factory=lambda: ["earth"])
    levels: dict[str, int] = field(default_factory=dict)
    achievements: list[str] = field(default_factory=list)
    quests: list[str] = field(default_factory=list)
    settings: dict[str, bool | int | str] = field(default_factory=lambda: dict(DEFAULT_SETTINGS))
    # złota moneta: ile zebrano i do kiedy trwa bonus ×3
    golden: int = 0
    golden_until: float = 0.0
    # nagroda dzienna: dzień ostatniego odbioru + seria
    daily_last_day: int = 0
    daily_streak: int = 0
    # questy dzienne: dzień puli, wybrane zadania, licznik startowy i ukończone
    quest_day: int = 0
    daily_picks: list[str] = field(default_factory=list)
    daily_base: dict[str, float] = field(default_factory=dict)
    daily_done: list[str] = field(default_factory=list)
    weekly_key: int = 0
    weekly_base: dict[str, float] = field(default_factory=dict)
    weekly_done: bool = False
    # onboarding: numer kroku (99 = wyłączony)
    onboard: int = 0
    # kosmetyki profilu: gemy, kupione przedmioty i założony wygląd
    gems: int = GEM_START
    owned_cosmetics: list[str] = field(default_factory=list)
    look: dict[str, str] = field(
        default_factory=lambda: {
            "avatar": DEFAULT_AVATAR, "overlay": "", "held": "", "aura": "", "pet": "", "bg": ""
        }
    )
    # name + token urządzenia + czas ostatniej synchronizacji; puste = gra bez konta
    account: dict[str, object] = field(default_factory=dict)
    # wydarzenia serwerowe: mnożniki żyją tylko w pamięci, a quest eventowy ma
    # własny licznik startowy, żeby jego postęp nie cofał się po restarcie
    event_coins: float = 1.0
    event_world: str = ""
    event_world_mult: float = 1.0
    event_name: str = ""
    event_quest: dict[str, object] = field(default_factory=dict)
    event_key: int = 0
    event_base: dict[str, float] = field(default_factory=dict)
    event_done: bool = False

    def __post_init__(self) -> None:
        for upgrade in UPGRADES:
            self.levels.setdefault(upgrade.id, 0)
        if self.world_id not in WORLD_BY_ID:
            self.world_id = "earth"
        self.worlds = [wid for wid in self.worlds if wid in WORLD_BY_ID]
        if "earth" not in self.worlds:
            self.worlds.insert(0, "earth")
        if self.world_id not in self.worlds:
            self.worlds.append(self.world_id)
        for key, value in DEFAULT_SETTINGS.items():
            self.settings.setdefault(key, value)
        try:
            self.settings["volume"] = max(0, min(100, int(self.settings["volume"])))
        except (TypeError, ValueError):
            self.settings["volume"] = int(DEFAULT_SETTINGS["volume"])
        try:
            self.settings["sfx_volume"] = max(0, min(100, int(self.settings["sfx_volume"])))
        except (TypeError, ValueError):
            self.settings["sfx_volume"] = int(DEFAULT_SETTINGS["sfx_volume"])
        for perk in PERKS:
            try:
                level = int(self.perks.get(perk.id, 0))
            except (TypeError, ValueError):
                level = 0
            self.perks[perk.id] = max(0, min(len(perk.costs), level))
        try:
            spent = int(self.prestige_spent)
        except (TypeError, ValueError):
            spent = 0
        self.prestige_spent = max(0, min(spent, max(0, int(self.prestige))))
        self.settings["beta"] = bool(self.settings.get("beta"))
        self.settings["lang"] = (
            "en" if str(self.settings.get("lang", "pl")).lower().startswith("en") else "pl"
        )
        self.normalize_cosmetics()

    # --- kosmetyki ---

    def normalize_cosmetics(self) -> None:
        """Naprawia gemy, listę zakupów i założony wygląd po wczytaniu zapisu."""
        try:
            self.gems = max(0, min(1_000_000_000, int(self.gems)))
        except (TypeError, ValueError):
            self.gems = GEM_START
        known = {item.id for item in COSMETICS}
        clean: list[str] = []
        for cid in self.owned_cosmetics:
            if isinstance(cid, str) and cid in known and cid != DEFAULT_AVATAR and cid not in clean:
                clean.append(cid)
        self.owned_cosmetics = clean
        look = self.look if isinstance(self.look, dict) else {}
        chosen = {
            "avatar": DEFAULT_AVATAR, "overlay": "", "held": "", "aura": "", "pet": "", "bg": ""
        }
        for kind in ("avatar", "overlay", "held", "aura", "pet", "bg"):
            cid = look.get(kind)
            item = COSMETIC_BY_ID.get(cid) if isinstance(cid, str) else None
            if item is not None and item.kind == kind and self.owns_cosmetic(item):
                chosen[kind] = item.id
        self.look = chosen

    def owns_cosmetic(self, item: Cosmetic) -> bool:
        return item.price <= 0 or item.id in self.owned_cosmetics

    def buy_cosmetic(self, item: Cosmetic) -> int:
        """Kupuje przedmiot za gemy; zwraca wydane gemy albo 0, gdy brakuje środków."""
        if self.owns_cosmetic(item) or item.price <= 0 or self.gems < item.price:
            return 0
        self.gems -= item.price
        self.owned_cosmetics.append(item.id)
        return item.price

    def equip_cosmetic(self, item: Cosmetic) -> bool:
        if not self.owns_cosmetic(item):
            return False
        self.look[item.kind] = item.id
        return True

    def clear_cosmetic(self, kind: str) -> None:
        """Zdejmuje nakładkę, trzymany przedmiot, aurę, maskotkę albo tło."""
        if kind in ("overlay", "held", "aura", "pet", "bg"):
            self.look[kind] = ""

    def equipped(self, kind: str) -> Cosmetic | None:
        item = COSMETIC_BY_ID.get(str(self.look.get(kind) or ""))
        if item is not None and item.kind == kind and self.owns_cosmetic(item):
            return item
        return None

    # --- sily ---

    def base_click(self) -> float:
        return 1.0 + sum(u.click * self.levels[u.id] for u in UPGRADES)

    def base_income(self) -> float:
        return sum(u.cps * self.levels[u.id] for u in UPGRADES)

    def prestige_multiplier(self) -> float:
        return 1.0 + PRESTIGE_BONUS * self.prestige

    # --- sklep prestiżu ---

    def perk_level(self, perk_id: str) -> int:
        return int(self.perks.get(perk_id, 0))

    def prestige_available(self) -> int:
        """Punkty prestiżu, które zostały do wydania w sklepie."""
        return max(0, int(self.prestige) - int(self.prestige_spent))

    def perk_multiplier(self) -> float:
        """Dochód z „Żyły złotej”: +5% za każdy kupiony poziom."""
        return 1.0 + PERK_INCOME_STEP * self.perk_level("income")

    def click_perk_multiplier(self) -> float:
        """Wartość kliknięcia ze „Złotych palców”: +20% za poziom."""
        return 1.0 + PERK_CLICK_STEP * self.perk_level("clicks")

    def perk_cost(self, perk: Perk) -> int:
        return perk.cost(self.perk_level(perk.id))

    def buy_perk(self, perk: Perk) -> int:
        """Kupuje kolejny poziom; zwraca zużyte punkty albo 0, gdy ich brakuje."""
        cost = self.perk_cost(perk)
        if cost <= 0 or cost > self.prestige_available():
            return 0
        self.perks[perk.id] = self.perk_level(perk.id) + 1
        self.prestige_spent += cost
        return cost

    def golden_gap_scale(self) -> float:
        """Skrócenie przerwy między złotymi monetami (maksymalnie -48%)."""
        return max(0.4, 1.0 - PERK_GOLDEN_STEP * self.perk_level("goldcoin"))

    def world_discount(self) -> float:
        """Zniżka na światy ze sklepu prestiżu (maksymalnie -24%)."""
        return max(0.5, 1.0 - PERK_WORLD_STEP * self.perk_level("cheapworlds"))

    def world_price(self, world: World) -> float:
        """Cena świata po zniżce z sklepu prestiżu."""
        return world.cost * self.world_discount()

    # --- wydarzenia ---

    def event_multiplier(self) -> float:
        """Mnożnik z wydarzeń: weekend ×N, a boss-świat działa tylko w nim."""
        mult = max(1.0, float(self.event_coins))
        if self.event_world and self.world_id == self.event_world:
            mult *= max(1.0, float(self.event_world_mult))
        return mult

    def sync_event_quest(self, spec: dict) -> None:
        """Nowe wydarzenie = nowy licznik startowy dla jego questa."""
        key = int(spec.get("key") or 0)
        if key == self.event_key:
            return
        self.event_key = key
        self.event_base = {
            "clicks": float(self.clicks),
            "purchases": float(self.purchases),
            "golden": float(self.golden),
        }
        self.event_done = False

    def event_quest_progress(self) -> float:
        spec = self.event_quest
        stat = str(spec.get("stat") or "")
        if not stat:
            return 0.0
        return max(0.0, self._quest_stat(stat) - float(self.event_base.get(stat, 0.0)))

    def check_event_quest(self) -> float:
        """Kończy quest eventowy i wypłaca nagrodę (raz na wydarzenie)."""
        spec = self.event_quest
        if not spec or self.event_done:
            return 0.0
        target = float(spec.get("target") or 0)
        if target <= 0 or self.event_quest_progress() < target:
            return 0.0
        minutes = float(spec.get("minutes") or 5)
        reward = max(500.0, self.income_no_boost() * 60.0 * minutes)
        self.event_done = True
        self.add(reward)
        return reward

    def achievement_multiplier(self) -> float:
        return 1.0 + ACHIEVEMENT_BONUS * len(self.achievements)

    def quest_multiplier(self) -> float:
        return 1.0 + QUEST_BONUS * len(self.quests)

    def world_info(self) -> World:
        return WORLD_BY_ID.get(self.world_id, WORLDS[0])

    def world_multiplier(self) -> float:
        return self.world_info().multiplier

    def unlocked_worlds(self) -> list[World]:
        return [world for world in WORLDS if world.id in self.worlds]

    def world_unlocked(self, world: World) -> bool:
        """Czy prestiż pozwala już kupić ten świat."""
        return self.prestige >= world.rebirths

    def buy_world(self, world: World) -> int:
        """Kupuje dostęp do świata; zwraca wydaną kwotę albo 0, gdy brak monet lub prestiżu."""
        price = self.world_price(world)
        if world.id in self.worlds or self.coins < price or not self.world_unlocked(world):
            return 0
        self.coins -= price
        self.worlds.append(world.id)
        self.world_id = world.id
        self.purchases += 1
        return int(price)

    def global_multiplier(self) -> float:
        return (
            self.prestige_multiplier()
            * self.achievement_multiplier()
            * self.quest_multiplier()
            * self.world_multiplier()
            * self.perk_multiplier()
        )

    def boost_active(self) -> bool:
        return time.time() < self.boost_until

    def boost_multiplier(self) -> float:
        return BOOST_MULTIPLIER if self.boost_active() else 1.0

    def golden_bonus(self) -> float:
        """Bonus ×3 ze złotej monety (krótki, niezależny od szału)."""
        return GOLDEN_MULTIPLIER if time.time() < self.golden_until else 1.0

    def creator_bonus(self) -> float:
        """Bonus z kodu twórcy — działa tylko na kliknięcia, nie na dochód."""
        return 1.0 + CREATOR_TAP_BONUS if time.time() < self.creator_until else 1.0

    def click_value(self) -> float:
        return (
            (self.base_click() + self.base_income() * CLICK_INCOME_SHARE)
            * self.global_multiplier()
            * self.boost_multiplier()
            * self.golden_bonus()
            * self.event_multiplier()
            * self.creator_bonus()
            * self.click_perk_multiplier()
        )

    def income(self) -> float:
        return (
            self.base_income()
            * self.global_multiplier()
            * self.boost_multiplier()
            * self.golden_bonus()
            * self.event_multiplier()
        )

    def income_no_boost(self) -> float:
        return self.base_income() * self.global_multiplier()

    # --- codzienna nagroda ---

    def daily_ready(self, day: int | None = None) -> bool:
        """Czy nagroda za dzisiejszy dzień jest jeszcze do odebrania."""
        return self.daily_last_day != (local_day() if day is None else day)

    def daily_claim(self, day: int | None = None) -> tuple[float, int]:
        """Odbiera nagrodę lokalnie (gra bez konta). Zwraca (monety, seria)."""
        today = local_day() if day is None else day
        streak = self.daily_streak + 1 if self.daily_last_day == previous_day(today) else 1
        self.daily_last_day = today
        self.daily_streak = streak
        minutes = DAILY_MINUTES[min(len(DAILY_MINUTES) - 1, streak - 1)]
        reward = max(500.0, self.income_no_boost() * 60.0 * minutes)
        self.add(reward)
        return reward, streak

    def daily_claim_server(self, day: int, streak: int, minutes: float) -> float:
        """Nagroda policzona po stronie serwera - monety dopisujemy tylko lokalnie."""
        self.daily_last_day = day
        self.daily_streak = streak
        reward = max(500.0, self.income_no_boost() * 60.0 * minutes)
        self.add(reward)
        return reward

    # --- questy dzienne ---

    def _quest_stat(self, key: str) -> float:
        return float(
            {
                "clicks": self.clicks,
                "purchases": self.purchases,
                "boost_uses": self.boost_uses,
                "golden": self.golden,
                "playtime": self.playtime,
            }.get(key, 0.0)
        )

    def sync_daily_quests(self, day: int | None = None, week: int | None = None) -> None:
        """Nowy dzień = nowa pula trzech questów; nowy tydzień = nowy quest tygodniowy."""
        today = local_day() if day is None else day
        this_week = local_week() if week is None else week
        if self.quest_day == today and self.weekly_key == this_week:
            return
        if self.quest_day != today:
            pools: dict[str, list[DailyQuest]] = {}
            for quest in DAILY_QUESTS:
                if self.clicks < quest.need_clicks:
                    continue
                pools.setdefault(quest.stat, []).append(quest)
            rng = random.Random(today * 7919 + 13)
            stats = sorted(pools)
            rng.shuffle(stats)
            picks: list[str] = []
            for stat in stats[:DAILY_QUEST_COUNT]:
                picks.append(rng.choice(pools[stat]).id)
            self.quest_day = today
            self.daily_picks = picks
            self.daily_base = {quest.stat: self._quest_stat(quest.stat) for quest in DAILY_QUESTS}
            self.daily_done = []
        if self.weekly_key != this_week:
            self.weekly_key = this_week
            self.weekly_base = {quest.stat: self._quest_stat(quest.stat) for quest in DAILY_QUESTS}
            self.weekly_done = False

    def daily_quest_by_id(self, quest_id: str) -> DailyQuest | None:
        for quest in DAILY_QUESTS:
            if quest.id == quest_id:
                return quest
        if quest_id == WEEKLY_QUEST.id:
            return WEEKLY_QUEST
        return None

    def active_daily_quests(self) -> list[DailyQuest]:
        found = [self.daily_quest_by_id(qid) for qid in self.daily_picks]
        return [quest for quest in found if quest is not None]

    def daily_progress(self, quest: DailyQuest, weekly: bool = False) -> float:
        base = self.weekly_base if weekly else self.daily_base
        return max(0.0, self._quest_stat(quest.stat) - float(base.get(quest.stat, 0.0)))

    def daily_reward(self, quest: DailyQuest) -> float:
        """Nagroda w monetach - rośnie razem z dochodem, więc nigdy nie jest śmieciowa."""
        return max(500.0, self.income_no_boost() * 60.0 * quest.minutes)

    def check_daily_quests(self) -> list[tuple[DailyQuest, float]]:
        """Kończy dzisiejsze questy i quest tygodniowy, dopisując monety."""
        self.sync_daily_quests()
        done: list[tuple[DailyQuest, float]] = []
        for quest in self.active_daily_quests():
            if quest.id in self.daily_done:
                continue
            if self.daily_progress(quest) >= quest.target:
                reward = self.daily_reward(quest)
                self.daily_done.append(quest.id)
                self.add(reward)
                done.append((quest, reward))
        if not self.weekly_done and self.daily_progress(WEEKLY_QUEST, weekly=True) >= WEEKLY_QUEST.target:
            reward = self.daily_reward(WEEKLY_QUEST)
            self.weekly_done = True
            self.add(reward)
            done.append((WEEKLY_QUEST, reward))
        return done

    # --- akcje ---

    def add(self, amount: float) -> None:
        # uszkodzony zapis albo przepełnienie nie może wprowadzić "nan"/"inf" do gry
        amount = float(amount)
        if not math.isfinite(amount):
            return
        self.coins += amount
        self.run_earned += amount
        self.total_earned += amount

    def buy(self, upgrade: Upgrade, count: int) -> int:
        """Kupuje count poziomow; zwraca wydana kwote albo 0, gdy brak monet."""
        if count <= 0:
            return 0
        cost = bulk_cost(upgrade, self.levels[upgrade.id], count)
        if self.coins < cost:
            return 0
        self.coins -= cost
        self.levels[upgrade.id] += count
        self.purchases += count
        return cost

    def prestige_gain(self) -> int:
        """Punkty za to życie - liczą się monety na koncie, maksymalnie PRESTIGE_MAX_GAIN."""
        raw = int(math.sqrt(max(self.coins, 0.0) / PRESTIGE_DIVISOR))
        return min(PRESTIGE_MAX_GAIN, raw)

    def prestige_next_threshold(self) -> float:
        """Ile monet musi być na koncie, żeby wpadł kolejny punkt prestiżu."""
        raw = int(math.sqrt(max(self.coins, 0.0) / PRESTIGE_DIVISOR))
        step = min(PRESTIGE_MAX_GAIN, raw + 1)
        return step**2 * PRESTIGE_DIVISOR

    def prestige_progress(self) -> float:
        """Pasek liczy się z balansu, więc wydawanie monet cofa progres tak samo jak saldo."""
        threshold = self.prestige_next_threshold()
        if threshold <= 0:
            return 1.0
        return max(0.0, min(1.0, self.coins / threshold))

    def do_prestige(self) -> int:
        gain = self.prestige_gain()
        if gain < 1:
            return 0
        self.prestige += gain
        self.gems += gain * GEM_REBIRTH  # rebirth płaci też gemami na kosmetyki
        self.coins = 0.0
        self.run_earned = 0.0
        self.world_id = "earth"  # światy cofają się razem z życiem
        self.worlds = ["earth"]
        self.boost_until = 0.0
        self.boost_ready_at = 0.0
        for upgrade in UPGRADES:
            self.levels[upgrade.id] = 0
        # "Zalążek" ze sklepu prestiżu: nowe życie nie startuje od zera
        head = self.perk_level("headstart")
        if head:
            self.levels["auto"] += 2 * head
            self.levels["mine"] += head
        return gain

    def unlock_achievements(self) -> list[Achievement]:
        fresh: list[Achievement] = []
        for achievement in ACHIEVEMENTS:
            if achievement.id not in self.achievements and achievement.test(self):
                self.achievements.append(achievement.id)
                fresh.append(achievement)
        if fresh:
            self.gems += GEM_ACHIEVEMENT * len(fresh)
        return fresh

    def check_quests(self) -> list[Quest]:
        """Konczy questy, ktorych cel zostal osiagniety, i wyplaca nagrody."""
        done: list[Quest] = []
        for quest in QUESTS:
            if quest.id in self.quests:
                continue
            if quest.progress(self) >= quest.target:
                self.quests.append(quest.id)
                self.add(float(quest.reward))
                done.append(quest)
        return done

    def reset(self) -> None:
        self.coins = 0.0
        self.run_earned = 0.0
        self.total_earned = 0.0
        self.clicks = 0
        self.purchases = 0
        self.prestige = 0
        self.prestige_spent = 0
        self.perks = {perk.id: 0 for perk in PERKS}
        self.boost_uses = 0
        self.playtime = 0.0
        self.boost_until = 0.0
        self.boost_ready_at = 0.0
        self.world_id = "earth"
        self.worlds = ["earth"]
        self.achievements = []
        self.quests = []
        self.gems = GEM_START
        self.owned_cosmetics = []
        self.look = {"avatar": DEFAULT_AVATAR, "overlay": "", "bg": ""}
        self.golden = 0
        self.golden_until = 0.0
        self.onboard = 0
        self.daily_picks = []
        self.daily_base = {}
        self.daily_done = []
        self.weekly_base = {}
        self.weekly_done = False
        self.quest_day = 0
        self.weekly_key = 0
        for upgrade in UPGRADES:
            self.levels[upgrade.id] = 0


ACHIEVEMENTS: tuple[Achievement, ...] = (
    Achievement("first_click", "Pierwsza moneta", "Kliknij monetę", lambda s: s.clicks >= 1, en="First coin", en_desc="Click the coin"),
    Achievement("clicks_100", "Rozgrzewka", "100 kliknięć", lambda s: s.clicks >= 100, en="Warm-up", en_desc="100 clicks"),
    Achievement("clicks_1000", "Palce ze stali", "1000 kliknięć", lambda s: s.clicks >= 1000, en="Steel fingers", en_desc="1 000 clicks"),
    Achievement("clicks_10000", "Klikomaniak", "10 tys. kliknięć", lambda s: s.clicks >= 10_000, en="Click maniac", en_desc="10k clicks"),
    Achievement("earn_1k", "Zbieracz", "Zarób 1 tys. monet", lambda s: s.total_earned >= 1_000, en="Collector", en_desc="Earn 1k coins"),
    Achievement("earn_100k", "Bogacz", "Zarób 100 tys. monet", lambda s: s.total_earned >= 100_000, en="Rich", en_desc="Earn 100k coins"),
    Achievement("earn_10m", "Magnat", "Zarób 10 mln monet", lambda s: s.total_earned >= 10_000_000, en="Tycoon", en_desc="Earn 10M coins"),
    Achievement("earn_1b", "Władca monet", "Zarób 1 mld monet", lambda s: s.total_earned >= 1_000_000_000, en="Coin lord", en_desc="Earn 1B coins"),
    Achievement("earn_1t", "Władca kosmosu", "Zarób 1 bln monet", lambda s: s.total_earned >= 1_000_000_000_000, en="Space lord", en_desc="Earn 1T coins"),
    Achievement("buy_10", "Kupiec", "Kup 10 ulepszeń", lambda s: s.purchases >= 10, en="Merchant", en_desc="Buy 10 upgrades"),
    Achievement("buy_50", "Inwestor", "Kup 50 ulepszeń", lambda s: s.purchases >= 50, en="Investor", en_desc="Buy 50 upgrades"),
    Achievement("buy_150", "Imperium", "Kup 150 ulepszeń", lambda s: s.purchases >= 150, en="Empire", en_desc="Buy 150 upgrades"),
    Achievement("cps_100", "Automatyzacja", "100 monet na sekundę", lambda s: s.income_no_boost() >= 100, en="Automation", en_desc="100 coins per second"),
    Achievement("cps_10k", "Fabrykant", "10 tys. monet na sekundę", lambda s: s.income_no_boost() >= 10_000, en="Manufacturer", en_desc="10k coins per second"),
    Achievement("cps_1m", "Monetowa maszyna", "1 mln monet na sekundę", lambda s: s.income_no_boost() >= 1_000_000, en="Money machine", en_desc="1M coins per second"),
    Achievement("cps_1b", "Reaktor monet", "1 mld monet na sekundę", lambda s: s.income_no_boost() >= 1_000_000_000, en="Coin reactor", en_desc="1B coins per second"),
    Achievement("boost", "Szał", "Użyj szału klikania", lambda s: s.boost_uses >= 1, en="Frenzy", en_desc="Use the click frenzy"),
    Achievement("prestige", "Odrodzenie", "Wykonaj pierwszy rebirth", lambda s: s.prestige >= 1, en="Rebirth", en_desc="Do your first rebirth"),
    Achievement("worlds_3", "Podróżnik", "Kup 3 światy", lambda s: len(s.unlocked_worlds()) >= 3, en="Traveller", en_desc="Buy 3 worlds"),
    Achievement("worlds_6", "Dalsze horyzonty", "Kup 6 światów", lambda s: len(s.unlocked_worlds()) >= 6, en="Further horizons", en_desc="Buy 6 worlds"),
    Achievement("worlds_5", "Zdobywca światów", "Kup wszystkie światy", lambda s: len(s.unlocked_worlds()) >= len(WORLDS), en="World conqueror", en_desc="Buy every world"),
    Achievement("quests_10", "Łowca questów", "Ukończ 10 questów", lambda s: len(s.quests) >= 10, en="Quest hunter", en_desc="Complete 10 quests"),
)


QUESTS: tuple[Quest, ...] = (
    Quest("clicks_50", "Pierwsze wprawki", "Kliknij monetę 50 razy", 50, 100, lambda s: s.clicks, en="First steps", en_desc="Click the coin 50 times"),
    Quest("buy_10", "Małe inwestycje", "Kup 10 ulepszeń", 10, 300, lambda s: s.purchases, en="Small investments", en_desc="Buy 10 upgrades"),
    Quest("clicks_500", "Palce w ruchu", "Kliknij monetę 500 razy", 500, 1_500, lambda s: s.clicks, en="Fingers moving", en_desc="Click the coin 500 times"),
    Quest("world_moon", "Lot na Księżyc", "Kup Księżyc", 2, 4_000, lambda s: len(s.unlocked_worlds()), en="Flight to the Moon", en_desc="Buy the Moon"),
    Quest("buy_40", "Rozbudowa", "Kup 40 ulepszeń", 40, 8_000, lambda s: s.purchases, en="Expansion", en_desc="Buy 40 upgrades"),
    Quest("income_100", "Pierwszy dochód", "Osiągnij 100 monet na sekundę", 100, 12_000, lambda s: s.income_no_boost(), en="First income", en_desc="Reach 100 coins per second"),
    Quest("earn_100k", "Sto tysięcy", "Zarób 100 tys. monet w jednym życiu", 100_000, 20_000, lambda s: s.run_earned, en="One hundred thousand", en_desc="Earn 100k coins in one life"),
    Quest("boost_3", "Szałowy gracz", "Użyj szału klikania 3 razy", 3, 30_000, lambda s: s.boost_uses, en="Frenzied player", en_desc="Use the click frenzy 3 times"),
    Quest("world_mars", "Czerwona planeta", "Kup Marsa", 3, 40_000, lambda s: len(s.unlocked_worlds()), en="Red planet", en_desc="Buy Mars"),
    Quest("income_5k", "Maszyna do monet", "Osiągnij 5 tys. monet na sekundę", 5_000, 400_000, lambda s: s.income_no_boost(), en="Coin machine", en_desc="Reach 5k coins per second"),
    Quest("earn_10m", "Dziesięć milionów", "Zarób 10 mln monet w jednym życiu", 10_000_000, 1_500_000, lambda s: s.run_earned, en="Ten million", en_desc="Earn 10M coins in one life"),
    Quest("prestige_5", "Pięć odrodzeń", "Zdobądź 5 pkt prestiżu", 5, 2_000_000, lambda s: s.prestige, en="Five rebirths", en_desc="Reach 5 rebirth points"),
    Quest("world_saturn", "Pierścienie", "Kup Saturna", 4, 800_000, lambda s: len(s.unlocked_worlds()), en="Rings", en_desc="Buy Saturn"),
    Quest("world_galaxy", "Droga Mleczna", "Kup Galaktykę", 5, 40_000_000, lambda s: len(s.unlocked_worlds()), en="Milky Way", en_desc="Buy the Galaxy"),
    Quest("world_nebula", "Kolorowy gaz", "Kup Mgławicę", 6, 900_000_000_000, lambda s: len(s.unlocked_worlds()), en="Colorful gas", en_desc="Buy the Nebula"),
    Quest("world_quasar", "Najjaśniejszy punkt", "Kup Kwazar", 7, 1_000_000_000_000_000, lambda s: len(s.unlocked_worlds()), en="Brightest point", en_desc="Buy the Quasar"),
    Quest("world_void", "Koniec mapy", "Kup Pustkę", 8, 5_000_000_000_000_000, lambda s: len(s.unlocked_worlds()), en="End of the map", en_desc="Buy the Void"),
    Quest("prestige_25", "Dwadzieścia pięć żyć", "Zdobądź 25 pkt prestiżu", 25, 5_000_000_000_000, lambda s: s.prestige, en="Twenty-five lives", en_desc="Reach 25 rebirth points"),
    Quest("clicks_5000", "Palce z tytanu", "Kliknij monetę 5 tys. razy", 5_000, 400_000, lambda s: s.clicks, en="Titanium fingers", en_desc="Click the coin 5 000 times"),
    Quest("golden_25", "Łowca złota", "Zbierz 25 złotych monet", 25, 5_000_000, lambda s: s.golden, en="Gold hunter", en_desc="Collect 25 golden coins"),
    Quest("daily_7", "Tydzień z grą", "Odbierz nagrodę dzienną 7 dni z rzędu", 7, 10_000_000, lambda s: s.daily_streak, en="A week in game", en_desc="Claim the daily reward 7 days in a row"),
    Quest("world_singularity", "Osobliwość", "Kup Osobliwość", 9, 2_000_000_000_000_000_000, lambda s: len(s.unlocked_worlds()), en="Singularity", en_desc="Buy the Singularity"),
    Quest("world_dream", "Sen na jawie", "Kup Sen", 10, 8_000_000_000_000_000_000_000, lambda s: len(s.unlocked_worlds()), en="Lucid dream", en_desc="Buy Dream"),
    Quest("world_aurum", "Spadające złoto", "Kup Aurumfall", 11, 3_000_000_000_000_000_000_000_000, lambda s: len(s.unlocked_worlds()), en="Falling gold", en_desc="Buy Aurumfall"),
    Quest("prestige_50", "Pięćdziesiąt żyć", "Zdobądź 50 pkt prestiżu", 50, 500_000_000_000_000_000, lambda s: s.prestige, en="Fifty lives", en_desc="Reach 50 rebirth points"),
)


DAILY_QUESTS: tuple[DailyQuest, ...] = (
    DailyQuest("dq_clicks_200", "Rozgrzewka palców", "Kliknij monetę 200 razy", "clicks", 200, 1.0,
               en="Finger warm-up", en_desc="Click the coin 200 times"),
    DailyQuest("dq_clicks_600", "Szybkie palce", "Kliknij monetę 600 razy", "clicks", 600, 2.0,
               en="Fast fingers", en_desc="Click the coin 600 times"),
    DailyQuest("dq_clicks_1500", "Kliknięciowa burza", "Kliknij monetę 1,5 tys. razy", "clicks", 1_500, 3.0,
               en="Click storm", en_desc="Click the coin 1 500 times", need_clicks=200),
    DailyQuest("dq_buy_25", "Małe zakupy", "Kup 25 ulepszeń", "purchases", 25, 1.5,
               en="Small shopping", en_desc="Buy 25 upgrades"),
    DailyQuest("dq_buy_80", "Wielkie zakupy", "Kup 80 ulepszeń", "purchases", 80, 3.0,
               en="Big shopping", en_desc="Buy 80 upgrades", need_clicks=60),
    DailyQuest("dq_boost_3", "Szał dnia", "Użyj szału 3 razy", "boost_uses", 3, 2.0,
               en="Frenzy of the day", en_desc="Use the frenzy 3 times"),
    DailyQuest("dq_golden_2", "Złoty łowca", "Zbierz 2 złote monety", "golden", 2, 3.0,
               en="Gold hunter", en_desc="Collect 2 golden coins"),
    DailyQuest("dq_time_600", "Dziesięć minut", "Spędź w grze 10 minut", "playtime", 600, 1.5,
               en="Ten minutes", en_desc="Spend 10 minutes in the game"),
)


WEEKLY_QUEST = DailyQuest(
    "dq_weekly_gold", "Złoty tydzień",
    f"Zbierz {WEEKLY_GOLDEN_TARGET} złotych monet w tym tygodniu",
    "golden", WEEKLY_GOLDEN_TARGET, 15.0,
    en="Golden week",
    en_desc=f"Collect {WEEKLY_GOLDEN_TARGET} golden coins this week",
)


# ------------------------------------------------------------ liczby ---


def fmt(value: float) -> str:
    """Formatuje liczbe: 0,5 / 999 / 1,5 tys. / 2,3 mln (po angielsku 1.5K / 2.3M)."""
    try:
        value = float(value)
    except (TypeError, ValueError):
        return "0"
    if not math.isfinite(value):
        return "0"  # uszkodzony zapis nie może wypisać w grze "nan"
    pretty = LANG == "pl"
    if value < 999.5:
        if abs(value - round(value)) < 0.05:
            return str(int(round(value)))
        text = f"{value:.1f}"
        return text.replace(".", ",") if pretty else text

    units = (
        (1_000.0, "tys.", "K"), (1_000_000.0, "mln", "M"), (1_000_000_000.0, "mld", "B"),
        (1e12, "bln", "T"), (1e15, "bld", "Q"), (1e18, "try.", "Qi"),
        (1e21, "tryd.", "Sx"), (1e24, "kwadr.", "Sp"),
    )
    for index, (size, pl_suffix, en_suffix) in enumerate(units):
        scaled = value / size
        next_size = units[index + 1][0] if index + 1 < len(units) else None
        if next_size is None or value < next_size * 0.9995:
            digits = 0 if scaled >= 100 else 1
            text = f"{scaled:.{digits}f}"
            if pretty:
                text = text.replace(".", ",")
            return f"{text} {pl_suffix if pretty else en_suffix}"
    return f"{value:.0f}"


def as_number(value: object, default: float = 0.0) -> float:
    """Liczba z danych serwera - zły typ nie może wywrócić odświeżania interfejsu."""
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default
    return number if math.isfinite(number) else default


def format_duration(seconds: float) -> str:
    total = int(max(seconds, 0))
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours} h {minutes} min"
    if minutes:
        return f"{minutes} min {secs} s"
    return f"{secs} s"


def format_clock(seconds: float) -> str:
    total = int(math.ceil(max(seconds, 0)))
    minutes, secs = divmod(total, 60)
    return f"{minutes}:{secs:02d}"


def local_day(stamp: float | None = None) -> int:
    """Dzień z kalendarza gracza jako liczba YYYYMMDD."""
    moment = time.localtime(time.time() if stamp is None else stamp)
    return moment.tm_year * 10000 + moment.tm_mon * 100 + moment.tm_mday


def previous_day(day: int) -> int:
    """Poprzedni dzień w tym samym formacie (przejścia miesiąca i roku też)."""
    year, month, number = day // 10000, (day // 100) % 100, day % 100
    stamp = time.mktime((year, month, number, 12, 0, 0, 0, 0, -1)) - 86_400
    return local_day(stamp)


def local_week(stamp: float | None = None) -> int:
    """Tydzień jako rok * 100 + numer tygodnia - klucz questu tygodniowego."""
    moment = time.localtime(time.time() if stamp is None else stamp)
    return moment.tm_year * 100 + int(time.strftime("%W", moment))


def default_ui_scale(screen_height: int) -> int:
    """Domyślna skala interfejsu dla wysokości ekranu.

    Pełny układ potrzebuje ~1000 px wysokości: na laptopie 1366×768 przy 100%
    moneta zostaje zmiażdżona przez grid. Świeży profil startuje więc od skali,
    która się mieści, a gracz może ją zmienić w Ustawieniach.
    """
    if screen_height >= 900:
        return 100
    if screen_height >= 840:
        return 90
    return 80


def ui_scale(settings: dict) -> float:
    """Skala interfejsu z ustawień (80-100%)."""
    try:
        value = int(settings.get("ui_scale", 100))
    except (TypeError, ValueError):
        value = 100
    return max(UI_SCALES[0], min(UI_SCALES[-1], value)) / 100.0





def mix(color_a: str, color_b: str, ratio: float) -> str:
    """Miesza dwa kolory HEX: 0 = pierwszy, 1 = drugi."""
    ratio = max(0.0, min(1.0, ratio))
    start = color_a.lstrip("#")
    end = color_b.lstrip("#")
    parts = []
    for index in (0, 2, 4):
        low = int(start[index:index + 2], 16)
        high = int(end[index:index + 2], 16)
        parts.append(int(low + (high - low) * ratio))
    return "#{:02x}{:02x}{:02x}".format(*parts)


def lighten(color: str, amount: float) -> str:
    """Rozjaśnia kolor HEX o amount (0..1) - poświata i połysk."""
    return mix(color, "#ffffff", amount)


# ------------------------------------------------------------- koszty ---


# Poziom wyższy niż to nie zdarza się w grze, a chroni koszty przed przepełnieniem.
MAX_LEVEL = 1_000_000
# Cena "nie do zapłacenia" - potęgi w kosztach nasycają się tutaj zamiast rzucać OverflowError.
COST_LIMIT = 1e300


def safe_pow(growth: float, exponent: float) -> float:
    """`growth**exponent` bez wyjątku przy przepełnieniu (koszty nasycają się)."""
    try:
        value = growth**exponent
    except OverflowError:
        return COST_LIMIT
    return value if math.isfinite(value) else COST_LIMIT


def upgrade_cost(upgrade: Upgrade, level: int) -> float:
    return min(COST_LIMIT, upgrade.base * safe_pow(upgrade.growth, level))


def bulk_cost(upgrade: Upgrade, level: int, count: int) -> int:
    if count <= 0:
        return 0
    growth = upgrade.growth
    first = upgrade_cost(upgrade, level)
    if count == 1:
        return round(first)
    total = first * (safe_pow(growth, count) - 1) / (growth - 1)
    return round(min(COST_LIMIT, total))


def affordable_count(upgrade: Upgrade, level: int, coins: float) -> int:
    growth = upgrade.growth
    first = upgrade.base * growth**level
    if coins < first:
        return 0
    try:
        count = math.floor(math.log(1 + coins * (growth - 1) / first) / math.log(growth))
    except ValueError:
        count = 1
    count = max(1, min(count, 10_000))
    while count > 1 and bulk_cost(upgrade, level, count) > coins:
        count -= 1
    while count < 10_000 and bulk_cost(upgrade, level, count + 1) <= coins:
        count += 1
    return count


# --------------------------------------------------------------- zapis ---

SAVE_BACKUP_COUNT = 5
# Informacje o pliku, z ktorego wczytano zapis (wersja gry, notatki wydania).
SAVE_META: dict[str, object] = {}
# Opis zmian zapisany przy aktualizacji - pokazujemy go raz po restarcie.
UPDATE_NOTES = ""
# Ostatnia tresc zapisana na dysk - chroni historie kopii przed autozapisem bez zmian.
LAST_SAVED_BYTES: bytes | None = None
# 2.5: postęp zapisujemy też lokalnie. Osobny plik od ustawień, bo autozapis
# zmienia go co kilka sekund i zjadałby historię kopii (rotate_save_backup).
PROGRESS_FILE = APP_DIR / "aurumfall_progress.json"
LAST_PROGRESS_BYTES: bytes | None = None
EXPORT_FORMAT = "aurumfall-save"
ERROR_LOG = APP_DIR / "aurumfall_error.log"
REPORT_URL = SYNC_URL + "/api/report"


def save_backup_path(index: int) -> Path:
    return APP_DIR / f"aurumfall_save.backup-{index}.json"


def rotate_save_backup() -> None:
    """Kopia poprzedniej wersji pliku zapisu.

    Rotacja rusza tylko wtedy, gdy tresc pliku naprawde sie zmienila - inaczej
    autozapis co 3 s wypchnalby cala historie w kilkanascie sekund.
    """
    if not SAVE_FILE.is_file():
        return
    try:
        current = SAVE_FILE.read_bytes()
    except OSError:
        return
    newest = save_backup_path(1)
    try:
        if newest.is_file() and newest.read_bytes() == current:
            return
    except OSError:
        pass
    for index in range(SAVE_BACKUP_COUNT - 1, 0, -1):
        source = save_backup_path(index)
        if source.is_file():
            try:
                source.replace(save_backup_path(index + 1))
            except OSError:
                pass
    try:
        write_bytes_safe(newest, current)
    except OSError:
        pass


def list_save_backups() -> list[tuple[int, Path, float, int]]:
    """Kopie zapisu: numer, plik, czas modyfikacji i rozmiar (najnowsza pierwsza)."""
    found: list[tuple[int, Path, float, int]] = []
    for index in range(1, SAVE_BACKUP_COUNT + 1):
        path = save_backup_path(index)
        if not path.is_file():
            continue
        try:
            stat = path.stat()
        except OSError:
            continue
        found.append((index, path, stat.st_mtime, stat.st_size))
    return found


def load_state() -> GameState:
    source = SAVE_FILE
    SAVE_META.clear()
    if not source.is_file() and not LEGACY_SAVE_FILE.is_file():
        SAVE_META["missing"] = True
        local = read_progress()
        if isinstance(local, dict):
            # jest tylko plik z postępem (np. skasowano ustawienia) - gramy dalej
            SAVE_META["missing"] = False
            return parse_state(local)
        return GameState()
    try:
        raw = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        # plik ustawień zniknął albo się uszkodził - postęp z pliku obok i tak ratuje grę
        SAVE_META["missing"] = False
        local = read_progress()
        if isinstance(local, dict):
            return parse_state(local)
        return GameState()
    if not isinstance(raw, dict):
        raw = {}
    version = str(raw.get("version") or "")
    SAVE_META["missing"] = False
    SAVE_META["version"] = version
    SAVE_META["notes"] = str(raw.get("notes") or "")
    if version and is_newer(version):
        # plik zapisala nowsza wersja gry - zostawiamy kopie, zanim cokolwiek nadpiszemy
        newer = APP_DIR / "aurumfall_save.newer.json"
        try:
            newer.write_bytes(source.read_bytes())
            SAVE_META["newer"] = True
            SAVE_META["newer_path"] = newer.name
        except OSError:
            pass
    base = parse_state(raw)
    local = read_progress()
    if isinstance(local, dict):
        carried = parse_state(local)  # postęp z pliku wygrywa jego ustawieniami
        carried.settings = base.settings
        carried.account = base.account
        if carried.last_seen <= 0:
            carried.last_seen = base.last_seen
        return carried
    return base


def is_count(value: object) -> bool:
    """Liczba całkowita z zapisu: skończona i nieujemna.

    `json` przyjmuje `Infinity`/`1e400`, a `int(inf)` rzuca OverflowError — taki
    plik wywracał całą grę przy starcie, zamiast zostać zignorowany.
    """
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
        and value >= 0
    )


def parse_state(raw: object) -> GameState:
    """Zamienia słownik zapisu (z pliku albo z serwera kont) w stan gry."""
    state = GameState()
    if not isinstance(raw, dict):
        return state

    for attr in ("coins", "run_earned", "total_earned", "playtime"):
        value = raw.get(attr)
        if isinstance(value, (int, float)) and math.isfinite(value) and value >= 0:
            setattr(state, attr, float(value))

    if "run_earned" not in raw and "total_earned" in raw:
        state.run_earned = state.total_earned

    for attr in ("boost_until", "boost_ready_at", "creator_until", "last_seen"):
        value = raw.get(attr)
        if isinstance(value, (int, float)) and math.isfinite(value) and value >= 0:
            setattr(state, attr, float(value))

    for attr in ("clicks", "purchases", "prestige", "prestige_spent", "boost_uses"):
        value = raw.get(attr)
        if is_count(value):
            setattr(state, attr, int(value))

    for attr in (
        "golden",
        "daily_last_day",
        "daily_streak",
        "quest_day",
        "weekly_key",
        "onboard",
    ):
        value = raw.get(attr)
        if is_count(value):
            setattr(state, attr, int(value))

    golden_until = raw.get("golden_until")
    if isinstance(golden_until, (int, float)) and math.isfinite(golden_until) and golden_until >= 0:
        state.golden_until = float(golden_until)

    creator_code = raw.get("creator_code")
    if isinstance(creator_code, str):
        state.creator_code = creator_code.strip()[:24]

    picks = raw.get("daily_picks")
    if isinstance(picks, list):
        known_daily = {quest.id for quest in DAILY_QUESTS}
        state.daily_picks = [
            picked for picked in picks if isinstance(picked, str) and picked in known_daily
        ][:DAILY_QUEST_COUNT]

    finished = raw.get("daily_done")
    if isinstance(finished, list):
        known_daily = {quest.id for quest in DAILY_QUESTS}
        state.daily_done = [
            done for done in finished if isinstance(done, str) and done in known_daily
        ]

    for attr in ("daily_base", "weekly_base"):
        values = raw.get(attr)
        if isinstance(values, dict):
            clean: dict[str, float] = {}
            for key, value in values.items():
                if isinstance(key, str) and isinstance(value, (int, float)) and math.isfinite(value):
                    clean[key[:24]] = float(max(0.0, value))
            setattr(state, attr, clean)

    if raw.get("weekly_done") is True:
        state.weekly_done = True

    world_id = raw.get("world_id")
    if isinstance(world_id, str) and world_id in WORLD_BY_ID:
        state.world_id = world_id

    bought = raw.get("worlds")
    if isinstance(bought, list):
        known_worlds = {w.id for w in WORLDS}
        state.worlds = [w for w in bought if isinstance(w, str) and w in known_worlds]
    else:
        # stare zapisy: światy były odblokowywane progiem zarobku (z szacunkiem dla prestiżu)
        state.worlds = [w.id for w in WORLDS if state.run_earned >= w.cost and state.world_unlocked(w)]
    if "earth" not in state.worlds:
        state.worlds.insert(0, "earth")
    if state.world_id not in state.worlds:
        state.worlds.append(state.world_id)

    levels = raw.get("levels")
    if isinstance(levels, dict):
        for upgrade in UPGRADES:
            level = levels.get(upgrade.id)
            if is_count(level):
                # absurdalny poziom z ręcznie zmienionego pliku wywalał koszty (1.18**1e18)
                state.levels[upgrade.id] = min(MAX_LEVEL, int(level))

    achievements = raw.get("achievements")
    if isinstance(achievements, list):
        known = {a.id for a in ACHIEVEMENTS}
        state.achievements = [a for a in achievements if isinstance(a, str) and a in known]

    quests = raw.get("quests")
    if isinstance(quests, list):
        known_quests = {q.id for q in QUESTS}
        state.quests = [q for q in quests if isinstance(q, str) and q in known_quests]

    # wydane punkty nie mogą przekroczyć zdobytych - inaczej sklep pokazałby ujemne saldo
    state.prestige_spent = max(0, min(state.prestige_spent, max(0, state.prestige)))

    perks = raw.get("perks")
    if isinstance(perks, dict):
        for perk in PERKS:
            value = perks.get(perk.id)
            if is_count(value):
                state.perks[perk.id] = min(len(perk.costs), int(value))

    event_key = raw.get("event_key")
    if is_count(event_key):
        state.event_key = int(event_key)
    event_base = raw.get("event_base")
    if isinstance(event_base, dict):
        clean_base: dict[str, float] = {}
        for key, value in event_base.items():
            if isinstance(key, str) and isinstance(value, (int, float)) and math.isfinite(value):
                clean_base[key[:24]] = float(max(0.0, value))
        state.event_base = clean_base
    if raw.get("event_done") is True:
        state.event_done = True

    gems = raw.get("gems")
    if isinstance(gems, (int, float)) and not isinstance(gems, bool) and math.isfinite(gems):
        # ujemne gemy z ręcznie zmienionego pliku nie mogą dać darmowej sakiewki
        state.gems = max(0, int(gems))

    owned = raw.get("owned_cosmetics")
    if isinstance(owned, list):
        known_cosmetics = {item.id for item in COSMETICS}
        state.owned_cosmetics = [
            cid
            for cid in owned
            if isinstance(cid, str) and cid in known_cosmetics and cid != DEFAULT_AVATAR
        ]

    look = raw.get("look")
    if isinstance(look, dict):
        for kind in ("avatar", "overlay", "held", "aura", "pet", "bg"):
            cid = look.get(kind)
            if isinstance(cid, str) and cid in COSMETIC_BY_ID:
                state.look[kind] = cid

    settings = raw.get("settings")
    if isinstance(settings, dict):
        for key, default in DEFAULT_SETTINGS.items():
            value = settings.get(key)
            if isinstance(default, bool) and isinstance(value, bool):
                state.settings[key] = value
            elif isinstance(default, str) and isinstance(value, str):
                state.settings[key] = value.strip()[:300]
            elif isinstance(value, (int, float)) and not isinstance(value, bool):
                state.settings[key] = int(max(0, min(100, value)))

    state.normalize_cosmetics()

    account = raw.get("account")
    if isinstance(account, dict):
        name = account.get("name")
        token = account.get("token")
        synced = account.get("last_sync")
        if isinstance(name, str) and isinstance(token, str):
            name, token = name.strip()[:32], token.strip()[:200]
            if name and token:
                state.account = {
                    "name": name,
                    "token": token,
                    "last_sync": float(synced)
                    if isinstance(synced, (int, float)) and math.isfinite(synced)
                    else 0.0,
                }

    return state


def state_to_dict(state: GameState) -> dict:
    """Stan gry jako słownik - ten sam kształt jedzie do pliku i na serwer kont."""
    return {
        "coins": state.coins,
        "run_earned": state.run_earned,
        "total_earned": state.total_earned,
        "clicks": state.clicks,
        "purchases": state.purchases,
        "prestige": state.prestige,
        "prestige_spent": state.prestige_spent,
        "perks": state.perks,
        "event_key": state.event_key,
        "event_base": state.event_base,
        "event_done": state.event_done,
        "boost_uses": state.boost_uses,
        "playtime": state.playtime,
        "boost_until": state.boost_until,
        "boost_ready_at": state.boost_ready_at,
        "creator_code": state.creator_code,
        "creator_until": state.creator_until,
        "last_seen": state.last_seen,
        "world_id": state.world_id,
        "worlds": state.worlds,
        "levels": state.levels,
        "achievements": state.achievements,
        "quests": state.quests,
        "golden": state.golden,
        "golden_until": state.golden_until,
        "daily_last_day": state.daily_last_day,
        "daily_streak": state.daily_streak,
        "quest_day": state.quest_day,
        "daily_picks": state.daily_picks,
        "daily_base": state.daily_base,
        "daily_done": state.daily_done,
        "weekly_key": state.weekly_key,
        "weekly_base": state.weekly_base,
        "weekly_done": state.weekly_done,
        "onboard": state.onboard,
        "gems": state.gems,
        "owned_cosmetics": state.owned_cosmetics,
        "look": state.look,
        "settings": state.settings,
    }


def write_bytes_safe(path: Path, payload: bytes) -> None:
    """Zapis przez plik tymczasowy: przerwanie w połowie nie zostawia pustego pliku.

    Autozapis chodzi co 3 sekundy, więc ucięty JSON po zaniku prądu nie może
    skasować całego postępu gracza — stara wersja pliku zostaje do podmiany.
    """
    temporary = path.with_name(path.name + ".tmp")
    try:
        temporary.write_bytes(payload)
        os.replace(temporary, path)
    except OSError:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def write_progress(state: GameState) -> None:
    """Zapisuje postęp obok ustawień - ratunek dla gry bez konta i awarii serwera."""
    global LAST_PROGRESS_BYTES
    payload = json.dumps(state_to_dict(state), ensure_ascii=False, indent=2).encode("utf-8")
    if payload == LAST_PROGRESS_BYTES:
        return
    try:
        write_bytes_safe(PROGRESS_FILE, payload)
        LAST_PROGRESS_BYTES = payload
    except OSError:
        pass  # brak zapisu nie powinien przewracac gry


def read_progress() -> dict | None:
    """Postęp z pliku lokalnego; obsługuje też plik z eksportu (klucz "progress").

    Gdy plik jest uszkodzony, ratunkiem jest kompletny plik tymczasowy z
    przerwanego zapisu — lepiej wczytać starszy stan niż wyzerować grę.
    """
    global LAST_PROGRESS_BYTES
    temporary = PROGRESS_FILE.with_name(PROGRESS_FILE.name + ".tmp")
    for candidate in (PROGRESS_FILE, temporary):
        try:
            raw = candidate.read_bytes()
        except OSError:
            continue
        try:
            data = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            continue
        if not isinstance(data, dict):
            continue
        LAST_PROGRESS_BYTES = raw
        inner = data.get("progress")
        return inner if isinstance(inner, dict) else data
    return None


def save_state(state: GameState) -> None:
    """Na dysk idą tylko ustawienia i login - postęp gry trzyma wyłącznie konto."""
    global LAST_SAVED_BYTES
    state.last_seen = time.time()
    data: dict[str, object] = {
        "version": GAME_VERSION,
        "settings": dict(state.settings),
    }
    if UPDATE_NOTES:
        data["notes"] = UPDATE_NOTES
    if state.account:
        # token urządzenia zostaje na tym PC - do chmury leci sam postęp
        data["account"] = dict(state.account)
    payload = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
    if payload != LAST_SAVED_BYTES:
        rotate_save_backup()
        try:
            write_bytes_safe(SAVE_FILE, payload)
            LAST_SAVED_BYTES = payload
        except OSError:
            pass  # brak zapisu nie powinien przewracac gry
    # Postęp idzie na dysk przy każdym zapisie - inaczej plik ratunkowy zamarzał
    # na stanie z pierwszej sekundy sesji, bo ustawienia zwykle się nie zmieniają.
    write_progress(state)


_SAVE_WORKER: threading.Thread | None = None


def save_state_async(state: GameState) -> None:
    """Autozapis poza wątkiem UI — dysk nie może zatrzymywać klatki.

    JSON i zapis pliku potrafią trwać kilkadziesiąt milisekund (antywirus,
    wolny dysk, rotacja kopii). Stan jest serializowany od razu na głównym
    wątku, a pliki dostaje wątek w tle; gdy poprzedni zapis jeszcze trwa,
    ten jest pomijany (kolejny przyjdzie za kilka sekund).
    """
    global _SAVE_WORKER
    if _SAVE_WORKER is not None and _SAVE_WORKER.is_alive():
        return
    state.last_seen = time.time()
    data: dict[str, object] = {
        "version": GAME_VERSION,
        "settings": dict(state.settings),
    }
    if UPDATE_NOTES:
        data["notes"] = UPDATE_NOTES
    if state.account:
        data["account"] = dict(state.account)
    save_payload = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
    progress_payload = json.dumps(
        state_to_dict(state), ensure_ascii=False, indent=2
    ).encode("utf-8")

    def worker() -> None:
        global LAST_SAVED_BYTES, LAST_PROGRESS_BYTES
        if save_payload != LAST_SAVED_BYTES:
            try:
                rotate_save_backup()
            except OSError:
                pass
            try:
                write_bytes_safe(SAVE_FILE, save_payload)
                LAST_SAVED_BYTES = save_payload
            except OSError:
                pass  # brak zapisu nie powinien przewracac gry
        if progress_payload != LAST_PROGRESS_BYTES:
            try:
                write_bytes_safe(PROGRESS_FILE, progress_payload)
                LAST_PROGRESS_BYTES = progress_payload
            except OSError:
                pass

    thread = threading.Thread(target=worker, daemon=True, name="aurumfall-autosave")
    _SAVE_WORKER = thread
    thread.start()


# ---------------------------------------------------------------- konta ---

SYNC_TIMEOUT = 8.0
SYNC_PUSH_EVERY = 30.0

ACCOUNT_ERRORS: dict[str, tuple[str, str]] = {
    "bad_name": (
        "Nazwa: 3-20 znaków, bez spacji (litery, cyfry, . _ -).",
        "Name: 3-20 characters, no spaces (letters, digits, . _ -).",
    ),
    "bad_password": ("Hasło musi mieć co najmniej 6 znaków.", "The password needs at least 6 characters."),
    "name_taken": ("Ta nazwa jest już zajęta. Wybierz inną.", "That name is already taken. Pick another one."),
    "bad_login": ("Zła nazwa konta albo hasło.", "Wrong account name or password."),
    "locked": ("Za dużo prób logowania. Odczekaj 5 minut.", "Too many login attempts. Wait 5 minutes."),
    "bad_token": ("Sesja wygasła — zaloguj się ponownie.", "Your session expired — log in again."),
    "bad_code": (
        "Kod odzyskiwania jest nieprawidłowy albo już nieaktualny.",
        "The recovery code is wrong or no longer valid.",
    ),
    "too_many": (
        "Za dużo prób — odczekaj 5 minut i spróbuj ponownie.",
        "Too many attempts — wait 5 minutes and try again.",
    ),
    "code_invalid": (
        "Ten kod twórcy jest nieprawidłowy albo został wyłączony.",
        "That creator code is invalid or has been disabled.",
    ),
    "code_used": (
        "Ten kod twórcy został już użyty na tym koncie.",
        "This creator code was already used on this account.",
    ),
    "code_already": (
        "To konto użyło już kodu twórcy — drugi kod nie da bonusu.",
        "This account already used a creator code — a second code gives no bonus.",
    ),
    "no_recovery": (
        "To konto nie ma kodu odzyskiwania. Zaloguj się i wygeneruj go w Ustawieniach.",
        "This account has no recovery code. Log in and create one in Settings.",
    ),
    "too_large": ("Zapis jest za duży dla serwera.", "The save is too large for the server."),
    "server_error": (
        "Serwer kont ma chwilowy problem. Spróbuj później.",
        "The account server has a temporary problem. Try again later.",
    ),
    "admin_key": ("Zły klucz administratora.", "Wrong admin key."),
    "admin_off": (
        "Serwer nie ma ustawionego klucza administratora.",
        "The server has no admin key configured.",
    ),
    "no_user": ("Nie ma takiego konta.", "There is no such account."),
    "implausible": (
        "Serwer uznał zapis za nieprawdopodobny i go nie przyjął. Postęp zostaje na tym komputerze.",
        "The server found the save implausible and did not accept it. Progress stays on this computer.",
    ),
    "snapshot_missing": (
        "Ta migawka już nie istnieje — odśwież listę.",
        "That snapshot no longer exists — refresh the list.",
    ),
}


def account_error_text(code: str) -> str:
    """Komunikat błędu konta w aktualnym języku (pusty, gdy kod nieznany)."""
    pair = ACCOUNT_ERRORS.get(code)
    return "" if pair is None else tr(*pair)


# ------------------------------------------------------------- odznaki ---

# id: (nazwa, znak, tło, kolor tekstu, ramka)
BADGES: dict[str, tuple[str, str, str, str, str]] = {
    "owner": ("Owner", "★", "#3a2c0d", "#ffe6a6", "#f0b429"),
    "og": ("OG", "◆", "#2b1c40", "#e6d4ff", "#a473ff"),
    "partner": ("Partner", "✦", "#0e2c26", "#c9ffe9", "#3ecf8e"),
    "beta": ("Beta Tester", "β", "#0f2b3c", "#c8f0ff", "#37b6e6"),
}
BADGE_ORDER = ("owner", "og", "partner", "beta")


# ------------------------------------------------------ kosmetyki profilu ---


@dataclass(frozen=True)
class Cosmetic:
    """Przedmiot kosmetyczny: portret, nakładka, trzymany przedmiot albo tło awatara."""

    id: str
    kind: str  # avatar | overlay | bg
    price: int  # w gemach; 0 = domyślny, zawsze dostępny
    name: str
    en: str


COSMETICS: tuple[Cosmetic, ...] = (
    # portrety
    Cosmetic("explorer", "avatar", 0, "Odkrywca", "Explorer"),
    Cosmetic("comet", "avatar", 60, "Kometa", "Comet"),
    Cosmetic("fox", "avatar", 85, "Kosmiczny lis", "Cosmic fox"),
    Cosmetic("owl", "avatar", 100, "Astralna sowa", "Astral owl"),
    Cosmetic("bot", "avatar", 120, "Robocik", "Little bot"),
    Cosmetic("slime", "avatar", 140, "Galaretka", "Jelly blob"),
    Cosmetic("panda", "avatar", 150, "Panda", "Panda"),
    Cosmetic("queen", "avatar", 165, "Gwiezdna królowa", "Star queen"),
    Cosmetic("alien", "avatar", 175, "Obcy", "Alien"),
    Cosmetic("knight", "avatar", 190, "Rycerz", "Knight"),
    Cosmetic("wizard", "avatar", 210, "Mag", "Wizard"),
    Cosmetic("dragon", "avatar", 240, "Smok", "Dragon"),
    Cosmetic("bee", "avatar", 110, "Pszczółka", "Little bee"),
    Cosmetic("phantom", "avatar", 175, "Duch", "Phantom"),
    Cosmetic("ninja", "avatar", 185, "Ninja", "Ninja"),
    Cosmetic("yeti", "avatar", 195, "Yeti", "Yeti"),
    Cosmetic("pirate", "avatar", 200, "Pirat", "Pirate"),
    Cosmetic("vampire", "avatar", 205, "Wampir", "Vampire"),
    Cosmetic("pharaoh", "avatar", 215, "Faraon", "Pharaoh"),
    Cosmetic("unicorn", "avatar", 230, "Jednorożec", "Unicorn"),
    Cosmetic("hacker", "avatar", 220, "Haker", "Hacker"),
    Cosmetic("glitch", "avatar", 235, "Glitch", "Glitch"),
    # nakładki na portret
    Cosmetic("flower", "overlay", 40, "Kwiatek", "Little flower"),
    Cosmetic("cat", "overlay", 45, "Kocie uszy", "Cat ears"),
    Cosmetic("party", "overlay", 50, "Czapeczka", "Party hat"),
    Cosmetic("horns", "overlay", 55, "Rogi", "Horns"),
    Cosmetic("phones", "overlay", 65, "Słuchawki", "Headphones"),
    Cosmetic("halo", "overlay", 70, "Aureola", "Halo"),
    Cosmetic("antenna", "overlay", 75, "Antenki", "Antennae"),
    Cosmetic("laurel", "overlay", 90, "Wieniec laurowy", "Laurel wreath"),
    Cosmetic("crown", "overlay", 95, "Złota korona", "Golden crown"),
    Cosmetic("visor", "overlay", 110, "Cyber wizjer", "Cyber visor"),
    Cosmetic("hat", "overlay", 120, "Kapelusz maga", "Wizard hat"),
    Cosmetic("tiara", "overlay", 130, "Tiara z gwiazd", "Star tiara"),
    Cosmetic("glasses", "overlay", 45, "Okulary", "Glasses"),
    Cosmetic("mustache", "overlay", 48, "Wąsy", "Mustache"),
    Cosmetic("beanie", "overlay", 55, "Czapka zimowa", "Beanie"),
    Cosmetic("chef", "overlay", 58, "Czapka kucharska", "Chef hat"),
    Cosmetic("bunny", "overlay", 60, "Uszy króliczka", "Bunny ears"),
    Cosmetic("santa", "overlay", 70, "Czapka Mikołaja", "Santa hat"),
    Cosmetic("tophat", "overlay", 75, "Cylinder", "Top hat"),
    Cosmetic("antlers", "overlay", 85, "Poroże jelenia", "Antlers"),
    Cosmetic("flamecrown", "overlay", 140, "Płomienna korona", "Flame crown"),
    Cosmetic("thorncrown", "overlay", 150, "Korona cierniowa", "Thorn crown"),
    Cosmetic("headset", "overlay", 130, "Zestaw hakera", "Hacker headset"),
    Cosmetic("vr", "overlay", 150, "Gogle VR", "VR goggles"),
    # przedmioty trzymane w dłoni
    Cosmetic("bouquet", "held", 55, "Bukiet", "Bouquet"),
    Cosmetic("balloon", "held", 60, "Balonik", "Balloon"),
    Cosmetic("coin", "held", 70, "Złota moneta", "Golden coin"),
    Cosmetic("lantern", "held", 85, "Latarenka", "Lantern"),
    Cosmetic("wand", "held", 95, "Różdżka", "Magic wand"),
    Cosmetic("rocket", "held", 105, "Rakieta", "Rocket"),
    Cosmetic("crystal", "held", 115, "Kryształ", "Crystal"),
    Cosmetic("sword", "held", 130, "Mieczyk", "Little sword"),
    Cosmetic("key", "held", 50, "Klucz", "Key"),
    Cosmetic("cocoa", "held", 55, "Kubek kakao", "Cocoa mug"),
    Cosmetic("lollipop", "held", 60, "Lizak", "Lollipop"),
    Cosmetic("pizza", "held", 65, "Kawałek pizzy", "Pizza slice"),
    Cosmetic("flag", "held", 75, "Flaga", "Flag"),
    Cosmetic("umbrella", "held", 90, "Parasol", "Umbrella"),
    Cosmetic("orb", "held", 100, "Kula kryształowa", "Crystal ball"),
    Cosmetic("hammer", "held", 110, "Młot", "Hammer"),
    Cosmetic("fishbowl", "held", 120, "Rybka w kuli", "Fishbowl"),
    Cosmetic("saber", "held", 160, "Miecz świetlny", "Lightsaber"),
    Cosmetic("terminal", "held", 140, "Terminal", "Terminal"),
    Cosmetic("usb", "held", 105, "Pendrive", "USB stick"),
    # aury wokół portretu
    Cosmetic("sparks", "aura", 120, "Iskry", "Sparks"),
    Cosmetic("hearts", "aura", 130, "Serduszka", "Hearts"),
    Cosmetic("sunbeam", "aura", 140, "Złoty blask", "Golden glow"),
    Cosmetic("butterflies", "aura", 150, "Motyle", "Butterflies"),
    Cosmetic("frost", "aura", 160, "Lodowe kryształki", "Frost"),
    Cosmetic("blaze", "aura", 175, "Płomień", "Blaze"),
    Cosmetic("shadow", "aura", 190, "Mroczna mgła", "Dark mist"),
    Cosmetic("thunder", "aura", 220, "Błyskawice", "Thunder"),
    Cosmetic("code", "aura", 215, "Deszcz kodu", "Code rain"),
    Cosmetic("scan", "aura", 205, "Skaner", "Scanner"),
    # maskotki na ramieniu
    Cosmetic("star", "pet", 140, "Gwiazdka", "Star buddy"),
    Cosmetic("kitty", "pet", 160, "Koteczek", "Kitty"),
    Cosmetic("parrot", "pet", 175, "Papuga", "Parrot"),
    Cosmetic("spirit", "pet", 190, "Duszek", "Little spirit"),
    Cosmetic("microbot", "pet", 205, "Mini-robot", "Mini bot"),
    Cosmetic("drakeling", "pet", 240, "Smoczek", "Baby dragon"),
    Cosmetic("drone", "pet", 235, "Dron", "Drone"),
    Cosmetic("byte", "pet", 220, "Bajcik", "Byte buddy"),
    # animowane tła awatara
    Cosmetic("stars", "bg", 60, "Gwiezdny pył", "Stardust"),
    Cosmetic("aurora", "bg", 90, "Zorza", "Aurora"),
    Cosmetic("candy", "bg", 95, "Cukierkowy wir", "Candy swirl"),
    Cosmetic("fire", "bg", 100, "Żar", "Embers"),
    Cosmetic("ice", "bg", 110, "Lodowa poświata", "Frost glow"),
    Cosmetic("nebula", "bg", 120, "Mgławica", "Nebula"),
    Cosmetic("ocean", "bg", 130, "Ocean", "Ocean"),
    Cosmetic("gold", "bg", 150, "Złoty wir", "Golden swirl"),
    Cosmetic("storm", "bg", 165, "Burza", "Storm"),
    Cosmetic("blizzard", "bg", 95, "Śnieżyca", "Blizzard"),
    Cosmetic("rainbow", "bg", 105, "Tęcza", "Rainbow"),
    Cosmetic("meteor", "bg", 120, "Deszcz meteorytów", "Meteor shower"),
    Cosmetic("amber", "bg", 135, "Bursztyn", "Amber"),
    Cosmetic("lava", "bg", 150, "Lawa", "Lava"),
    Cosmetic("blackhole", "bg", 190, "Czarna dziura", "Black hole"),
    Cosmetic("matrix", "bg", 200, "Matriks", "Matrix"),
    Cosmetic("cyber", "bg", 210, "Cybergrid", "Cyber grid"),
)
COSMETIC_BY_ID: dict[str, Cosmetic] = {item.id: item for item in COSMETICS}
COSMETIC_KINDS: tuple[tuple[str, str, str], ...] = (
    ("avatar", "Portrety", "Portraits"),
    ("overlay", "Nakładki", "Overlays"),
    ("held", "Trzymane", "Held items"),
    ("aura", "Aury", "Auras"),
    ("pet", "Maskotki", "Pets"),
    ("bg", "Tła awatara", "Avatar backgrounds"),
)


def cosmetic_kind_ids(kind: str) -> list[Cosmetic]:
    return [item for item in COSMETICS if item.kind == kind]


class AccountError(Exception):
    """Błąd konta z komunikatem gotowym do pokazania graczowi."""

    def __init__(self, message: str, code: str = "") -> None:
        super().__init__(message)
        self.code = code


def account_request(
    path: str,
    payload: dict | None = None,
    token: str = "",
    timeout: float = SYNC_TIMEOUT,
) -> dict:
    """Jedno zapytanie do serwera kont; błędy lądują jako AccountError po polsku."""
    url = f"{SYNC_URL.rstrip('/')}{path}"
    body = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(url, data=body, method="GET" if body is None else "POST")
    request.add_header("User-Agent", f"Aurumfall/{GAME_VERSION}")
    if body is not None:
        request.add_header("Content-Type", "application/json; charset=utf-8")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read(262_144)
    except urllib.error.HTTPError as exc:
        code = ""
        try:
            data = json.loads(exc.read(4096).decode("utf-8"))
            if isinstance(data, dict):
                code = str(data.get("error") or "")
        except (ValueError, OSError):
            code = ""
        raise AccountError(
            account_error_text(code)
            or tr(
                f"Serwer odpowiedział błędem {exc.code}.",
                f"The server returned error {exc.code}.",
            ),
            code,
        ) from exc
    except (urllib.error.URLError, OSError) as exc:
        raise AccountError(
            tr(
                "Brak połączenia z serwerem kont (sprawdź internet).",
                "No connection to the account server (check your internet).",
            )
        ) from exc
    try:
        result = json.loads(raw.decode("utf-8"))
    except ValueError as exc:
        raise AccountError(
            tr("Serwer zwrócił nieczytelną odpowiedź.", "The server returned an unreadable response.")
        ) from exc
    if not isinstance(result, dict):
        raise AccountError(
            tr("Serwer zwrócił nieoczekiwaną odpowiedź.", "The server returned an unexpected response.")
        )
    error = str(result.get("error") or "")
    if error:
        raise AccountError(
            account_error_text(error) or tr("Serwer odrzucił żądanie.", "The server rejected the request."),
            error,
        )
    return result


def post_report(payload: dict, timeout: float = 6.0) -> None:
    """Wysyła raport błędu na serwer; brak internetu nie może psuć gry."""
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(REPORT_URL, data=body, method="POST")
    request.add_header("Content-Type", "application/json; charset=utf-8")
    request.add_header("User-Agent", f"Aurumfall/{GAME_VERSION}")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            response.read(1024)
    except (urllib.error.URLError, OSError, ValueError):
        pass


def append_error_log(text: str) -> None:
    """Lokalny log błędów - wysyłany przy następnym starcie, gdy sieć zawiodła."""
    try:
        with open(ERROR_LOG, "a", encoding="utf-8") as handle:
            handle.write(text.rstrip() + "\n---\n")
    except OSError:
        pass


def read_error_log() -> str:
    try:
        return ERROR_LOG.read_text(encoding="utf-8")[-12000:]
    except OSError:
        return ""


def clear_error_log() -> None:
    try:
        ERROR_LOG.unlink(missing_ok=True)
    except OSError:
        pass


def account_register(name: str, password: str) -> dict:
    return account_request("/api/register", {"name": name, "password": password})


def account_login(name: str, password: str) -> dict:
    return account_request("/api/login", {"name": name, "password": password})


def account_recovery(token: str) -> dict:
    """Nowy kod odzyskiwania dla zalogowanego konta — stary przestaje działać."""
    return account_request("/api/recovery", {}, token)


def account_recover(name: str, code: str, password: str) -> dict:
    """Zmiana hasła kodem odzyskiwania, bez logowania."""
    return account_request(
        "/api/recover", {"name": name, "code": code, "password": password}
    )


def account_push(
    token: str, data: dict, saved_at: float, force: bool = False, timeout: float = SYNC_TIMEOUT
) -> dict:
    return account_request(
        "/api/save", {"data": data, "saved_at": saved_at, "force": force}, token, timeout
    )


def account_pull(token: str, timeout: float = SYNC_TIMEOUT) -> dict:
    return account_request("/api/save", None, token, timeout)


def account_leaderboard(sort: str = "coins", name: str = "", timeout: float = 6.0) -> dict:
    query = f"/api/leaderboard?sort={urllib.parse.quote(sort)}"
    if name:
        query += "&name=" + urllib.parse.quote(name)
    return account_request(query, None, "", timeout)


def account_profile(name: str, timeout: float = 6.0) -> dict:
    return account_request("/api/profile?name=" + urllib.parse.quote(name), None, "", timeout)


def account_logout(token: str) -> None:
    try:
        account_request("/api/logout", {}, token, timeout=4.0)
    except AccountError:
        pass


def account_daily(token: str, timeout: float = SYNC_TIMEOUT) -> dict:
    """Nagroda dzienna liczona po stronie serwera (data serwera, nie zegar gracza)."""
    return account_request("/api/daily", {}, token, timeout)


def account_snapshots(token: str, timeout: float = SYNC_TIMEOUT) -> dict:
    """Lista ostatnich migawek zapisu na koncie."""
    return account_request("/api/snapshots", None, token, timeout)


def account_restore(token: str, rev: int, timeout: float = SYNC_TIMEOUT) -> dict:
    """Przywraca zapis z migawki o numerze rev."""
    return account_request("/api/snapshots", {"rev": int(rev)}, token, timeout)


def account_redeem_code(code: str, token: str, timeout: float = SYNC_TIMEOUT) -> dict:
    """Sprawdza kod twórcy na serwerze; użycie kodu zapisuje się w panelu admina."""
    return account_request("/api/code", {"code": code, "version": GAME_VERSION}, token, timeout)


# ------------------------------------------------------- aktualizacje ---


def parse_version(text: str) -> tuple[int, ...]:
    """'2.10' -> (2, 10); śmieci w tekście nie wywracają porównania."""
    parts: list[int] = []
    for chunk in str(text).strip().lstrip("vV").split("."):
        digits = "".join(ch for ch in chunk if ch.isdigit())
        if not digits:
            break
        parts.append(int(digits))
    return tuple(parts) or (0,)


def is_newer(remote: str, local: str = GAME_VERSION) -> bool:
    """Czy wersja z version.json jest nowsza od tej, w której gramy."""
    left, right = parse_version(remote), parse_version(local)
    length = max(len(left), len(right))
    left += (0,) * (length - len(left))
    right += (0,) * (length - len(right))
    return left > right


def wanted_channel(settings: dict) -> str:
    """Kanał aktualizacji wybrany w ustawieniach: "beta" albo "stable"."""
    return "beta" if settings.get("beta") else "stable"


def update_feed_url(settings: dict) -> str:
    """Adres version.json; plik update_url.txt obok gry ma pierwszeństwo."""
    try:
        override = (APP_DIR / "update_url.txt").read_text(encoding="utf-8").strip()
    except OSError:
        override = ""
    if override:
        return override
    if wanted_channel(settings) == "beta":
        return UPDATE_FEED_BETA
    return str(settings.get("update_feed") or "").strip() or UPDATE_FEED


def fetch_update_info(feed: str, timeout: float = 8.0) -> dict:
    """Pobiera version.json z opisem najnowszego wydania."""
    request = urllib.request.Request(
        feed, headers={"User-Agent": f"Aurumfall/{GAME_VERSION}"}
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        raw = response.read(65536)
    data = json.loads(raw.decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("version.json to nie obiekt JSON")
    if not data.get("version") or not data.get("url"):
        raise ValueError("version.json bez pol 'version' i 'url'")
    return data


def pick_update_info(feeds: list[str]) -> tuple[dict, str, str]:
    """Pyta kolejne adresy version.json i zwraca (info, błąd, użyty adres).

    Bierze pierwszy adres, który podaje wersję nowszą od tej w grze; gdy żaden nie
    jest nowszy, zostaje najwyższa znaleziona. Dzięki temu stary adres zapisany
    w ustawieniach albo pliku update_url.txt nie ukryje nowszego wydania.
    """
    best: tuple[tuple[int, ...], dict, str] | None = None
    error = ""
    for url in dict.fromkeys(feeds):
        try:
            info = fetch_update_info(url)
        except Exception as exc:  # sieć, DNS, zły JSON, brak pliku w wydaniu
            error = f"{type(exc).__name__}: {exc}"
            continue
        remote = parse_version(str(info.get("version", "")))
        if best is None or remote > best[0]:
            best = (remote, info, url)
        if remote > parse_version(GAME_VERSION):
            break
    if best is None:
        return {}, error or "brak odpowiedzi", feeds[0] if feeds else ""
    return best[1], "", best[2]


def clear_path(path: Path) -> None:
    """Zdejmuje atrybut 'tylko do odczytu' i usuwa plik, gdy system na to pozwala."""
    try:
        if path.exists():
            os.chmod(path, 0o666)
            path.unlink()
    except OSError:
        pass


def move_with_retry(
    source: Path, target: Path, attempts: int = 20, delay: float = 0.4
) -> None:
    """Zmiana nazwy pliku bywa blokowana przez antywirusa - próbujemy cierpliwie."""
    last: OSError | None = None
    for _ in range(attempts):
        try:
            source.replace(target)
            return
        except OSError as exc:  # WinError 5/32: skaner trzyma świeży plik
            last = exc
            clear_path(target)
            time.sleep(delay)
    raise last or OSError("nie udało się przenieść pobranego pliku")


def download_update(
    info: dict, target: Path, progress: Callable[[float], None] | None = None
) -> Path:
    """Ściąga nowe .exe obok starego i sprawdza rozmiar oraz SHA-256.

    Zwraca plik gotowy do podmiany: docelowy .new.exe, a gdy system nie pozwoli
    zmienić nazwy (antywirus) - kompletny plik .part, który przeniesie skrypt.
    """
    partial = target.with_suffix(".part")
    clear_path(partial)  # resztka po przerwanej próbie mogła zostać tylko do odczytu
    request = urllib.request.Request(
        str(info["url"]), headers={"User-Agent": f"Aurumfall/{GAME_VERSION}"}
    )
    digest = hashlib.sha256()
    done = 0
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            expected = int(response.headers.get("Content-Length") or 0)
            with open(partial, "wb") as handle:
                while True:
                    chunk = response.read(262_144)
                    if not chunk:
                        break
                    handle.write(chunk)
                    digest.update(chunk)
                    done += len(chunk)
                    if progress is not None and expected:
                        progress(min(1.0, done / expected))
        wanted_hash = str(info.get("sha256") or "").lower()
        wanted_size = int(info.get("size") or 0)
        if wanted_hash and digest.hexdigest() != wanted_hash:
            raise ValueError("pobrany plik ma inny SHA-256")
        if wanted_size and partial.stat().st_size != wanted_size:
            raise ValueError("pobrany plik ma inny rozmiar")
    except BaseException:
        partial.unlink(missing_ok=True)
        raise
    try:
        move_with_retry(partial, target, attempts=10, delay=0.4)
    except OSError:
        return partial  # nazwa się nie zmieniła, ale plik jest kompletny i sprawdzony
    return target


def restore_backup(backup: Path, target: Path, copy_only: bool = False) -> None:
    """Przywraca stary .exe, gdy podmiana się nie udała.

    Najpierw próbujemy zmiany nazwy `Aurumfall.old.exe` z powrotem na
    `Aurumfall.exe`. Gdy antywirus trzyma ten plik (blokuje usunięcie i zmianę
    nazwy, ale zwykle pozwala czytać), ratujemy sytuację kopią - folder gry nigdy
    nie może zostać bez uruchamialnego pliku.

    `copy_only` jest dla przypadku, gdy `.old` to właśnie uruchomiony plik:
    zmiana nazwy działającego exe kończy proces (PyInstaller uznaje, że plik
    zniknął), więc wtedy tylko kopiujemy i zostawiamy `.old` do sprzątnięcia.
    """
    if target.exists():
        return
    if not copy_only:
        for _ in range(4):
            try:
                os.replace(backup, target)
                return
            except OSError:
                time.sleep(0.3)
    try:
        shutil.copy2(backup, target)
    except OSError:
        return
    if not copy_only:
        clear_path(backup)


def apply_update_inplace(new_exe: Path, target: Path) -> None:
    """Podmienia .exe bez żadnego skryptu .bat.

    Windows pozwala zmienić nazwę uruchomionego pliku, więc stary exe schodzi
    na `Aurumfall.old.exe`, a nowy zajmuje jego nazwę. Nie ma czekania na PID-y,
    żadnych okien konsoli ani plików w %TEMP% — zostaje tylko `.old`, który gra
    kasuje przy starcie. Gdy przeniesienie się nie uda (antywirus, uprawnienia),
    nazwa wraca na miejsce, żeby gracz nie został bez .exe.
    """
    backup = target.with_name("Aurumfall.old.exe")
    clear_path(backup)
    os.replace(target, backup)
    try:
        move_with_retry(new_exe, target, attempts=6, delay=0.3)
    except OSError:
        restore_backup(backup, target)
        raise


def wait_for_process(pid: int, timeout: float = 12.0) -> None:
    """Czeka, aż proces o danym PID zniknie.

    Nowa wersja startuje jeszcze przed domknięciem starej, żeby nie było okna
    po restarcie — musi więc odczekać, nim sięgnie do zapisu i serwera kont.
    """
    if pid <= 0:
        return
    if sys.platform != "win32":
        time.sleep(0.8)
        return
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(0x00100000, False, int(pid))  # SYNCHRONIZE
        if not handle:
            time.sleep(0.8)
            return
        try:
            kernel32.WaitForSingleObject(handle, int(timeout * 1000))
        finally:
            kernel32.CloseHandle(handle)
    except Exception:
        time.sleep(0.8)


def update_wait_pid() -> int:
    """PID z argumentu `--wait-pid`, na który ma poczekać świeżo uruchomiona gra."""
    args = list(sys.argv[1:])
    for index, arg in enumerate(args):
        if arg == "--wait-pid" and index + 1 < len(args):
            raw = args[index + 1]
        elif arg.startswith("--wait-pid="):
            raw = arg.split("=", 1)[1]
        else:
            continue
        try:
            return max(0, int(raw))
        except ValueError:
            return 0
    return 0


def clean_update_leftovers() -> None:
    """Kasuje pliki po aktualizacji: stary `.old`, resztki `.new` i stary `.bat`.

    Gdy zabraknie `Aurumfall.exe` (np. po nieudanym przywróceniu przy podmianie),
    nazwa wraca z kopii `.old` — także wtedy, gdy gracz uruchomił właśnie ją.
    """
    exe = APP_DIR / "Aurumfall.exe"
    backup = APP_DIR / "Aurumfall.old.exe"
    try:
        current = Path(sys.executable).resolve()
    except OSError:
        current = Path(sys.executable)
    if not exe.exists() and current.parent == APP_DIR:
        restore_backup(backup, exe, copy_only=backup.resolve() == current)
    now = time.time()
    for path, min_age in (
        (APP_DIR / "Aurumfall.old.exe", 0.0),
        (APP_DIR / "Aurumfall.old.part", 0.0),
        (APP_DIR / "Aurumfall.new.exe", 0.0),
        (APP_DIR / "Aurumfall.new.part", 0.0),
        (APP_DIR / "aktualizacja.bat", 0.0),
    ):
        try:
            if path.is_file() and now - path.stat().st_mtime >= min_age:
                clear_path(path)
        except OSError:
            pass


# -------------------------------------------------------------- moneta ---


def star_points(cx: float, cy: float, outer: float, inner: float, points: int = 5) -> list[float]:
    coords: list[float] = []
    for index in range(points * 2):
        angle = -math.pi / 2 + index * math.pi / points
        radius = outer if index % 2 == 0 else inner
        coords.extend((cx + math.cos(angle) * radius, cy + math.sin(angle) * radius))
    return coords


class CoinButton(tk.Canvas):
    """Klikalna moneta z animacjami: pulsowanie, fale, iskry i unoszące się liczby."""

    def __init__(
        self,
        parent: tk.Misc,
        size: int,
        on_click: Callable[[float, float], None],
        world: World,
        animations: bool = True,
    ) -> None:
        super().__init__(
            parent,
            width=size,
            height=size,
            bg=PANEL,
            highlightthickness=0,
            cursor="hand2",
            takefocus=1,
        )
        self._size = size
        self._on_click = on_click
        self._world = world
        self._animations = animations
        self._phase = 0.0
        self._pop = 0.0
        self._scale = 1.0
        self._anim = animator_for(self)
        self._key = f"coin:{id(self)}"
        self._ripples: list[dict] = []
        self._particles: list[dict] = []
        self._floats: list[dict] = []
        self._float_seq = 0
        self._plate: tuple[int, float, float] | None = None
        self._plate_item: int | None = None
        self._plate_art: tk.PhotoImage | None = None

        self.bind("<Button-1>", self._handle_click)
        self.bind("<Return>", lambda _event: self._on_click(*self.center()))
        self._draw()
        if animations:
            self._ensure_running()

    # --- konfiguracja ---

    def set_world(self, world: World) -> None:
        if world.id == self._world.id:
            return
        self._world = world
        self._draw()

    def set_animations(self, enabled: bool) -> None:
        self._animations = enabled
        if enabled:
            self._ensure_running()
            return
        if self._anim is not None:
            self._anim.stop(self._key)
        self._phase = 0.0
        self._pop = 0.0
        self._scale = 1.0
        for effect in self._ripples + self._particles:
            self.delete(effect["item"])
        self._ripples = []
        self._particles = []
        self._floats = []
        self.delete("float")
        self._draw()

    def center(self) -> tuple[float, float]:
        return self._size / 2, self._size / 2 + 4

    def resize(self, size: int) -> None:
        """Zmienia rozmiar monety razem z oknem."""
        if size == self._size:
            return
        for effect in self._ripples + self._particles:
            self.delete(effect["item"])
        self._ripples = []
        self._particles = []
        self._floats = []
        self.delete("float")
        self._size = size
        self.configure(width=size, height=size)
        self._draw()

    def set_plate_background(
        self, art: tk.PhotoImage | None, left: float, top: float
    ) -> None:
        """Tło płótna = dokładny wycinek płyty areny pod monetą.

        Płaski kolor gradientu zostawiał widoczny kwadrat: płyta ma jeszcze
        refleks i poświatę krawędzi, których wzór nie odtworzy. Obraz płyty
        przesunięty o pozycję monety daje piksel w piksel to samo tło.
        """
        key = (id(art), round(left), round(top))
        if key == self._plate:
            return
        self._plate = key
        if art is None:
            return
        self._plate_art = art
        if self._plate_item is None:
            self._plate_item = self.create_image(
                -round(left), -round(top), image=art, anchor="nw", tags="plate"
            )
            self.tag_lower(self._plate_item)
            return
        self.itemconfigure(self._plate_item, image=art)
        self.coords(self._plate_item, -round(left), -round(top))

    # --- wejście ---

    def _handle_click(self, event: tk.Event) -> None:
        self.focus_set()
        self._on_click(event.x, event.y)

    def _ensure_running(self) -> None:
        """Wpisuje monetę do wspólnego zegara (jeden wpis, nigdy dwie pętle)."""
        anim = self._anim
        if anim is None or not self.winfo_exists():
            return
        anim.track(self._key, self._step, every_ms=FRAME_MS, owner=self, tag="coin")

    # --- animacja ---

    def _step(self, dt: float) -> bool:
        """Jedna klatka monety. Skalowanie przez canvas.scale zamiast kasowania
        i rysowania ~50 elementów; dt w sekundach trzyma tempo przy spadkach FPS."""
        if not self.winfo_exists():
            return False
        # jednostki dawnej klatki 45 ms — stałe animacji zostały te same
        k = min(3.0, max(0.15, dt / 0.045))
        if self._animations:
            self._phase += 0.045 * k
            if self._pop > 0.0:
                self._pop = max(0.0, self._pop - 0.09 * k)
            scale = 1.0 + 0.015 * math.sin(self._phase * 2.4) - 0.075 * self._pop
            # próg 0,4 px: skala zmienia się rzadziej, a oko nie widzi różnicy;
            # każdy `scale` odrysowuje całą monetę (41 elementów)
            if abs(scale - self._scale) > 0.004:
                cx, cy = self.center()
                factor = scale / self._scale
                self.scale("coin", cx, cy, factor, factor)
                self._scale = scale
        self._update_ripples(k)
        self._update_particles(k)
        self._update_floats(k)
        return bool(self._animations or self._ripples or self._particles or self._floats)

    def pop(self) -> None:
        self._pop = 1.0
        self._ensure_running()

    def ripple(self) -> None:
        if not self._animations or len(self._ripples) >= 4:
            return
        cx, cy = self.center()
        start = self._size * 0.39
        limit = self._size * 0.485
        frames = 12
        item = self.create_oval(
            cx - start, cy - start, cx + start, cy + start,
            outline=self._world.shine, width=2,
        )
        self._ripples.append(
            {
                "x": cx,
                "y": cy,
                "r": start,
                "life": 1.0,
                "step": (limit - start) / frames,
                "fade": 1.0 / frames,
                "item": item,
            }
        )
        self._ensure_running()

    def burst(self, x: float, y: float, color: str, count: int = 9) -> None:
        if not self._animations:
            return
        # przy spamie kliknięć nie zasypujemy canvasa setkami cząsteczek
        count = min(count, max(0, 60 - len(self._particles)))
        if count <= 0:
            return
        for _ in range(count):
            angle = random.uniform(0.0, math.tau)
            speed = random.uniform(1.4, 3.8)
            dot = random.uniform(1.6, 3.4)
            self._particles.append(
                {
                    "x": x,
                    "y": y,
                    "vx": math.cos(angle) * speed,
                    "vy": math.sin(angle) * speed - 1.4,
                    "life": 1.0,
                    "size": dot,
                    "color": color,
                    "item": self.create_oval(
                        x - dot, y - dot, x + dot, y + dot, fill=color, outline=""
                    ),
                }
            )
        self._ensure_running()

    def _update_ripples(self, dt: float = 1.0) -> None:
        alive: list[dict] = []
        for ripple in self._ripples:
            ripple["r"] += ripple["step"] * dt
            ripple["life"] -= ripple["fade"] * dt
            if ripple["life"] <= 0:
                self.delete(ripple["item"])
                continue
            x, y, r = ripple["x"], ripple["y"], ripple["r"]
            self.coords(ripple["item"], x - r, y - r, x + r, y + r)
            self.itemconfigure(
                ripple["item"], outline=mix(self._world.shine, PANEL, 1.0 - ripple["life"])
            )
            alive.append(ripple)
        self._ripples = alive

    def _update_particles(self, dt: float = 1.0) -> None:
        alive: list[dict] = []
        for particle in self._particles:
            particle["x"] += particle["vx"] * dt
            particle["y"] += particle["vy"] * dt
            particle["vy"] += 0.16 * dt
            particle["life"] -= 0.045 * dt
            dot = particle["size"]
            x, y = particle["x"], particle["y"]
            inside = dot + 1 <= x <= self._size - dot - 1 and dot + 1 <= y <= self._size - dot - 1
            if particle["life"] <= 0 or not inside:
                self.delete(particle["item"])
                continue
            self.coords(particle["item"], x - dot, y - dot, x + dot, y + dot)
            self.itemconfigure(
                particle["item"], fill=mix(particle["color"], PANEL, 1.0 - particle["life"])
            )
            alive.append(particle)
        self._particles = alive

    # --- rysowanie ---

    def _draw(self) -> None:
        """Rysuje monetę warstwami: poświata, cień, wytłaczany gradient, rant,
        grawer, refleksy i gwiazda z embossem. Wszystko na jednym tagu "coin"."""
        self.delete("coin")
        cx, cy = self.center()
        # rysunek zawsze w skali 1.0: puls to jedna transformacja od tego stanu,
        # więc błąd zaokrągleń nie kumuluje się i moneta nie zmienia rozmiaru
        self._scale = 1.0
        r = self._size * 0.37
        world = self._world
        tag = "coin"

        # 1. miękka poświata wokół monety (cztery coraz ciaśniejsze pierścienie)
        for index, spread in enumerate((0.22, 0.15, 0.09, 0.04)):
            glow = r * (1.0 + spread)
            self.create_oval(
                cx - glow, cy - glow, cx + glow, cy + glow,
                outline=mix(PANEL, world.shine, 0.07 + index * 0.05),
                width=1, tags=tag,
            )

        # 2. cień pod monetą - trzy warstwy dają miękkie, realistyczne osadzenie
        for offset, spread, darkness in ((0.170, 0.05, 0.55), (0.105, 0.00, 0.75), (0.055, -0.04, 0.9)):
            shadow = r * (1.0 + spread)
            drop = r * offset
            self.create_oval(
                cx - shadow, cy - shadow + drop, cx + shadow, cy + shadow + drop,
                fill=mix(PANEL, "#000000", darkness), outline="", tags=tag,
            )

        # 3. korpus: koncentryczny gradient (wytłaczana kopuła, światło z góry-lewej)
        rings = 18
        for index in range(rings):
            step = index / (rings - 1)
            radius = r * (1.0 - 0.62 * step)
            ox = cx - r * 0.07 * step
            oy = cy - r * 0.11 * step
            if step < 0.55:
                color = mix(world.edge, world.coin, 0.35 + (step / 0.55) * 0.65)
            else:
                color = mix(world.coin, world.shine, ((step - 0.55) / 0.45) * 0.85)
            self.create_oval(ox - radius, oy - radius, ox + radius, oy + radius, fill=color, outline="", tags=tag)

        # 4. refleksy na korpusie (duży miękki + mały ostry)
        self.create_oval(
            cx - r * 0.64, cy - r * 0.72, cx - r * 0.04, cy - r * 0.28,
            fill=mix(world.shine, "#ffffff", 0.14), outline="", tags=tag,
        )
        self.create_oval(
            cx - r * 0.52, cy - r * 0.62, cx - r * 0.26, cy - r * 0.42,
            fill=mix(world.shine, "#ffffff", 0.55), outline="", tags=tag,
        )

        # 5. rant: ciemna obwódka, jasna krawędź i grawerowany pierścień
        self.create_oval(cx - r, cy - r, cx + r, cy + r, outline=world.edge, width=3, tags=tag)
        self.create_oval(
            cx - r * 0.945, cy - r * 0.945, cx + r * 0.945, cy + r * 0.945,
            outline=mix(world.edge, world.shine, 0.45), width=1, tags=tag,
        )
        ring = r * 0.72
        self.create_oval(
            cx - ring, cy - ring, cx + ring, cy + ring,
            outline=mix(world.coin, world.dark, 0.50), width=2, tags=tag,
        )
        inner = r * 0.655
        self.create_oval(
            cx - inner + 1, cy - inner + 1, cx + inner + 1, cy + inner + 1,
            outline=mix(world.shine, world.coin, 0.55), width=1, tags=tag,
        )

        # 6. łuki odbitego światła: jasny u góry-lewej, ciemny u dołu-prawej
        self.create_arc(
            cx - r * 0.88, cy - r * 0.88, cx + r * 0.88, cy + r * 0.88,
            start=104, extent=96, style=tk.ARC,
            outline=mix(world.shine, "#ffffff", 0.30), width=3, tags=tag,
        )
        self.create_arc(
            cx - r * 0.88, cy - r * 0.88, cx + r * 0.88, cy + r * 0.88,
            start=252, extent=66, style=tk.ARC,
            outline=mix(world.edge, world.dark, 0.35), width=2, tags=tag,
        )

        # 7. gwiazda z embossem: ciemna kopia przesunięta w dół, potem lico i błysk
        star = star_points(cx, cy, r * 0.47, r * 0.195)
        depth = max(1.2, r * 0.030)
        emboss = [value + (depth * 0.55 if index % 2 == 0 else depth) for index, value in enumerate(star)]
        self.create_polygon(emboss, fill=mix(world.star, world.dark, 0.55), outline="", tags=tag)
        self.create_polygon(
            star, fill=world.star, outline=mix(world.star, world.dark, 0.30), width=1, tags=tag
        )

        # 8. iskry wokół monety: czteroramienne gwiazdki zamiast płaskich kropek
        for angle, distance, dot in ((-0.95, 1.14, 5.0), (2.35, 1.18, 3.4), (4.02, 1.12, 6.0)):
            spark_x = cx + math.cos(angle) * r * distance
            spark_y = cy + math.sin(angle) * r * distance
            self.create_polygon(
                star_points(spark_x, spark_y, dot, dot * 0.28, 4),
                fill=mix(world.shine, "#ffffff", 0.35), outline="", tags=tag,
            )
            self.create_oval(
                spark_x - dot * 0.30, spark_y - dot * 0.30,
                spark_x + dot * 0.30, spark_y + dot * 0.30,
                fill="#ffffff", outline="", tags=tag,
            )

    # --- unoszące się liczby ---

    def float_text(self, text: str, x: float, y: float, color: str = GOLD_SOFT) -> None:
        """Unosząca się liczba: jedna lista ruchu zamiast 10 timerów na klik."""
        if len(self._floats) >= 12:
            return
        x += random.randint(-16, 16)
        y = min(max(y, 40), self._size - 40)
        self._float_seq += 1
        group = f"float-{self._float_seq}"
        self.create_text(
            x + 1, y + 2, text=text, fill="#05080f",
            font=ui_font(15, "bold"), tags=("float", group),
        )
        self.create_text(
            x, y, text=text, fill=color,
            font=ui_font(15, "bold"), tags=("float", group),
        )
        self._floats.append({"group": group, "life": 1.0})
        self._ensure_running()

    def _update_floats(self, dt: float = 1.0) -> None:
        alive: list[dict] = []
        for entry in self._floats:
            entry["life"] -= 0.10 * dt
            if entry["life"] <= 0:
                self.delete(entry["group"])
                continue
            self.move(entry["group"], 0, -3.0 * dt)
            alive.append(entry)
        self._floats = alive


# ------------------------------------------------------ przewijana lista ---


class GoldSlider(tk.Canvas):
    """Suwak głośności rysowany ręcznie: złoty tor, wypełnienie i gałka z poświatą."""

    def __init__(
        self,
        parent: tk.Misc,
        value: int,
        on_move: Callable[[int], None],
        on_commit: Callable[[int], None],
        bg: str = PANEL,
        width: int = 232,
    ) -> None:
        self._design_width = max(80, int(width))
        super().__init__(
            parent,
            width=self._design_width,
            height=self._height_px(),
            bg=bg,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
            takefocus=1,
        )
        self._value = max(0, min(100, int(value)))
        # margines na poświatę gałki (16 px przy 100%) rośnie razem ze skalą UI
        self._pad = max(6, round(16 * UI_SCALE))
        self._span = max(1, self._design_width - 2 * self._pad)
        self._on_move = on_move
        self._on_commit = on_commit
        self._dragging = False
        self._hover = False
        self._focus = False
        self.bind("<Button-1>", self._press)
        self.bind("<B1-Motion>", self._drag)
        self.bind("<ButtonRelease-1>", self._release)
        self.bind("<Enter>", self._enter)
        self.bind("<Leave>", self._leave)
        self.bind("<FocusIn>", lambda _e: self._flag("_focus", True))
        self.bind("<FocusOut>", lambda _e: self._flag("_focus", False))
        for keys, step in (
            ("<Left>", -1),
            ("<Down>", -1),
            ("<Right>", 1),
            ("<Up>", 1),
            ("<Prior>", 10),
            ("<Next>", -10),
        ):
            self.bind(keys, lambda _e, s=step: self._nudge(s))
        self.bind("<Home>", lambda _e: self._key_to(0))
        self.bind("<End>", lambda _e: self._key_to(100))
        self.bind("<Configure>", self._on_resize)
        self._draw()

    def _on_resize(self, event: tk.Event) -> None:
        """Karta ustawień rozciąga suwak — tor liczy się od nowej szerokości."""
        span = max(1, int(event.width) - 2 * self._pad)
        if span != self._span:
            self._span = span
            self._draw()

    def _height_px(self) -> int:
        return max(18, round(32 * UI_SCALE))

    def apply_ui_scale(self) -> None:
        """Nowa skala UI: tor i gałka rosną razem z tekstem wokół."""
        self._pad = max(6, round(16 * UI_SCALE))
        self.configure(height=self._height_px())
        width = self.winfo_width()
        if width > 1:
            self._span = max(1, width - 2 * self._pad)
        self._draw()

    def _flag(self, name: str, value: bool) -> None:
        if getattr(self, name) != value:
            setattr(self, name, value)
            self._draw()

    def _enter(self, _event: tk.Event) -> None:
        self.configure(cursor="hand2")
        self._flag("_hover", True)

    def _leave(self, _event: tk.Event) -> None:
        self._flag("_hover", False)

    def _knob_x(self) -> float:
        return self._pad + self._span * self._value / 100.0

    def _value_at(self, x: float) -> int:
        return int(round(max(0.0, min(1.0, (x - self._pad) / self._span)) * 100))

    def _draw(self) -> None:
        """Złoty tor z połyskiem i gałka z poświatą — wszystko w pikselach skali UI."""
        self.delete("all")
        s = UI_SCALE

        def px(value: float, low: int = 1) -> int:
            """Miara projektowa w pikselach skali UI (z dolnym ograniczeniem)."""
            return max(low, round(value * s))

        middle = px(17, 9)
        track = px(8, 3)
        knob = self._knob_x()
        start = self._pad
        end = self._pad + self._span
        lit = self._hover or self._dragging or self._focus
        # rowek ma cień pod spodem, żeby tor nie zlewał się z panelem
        self.create_line(start, middle + 1, end, middle + 1, fill="#080e1a", width=track, capstyle="round")
        self.create_line(start, middle, end, middle, fill=LINE, width=track, capstyle="round")
        if knob > start + 1:
            self.create_line(start, middle, knob, middle, fill=GOLD, width=track, capstyle="round")
            self.create_line(
                start, middle - px(2), knob, middle - px(2),
                fill=lighten(GOLD, 0.38), width=px(2), capstyle="round",
            )
        # dwie poświata pod gałką zapalają się po najechaniu i podczas przeciągania
        if lit:
            self.create_oval(
                knob - px(15), middle - px(15), knob + px(15), middle + px(15),
                outline=mix(PANEL, GOLD, 0.20), width=1,
            )
            self.create_oval(
                knob - px(13), middle - px(13), knob + px(13), middle + px(13),
                outline=mix(PANEL, GOLD, 0.38), width=1,
            )
        self.create_oval(
            knob - px(12), middle - px(12), knob + px(12), middle + px(12),
            outline=mix(CHIP_BG, GOLD, 0.30), width=1,
        )
        self.create_oval(
            knob - px(10), middle - px(8), knob + px(10), middle + px(12),
            fill="#05080f", outline="",
        )
        self.create_oval(
            knob - px(9), middle - px(10), knob + px(9), middle + px(8),
            fill=CHIP_BG, outline="",
        )
        self.create_oval(
            knob - px(8), middle - px(9), knob + px(8), middle + px(7),
            fill=GOLD_SOFT, outline=lighten(GOLD, 0.45) if self._focus else GOLD,
            width=px(2),
        )
        self.create_oval(
            knob - px(5), middle - px(7), knob + px(1), middle - px(2),
            fill=mix(GOLD_SOFT, "#ffffff", 0.85 if lit else 0.70), outline="",
        )

    def _nudge(self, step: int) -> str:
        return self._key_to(self._value + step)

    def _key_to(self, value: int) -> str:
        """Strzałki/Home/End: suwak działa też bez myszy."""
        value = max(0, min(100, int(value)))
        if value != self._value:
            self._value = value
            self._draw()
            self._on_move(value)
            self._on_commit(value)
        return "break"

    def set_value(self, value: int) -> None:
        value = max(0, min(100, int(value)))
        if value != self._value:
            self._value = value
            self._draw()

    def _apply(self, x: float, commit: bool) -> None:
        value = self._value_at(x)
        if value != self._value:
            self._value = value
            self._draw()
        self._on_move(value)
        if commit:
            self._on_commit(value)

    def _press(self, event: tk.Event) -> None:
        self._dragging = True
        self.focus_set()
        self._draw()
        self._apply(float(event.x), commit=False)

    def _drag(self, event: tk.Event) -> None:
        if self._dragging:
            self._apply(float(event.x), commit=False)

    def _release(self, event: tk.Event) -> None:
        if not self._dragging:
            return
        self._dragging = False
        self._apply(float(event.x), commit=True)
        # poświata gałki gaśnie po puszczeniu, o ile kursor nie został nad suwakiem
        self._draw()


_SCROLL_BOUND = False


def _wheel_frame(widget: tk.Misc | None) -> "ScrollFrame | None":
    """Najbliższa przewijana ramka nad widgetem — bez pytania okna o punkt."""
    while widget is not None:
        owner = getattr(widget, "_scroll_owner", None)
        if owner is not None:
            return owner
        widget = getattr(widget, "master", None)
    return None


def _dispatch_wheel(event: tk.Event) -> str | None:
    """Jedno kółko dla całej gry: przewija tylko ramkę pod kursorem."""
    frame = _wheel_frame(getattr(event, "widget", None))
    if frame is None:
        return None
    delta = int(getattr(event, "delta", 0) or 0)
    if not delta:
        return "break"
    # 120 = jeden klik kółka; touchpady dają mniejsze wartości, więc
    # ułamki zbieramy, zamiast gubić je przez int(delta / 120) == 0
    frame._wheel_acc += -delta / 120.0
    steps = int(frame._wheel_acc)
    if steps:
        frame._wheel_acc -= steps
        frame.canvas.yview_scroll(steps, "units")
    return "break"


class ScrollFrame(tk.Frame):
    def __init__(self, parent: tk.Misc, bg: str = PANEL) -> None:
        super().__init__(parent, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self.scrollbar = SlimScrollbar(self, command=self.canvas.yview, bg=bg)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y", padx=(6, 2), pady=(2, 2))

        self.inner = tk.Frame(self.canvas, bg=bg)
        self.inner.grid_columnconfigure(0, weight=1)
        self._window = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", self._sync_scrollregion)
        self.canvas.bind("<Configure>", self._sync_width)
        self._wheel_acc = 0.0
        self._scroll_job: str | None = None
        self._width_job: str | None = None
        # znacznik dla jednego globalnego handlera kółka: żadnych bind_all
        # na każdą ramkę (kosmetyki dokładały kolejny przy każdym otwarciu)
        self._scroll_owner = self
        self.canvas._scroll_owner = self
        self.inner._scroll_owner = self
        global _SCROLL_BOUND
        if not _SCROLL_BOUND:
            _SCROLL_BOUND = True
            self.bind_all("<MouseWheel>", _dispatch_wheel, add="+")

    def _sync_scrollregion(self, _event: tk.Event | None = None) -> None:
        # przy budowie zakładki Configure leci wielokrotnie — jeden bbox na cykl
        if self._scroll_job is None:
            self._scroll_job = self.after_idle(self._apply_scrollregion)

    def _apply_scrollregion(self) -> None:
        self._scroll_job = None
        try:
            self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        except tk.TclError:  # pragma: no cover - okno już zamknięte
            pass

    def _sync_width(self, event: tk.Event) -> None:
        if self._width_job is not None:
            return
        width = event.width
        self._width_job = self.after_idle(lambda: self._apply_width(width))

    def _apply_width(self, width: int) -> None:
        self._width_job = None
        try:
            self.canvas.itemconfigure(self._window, width=width)
        except tk.TclError:  # pragma: no cover
            pass

# ------------------------------------------------------- wiersz sklepu ---


def set_text(label: tk.Misc, text: str) -> None:
    """Tekst etykiety albo przycisku na Canvasie (ma własne `set_text`)."""
    setter = getattr(label, "set_text", None)
    if callable(setter):
        setter(text)
        return
    if label.cget("text") != text:
        label.configure(text=text)


def upgrade_badge(upgrade: Upgrade) -> tuple[str, str]:
    """Dobiera symbol i kolor ikonki do typu ulepszenia."""
    if upgrade.click and upgrade.cps:
        return "★", GOLD_SOFT
    if upgrade.click:
        return "▲", GOLD
    return "◆", INFO


def rounded_rect(
    canvas: tk.Canvas,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    radius: float,
    **kwargs: object,
) -> int:
    """Rysuje zaokrąglony prostokąt na canvasie i zwraca id elementu."""
    points = (
        x1 + radius, y1, x2 - radius, y1, x2, y1, x2, y1 + radius,
        x2, y2 - radius, x2, y2, x2 - radius, y2, x1 + radius, y2,
        x1, y2, x1, y2 - radius, x1, y1 + radius, x1, y1,
    )
    return canvas.create_polygon(points, smooth=True, **kwargs)


# ----------------------------------------------------------- aplikacja ---


class GoldenCoin(tk.Toplevel):
    """Ulotna złota moneta — osobne, przezroczyste okno z grafiką Pillow.

    Płótno Tk ma zawsze prostokątne, nieprzezroczyste tło, więc moneta na arenie
    stała na widocznej kwadratowej płytce. Tutaj okno używa koloru-klucza
    (na Windows ten kolor jest przezroczysty), a moneta z poświatą jest obrazkiem
    RGBA, więc tło areny prześwituje dookoła krążka.
    """

    SIZE = 62
    STEPS = 190          # tyle pierścieni składa się na metaliczne cieniowanie
    FRAMES = 18          # klatki obracającego się błysku
    KEY = "#010205"      # kolor-klucz przezroczystości

    def __init__(self, parent: tk.Misc, command: Callable[[], None]) -> None:
        super().__init__(parent)
        self._arena = parent
        self._command = command
        self._phase = 0.0
        self._frame = 0
        self._shown = False
        self._anim = animator_for(parent)
        self._key = f"golden:{id(self)}"
        self._sprites: list[tk.PhotoImage] = []
        self._item: int | None = None
        self._keep: tk.PhotoImage | None = None
        self.canvas: tk.Canvas | None = None
        try:
            self.overrideredirect(True)
            self.configure(bg=self.KEY)
            self.attributes("-transparentcolor", self.KEY)
            self.attributes("-topmost", True)
            # alfa psuje kolor-klucz (tło robi się czarne), więc okno startuje schowane
            self.withdraw()
            self.canvas = tk.Canvas(
                self, width=self.SIZE, height=self.SIZE, bg=self.KEY,
                highlightthickness=0, bd=0, cursor="hand2",
            )
            self.canvas.pack()
        except tk.TclError:  # pragma: no cover - system bez przezroczystości
            self.canvas = None
        if self.canvas is not None:
            self.canvas.bind("<Button-1>", lambda _event: self._command())
        self._build_sprites()

    # --- grafika ---

    def _build_sprites(self) -> None:
        """Rysuje klatki monety raz, w powiększeniu, i zmniejsza je LANCZOS-em."""
        mod = _pil_image()
        if mod is None or self.canvas is None:
            return
        try:
            from PIL import Image, ImageDraw, ImageFilter, ImageTk
        except Exception:  # pragma: no cover - brak Pillow
            return
        scale = 3
        for index in range(self.FRAMES):
            phase = index / self.FRAMES * math.tau
            big = self._coin_image(Image, ImageDraw, ImageFilter, scale, phase)
            small = big.resize((self.SIZE, self.SIZE), Image.LANCZOS)
            self._sprites.append(ImageTk.PhotoImage(small, master=self))

    @staticmethod
    def _ramp(value: float) -> tuple[int, int, int]:
        """Kolor metalu: 0 = brzeg krążka, 1 = środek."""
        stops = (
            (0.00, (84, 58, 8)),
            (0.08, (138, 96, 18)),
            (0.22, (210, 154, 46)),
            (0.38, (246, 196, 84)),
            (0.55, (255, 222, 128)),
            (0.72, (250, 208, 102)),
            (0.88, (214, 162, 52)),
            (1.00, (168, 120, 30)),
        )
        value = max(0.0, min(1.0, value))
        for index in range(len(stops) - 1):
            left, right = stops[index], stops[index + 1]
            if left[0] <= value <= right[0]:
                span = max(1e-6, right[0] - left[0])
                ratio = (value - left[0]) / span
                return (
                    int(left[1][0] + (right[1][0] - left[1][0]) * ratio),
                    int(left[1][1] + (right[1][1] - left[1][1]) * ratio),
                    int(left[1][2] + (right[1][2] - left[1][2]) * ratio),
                )
        return stops[-1][1]

    def _coin_image(self, Image, ImageDraw, ImageFilter, scale: int, phase: float):
        """Krążek bez poświaty: okno keyuje tylko dokładny kolor tła.

        Miękka poświata poza krążkiem dawała piksele o minimalnym kryciu, które
        po złożeniu z kolorem-kluczem nie trafiały w niego dokładnie — i widać
        było kwadrat. Tutaj wszystko poza krążkiem ma zerowe krycie, a krawędź
        wygładza maska koła.
        """
        size = self.SIZE * scale
        centre = size / 2.0
        radius = size * 0.325

        def disc(r: float, dx: float = 0.0, dy: float = 0.0):
            return [centre + dx - r, centre + dy - r, centre + dx + r, centre + dy + r]

        image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)

        # metal: pierścienie od brzegu do środka, światło z lewej-góry
        for step in range(self.STEPS, 0, -1):
            t = step / self.STEPS
            r = radius * t
            depth = 1.0 - t
            dx = -0.30 * radius * 0.26 * depth
            dy = -0.34 * radius * 0.26 * depth
            draw.ellipse(disc(r, dx, dy), fill=self._ramp(t) + (255,))

        # refleks: rozjaśniona górna-lewa część krążka
        sheen = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        ImageDraw.Draw(sheen).ellipse(
            [centre - radius * 0.84, centre - radius * 0.94,
             centre + radius * 0.26, centre - radius * 0.08],
            fill=(255, 246, 208, 64),
        )
        sheen = sheen.filter(ImageFilter.GaussianBlur(radius * 0.18))
        image.alpha_composite(sheen)

        # rant i wytłoczony okrąg
        draw.ellipse(disc(radius), outline=(64, 42, 4, 255), width=max(2, scale))
        draw.ellipse(disc(radius * 0.955), outline=(255, 232, 158, 140),
                     width=max(1, scale // 2))
        draw.ellipse(disc(radius * 0.70), outline=(122, 84, 14, 190),
                     width=max(1, scale // 2))
        draw.ellipse(disc(radius * 0.665), outline=(255, 226, 148, 100),
                     width=max(1, scale // 3))

        # gwiazda: wytłoczona w metalu (cień w prawo-dół, światło w lewo-górę)
        outer = radius * 0.46
        inner = radius * 0.20
        for offset, colour, shrink in (
            (radius * 0.030, (92, 62, 8, 225), 1.0),
            (-radius * 0.026, (255, 226, 152, 150), 1.0),
            (0.0, (168, 116, 22, 255), 0.98),
            (0.0, (206, 152, 44, 255), 0.82),
            (-radius * 0.014, (232, 186, 96, 210), 0.62),
        ):
            draw.polygon(
                star_points(centre + offset, centre + offset,
                            outer * shrink, inner * shrink),
                fill=colour,
            )

        # błysk: czteroramienna iskra krążąca po monecie
        gx = centre + math.cos(phase) * radius * 0.52
        gy = centre + math.sin(phase) * radius * 0.52
        glint = radius * 0.17 * (0.75 + 0.25 * math.sin(phase * 2.0))
        draw.polygon(star_points(gx, gy, glint, glint * 0.20, 4),
                     fill=(255, 250, 232, 235))
        draw.ellipse([gx - glint * 0.22, gy - glint * 0.22,
                      gx + glint * 0.22, gy + glint * 0.22],
                     fill=(255, 255, 250, 240))

        # drugi, słabszy błysk: moneta wygląda na wypukłą
        gx2 = centre - math.cos(phase + 1.1) * radius * 0.60
        gy2 = centre - math.sin(phase + 1.1) * radius * 0.60
        draw.polygon(star_points(gx2, gy2, radius * 0.075, radius * 0.014, 4),
                     fill=(255, 244, 214, 120))

        # krawędź: maska koła z miękkim brzegiem, poza nią zerowe krycie
        mask = Image.new("L", (size, size), 0)
        ImageDraw.Draw(mask).ellipse(disc(radius), fill=255)
        mask = mask.filter(ImageFilter.GaussianBlur(max(0.5, scale * 0.5)))
        flat = Image.new("RGBA", (size, size), (74, 50, 10, 255))
        flat.alpha_composite(image)
        flat.putalpha(mask)
        return flat

    # --- pozycja ---

    def place(self, **kwargs) -> None:  # type: ignore[override]
        """Pozycja areny -> pozycja na ekranie (okno jest samodzielne)."""
        try:
            x = int(kwargs.get("x", 0) or 0)
            y = int(kwargs.get("y", 0) or 0)
        except (TypeError, ValueError):
            x = y = 0
        try:
            screen_x = self._arena.winfo_rootx() + x
            screen_y = self._arena.winfo_rooty() + y
            self.geometry(f"{self.SIZE}x{self.SIZE}+{screen_x}+{screen_y}")
        except tk.TclError:
            return
        self._shown = True
        try:
            # kolory tła mogły zostać nadpisane przez temat areny — przywracamy
            # kolor-klucz tuż przed pokazaniem okna
            self.configure(bg=self.KEY)
            if self.canvas is not None:
                self.canvas.configure(bg=self.KEY)
            self.attributes("-transparentcolor", self.KEY)
            self.deiconify()
            self.lift()
        except tk.TclError:  # pragma: no cover
            pass

    def place_forget(self) -> None:  # type: ignore[override]
        self._shown = False
        try:
            self.withdraw()
        except tk.TclError:  # pragma: no cover
            pass

    # --- animacja ---

    def _paint(self) -> None:
        if self.canvas is None or not self._sprites:
            return
        photo = self._sprites[self._frame % len(self._sprites)]
        try:
            if self._item is None:
                self._item = self.canvas.create_image(0, 0, image=photo, anchor="nw")
            else:
                self.canvas.itemconfigure(self._item, image=photo)
        except tk.TclError:  # pragma: no cover
            return
        self._keep = photo

    def start(self) -> None:
        """Początek życia: świeży rysunek i jeden wpis w zegarze."""
        self.stop()
        if self.canvas is None or not self.winfo_exists():
            return
        self._phase = 0.0
        self._frame = 0
        self._paint()
        anim = self._anim
        if anim is None:
            return
        anim.track(self._key, self._step, every_ms=33, owner=self, tag="golden")

    def _step(self, dt: float) -> bool:
        if not self.winfo_exists():
            return False
        self._phase += 0.16 * min(3.0, max(0.2, dt / 0.033))
        self._frame = int(self._phase * 6.0) % max(1, len(self._sprites))
        self._paint()
        return True

    def stop(self) -> None:
        """Koniec życia: wpis w zegarze znika, po monecie nie zostaje nic."""
        if self._anim is not None:
            self._anim.stop(self._key)
        self._item = None
        self._keep = None
        try:
            if self.canvas is not None:
                self.canvas.delete("all")
        except tk.TclError:  # pragma: no cover - okno już zamknięte
            pass


class ToggleSwitch(tk.Canvas):
    """Przełącznik włącz/wyłącz: złoty tor, miękka poświata i płynna gałka."""

    def __init__(
        self,
        parent: tk.Misc,
        value: bool,
        command: Callable[[bool], None],
        bg: str = PANEL,
    ) -> None:
        super().__init__(
            parent,
            width=self._size_px(48, 28),
            height=self._size_px(24, 14),
            bg=bg,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self._value = bool(value)
        self._command = command
        self._pos = 1.0 if self._value else 0.0
        self._hover = False
        self._anim = animator_for(self)
        self._key = f"toggle:{id(self)}"
        self.bind("<Button-1>", self._toggle)
        self.bind("<Enter>", lambda _event: self._set_hover(True))
        self.bind("<Leave>", lambda _event: self._set_hover(False))
        self._draw()

    @staticmethod
    def _size_px(design: float, low: int) -> int:
        """Rozmiar projektowy w pikselach skali UI — przełącznik rośnie z tekstem."""
        return max(low, round(design * UI_SCALE))

    def apply_ui_scale(self) -> None:
        self.configure(
            width=self._size_px(48, 28), height=self._size_px(24, 14)
        )
        self._draw()

    def set(self, value: bool) -> None:
        value = bool(value)
        if value == self._value:
            return
        self._value = value
        self._ensure_motion()

    def _set_hover(self, on: bool) -> None:
        if on != self._hover:
            self._hover = on
            self._draw()

    def _toggle(self, _event: tk.Event) -> None:
        self._value = not self._value
        self._ensure_motion()
        self._command(self._value)

    def _ensure_motion(self) -> None:
        anim = self._anim
        if anim is not None and self.winfo_exists():
            anim.track(self._key, self._step, every_ms=FRAME_MS, owner=self, tag="toggle")

    def _step(self, dt: float) -> bool:
        if not self.winfo_exists():
            return False
        target = 1.0 if self._value else 0.0
        # 0.32 na klatkę 12 ms przeliczone na rzeczywisty czas
        self._pos += (target - self._pos) * (1.0 - (1.0 - 0.32) ** (dt / 0.012))
        if abs(target - self._pos) < 0.02:
            self._pos = target
        self._draw()
        return self._pos != target

    def _draw(self) -> None:
        """Tor (kapsułka) z poświatą i gałka z cieniem oraz refleksem.

        Wszystkie miary idą przez skalę UI, więc przy 80% przełącznik jest
        mniejszy, a przy 125% - większy tak samo jak tekst obok.
        """
        self.delete("all")
        s = UI_SCALE

        def px(value: float, low: int = 1) -> int:
            """Miara projektowa w pikselach skali UI (z dolnym ograniczeniem)."""
            return max(low, round(value * s))

        middle = px(12, 6)
        left = px(12)
        right = px(12 + 24)
        pos = max(0.0, min(1.0, self._pos))
        # te same kolory co chipy i karty: wyłączony = szklany tor, włączony = złoto
        track = mix(mix(CHIP_BG, LINE, 0.60), GOLD, pos)
        if self._hover:
            track = lighten(track, 0.08)
        if pos > 0.03:
            self.create_line(
                left, middle, right, middle,
                fill=mix(PANEL, GOLD, 0.26 * pos), width=px(26, 4), capstyle="round",
            )
        self.create_line(
            left, middle, right, middle, fill=track, width=px(20, 4), capstyle="round"
        )
        self.create_line(
            px(13), middle - px(5), px(35), middle - px(5),
            fill=mix(track, "#ffffff", 0.18), width=px(6, 2), capstyle="round",
        )
        knob = left + (right - left) * pos
        self.create_oval(
            knob - px(9), middle - px(7), knob + px(9), middle + px(11),
            fill=mix(PANEL, "#000000", 0.55), outline="",
        )
        self.create_oval(
            knob - px(9), middle - px(10), knob + px(9), middle + px(8),
            fill=mix(mix(MUTED, "#ffffff", 0.25), "#ffffff", pos * 0.75), outline="",
        )
        self.create_oval(
            knob - px(9), middle - px(10), knob + px(9), middle + px(8),
            outline=mix(LINE, GOLD, pos), width=1,
        )
        self.create_oval(
            knob - px(5), middle - px(7), knob + px(2), middle - px(2),
            fill=mix(mix(MUTED, "#ffffff", 0.55), "#ffffff", pos), outline="",
        )


# ------------------------------------------------------- celebracja swiata ---

CELEBRATION_KEY = "#010203"  # kolor-klucz nakładki (Windows: ten kolor jest przezroczysty)
CELEBRATION_PARTICLES = 104
CELEBRATION_RINGS = 3


class CelebrationStage:
    """Jedno przezroczyste okno i pula elementów — tworzone raz, potem tylko pokazywane.

    Utworzenie przezroczystego okna warstwowego na pełnym ekranie kosztuje od
    kilkudziesięciu do kilkuset milisekund (zmierzone: ~500 ms przy pełnym
    ekranie gry). Dlatego okno i wszystkie iskry powstają raz, a kolejne efekty
    tylko je pokazują. Po zakończeniu okno jest ukrywane, więc na ekranie nie
    zostaje ani jeden piksel efektu.
    """

    def __init__(self, root: tk.Misc) -> None:
        self.root = root
        self.overlay: tk.Toplevel | None = None
        self.canvas: tk.Canvas | None = None
        self.particles: list[dict[str, object]] = []
        self.rings: list[dict[str, object]] = []
        self.card_items: dict[str, int] = {}
        self.card_art: tk.PhotoImage | None = None
        self.size = (800, 600)
        self._build()

    # --- budowa (raz) ---

    def _build(self) -> None:
        try:
            overlay = tk.Toplevel(self.root)
            overlay.overrideredirect(True)
            overlay.attributes("-topmost", True)
            overlay.configure(bg=CELEBRATION_KEY)
            overlay.attributes("-transparentcolor", CELEBRATION_KEY)
            # okno zostaje zamapowane: pokazywanie/chowanie warstwowej
            # nakładki kosztuje ~57 ms, a zmiana alfa ~1 ms
            overlay.attributes("-alpha", 0.0)
            canvas = tk.Canvas(overlay, bg=CELEBRATION_KEY, highlightthickness=0, bd=0)
            canvas.pack(fill="both", expand=True)
        except tk.TclError:  # pragma: no cover - brak przezroczystości na tym systemie
            self.overlay = None
            self.canvas = None
            return
        self.overlay = overlay
        self.canvas = canvas
        for _ in range(CELEBRATION_PARTICLES):
            item = canvas.create_oval(
                0, 0, 0, 0, fill="#ffffff", outline="", state="hidden"
            )
            self.particles.append(
                {
                    "item": item,
                    "x": 0.0,
                    "y": 0.0,
                    "vx": 0.0,
                    "vy": 0.0,
                    "size": 3.0,
                    "age": 0.0,
                    "life": 1.0,
                    "color": "#ffffff",
                }
            )
        for _ in range(CELEBRATION_RINGS):
            item = canvas.create_oval(
                0, 0, 0, 0, outline="#ffffff", width=6, state="hidden"
            )
            self.rings.append({"item": item, "delay": 0.0, "age": 0.0, "life": 0.95})
        self.card_items = {
            "rect": canvas.create_rectangle(
                0, 0, 0, 0, fill=PANEL, outline=LINE, width=2,
                state="hidden", tags=("cele_card",),
            ),
            "bar": canvas.create_rectangle(
                0, 0, 0, 0, fill=GOLD, outline="",
                state="hidden", tags=("cele_card",),
            ),
            "image": canvas.create_image(0, 0, state="hidden", tags=("cele_card",)),
            "kicker": canvas.create_text(
                0, 0, text="", font=ui_font(9, "bold"), fill=GOLD,
                state="hidden", tags=("cele_card",),
            ),
            "name": canvas.create_text(
                0, 0, text="", font=ui_font(28, "bold"), fill=GOLD,
                state="hidden", tags=("cele_card",),
            ),
            "chip": rounded_rect(
                canvas, 0, 0, 0, 0, 8, fill=CHIP_BG, outline="",
                state="hidden", tags=("cele_card",),
            ),
            "chip_text": canvas.create_text(
                0, 0, text="", font=ui_font(11, "bold"), fill=GOLD,
                state="hidden", tags=("cele_card",),
            ),
        }
        canvas.tag_raise("cele_card")

    # --- pokazywanie / chowanie ---

    def prepare(self) -> bool:
        """Ustawia geometrię, ale okno zostaje ukryte.

        Wszystkie elementy efektu są przygotowywane, dopóki okno jest schowane:
        zmiana elementu na widocznej nakładce warstwowej wymusza kompozycję
        całego ekranu, więc 104 iskry kosztowałyby pół sekundy zamiast kilku ms.
        """
        overlay = self.overlay
        if overlay is None or self.canvas is None:
            return False
        try:
            # scena zajmuje caly ekran, nie tylko okno gry: okno moglo wlasnie
            # sie przebudowac i miec jeszcze stary, mniejszy rozmiar
            width = max(320, self.root.winfo_screenwidth())
            height = max(240, self.root.winfo_screenheight())
            self.size = (width, height)
            overlay.geometry(f"{width}x{height}+0+0")
            if self.canvas is not None:
                self.canvas.configure(width=width, height=height)
        except tk.TclError:  # pragma: no cover - okno zniknęło
            return False
        return True

    def reveal(self) -> None:
        """Pokazuje gotową nakładkę nad grą (bez mapowania okna)."""
        overlay = self.overlay
        if overlay is None:
            return
        try:
            # topmost tylko na czas efektu: stale „na wierzchu” nakładka nad
            # całym ekranem przeszkadzała przełączaniu aplikacji (ALT+TAB)
            overlay.attributes("-topmost", True)
            overlay.lift()
            overlay.attributes("-alpha", 1.0)
        except tk.TclError:  # pragma: no cover
            pass

    def hide(self) -> None:
        """Chowa okno i gasi wszystkie elementy — zero pikseli na ekranie."""
        if self.overlay is None:
            return
        try:
            # alfa 0: okno znika z ekranu w ~1 ms i nie łapie kliknięć
            self.overlay.attributes("-alpha", 0.0)
            # i przestaje być „na wierzchu”, żeby nie zasłaniać innych aplikacji
            self.overlay.attributes("-topmost", False)
        except tk.TclError:  # pragma: no cover
            pass
        canvas = self.canvas
        if canvas is None:
            return
        for entry in self.particles + self.rings:
            try:
                canvas.itemconfigure(entry["item"], state="hidden")
            except tk.TclError:  # pragma: no cover
                pass
        for item in self.card_items.values():
            try:
                canvas.itemconfigure(item, state="hidden")
            except tk.TclError:  # pragma: no cover
                pass

    def close(self) -> None:
        """Koniec aplikacji: okno efektu znika razem z grą."""
        overlay = self.overlay
        self.overlay = None
        self.canvas = None
        self.card_art = None
        if overlay is not None:
            try:
                overlay.destroy()
            except tk.TclError:  # pragma: no cover
                pass


class WorldCelebration:
    """Efekt kupna świata: iskry i fale nad grą oraz karta z nazwą świata."""

    DURATION = 1800.0

    def __init__(self, app: "ClickerApp", world: World) -> None:
        self.app = app
        self.world = world
        self.root = app.root
        self._started = time.perf_counter()
        self._closed = False
        self._card_offset = 0.0
        self._anim = animator_for(self.root)
        self._key = f"celebration:{id(self)}"

        stage = getattr(app, "_celebration_stage", None)
        if stage is None:
            # pula powstaje raz; bez przezroczystości efekt po prostu się pomija
            stage = CelebrationStage(self.root)
            app._celebration_stage = stage
        self.stage = stage
        self.canvas = stage.canvas
        self.overlay = stage.overlay
        self.particles = stage.particles
        self.rings = stage.rings

        if self.canvas is None or not stage.prepare():
            # bez przezroczystości nie ma efektu — ale nie może zostać blokada
            self._finish()
            return
        # najpierw cała klatka, potem pokazanie okna (patrz CelebrationStage.prepare)
        self._reset()
        self._layout_card()
        stage.reveal()
        if self._anim is not None:
            self._anim.track(self._key, self._step, every_ms=FRAME_MS, tag="celebration")

    # --- przygotowanie klatki ---

    def _reset(self) -> None:
        """Iskry startują ze środka ekranu; elementy są z puli, nic nie tworzymy."""
        canvas = self.canvas
        if canvas is None:
            return
        width, height = self.stage.size
        cx, cy = width / 2, height / 2
        palette = (self.world.shine, self.world.coin, self.world.star, self.world.edge)
        for particle in self.particles:
            angle = random.uniform(0.0, math.tau)
            speed = random.uniform(220.0, 820.0)
            particle["x"] = cx + math.cos(angle) * 26.0
            particle["y"] = cy + math.sin(angle) * 26.0
            particle["vx"] = math.cos(angle) * speed
            particle["vy"] = math.sin(angle) * speed * 0.72
            particle["size"] = random.uniform(2.0, 5.8)
            particle["age"] = 0.0
            particle["life"] = random.uniform(0.6, 1.35)
            particle["color"] = random.choice(palette)
            particle["stippled"] = False
            try:
                canvas.coords(particle["item"], 0, 0, 0, 0)
                canvas.itemconfigure(
                    particle["item"],
                    fill=str(particle["color"]),
                    stipple="",
                    state="normal",
                )
            except tk.TclError:  # pragma: no cover
                return
        for index, ring in enumerate(self.rings):
            ring["delay"] = index * 0.12
            ring["age"] = 0.0
            ring["width"] = 6.0
            ring["stippled"] = False
            try:
                canvas.coords(ring["item"], 0, 0, 0, 0)
                canvas.itemconfigure(
                    ring["item"], outline=self.world.shine, width=6, stipple="", state="normal"
                )
            except tk.TclError:  # pragma: no cover
                return

    def _layout_card(self) -> None:
        """Karta świata: te same elementy co poprzednio, tylko nowa treść."""
        canvas = self.canvas
        if canvas is None:
            return
        world = self.world
        width, height = self.stage.size
        cx = width / 2
        cy = height / 2 + 70
        half = 215.0
        art = load_image(f"art_{world.id}.png")
        self.stage.card_art = art
        image_h = float(art.height()) if art is not None else 120.0
        body_h = 3.0 + image_h + 16.0 + 22.0 + 34.0 + 22.0
        top = cy - body_h / 2
        bottom = top + body_h
        items = self.stage.card_items
        label = tr(f"dochód ×{fmt(world.multiplier)}", f"income ×{fmt(world.multiplier)}")
        chip_font = ui_font(11, "bold")
        chip_half = tkfont.Font(font=chip_font).measure(label) / 2 + 14
        chip_y = bottom - 21.0
        try:
            canvas.coords(items["rect"], cx - half, top, cx + half, bottom)
            canvas.itemconfigure(items["rect"], outline=world.edge, fill=PANEL, state="normal")
            canvas.coords(items["bar"], cx - half + 2, top + 2, cx + half - 2, top + 5)
            canvas.itemconfigure(items["bar"], fill=world.coin, state="normal")
            if art is not None:
                canvas.coords(items["image"], cx, top + 5 + image_h / 2)
                canvas.itemconfigure(items["image"], image=art, state="normal")
            else:
                canvas.itemconfigure(items["image"], state="hidden")
            canvas.coords(items["kicker"], cx, top + 5 + image_h + 16)
            canvas.itemconfigure(
                items["kicker"],
                text=tr("N O W Y   Ś W I A T", "N E W   O R L D"),
                fill=world.shine,
                state="normal",
            )
            canvas.coords(items["name"], cx, top + 5 + image_h + 40)
            canvas.itemconfigure(
                items["name"], text=loc(world.name, world.en), fill=world.shine, state="normal"
            )
            canvas.coords(
                items["chip"], cx - chip_half, chip_y - 13, cx + chip_half, chip_y + 13
            )
            canvas.itemconfigure(items["chip"], state="normal")
            canvas.coords(items["chip_text"], cx, chip_y)
            canvas.itemconfigure(items["chip_text"], text=label, font=chip_font, state="normal")
            canvas.tag_raise("cele_card")
        except tk.TclError:  # pragma: no cover
            return
        self._card_offset = 0.0

    # --- animacja ---

    def _step(self, dt: float) -> bool:
        """Jedna klatka efektu; zwraca False, gdy efekt ma się już skończyć."""
        if self._closed:
            return False
        try:
            alive = bool(self.root.winfo_exists())
        except tk.TclError:
            alive = False
        if not alive:
            self._finish()
            return False
        elapsed = (time.perf_counter() - self._started) * 1000.0
        self._animate_card(elapsed)
        self._animate_particles(min(0.05, dt))
        if elapsed >= self.DURATION:
            self._finish()
            return False
        return True

    def _animate_card(self, elapsed: float) -> None:
        canvas = self.canvas
        if canvas is None:
            return
        if elapsed < 340:
            ratio = elapsed / 340
            offset = 74.0 * (1.0 - (1.0 - ratio) ** 3)
        elif elapsed > self.DURATION - 300:
            ratio = min(1.0, (elapsed - (self.DURATION - 300)) / 300)
            offset = 78.0 * ratio ** 2
        else:
            offset = 0.0
        pulse = 0.5 + 0.5 * math.sin(elapsed / 105.0)
        try:
            delta = offset - self._card_offset
            if delta:
                canvas.move("cele_card", 0.0, delta)
                self._card_offset = offset
            canvas.itemconfigure(
                self.stage.card_items["rect"],
                outline=mix(self.world.edge, self.world.shine, pulse),
            )
        except tk.TclError:  # pragma: no cover - okno już zamknięte
            pass

    def _animate_particles(self, delta: float) -> None:
        """Iskry i fale; wygasła iskra jest natychmiast chowana."""
        canvas = self.canvas
        if canvas is None:
            return
        width, height = self.stage.size
        for particle in self.particles:
            item = particle["item"]
            age = float(particle["age"]) + delta
            particle["age"] = age
            life = float(particle["life"])
            if age >= life:
                canvas.itemconfigure(item, state="hidden")
                continue
            ratio = age / life
            drag = max(0.0, 1.0 - 1.9 * delta)
            vx = float(particle["vx"]) * drag
            vy = float(particle["vy"]) * drag + 150.0 * delta
            particle["vx"] = vx
            particle["vy"] = vy
            x = float(particle["x"]) + vx * delta
            y = float(particle["y"]) + vy * delta
            particle["x"] = x
            particle["y"] = y
            size = float(particle["size"]) * (1.0 - ratio ** 1.4)
            if size < 0.7:
                canvas.itemconfigure(item, state="hidden")
                continue
            canvas.coords(item, x - size, y - size, x + size, y + size)
            # kolor i stan ustawia _reset; tu zmieniamy tylko szachownicę przy
            # przejściu — każde itemconfigure na widocznej nakładce to koszt
            stippled = ratio > 0.8
            if stippled != particle.get("stippled"):
                particle["stippled"] = stippled
                canvas.itemconfigure(item, stipple="gray50" if stippled else "")

        cx, cy = width / 2, height / 2
        for ring in self.rings:
            age = float(ring["age"]) + delta
            ring["age"] = age
            local = age - float(ring["delay"])
            item = ring["item"]
            if local <= 0:
                canvas.itemconfigure(item, state="hidden")
                continue
            ratio = min(1.0, local / float(ring["life"]))
            if ratio >= 1.0:
                canvas.itemconfigure(item, state="hidden")
                continue
            radius = 40.0 + (ratio ** 0.75) * (min(width, height) * 0.44)
            canvas.coords(
                item, cx - radius, cy - radius * 0.82, cx + radius, cy + radius * 0.82
            )
            line_width = max(1.0, 8.0 * (1.0 - ratio))
            if abs(line_width - float(ring.get("width", 0.0))) >= 0.5:
                ring["width"] = line_width
                canvas.itemconfigure(item, width=line_width)
            stippled = ratio > 0.72
            if stippled != ring.get("stippled"):
                ring["stippled"] = stippled
                canvas.itemconfigure(item, stipple="gray50" if stippled else "")

    # --- sprzątanie ---

    def _finish(self) -> None:
        """Koniec życia efektu: zero widocznych elementów, zero zaplanowanych klatek.

        Nakładka jest osobnym oknem warstwowym, a nie elementem gry: po
        wyłączeniu alfa znika z ekranu, a pod nią nic nie trzeba odrysowywać
        (gra nigdy nie była zasłonięta, więc nie ma resztek do zamalowania).
        """
        if self._closed:
            return
        self._closed = True
        if self._anim is not None:
            self._anim.stop(self._key)
        self.stage.hide()
        if getattr(self.app, "_celebration", None) is self:
            self.app._celebration = None


class ClickerApp:
    @staticmethod
    def _tab_titles() -> tuple[tuple[str, str], ...]:
        """Nazwy zakładek w aktualnym języku - po zmianie języka budują się od nowa."""
        return (
            ("upgrades", tr("Ulepszenia", "Upgrades")),
            ("worlds", tr("Światy", "Worlds")),
            ("quests", tr("Questy", "Quests")),
            ("achievements", tr("Osiągnięcia", "Achievements")),
            ("players", tr("Gracze", "Players")),
            ("stats", tr("Statystyki", "Stats")),
            ("settings", tr("Ustawienia", "Settings")),
        )

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        # Interfejs liczymy w pikselach: skalowanie systemu (125%, 150%) nie może
        # rozjeżdżać układu — jedynym przelicznikiem jest własna skala UI.
        try:
            self.root.tk.call("tk", "scaling", 96 / 72)
        except tk.TclError:  # pragma: no cover - brak Tcl scaling nie psuje gry
            pass
        apply_font_family(root)
        self.state = load_state()
        if not SAVE_FILE.exists():
            # pierwszy start na małym ekranie: nie pokazuj zmiażdżonego układu
            self.state.settings["ui_scale"] = default_ui_scale(
                self.root.winfo_screenheight()
            )
        global UI_SCALE
        UI_SCALE = ui_scale(self.state.settings)
        set_timer_resolution(True)
        set_language(str(self.state.settings.get("lang") or "pl"))
        self.rows: dict[str, UpgradeRow] = {}
        self.achievement_rows: dict[str, AchievementCard] = {}
        self.world_rows: dict[str, WorldCard] = {}
        self.quest_rows: dict[str, QuestCard] = {}
        self.setting_switches: dict[str, ToggleSwitch] = {}
        self.buy_mode: int | None = 1
        self.tabs: dict[str, tk.Frame] = {}
        self.tab_buttons: dict[str, TabButton] = {}
        ui_rows.setup(fmt, loc, tr, family=FONT, mono=FONT_MONO, display=FONT_DISPLAY)
        ui_rows.set_scale(UI_SCALE)
        ui_gfx.bind(root)
        self.stat_cards: dict[str, StatCard] = {}
        self._last_tick = time.perf_counter()
        self._toast_job: str | None = None
        self._offline_report: tuple[float, float] | None = None
        self._modal: tk.Frame | None = None
        self._goal_text = ""
        self._goal_visible = False
        self._goal_tab = "upgrades"
        self._goal_at = 0.0
        self._celebration: WorldCelebration | None = None
        # osobna nakładka na cinematic (odkrycie / podróż) — nie koliduje
        # z efektem osiągnięć, który korzysta z puli `_celebration_stage`
        self._cinematic: ui_cinematic._Shot | None = None
        self._cinematic_stage: CelebrationStage | None = None
        self._cinematic_timer: str | None = None
        self._space_held = False
        self._palette_id: str | None = None
        self._panel_frames: list[int] = []
        self._banner_item: int | None = None
        self._banner_art: tk.PhotoImage | None = None
        self._background_art: tk.PhotoImage | None = None
        self._bg_world: str | None = None
        self._bg_old: int | None = None
        self._bg_phase = 0.0
        self._bg_drift = 0.0
        self._shown_coins = self.state.coins
        self._star_phase = 0.0
        self._refresh_job: str | None = None
        self._underline_target: tuple[float, float] = (0.0, 0.0)
        self.update_card: ui_rows.SettingsCard | None = None
        self.update_entry: tk.Entry | None = None
        self._update_result: tuple[dict, str, bool] | None = None
        self._update_busy = False
        self._update_progress = 0.0
        self._update_ready: tuple[Path, dict] | None = None
        self._update_failed = ""
        self._offered_version = ""
        self._sync_busy = False
        self._sync_result: tuple[str, object] | None = None
        self._sync_note = ""
        self._cloud_restore_result: tuple[str, object] | None = None
        self._cloud_restore_busy = False
        self._events_busy = False
        self._events_result: tuple[str, object] | None = None
        self._last_push = 0.0
        self.account_card: ui_rows.SettingsCard | None = None
        self.account_buttons: dict[str, PillButton] = {}
        self._account_dialog: tk.Toplevel | None = None
        self._help_dialog: tk.Toplevel | None = None
        self.account_name_entry: tk.Entry | None = None
        self.account_password_entry: tk.Entry | None = None
        self.account_dialog_error: tk.Label | None = None
        self.account_dialog_buttons: dict[str, tk.Button] = {}
        self.creator_entry: tk.Entry | None = None
        self.creator_button: tk.Button | None = None
        self.creator_card: ui_rows.SettingsCard | None = None
        self._creator_text = ""
        self._recover_dialog: tk.Toplevel | None = None
        self.recover_name_entry: tk.Entry | None = None
        self.recover_code_entry: tk.Entry | None = None
        self.recover_password_entry: tk.Entry | None = None
        self.recover_dialog_error: tk.Label | None = None
        self.recover_dialog_buttons: dict[str, tk.Button] = {}
        self._code_dialog: tk.Toplevel | None = None
        self._code_entry: tk.Entry | None = None
        self._snapshots_dialog: tk.Toplevel | None = None
        self._code_focus_label: tk.Label | None = None
        self._recovery_busy = False
        self._modal_queue: list[Callable[[], None]] = []
        self._whats_new_done = False
        self._players_view = "profile"
        self._board_sort = "coins"
        self._board_data: dict = {}
        self._players_result: tuple[str, object] | None = None
        self._profile_other: tuple[str, object] | None = None
        self._players_busy = False
        self._players_sort = ""
        self._profile_busy = False
        self._players_fetched = 0.0
        self._players_name = ""
        self.profile_cards: dict[str, StatCard] = {}
        self.avatar_canvas: tk.Canvas | None = None
        self._avatar_frames: list[tk.PhotoImage] = []
        self._avatar_job: str | None = None
        self._cosmetic_cache: dict[tuple[str, int], tk.PhotoImage | None] = {}
        self.players_buttons: dict[str, PillButton] = {}
        self.board_sort_buttons: dict[str, PillButton] = {}
        self.volume_slider: GoldSlider | None = None
        self.sfx_slider: GoldSlider | None = None
        self.volume_card: ui_rows.SettingsCard | None = None
        self.sfx_card: ui_rows.SettingsCard | None = None
        self.save_status: tk.Label | None = None
        self.lang_buttons: dict[str, PillButton] = {}
        self.scale_buttons: dict[int, PillButton] = {}
        self.daily_rows: dict[str, QuestCard] = {}
        self.daily_header: tk.Label | None = None
        self._daily_box: tk.Frame | None = None
        self._quest_day = 0
        self._golden_visible = False
        self._golden_next = time.time() + random.uniform(20.0, 45.0)
        self._golden_hide_at = 0.0
        self._guide_step = -1
        self._daily_busy = False
        self._daily_result: tuple[str, object] | None = None
        self._daily_button_text = ""
        self._snapshots_busy = False
        self._snapshots_result: tuple[str, object] | None = None
        self._actions: list[str] = []

        self.state.sync_daily_quests()
        self._restore_from_cloud()
        self._apply_offline()
        # jeden zegar animacji dla całej gry — musi istnieć przed budową widgetów
        self.animator = Animator(self.root)
        self.root._animator = self.animator  # type: ignore[attr-defined]
        self._toast_fade = 0.0
        self._bg_slide_t = 0.0
        self._build()
        self.audio = Audio(self.state.settings, self.root)
        if self._sync_note:
            self._set_account_status(self._sync_note, GOLD_SOFT)

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.bind_all("<space>", self._on_space)
        self.root.bind_all("<KeyRelease-space>", self._release_space)
        self.root.bind_all("<r>", self._on_boost_key)
        self.root.bind_all("<R>", self._on_boost_key)
        self.root.bind("<F11>", self._toggle_fullscreen)
        self.root.bind("<Escape>", self._toggle_fullscreen)
        self.root.bind("<Key>", self._on_hotkey, add="+")
        sys.excepthook = self._on_unhandled
        self.root.report_callback_exception = self._on_tk_error
        self.root.after(2500, self._flush_error_log)

        self._select_tab("upgrades")
        self.refresh()

        if self._offline_report is not None:
            earned, capped = self._offline_report
            self.root.after(
                400, lambda: self._queue_modal(lambda: self._show_welcome(earned, capped))
            )
        self.root.after(900, self._announce_version_changes)

        self.root.after(AUTOSAVE_MS, self._autosave)
        self.root.after(3500, lambda: self._check_updates(manual=False))
        self.root.after(1500, self._refresh_events)
        self._start_animations()

    def _start_animations(self) -> None:
        """Wpisuje grę do wspólnego zegara.

        Klucz jest stały, więc ponowne wywołanie (np. po zmianie języka) tylko
        podmienia krok — nie da się uruchomić drugiej pętli tła czy awatara.
        """
        anim = self.animator
        anim.track("game", self._tick_step, every_ms=TICK_MS, owner=self.root, tag="app")
        anim.track(
            "scene",
            self._scene_step,
            every_ms=EFFECT_QUALITY[self._effect_quality()][1],
            owner=self.root,
            tag="app",
        )
        anim.track("avatar", self._avatar_step, every_ms=150, owner=self.root, tag="app")

    # --- dochód offline ---

    def _apply_offline(self) -> None:
        now = time.time()
        if not self.state.last_seen:
            self.state.last_seen = now
            return
        elapsed = now - self.state.last_seen
        rate = self.state.income()
        if elapsed < 60 or rate <= 0:
            return
        capped = min(elapsed, OFFLINE_MAX_SECONDS)
        earned = rate * capped * OFFLINE_EFFICIENCY
        if earned < 1:
            return
        self.state.add(earned)
        self._offline_report = (earned, capped)

    # --- konto i synchronizacja ---

    def _restore_from_cloud(self) -> None:
        """Cicho sprawdza konto w tle — start gry nie czeka na sieć."""
        token = str(self.state.account.get("token") or "")
        if not token:
            return
        self._cloud_restore_busy = True
        threading.Thread(
            target=self._cloud_restore_worker, args=(token,), daemon=True
        ).start()

    def _cloud_restore_worker(self, token: str) -> None:
        try:
            self._cloud_restore_result = ("ok", account_pull(token, timeout=4.0))
        except AccountError as exc:
            self._cloud_restore_result = ("error", str(getattr(exc, "code", "")))
        except Exception:  # noqa: BLE001 - wątek nie może umrzeć po cichu
            self._cloud_restore_result = ("error", "")
        finally:
            self._cloud_restore_busy = False

    def _poll_cloud_restore(self) -> None:
        """Wynik pobrania zapisu z konta trafia na główny wątek i tam się stosuje."""
        if self._cloud_restore_result is None:
            return
        kind, payload = self._cloud_restore_result
        self._cloud_restore_result = None
        if kind != "ok" or not isinstance(payload, dict):
            if payload == "bad_token":
                self.state.account = {}
                self._sync_note = tr(
                    "Sesja konta wygasła — zaloguj się ponownie.",
                    "Your account session expired — log in again.",
                )
            else:
                self._sync_note = tr(
                    "Brak połączenia z serwerem kont — gramy dalej offline.",
                    "No connection to the account server — playing offline.",
                )
            self._refresh_account_ui()
            return
        data = payload.get("save")
        saved_at = as_number(payload.get("saved_at"))
        if not isinstance(data, dict) or saved_at <= self.state.last_seen + 2:
            self._last_push = 0.0
            return
        self._adopt_cloud(data, keep_offline_gap=True)
        lang = str(self.state.settings.get("lang") or "pl")
        self._sync_note = tr(
            "Wczytano nowszy postęp z konta.", "Loaded newer progress from your account."
        )
        self._offline_report = None
        self._apply_offline()
        if self._offline_report is not None:
            earned, capped = self._offline_report
            self.root.after(300, lambda: self._queue_modal(lambda: self._show_welcome(earned, capped)))
        if lang != LANG:
            set_language(lang)
            self.root.after(10, self._rebuild_ui)
        else:
            self.refresh()
        self._refresh_account_ui()

    def _adopt_cloud(self, data: dict, keep_offline_gap: bool = False) -> None:
        """Podmienia stan gry na zapis z konta, zostawiając token i ustawienia tego PC."""
        fresh = parse_state(data)
        fresh.account = dict(self.state.account)
        fresh.settings = dict(self.state.settings)
        remote = data.get("settings")
        if isinstance(remote, dict) and str(remote.get("lang") or "").strip():
            # język jest ustawieniem konta, więc wygrywa z tym z tego komputera
            fresh.settings["lang"] = str(remote["lang"])
        if not keep_offline_gap:
            fresh.last_seen = time.time()
        self.state = fresh
        self._shown_coins = fresh.coins
        self._palette_id = None

    def _set_account_status(self, text: str, color: str = MUTED) -> None:
        card = self.account_card
        if card is not None and card.winfo_exists():
            card.set_status(text, color)

    def _refresh_account_ui(self) -> None:
        card = self.account_card
        if card is None:
            return
        account = self.state.account
        logged = bool(account.get("token"))
        if logged:
            synced = as_number(account.get("last_sync"))
            when = (
                time.strftime("%d.%m %H:%M", time.localtime(synced))
                if synced
                else tr("jeszcze nie", "not yet")
            )
            card.set_status(
                tr(
                    f"Zalogowany jako {account.get('name', '')}. Ostatnia synchronizacja: {when}.\n"
                    "Postęp jest na koncie — wgrywa się co 30 s i przy zamykaniu."
                    " Kopia lokalna leży obok gry.\n"
                    "Po wylogowaniu ten komputer wraca do zera.",
                    f"Logged in as {account.get('name', '')}. Last sync: {when}.\n"
                    "Progress lives on the account — it uploads every 30 s and on exit."
                    " A local copy sits next to the game.\n"
                    "Logging out resets this computer.",
                ),
                GOLD_SOFT,
            )
        else:
            card.set_status(
                tr(
                    "Grasz bez konta — postęp zapisuje się tylko na tym komputerze.\n"
                    "Konto przenosi go na inne urządzenie i chroni przed skasowaniem plików.",
                    "Playing without an account — progress stays on this computer only.\n"
                    "An account moves it to another device and survives deleted files.",
                ),
                TEXT_DIM,
            )
        for key, shown in (
            ("register", not logged),
            ("login", not logged),
            ("pull", logged),
            ("push", logged),
            ("recovery", logged),
            ("logout", logged),
        ):
            button = self.account_buttons.get(key)
            if button is None:
                continue
            if shown:
                button.pack(side="left", padx=(0, 6))
            else:
                button.pack_forget()

    def _open_account_window(self) -> None:
        if self._account_dialog is not None and self._account_dialog.winfo_exists():
            self._account_dialog.lift()
            self._account_dialog.focus_force()
            return

        window = tk.Toplevel(self.root)
        window.title(tr("Konto i synchronizacja", "Account and sync"))
        window.configure(bg=PANEL)
        window.resizable(False, False)
        window.transient(self.root)
        window.protocol("WM_DELETE_WINDOW", self._close_account_window)
        self._account_dialog = window

        panel = ui_rows.DialogPanel(
            window,
            tr("Konto w Aurumfall", "Aurumfall account"),
            tr(
                "Postęp zapisuje się na tym komputerze, a po zalogowaniu także na koncie.\n"
                "Bez konta zostaje lokalnie; konto przenosi go na inne urządzenie.",
                "Progress is saved on this computer, and on the account once you log in.\n"
                "Without an account it stays local; an account moves it to another device.",
            ),
            "users",
            accent=GOLD,
        )
        panel.pack()
        body = panel.body

        self.account_name_entry = self._dialog_entry(body, tr("Nazwa konta", "Account name"))
        self.account_name_entry.insert(0, str(self.state.account.get("name") or ""))
        self.account_password_entry = self._dialog_entry(
            body, tr("Hasło (min. 6 znaków)", "Password (min. 6 characters)"), show="•"
        )

        self.account_dialog_error = tk.Label(
            body,
            text="",
            font=ui_font(9),
            fg=DANGER,
            justify="left",
            wraplength=round(392 * UI_SCALE),
            anchor="w",
        )
        self.account_dialog_error.pack(fill="x", pady=(0, 4))
        tk.Label(
            body,
            text=tr(
                "Zapisz hasło w bezpiecznym miejscu — gra go nie odzyska.",
                "Keep the password somewhere safe — the game cannot recover it.",
            ),
            font=ui_font(8),
            fg="#5c6784",
        ).pack(anchor="w", pady=(0, 12))

        buttons = tk.Frame(body)
        buttons.pack(fill="x")
        self.account_dialog_buttons = {}
        for key, label, color, action in (
            ("register", tr("Załóż konto", "Create account"), GOLD,
             lambda: self._submit_account("register")),
            ("login", tr("Zaloguj", "Log in"), INFO, lambda: self._submit_account("login")),
            ("recover", tr("Nie pamiętam hasła", "Forgot password"), GOLD_SOFT,
             self._open_recover_window),
            ("cancel", tr("Anuluj", "Cancel"), MUTED, self._close_account_window),
        ):
            button = self._button(buttons, label, action, fg=color)
            button.pack(side="left", padx=(0, 6))
            self.account_dialog_buttons[key] = button

        self.account_name_entry.bind("<Return>", lambda _event: self._submit_account("login"))
        self.account_password_entry.bind("<Return>", lambda _event: self._submit_account("login"))

        panel.fit()
        window.update_idletasks()
        width, height = window.winfo_reqwidth(), window.winfo_reqheight()
        x = self.root.winfo_x() + max(0, (self.root.winfo_width() - width) // 2)
        y = self.root.winfo_y() + max(0, (self.root.winfo_height() - height) // 3)
        window.geometry(f"+{x}+{y}")
        self.account_name_entry.focus_set()

    def _close_account_window(self) -> None:
        window = self._account_dialog
        self._account_dialog = None
        self.account_name_entry = None
        self.account_password_entry = None
        self.account_dialog_error = None
        self.account_dialog_buttons = {}
        if window is not None and window.winfo_exists():
            window.destroy()

    def _submit_account(self, mode: str) -> None:
        if self._sync_busy:
            return
        name_entry = self.account_name_entry
        password_entry = self.account_password_entry
        error = self.account_dialog_error
        if name_entry is None or password_entry is None or error is None:
            return
        name = name_entry.get().strip()
        password = password_entry.get()
        if len(name) < 3 or " " in name:
            error.configure(
                text=tr(
                    "Nazwa: 3-20 znaków, bez spacji.",
                    "Name: 3-20 characters, no spaces.",
                ),
                fg=DANGER,
            )
            return
        if len(password) < 6:
            error.configure(
                text=tr(
                    "Hasło musi mieć co najmniej 6 znaków.",
                    "The password needs at least 6 characters.",
                ),
                fg=DANGER,
            )
            return
        error.configure(text=tr("Łączę z serwerem kont…", "Connecting to the account server…"), fg=INFO)
        for button in self.account_dialog_buttons.values():
            button.configure(state="disabled")
        self._sync_busy = True
        threading.Thread(
            target=self._auth_worker, args=(mode, name, password), daemon=True
        ).start()

    def _auth_worker(self, mode: str, name: str, password: str) -> None:
        try:
            result = account_register(name, password) if mode == "register" else account_login(name, password)
            self._sync_result = ("auth", (mode, result))
        except AccountError as exc:
            self._sync_result = ("auth_error", (mode, exc))

    def _poll_sync(self) -> None:
        """Odbiera wyniki wątków konta - Tk ruszamy wyłącznie z głównego wątku."""
        if self._sync_result is None:
            return
        kind, payload = self._sync_result
        self._sync_result = None
        self._sync_busy = False
        if kind == "push":
            self._on_pushed(payload)
        elif kind == "push_error":
            self._on_push_error(*payload)
        elif kind == "pull":
            self._on_pulled(payload)
        elif kind == "pull_error":
            self._on_pull_error(payload)
        elif kind == "auth":
            self._on_account_ready(*payload)
        elif kind == "auth_error":
            self._on_account_failed(*payload)
        elif kind == "recover":
            self._on_recovered(payload)
        elif kind == "recover_error":
            self._on_recover_failed(payload)
        elif kind == "recovery_code":
            self._on_recovery_code(payload)
        elif kind == "recovery_error":
            self._on_recovery_failed(payload)
        elif kind == "creator":
            self._on_creator_code(payload)
        elif kind == "creator_error":
            self._on_creator_failed(payload)

    def _on_pushed(self, result: dict) -> None:
        if not result.get("stored"):
            remote_at = as_number(result.get("saved_at"))
            when = time.strftime("%d.%m %H:%M", time.localtime(remote_at)) if remote_at else "?"
            self._set_account_status(
                tr(
                    f"Na koncie jest nowszy zapis ({when}). Użyj «Pobierz z konta», żeby go wczytać.",
                    f"A newer save is on the account ({when}). Use «Download from account» to load it.",
                ),
                GOLD_SOFT,
            )
            return
        if not self.state.account.get("token"):
            return  # wylogowanie w trakcie wysyłki - nie ma już czego odświeżać
        self.state.account["last_sync"] = time.time()
        save_state(self.state)
        self._refresh_account_ui()
        self._set_save_status("")
        self._toast(tr("Zapisano na koncie ✓", "Saved to your account ✓"))

    def _on_push_error(self, exc: AccountError, manual: bool) -> None:
        self._forget_dead_token(exc)
        self._set_save_status("")
        if manual:
            self._toast(tr(f"Nie udało się wgrać: {exc}", f"Upload failed: {exc}"))
        self._refresh_account_ui()

    def _on_pulled(self, remote: dict) -> None:
        data = remote.get("save")
        if not isinstance(data, dict):
            self._set_account_status(
                tr(
                    "Na koncie nie ma jeszcze zapisu — wgrywam ten z tego PC.",
                    "There is no save on the account yet — uploading this one.",
                ),
                TEXT_DIM,
            )
            self._toast(tr("Na koncie nie ma jeszcze zapisu", "No save on the account yet"))
            self._push_cloud(force=True, manual=True)
            return
        self._refresh_account_ui()
        saved_at = as_number(remote.get("saved_at"))
        when = (
            time.strftime("%d.%m %H:%M", time.localtime(saved_at))
            if saved_at
            else tr("nieznana data", "unknown date")
        )
        self._ask(
            title=tr("Pobierz z konta", "Download from account"),
            headline=tr(f"Zapis z konta jest z {when}", f"The account save is from {when}"),
            note=tr(
                "Wczytać go tutaj? Obecny postęp z tego komputera zostanie zastąpiony.",
                "Load it here? The current progress on this computer will be replaced.",
            ),
            on_yes=lambda: self._load_cloud(data),
            yes_label=tr("Wczytaj", "Load"),
            no_label=tr("Anuluj", "Cancel"),
            glyph="↓",
            accent=INFO,
        )

    def _on_pull_error(self, exc: AccountError) -> None:
        self._forget_dead_token(exc)
        self._toast(tr(f"Nie udało się pobrać: {exc}", f"Download failed: {exc}"))
        self._refresh_account_ui()

    def _forget_dead_token(self, exc: AccountError) -> None:
        """Wygasły token czyścimy, żeby gra nie próbowała w kółko tego samego."""
        if exc.code != "bad_token":
            return
        self.state.account = {}
        save_state(self.state)
        self._toast(tr("Sesja konta wygasła — zaloguj się ponownie", "Your session expired — log in again"))

    def _on_account_ready(self, mode: str, result: dict) -> None:
        self.state.account = {
            "name": str(result.get("name") or ""),
            "token": str(result.get("token") or ""),
            "last_sync": time.time(),
        }
        save_state(self.state)
        self._close_account_window()
        self._refresh_account_ui()
        recovery = str(result.get("recovery") or "").strip()
        if recovery:
            # kod widać tylko raz - serwer trzyma wyłącznie jego hash
            self.root.after(
                350,
                lambda: self._show_recovery_code(
                    recovery, tr("Zapisz ten kod odzyskiwania", "Save this recovery code")
                ),
            )
        name = self.state.account["name"]
        data = result.get("save")
        remote_at = as_number(result.get("saved_at"))
        if isinstance(data, dict) and remote_at > 0:
            self._ask(
                title=tr("Postęp z konta", "Account progress"),
                headline=tr(
                    f"Konto {name} ma już zapis z innego urządzenia",
                    f"Account {name} already has a save from another device",
                ),
                note=tr(
                    "Wczytać go tutaj? «Zostaw mój» wgra ten postęp na konto "
                    "i zastąpi zapis z drugiego urządzenia.",
                    "Load it here? «Keep mine» uploads this progress to the account "
                    "and replaces the save from the other device.",
                ),
                on_yes=lambda: self._load_cloud(data),
                on_no=lambda: self._push_cloud(force=True, manual=True),
                yes_label=tr("Wczytaj", "Load"),
                no_label=tr("Zostaw mój", "Keep mine"),
                glyph="☁",
                accent=GOLD_SOFT,
            )
            return
        self._toast(
            tr("Konto gotowe", "Account ready")
            if mode == "register"
            else tr("Zalogowano", "Logged in")
        )
        self._push_cloud(force=True, manual=True)

    def _on_account_failed(self, mode: str, exc: AccountError) -> None:
        for button in self.account_dialog_buttons.values():
            button.configure(state="normal")
        error = self.account_dialog_error
        if error is not None and error.winfo_exists():
            error.configure(text=str(exc), fg=DANGER)

    def _load_cloud(self, data: dict) -> None:
        self._adopt_cloud(data)
        self._paint_avatar()
        self._render_profile(None, self._board_data)
        save_state(self.state)
        code = str(self.state.settings.get("lang") or "pl")
        if code != LANG:
            # język z konta wygrywa - okno trzeba zbudować od nowa
            set_language(code)
            self._rebuild_ui()
        self._refresh_account_ui()
        self._after_change()
        self._toast(tr("Wczytano postęp z konta", "Loaded progress from your account"))

    def _push_cloud(self, force: bool = False, manual: bool = False) -> None:
        token = str(self.state.account.get("token") or "")
        if not token:
            self._set_save_status("")
            if manual:
                self._open_account_window()
            return
        if self._sync_busy:
            self._set_save_status("")
            if manual:
                self._toast(tr("Synchronizacja już trwa", "A sync is already running"))
            return
        if manual:
            self._set_save_status(tr("Zapisywanie postępu na koncie…", "Saving progress to your account…"))
        self._sync_busy = True
        self._last_push = time.time()
        data = state_to_dict(self.state)
        threading.Thread(
            target=self._push_worker, args=(token, data, time.time(), force, manual), daemon=True
        ).start()

    def _push_worker(self, token: str, data: dict, saved_at: float, force: bool, manual: bool) -> None:
        try:
            self._sync_result = ("push", account_push(token, data, saved_at, force))
        except AccountError as exc:
            self._sync_result = ("push_error", (exc, manual))

    def _pull_cloud(self) -> None:
        token = str(self.state.account.get("token") or "")
        if not token:
            self._open_account_window()
            return
        if self._sync_busy:
            self._toast(tr("Synchronizacja już trwa", "A sync is already running"))
            return
        self._sync_busy = True
        self._set_account_status(tr("Pobieram zapis z konta…", "Downloading the account save…"), INFO)
        threading.Thread(target=self._pull_worker, args=(token,), daemon=True).start()

    def _pull_worker(self, token: str) -> None:
        try:
            self._sync_result = ("pull", account_pull(token))
        except AccountError as exc:
            self._sync_result = ("pull_error", exc)

    def _logout_account(self) -> None:
        if self._sync_busy:
            self._toast(tr("Synchronizacja już trwa", "A sync is already running"))
            return
        name = str(self.state.account.get("name") or "")
        self._ask(
            title=tr("Wyloguj", "Log out"),
            headline=(
                tr(f"Wylogować się z konta {name}?", f"Log out of account {name}?")
                if name
                else tr("Wylogować się?", "Log out?")
            ),
            note=tr(
                "Postęp zostanie na koncie, ale na tym komputerze wszystko wróci do zera. "
                "Po ponownym zalogowaniu wczytasz go z powrotem.",
                "Your progress stays on the account, but this computer resets to zero. "
                "Log in again to load it back.",
            ),
            on_yes=self._do_logout,
            yes_label=tr("Wyloguj", "Log out"),
            no_label=tr("Anuluj", "Cancel"),
            glyph="↩",
            accent=DANGER,
        )

    def _do_logout(self) -> None:
        token = str(self.state.account.get("token") or "")
        if token:
            # ostatnia kopia postępu, zanim ten PC zapomni o koncie
            self._last_push = time.time()
            threading.Thread(
                target=self._push_worker,
                args=(token, state_to_dict(self.state), time.time(), True, False),
                daemon=True,
            ).start()
            threading.Thread(target=account_logout, args=(token,), daemon=True).start()
        self.state.account = {}
        self.state.reset()
        self._shown_coins = 0.0
        self._palette_id = None
        self._offline_report = None
        self._last_push = 0.0
        save_state(self.state)
        self._refresh_account_ui()
        self._after_change()
        self._toast(tr("Wylogowano — postęp na koncie, gra od zera", "Logged out — progress on the account, game from zero"))

    # --- okienka w stylu gry ---

    def _open_modal(
        self,
        title: str,
        headline: str,
        buttons: list[tuple[str, bool, Callable[[], None]]],
        amount: str | None = None,
        note: str | None = None,
        glyph: str = "★",
        accent: str = GOLD_SOFT,
    ) -> None:
        """Okienko rysowane na wierzchu planszy - bez systemowego okna Windows."""
        if self._modal is not None:
            return

        # przyciemniona migawka gry zamiast czarnego prostokąta: okno nie może
        # znikać pod dialogiem, a Tk nie ma przezroczystych widgetów
        shot = self._dim_snapshot()
        overlay = tk.Frame(self.root, bg=BG)
        overlay.place(x=0, y=0, relwidth=1, relheight=1)
        overlay.lift()
        overlay.bind("<Button-1>", lambda _event: "break")
        if shot is not None:
            dim = tk.Canvas(overlay, bg=BG, highlightthickness=0, bd=0)
            dim.place(x=0, y=0, relwidth=1, relheight=1)
            dim.create_image(0, 0, image=shot, anchor="nw")
            dim.image = shot  # type: ignore[attr-defined]  # referencja dla Tk
        self._modal = overlay

        # ta sama płyta co okna dialogowe: nagłówek, nota i pigułki zamiast ramek Tk
        panel = ui_rows.DialogPanel(
            overlay,
            title,
            headline,
            MODAL_ICONS.get(glyph, "info"),
            width=430,
            accent=accent,
        )
        panel.place(relx=0.5, rely=0.5, anchor="center")
        body = panel.body
        inner = max(
            round(240 * UI_SCALE),
            round(430 * UI_SCALE) - 2 * round(ui_rows.DialogPanel.PAD * UI_SCALE),
        )
        if amount:
            tk.Label(
                body, text=amount, font=ui_mono(23, "bold"), fg=GOLD,
                justify="left", anchor="w",
            ).pack(fill="x", pady=(0, 8))
        if note:
            tk.Label(
                body, text=note, font=ui_font(9), fg=MUTED, justify="left",
                wraplength=inner, anchor="w",
            ).pack(fill="x", pady=(0, 8))

        row = tk.Frame(body)
        row.pack(pady=(10, 0))
        for label, primary, action in buttons:
            button = self._button(row, label, action, fg=GOLD if primary else MUTED)
            button.pack(side="left", padx=5)
        overlay.update_idletasks()
        panel.fit()

        # Enter tylko przy okienku z jednym przyciskiem („Odbierz”, „OK”). Przy wyborze
        # typu „Wczytaj / Zostaw mój” albo „Wyzeruj postęp” Enter nie może zdecydować za gracza.
        self.root.unbind("<Return>")
        if len(buttons) == 1:
            self.root.bind("<Return>", lambda _event: buttons[0][2]())

    def _dim_snapshot(self) -> tk.PhotoImage | None:
        """Przyciemniona migawka okna jako tło dialogu (jedno zrzucenie ekranu).

        Kosztuje kilkadziesiąt milisekund, ale dzieje się tylko przy otwarciu
        okna, a gra pozostaje widoczna za dialogiem zamiast ginąć na czarno.
        """
        try:
            from PIL import ImageEnhance, ImageGrab, ImageTk
        except ImportError:  # pragma: no cover - bez Pillowa nie ma zrzutu
            return None
        try:
            width = self.root.winfo_width()
            height = self.root.winfo_height()
            if width < 200 or height < 200:
                return None
            x = self.root.winfo_rootx()
            y = self.root.winfo_rooty()
            image = ImageGrab.grab(
                bbox=(x, y, x + width, y + height), all_screens=True
            )
            image = ImageEnhance.Brightness(image).enhance(0.42)
            return ImageTk.PhotoImage(image)
        except (OSError, RuntimeError, ValueError, tk.TclError):
            # zrzut niedostępny (np. zdalny pulpit) — dialog wróci do ciemnego tła
            return None

    def _ask(
        self,
        title: str,
        headline: str,
        note: str,
        on_yes: Callable[[], None],
        yes_label: str = "",
        no_label: str = "",
        glyph: str = "!",
        accent: str = GOLD,
        on_no: Callable[[], None] | None = None,
    ) -> None:
        # przez kolejkę: pytanie nie może zniknąć, gdy w tle jest już inne okienko
        self._queue_modal(
            lambda: self._open_modal(
                title=title,
                headline=headline,
                note=note,
                glyph=glyph,
                accent=accent,
                buttons=[
                    (yes_label or tr("Tak", "Yes"), True, lambda: self._modal_action(on_yes)),
                    (no_label or tr("Nie", "No"), False, lambda: self._modal_action(on_no)),
                ],
            )
        )

    def _show_welcome(self, earned: float, capped: float) -> None:
        self._open_modal(
            title=tr("Witaj ponownie", "Welcome back"),
            headline=tr("Podczas Twojej nieobecności zarobiłeś", "While you were away you earned"),
            amount=tr(f"+{fmt(earned)} monet", f"+{fmt(earned)} coins"),
            note=tr(
                f"{format_duration(capped)} dochodu pasywnego · 50% wydajności",
                f"{format_duration(capped)} of passive income · 50% efficiency",
            ),
            buttons=[(tr("Odbierz", "Collect"), True, self._close_modal)],
        )

    def _modal_action(self, action: Callable[[], None] | None) -> None:
        self._close_modal()
        if action is not None:
            action()

    def _close_modal(self) -> None:
        self.root.unbind("<Return>")
        if self._modal is not None:
            self._modal.destroy()
            self._modal = None
        try:
            self.root.after(220, self._run_modal_queue)
        except tk.TclError:  # pragma: no cover - okno już zamknięte
            pass

    def _queue_modal(self, builder: Callable[[], None]) -> None:
        """Okienka nie mogą się nakładać — kto trafi na otwarte, czeka w kolejce."""
        if self._modal is not None:
            self._modal_queue.append(builder)
            return
        builder()

    def _run_modal_queue(self) -> None:
        """Pokazuje kolejne okno z kolejki, gdy poprzednie zostało zamknięte."""
        while self._modal_queue and self._modal is None:
            builder = self._modal_queue.pop(0)
            builder()
            return

    def _announce_version_changes(self) -> None:
        """Po aktualizacji: ostrzeżenie o zapisie z nowszej wersji i ekran „Co nowego”."""
        meta = SAVE_META
        if meta.get("newer"):
            path = str(meta.get("newer_path") or "aurumfall_save.newer.json")
            self._queue_modal(
                lambda: self._open_modal(
                    title=tr("Nowsza wersja zapisu", "Newer save file"),
                    headline=tr(
                        "Plik zapisu pochodzi z nowszej wersji Aurumfall",
                        "The save file comes from a newer version of Aurumfall",
                    ),
                    note=tr(
                        f"Zapisaliśmy kopię jako {path}. Wróć do nowszej wersji gry, "
                        "zanim zaczniesz grać w tej.",
                        f"We saved a copy as {path}. Go back to the newer version of the game "
                        "before playing this one.",
                    ),
                    glyph="!",
                    accent=DANGER,
                    buttons=[(tr("Rozumiem", "Got it"), True, self._close_modal)],
                )
            )
        self._show_whats_new()

    def _show_whats_new(self) -> None:
        """Raz po zmianie wersji: co doszło w nowym wydaniu."""
        if self._whats_new_done:
            return
        meta = SAVE_META
        previous = str(meta.get("version") or "")
        if meta.get("missing") or not previous or previous == GAME_VERSION:
            self._whats_new_done = True
            return
        self._whats_new_done = True
        notes = str(meta.get("notes") or "").strip()
        self._queue_modal(
            lambda: self._open_modal(
                title=tr("Co nowego", "What's new"),
                headline=tr(f"Aurumfall {GAME_VERSION}", f"Aurumfall {GAME_VERSION}"),
                note=notes
                or tr(
                    f"Gra zaktualizowała się z wersji {previous}.",
                    f"The game updated from version {previous}.",
                ),
                glyph="✦",
                buttons=[(tr("Świetnie", "Great"), True, self._close_modal)],
            )
        )

    # --- budowa okna ---

    def _apply_icon(self) -> None:
        """Ikona okna i paska zadań: assets/icon.png dla Tk, assets/icon.ico dla Windows."""
        self._icons: list[tk.PhotoImage] = []
        art = load_image("icon.png", cache=False)
        if art is not None:
            self._icons.append(art)
            try:
                self.root.iconphoto(True, art)
            except tk.TclError:
                pass
        ico = ASSETS_DIR / "icon.ico"
        if ico.is_file():
            try:
                # .ico ma wszystkie rozmiary (16-256 px), więc pasek zadań jest ostry
                self.root.iconbitmap(default=str(ico))
            except tk.TclError:
                pass
            # Tk 9 na Windows przyjmuje powyższe wywołania, ale nie ustawia ikony okna
            self._apply_windows_icon(ico)

    def _apply_windows_icon(self, ico: Path) -> None:
        """Ustawia ikonę przez WinAPI — Tk 9 na Windows sam tego nie robi."""
        if sys.platform != "win32":
            return
        try:
            import ctypes
            from ctypes import wintypes

            user32 = ctypes.WinDLL("user32", use_last_error=True)
            user32.LoadImageW.restype = wintypes.HANDLE
            user32.LoadImageW.argtypes = [
                wintypes.HINSTANCE,
                wintypes.LPCWSTR,
                wintypes.UINT,
                ctypes.c_int,
                ctypes.c_int,
                wintypes.UINT,
            ]
            user32.SendMessageW.restype = wintypes.LPARAM
            user32.SendMessageW.argtypes = [
                wintypes.HWND,
                wintypes.UINT,
                wintypes.WPARAM,
                wintypes.LPARAM,
            ]
            user32.SetClassLongPtrW.restype = ctypes.c_void_p
            user32.SetClassLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]

            # ICON_BIG (Alt+Tab, pasek zadań) i ICON_SMALL (pasek tytułu)
            icons: dict[int, int] = {}
            for kind, metric, fallback in ((1, 11, 32), (0, 49, 16)):
                size = user32.GetSystemMetrics(metric) or fallback
                handle = user32.LoadImageW(None, str(ico), 1, size, size, 0x0010)  # IMAGE_ICON, LR_LOADFROMFILE
                if handle:
                    icons[kind] = int(handle)
            if not icons:
                return
            self._win_icons = icons
            self._win_user32 = user32
            self._paint_window_icon(self.root)
            # okno nie ma uchwytu, dopóki się nie pokaże — dlatego łapiemy <Map>
            # (okna dialogowe też, bo nie dziedziczą ikony klasy okna)
            self.root.bind("<Map>", self._paint_icon_on_map, add="+")
            self.root.bind_class("Toplevel", "<Map>", self._paint_icon_on_map, add="+")
        except (OSError, ValueError, AttributeError):
            pass

    def _paint_window_icon(self, window: tk.Misc) -> None:
        """WM_SETICON na uchwycie okna (i ikona klasy, gdyby Windows jej szukał)."""
        icons = getattr(self, "_win_icons", None)
        user32 = getattr(self, "_win_user32", None)
        if not icons or user32 is None:
            return
        try:
            hwnd = int(window.wm_frame(), 16)
        except (tk.TclError, ValueError):
            return
        if not hwnd:
            return
        for kind, handle in icons.items():
            user32.SendMessageW(hwnd, 0x0080, kind, handle)  # WM_SETICON
        user32.SetClassLongPtrW(hwnd, -14, icons.get(1, 0))  # GCLP_HICON
        user32.SetClassLongPtrW(hwnd, -34, icons.get(0, 0))  # GCLP_HICONSM

    def _paint_icon_on_map(self, event: tk.Event) -> None:
        # <Map> leci też do wszystkich dzieci okna — interesują nas tylko okna
        if not isinstance(event.widget, (tk.Tk, tk.Toplevel)):
            return
        self._paint_window_icon(event.widget)

    def _build(self) -> None:
        self.root.title("Aurumfall")
        self._apply_icon()
        width, height = self._window_size()
        self.root.geometry(f"{width}x{height}")
        self.root.configure(bg=BG)
        self._size = (0, 0)
        try:
            # tryb okna jest niezależny od skali interfejsu
            self.root.attributes("-fullscreen", True)
        except tk.TclError:
            pass

        self.backdrop = tk.Canvas(self.root, bg="#04060b", highlightthickness=0, bd=0)
        self.backdrop.place(x=0, y=0)
        # pierwsza klatka: lżejsza wersja gry, żeby start nie dekodował 2880 px
        self._background_art = load_image("bg_earth_game.png", cache=False)
        if self._background_art is None:
            self._background_art = load_image("bg.png")
        self._bg_item = None
        if self._background_art is not None:
            self._bg_item = self.backdrop.create_image(
                0, 0, image=self._background_art, anchor="center"
            )

        self._build_top_bar()
        self._build_status_strip()

        self._build_arena()
        self._build_shop()

        self.root.minsize(880, 700)
        self.root.update_idletasks()
        self._layout()
        self._layout_job = None
        self.root.bind("<Configure>", self._on_configure)

    def _on_configure(self, event: tk.Event) -> None:
        """Zmiana rozmiaru okna: jedno przeliczenie na całą serię zdarzeń.

        Przeciąganie krawędzi generuje kilkadziesiąt <Configure> na sekundę,
        a każde przeliczenie rysuje płytę areny z rozmyciem, buduje gradient
        baneru i przemalowuje tło każdego widgetu areny. Zbieranie zdarzeń
        i jedno przeliczenie po ustabilizowaniu rozmiaru usuwa ten narzut.
        """
        if event.widget is not self.root:
            return
        if self._layout_job is not None:
            try:
                self.root.after_cancel(self._layout_job)
            except (tk.TclError, ValueError):  # pragma: no cover
                pass
        try:
            self._layout_job = self.root.after(60, self._run_layout)
        except tk.TclError:  # pragma: no cover - okno już zamknięte
            self._layout_job = None

    def _run_layout(self) -> None:
        self._layout_job = None
        self._layout()

    def _window_size(self) -> tuple[int, int]:
        """Okno dopasowane do ekranu — skala GUI nie zmienia rozmiaru okna."""
        screen_w = self.root.winfo_screenwidth() or 1920
        screen_h = self.root.winfo_screenheight() or 1080
        width = max(880, min(WINDOW_W, int(screen_w * 0.96)))
        height = max(700, min(WINDOW_H, int(screen_h * 0.92)))
        return width, height

    def _layout(self, _event: object = None) -> None:
        """Układa panele, nagłówek i stopkę pod rozmiar okna i skalę UI."""
        if not hasattr(self, "_arena"):
            return
        width = self.root.winfo_width()
        height = self.root.winfo_height()
        if width <= 1 or height <= 1:
            width = self.root.winfo_screenwidth()
            height = self.root.winfo_screenheight()
        if (width, height) == self._size:
            return
        self._size = (width, height)
        self._canvas_w = width
        self._canvas_h = height

        def px(value: float) -> int:
            """Piksele przeliczone przez skalę interfejsu."""
            return max(1, int(round(value * UI_SCALE)))

        self.backdrop.place(x=0, y=0, width=width, height=height)
        if self._bg_item is not None:
            origin_x, origin_y = self._bg_position()
            self.backdrop.coords(self._bg_item, origin_x, origin_y)

        # Panel nie może wyjść za okno: przy wąskim oknie (albo po powrocie z F11)
        # stare minimalne szerokości wypychały arenę poza lewą krawędź i ucinały
        # monetę, a sklep wystawał poza prawą.
        content_w = max(px(660), min(px(1150), width - px(28)))
        content_x = max(px(8), (width - content_w) // 2)
        free = height - px(120) - px(30)
        panel_h = max(px(398), min(free, px(820)))
        panel_top = px(120) + max(0, (free - panel_h) // 2)
        arena_w = max(px(280), min(px(450), int(content_w * 0.40)))
        shop_w = max(px(340), content_w - arena_w - px(26))
        # w wąskim oknie zakładki muszą się zmieścić: mniejszy font i padding
        compact_tabs = self._tabs_compact(shop_w)
        if getattr(self, "_compact_tabs", None) != compact_tabs:
            self._compact_tabs = compact_tabs
            for button in self.tab_buttons.values():
                button.set_compact(compact_tabs)
                button.pack_configure(padx=(0, px(2) if compact_tabs else px(3)))
        # Arena ma stałą górę (baner, nazwa świata, licznik, tempo) i stały dół
        # (przyciski, pasek rebirthu, podpowiedzi) — razem ~556 px. Moneta dostaje
        # tylko resztę, inaczej przy niższym oknie siatka obcina jej dół.
        # W niskim oknie baner świata jest niższy, żeby moneta nie skurczyła się do niczego.
        banner_h = px(88) if panel_h < px(760) else px(120)
        banner = getattr(self, "world_banner", None)
        self._banner_h = banner_h
        if banner is not None and banner.winfo_height() != banner_h:
            banner.configure(height=banner_h)
        # baner siedzi w arenie z marginesem 10 px, więc jego szerokość znamy
        # od razu — czekanie na geometry managera zostawiało gradient i planetę
        # w starym rozmiarze po zmianie skali interfejsu
        banner_w = max(px(240), arena_w - 20)
        self._banner_w = banner_w
        self._banner_planet_x = banner_w - px(74)
        self._paint_banner(banner_w, banner_h)
        if getattr(self, "_banner_planet_item", None) is not None:
            self.world_banner.coords(self._banner_planet_item, self._banner_planet_x, banner_h / 2)
            self.world_banner.tag_raise(self._banner_planet_item)
        overhead = px(556) - (px(120) - banner_h)
        coin_side = max(px(88), min(px(264), arena_w - px(34), panel_h - overhead))
        self.coin.resize(coin_side)
        # rozmiar monety to tylko szacunek: po ułożeniu panelu mierzymy prawdziwe
        # zapotrzebowanie areny i dociągamy monetę (patrz _fit_arena)

        self._arena.place(x=content_x, y=panel_top, width=arena_w, height=panel_h)
        self._shop.place(
            x=content_x + arena_w + px(32), y=panel_top, width=shop_w, height=panel_h
        )
        # cień i złota krawędź pod panelami: płyty odcinają się od rozgwieżdżonego tła
        # gradientowa płyta areny: jeden obraz pod widgetami, złota krawędź i poświata
        self._paint_arena_plate(arena_w, panel_h)
        self._draw_panel_frame(0, content_x, panel_top, arena_w, panel_h, edge=False)
        self._draw_panel_frame(1, content_x + arena_w + px(32), panel_top, shop_w, panel_h)

        # nagłówek i stopka to prerenderowane płyty z `ui_rows`, nie elementy luzem
        self.top_bar.layout(content_x, content_w)
        self.status_strip.layout(content_x, height, content_w)
        self._fit_arena(panel_h)

        self._create_dust(width)
        current = getattr(self, "_current_tab", None)
        if current is not None:
            self._move_underline(current)

    def _paint_banner(self, width: int = 0, height: int = 0) -> None:
        """Ciemne, gwiezdne tło baneru — bez losowych planet z kadru tapety."""
        canvas = self.world_banner
        width = max(240, width or canvas.winfo_width() or 430)
        height = max(60, height or canvas.winfo_height() or 120)
        # ~150 elementów na przebudowę: przy przeciąganiu okna rysujemy raz
        if getattr(self, "_banner_geom", None) == (width, height) and canvas.find_withtag("banner_bg"):
            return
        self._banner_geom = (width, height)
        canvas.delete("banner_bg")
        top = mix(BG, "#0d1930", 0.55)
        radius = max(6, round(14 * UI_SCALE))
        # zaokrąglona płyta zamiast prostokątnego gradientu: rogi baneru muszą
        # czytać się jak reszta paneli, a nie wystawać kwadratem na tło areny
        plate_art = ui_gfx.plate(
            width, height, radius, top, BG, mix(LINE, GOLD, 0.35),
            light=0.08, glow_alpha=0, glow_blur=1,
        )
        if plate_art is not None:
            self._banner_gradient = plate_art
            canvas.create_image(0, 0, image=plate_art, anchor="nw", tags="banner_bg")
        else:
            # bez Pillowa zostaje gradient jako jedna bitmapa: unosząca się
            # planeta odrysowuje baner 30 razy na sekundę
            gradient = tk.PhotoImage(width=width, height=height)
            for row in range(height):
                ratio = row / max(1, height - 1)
                gradient.put(
                    mix(top, BG, 0.15 + 0.85 * ratio), to=(0, row, width, row + 1)
                )
            self._banner_gradient = gradient
            canvas.create_image(0, 0, image=gradient, anchor="nw", tags="banner_bg")
        rng = random.Random(7)
        for _ in range(30):
            x = rng.uniform(4, width - 4)
            y = rng.uniform(4, height - 4)
            radius = rng.choice((1, 1, 1, 2))
            canvas.create_oval(
                x - radius, y - radius, x + radius, y + radius,
                fill=mix("#1a2a46", "#dfe8ff", rng.uniform(0.25, 0.85)),
                outline="", tags="banner_bg",
            )
        canvas.create_line(
            radius, height - 1, width - radius, height - 1,
            fill=mix(LINE, GOLD, 0.35), tags="banner_bg",
        )
        canvas.tag_lower("banner_bg")

    def _tabs_compact(self, available: int) -> bool:
        """Czy zakładki zmieszczą się w szerokim trybie?

        Decyduje zmierzona szerokość, a nie liczba pikseli okna — dzięki temu
        działa też w innym języku (dłuższe nazwy). Histereza 70 px nie pozwala
        przeskakiwać między trybami przy każdym pikselu podczas skalowania.
        """
        buttons = list(self.tab_buttons.values())
        if not buttons:
            return False
        unit = max(1, round(UI_SCALE))
        inside = available - 2 * 10 * unit
        need_wide = sum(b.reqwidth(False) + 3 * unit for b in buttons)
        if not getattr(self, "_compact_tabs", False):
            return need_wide > inside
        need_compact = sum(b.reqwidth(True) + 2 * unit for b in buttons)
        if need_compact > inside:
            return True
        return not (need_wide <= inside - 70 * unit)

    def _draw_panel_frame(
        self, slot: int, x: int, y: int, width: int, height: int, edge: bool = True
    ) -> None:
        """Miękki cień pod panelem i cienka złota krawędź wokół niego.

        `edge=False` zostawia sam cień: płyta areny ma własną, zaokrągloną
        krawędź, a prostokątna ramka w tle wystawałaby złotymi rogami.
        """
        while len(self._panel_frames) < (slot + 1) * 3:
            self._panel_frames.append(
                self.backdrop.create_rectangle(0, 0, 0, 0, fill="#05080f", outline="")
            )
        shadow = self._panel_frames[slot * 3]
        edge = self._panel_frames[slot * 3 + 1]
        shine = self._panel_frames[slot * 3 + 2]
        self.backdrop.coords(shadow, x + 6, y + 8, x + width + 8, y + height + 10)
        if edge:
            self.backdrop.coords(edge, x - 1, y - 1, x + width + 1, y + height + 1)
            self.backdrop.itemconfigure(
                edge, fill="", outline=mix(LINE, GOLD, 0.30), width=1
            )
            # cienki refleks na górnej krawędzi — panel wygląda jak szkło
            self.backdrop.coords(shine, x + 12, y + 2, x + width - 12, y + 3)
            self.backdrop.itemconfigure(
                shine, fill=mix(LINE, GOLD, 0.22), outline=""
            )
            return
        for item in (edge, shine):
            self.backdrop.coords(item, 0, 0, 0, 0)
            self.backdrop.itemconfigure(item, fill="", outline="")

    def _paint_arena_plate(self, width: int, height: int) -> None:
        """Gradientowa płyta areny — liczona raz na rozmiar panelu."""
        if width < 8 or height < 8:
            return
        if getattr(self, "_arena_plate_size", None) == (width, height):
            return
        self._arena_plate_size = (width, height)
        art = ui_gfx.plate(
            width,
            height,
            radius=ARENA_RADIUS,
            top=ARENA_TOP,
            bottom=ARENA_BOTTOM,
            border=mix(LINE, GOLD, 0.72),
            light=ARENA_LIGHT,
            glow_alpha=80,
            glow_blur=15,
        )
        self._arena_plate_art = art
        if art is None:  # bez Pillowa zostaje płaski kolor
            self._arena_plate.configure(bg=ARENA_TOP)
            return
        self._arena_plate.itemconfigure(self._arena_plate_item, image=art)
        self._arena_plate.tag_lower(self._arena_plate_item)

    def _tint_arena(self) -> None:
        """Tło każdego widgetu areny = kolor gradientu płyty na jego wysokości.

        Tk nie ma przezroczystych widgetów, więc ramki i etykiety są płaskie.
        Skoro dostają dokładnie ten kolor, jaki ma gradient pod nimi, granice
        między nimi znikają i panel wygląda jak jedna płyta. Kolory zmieniają
        się tylko przy zmianie rozmiaru lub układu (krok samouczka, karta celu).
        """
        arena = getattr(self, "_arena", None)
        if arena is None:
            return
        try:
            height = arena.winfo_height()
        except tk.TclError:  # pragma: no cover - okno już zamknięte
            return
        if height <= 8:
            return
        # baner ma własną grafikę, przyciski własny styl; reszta dostaje kolor płyty
        keep = {
            widget for widget in (getattr(self, "world_banner", None),
                                  getattr(self, "golden_coin", None))
            if widget is not None
        }

        plate_art = getattr(self, "_arena_plate_art", None)

        def walk(widget: tk.Misc, offset_x: int, offset_y: int) -> None:
            for child in widget.winfo_children():
                if child in keep or child.winfo_class() in ("Button", "TButton"):
                    continue
                if child.winfo_class() == "Toplevel":
                    # okno monety ma kolor-klucz przezroczystości; tło z płyty
                    # zamieniłoby je w widoczny kwadrat
                    continue
                try:
                    left_x = offset_x + child.winfo_x()
                    top_y = offset_y + child.winfo_y()
                    box_h = child.winfo_height()
                except tk.TclError:  # pragma: no cover
                    continue
                walk(child, left_x, top_y)
                setter = getattr(child, "set_plate_background", None)
                if setter is not None and plate_art is not None:
                    # płótno pod monetą: wycinek płyty, nie płaski kolor
                    setter(plate_art, left_x, top_y)
                color = ui_gfx.gradient_color_at(
                    top_y + box_h / 2, height, ARENA_TOP, ARENA_BOTTOM, ARENA_LIGHT
                )
                if getattr(child, "_arena_tint", None) == color:
                    continue
                try:
                    child.configure(bg=color)
                except tk.TclError:
                    continue
                child._arena_tint = color

        walk(arena, 0, 0)

    def _fit_arena(self, limit: int = 0) -> None:
        """Dopasowuje monetę do realnej wysokości areny.

        Wcześniej rozmiar monety wynikał z założenia, że reszta panelu zajmuje
        ~556 px. Gdy podpowiedzi, pasek zapisu konta albo karta celu zajmowały
        więcej (np. przy dłuższych nazwach albo w trybie Galaxy), siatka Tk
        ściskała wiersz z wagą — czyli monetę — aż do niewidocznego paska.
        Tutaj mierzymy prawdziwe zapotrzebowanie areny i dobieramy monetę do
        wolnego miejsca: rośnie, gdy podpowiedzi znikną, i maleje, gdy wrócą.
        """
        arena = getattr(self, "_arena", None)
        coin = getattr(self, "coin", None)
        if arena is None or coin is None:
            return
        try:
            arena.update_idletasks()
            limit = limit or arena.winfo_height()
            side = int(str(coin.cget("width")) or 0) or coin.winfo_width()
            if limit <= 1 or side <= 0:
                return
            others = max(0, arena.winfo_reqheight() - side)
            top = min(round(264 * UI_SCALE), arena.winfo_width() - round(34 * UI_SCALE))
            target = max(round(88 * UI_SCALE), min(top, limit - others - 2))
            if abs(target - side) > 1:
                coin.resize(target)
                arena.update_idletasks()
        except (tk.TclError, ValueError):  # pragma: no cover - okno zamknięte
            return

    def _bg_origin(self) -> tuple[float, float]:
        """Tapeta wyrównana do lewego-dolnego rogu: przy węższym oknie ucinamy
        prawy margines, a nie planetę i horyzont po lewej."""
        width = self.root.winfo_width() or WINDOW_W
        height = self.root.winfo_height() or WINDOW_H
        if width < 200:
            width = WINDOW_W
        if height < 200:
            height = WINDOW_H
        art = getattr(self, "_background_art", None)
        if art is None:
            return width / 2, height / 2
        return art.width() / 2, height - art.height() / 2

    def _bg_position(self) -> tuple[float, float]:
        """Pozycja tapety wraz z powolnym ruchem paralaksy (kilka pikseli)."""
        x, y = self._bg_origin()
        return x, y + getattr(self, "_bg_drift", 0.0)

    def _apply_world_background(self, world_id: str) -> None:
        """Tapeta w tle zależy od świata; nowa planeta wsuwa się płynnie z boku."""
        if world_id == self._bg_world:
            return
        key = f"bg_{world_id}_game.png"
        source_name = key
        bg_cache = getattr(self, "_bg_cache", None)
        if bg_cache is None:
            bg_cache = self._bg_cache = {}
        art = bg_cache.get(key)
        if art is None:
            art = load_image(key, cache=False)
            if art is None:
                source_name = f"bg_{world_id}.png"
                art = load_image(source_name, cache=False)
            if art is None:
                source_name = "bg.png"
                art = load_image(source_name, cache=False)
            if art is not None:
                bg_cache[key] = art
                while len(bg_cache) > 3:
                    bg_cache.pop(next(iter(bg_cache)))
        if art is None:
            return
        # Tapeta jest rysowana w 2880 px tylko po to, by była ostra na dużym
        # ekranie. W grze wystarczy rozmiar okna — mniejsza bitmapa to dużo
        # szybsze przewijanie tła i mniej pamięci przy zmianie świata.
        screen = self.root.winfo_screenwidth() or WINDOW_W
        factor = max(1, int(round(art.width() / max(1280, screen))))
        if factor > 1:
            scaled = scaled_image(source_name, factor)
            art = scaled if scaled is not None else art.subsample(factor, factor)
        self._bg_world = world_id
        self._background_art = art
        width = self.root.winfo_width() or WINDOW_W
        origin_x, origin_y = self._bg_position()
        new_item = self.backdrop.create_image(
            origin_x + width * 0.4, origin_y, image=art, anchor="center"
        )
        self.backdrop.tag_lower(new_item)
        old_item = self._bg_item
        self._bg_item = new_item
        self.animator.stop("bg-slide")
        if self._bg_old is not None:
            self.backdrop.delete(self._bg_old)
            self._bg_old = None
        if old_item is None:
            self.backdrop.coords(new_item, origin_x, origin_y)
            return
        if not self.state.settings.get("animations", True):
            self.backdrop.coords(new_item, origin_x, origin_y)
            self.backdrop.delete(old_item)
            return
        self._bg_old = old_item
        self._bg_slide_t = 0.0
        self.animator.track(
            "bg-slide", self._bg_slide_step, every_ms=FRAME_MS, owner=self.root, tag="app"
        )

    def _bg_slide_step(self, dt: float) -> bool:
        """Przejście między tłami: stare wyjeżdża w lewo, nowe wjeżdża z prawej."""
        if self._bg_old is None or self._bg_item is None:
            return False
        try:
            if not self.root.winfo_exists():
                return False
            self._bg_slide_t += dt
            width = self.root.winfo_width() or WINDOW_W
            origin_x, origin_y = self._bg_position()
            ease = 1.0 - (1.0 - min(1.0, self._bg_slide_t / 0.18)) ** 2
            self.backdrop.coords(
                self._bg_item, origin_x + width * 0.4 * (1.0 - ease), origin_y
            )
            self.backdrop.coords(self._bg_old, origin_x - width * 0.4 * ease, origin_y)
            if self._bg_slide_t < 0.18:
                return True
            self.backdrop.delete(self._bg_old)
            self._bg_old = None
            return False
        except tk.TclError:
            self._bg_old = None
            return False

    def _toggle_fullscreen(self, _event: object = None) -> str:
        if self._modal is not None:
            self._close_modal()
            return "break"
        try:
            active = bool(self.root.attributes("-fullscreen"))
            self.root.attributes("-fullscreen", not active)
        except tk.TclError:
            return "break"
        self._size = (0, 0)
        self.root.after(200, self._layout)
        return "break"

    def _build_top_bar(self) -> None:
        """Górny pasek: logo, wordmark, opis, plakietki i mnożnik na jednej płycie."""
        self.top_bar = ui_rows.TopBar(
            self.backdrop,
            loader=lambda name, width: scaled_image(name, width=max(1, width)),
            subtitle=tr(
                "Klikaj monetę, kupuj ulepszenia i podróżuj przez kolejne światy.",
                "Click the coin, buy upgrades and travel through the next worlds.",
            ),
            chips=[
                ("tiktok", "TikTok", "tiktok.png", self._open_tiktok),
                ("discord", "Discord", "discord.png", self._open_discord),
            ],
        )
        self.top_bar.set_multiplier(tr("mnożnik ×1", "multiplier ×1"))

    def _build_status_strip(self) -> None:
        """Dolny pasek: statystyki gry i wersja na cienkiej, zaokrąglonej płycie."""
        self.status_strip = ui_rows.StatusStrip(
            self.backdrop,
            right=tr(
                f"Aurumfall {GAME_VERSION} · Tkinter · spacja = klik · F11 = pełny ekran",
                f"Aurumfall {GAME_VERSION} · Tkinter · space = click · R = frenzy · F11 = fullscreen",
            ),
        )

    def _create_dust(self, width: int) -> None:
        """Drobny pył kosmiczny między panelami: wolno unosi się, daje głębię.

        Warstwa migoczących gwiazd powstała wtedy, gdy górna krawędź okna była
        pusta — gwiazdy leżały w pasie 4–106 px. Górny pasek zakrył ten pas,
        więc animacja liczyła piksele, których nikt nie widzi. Tapeta ma własne
        gwiazdy, a tutaj zostaje tylko to, co naprawdę leży na widocznym tle.
        """
        # zmiana rozmiaru okna nie może kasować i tworzyć punktów na każdą
        # klatkę przeciągania — robimy to tylko, gdy geometria naprawdę się zmieniła
        height = self.root.winfo_height() or WINDOW_H
        geometry = (width, height, self._effect_quality())
        if getattr(self, "_dust", None) and getattr(self, "_dust_geom", None) == geometry:
            self.backdrop.tag_raise("ui")
            return
        self._dust_geom = geometry
        for item, *_rest in getattr(self, "_dust", []):
            self.backdrop.delete(item)
        self._dust = []
        top = round(120 * UI_SCALE)
        dust_count = EFFECT_QUALITY[self._effect_quality()][0]
        for _ in range(dust_count):
            x = random.uniform(6, max(7, width - 6))
            y = random.uniform(top, max(top + 10, height - 16))
            radius = random.choice((1, 1, 2))
            item = self.backdrop.create_oval(
                x - radius, y - radius, x + radius, y + radius,
                fill="#16233d", outline="",
            )
            self._dust.append(
                [item, x, y, random.uniform(0.18, 0.55), random.uniform(0.0, 6.28), radius]
            )
        self.backdrop.tag_raise("ui")

    def _scene_step(self, dt: float) -> bool:
        """Tło sceny: pył, paralaksa tapety i unosząca się planeta (30 Hz)."""
        if not self.root.winfo_exists():
            return False
        dt = min(0.12, max(0.005, dt))
        tick = getattr(self, "_star_tick", 0) + 1
        self._star_tick = tick
        if self.state.settings.get("animations", True):
            # animacja niezależna od liczby klatek (delta time) — bez skoków
            self._star_phase += dt
            self._drift_background(tick)
            self._float_banner_planet()
            if getattr(self, "_dust", None) and tick % 2 == 0:
                # pył rusza się co drugą klatkę, więc dostaje podwojony dt;
                # pojedyncze punkty nie każą Tk odrysować całego płótna
                dust_dt = min(0.25, max(0.01, dt * 2.0))
                width = getattr(self, "_canvas_w", 0) or self.root.winfo_width() or WINDOW_W
                height = getattr(self, "_canvas_h", 0) or self.root.winfo_height() or WINDOW_H
                for entry in self._dust:
                    item, x, y, speed, phase, radius = entry
                    y -= speed * 8.4 * dust_dt
                    x += math.sin(self._star_phase * 0.18 + phase) * 2.0 * dust_dt
                    if y < round(120 * UI_SCALE):
                        y = height - 12
                        x = random.uniform(6, max(7, width - 6))
                    self.backdrop.coords(
                        item, x - radius, y - radius, x + radius, y + radius
                    )
                    entry[1] = x
                    entry[2] = y
        return True

    def _drift_background(self, tick: int) -> None:
        """Bardzo wolny przesuw tapety: pył na tle daje paralaksę.

        Ruch to kilka pikseli na kilkadziesiąt sekund i jedno `coords` na
        ~0,5 s, więc nie obciąża renderowania w każdej klatce.
        """
        if tick % 15 != 0 or self._bg_item is None:
            return
        if self._effect_quality() == "low":
            # najniższa jakość: tapeta stoi, bo jej przesuw to pełny przemalunek okna
            return
        self._bg_phase += 0.056
        # tylko w dół: tapeta jest wyrównana do dołu i zapas kadru ma u góry
        self._bg_drift = 4.0 + 4.0 * math.sin(self._bg_phase)
        try:
            self.backdrop.coords(self._bg_item, *self._bg_position())
        except tk.TclError:  # pragma: no cover - okno już zamknięte
            pass

    def _float_banner_planet(self) -> None:
        """Planeta w banerze delikatnie unosi się — żywy obiekt, nie naklejka."""
        item = getattr(self, "_banner_planet_item", None)
        if item is None:
            return
        banner_h = getattr(self, "_banner_h", 0) or self.world_banner.winfo_height() or 120
        # pozycja policzona raz w _layout: wcześniej unoszenie odejmowało
        # nieprzeskalowane 74 px i przy innej skali planetę ucinało
        planet_x = getattr(self, "_banner_planet_x", None)
        if planet_x is None:
            return
        bob = 1.6 * math.sin(self._star_phase * 0.20)
        try:
            self.world_banner.coords(item, planet_x, banner_h / 2 + bob)
        except tk.TclError:  # pragma: no cover - okno już zamknięte
            pass

    def _build_arena(self) -> None:
        arena = tk.Frame(self.root, bg=ARENA_BOTTOM, highlightthickness=0, bd=0)
        arena.place(x=0, y=0, width=450, height=600)
        arena.grid_columnconfigure(0, weight=1)
        arena.grid_rowconfigure(5, weight=1)
        self._arena = arena

        # Tk nie rysuje gradientów: płyta to prerenderowany obraz pod widgetami,
        # a tła etykiet dostają kolor gradientu na swojej wysokości
        # (_tint_arena), więc panel czyta się jak jedna, miękko oświetlona płyta.
        self._arena_plate = tk.Canvas(arena, bg=ARENA_BOTTOM, highlightthickness=0, bd=0)
        self._arena_plate.place(x=0, y=0, relwidth=1, relheight=1)
        self._arena_plate_art: tk.PhotoImage | None = None
        self._arena_plate_item = self._arena_plate.create_image(0, 0, anchor="nw")
        self._arena_plate_size: tuple[int, int] | None = None

        self.world_banner = tk.Canvas(
            arena, width=430, height=120, bg=PANEL, highlightthickness=0, bd=0, cursor="hand2"
        )
        self.world_banner.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 6))
        self.world_banner.bind("<Button-1>", lambda _event: self._select_tab("worlds"))
        self._banner_planet_art: tk.PhotoImage | None = None
        self._banner_planet_item: int | None = None
        self._paint_banner()

        # Nazwa, kapsuła dochodu i opis na jednym płótnie: trzy luźne etykiety
        # bez oprawy nie tworzyły hierarchii, a chip był płaskim prostokątem.
        self._planet_art: tk.PhotoImage | None = None
        self._planet_world: str | None = None
        self.world_header = ui_rows.WorldHeader(arena, bg=PANEL)
        self.world_header.grid(row=1, column=0, sticky="ew", padx=16, pady=(2, 0))

        # Liczba, jednostka i tempa na jednym płótnie: trzy etykiety Tk stały
        # na płycie bez oprawy i nie tworzyły żadnej hierarchii.
        self.coins_display = ui_rows.CoinDisplay(arena, bg=PANEL)
        self.coins_display.grid(row=3, column=0, sticky="ew", padx=10, pady=(6, 0))
        self.coins_display.set_rate("+0 / s", tr("klik +1", "click +1"))

        self.coin = CoinButton(
            arena,
            size=206,
            on_click=self._on_coin_click,
            world=self.state.world_info(),
            animations=bool(self.state.settings.get("animations", True)),
        )
        self.coin.grid(row=5, column=0, pady=(2, 0))
        self.golden_coin = GoldenCoin(arena, self._collect_golden)

        actions = tk.Frame(arena, bg=PANEL)
        actions.grid(row=6, column=0, sticky="ew", padx=16, pady=(4, 4))
        actions.grid_columnconfigure(0, weight=1)
        actions.grid_columnconfigure(1, weight=1)

        self.boost_button = PillButton(
            actions,
            tr(f"Szał ×{int(BOOST_MULTIPLIER)}", f"Frenzy ×{int(BOOST_MULTIPLIER)}"),
            self.activate_boost,
            variant="primary",
            height=44,
            font_size=12,
            bg=PANEL,
        )
        self.boost_button.grid(row=0, column=0, sticky="ew", padx=(0, 6))

        self.prestige_button = PillButton(
            actions,
            "Rebirth",
            self.prestige,
            variant="ghost",
            height=44,
            font_size=12,
            text_color=TEXT,
            bg=PANEL,
        )
        self.prestige_button.grid(row=0, column=1, sticky="ew", padx=(6, 0))

        self.prestige_bar = ui_rows.MeterBar(actions, height=8, bg=PANEL)
        self.prestige_bar.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(9, 4))

        self.prestige_hint = ui_rows.HintLine(actions, bg=PANEL)
        self.prestige_hint.grid(row=2, column=0, columnspan=2, sticky="ew")

        # pasek "Zapisywanie postępu na koncie…" - pojawia się tylko na czas zapisu
        self.save_status = ui_rows.HintLine(actions, bg=PANEL, color=GOLD_SOFT)
        self.save_status.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(4, 0))

        self.daily_button = PillButton(
            actions,
            tr("Nagroda dzienna", "Daily reward"),
            self._claim_daily,
            variant="ghost",
            height=36,
            font_size=11,
            text_color=GOLD_SOFT,
            bg=PANEL,
        )
        self.daily_button.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(6, 0))

        # onboarding: krótka lista kroków na pierwsze minuty gry
        self.guide_card = ui_rows.HintCard(
            arena,
            tr("Pomiń", "Skip"),
            self._skip_onboarding,
            accent=GOLD_SOFT,
            bg=CHIP_BG,
        )
        self.guide_card.grid(row=7, column=0, sticky="ew", padx=16, pady=(4, 0))
        self.guide_card.grid_remove()

        # karta "Cel dnia / co dalej" - jedna podpowiedź, co ruszyć dalej
        self.goal_card = ui_rows.HintCard(
            arena,
            tr("Przejdź", "Go"),
            self._go_goal,
            accent=GOLD,
            bg=CHIP_BG,
        )
        self.goal_card.grid(row=7, column=0, sticky="ew", padx=16, pady=(4, 0))
        self.goal_card.grid_remove()
        self._goal_text = ""
        self._goal_visible = False

        self.toast_chip = ui_rows.ToastChip(arena, bg=PANEL, color=GOLD_SOFT)
        self.toast_chip.grid(row=8, column=0, pady=(0, 6))

        # rebirth i nowe osiągnięcia dostają mocniejszy moment niż toast
        self.celebration = ui_rows.CelebrationCard(arena, anim=self.animator, bg=PANEL)
        self.celebration.grid(row=9, column=0, pady=(0, 4))
        self.celebration.grid_remove()

    def _button(
        self, parent: tk.Misc, text: str, command: Callable[[], None], fg: str = GOLD
    ) -> ui_rows.PillButton:
        """Przycisk okien: prerenderowana pigułka zamiast domyślnego widżetu Tk."""
        color = None if fg == GOLD else fg
        variant = "primary" if fg == GOLD else "ghost"
        try:
            background = str(parent.cget("bg"))
        except tk.TclError:  # pragma: no cover - rodzic bez tła
            background = PANEL
        return ui_rows.PillButton(
            parent,
            text,
            command,
            variant=variant,
            height=34,
            font_size=10,
            bg=background,
            text_color=color,
        )

    def _dialog_entry(self, parent: tk.Misc, caption: str, show: str = "") -> tk.Entry:
        """Pole okna dialogowego: podpis nad polem, obwódka jak w kartach Ustawień."""
        tk.Label(parent, text=caption, font=ui_font(9, "bold"), fg=TEXT_DIM).pack(anchor="w")
        entry = tk.Entry(
            parent,
            font=ui_font(10),
            fg=TEXT,
            bg=CHIP_BG,
            insertbackground=TEXT,
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=LINE,
            show=show,
            width=34,
        )
        entry.pack(fill="x", ipady=5, pady=(3, 10))
        return entry

    def _build_shop(self) -> None:
        shop = tk.Frame(self.root, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        shop.place(x=0, y=0, width=600, height=600)
        shop.grid_columnconfigure(0, weight=1)
        shop.grid_rowconfigure(2, weight=1)
        self._shop = shop

        head = tk.Frame(shop, bg=PANEL)
        head.grid(row=0, column=0, sticky="ew", padx=10, pady=(8, 2))

        titles = self._tab_titles()
        for key, title in titles:
            button = TabButton(head, key, title, lambda k=key: self._select_tab(k))
            button.pack(side="left", padx=(0, 2), pady=(2, 0))
            self.tab_buttons[key] = button

        self.tab_underline = tk.Canvas(
            shop, height=3, bg=PANEL, highlightthickness=0, bd=0
        )
        self.tab_underline.grid(row=1, column=0, sticky="ew", padx=10)
        # gradientowy pasek: obrazek sunie zamiast prostokąta z płaskim złotem
        self._underline_item = self.tab_underline.create_image(0, 0, anchor="nw")
        self._underline_art: tk.PhotoImage | None = None
        self._underline_px = 0

        container = tk.Frame(shop, bg=PANEL)
        container.grid(row=2, column=0, sticky="nsew")
        container.grid_rowconfigure(0, weight=1)
        container.grid_columnconfigure(0, weight=1)

        for key, _title in titles:
            frame = tk.Frame(container, bg=PANEL)
            frame.grid(row=0, column=0, sticky="nsew")
            self.tabs[key] = frame

        # ciężkie zakładki budują się przy pierwszym otwarciu — start gry nie
        # tworzy setek niewidocznych widgetów ani nie pyta o ranking
        self._tab_builders = {
            "upgrades": self._build_upgrades_tab,
            "worlds": self._build_worlds_tab,
            "quests": self._build_quests_tab,
            "achievements": self._build_achievements_tab,
            "players": self._build_players_tab,
            "stats": self._build_stats_tab,
            "settings": self._build_settings_tab,
        }
        self._tabs_built: set[str] = set()
        self._ensure_tab_built("upgrades")

    def _ensure_tab_built(self, key: str) -> None:
        """Buduje zawartość zakładki raz, dopiero gdy jest naprawdę potrzebna."""
        if key in getattr(self, "_tabs_built", set()):
            return
        builder = getattr(self, "_tab_builders", {}).get(key)
        tab = self.tabs.get(key)
        if builder is None or tab is None:
            return
        self._tabs_built.add(key)
        builder(tab)

    def _scroll_panel(self, tab: tk.Frame, summary: tk.Label | None = None) -> ScrollFrame:
        tab.grid_columnconfigure(0, weight=1)
        tab.grid_rowconfigure(1, weight=1)
        if summary is not None:
            summary.grid(row=0, column=0, sticky="w", padx=16, pady=(4, 6))
        scroll = ScrollFrame(tab, bg=PANEL)
        scroll.grid(row=1, column=0, sticky="nsew", padx=(8, 6), pady=(0, 10))
        return scroll

    def _build_upgrades_tab(self, tab: tk.Frame) -> None:
        tab.grid_columnconfigure(0, weight=1)
        tab.grid_rowconfigure(1, weight=1)

        modebar = tk.Frame(tab, bg=PANEL)
        modebar.grid(row=0, column=0, sticky="w", padx=16, pady=(4, 8))

        tk.Label(modebar, text=tr("Kup:", "Buy:"), font=ui_font(9), fg=MUTED, bg=PANEL).grid(
            row=0, column=0, padx=(0, 8)
        )

        group = tk.Frame(modebar, bg=PANEL)
        group.grid(row=0, column=1, sticky="w")

        self.mode_buttons: dict[int | None, PillButton] = {}
        for mode, label in ((1, "×1"), (10, "×10"), (None, "Max")):
            button = PillButton(
                group,
                label,
                lambda m=mode: self.set_buy_mode(m),
                variant="chip",
                height=26,
                font_size=11,
                pad_x=13,
                bg=PANEL,
            )
            button.pack(side="left", padx=(0, 4))
            self.mode_buttons[mode] = button

        scroll = ScrollFrame(tab, bg=PANEL)
        scroll.grid(row=1, column=0, sticky="nsew", padx=(8, 6), pady=(0, 10))

        self.buy_all_button = PillButton(
            modebar,
            tr("Kup na co stać", "Buy what you can"),
            self._buy_affordable,
            variant="chip",
            height=28,
            font_size=11,
            pad_x=12,
            icon_name="coin",
            bg=PANEL,
        )
        self.buy_all_button.grid(row=0, column=2, padx=(14, 0), sticky="w")

        for index, upgrade in enumerate(UPGRADES):
            row = UpgradeRow(scroll.inner, self, upgrade)
            row.grid(row=index, column=0, sticky="ew", pady=3, padx=(6, 10))
            self.rows[upgrade.id] = row

    def _build_worlds_tab(self, tab: tk.Frame) -> None:
        self.world_summary = tk.Label(
            tab, text="", font=ui_font(9), fg=MUTED, bg=PANEL, anchor="w"
        )
        scroll = self._scroll_panel(tab, self.world_summary)
        PillButton(
            tab,
            tr("Sklep prestiżu", "Prestige shop"),
            self._open_perks,
            variant="chip",
            height=28,
            font_size=11,
            icon_name="star",
            bg=PANEL,
        ).place(relx=1.0, y=4, anchor="ne", x=-16)

        for index, world in enumerate(WORLDS):
            card = WorldCard(
                scroll.inner,
                self,
                world,
                scaled_image(
                    f"planet_{world.id}.png", width=max(1, round(64 * UI_SCALE))
                ),
            )
            card.grid(row=index, column=0, sticky="ew", pady=4, padx=(2, 4))
            self.world_rows[world.id] = card

    def _daily_as_quest(self, quest: DailyQuest) -> Quest:
        """Quest dzienny w formie wiersza tej samej listy co kamienie milowe."""
        return Quest(
            quest.id,
            quest.name,
            quest.desc,
            quest.target,
            int(self.state.daily_reward(quest)),
            lambda _state: 0.0,
            en=quest.en,
            en_desc=quest.en_desc,
        )

    def _event_as_quest(self, spec: dict) -> DailyQuest:
        """Quest z wydarzenia w formie wiersza tej samej listy co questy dnia."""
        return DailyQuest(
            str(spec.get("id") or "event"),
            str(spec.get("name") or tr("Quest eventowy", "Event quest")),
            str(spec.get("desc") or ""),
            str(spec.get("stat") or "clicks"),
            float(spec.get("target") or 0),
            float(spec.get("minutes") or 5),
        )

    def _rebuild_daily_rows(self) -> None:
        """Buduje sekcję "na dziś" — pula zmienia się o północy."""
        box = self._daily_box
        if box is None:
            return
        for child in box.winfo_children():
            child.destroy()
        self.daily_rows = {}
        entries: list[tuple[DailyQuest, bool]] = [(q, False) for q in self.state.active_daily_quests()]
        if self.state.event_quest:
            entries.append((self._event_as_quest(self.state.event_quest), False))
        entries.append((WEEKLY_QUEST, True))
        for index, (quest, weekly) in enumerate(entries):
            card = QuestCard(
                box,
                self._daily_as_quest(quest),
                icon_name="trophy" if weekly else "target",
            )
            card.grid(row=index, column=0, sticky="ew", pady=3, padx=(2, 4))
            self.daily_rows[quest.id] = card
        self._quest_day = self.state.quest_day
        if self.daily_header is not None:
            set_text(
                self.daily_header,
                tr(
                    f"Na dziś — {len(self.state.daily_done)} z {len(self.state.daily_picks)} gotowe,"
                    " nowa pula po północy",
                    f"Today — {len(self.state.daily_done)} of {len(self.state.daily_picks)} done,"
                    " a new set after midnight",
                ),
            )

    def _build_quests_tab(self, tab: tk.Frame) -> None:
        tab.grid_columnconfigure(0, weight=1)
        tab.grid_rowconfigure(1, weight=1)

        self.quest_summary = tk.Label(
            tab, text="", font=ui_font(9), fg=MUTED, bg=PANEL, anchor="w"
        )
        self.quest_summary.grid(row=0, column=0, sticky="w", padx=16, pady=(4, 6))

        scroll = ScrollFrame(tab, bg=PANEL)
        scroll.grid(row=1, column=0, sticky="nsew", padx=(8, 6), pady=(0, 10))
        inner = scroll.inner
        inner.grid_columnconfigure(0, weight=1)

        self.daily_header = tk.Label(
            inner, text="", font=ui_font(10, "bold"), fg=GOLD_SOFT, bg=PANEL, anchor="w"
        )
        self.daily_header.grid(row=0, column=0, sticky="w", padx=8, pady=(6, 2))

        self._daily_box = tk.Frame(inner, bg=PANEL)
        self._daily_box.grid(row=1, column=0, sticky="ew")
        self._daily_box.grid_columnconfigure(0, weight=1)
        self._rebuild_daily_rows()

        tk.Label(
            inner, text=tr("Kamienie milowe", "Milestones"),
            font=ui_font(10, "bold"), fg=GOLD_SOFT, bg=PANEL, anchor="w",
        ).grid(row=2, column=0, sticky="w", padx=8, pady=(14, 2))

        for index, quest in enumerate(QUESTS):
            card = QuestCard(inner, quest)
            card.grid(row=index + 3, column=0, sticky="ew", pady=4, padx=(2, 4))
            self.quest_rows[quest.id] = card

    def _build_achievements_tab(self, tab: tk.Frame) -> None:
        self.ach_summary = tk.Label(
            tab, text="", font=ui_font(9), fg=MUTED, bg=PANEL, anchor="w"
        )
        scroll = self._scroll_panel(tab, self.ach_summary)

        bonus = f"+{int(ACHIEVEMENT_BONUS * 100)}%"
        for index, achievement in enumerate(ACHIEVEMENTS):
            card = AchievementCard(scroll.inner, achievement, bonus)
            card.grid(row=index, column=0, sticky="ew", pady=4, padx=(2, 4))
            self.achievement_rows[achievement.id] = card

    def _build_stats_tab(self, tab: tk.Frame) -> None:
        """Siatka kafli na tych samych powierzchniach co karty list."""
        specs = (
            ("world", tr("Świat", "World"), "planet"),
            ("run", tr("Zebrano w tym życiu", "Earned this life"), "coin"),
            ("total", tr("Zebrano łącznie", "Earned in total"), "bank"),
            ("clicks", tr("Kliknięcia", "Clicks"), "target"),
            ("income", tr("Dochód", "Income"), "chart"),
            ("click", tr("Za kliknięcie", "Per click"), "bolt"),
            ("mult", tr("Mnożnik globalny", "Global multiplier"), "gear"),
            ("prestige", tr("Punkty prestiżu", "Rebirth points"), "star"),
            ("ach", tr("Osiągnięcia", "Achievements"), "trophy"),
            ("quests", tr("Questy", "Quests"), "scroll"),
            ("purchases", tr("Kupione ulepszenia", "Upgrades bought"), "check"),
            ("time", tr("Czas gry", "Playtime"), "hourglass"),
        )

        for column in (0, 1):
            tab.grid_columnconfigure(column, weight=1, uniform="stats")
        for index, (key, label, icon) in enumerate(specs):
            card = StatCard(tab, label, icon)
            card.grid(
                row=index // 2,
                column=index % 2,
                sticky="nsew",
                padx=(16, 6) if index % 2 == 0 else (6, 16),
                pady=(14, 5) if index < 2 else 5,
            )
            self.stat_cards[key] = card

    # --- gracze: profil i ranking ---

    def _segment(self, parent: tk.Misc, text: str, command: Callable[[], None]) -> PillButton:
        """Przełącznik w zakładce Gracze: ten sam chip co tryby w liście ulepszeń."""
        return PillButton(
            parent,
            text,
            command,
            variant="chip",
            height=28,
            font_size=11,
            pad_x=14,
            bg=PANEL,
        )

    def _build_players_tab(self, tab: tk.Frame) -> None:
        tab.grid_columnconfigure(0, weight=1)
        tab.grid_rowconfigure(1, weight=1)

        bar = tk.Frame(tab, bg=PANEL)
        bar.grid(row=0, column=0, sticky="ew", padx=14, pady=(6, 2))
        for key, label in (
            ("profile", tr("Mój profil", "My profile")),
            ("board", tr("Ranking", "Leaderboard")),
        ):
            button = self._segment(bar, label, lambda k=key: self._show_players(k))
            button.pack(side="left", padx=(0, 6))
            self.players_buttons[key] = button
        self.players_note = tk.Label(
            bar, text="", font=ui_font(8), fg=MUTED, bg=PANEL, anchor="e"
        )
        self.players_note.pack(side="right")

        body = tk.Frame(tab, bg=PANEL)
        body.grid(row=1, column=0, sticky="nsew")
        body.grid_rowconfigure(0, weight=1)
        body.grid_columnconfigure(0, weight=1)
        self.profile_view = tk.Frame(body, bg=PANEL)
        self.board_view = tk.Frame(body, bg=PANEL)
        for view in (self.profile_view, self.board_view):
            view.grid(row=0, column=0, sticky="nsew")
        self._build_profile_view(self.profile_view)
        self._build_board_view(self.board_view)
        self._show_players("profile")

    def _build_profile_view(self, parent: tk.Frame) -> None:
        parent.grid_columnconfigure(0, weight=1)
        parent.grid_rowconfigure(1, weight=1)

        # nagłówek profilu: prerenderowana karta z portretem, nazwą i odznakami
        self.profile_header = ui_rows.ProfileHeader(
            parent, tr("Kosmetyki", "Cosmetics"), self._open_cosmetics, bg=PANEL
        )
        self.profile_header.grid(row=0, column=0, sticky="ew", padx=16, pady=(6, 6))
        # portret z animowanym tłem i nakładką (kosmetyki z gemów)
        self.avatar_canvas = self.profile_header.avatar
        self._avatar_bg_item = self.avatar_canvas.create_image(48, 48, anchor="center")
        self._avatar_aura_item = self.avatar_canvas.create_image(48, 48, anchor="center")
        self._avatar_face_item = self.avatar_canvas.create_image(48, 48, anchor="center")
        self._avatar_pet_item = self.avatar_canvas.create_image(48, 48, anchor="center")
        self._avatar_held_item = self.avatar_canvas.create_image(48, 48, anchor="center")
        self._avatar_top_item = self.avatar_canvas.create_image(48, 48, anchor="center")
        self._avatar_frames: list[tk.PhotoImage] = []
        self._avatar_phase = 0
        self._avatar_job = None
        self._paint_avatar()
        self.profile_header.set_name(
            tr("Grasz bez konta", "Playing without an account")
        )

        scroll = ScrollFrame(parent, bg=PANEL)
        scroll.grid(row=1, column=0, sticky="nsew", padx=(8, 4), pady=(0, 4))
        box = scroll.inner
        for column in (0, 1):
            box.grid_columnconfigure(column, weight=1, uniform="profile")

        specs = (
            ("coins", tr("Monety", "Coins"), "coin"),
            ("gems", tr("Gemy", "Gems"), "star"),
            ("rebirths", tr("Rebirthy", "Rebirths"), "flame"),
            ("rank", tr("Pozycja w rankingu", "Leaderboard position"), "trophy"),
            ("clicks", tr("Kliknięcia", "Clicks"), "target"),
            ("time", tr("Czas gry", "Playtime"), "hourglass"),
            ("worlds", tr("Światy", "Worlds"), "planet"),
            ("ach", tr("Osiągnięcia", "Achievements"), "check"),
        )
        for index, (key, label, icon) in enumerate(specs):
            card = StatCard(box, label, icon)
            card.grid(
                row=index // 2,
                column=index % 2,
                sticky="nsew",
                padx=(14, 5) if index % 2 == 0 else (5, 14),
                pady=4,
            )
            self.profile_cards[key] = card

        self.profile_note = tk.Label(
            box, text="", font=ui_font(8), fg="#5c6784", bg=PANEL, anchor="w",
            wraplength=380, justify="left",
        )
        self.profile_note.grid(
            row=len(specs) // 2, column=0, columnspan=2, sticky="w", padx=14, pady=(10, 8)
        )

        self._render_profile(None, None)

    def _build_board_view(self, parent: tk.Frame) -> None:
        parent.grid_columnconfigure(0, weight=1)
        parent.grid_rowconfigure(1, weight=1)

        bar = tk.Frame(parent, bg=PANEL)
        bar.grid(row=0, column=0, sticky="ew", padx=14, pady=(0, 4))
        for key, label in (
            ("coins", tr("Monety", "Coins")),
            ("rebirths", tr("Rebirthy", "Rebirths")),
        ):
            button = self._segment(bar, label, lambda k=key: self._set_board_sort(k))
            button.pack(side="left", padx=(0, 6))
            self.board_sort_buttons[key] = button
        self.board_stamp = tk.Label(
            bar, text="", font=ui_font(8), fg=MUTED, bg=PANEL, anchor="e"
        )
        self.board_stamp.pack(side="right")

        scroll = ScrollFrame(parent, bg=PANEL)
        scroll.grid(row=1, column=0, sticky="nsew", padx=(8, 4))
        self.board_rows = scroll.inner
        self.board_rows.grid_columnconfigure(0, weight=1)

        self.board_me = tk.Label(
            parent, text="", font=ui_font(9, "bold"), fg=GOLD_SOFT, bg=PANEL, anchor="w"
        )
        self.board_me.grid(row=2, column=0, sticky="ew", padx=16, pady=(4, 8))
        self._update_segments()

    def _update_segments(self) -> None:
        """Aktywny przełącznik jest złoty — jak aktywny tryb zakupu w ulepszeniach."""
        for key, button in self.players_buttons.items():
            button.set_active(key == self._players_view)
        for key, button in self.board_sort_buttons.items():
            button.set_active(key == self._board_sort)

    def _show_players(self, key: str) -> None:
        self._players_view = key
        if key == "profile":
            self._paint_avatar()
            self.profile_view.tkraise()
        else:
            self.board_view.tkraise()
        self._update_segments()
        self._refresh_players(force=True)

    def _set_board_sort(self, sort: str) -> None:
        if sort == self._board_sort:
            return
        self._board_sort = sort
        self._update_segments()
        self._refresh_players(force=True)

    def _refresh_players(self, force: bool = False) -> None:
        if self._players_busy:
            return
        if not force and time.time() - self._players_fetched < 55:
            return
        self._players_busy = True
        self._players_sort = self._board_sort
        name = str(self.state.account.get("name") or "")
        self._players_name = name
        threading.Thread(
            target=self._players_worker, args=(self._board_sort, name), daemon=True
        ).start()

    def _players_worker(self, sort: str, name: str) -> None:
        try:
            board = account_leaderboard(sort, name)
            profile = account_profile(name) if name else None
            self._players_result = ("ok", (board, profile))
        except AccountError as exc:
            self._players_result = ("error", str(exc))
        except Exception:  # noqa: BLE001 - wątek nie może umrzeć po cichu i zamrozić zakładki
            self._players_result = (
                "error",
                tr("Nie udało się pobrać rankingu", "Could not load the leaderboard"),
            )

    def _open_other_profile(self, display: str) -> None:
        if self._profile_busy or not display:
            return
        self._profile_busy = True
        threading.Thread(target=self._profile_worker, args=(display,), daemon=True).start()

    def _profile_worker(self, display: str) -> None:
        try:
            self._profile_other = ("ok", account_profile(display))
        except AccountError as exc:
            self._profile_other = ("error", str(exc))
        except Exception:  # noqa: BLE001
            self._profile_other = (
                "error",
                tr("Nie udało się pobrać profilu", "Could not load the profile"),
            )

    def _poll_players(self) -> None:
        if self._players_result is not None:
            kind, payload = self._players_result
            self._players_result = None
            self._players_busy = False
            self._players_fetched = time.time()
            if kind == "ok":
                board, profile = payload  # type: ignore[misc]
                if not isinstance(board, dict):
                    board = {}
                self._board_data = board
                self._render_board(board)
                if not self._profile_busy:
                    self._render_profile(profile if isinstance(profile, dict) else None, board)
                # po zalogowaniu/wylogowaniu dane trzeba pobrać jeszcze raz
                if self._players_name != str(self.state.account.get("name") or ""):
                    self._players_fetched = 0.0
                    self._refresh_players(force=True)
                elif str(board.get("sort") or "") != self._board_sort:
                    # gracz zdążył przełączyć sortowanie, zanim przyszły dane
                    self._players_fetched = 0.0
                    self._refresh_players(force=True)
            else:
                self.board_stamp.configure(text=str(payload)[:64])
        if self._profile_other is not None:
            kind, payload = self._profile_other
            self._profile_other = None
            self._profile_busy = False
            if kind == "ok":
                self._render_profile(payload, self._board_data, other=True)
                self._players_view = "profile"
                self.profile_view.tkraise()
                self._update_segments()
            else:
                self._toast(str(payload))

    @staticmethod
    def _playtime_text(seconds: float) -> str:
        total = int(max(0.0, seconds))
        hours, minutes = divmod(total // 60, 60)
        if hours >= 24:
            days, hours = divmod(hours, 24)
            return f"{days} d {hours} h"
        if hours:
            return f"{hours} h {minutes} min"
        return f"{minutes} min"

    def _render_profile(self, profile: dict | None, board: dict | None, other: bool = False) -> None:
        if profile is None:
            local = self.state
            data = {
                "display": str(self.state.account.get("name") or "")
                or tr("Grasz bez konta", "Playing without an account"),
                "coins": local.coins,
                "rebirths": local.prestige,
                "badges": [],
                "stats": {
                    "clicks": local.clicks,
                    "playtime": local.playtime,
                    "worlds": len(local.worlds),
                    "achievements": len(local.achievements),
                },
                "created": 0,
            }
        else:
            data = profile if isinstance(profile, dict) else {}
        stats = data.get("stats") if isinstance(data.get("stats"), dict) else {}
        display = str(data.get("display") or tr("Gracz", "Player"))
        self.profile_header.set_name(display)
        if other:
            self._paint_avatar(data.get("look") if isinstance(data.get("look"), dict) else {})
        else:
            self._paint_avatar()
        when = when_text(as_number(data.get("created")), "%d.%m.%Y")
        self.profile_header.set_note(
            (
                tr(f"Konto od {when}", f"Account since {when}")
                if when
                else tr("Bez konta — postęp nie jest zapisywany", "No account — progress is not saved")
            )
            + (tr(" · profil innego gracza", " · another player's profile") if other else "")
        )

        owned = set(data.get("badges") or [])
        chips = []
        for badge in BADGE_ORDER:
            if badge in owned:
                name, glyph, fill, color, edge = BADGES[badge]
                chips.append((f"{glyph} {name}", fill, color, edge))
        self.profile_header.set_badges(chips, tr("brak odznak", "no badges"))

        board = board if isinstance(board, dict) else {}
        me = board.get("me")
        rank = "-"
        if isinstance(me, dict) and not other and str(me.get("name") or "") == display:
            position = int(as_number(me.get("rank")))
            # mianownik to liczba wszystkich graczy, nie tylko tych w pierwszej setce
            total = int(as_number(board.get("total"))) or len(board.get("players") or [])
            if position > 0:
                rank = f"{position} / {total}" if total else str(position)
        cards = self.profile_cards
        cards["coins"].set_value(fmt(as_number(data.get("coins"))))
        if other:
            other_gems = as_number(data.get("gems"), -1)
            cards["gems"].set_value(f"✦ {fmt(other_gems)}" if other_gems >= 0 else "—")
        else:
            cards["gems"].set_value(f"✦ {fmt(self.state.gems)}")
        cards["rebirths"].set_value(str(int(as_number(data.get("rebirths")))))
        cards["rank"].set_value(rank)
        cards["clicks"].set_value(fmt(as_number(stats.get("clicks"))))
        cards["time"].set_value(self._playtime_text(as_number(stats.get("playtime"))))
        cards["worlds"].set_value(str(int(as_number(stats.get("worlds")))))
        cards["ach"].set_value(str(int(as_number(stats.get("achievements")))))

        if other:
            note = tr(
                "Kliknij «Mój profil», żeby wrócić do siebie. Profil pokazuje dane z ostatniego zapisu na koncie.",
                "Click «My profile» to go back. The profile shows data from the last save on the account.",
            )
        elif profile is None:
            note = tr(
                "Zaloguj się, żeby profil i odznaki były widoczne dla innych graczy. "
                "Kosmetyki za gemy kupisz przyciskiem «Kosmetyki».",
                "Log in so your profile and badges are visible to other players. "
                "Buy gem cosmetics with the «Cosmetics» button.",
            )
        else:
            note = tr(
                "Profil aktualizuje się przy każdym zapisie postępu na konto. "
                "Kosmetyki za gemy kupisz przyciskiem «Kosmetyki».",
                "The profile updates every time progress is saved to the account. "
                "Buy gem cosmetics with the «Cosmetics» button.",
            )
        self.profile_note.configure(text=note)

    # --- portret i kosmetyki ---

    def _cosmetic_art(self, name: str, shrink: int = 2) -> tk.PhotoImage | None:
        """PNG kosmetyku w rozmiarze do pokazania (raz wczytany, potem z cache)."""
        cache = getattr(self, "_cosmetic_cache", None)
        if cache is None:
            cache = {}
            self._cosmetic_cache = cache
        key = (name, shrink)
        if key not in cache:
            art = scaled_image(name, shrink)
            cache[key] = art
        return cache[key]

    def _avatar_frame_names(self, bg_id: str) -> list[str]:
        item = COSMETIC_BY_ID.get(bg_id)
        if item is not None and item.kind == "bg":
            return [f"avatar_bg_{bg_id}_{index}.png" for index in range(AVATAR_BG_FRAMES)]
        return ["avatar_bg_default.png"]

    def _compose_avatar(
        self, canvas: tk.Canvas, size: int, bg_id: str, avatar_id: str, overlay_id: str,
        held_id: str = "", aura_id: str = "", pet_id: str = "",
    ) -> list[tk.PhotoImage]:
        """Rysuje portret (tło + aura + twarz + maskotka + przedmiot + nakładka)."""
        arts: list[tk.PhotoImage] = []
        center = size / 2
        shrink = max(1, round(192 / max(size, 1)))
        frames = [
            self._cosmetic_art(name, shrink) for name in self._avatar_frame_names(bg_id)
        ]
        frames = [art for art in frames if art is not None]
        if frames:
            canvas.create_image(center, center, image=frames[0], anchor="center")
            arts.append(frames[0])
        if aura_id:
            aura = self._cosmetic_art(f"aura_{aura_id}.png", shrink)
            if aura is not None:
                canvas.create_image(center, center, image=aura, anchor="center")
                arts.append(aura)
        face = self._cosmetic_art(f"avatar_{avatar_id}.png", shrink)
        if face is not None:
            canvas.create_image(center, center, image=face, anchor="center")
            arts.append(face)
        if pet_id:
            pet = self._cosmetic_art(f"pet_{pet_id}.png", shrink)
            if pet is not None:
                canvas.create_image(center, center, image=pet, anchor="center")
                arts.append(pet)
        if held_id:
            held = self._cosmetic_art(f"held_{held_id}.png", shrink)
            if held is not None:
                canvas.create_image(center, center, image=held, anchor="center")
                arts.append(held)
        if overlay_id:
            top = self._cosmetic_art(f"overlay_{overlay_id}.png", shrink)
            if top is not None:
                canvas.create_image(center, center, image=top, anchor="center")
                arts.append(top)
        return arts

    def _paint_avatar(self, look: dict | None = None) -> None:
        """Odświeża portret w profilu; `look` pokazuje wygląd innego gracza."""
        canvas = getattr(self, "avatar_canvas", None)
        if canvas is None:
            return
        try:
            if not canvas.winfo_exists():
                return
        except tk.TclError:
            return
        source = look if isinstance(look, dict) else self.state.look

        def pick(kind: str, value: object) -> str:
            item = COSMETIC_BY_ID.get(str(value or ""))
            return item.id if item is not None and item.kind == kind else ""

        avatar_id = pick("avatar", source.get("avatar")) or DEFAULT_AVATAR
        overlay_id = pick("overlay", source.get("overlay"))
        held_id = pick("held", source.get("held"))
        aura_id = pick("aura", source.get("aura"))
        pet_id = pick("pet", source.get("pet"))
        bg_id = pick("bg", source.get("bg"))
        self._avatar_frames = [
            art
            for art in (self._cosmetic_art(name) for name in self._avatar_frame_names(bg_id))
            if art is not None
        ]
        self._avatar_face = self._cosmetic_art(f"avatar_{avatar_id}.png")
        self._avatar_aura = (
            self._cosmetic_art(f"aura_{aura_id}.png") if aura_id else None
        )
        self._avatar_pet = (
            self._cosmetic_art(f"pet_{pet_id}.png") if pet_id else None
        )
        self._avatar_held = (
            self._cosmetic_art(f"held_{held_id}.png") if held_id else None
        )
        self._avatar_top = (
            self._cosmetic_art(f"overlay_{overlay_id}.png") if overlay_id else None
        )
        if self._avatar_frames:
            self._avatar_phase = min(self._avatar_phase, len(self._avatar_frames) - 1)
            canvas.itemconfigure(self._avatar_bg_item, image=self._avatar_frames[self._avatar_phase])
        canvas.itemconfigure(
            self._avatar_aura_item, image=self._avatar_aura if self._avatar_aura is not None else ""
        )
        if self._avatar_face is not None:
            canvas.itemconfigure(self._avatar_face_item, image=self._avatar_face)
        canvas.itemconfigure(
            self._avatar_pet_item, image=self._avatar_pet if self._avatar_pet is not None else ""
        )
        canvas.itemconfigure(
            self._avatar_held_item, image=self._avatar_held if self._avatar_held is not None else ""
        )
        canvas.itemconfigure(
            self._avatar_top_item, image=self._avatar_top if self._avatar_top is not None else ""
        )

    def _avatar_step(self, _dt: float) -> bool:
        """Klatki tła awatara; pauza, gdy nikt nie patrzy na profil."""
        canvas = getattr(self, "avatar_canvas", None)
        if canvas is None:
            return True
        try:
            if not canvas.winfo_exists():
                return True
        except tk.TclError:
            return True
        animated = bool(self.state.settings.get("animations", True))
        frames = getattr(self, "_avatar_frames", [])
        if (
            animated
            and len(frames) > 1
            and getattr(self, "_current_tab", "") == "players"
            and self._players_view == "profile"
        ):
            try:
                self._avatar_phase = (self._avatar_phase + 1) % len(frames)
                canvas.itemconfigure(self._avatar_bg_item, image=frames[self._avatar_phase])
            except tk.TclError:
                return True
        return True

    def _open_cosmetics(self) -> None:
        """Sklep kosmetyków za gemy: portrety, nakładki i animowane tła."""
        window = tk.Toplevel(self.root)
        window.title(tr("Kosmetyki", "Cosmetics"))
        window.configure(bg=PANEL)
        window.transient(self.root)
        window.geometry("806x646")
        window.minsize(680, 520)
        tk.Frame(window, bg=GOLD, height=3).pack(fill="x")

        body = tk.Frame(window, bg=PANEL)
        body.pack(padx=18, pady=(12, 14), fill="both", expand=True)
        # siatka: nagłówek i nota mają stałą wysokość, lista bierze resztę,
        # a pasek zakładek z „Zamknij” ma własny, nieprzezroczysty wiersz
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(2, weight=1)

        header = ui_rows.DialogHeader(
            body,
            tr("Sklep kosmetyczny", "Cosmetics shop"),
            tr(
                "Gemy zdobywasz za rebirthy (1 za punkt prestiżu), osiągnięcia (+2) "
                "i złote monety (+1). Kupione przedmioty zostają na stałe.",
                "Earn gems from rebirths (1 per rebirth point), achievements (+2) "
                "and golden coins (+1). Bought items are yours forever.",
            ),
            "gift",
            accent=GOLD,
            chip=f"✦ {fmt(self.state.gems)}",
        )
        header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))

        scroll = ScrollFrame(body, bg=PANEL)
        scroll.grid(row=2, column=0, sticky="nsew")
        grid = scroll.inner
        grid.grid_columnconfigure(0, weight=1)

        cards: list[tuple[Cosmetic, ui_rows.CosmeticCard]] = []
        view = {"tab": "shop"}

        def switch(tab: str) -> None:
            if view["tab"] == tab:
                return
            view["tab"] = tab
            render()

        # kreska oddziela listę od stopki — pod paskiem nic nie prześwituje
        tk.Frame(body, bg=LINE, height=1).grid(row=3, column=0, sticky="ew", pady=(8, 0))
        footer = tk.Frame(body, bg=PANEL)
        footer.grid(row=4, column=0, sticky="ew", pady=(8, 0))
        bar = tk.Frame(footer, bg=PANEL)
        bar.pack(side="left")
        shop_tab = self._button(bar, tr("Sklep", "Shop"), lambda: switch("shop"))
        shop_tab.pack(side="left")
        inv_tab = self._button(
            bar, tr("Ekwipunek", "Inventory"), lambda: switch("inventory"), fg=MUTED
        )
        inv_tab.pack(side="left", padx=(6, 0))

        def paint() -> None:
            header.set_chip(f"✦ {fmt(self.state.gems)}")
            owned_total = sum(1 for item in COSMETICS if self.state.owns_cosmetic(item))
            inv_tab.configure(
                text=tr(f"Ekwipunek ({owned_total})", f"Inventory ({owned_total})"),
                fg=GOLD if view["tab"] == "inventory" else MUTED,
            )
            shop_tab.configure(fg=GOLD if view["tab"] == "shop" else MUTED)
            in_inventory = view["tab"] == "inventory"
            for item, card in cards:
                owned = self.state.owns_cosmetic(item)
                equipped = self.state.equipped(item.kind) is item
                if equipped:
                    card.set_status(tr("założone", "equipped"), GOLD_SOFT)
                    if item.kind == "avatar":
                        card.set_action(tr("Założony", "In use"), MUTED, enabled=False)
                    else:
                        card.set_action(tr("Zdejmij", "Remove"), INFO)
                elif owned:
                    card.set_status(tr("kupione", "owned"), INFO)
                    card.set_action(tr("Załóż", "Equip"), GOLD)
                elif in_inventory:
                    continue
                else:
                    card.set_status(f"{item.price} ✦", MUTED)
                    card.set_action(
                        tr("Kup", "Buy"), GOLD, enabled=self.state.gems >= item.price
                    )

        def act(item: Cosmetic) -> None:
            label = loc(item.name, item.en)
            message = ""
            if self.state.owns_cosmetic(item):
                if self.state.equipped(item.kind) is item and item.kind != "avatar":
                    self.state.clear_cosmetic(item.kind)
                    message = tr(f"Zdjęto: {label}", f"Removed: {label}")
                else:
                    self.state.equip_cosmetic(item)
                    message = tr(f"Założono: {label}", f"Equipped: {label}")
                self.audio.play("buy")
            else:
                spent = self.state.buy_cosmetic(item)
                if not spent:
                    self.audio.play("error")
                    self._toast(tr("Za mało gemów", "Not enough gems"))
                    return
                self.state.equip_cosmetic(item)
                self.audio.play("buy")
                message = tr(
                    f"Kupiłeś {label} za {spent} ✦", f"Bought {label} for {spent} ✦"
                )
            save_state(self.state)
            self._paint_avatar()
            self._after_change()
            if self.state.account.get("token"):
                self._push_cloud()
            render()
            if message:
                self._toast(message)

        def build_card(parent: tk.Misc, item: Cosmetic, row: int, column: int) -> None:
            card = ui_rows.CosmeticCard(parent, loc(item.name, item.en), lambda i=item: act(i))
            card.grid(row=row, column=column, sticky="nsew", padx=4, pady=4)
            size = ui_rows.CosmeticCard.PREVIEW
            preview = tk.Canvas(
                card, width=size, height=size, bg=ui_rows.CosmeticCard.WELL,
                highlightthickness=0, bd=0, cursor="hand2",
            )
            bg_id = item.id if item.kind == "bg" else str(self.state.look.get("bg") or "")
            avatar_id = (
                item.id if item.kind == "avatar" else str(self.state.look.get("avatar") or DEFAULT_AVATAR)
            )
            overlay_id = (
                item.id if item.kind == "overlay" else str(self.state.look.get("overlay") or "")
            )
            held_id = (
                item.id if item.kind == "held" else str(self.state.look.get("held") or "")
            )
            aura_id = (
                item.id if item.kind == "aura" else str(self.state.look.get("aura") or "")
            )
            pet_id = (
                item.id if item.kind == "pet" else str(self.state.look.get("pet") or "")
            )
            preview.arts = self._compose_avatar(  # type: ignore[attr-defined]
                preview, size, bg_id, avatar_id, overlay_id, held_id, aura_id, pet_id
            )
            card.mount_preview(preview)
            preview.bind("<Button-1>", lambda _e, i=item: act(i))
            cards.append((item, card))

        # liczba kolumn kart zależy od szerokości listy — przy wąskim oknie
        # ostatnia kolumna nie może wyjeżdżać za krawędź paska przewijania
        columns = {"count": 4}

        def render() -> None:
            cards.clear()
            for child in grid.winfo_children():
                child.destroy()
            in_inventory = view["tab"] == "inventory"
            count = columns["count"]
            row = 0
            for kind, label_pl, label_en in COSMETIC_KINDS:
                items = cosmetic_kind_ids(kind)
                if in_inventory:
                    items = [item for item in items if self.state.owns_cosmetic(item)]
                    if not items:
                        continue
                heading = tr(label_pl, label_en)
                if in_inventory:
                    heading = f"{heading} · {len(items)}"
                ui_rows.SettingsHeader(grid, heading, bg=PANEL).grid(
                    row=row, column=0, sticky="ew", padx=(6, 0), pady=(14, 2)
                )
                row += 1
                holder = tk.Frame(grid, bg=PANEL)
                holder.grid(row=row, column=0, sticky="ew", padx=6)
                for column in range(count):
                    holder.grid_columnconfigure(column, weight=1, uniform="cosmetic")
                for index, item in enumerate(items):
                    build_card(holder, item, index // count, index % count)
                row += 1
            if in_inventory and not cards:
                tk.Label(
                    grid,
                    text=tr(
                        "Ekwipunek jest pusty — kup przedmioty w sklepie, a pojawią się tutaj.",
                        "Your inventory is empty — buy items in the shop and they will appear here.",
                    ),
                    font=ui_font(9), fg=MUTED, bg=PANEL, wraplength=700, justify="left",
                    anchor="w",
                ).grid(row=row, column=0, sticky="w", padx=14, pady=16)
            paint()

        render()
        self._button(footer, tr("Zamknij", "Close"), window.destroy, fg=MUTED).pack(
            side="right"
        )

        def fit_columns() -> None:
            """Nota zawija się do szerokości listy, a kolumny kart dobierają 2–4."""
            inner = scroll.canvas.winfo_width()
            if inner <= 1:
                return
            # karta potrzebuje ~170 px, inaczej nazwa i cena się ucinają
            min_card = max(120, round(168 * UI_SCALE))
            count = max(2, min(4, inner // min_card))
            if count != columns["count"]:
                columns["count"] = count
                render()

        resize_job = {"id": None}

        def schedule_fit(_event: tk.Event | None = None) -> None:
            if resize_job["id"] is not None:
                window.after_cancel(resize_job["id"])
            resize_job["id"] = window.after(140, fit_columns)

        scroll.canvas.bind("<Configure>", schedule_fit, add="+")
        window.after(60, fit_columns)
        window.update_idletasks()
        x = self.root.winfo_x() + max(0, (self.root.winfo_width() - window.winfo_reqwidth()) // 2)
        y = self.root.winfo_y() + max(0, (self.root.winfo_height() - window.winfo_reqheight()) // 3)
        window.geometry(f"+{x}+{y}")

    def _render_board(self, data: dict) -> None:
        for child in self.board_rows.winfo_children():
            child.destroy()
        players = [
            player for player in (data.get("players") or []) if isinstance(player, dict)
        ]
        me_name = str(self.state.account.get("name") or "")
        sort = data.get("sort") if data.get("sort") in ("coins", "rebirths") else self._board_sort
        generated = when_text(as_number(data.get("generated")), "%H:%M")
        self.board_stamp.configure(
            text=tr("aktualizacja ", "updated ") + generated if generated else ""
        )
        if not players:
            tk.Label(
                self.board_rows,
                text=tr(
                    "Ranking jest jeszcze pusty — pojawi się, gdy pierwsze konta zapiszą postęp.",
                    "The leaderboard is empty — it will appear once accounts start saving progress.",
                ),
                font=ui_font(9), fg=MUTED, bg=PANEL, justify="left", wraplength=360, anchor="w",
            ).grid(row=0, column=0, sticky="w", padx=14, pady=14)
        for index, player in enumerate(players):
            self._board_row(player, index, me_name, sort)
        me = data.get("me")
        if me:
            value = (
                fmt(as_number(me.get("coins")))
                if sort == "coins"
                else str(int(as_number(me.get("rebirths"))))
            )
            self.board_me.configure(
                text=tr(
                    f"Twoja pozycja: {me.get('rank')} · {me.get('name')} · {value}",
                    f"Your position: {me.get('rank')} · {me.get('name')} · {value}",
                )
            )
        elif me_name:
            self.board_me.configure(
                text=tr(
                    "Twoja pozycja pojawi się po pierwszym zapisie postępu.",
                    "Your position will appear after the first save.",
                )
            )
        else:
            self.board_me.configure(
                text=tr(
                    "Zaloguj się, żeby zobaczyć swoją pozycję w rankingu.",
                    "Log in to see your leaderboard position.",
                )
            )

    def _board_row(self, player: dict, index: int, me_name: str, sort: str) -> None:
        """Wiersz rankingu jako karta — ten sam szkło i monotyp co listy."""
        display = str(player.get("name") or "?")
        mine = bool(me_name) and display == me_name
        # ranga z serwera, a gdy jej brak — pozycja na liście
        rank = int(as_number(player.get("rank"))) or index + 1
        look = player.get("look") if isinstance(player.get("look"), dict) else {}
        value = (
            fmt(as_number(player.get("coins")))
            if sort == "coins"
            else str(int(as_number(player.get("rebirths"))))
        )
        # serwer może przysłać tekst zamiast listy — wtedy nie iterujemy liter
        badges = player.get("badges")
        if isinstance(badges, str):
            badges = [badges]
        if not isinstance(badges, list):
            badges = []
        glyphs = [
            str(BADGES.get(badge, (badge, "★", CHIP_BG, TEXT, LINE))[1])
            for badge in badges
            if isinstance(badge, str) and badge
        ]
        row = BoardRow(
            self.board_rows,
            rank,
            display,
            value,
            mine,
            glyphs,
            self._compose_player_avatar,
            look,
            lambda name=display: self._open_other_profile(name),
        )
        row.grid(row=index, column=0, sticky="ew", pady=2, padx=(0, 4))

    def _compose_player_avatar(
        self, canvas: tk.Canvas, size: int, look: dict
    ) -> list[tk.PhotoImage]:
        """Portret gracza z rankingu — te same warstwy kosmetyków co w profilu."""
        return self._compose_avatar(
            canvas,
            size,
            str(look.get("bg") or ""),
            str(look.get("avatar") or DEFAULT_AVATAR),
            str(look.get("overlay") or ""),
            str(look.get("held") or ""),
            str(look.get("aura") or ""),
            str(look.get("pet") or ""),
        )

    # --- ustawienia ---

    # ikony sekcji ustawień (te same glify co w pozostałych zakładkach)
    SETTING_ICONS = {
        "sound": "speaker",
        "music": "music",
        "animations": "bolt",
        "autosave": "save",
        "auto_update": "refresh",
        "beta": "flask",
    }

    def _build_settings_tab(self, tab: tk.Frame) -> None:
        tab.grid_columnconfigure(0, weight=1)
        tab.grid_rowconfigure(0, weight=1)

        scroll = ScrollFrame(tab, bg=PANEL)
        scroll.grid(row=0, column=0, sticky="nsew", padx=(8, 6), pady=(0, 10))
        box = scroll.inner
        box.grid_columnconfigure(0, weight=1)

        row = 0
        row = self._settings_header(box, row, tr("Dźwięk", "Sound"))
        row = self._settings_toggle(
            box, row,
            tr("Dźwięki", "Sound effects"),
            tr("Efekty przy klikaniu, zakupach i questach", "Effects for clicks, purchases and quests"),
            "sound",
        )
        row = self._settings_toggle(
            box, row,
            tr("Muzyka", "Music"),
            tr("Spokojny bit lecący w tle", "A calm beat playing in the background"),
            "music",
        )
        row = self._settings_volume(box, row)

        row = self._settings_header(box, row, tr("Obraz", "Display"))
        row = self._settings_toggle(
            box, row,
            tr("Animacje", "Animations"),
            tr("Gwiezdne tło, iskry, pulsująca moneta", "Star background, sparks, pulsing coin"),
            "animations",
        )
        row = self._settings_effects(box, row)

        row = self._settings_scale(box, row)

        row = self._settings_header(box, row, tr("Język", "Language"))
        row = self._settings_language(box, row)

        row = self._settings_header(box, row, tr("Zapis", "Saving"))
        row = self._settings_toggle(
            box, row,
            tr("Autozapis", "Autosave"),
            tr("Zapis postępu co 3 sekundy", "Save progress every 3 seconds"),
            "autosave",
        )
        row = self._settings_buttons(box, row)

        row = self._settings_header(box, row, tr("Konto i synchronizacja", "Account and sync"))
        row = self._settings_account(box, row)

        row = self._settings_header(box, row, tr("Kod twórcy", "Creator code"))
        row = self._settings_creator(box, row)

        row = self._settings_header(box, row, tr("Aktualizacje", "Updates"))
        row = self._settings_toggle(
            box,
            row,
            tr("Sprawdzaj przy starcie", "Check on startup"),
            tr("Cicha informacja, gdy pojawi się nowsza wersja", "A quiet note when a newer version shows up"),
            "auto_update",
        )
        row = self._settings_toggle(
            box,
            row,
            tr("Wersje testowe (beta)", "Test builds (beta)"),
            tr(
                "Kanał beta: nowości szybciej, ale mogą mieć błędy",
                "Beta channel: new features sooner, but they may be buggy",
            ),
            "beta",
        )
        row = self._settings_updates(box, row)

        row = self._settings_header(box, row, tr("Informacje", "About"))
        self._settings_info(box, row)

    def _settings_header(self, parent: tk.Misc, row: int, title: str) -> int:
        header = ui_rows.SettingsHeader(parent, title, bg=PANEL)
        header.grid(row=row, column=0, sticky="ew", padx=(4, 10), pady=(16, 2))
        return row + 1

    def _settings_card(
        self,
        parent: tk.Misc,
        row: int,
        title: str = "",
        desc: str = "",
        icon_name: str = "",
        value: str = "",
        height: int | None = None,
    ) -> ui_rows.SettingsCard:
        """Karta ustawień na tej samej powierzchni co listy w pozostałych zakładkach."""
        card = ui_rows.SettingsCard(parent, title, desc, icon_name, value, height)
        card.grid(row=row, column=0, sticky="ew", padx=(10, 10), pady=3)
        return card

    def _settings_toggle(self, parent: tk.Misc, row: int, title: str, desc: str, key: str) -> int:
        card = self._settings_card(
            parent, row, title, desc, self.SETTING_ICONS.get(key, "gear")
        )
        switch = ToggleSwitch(
            card,
            bool(self.state.settings.get(key, True)),
            lambda value, name=key: self._on_setting(name, value),
        )
        card.mount(switch)
        self.setting_switches[key] = switch
        return row + 1

    def _settings_effects(self, parent: tk.Misc, row: int) -> int:
        """Jakość efektów tła: pył, paralaksa i tempo sceny.

        Wygląd przy „Wysokiej” jest dokładnie taki jak dotąd — to ustawienie
        dla słabszych komputerów, nie zmiana designu.
        """
        card = self._settings_card(
            parent,
            row,
            tr("Jakość efektów", "Effects quality"),
            tr(
                "Pył, paralaksa tapety i tempo sceny. „Wysoka” to pełny wygląd gry.",
                "Dust, wallpaper parallax and scene rate. “High” is the full look.",
            ),
            "star",
            height=104,
        )
        bar = tk.Frame(card)
        self.effect_buttons = {}
        current = self._effect_quality()
        names = {
            "low": tr("Niska", "Low"),
            "medium": tr("Średnia", "Medium"),
            "high": tr("Wysoka", "High"),
        }
        for key in ("low", "medium", "high"):
            button = PillButton(
                bar,
                names[key],
                lambda value=key: self._set_effects(value),
                variant="chip",
                height=28,
                font_size=11,
            )
            button.pack(side="left", padx=(0, 6))
            button.set_active(key == current)
            self.effect_buttons[key] = button
        card.mount_body(bar)
        return row + 1

    def _set_effects(self, value: str) -> None:
        """Zmiana jakości efektów: nowe tempo sceny i nowa liczba drobinek pyłu."""
        if value not in EFFECT_QUALITY:
            return
        self.state.settings["effects"] = value
        for key, button in getattr(self, "effect_buttons", {}).items():
            button.set_active(key == value)
        self._dust = []
        self._dust_geom = None
        self._start_animations()
        self._size = (0, 0)
        self._layout()
        save_state(self.state)

    def _settings_scale(self, parent: tk.Misc, row: int) -> int:
        """Skala interfejsu — dla małych ekranów i powiększenia Windows."""
        card = self._settings_card(
            parent,
            row,
            tr("Skala interfejsu", "Interface scale"),
            tr(
                "Okno dopasowuje się też do rozdzielczości ekranu — mniejsza skala "
                "pomaga na 1366×768 i przy powiększeniu Windows.",
                "The window also fits the screen — a smaller scale helps on 1366×768 "
                "and with Windows display scaling.",
            ),
            "screen",
            height=122,
        )
        bar = tk.Frame(card, bg=PANEL)
        self.scale_buttons = {}
        current = int(round(ui_scale(self.state.settings) * 100))
        for value in UI_SCALES:
            button = PillButton(
                bar,
                f"{value}%",
                lambda v=value: self._set_ui_scale(v),
                variant="chip",
                height=28,
                font_size=11,
                bg=PANEL,
            )
            button.pack(side="left", padx=(0, 6))
            button.set_active(value == current)
            self.scale_buttons[value] = button
        card.mount_body(bar)
        return row + 1

    def _set_ui_scale(self, value: int) -> None:
        """Skaluje GUI (fonty, panele, grafiki), nie ruszając okna ani trybu."""
        global UI_SCALE
        value = max(UI_SCALES[0], min(UI_SCALES[-1], int(value)))
        old = UI_SCALE
        UI_SCALE = value / 100.0
        ui_rows.set_scale(UI_SCALE)
        self.state.settings["ui_scale"] = value
        save_state(self.state)
        if abs(old - UI_SCALE) > 1e-6:
            self._rescale_fonts(old, UI_SCALE)
            self._rescale_ui_images()
        # wymuś przeliczenie układu — panele i nagłówek zależą od skali
        self._size = (0, 0)
        self._layout()
        # baner mógł zmienić wysokość, więc planetę dobierz do nowego rozmiaru
        self._refresh_world_planet()
        for scale_value, button in getattr(self, "scale_buttons", {}).items():
            button.set_active(scale_value == value)
        self._toast(tr(f"Skala interfejsu: {value}%", f"Interface scale: {value}%"))

    def _rescale_fonts(self, old: float, new: float) -> None:
        """Przelicza istniejące fonty na nową skalę (stosunkiem, bez dryfu)."""
        if not old or abs(old - new) < 1e-6:
            return
        ratio = new / old
        families = (FONT, FONT_MONO, FONT_DISPLAY)

        def resize(spec: str) -> tuple | None:
            try:
                parts = self.root.tk.splitlist(str(spec))
            except tk.TclError:
                return None
            if len(parts) < 2 or str(parts[0]) not in families:
                return None
            try:
                size = int(float(parts[1]))
            except ValueError:
                return None
            rest = tuple(str(part) for part in parts[2:])
            # rodzina zostaje ta sama — monotyp licznika też ma się skalować
            return (str(parts[0]), max(6, int(round(size * ratio))), *rest)

        def walk(widget: tk.Misc) -> None:
            for child in widget.winfo_children():
                walk(child)
            if isinstance(
                widget,
                (
                    CardRow,
                    GoldSlider,
                    PillButton,
                    TabButton,
                    ui_rows.HintCard,
                    ui_rows.ProfileHeader,
                    ui_rows.ToastChip,
                    ui_rows.CoinDisplay,
                    ui_rows.MeterBar,
                    ui_rows.WorldHeader,
                    ui_rows.HintLine,
                    ui_rows.CelebrationCard,
                    ToggleSwitch,
                    ui_rows.SettingsHeader,
                ),
            ):
                widget.apply_ui_scale()
            try:
                spec = widget.cget("font")
            except (tk.TclError, AttributeError):
                spec = ""
            if spec:
                font = resize(spec)
                if font is not None:
                    try:
                        widget.configure(font=font)
                    except tk.TclError:
                        pass
            if isinstance(widget, tk.Canvas):
                for item in widget.find_all():
                    try:
                        if widget.type(item) != "text":
                            continue
                        font = resize(widget.itemcget(item, "font"))
                        if font is not None:
                            widget.itemconfigure(item, font=font)
                    except tk.TclError:
                        continue

        walk(self.root)

    def _rescale_ui_images(self) -> None:
        """Przelicza grafiki pasków i planet na nową skalę."""
        self.top_bar.apply_ui_scale()
        self.status_strip.apply_ui_scale()
        for world_id, card in self.world_rows.items():
            card.set_art(
                scaled_image(
                    f"planet_{world_id}.png", width=max(1, round(64 * UI_SCALE))
                )
            )
            card.apply_ui_scale()
        self._refresh_world_planet()

    def _refresh_world_planet(self) -> None:
        """Przelicza planetę w arenie i jej baner po zmianie skali."""
        world_id = getattr(self, "_planet_world", None)
        if not world_id:
            return
        name = f"planet_{world_id}.png"
        art = scaled_image(name, width=max(1, round(112 * UI_SCALE)))
        if art is not None:
            self._planet_art = art
        banner = getattr(self, "world_banner", None)
        if banner is None:
            return
        banner_h = banner.winfo_height() or max(1, round(120 * UI_SCALE))
        width = max(1, round((112 if banner_h >= 110 * UI_SCALE else 75) * UI_SCALE))
        banner_art = scaled_image(name, width=width)
        item = getattr(self, "_banner_planet_item", None)
        if banner_art is not None and item is not None:
            self._banner_planet_art = banner_art
            try:
                banner.itemconfigure(item, image=banner_art)
            except tk.TclError:
                pass


    def _settings_language(self, parent: tk.Misc, row: int) -> int:
        """Wybór języka gry - zapisuje się w ustawieniach, a te jadą na konto."""
        card = self._settings_card(
            parent,
            row,
            tr("Język gry", "Game language"),
            tr(
                "Cały interfejs i komunikaty w wybranym języku. Wybór zapisuje się na koncie.",
                "The whole interface and messages in the chosen language. "
                "The choice is saved on your account.",
            ),
            "planet",
            height=104,
        )
        bar = tk.Frame(card, bg=PANEL)
        self.lang_buttons = {}
        current = str(self.state.settings.get("lang") or "pl")
        for code, label in LANGUAGES:
            button = PillButton(
                bar,
                label,
                lambda c=code: self._set_language(c),
                variant="chip",
                height=28,
                font_size=11,
                bg=PANEL,
            )
            button.pack(side="left", padx=(0, 6))
            button.set_active(code == current)
            self.lang_buttons[code] = button
        card.mount(bar)
        return row + 1

    def _settings_volume(self, parent: tk.Misc, row: int) -> int:
        music = self._settings_card(
            parent,
            row,
            tr("Głośność muzyki", "Music volume"),
            tr(
                "Przeciągnij i puść — muzyka od razu zagra w nowej głośności.",
                "Drag and release — the music restarts at the new volume.",
            ),
            "music",
            value=f"{int(self.state.settings['volume'])}%",
            height=126,
        )
        self.volume_card = music
        self.volume_slider = GoldSlider(
            music,
            int(self.state.settings["volume"]),
            on_move=self._on_volume_preview,
            on_commit=self._on_volume_commit,
            bg=PANEL,
            width=300,
        )
        music.mount_body(self.volume_slider, stretch=True)

        sfx = self._settings_card(
            parent,
            row + 1,
            tr("Głośność efektów", "Sound effects volume"),
            tr(
                "Po puszczeniu zagra próbka — kliknięcia i zakupy mają własną głośność.",
                "After you let go a sample plays — clicks and purchases have their own volume.",
            ),
            "speaker",
            value=f"{int(self.state.settings['sfx_volume'])}%",
            height=126,
        )
        self.sfx_card = sfx
        self.sfx_slider = GoldSlider(
            sfx,
            int(self.state.settings["sfx_volume"]),
            on_move=self._on_sfx_preview,
            on_commit=self._on_sfx_commit,
            bg=PANEL,
            width=300,
        )
        sfx.mount_body(self.sfx_slider, stretch=True)
        return row + 2

    def _settings_buttons(self, parent: tk.Misc, row: int) -> int:
        """Akcje zapisu — każda jako wiersz-karta z przyciskiem po prawej."""
        for title, desc, label, action, variant, icon in (
            (
                tr("Zapisz teraz", "Save now"),
                tr(
                    "Zapisuje postęp od razu, bez czekania na autozapis",
                    "Writes progress right away instead of waiting for autosave",
                ),
                tr("Zapisz", "Save"),
                self._save_now,
                "primary",
                "save",
            ),
            (
                tr("Kopie zapisu", "Save backups"),
                tr(
                    "Starsze wersje pliku zapisu — można do nich wrócić",
                    "Older versions of the save file — you can roll back to them",
                ),
                tr("Otwórz", "Open"),
                self._open_backups,
                "ghost",
                "bank",
            ),
            (
                tr("Eksport zapisu", "Export save"),
                tr(
                    "Kopia postępu jako plik JSON — działa bez konta i internetu",
                    "A copy of your progress as a JSON file — works without an account or internet",
                ),
                tr("Eksportuj", "Export"),
                self._export_save,
                "ghost",
                "arrow",
            ),
            (
                tr("Import zapisu", "Import save"),
                tr(
                    "Wczytuje postęp z pliku zapisanego eksportem",
                    "Loads progress from a file written by export",
                ),
                tr("Importuj", "Import"),
                self._import_save,
                "ghost",
                "arrow",
            ),
            (
                tr("Reset postępu", "Reset progress"),
                tr(
                    "Kasuje monety, ulepszenia i światy — konto i logowanie zostają",
                    "Clears coins, upgrades and worlds — your account and login stay",
                ),
                tr("Reset", "Reset"),
                self.reset,
                "danger",
                "flame",
            ),
            (
                tr("Wyjdź z gry", "Quit game"),
                tr("Zapisuje postęp i zamyka Aurumfall", "Saves progress and closes Aurumfall"),
                tr("Wyjdź", "Quit"),
                self._on_close,
                "quiet",
                "arrow",
            ),
        ):
            card = self._settings_card(parent, row, title, desc, icon)
            card.mount(
                PillButton(
                    card, label, action, variant=variant, height=32, font_size=11, bg=PANEL
                )
            )
            row += 1
        return row

    def _export_save(self) -> None:
        """Kopia postępu na dysk - działa bez konta i bez internetu."""
        who = str(self.state.account.get("name") or "bez-konta")
        stamp = time.strftime("%Y-%m-%d-%H-%M")
        path = filedialog.asksaveasfilename(
            parent=self.root,
            title=tr("Zapisz kopię zapisu", "Save a copy of the save"),
            defaultextension=".json",
            initialfile=f"aurumfall-{who}-{stamp}.json",
            filetypes=[(tr("Zapis Aurumfall", "Aurumfall save"), "*.json")],
        )
        if not path:
            return
        progress = state_to_dict(self.state)
        digest = hashlib.sha256(
            json.dumps(progress, ensure_ascii=False, sort_keys=True).encode("utf-8")
        ).hexdigest()
        data = {
            "format": EXPORT_FORMAT,
            "version": GAME_VERSION,
            "exported": time.time(),
            "sha256": digest,
            "progress": progress,
        }
        try:
            Path(path).write_text(
                json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        except OSError as exc:
            self._toast(tr(f"Nie udało się zapisać pliku: {exc}", f"Could not write the file: {exc}"))
            return
        self.audio.play("buy")
        self._toast(tr("Kopia zapisu zapisana na dysku", "Save copy written to disk"))

    def _import_save(self) -> None:
        """Wczytuje postęp z pliku zapisanego eksportem."""
        path = filedialog.askopenfilename(
            parent=self.root,
            title=tr("Wczytaj kopię zapisu", "Load a save copy"),
            filetypes=[(tr("Zapis Aurumfall", "Aurumfall save"), "*.json")],
        )
        if not path:
            return
        try:
            raw = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError, UnicodeDecodeError):
            self._toast(tr("Nie udało się odczytać pliku", "Could not read the file"))
            self.audio.play("error")
            return
        progress = raw.get("progress") if isinstance(raw, dict) else None
        if not isinstance(progress, dict):
            progress = raw if isinstance(raw, dict) and "coins" in raw else None
        if not isinstance(progress, dict):
            self._toast(
                tr("Ten plik nie wygląda na zapis Aurumfall", "That file is not an Aurumfall save")
            )
            self.audio.play("error")
            return
        when = ""
        exported = raw.get("exported") if isinstance(raw, dict) else None
        if isinstance(exported, (int, float)):
            when = time.strftime("%d.%m.%Y %H:%M", time.localtime(float(exported)))
        self._ask(
            title=tr("Import zapisu", "Import save"),
            headline=tr("Wczytać postęp z pliku?", "Load the progress from this file?"),
            note=tr(
                f"Plik z {when or 'nieznanej daty'} zastąpi obecny postęp na tym komputerze. "
                "Zalogowanie zostaje, a wczytany stan wgra się na konto.",
                f"The file from {when or 'an unknown date'} replaces the current progress "
                "on this computer. You stay logged in and the loaded state uploads to your account.",
            ),
            on_yes=lambda: self._apply_import(progress),
            yes_label=tr("Wczytaj", "Load"),
            no_label=tr("Anuluj", "Cancel"),
            glyph="↑",
            accent=INFO,
        )

    def _apply_import(self, progress: dict) -> None:
        self._adopt_cloud(progress)
        self.state.last_seen = time.time()
        save_state(self.state)
        self._shown_coins = self.state.coins
        self._palette_id = None
        # język z importowanego pliku musi wejść w życie, zanim okno zbuduje się od nowa
        code = str(self.state.settings.get("lang") or "pl")
        if code != LANG:
            set_language(code)
        self._refresh_account_ui()
        self._rebuild_ui()
        self._after_change()
        if str(self.state.account.get("token") or ""):
            self._push_cloud(force=True, manual=True)
        self._toast(tr("Wczytano postęp z pliku", "Progress loaded from the file"))

    def _settings_account(self, parent: tk.Misc, row: int) -> int:
        card = self._settings_card(
            parent, row, tr("Konto", "Account"), "", "users", height=180
        )
        self.account_card = card
        card.set_status("", TEXT_DIM)

        body = tk.Frame(card, bg=PANEL)
        first = tk.Frame(body, bg=PANEL)
        first.pack(anchor="w", pady=(0, 6))
        second = tk.Frame(body, bg=PANEL)
        second.pack(anchor="w")
        self.account_buttons = {}
        for key, text, variant, action, where in (
            (
                "register",
                tr("Załóż konto", "Create account"),
                "primary",
                self._open_account_window,
                first,
            ),
            ("login", tr("Zaloguj", "Log in"), "ghost", self._open_account_window, first),
            ("logout", tr("Wyloguj", "Log out"), "danger", self._logout_account, first),
            (
                "pull",
                tr("Pobierz z konta", "Download from account"),
                "quiet",
                self._pull_cloud,
                second,
            ),
            (
                "push",
                tr("Wgraj teraz", "Upload now"),
                "quiet",
                lambda: self._push_cloud(force=True, manual=True),
                second,
            ),
            (
                "snapshots",
                tr("Migawki zapisu", "Save snapshots"),
                "quiet",
                self._open_snapshots,
                second,
            ),
            (
                "recovery",
                tr("Kod odzyskiwania", "Recovery code"),
                "quiet",
                self._request_recovery_code,
                second,
            ),
        ):
            button = PillButton(
                where, text, action, variant=variant, height=30, font_size=10, bg=PANEL
            )
            button.pack(side="left", padx=(0, 6))
            self.account_buttons[key] = button
        card.mount_body(body)
        self._refresh_account_ui()
        return row + 1

    def _creator_status_text(self) -> tuple[str, str]:
        """Tekst i kolor pod polem kodu (odświeżane raz na tick)."""
        left = self.state.creator_until - time.time()
        percent = int(round(CREATOR_TAP_BONUS * 100))
        if left > 0:
            return (
                tr(
                    f"Bonus aktywny: +{percent}% do kliknięć — jeszcze {format_clock(left)} s.",
                    f"Bonus active: +{percent}% on clicks — {format_clock(left)} s left.",
                ),
                GOLD_SOFT,
            )
        if self.state.creator_code:
            return (
                tr(
                    f"Kod {self.state.creator_code} jest już użyty na tym koncie.",
                    f"Code {self.state.creator_code} was already used on this account.",
                ),
                MUTED,
            )
        return (
            tr(
                "Każde konto może użyć kodu raz — bonus działa od razu po aktywacji.",
                "Each account can use a code once — the bonus starts right after you activate it.",
            ),
            MUTED,
        )

    def _set_creator_note(self, text: str, color: str) -> None:
        self._creator_text = text
        card = getattr(self, "creator_card", None)
        if card is not None and card.winfo_exists():
            card.set_status(text, color)

    def _refresh_creator_ui(self) -> None:
        card = getattr(self, "creator_card", None)
        if card is None or not card.winfo_exists():
            return
        text, color = self._creator_status_text()
        self._creator_text = text
        card.set_status(text, color)
        button = getattr(self, "creator_button", None)
        if button is not None and button.winfo_exists():
            locked = bool(self._sync_busy or self.state.creator_code)
            button.configure(state="disabled" if locked else "normal")

    def _tick_creator_bonus(self) -> None:
        """Odlicza bonus w podpisie — bez przerysowywania całego panelu."""
        card = getattr(self, "creator_card", None)
        if card is None:
            return
        try:
            if not card.winfo_exists():
                return
        except tk.TclError:
            self.creator_card = None
            return
        text, color = self._creator_status_text()
        if text == self._creator_text:
            return
        self._creator_text = text
        card.set_status(text, color)

    def _settings_creator(self, parent: tk.Misc, row: int) -> int:
        """Pole na kod od twórcy — serwer sprawdza kod i zapisuje użycie."""
        percent = int(round(CREATOR_TAP_BONUS * 100))
        minutes = int(CREATOR_BONUS_SECONDS // 60)
        card = self._settings_card(
            parent,
            row,
            tr("Kod twórcy", "Creator code"),
            tr(
                f"Kod od twórcy daje +{percent}% do kliknięć na {minutes} minut. "
                "Każde konto może użyć kodu raz.",
                f"A creator code gives +{percent}% on clicks for {minutes} minutes. "
                "Each account can use a code once.",
            ),
            "gift",
            height=170,
        )
        self.creator_card = card
        self.creator_button = PillButton(
            card,
            tr("Aktywuj", "Activate"),
            self._redeem_creator_code,
            variant="primary",
            height=32,
            font_size=11,
            bg=PANEL,
        )
        card.mount(self.creator_button)

        self.creator_entry = tk.Entry(
            card,
            font=ui_font(10),
            fg=TEXT,
            bg=CHIP_BG,
            insertbackground=TEXT,
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=LINE,
        )
        self.creator_entry.bind("<Return>", lambda _event: self._redeem_creator_code())
        card.mount_body(self.creator_entry)

        self._creator_text = ""
        if self.state.creator_code:
            # jedno konto = jeden kod, więc po użyciu pole znika z gry
            self.creator_entry.configure(state="disabled")
            self.creator_entry.insert(0, self.state.creator_code)
            self.creator_button.configure(state="disabled")
        self._refresh_creator_ui()
        return row + 1

    def _redeem_creator_code(self) -> None:
        token = str(self.state.account.get("token") or "")
        if not token:
            self._set_creator_note(
                tr("Zaloguj się, żeby użyć kodu twórcy.", "Log in to use a creator code."),
                GOLD_SOFT,
            )
            return
        if self.state.creator_code:
            self._set_creator_note(
                tr(
                    f"Kod {self.state.creator_code} jest już przypisany do tego konta — drugi kod nie da bonusu.",
                    f"Code {self.state.creator_code} is already bound to this account — a second code gives no bonus.",
                ),
                GOLD_SOFT,
            )
            return
        entry = getattr(self, "creator_entry", None)
        code = "" if entry is None else entry.get().strip()
        if len(code) < 3:
            self._set_creator_note(tr("Kod jest za krótki.", "That code is too short."), DANGER)
            return
        if self._sync_busy:
            self._set_creator_note(
                tr("Poczekaj — trwa synchronizacja.", "Wait — a sync is already running."), INFO
            )
            return
        self._sync_busy = True
        button = getattr(self, "creator_button", None)
        if button is not None and button.winfo_exists():
            button.configure(state="disabled")
        self._set_creator_note(tr("Sprawdzam kod…", "Checking the code…"), INFO)
        threading.Thread(target=self._creator_worker, args=(token, code), daemon=True).start()

    def _creator_worker(self, token: str, code: str) -> None:
        try:
            self._sync_result = ("creator", account_redeem_code(code, token))
        except AccountError as exc:
            self._sync_result = ("creator_error", exc)

    def _on_creator_code(self, result: dict) -> None:
        minutes = as_number(result.get("minutes"))
        if not math.isfinite(minutes) or minutes <= 0:
            minutes = CREATOR_BONUS_SECONDS / 60.0
        self.state.creator_code = str(result.get("code") or "")[:24]
        self.state.creator_until = time.time() + minutes * 60.0
        entry = getattr(self, "creator_entry", None)
        if entry is not None and entry.winfo_exists():
            entry.delete(0, "end")
            entry.insert(0, self.state.creator_code)
            entry.configure(state="disabled")
        button = getattr(self, "creator_button", None)
        if button is not None and button.winfo_exists():
            button.configure(state="disabled")
        self.audio.play("buy")
        save_state(self.state)
        self._refresh_creator_ui()
        # kod i koniec bonusu muszą wejść na konto od razu, żeby przetrwały restart
        self._push_cloud(force=True)
        percent = int(round(CREATOR_TAP_BONUS * 100))
        self._toast(
            tr(
                f"Kod twórcy działa: +{percent}% do kliknięć na {int(minutes)} min",
                f"Creator code active: +{percent}% on clicks for {int(minutes)} min",
            )
        )

    def _on_creator_failed(self, error: AccountError) -> None:
        self._set_creator_note(str(error) or tr("Nie udało się użyć kodu.", "The code failed."), DANGER)
        self.audio.play("error")
        button = getattr(self, "creator_button", None)
        if button is not None and button.winfo_exists():
            button.configure(state="disabled" if self.state.creator_code else "normal")

    def _settings_info(self, parent: tk.Misc, row: int) -> int:
        self._settings_card(
            parent,
            row,
            f"Aurumfall {GAME_VERSION}",
            tr(
                f"{GAME_VERSION} ({BUILD_DATE}) — Tkinter, bez dodatkowych bibliotek.\n"
                f"Zapis: {SAVE_FILE.name} (obok gry) — ustawienia i login; postęp: konto.\n"
                "Grafiki: assets/*.png  ·  dźwięki: assets/audio/*.wav",
                f"{GAME_VERSION} ({BUILD_DATE}) — Tkinter, no extra libraries.\n"
                f"Save file: {SAVE_FILE.name} (next to the game) — settings and login; "
                "progress: account.\nArt: assets/*.png  ·  sounds: assets/audio/*.wav",
            ),
            "info",
            height=140,
        )
        return row + 1

    def _settings_updates(self, parent: tk.Misc, row: int) -> int:
        card = self._settings_card(
            parent,
            row,
            f"{GAME_VERSION} · {BUILD_DATE}",
            tr(
                "Adres pliku version.json — pusty = gra nie sprawdza aktualizacji. "
                "Plik update_url.txt obok gry ma pierwszeństwo nad tym polem.",
                "The version.json address — empty means no update checks. "
                "The update_url.txt file next to the game takes precedence over this field.",
            ),
            "refresh",
            value=wanted_channel(self.state.settings),
            height=178,
        )
        self.update_card = card
        card.set_status(
            tr(
                "Aktualizacje sprawdzają się same przy starcie gry.",
                "Updates are checked automatically when the game starts.",
            )
        )
        card.mount(
            PillButton(
                card,
                tr("Sprawdź teraz", "Check now"),
                lambda: self._check_updates(manual=True),
                variant="ghost",
                height=32,
                font_size=11,
                bg=PANEL,
            )
        )

        self.update_entry = tk.Entry(
            card,
            font=ui_font(9),
            fg=TEXT_DIM,
            bg=CHIP_BG,
            insertbackground=TEXT,
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=LINE,
        )
        self.update_entry.insert(0, str(self.state.settings.get("update_feed") or ""))
        self.update_entry.bind("<KeyRelease>", self._on_update_feed)
        self.update_entry.bind("<FocusOut>", self._on_update_feed)
        card.mount_body(self.update_entry)
        return row + 1

    def _on_update_feed(self, _event: tk.Event | None = None) -> None:
        if self.update_entry is None:
            return
        url = self.update_entry.get().strip()
        if url != str(self.state.settings.get("update_feed") or ""):
            self.state.settings["update_feed"] = url
            save_state(self.state)

    def _set_update_status(self, text: str, color: str = MUTED) -> None:
        card = self.update_card
        if card is not None and card.winfo_exists():
            card.set_status(text, color)

    def _check_updates(self, manual: bool = True) -> None:
        """Sprawdza version.json w tle; automatyczne sprawdzenie milczy przy błędzie."""
        if not manual and not getattr(sys, "frozen", False):
            return
        if not manual and not self.state.settings.get("auto_update", True):
            return
        feed = update_feed_url(self.state.settings)
        if not feed:
            if manual:
                self._toast(
                    tr(
                        "Najpierw wpisz adres aktualizacji w Ustawieniach",
                        "First enter the update address in Settings",
                    )
                )
            return
        if self._update_busy:
            if manual:
                self._toast(tr("Sprawdzanie już trwa", "A check is already running"))
            return
        self._update_busy = True
        if manual:
            self._set_update_status(tr("Sprawdzam aktualizacje…", "Checking for updates…"), INFO)
        threading.Thread(
            target=self._update_worker, args=(feed, manual), daemon=True
        ).start()

    def _update_worker(self, feed: str, manual: bool) -> None:
        """Pobiera version.json; gdy zapisany adres jest stary albo nie odpowiada, próbuje wbudowanego."""
        info, error, used = pick_update_info([url for url in (feed, UPDATE_FEED) if url])
        self._update_result = (info, error, manual, used)

    def _poll_updates(self) -> None:
        """Odbiera wyniki wątku - Tk ruszamy wyłącznie z głównego wątku."""
        if self._update_result is not None:
            info, error, manual, feed = self._update_result
            self._update_result = None
            self._update_busy = False
            self._on_update_checked(info, error, manual, feed)
        if self._update_progress:
            fraction, self._update_progress = self._update_progress, 0.0
            self._set_update_status(
                tr(
                    f"Pobieranie aktualizacji… {int(fraction * 100)}%",
                    f"Downloading the update… {int(fraction * 100)}%",
                ),
                INFO,
            )
        if self._update_failed:
            reason, self._update_failed = self._update_failed, ""
            self._update_busy = False
            blocked = any(
                key in reason for key in ("WinError 5", "WinError 32", "PermissionError")
            )
            hint = (
                tr(
                    " (plik blokuje antywirus — spróbuj ponownie za chwilę)",
                    " (antivirus is holding the file — try again in a moment)",
                )
                if blocked
                else ""
            )
            self._set_update_status(
                tr(
                    f"Nie udało się pobrać: {reason}{hint}",
                    f"Download failed: {reason}{hint}",
                ),
                DANGER,
            )
            self._toast(tr("Aktualizacja nie udała się", "The update failed"))
        if self._update_ready is not None:
            new_exe, info = self._update_ready
            self._update_ready = None
            self._apply_update(new_exe, info)

    def _clear_stale_update_override(self) -> None:
        """Kasuje update_url.txt wskazujący na usunięte wydanie (404).

        Stary plik zostawał w folderze gry i w starszych wersjach blokował
        sprawdzanie aktualizacji, więc gracz nigdy nie zobaczył nowej wersji.
        """
        try:
            override = APP_DIR / "update_url.txt"
            if override.is_file():
                override.unlink()
        except OSError:
            pass

    def _on_update_checked(self, info: dict, error: str, manual: bool, feed: str = "") -> None:
        if error:
            self._set_update_status(
                tr(f"Nie udało się sprawdzić: {error}", f"Check failed: {error}"), DANGER
            )
            if manual:
                self._toast(tr("Nie udało się sprawdzić aktualizacji", "Could not check for updates"))
            return
        remote = str(info.get("version", ""))
        remote_channel = str(info.get("channel") or "stable").strip().lower()
        local_channel = wanted_channel(self.state.settings)
        # Stary adres zapisany w ustawieniach (albo plik update_url.txt z poprzedniego
        # wydania) mógł wskazywać na wydanie, które już nie jest najnowsze. Gdy wynik
        # przyszedł z wbudowanego adresu, zapisujemy go, żeby kolejne sprawdzenia były trafne.
        if feed == UPDATE_FEED:
            if str(self.state.settings.get("update_feed") or "") != UPDATE_FEED:
                self.state.settings["update_feed"] = UPDATE_FEED
                save_state(self.state)
            self._clear_stale_update_override()
        if remote_channel != local_channel:
            # wydanie z innego kanału nie może podmienić gry: beta nie wchodzi na
            # stabilną, a stabilna nie "cofa" gracza z bety
            self._set_update_status(
                tr(
                    f"Masz najnowszą wersję w kanale {local_channel} ({GAME_VERSION}).",
                    f"You have the newest version in the {local_channel} channel ({GAME_VERSION}).",
                ),
                TEXT_DIM,
            )
            if manual:
                self._toast(
                    tr(
                        "Masz najnowszą wersję w swoim kanale",
                        "You have the newest version in your channel",
                    )
                )
            return
        if not is_newer(remote):
            self._set_update_status(
                tr(
                    f"Masz najnowszą wersję ({GAME_VERSION}).",
                    f"You have the newest version ({GAME_VERSION}).",
                ),
                TEXT_DIM,
            )
            if manual:
                self._toast(tr("Masz najnowszą wersję", "You have the newest version"))
            return
        self._set_update_status(
            tr(
                f"Dostępna wersja {remote} (masz {GAME_VERSION}).",
                f"Version {remote} is available (you have {GAME_VERSION}).",
            ),
            GOLD_SOFT,
        )
        if remote != self._offered_version:
            self._offered_version = remote
            self._offer_update(info, remote)

    def _offer_update(self, info: dict, remote: str) -> None:
        if not getattr(sys, "frozen", False):
            self._toast(
                tr(
                    f"Dostępna wersja {remote} — podmiana działa w pliku .exe",
                    f"Version {remote} is available — the swap works in the .exe",
                )
            )
            return
        notes = str(info.get("notes") or "").strip()
        fallback = tr(
            "Gra pobierze nową wersję i uruchomi się ponownie. Postęp zostaje.",
            "The game downloads the new version and restarts. Your progress stays.",
        )

        def show() -> None:
            self._open_modal(
                title=tr("Nowa wersja", "New version"),
                headline=tr(
                    f"Aurumfall {remote} jest do pobrania",
                    f"Aurumfall {remote} is available to download",
                ),
                note=notes or fallback,
                glyph="↻",
                accent=GOLD_SOFT,
                buttons=[
                    (tr("Zaktualizuj teraz", "Update now"), True,
                     lambda: self._install_update(info)),
                    (tr("Pobierz ręcznie", "Download manually"), False, self._open_download_page),
                    (tr("Później", "Later"), False, self._close_modal),
                ],
            )

        # przez kolejkę: oferta nie może przepaść, gdy na starcie otwarte jest
        # „Witaj ponownie” albo „Co nowego”
        self._queue_modal(show)

    def _install_update(self, info: dict) -> None:
        self._close_modal()
        self._update_busy = True
        self._set_update_status(tr("Pobieranie aktualizacji… 0%", "Downloading the update… 0%"), INFO)
        target = APP_DIR / "Aurumfall.new.exe"
        threading.Thread(
            target=self._download_worker, args=(info, target), daemon=True
        ).start()

    def _download_worker(self, info: dict, target: Path) -> None:
        try:
            ready = download_update(
                info,
                target,
                lambda fraction: setattr(self, "_update_progress", max(0.01, fraction)),
            )
            self._update_ready = (ready, info)
        except Exception as exc:
            self._update_failed = f"{type(exc).__name__}: {exc}"

    def _apply_update(self, new_exe: Path, info: dict) -> None:
        """Podmienia .exe po własnym zamknięciu i uruchamia nową wersję."""
        global UPDATE_NOTES
        UPDATE_NOTES = str(info.get("notes") or "").strip()
        # opis zmian zostaje w pliku zapisu, więc po restarcie pokaże się „Co nowego”
        save_state(self.state)
        target = Path(sys.executable).resolve()
        try:
            apply_update_inplace(new_exe, target)
        except OSError as exc:
            self._update_busy = False
            backup = target.with_name("Aurumfall.old.exe")
            if not target.exists() and backup.exists():
                message = tr(
                    f"Nie udało się podmienić pliku: {exc} — uruchom Aurumfall.old.exe z folderu gry",
                    f"Could not replace the file: {exc} — run Aurumfall.old.exe from the game folder",
                )
            else:
                message = tr(
                    f"Nie udało się podmienić pliku: {exc} — gra działa dalej na starej wersji, spróbuj ponownie za chwilę",
                    f"Could not replace the file: {exc} — the game keeps running on the old version, try again in a moment",
                )
            self._set_update_status(message, DANGER)
            self._toast(tr("Aktualizacja nie udała się", "The update failed"))
            return
        try:
            flags = 0
            if sys.platform == "win32":
                flags = subprocess.CREATE_NO_WINDOW
            subprocess.Popen(
                [str(target), "--wait-pid", str(os.getpid())],
                creationflags=flags,
                close_fds=True,
            )
        except OSError as exc:
            self._update_busy = False
            self._set_update_status(
                tr(
                    f"Nowa wersja jest w folderze, ale nie wystartowała: {exc}",
                    f"The new version is in place but did not start: {exc}",
                ),
                DANGER,
            )
            return
        self._set_update_status(
            tr(
                f"Restart z wersją {info.get('version')}…",
                f"Restarting with version {info.get('version')}…",
            ),
            GOLD_SOFT,
        )
        self.root.after(500, self._on_close)

    def _effect_quality(self) -> str:
        value = str(self.state.settings.get("effects") or "high")
        return value if value in EFFECT_QUALITY else "high"

    def _on_setting(self, key: str, value: bool) -> None:
        self.state.settings[key] = value
        if key in ("sound", "music"):
            self.audio.sync()
        if key == "animations":
            self.coin.set_animations(value)
        if key == "beta":
            # zmiana kanału zmienia adres version.json - sprawdzamy od razu
            self._offered_version = ""
            if self.update_card is not None:
                self._set_update_status(
                    tr(
                        f"Kanał {wanted_channel(self.state.settings)} — sprawdzam aktualizacje…",
                        f"{wanted_channel(self.state.settings)} channel — checking for updates…",
                    ),
                    INFO,
                )
            self.root.after(300, lambda: self._check_updates(manual=True))
        save_state(self.state)

    def _on_volume_preview(self, value: int) -> None:
        self.state.settings["volume"] = value
        if self.volume_card is not None:
            self.volume_card.set_value(f"{value}%")
        if self.volume_slider is not None:
            self.volume_slider.set_value(value)
        # Podczas przeciągania tylko przesuwamy gałkę. Każda zmiana głośności
        # przepisywała cały utwór WAV i zamrażała grę — robimy to raz, po puszczeniu.

    def _on_volume_commit(self, value: int) -> None:
        self.state.settings["volume"] = value
        if self.volume_card is not None:
            self.volume_card.set_value(f"{value}%")
        self.audio.set_level(value)
        save_state(self.state)

    def _on_sfx_preview(self, value: int) -> None:
        """Suwak efektów: samo podglądanie liczby — pliki .wav powstają po puszczeniu."""
        if self.sfx_card is not None:
            self.sfx_card.set_value(f"{value}%")
        if self.sfx_slider is not None:
            self.sfx_slider.set_value(value)

    def _on_sfx_commit(self, value: int) -> None:
        self.state.settings["sfx_volume"] = value
        if self.sfx_card is not None:
            self.sfx_card.set_value(f"{value}%")
        self.audio.set_sfx_level(value)
        self.audio.preview_sfx(value)
        save_state(self.state)

    def _open_backups(self) -> None:
        """Lista kopii pliku zapisu: ustawienia, język i login (postęp jest na koncie)."""
        backups = list_save_backups()
        window = tk.Toplevel(self.root)
        window.title(tr("Kopie zapisu", "Save backups"))
        window.configure(bg=PANEL)
        window.resizable(False, False)
        window.transient(self.root)

        panel = ui_rows.DialogPanel(
            window,
            tr("Kopie zapisu", "Save backups"),
            tr(
                f"Gra trzyma do {SAVE_BACKUP_COUNT} kopii pliku {SAVE_FILE.name}: ustawienia, "
                "język i login. Postęp gry jest na koncie, nie w tym pliku.",
                f"The game keeps up to {SAVE_BACKUP_COUNT} copies of {SAVE_FILE.name}: settings, "
                "language and login. Game progress lives on the account, not in this file.",
            ),
            "save",
            width=560,
            accent=GOLD,
        )
        panel.pack()
        body = panel.body

        if not backups:
            tk.Label(
                body,
                text=tr("Nie ma jeszcze żadnej kopii.", "There are no backups yet."),
                font=ui_font(9), fg=MUTED, anchor="w",
            ).pack(fill="x", pady=(0, 10))
        for index, _path, mtime, size in backups:
            when = time.strftime("%d.%m.%Y · %H:%M", time.localtime(mtime))
            row = ui_rows.DialogRow(
                body,
                title=when,
                desc=tr(
                    f"kopia {index} z {SAVE_BACKUP_COUNT}  ·  {size / 1024:.1f} KB",
                    f"copy {index} of {SAVE_BACKUP_COUNT}  ·  {size / 1024:.1f} KB",
                ),
                icon_name="save",
                action=tr("Przywróć", "Restore"),
                command=lambda i=index: self._restore_backup(i, window),
            )
            row.pack(fill="x", pady=(0, 6))

        footer = tk.Frame(body, bg=PANEL)
        footer.pack(fill="x", pady=(6, 0))
        self._button(footer, tr("Zamknij", "Close"), window.destroy, fg=MUTED).pack(side="left")

        panel.fit()
        window.update_idletasks()
        x = self.root.winfo_x() + max(0, (self.root.winfo_width() - window.winfo_reqwidth()) // 2)
        y = self.root.winfo_y() + max(0, (self.root.winfo_height() - window.winfo_reqheight()) // 3)
        window.geometry(f"+{x}+{y}")

    def _open_perks(self) -> None:
        """Sklep prestiżu: trwałe ulepszenia za punkty, które zostają po rebirthcie."""
        window = tk.Toplevel(self.root)
        window.title(tr("Sklep prestiżu", "Prestige shop"))
        window.configure(bg=PANEL)
        window.resizable(False, False)
        window.transient(self.root)
        panel = ui_rows.DialogPanel(
            window,
            tr("Sklep prestiżu", "Prestige shop"),
            tr(
                "Trwałe ulepszenia za punkty prestiżu. Kupione poziomy zostają po rebirthcie, "
                "a wydane punkty nie zmniejszają bonusu za pozostałe.",
                "Permanent upgrades bought with prestige points. Bought levels survive rebirth, "
                "and spent points do not lower the bonus on the rest.",
            ),
            "star",
            width=620,
            accent=INFO,
        )
        panel.pack()
        body = panel.body

        note = tk.Label(
            body, text="", font=ui_font(9), fg=GOLD_SOFT, justify="left",
            wraplength=round(560 * UI_SCALE), anchor="w",
        )
        note.pack(fill="x", pady=(0, 10))

        rows: dict[str, ui_rows.DialogRow] = {}

        def paint() -> None:
            set_text(
                note,
                tr(
                    f"Masz {self.state.prestige_available()} pkt do wydania "
                    f"(zdobyte {self.state.prestige})  ·  każdy punkt prestiżu to "
                    f"+{round(PRESTIGE_BONUS * 100)}% dochodu.",
                    f"{self.state.prestige_available()} points to spend "
                    f"({self.state.prestige} earned)  ·  each prestige point is "
                    f"+{round(PRESTIGE_BONUS * 100)}% income.",
                ),
            )
            for perk in PERKS:
                row = rows[perk.id]
                level = self.state.perk_level(perk.id)
                dots = "●" * level + "○" * (len(perk.costs) - level)
                cost = self.state.perk_cost(perk)
                if cost <= 0:
                    row.set_status(
                        tr(
                            f"{dots}   poziom {level}/{len(perk.costs)}   ·   "
                            f"{perk_effect(perk.id, level)} — maksimum",
                            f"{dots}   level {level}/{len(perk.costs)}   ·   "
                            f"{perk_effect(perk.id, level)} — max",
                        )
                    )
                    row.set_action(tr("Maksimum", "Max"))
                    row.set_enabled(False)
                    continue
                row.set_status(
                    tr(
                        f"{dots}   poziom {level}/{len(perk.costs)}   ·   teraz: "
                        f"{perk_effect(perk.id, level)}   →   po kupnie: "
                        f"{perk_effect(perk.id, level + 1)}",
                        f"{dots}   level {level}/{len(perk.costs)}   ·   now: "
                        f"{perk_effect(perk.id, level)}   →   after: "
                        f"{perk_effect(perk.id, level + 1)}",
                    )
                )
                row.set_action(tr(f"{cost} pkt", f"{cost} pts"))
                row.set_enabled(self.state.prestige_available() >= cost)

        def buy(perk: Perk) -> None:
            spent = self.state.buy_perk(perk)
            if not spent:
                self.audio.play("error")
                return
            self.audio.play("buy")
            save_state(self.state)
            paint()
            self._after_change()
            if self.state.account.get("token"):
                self._push_cloud()
            self._toast(
                tr(
                    f"{loc(perk.name, perk.en)}: poziom {self.state.perk_level(perk.id)}",
                    f"{loc(perk.name, perk.en)}: level {self.state.perk_level(perk.id)}",
                )
            )

        for perk in PERKS:
            row = ui_rows.DialogRow(
                body,
                title=loc(perk.name, perk.en),
                desc=loc(perk.desc, perk.en_desc),
                icon_name=PERK_ICONS.get(perk.id, "star"),
                action=" ",
                status=" ",
                command=lambda p=perk: buy(p),
                height=112,
            )
            row.pack(fill="x", pady=(0, 6))
            rows[perk.id] = row

        paint()
        footer = tk.Frame(body, bg=PANEL)
        footer.pack(fill="x", pady=(6, 0))
        self._button(footer, tr("Zamknij", "Close"), window.destroy, fg=MUTED).pack(side="left")

        panel.fit()
        window.update_idletasks()
        x = self.root.winfo_x() + max(0, (self.root.winfo_width() - window.winfo_reqwidth()) // 2)
        y = self.root.winfo_y() + max(0, (self.root.winfo_height() - window.winfo_reqheight()) // 3)
        window.geometry(f"+{x}+{y}")

    def _restore_backup(self, index: int, window: tk.Toplevel | None = None) -> None:
        """Wczytuje ustawienia i login z kopii — postępu gry to nie dotyczy."""
        path = save_backup_path(index)
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self._toast(tr("Nie udało się odczytać tej kopii", "Could not read that backup"))
            return
        if window is not None and window.winfo_exists():
            window.destroy()
        restored = parse_state(raw if isinstance(raw, dict) else {})
        self.state.settings = restored.settings
        if restored.account:
            self.state.account = restored.account
        save_state(self.state)
        code = str(self.state.settings.get("lang") or "pl")
        if code != LANG:
            set_language(code)
        self.audio.settings = self.state.settings
        self.audio.set_level(int(self.state.settings["volume"]))
        self.audio.set_sfx_level(int(self.state.settings["sfx_volume"]))
        self._rebuild_ui()
        self._refresh_account_ui()
        self._toast(
            tr("Przywrócono ustawienia i login z kopii", "Settings and login restored from the backup")
        )
        if str(self.state.account.get("token") or ""):
            self._restore_from_cloud()
        self._after_change()

    # --- odzyskiwanie hasła ---

    def _open_recover_window(self) -> None:
        if self._recover_dialog is not None and self._recover_dialog.winfo_exists():
            self._recover_dialog.lift()
            self._recover_dialog.focus_force()
            return

        window = tk.Toplevel(self.root)
        window.title(tr("Odzyskiwanie hasła", "Password recovery"))
        window.configure(bg=PANEL)
        window.resizable(False, False)
        window.transient(self.root)
        window.protocol("WM_DELETE_WINDOW", self._close_recover_window)
        self._recover_dialog = window

        panel = ui_rows.DialogPanel(
            window,
            tr("Nowe hasło z kodu", "New password from a code"),
            tr(
                "Wpisz nazwę konta, kod odzyskiwania i nowe hasło. Kod dostałeś przy zakładaniu "
                "konta; nowy wygenerujesz w Ustawieniach.",
                "Type the account name, your recovery code and a new password. You got the code "
                "when you created the account; you can create a new one in Settings.",
            ),
            "key",
            accent=GOLD_SOFT,
        )
        panel.pack()
        body = panel.body

        self.recover_name_entry = self._dialog_entry(body, tr("Nazwa konta", "Account name"))
        self.recover_name_entry.insert(0, str(self.state.account.get("name") or ""))
        self.recover_code_entry = self._dialog_entry(body, tr("Kod odzyskiwania", "Recovery code"))
        self.recover_password_entry = self._dialog_entry(
            body,
            tr("Nowe hasło (min. 6 znaków)", "New password (min. 6 characters)"),
            show="•",
        )

        self.recover_dialog_error = tk.Label(
            body,
            text="",
            font=ui_font(9),
            fg=DANGER,
            justify="left",
            wraplength=round(392 * UI_SCALE),
            anchor="w",
        )
        self.recover_dialog_error.pack(fill="x", pady=(0, 10))

        buttons = tk.Frame(body)
        buttons.pack(fill="x")
        self.recover_dialog_buttons = {}
        for key, label, color, action in (
            ("submit", tr("Zmień hasło", "Change password"), GOLD, self._submit_recover),
            ("cancel", tr("Anuluj", "Cancel"), MUTED, self._close_recover_window),
        ):
            button = self._button(buttons, label, action, fg=color)
            button.pack(side="left", padx=(0, 6))
            self.recover_dialog_buttons[key] = button

        panel.fit()
        window.update_idletasks()
        width, height = window.winfo_reqwidth(), window.winfo_reqheight()
        x = self.root.winfo_x() + max(0, (self.root.winfo_width() - width) // 2)
        y = self.root.winfo_y() + max(0, (self.root.winfo_height() - height) // 3)
        window.geometry(f"+{x}+{y}")
        self.recover_code_entry.focus_set()

    def _close_recover_window(self) -> None:
        window = self._recover_dialog
        self._recover_dialog = None
        self.recover_name_entry = None
        self.recover_code_entry = None
        self.recover_password_entry = None
        self.recover_dialog_error = None
        self.recover_dialog_buttons = {}
        if window is not None and window.winfo_exists():
            window.destroy()

    def _submit_recover(self) -> None:
        if self._recovery_busy:
            return
        name = self.recover_name_entry.get().strip() if self.recover_name_entry else ""
        code = self.recover_code_entry.get().strip() if self.recover_code_entry else ""
        password = self.recover_password_entry.get() if self.recover_password_entry else ""
        error = self.recover_dialog_error
        if error is None:
            return
        if len(name) < 3 or " " in name:
            error.configure(
                text=tr("Nazwa: 3-20 znaków, bez spacji.", "Name: 3-20 characters, no spaces."),
                fg=DANGER,
            )
            return
        if len(code.replace("-", "").replace(" ", "")) < 8:
            error.configure(
                text=tr("Kod odzyskiwania ma 12 znaków.", "The recovery code has 12 characters."),
                fg=DANGER,
            )
            return
        if len(password) < 6:
            error.configure(
                text=tr(
                    "Hasło musi mieć co najmniej 6 znaków.",
                    "The password needs at least 6 characters.",
                ),
                fg=DANGER,
            )
            return
        error.configure(text=tr("Łączę z serwerem kont…", "Connecting to the account server…"), fg=INFO)
        for button in self.recover_dialog_buttons.values():
            button.configure(state="disabled")
        self._recovery_busy = True
        threading.Thread(
            target=self._recover_worker, args=(name, code, password), daemon=True
        ).start()

    def _recover_worker(self, name: str, code: str, password: str) -> None:
        try:
            self._sync_result = ("recover", account_recover(name, code, password))
        except AccountError as exc:
            self._sync_result = ("recover_error", exc)

    def _on_recovered(self, result: dict) -> None:
        self._recovery_busy = False
        self._close_recover_window()
        self._close_account_window()
        self.state.account = {
            "name": str(result.get("name") or ""),
            "token": str(result.get("token") or ""),
            "last_sync": time.time(),
        }
        save_state(self.state)
        self._refresh_account_ui()
        code = str(result.get("recovery") or "").strip()
        if code:
            self._show_recovery_code(code, tr("Nowe hasło ustawione", "New password set"))
        self._toast(tr("Hasło zmienione", "Password changed"))
        self._restore_from_cloud()
        self._after_change()

    def _on_recover_failed(self, exc: AccountError) -> None:
        self._recovery_busy = False
        for button in self.recover_dialog_buttons.values():
            if button.winfo_exists():
                button.configure(state="normal")
        error = self.recover_dialog_error
        if error is not None and error.winfo_exists():
            error.configure(text=str(exc), fg=DANGER)

    def _request_recovery_code(self) -> None:
        """Nowy kod odzyskiwania — stary przestaje działać."""
        token = str(self.state.account.get("token") or "")
        if not token:
            self._open_account_window()
            return
        if self._recovery_busy:
            self._toast(tr("Operacja już trwa", "An operation is already running"))
            return
        self._recovery_busy = True
        self._set_account_status(
            tr("Tworzę nowy kod odzyskiwania…", "Creating a new recovery code…"), INFO
        )
        threading.Thread(target=self._recovery_worker, args=(token,), daemon=True).start()

    def _recovery_worker(self, token: str) -> None:
        try:
            self._sync_result = ("recovery_code", account_recovery(token))
        except AccountError as exc:
            self._sync_result = ("recovery_error", exc)

    def _on_recovery_code(self, result: dict) -> None:
        self._recovery_busy = False
        self._refresh_account_ui()
        code = str(result.get("recovery") or "").strip()
        if not code:
            self._toast(tr("Serwer nie zwrócił kodu", "The server returned no code"))
            return
        self._show_recovery_code(code)

    def _on_recovery_failed(self, exc: AccountError) -> None:
        self._recovery_busy = False
        self._forget_dead_token(exc)
        self._refresh_account_ui()
        self._toast(
            tr(f"Nie udało się utworzyć kodu: {exc}", f"Could not create the code: {exc}")
        )

    def _show_recovery_code(self, code: str, headline: str = "") -> None:
        """Okno z kodem odzyskiwania — widoczne raz, więc z przyciskiem „Kopiuj”."""
        if self._code_dialog is not None and self._code_dialog.winfo_exists():
            self._code_dialog.destroy()
        window = tk.Toplevel(self.root)
        window.title(tr("Kod odzyskiwania", "Recovery code"))
        window.configure(bg=PANEL)
        window.resizable(False, False)
        window.transient(self.root)
        self._code_dialog = window

        panel = ui_rows.DialogPanel(
            window,
            headline or tr("Twój kod odzyskiwania", "Your recovery code"),
            tr(
                "Zapisz go poza grą (kartka, menedżer haseł). Tym kodem zmienisz hasło, gdy je "
                "zapomnisz. Nowy kod unieważnia poprzedni.",
                "Save it outside the game (a note, a password manager). Use it to change your "
                "password if you forget it. A new code cancels the previous one.",
            ),
            "key",
            width=430,
            accent=GOLD,
        )
        panel.pack()
        body = panel.body

        entry = tk.Entry(
            body,
            font=ui_mono(15, "bold"),
            fg=GOLD,
            bg=CHIP_BG,
            readonlybackground=CHIP_BG,
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=LINE,
            justify="center",
            width=24,
        )
        entry.insert(0, code)
        entry.configure(state="readonly")
        entry.pack(fill="x", ipady=8, pady=(0, 12))
        self._code_entry = entry

        row = tk.Frame(body, bg=PANEL)
        row.pack(fill="x")
        self._button(row, tr("Kopiuj", "Copy"), lambda: self._copy_recovery(code), fg=INFO).pack(
            side="left", padx=(0, 6)
        )
        self._button(row, tr("Zamknij", "Close"), self._close_code_window, fg=MUTED).pack(
            side="left"
        )

        panel.fit()
        window.update_idletasks()
        x = self.root.winfo_x() + max(0, (self.root.winfo_width() - window.winfo_reqwidth()) // 2)
        y = self.root.winfo_y() + max(0, (self.root.winfo_height() - window.winfo_reqheight()) // 3)
        window.geometry(f"+{x}+{y}")

    def _copy_recovery(self, code: str) -> None:
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(code)
            self._toast(tr("Kod skopiowany", "Code copied"))
        except tk.TclError:
            pass

    def _close_code_window(self) -> None:
        window = self._code_dialog
        self._code_dialog = None
        self._code_entry = None
        if window is not None and window.winfo_exists():
            window.destroy()

    def _set_save_status(self, text: str) -> None:
        """Pasek pod przyciskami: komunikat o zapisie pojawia się i znika razem z operacją."""
        label = self.save_status
        if label is not None and label.winfo_exists():
            label.set_text(text)

    def _save_now(self) -> None:
        save_state(self.state)
        if self.state.account.get("token"):
            self._set_save_status(tr("Zapisywanie postępu na koncie…", "Saving progress to your account…"))
            self._push_cloud(force=True, manual=True)
        else:
            self._set_save_status("")
            self._toast(
                tr(
                    "Zapisano lokalnie — postęp trzyma konto po zalogowaniu",
                    "Saved locally — progress lives on your account once you log in",
                )
            )

    # --- zakładki ---

    def _tab_hover(self, key: str, button: TabButton, hover: bool) -> None:
        """Zakładka rozjaśnia się pod kursorem, ale aktywna zostaje złota."""
        if key == getattr(self, "_current_tab", ""):
            return
        button.set_hover(hover)

    def _select_tab(self, key: str) -> None:
        self._ensure_tab_built(key)
        previous = getattr(self, "_current_tab", None)
        self._current_tab = key
        # tkraise jest tańsze od mapowania jednej zakładki: grid_remove wymuszał
        # pełny relayout sklepu i dawał p95 ~90 ms zamiast ~33 ms
        self.tabs[key].tkraise()
        if previous is not None and previous != key and getattr(self, "audio", None) is not None:
            self.audio.play("tab")
        for name, button in self.tab_buttons.items():
            button.set_active(name == key)
        self._move_underline(key)
        if key == "players":
            self._refresh_players()
        # odśwież pokazaną zakładkę; refresh sam pomija ukryte
        self.refresh()
        if previous != key:
            self._pulse_tab_in(key)

    def _tab_rows(self, key: str) -> list:
        """Wiersze zakładki, które po wejściu mają się rozjaśnić."""
        sources = {
            "upgrades": lambda: self.rows.values(),
            "worlds": lambda: self.world_rows.values(),
            "quests": lambda: [*self.quest_rows.values(), *self.daily_rows.values()],
            "achievements": lambda: self.achievement_rows.values(),
        }
        source = sources.get(key)
        if source is None:
            return []
        try:
            return list(source())
        except AttributeError:  # zakładka jeszcze nie zbudowana
            return []

    def _pulse_tab_in(self, key: str) -> None:
        """Nowa zakładka wjeżdża: karty rozjaśniają się jedna po drugiej.

        Tk nie umie przenikać jednego widgetu w drugi, a podmiana mapy zakładek
        kosztowała ~90 ms — dlatego zamiast cross-fade lista dostaje schodkowe
        rozjaśnienie, czyli ten sam efekt „treść się pojawiła”, bez relayoutu.
        """
        if not self.state.settings.get("animations", True):
            return
        for index, row in enumerate(self._tab_rows(key)[:8]):
            def fire(target=row) -> None:
                try:
                    if target.winfo_exists():
                        target.pulse()
                except tk.TclError:
                    return

            try:
                self.root.after(index * 18, fire)
            except tk.TclError:  # pragma: no cover - okno już zamknięte
                return

    def _move_underline(self, key: str) -> None:
        button = self.tab_buttons[key]
        width = button.winfo_width()
        if width <= 1:
            width = button.winfo_reqwidth()
        self._underline_target = (float(button.winfo_x()), float(width))
        # szybkie klikanie zakładek uruchamiało kilka animacji naraz i podkreślenie
        # skakało między nimi — nowa zmiana podmienia krok tej samej animacji
        if not self.state.settings.get("animations", True):
            self.animator.stop("underline")
            x, w = self._underline_target
            self._set_underline(x, w)
            return
        self.animator.track(
            "underline", self._underline_anim, every_ms=FRAME_MS, owner=self.root, tag="app"
        )

    def _set_underline(self, x: float, width: float) -> None:
        """Stawia złoty pasek pod zakładką; szerokość kwantyzowana pod cache."""
        quantized = max(0, round(max(0.0, width) / 4) * 4)
        if quantized != self._underline_px:
            self._underline_px = quantized
            self._underline_art = ui_gfx.underline(quantized, 3) if quantized >= 4 else None
            self.tab_underline.itemconfigure(
                self._underline_item, image=self._underline_art or ""
            )
        self.tab_underline.coords(self._underline_item, round(x), 0)

    def _underline_anim(self, dt: float) -> bool:
        """Podkreślenie zakładki sunie do celu i samo się zatrzymuje."""
        try:
            coords = self.tab_underline.coords(self._underline_item)
        except tk.TclError:
            return False
        x = float(coords[0]) if coords else 0.0
        width = float(self._underline_px)
        target_x, target_w = self._underline_target
        k = 1.0 - (1.0 - 0.55) ** (dt / FRAME_S)
        next_x = x + (target_x - x) * k
        next_w = width + (target_w - width) * k
        try:
            self._set_underline(next_x, next_w)
        except tk.TclError:
            return False
        return abs(target_x - next_x) > 1.0 or abs(target_w - next_w) > 1.0

    def set_buy_mode(self, mode: int | None) -> None:
        self.buy_mode = mode
        self.refresh()

    # --- światy ---

    def select_world(self, world_id: str) -> None:
        world = WORLD_BY_ID.get(world_id)
        if world is None:
            return
        if world.id not in self.state.worlds:
            if not self.state.buy_world(world):
                name = loc(world.name, world.en)
                if self.state.world_unlocked(world):
                    self._toast(
                        tr(
                            f"{name}: brakuje {fmt(self.state.world_price(world) - self.state.coins)}"
                            " monet",
                            f"{name}: {fmt(self.state.world_price(world) - self.state.coins)}"
                            " coins missing",
                        )
                    )
                else:
                    need = world.rebirths - self.state.prestige
                    self._toast(
                        tr(
                            f"{name}: potrzeba {world.rebirths} pkt prestiżu "
                            f"(brakuje {need}) — zrób rebirth",
                            f"{name}: needs {world.rebirths} rebirth points "
                            f"({need} missing) — do a rebirth",
                        )
                    )
                self.audio.play("error")
                return
            self.audio.play("world")
            self._after_change()
            save_state(self.state)
            self._toast(
                tr(
                    f"Kupiłeś {loc(world.name, world.en)} — dochód ×{fmt(world.multiplier)}",
                    f"You bought {loc(world.name, world.en)} — income ×{fmt(world.multiplier)}",
                )
            )
            card = self.world_rows.get(world.id)
            if card is not None:
                card.pulse()
            self._cinematic_later(lambda: self._reveal_world(world))
            return
        previous = self.state.world_info()
        if self.state.world_id == world.id:
            return
        self.state.world_id = world.id
        self._after_change()
        save_state(self.state)
        self._toast(
            tr(
                f"Świat: {loc(world.name, world.en)} — dochód ×{fmt(world.multiplier)}",
                f"World: {loc(world.name, world.en)} — income ×{fmt(world.multiplier)}",
            )
        )
        self.audio.play("buy")
        card = self.world_rows.get(world.id)
        if card is not None:
            card.pulse()
        if previous.id != world.id:
            self._cinematic_later(lambda: self._travel_world(world, previous))

    # --- cinematic: odkrycie świata i podróż ---

    @property
    def _kicker_reveal(self) -> str:
        return tr("O D K R Y C I E", "D I S C O V E R Y")

    @property
    def _kicker_travel(self) -> str:
        return tr("P O D R Ó Ż", "T R A V E L")

    @property
    def _skip_label(self) -> str:
        return tr("Pomiń  ·  Esc", "Skip  ·  Esc")

    def _cinematic_scale(self) -> float:
        """Niższa jakość efektów skraca scenę, ale nie zmienia choreografii."""
        return {"low": 0.72, "medium": 0.88}.get(self._effect_quality(), 1.0)

    def _cinematic_stage_for(self) -> CelebrationStage:
        stage = self._cinematic_stage
        if stage is None:
            stage = CelebrationStage(self.root)
            self._cinematic_stage = stage
        return stage

    def _finish_cinematic(self) -> None:
        self._cancel_cinematic_timer()
        shot = getattr(self, "_cinematic", None)
        self._cinematic = None
        if shot is not None:
            shot.finish()

    def _cancel_cinematic_timer(self) -> None:
        if self._cinematic_timer is None:
            return
        try:
            self.root.after_cancel(self._cinematic_timer)
        except (tk.TclError, ValueError):  # pragma: no cover - okno zamknięte
            pass
        self._cinematic_timer = None

    def _cinematic_later(self, build) -> None:
        """Buduje scenę dopiero, gdy karta świata już pulsuje na ekranie.

        Pulsowanie jest rysowane od razu (update_idletasks), a ciężki wypiek
        sceny startuje w następnej klatce — gracz widzi reakcję na kliknięcie,
        zanim gra zamarznie na czas wypieku.
        """
        self._cancel_cinematic_timer()
        self.root.update_idletasks()
        if not self.root.winfo_exists():  # pragma: no cover - okno zamknięte
            return
        self._cinematic_timer = self.root.after(CINEMA_BUILD_MS, lambda: self._run_cinematic(build))

    def _run_cinematic(self, build) -> None:
        self._cinematic_timer = None
        build()

    def _clear_cinematic(self) -> None:
        self._cinematic = None

    def _reveal_world(self, world: World) -> None:
        """Pełnoekranowe odkrycie kupionego świata (4–6 s)."""
        self._finish_cinematic()
        coin = self.coin
        coin.pop()
        coin.ripple()
        coin.burst(coin._size / 2, coin._size / 2, world.shine, 26)
        if not self.state.settings.get("animations", True):
            return
        self._cinematic = ui_cinematic.WorldReveal(
            self._cinematic_stage_for(),
            self.animator,
            assets=ASSETS_DIR,
            world_id=world.id,
            accent=world.coin,
            title=loc(world.name, world.en),
            subtitle=loc(world.desc, world.en_desc),
            chip=tr(
                f"dochód ×{fmt(world.multiplier)}",
                f"income ×{fmt(world.multiplier)}",
            ),
            kicker=self._kicker_reveal,
            skip_label=self._skip_label,
            duration_scale=self._cinematic_scale(),
            on_done=self._clear_cinematic,
        )
        if getattr(self._cinematic, "_closed", False):
            self._cinematic = None

    def _travel_world(self, world: World, previous: World) -> None:
        """Krótka podróż między światami (1,6–2,4 s) — inna scena niż zakup."""
        self._finish_cinematic()
        if not self.state.settings.get("animations", True):
            return
        if previous.id == world.id:
            return
        self._cinematic = ui_cinematic.WorldTravel(
            self._cinematic_stage_for(),
            self.animator,
            assets=ASSETS_DIR,
            world_id=world.id,
            accent=world.coin,
            source_accent=previous.coin,
            source_id=previous.id,
            title=loc(world.name, world.en),
            subtitle=loc(world.desc, world.en_desc),
            chip=tr(
                f"dochód ×{fmt(world.multiplier)}",
                f"income ×{fmt(world.multiplier)}",
            ),
            kicker=self._kicker_travel,
            skip_label=self._skip_label,
            duration_scale=self._cinematic_scale(),
            on_done=self._clear_cinematic,
        )
        if getattr(self._cinematic, "_closed", False):
            self._cinematic = None

    def _celebrate_world(self, world: World) -> None:
        """Pokazuje efekt kupna świata (iskry, fale, karta) na chwilę nad grą."""
        if self._celebration is not None:
            self._celebration._finish()
            self._celebration = None

        coin = self.coin
        coin.pop()
        coin.ripple()
        coin.burst(coin._size / 2, coin._size / 2, world.shine, 26)

        if not self.state.settings.get("animations", True):
            return
        self.root.after(60, lambda: self._start_celebration(world))

    def _start_celebration(self, world: World) -> None:
        if self._celebration is not None:
            return
        celebration = WorldCelebration(self, world)
        # gdy system nie ma przezroczystych okien, efekt kończy się od razu
        self._celebration = None if celebration._closed else celebration

    # --- odświeżanie ---

    def refresh(self) -> None:
        state = self.state
        now = time.time()
        income = state.income()

        target = state.coins
        if state.settings.get("animations", True):
            self._shown_coins += (target - self._shown_coins) * 0.35
            if abs(target - self._shown_coins) <= max(0.5, abs(target) * 0.002):
                self._shown_coins = target
        else:
            self._shown_coins = target
        self.coins_display.set_coins(fmt(self._shown_coins))
        self.coins_display.set_unit(tr("monet", "coins"))

        boost_text = ""
        if state.boost_active():
            boost_text = tr(
                f"×{int(BOOST_MULTIPLIER)} jeszcze {format_clock(state.boost_until - now)} s",
                f"×{int(BOOST_MULTIPLIER)} for {format_clock(state.boost_until - now)} s",
            )
        self.coins_display.set_rate(
            f"+{fmt(income)} / s",
            tr(f"klik +{fmt(state.click_value())}", f"click +{fmt(state.click_value())}"),
            " · ".join(part for part in (boost_text, state.event_name) if part),
        )

        world = state.world_info()
        self.world_header.set_world(
            loc(world.name, world.en),
            tr(f"dochód ×{fmt(world.multiplier)}", f"income ×{fmt(world.multiplier)}"),
            loc(world.desc, world.en_desc),
        )
        if world.id != self._palette_id:
            self._palette_id = world.id
            self.coin.set_world(world)
            self._apply_world_background(world.id)
            if getattr(self, "audio", None) is not None:
                self.audio.set_world(world.id)
            if world.id != self._planet_world:
                self._planet_world = world.id
                planet_name = f"planet_{world.id}.png"
                planet = scaled_image(planet_name, width=max(1, round(112 * UI_SCALE)))
                if planet is not None:
                    self._planet_art = planet
                    # Ta sama planeta trafia też do banera świata, po prawej
                    # stronie — duża, czytelna grafika zamiast samego kadru tła.
                    banner_h = self.world_banner.winfo_height() or 120
                    if banner_h < 60:
                        banner_h = 120
                    # w niskim oknie baner jest niższy — planeta też musi się zmieścić
                    banner_planet = scaled_image(
                        planet_name,
                        width=max(
                            1,
                            round((112 if banner_h >= 110 * UI_SCALE else 75) * UI_SCALE),
                        ),
                    )
                    self._banner_planet_art = banner_planet
                    if self._banner_planet_item is None:
                        self._banner_planet_item = self.world_banner.create_image(
                            356, banner_h / 2, image=banner_planet, anchor="center"
                        )
                    else:
                        self.world_banner.itemconfigure(
                            self._banner_planet_item, image=banner_planet
                        )
                    self.world_banner.tag_raise(self._banner_planet_item)

        # teksty na paskach zmieniają się rzadko — nie ruszamy ich co klatkę
        chip_text = tr(
            f"mnożnik ×{fmt(state.global_multiplier() * state.boost_multiplier())}",
            f"multiplier ×{fmt(state.global_multiplier() * state.boost_multiplier())}",
        )
        if chip_text != getattr(self, "_chip_cache", None):
            self._chip_cache = chip_text
            self.top_bar.set_multiplier(chip_text)
        footer_text = tr(
            f"Zebrano łącznie {fmt(state.total_earned)}   ·   kliknięć {fmt(state.clicks)}"
            f"   ·   {fmt(income)} / s",
            f"Earned in total {fmt(state.total_earned)}   ·   clicks {fmt(state.clicks)}"
            f"   ·   {fmt(income)} / s",
        )
        if footer_text != getattr(self, "_footer_cache", None):
            self._footer_cache = footer_text
            self.status_strip.set_left(footer_text)

        # ukryte zakładki nie marnują klatek: odświeżamy tylko widoczną,
        # a pozostałe nadrobią przy swoim _select_tab
        tab = getattr(self, "_current_tab", None)
        if tab == "upgrades":
            for upgrade in UPGRADES:
                level = state.levels[upgrade.id]
                count = self._effective_count(upgrade)
                cost = bulk_cost(upgrade, level, count)
                self.rows[upgrade.id].refresh(level, cost, state.coins >= cost, count)

        owned_worlds = state.unlocked_worlds()
        owned_ids = {w.id for w in owned_worlds}
        if tab == "worlds":
            for w in WORLDS:
                self.world_rows[w.id].refresh(
                    w.id in owned_ids,
                    w.id == state.world_id,
                    state.coins,
                    state.prestige,
                )
            set_text(
                self.world_summary,
                tr(
                    f"Światy {len(owned_worlds)} / {len(WORLDS)}"
                    f"   ·   prestiż {state.prestige} pkt ({state.prestige_available()} do wydania)",
                    f"Worlds {len(owned_worlds)} / {len(WORLDS)}"
                    f"   ·   points {state.prestige} ({state.prestige_available()} to spend)",
                ),
            )

        # same liczby do podsumowań: zbiory są tanie, wiersze już nie
        quest_done = sum(1 for quest in QUESTS if quest.id in state.quests)
        unlocked_count = sum(1 for ach in ACHIEVEMENTS if ach.id in state.achievements)

        if tab == "quests" and self._daily_box is not None and state.quest_day != self._quest_day:
            self._rebuild_daily_rows()
        if tab == "quests":
            for quest in state.active_daily_quests():
                row = self.daily_rows.get(quest.id)
                if row is not None:
                    row.refresh(
                        quest.id in state.daily_done, state.daily_progress(quest), quest.target
                    )
            weekly_row = self.daily_rows.get(WEEKLY_QUEST.id)
            if weekly_row is not None:
                weekly_row.refresh(
                    state.weekly_done,
                    state.daily_progress(WEEKLY_QUEST, weekly=True),
                    WEEKLY_QUEST.target,
                )
            if state.event_quest:
                event_row = self.daily_rows.get(str(state.event_quest.get("id") or "event"))
                if event_row is not None:
                    event_row.refresh(
                        state.event_done,
                        state.event_quest_progress(),
                        as_number(state.event_quest.get("target")),
                    )
            for quest in QUESTS:
                self.quest_rows[quest.id].refresh(
                    quest.id in state.quests, quest.progress(state), quest.target
                )
            set_text(
                self.quest_summary,
                tr(
                    f"Ukończone {quest_done} / {len(QUESTS)}"
                    f"   ·   każdy daje +{int(QUEST_BONUS * 100)}% dochodu",
                    f"Completed {quest_done} / {len(QUESTS)}"
                    f"   ·   each one gives +{int(QUEST_BONUS * 100)}% income",
                ),
            )

        if tab == "achievements":
            for achievement in ACHIEVEMENTS:
                self.achievement_rows[achievement.id].refresh(
                    achievement.id in state.achievements
                )
            set_text(
                self.ach_summary,
                tr(
                    f"Odblokowane {unlocked_count} / {len(ACHIEVEMENTS)}"
                    f"   ·   każde daje +{int(ACHIEVEMENT_BONUS * 100)}% dochodu",
                    f"Unlocked {unlocked_count} / {len(ACHIEVEMENTS)}"
                    f"   ·   each one gives +{int(ACHIEVEMENT_BONUS * 100)}% income",
                ),
            )

        if tab == "upgrades":
            for mode, button in self.mode_buttons.items():
                button.set_active(mode == self.buy_mode)

        self._refresh_buttons(now)
        self._refresh_daily_button()
        self._refresh_goal()

        if tab == "stats":
            cards = self.stat_cards
            cards["world"].set_value(f"{loc(world.name, world.en)} (×{fmt(world.multiplier)})")
            cards["run"].set_value(fmt(state.run_earned))
            cards["total"].set_value(fmt(state.total_earned))
            cards["clicks"].set_value(fmt(state.clicks))
            cards["income"].set_value(f"{fmt(income)} / s")
            cards["click"].set_value(fmt(state.click_value()))
            cards["mult"].set_value(f"×{fmt(state.global_multiplier() * state.boost_multiplier())}")
            cards["prestige"].set_value(
                f"{state.prestige}  (+{fmt(state.prestige * PRESTIGE_BONUS * 100)}%)"
            )
            cards["ach"].set_value(f"{unlocked_count} / {len(ACHIEVEMENTS)}")
            cards["quests"].set_value(f"{quest_done} / {len(QUESTS)}")
            cards["purchases"].set_value(fmt(state.purchases))
            cards["time"].set_value(format_duration(state.playtime))

    def _open_url(self, url: str) -> None:
        """Otwiera adres w domyslnej przegladarce (fallback: systemowy startfile)."""
        try:
            if webbrowser.open(url, new=2):
                return
        except Exception:
            pass
        try:
            os.startfile(url)  # type: ignore[attr-defined]
        except Exception:
            pass

    def _open_discord(self) -> None:
        """Otwiera serwer Discord gry w domyslnej przegladarce."""
        self._open_url(DISCORD_URL)

    def _open_tiktok(self) -> None:
        """Otwiera profil TikTok gry w domyslnej przegladarce."""
        self._open_url(TIKTOK_URL)

    def _open_download_page(self) -> None:
        """Otwiera stronę wydania, gdy automatyczne pobranie nie działa."""
        self._close_modal()
        self._open_url(DOWNLOAD_PAGE)

    # --- raporty błędów ---

    def _report_payload(self, kind: str, text: str) -> dict:
        return {
            "kind": kind,
            "version": GAME_VERSION,
            "platform": f"{sys.platform} {os.name}",
            "python": sys.version.split()[0],
            "message": text[-4000:],
            "actions": "\n".join(self._actions[-12:])[-2000:],
        }

    def _send_report(self, kind: str, text: str) -> None:
        payload = self._report_payload(kind, text)
        append_error_log(json.dumps(payload, ensure_ascii=False))
        threading.Thread(target=post_report, args=(payload,), daemon=True).start()

    def _on_unhandled(self, exc_type, exc, tb) -> None:  # noqa: ANN001 - excepthook
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        self._send_report("crash", text)
        try:
            self._toast(
                tr(
                    "Wystąpił błąd — raport poszedł na serwer",
                    "Something broke — a report was sent",
                )
            )
        except Exception:
            pass

    def _on_tk_error(self, exc_type, exc, tb) -> None:  # noqa: ANN001 - Tk hook
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        self._send_report("tk", text)

    def _flush_error_log(self) -> None:
        """Wysyła raporty, których nie udało się wysłać przy poprzednim uruchomieniu."""
        text = read_error_log()
        if not text:
            return
        for chunk in text.split("\n---\n"):
            chunk = chunk.strip()
            if not chunk:
                continue
            try:
                payload = json.loads(chunk)
            except ValueError:
                continue
            if isinstance(payload, dict):
                threading.Thread(target=post_report, args=(payload,), daemon=True).start()
        clear_error_log()

    # --- skróty klawiszowe ---

    def _on_hotkey(self, event: tk.Event) -> None:
        """1-7 zakładki, D nagroda dzienna, F1 pomoc - poza polami tekstowymi."""
        focus = self.root.focus_get()
        if focus is not None:
            try:
                if str(focus.winfo_class()) in ("Entry", "TEntry", "Text", "Spinbox", "TCombobox"):
                    return  # ktoś właśnie pisze w polu tekstowym
            except tk.TclError:  # pragma: no cover - widget już zniknął
                pass
        if self._dialog_open():
            return  # pod okienkiem skróty nie mogą klikać ani zmieniać zakładek
        key = str(getattr(event, "keysym", "") or "")
        if key == "F1":
            self._show_help()
            return
        if key.lower() == "d":
            self._claim_daily()
            return
        if key in "12345678":
            keys = list(self.tabs.keys())
            index = int(key) - 1
            if 0 <= index < len(keys):
                self._select_tab(keys[index])

    def _dialog_open(self) -> bool:
        """Czy na wierzchu jest nasze okno: modal albo okno konta/odzyskiwania/kodu/pomocy."""
        if self._modal is not None:
            return True
        for name in (
            "_account_dialog",
            "_recover_dialog",
            "_code_dialog",
            "_snapshots_dialog",
            "_help_dialog",
        ):
            window = getattr(self, name, None)
            if window is None:
                continue
            try:
                if window.winfo_exists():
                    return True
            except tk.TclError:
                pass
        return False

    def _show_help(self) -> None:
        existing = self._help_dialog
        if existing is not None:
            try:
                if existing.winfo_exists():
                    existing.lift()
                    existing.focus_force()
                    return
            except tk.TclError:
                pass
        window = tk.Toplevel(self.root)
        window.title(tr("Skróty i pomoc", "Shortcuts and help"))
        window.configure(bg=PANEL)
        window.resizable(False, False)
        window.transient(self.root)

        panel = ui_rows.DialogPanel(
            window,
            tr("Skróty i pomoc", "Shortcuts and help"),
            tr(
                "Wszystko zrobisz też myszką — skróty tylko przyspieszają grę.",
                "Everything works with the mouse too — shortcuts just speed it up.",
            ),
            "info",
            width=470,
            accent=GOLD_SOFT,
        )
        panel.pack()
        body = panel.body
        for key, desc in (
            (tr("Spacja", "Space"), tr("kliknięcie monety", "click the coin")),
            ("R", tr("szał klikania", "click frenzy")),
            ("1-7", tr("przełączanie zakładek", "switch tabs")),
            ("D", tr("nagroda dzienna", "daily reward")),
            ("F1", tr("ta pomoc", "this help")),
            ("F11", tr("pełny ekran", "full screen")),
        ):
            ui_rows.DialogRow(
                body, title=desc, icon_name="", action=key, height=50
            ).pack(fill="x", pady=(0, 4))

        footer = tk.Frame(body, bg=PANEL)
        footer.pack(fill="x", pady=(6, 0))
        self._button(footer, tr("Zamknij", "Close"), window.destroy, fg=MUTED).pack(side="left")

        self._help_dialog = window
        window.bind("<Destroy>", self._forget_help)
        panel.fit()
        window.update_idletasks()
        x = self.root.winfo_x() + max(0, (self.root.winfo_width() - window.winfo_reqwidth()) // 2)
        y = self.root.winfo_y() + max(0, (self.root.winfo_height() - window.winfo_reqheight()) // 3)
        window.geometry(f"+{x}+{y}")

    def _forget_help(self, _event: object = None) -> None:
        """Zapomina okno pomocy dopiero, gdy naprawdę zniknęło (Destroy leci też od dzieci)."""
        window = self._help_dialog
        if window is not None:
            try:
                if window.winfo_exists():
                    return
            except tk.TclError:
                pass
        self._help_dialog = None

    # --- karta "co dalej" ---

    def _goal_target(self) -> tuple[str, str]:
        """Jedna podpowiedź, co teraz najbardziej posunie grę: (tekst, zakładka)."""
        state = self.state

        # 1. quest dnia najbliżej celu
        best: tuple[float, DailyQuest] | None = None
        for quest in state.active_daily_quests():
            if quest.id in state.daily_done or quest.target <= 0:
                continue
            ratio = state.daily_progress(quest) / quest.target
            if best is None or ratio > best[0]:
                best = (ratio, quest)
        # quest pokazujemy dopiero, gdy jest blisko celu - inaczej karta "co dalej"
        # w kółko pokazywała świeży quest dnia i nigdy nie podpowiadała świata
        if best is not None and best[0] >= 0.5:
            quest = best[1]
            current = min(quest.target, state.daily_progress(quest))
            return (
                tr(
                    f"Quest dnia: {loc(quest.name, quest.en)} - {fmt(current)} / {fmt(quest.target)}",
                    f"Daily quest: {loc(quest.name, quest.en)} - {fmt(current)} / {fmt(quest.target)}",
                ),
                "quests",
            )

        # 2. następny świat z mapy
        owned = {world.id for world in state.unlocked_worlds()}
        for world in WORLDS:
            if world.id in owned:
                continue
            name = loc(world.name, world.en)
            if not state.world_unlocked(world):
                return (
                    tr(
                        f"Zdobądź {world.rebirths} pkt prestiżu, żeby kupić: {name}",
                        f"Reach {world.rebirths} rebirth points to buy: {name}",
                    ),
                    "worlds",
                )
            price = state.world_price(world)
            return (
                tr(
                    f"Następny świat: {name} - {fmt(state.coins)} / {fmt(price)} monet",
                    f"Next world: {name} - {fmt(state.coins)} / {fmt(price)} coins",
                ),
                "worlds",
            )

        # 3. kolejny kamień milowy albo kolejny punkt prestiżu
        for quest in QUESTS:
            if quest.id in state.quests:
                continue
            current = min(quest.target, quest.progress(state))
            return (
                tr(
                    f"Następny quest: {loc(quest.name, quest.en)}"
                    f" - {fmt(current)} / {fmt(quest.target)}",
                    f"Next quest: {loc(quest.name, quest.en)}"
                    f" - {fmt(current)} / {fmt(quest.target)}",
                ),
                "quests",
            )
        threshold = state.prestige_next_threshold()
        return (
            tr(
                f"Zbierz {fmt(threshold)} monet na kolejny punkt prestiżu"
                f" (masz {fmt(state.coins)})",
                f"Collect {fmt(threshold)} coins for the next rebirth point"
                f" (you have {fmt(state.coins)})",
            ),
            "worlds",
        )

    def _go_goal(self) -> None:
        self._select_tab(self._goal_tab)

    def _refresh_goal(self) -> None:
        """Karta "co dalej" - w miejscu porad, gdy onboarding jest już zamknięty."""
        card = getattr(self, "goal_card", None)
        if card is None:
            return
        if self.state.onboard < len(ONBOARD_STEPS):
            if self._goal_visible:
                self._goal_visible = False
                card.grid_remove()
            return
        now = time.time()
        if self._goal_visible and now - self._goal_at < 0.5:
            return
        self._goal_at = now
        text, tab = self._goal_target()
        self._goal_tab = tab
        if text != self._goal_text:
            self._goal_text = text
            card.set_text(text)
        if not self._goal_visible:
            self._goal_visible = True
            card.grid()

    def _refresh_buttons(self, now: float) -> None:
        self._tick_creator_bonus()
        if self.state.boost_active():
            set_text(
                self.boost_button,
                tr(
                    f"Szał ×{int(BOOST_MULTIPLIER)} — {format_clock(self.state.boost_until - now)} s",
                    f"Frenzy ×{int(BOOST_MULTIPLIER)} — {format_clock(self.state.boost_until - now)} s",
                ),
            )
            self.boost_button.configure(state="disabled")
        elif now < self.state.boost_ready_at:
            set_text(
                self.boost_button,
                tr(
                    f"Szał — {format_clock(self.state.boost_ready_at - now)}",
                    f"Frenzy — {format_clock(self.state.boost_ready_at - now)}",
                ),
            )
            self.boost_button.configure(state="disabled")
        else:
            set_text(
                self.boost_button,
                tr(f"Szał ×{int(BOOST_MULTIPLIER)} (gotowy)", f"Frenzy ×{int(BOOST_MULTIPLIER)} (ready)"),
            )
            self.boost_button.configure(state="normal")

        gain = self.state.prestige_gain()
        threshold = self.state.prestige_next_threshold()

        if gain >= 1:
            set_text(self.prestige_button, f"Rebirth +{gain}")
            self.prestige_button.configure(state="normal")
            self.prestige_bar.set(self.state.prestige_progress(), gold=False)
            if gain >= PRESTIGE_MAX_GAIN:
                hint = tr(
                    f"Gotowe: +{gain} pkt (+{fmt(gain * PRESTIGE_BONUS * 100)}%) — "
                    "maksimum na jedno życie.",
                    f"Ready: +{gain} pts (+{fmt(gain * PRESTIGE_BONUS * 100)}%) — "
                    "the maximum for one life.",
                )
            else:
                hint = tr(
                    f"Gotowe: +{gain} pkt (+{fmt(gain * PRESTIGE_BONUS * 100)}%). "
                    f"Kolejny punkt przy {fmt(threshold)} monet na koncie.",
                    f"Ready: +{gain} pts (+{fmt(gain * PRESTIGE_BONUS * 100)}%). "
                    f"The next point at {fmt(threshold)} coins on the account.",
                )
            set_text(self.prestige_hint, hint)
        else:
            set_text(self.prestige_button, "Rebirth")
            self.prestige_button.configure(state="disabled")
            self.prestige_bar.set(self.state.prestige_progress(), gold=True)
            missing = max(0.0, threshold - self.state.coins)
            set_text(
                self.prestige_hint,
                tr(
                    f"Na koncie {fmt(self.state.coins)} / {fmt(threshold)} — "
                    f"brakuje {fmt(missing)} do +1 pkt.",
                    f"On the account {fmt(self.state.coins)} / {fmt(threshold)} — "
                    f"{fmt(missing)} missing for +1 pt.",
                ),
            )

        # arena mogła urosnąć (karta celu, pasek zapisu, dłuższa podpowiedź) —
        # wtedy siatka ściska wiersz monety, więc dociągamy jej rozmiar
        arena = getattr(self, "_arena", None)
        if arena is not None and arena.winfo_reqheight() > arena.winfo_height() + 2:
            self._fit_arena()

    # --- wydarzenia serwerowe ---

    def _refresh_events(self) -> None:
        """Co 10 minut sprawdza, czy trwa weekend ×2 albo boss-świat.

        Kolejne sprawdzenie planujemy już tutaj: nieudane pobranie nie może
        ubić pętli wydarzeń na resztę sesji. Wynik ma własny slot, więc nie
        nadpisuje wysyłki postępu na konto.
        """
        if self._events_busy:
            return
        self._events_busy = True
        threading.Thread(target=self._events_worker, daemon=True).start()
        try:
            self.root.after(600_000, self._refresh_events)
        except tk.TclError:  # pragma: no cover - okno już zamknięte
            pass

    def _events_worker(self) -> None:
        try:
            self._events_result = ("ok", account_request("/api/events", None, "", 6.0))
        except AccountError as exc:
            self._events_result = ("error", str(exc))
        finally:
            self._events_busy = False

    def _poll_events(self) -> None:
        if self._events_result is None:
            return
        kind, payload = self._events_result
        self._events_result = None
        if kind == "ok" and isinstance(payload, dict):
            self._on_events(payload)

    def _on_events(self, data: dict) -> None:
        events = data.get("events") if isinstance(data, dict) else None
        coins = 1.0
        world = ""
        world_mult = 1.0
        names: list[str] = []
        quest: dict | None = None
        for event in events or []:
            if not isinstance(event, dict):
                continue
            # event z serwera: każdy niepoprawny wpis pomijamy, reszta ma działać
            try:
                kind = str(event.get("kind") or "")
            except (TypeError, ValueError):
                continue
            if kind == "weekend":
                coins = max(1.0, min(4.0, as_number(event.get("multiplier"), 1.0)))
                names.append(tr(f"weekend ×{fmt(coins)}", f"weekend ×{fmt(coins)}"))
            elif kind == "boss":
                world_id = str(event.get("world") or "")
                if world_id not in WORLD_BY_ID:
                    continue
                world_mult = max(1.0, min(4.0, as_number(event.get("multiplier"), 1.0)))
                world = world_id
                boss = WORLD_BY_ID[world_id]
                names.append(
                    tr(
                        f"boss: {loc(boss.name, boss.en)} ×{fmt(world_mult)}",
                        f"boss: {loc(boss.name, boss.en)} ×{fmt(world_mult)}",
                    )
                )
            elif kind == "quest":
                stat = str(event.get("stat") or "")
                if stat not in ("clicks", "purchases", "golden"):
                    continue
                quest = {
                    "id": str(event.get("id") or "event"),
                    "name": str(event.get("name") or tr("Quest eventowy", "Event quest")),
                    "desc": str(event.get("desc") or ""),
                    "stat": stat,
                    "target": max(1.0, as_number(event.get("target"), 1.0)),
                    "minutes": max(1.0, min(30.0, as_number(event.get("minutes"), 5.0))),
                    "key": int(as_number(event.get("key"))),
                }
        previous_id = str(self.state.event_quest.get("id") or "")
        self.state.event_coins = coins
        self.state.event_world = world
        self.state.event_world_mult = world_mult
        self.state.event_name = " · ".join(names)
        self.state.event_quest = quest or {}
        if quest is not None:
            self.state.sync_event_quest(quest)
        if str((quest or {}).get("id") or "") != previous_id:
            self._rebuild_daily_rows()

    def _buy_affordable(self) -> None:
        """Kupuje po jednym poziomie wszystkiego, na co stać — do wyczerpania monet."""
        bought = 0
        for _ in range(120):
            any_bought = False
            for upgrade in UPGRADES:
                cost = bulk_cost(upgrade, self.state.levels[upgrade.id], 1)
                if self.state.coins >= cost and self.state.buy(upgrade, 1):
                    bought += 1
                    any_bought = True
            if not any_bought:
                break
        if not bought:
            self.audio.play("error")
            self._toast(tr("Nic więcej nie kupisz za te monety", "Nothing else is affordable"))
            return
        self.audio.play("buy")
        self._after_change()
        save_state(self.state)
        if self.state.account.get("token"):
            self._push_cloud()
        self._toast(tr(f"Kupiono {bought} poziomów", f"Bought {bought} levels"))

    def _effective_count(self, upgrade: Upgrade) -> int:
        if self.buy_mode is None:
            # zero sztuk = nie stać nawet na jedną: pokazujemy cenę jednej, nie "×0 · 0"
            return max(1, affordable_count(upgrade, self.state.levels[upgrade.id], self.state.coins))
        return self.buy_mode

    # --- akcje ---

    def _on_coin_click(self, x: float, y: float) -> None:
        # Po rebirthcie licznik monet spada do zera; klik w trakcie tej animacji
        # zostawiał stary wynik na ekranie. Zamiast tego domykamy animację.
        if self._shown_coins > self.state.coins + 1.0:
            self._shown_coins = self.state.coins
            self.coins_display.set_coins(fmt(self._shown_coins))
            return
        gain = self.state.click_value()
        self.state.add(gain)
        self.state.clicks += 1
        self.coin.pop()
        self.coin.ripple()
        self.coin.burst(x, y, self.state.world_info().shine)
        self.coin.float_text(f"+{fmt(gain)}", x, y)
        self.audio.play("click")
        # bez pełnego refresh na każdy klik: przy spamie to była najdroższa rzecz
        self._after_change(refresh=False)

    def buy_upgrade(self, upgrade_id: str) -> None:
        upgrade = next((u for u in UPGRADES if u.id == upgrade_id), None)
        if upgrade is None:
            return
        count = self._effective_count(upgrade)
        spent = self.state.buy(upgrade, count)
        if spent:
            self.audio.play("buy")
            row = self.rows.get(upgrade_id)
            if row is not None:
                # karta ulepszenia sama rozjaśnia się po zakupie (pulse),
                # stary przycisk BuyButton już nie istnieje
                row.pulse()
            self._after_change()
            save_state(self.state)
        else:
            self.audio.play("error")

    def activate_boost(self) -> None:
        now = time.time()
        if self.state.boost_active():
            self._toast(tr("Szał już trwa — poczekaj, aż się skończy", "Frenzy is already running — wait for it to end"))
            return
        if now < self.state.boost_ready_at:
            # przycisk jest wtedy wyłączony, ale klawisz R ma powiedzieć, ile zostało
            left = format_clock(self.state.boost_ready_at - now)
            self._toast(tr(f"Szał gotowy za {left} s", f"Frenzy ready in {left} s"))
            self.audio.play("error")
            return
        self.state.boost_until = now + BOOST_DURATION
        self.state.boost_ready_at = now + BOOST_COOLDOWN
        self.state.boost_uses += 1
        self.audio.play("boost")
        self._after_change()
        save_state(self.state)
        self._toast(
            tr(
                f"Szał klikania! Dochód ×{int(BOOST_MULTIPLIER)} na {int(BOOST_DURATION)} s",
                f"Click frenzy! Income ×{int(BOOST_MULTIPLIER)} for {int(BOOST_DURATION)} s",
            )
        )

    def prestige(self) -> None:
        gain = self.state.prestige_gain()
        if gain < 1:
            return
        threshold = self.state.prestige_next_threshold()
        self._ask(
            title=tr("Rebirth", "Rebirth"),
            headline=tr(f"Zdobywasz {gain} pkt prestiżu", f"You gain {gain} rebirth points"),
            note=tr(
                f"+{fmt(gain * PRESTIGE_BONUS * 100)}% dochodu na zawsze. "
                "Monety, ulepszenia i dostęp do światów zostaną wyzerowane - wracasz na Ziemię. "
                "Punkty wydasz w sklepie prestiżu (Światy → Sklep prestiżu). "
                f"Dostajesz też {gain} gemów na kosmetyki. Osiągnięcia i questy zostają. "
                f"Kolejny punkt po zebraniu {fmt(threshold)} monet w jednym życiu.",
                f"+{fmt(gain * PRESTIGE_BONUS * 100)}% income forever. "
                "Coins, upgrades and world access reset — you return to Earth. "
                "Spend the points in the prestige shop (Worlds → Prestige shop). "
                f"You also get {gain} gems for cosmetics. Achievements and quests stay. "
                f"The next point after {fmt(threshold)} coins in one life.",
            ),
            on_yes=self._do_prestige,
            glyph="★",
            accent=GOLD_SOFT,
        )

    def _do_prestige(self) -> None:
        gained = self.state.do_prestige()
        self._after_change()
        save_state(self.state)
        if gained:
            self.audio.play("prestige")
            self._celebrate(
                "star",
                tr("Rebirth", "Rebirth"),
                tr(
                    f"+{gained} pkt prestiżu · +{gained * GEM_REBIRTH} ✦",
                    f"+{gained} rebirth points · +{gained * GEM_REBIRTH} ✦",
                ),
            )

    def reset(self) -> None:
        self._ask(
            title=tr("Reset postępu", "Reset progress"),
            headline=tr("Wyzerować całą grę?", "Reset the whole game?"),
            note=tr(
                "Monety, ulepszenia, prestiż, questy i osiągnięcia przepadną. Tego nie da się cofnąć.",
                "Coins, upgrades, rebirth points, quests and achievements are lost. This cannot be undone.",
            ),
            on_yes=self._do_reset,
            glyph="!",
            accent=DANGER,
        )

    def _do_reset(self) -> None:
        self.state.reset()
        self._shown_coins = 0.0
        self._palette_id = None
        self._after_change()
        save_state(self.state)
        if self.state.account.get("token"):
            # postęp żyje na koncie, więc zero musi tam trafić od razu
            self._push_cloud(force=True)
        self._toast(tr("Postęp wyzerowany", "Progress reset"))

    def _after_change(self, refresh: bool = True) -> None:
        fresh = self.state.unlock_achievements()
        done = self.state.check_quests()
        daily = self.state.check_daily_quests()
        event_reward = self.state.check_event_quest()
        if event_reward:
            self.audio.play("quest")
            self._toast(
                tr(
                    f"Quest eventowy: +{fmt(event_reward)} monet",
                    f"Event quest: +{fmt(event_reward)} coins",
                )
            )
        if daily:
            daily_quest, daily_reward = daily[-1]
            self.audio.play("quest")
            self._toast(
                tr(
                    f"Quest dnia: {loc(daily_quest.name, daily_quest.en)}"
                    f" +{fmt(daily_reward)} monet",
                    f"Daily quest: {loc(daily_quest.name, daily_quest.en)}"
                    f" +{fmt(daily_reward)} coins",
                )
            )
        if done:
            quest = done[-1]
            self.audio.play("quest")
            self._toast(
                tr(
                    f"Quest: {loc(quest.name, quest.en)} +{fmt(quest.reward)} monet"
                    f" (+{int(QUEST_BONUS * 100)}% dochodu)",
                    f"Quest: {loc(quest.name, quest.en)} +{fmt(quest.reward)} coins"
                    f" (+{int(QUEST_BONUS * 100)}% income)",
                )
            )
        elif fresh:
            self.audio.play("achieve")
            last = fresh[-1]
            extra = f" (+{len(fresh)})" if len(fresh) > 1 else ""
            self._celebrate(
                "trophy",
                tr("Osiągnięcie", "Achievement"),
                tr(
                    f"{loc(last.name, last.en)}{extra}"
                    f" · +{int(ACHIEVEMENT_BONUS * 100)}% dochodu, +{GEM_ACHIEVEMENT} ✦",
                    f"{loc(last.name, last.en)}{extra}"
                    f" · +{int(ACHIEVEMENT_BONUS * 100)}% income, +{GEM_ACHIEVEMENT} ✦",
                ),
            )
        # kilka kliknięć w jednej klatce to jedno odświeżenie, nie pięć;
        # zwykły klik monety nie wymusza go wcale — licznik i tak odświeża tick
        if refresh and self._refresh_job is None:
            self._refresh_job = self.root.after(16, self._flush_refresh)

    def _flush_refresh(self) -> None:
        self._refresh_job = None
        if not self.root.winfo_exists():
            return
        self.refresh()

    def _celebrate(self, icon: str, title: str, detail: str = "") -> None:
        """Krótka celebracja na arenie — rebirth i nowe osiągnięcia."""
        card = getattr(self, "celebration", None)
        if card is None:
            return
        try:
            if card.winfo_exists():
                card.show(icon, title, detail)
        except tk.TclError:  # pragma: no cover - okno już zamknięte
            return

    def _toast(self, text: str) -> None:
        if text:
            self._actions.append(time.strftime("%H:%M:%S") + " " + text)
            del self._actions[:-15]
        set_text(self.toast_chip, text)
        self._toast_fade = 0.0
        if self.state.settings.get("animations", True):
            self.toast_chip.set_fade(0.0)
            self.animator.track(
                "toast", self._toast_fade_step, every_ms=FRAME_MS, owner=self.root, tag="app"
            )
        else:
            self.animator.stop("toast")
            self.toast_chip.set_fade(1.0)
        if self._toast_job is not None:
            self.root.after_cancel(self._toast_job)
        self._toast_job = self.root.after(3600, self._clear_toast)

    def _clear_toast(self) -> None:
        self._toast_job = None
        if self.toast_chip is not None:
            self.toast_chip.set_text("")

    def _toast_fade_step(self, dt: float) -> bool:
        """Rozjaśnianie toastu w ~170 ms: jeden wpis zamiast łańcucha after()."""
        chip = self.toast_chip
        if chip is None:
            return False
        self._toast_fade += dt
        ratio = min(1.0, self._toast_fade / 0.17)
        try:
            chip.set_fade(ratio)
        except tk.TclError:
            return False
        return ratio < 1.0

    # --- złota moneta ---

    def _arena_spot(self) -> tuple[int, int]:
        """Miejsce na złotą monetę — tylko na gładkim tle panelu.

        Kwadratowe tło canvasa widać, gdy moneta wskoczy na obrazek świata,
        więc losujemy poniżej banera, a nie na nim.
        """
        width = max(200, self._arena.winfo_width())
        height = max(300, self._arena.winfo_height())
        size = GoldenCoin.SIZE
        banner = getattr(self, "world_banner", None)
        top = 140
        if banner is not None and banner.winfo_ismapped():
            top = banner.winfo_y() + banner.winfo_height() + 10
        bottom = height - size - 130
        if bottom <= top:
            bottom = top
        # Najlepiej w marginesie obok dużej monety: tam tło to gładki panel,
        # więc prostokąt canvasa nie odcina się od rysunku monety ani od banera.
        coin = getattr(self, "coin", None)
        if coin is not None and coin.winfo_ismapped():
            coin_x, coin_w = coin.winfo_x(), coin.winfo_width()
            coin_y, coin_h = coin.winfo_y(), coin.winfo_height()
            spots = [
                spot
                for spot in (coin_x - size - 12, coin_x + coin_w + 12)
                if spot >= 12 and spot + size <= width - 12
            ]
            if spots:
                top_spot = max(top, coin_y)
                bottom_spot = min(bottom, coin_y + coin_h - size)
                y = random.randint(top_spot, max(top_spot, bottom_spot))
                return random.choice(spots), y
        x = random.randint(20, max(20, width - size - 20))
        y = random.randint(top, max(top, bottom))
        return x, y

    def _spawn_golden(self) -> None:
        if self._modal is not None:
            return
        gx, gy = self._arena_spot()
        self.golden_coin.place(x=gx, y=gy)
        self.golden_coin.lift()
        self.golden_coin.start()
        self._golden_visible = True
        self._golden_hide_at = time.time() + GOLDEN_LIFETIME

    def _hide_golden(self) -> None:
        self.golden_coin.stop()
        self.golden_coin.place_forget()
        self._golden_visible = False
        self._golden_next = (
            time.time()
            + random.uniform(GOLDEN_MIN_GAP, GOLDEN_MAX_GAP) * self.state.golden_gap_scale()
        )

    def _tick_golden(self) -> None:
        now = time.time()
        if self._golden_visible:
            if self._modal is not None:
                # okno na wierzchu zasłania monetę - czas jej życia nie może uciekać
                self._golden_hide_at = max(self._golden_hide_at, now + 0.2)
                return
            if now >= self._golden_hide_at:
                self._hide_golden()
            return
        if self._modal is not None:
            return
        if now >= self._golden_next:
            self._spawn_golden()

    def _collect_golden(self) -> None:
        """Klik w złotą monetę: monety, gotowy szał albo chwilowe ×3."""
        if not self._golden_visible:
            return
        self._hide_golden()
        self.state.golden += 1
        self.state.gems += GEM_GOLDEN
        kind = random.choices(("coins", "boost", "mult"), weights=(5, 3, 2))[0]
        if kind == "coins":
            gain = max(250.0, self.state.income_no_boost() * 60.0 * GOLDEN_INCOME_MINUTES)
            self.state.add(gain)
            text = tr(f"Złota moneta: +{fmt(gain)} monet", f"Golden coin: +{fmt(gain)} coins")
        elif kind == "boost":
            self.state.boost_ready_at = 0.0
            text = tr("Złota moneta: szał gotowy od razu!", "Golden coin: frenzy ready right away!")
        else:
            self.state.golden_until = time.time() + GOLDEN_MULTIPLIER_SECONDS
            text = tr(
                f"Złota moneta: ×{int(GOLDEN_MULTIPLIER)} na {int(GOLDEN_MULTIPLIER_SECONDS)} s",
                f"Golden coin: ×{int(GOLDEN_MULTIPLIER)} for {int(GOLDEN_MULTIPLIER_SECONDS)} s",
            )
        text += tr(f" · +{GEM_GOLDEN} ✦", f" · +{GEM_GOLDEN} ✦")
        self.audio.play("golden")
        self.coin.pop()
        self.coin.ripple()
        self.coin.burst(self.coin._size / 2, self.coin._size / 2, GOLD_SOFT, 18)
        self._after_change()
        save_state(self.state)
        if self.state.account.get("token"):
            self._push_cloud()
        self._toast(text)

    # --- nagroda dzienna ---

    def _refresh_daily_button(self) -> None:
        button = getattr(self, "daily_button", None)
        if button is None:
            return
        ready = self.state.daily_ready()
        if ready:
            text = tr(
                f"Nagroda dzienna — dzień {self.state.daily_streak + 1} (odbierz)",
                f"Daily reward — day {self.state.daily_streak + 1} (claim)",
            )
            state = "normal"
        else:
            text = tr(
                f"Nagroda dzienna — odebrana, seria {self.state.daily_streak}",
                f"Daily reward — claimed, streak {self.state.daily_streak}",
            )
            state = "disabled"
        if text != self._daily_button_text:
            self._daily_button_text = text
            set_text(button, text)
            try:
                button.configure(state=state)
            except tk.TclError:  # pragma: no cover - okno zamknięte
                pass

    def _claim_daily(self) -> None:
        token = str(self.state.account.get("token") or "")
        if not token:
            reward, streak = self.state.daily_claim()
            self.audio.play("quest")
            self._after_change()
            save_state(self.state)
            self._toast(
                tr(
                    f"Nagroda dnia {streak}: +{fmt(reward)} monet",
                    f"Day {streak} reward: +{fmt(reward)} coins",
                )
            )
            return
        if self._daily_busy:
            return
        self._daily_busy = True
        self._set_save_status(
            tr("Sprawdzam nagrodę na serwerze…", "Checking the daily reward on the server…")
        )
        threading.Thread(target=self._daily_worker, args=(token,), daemon=True).start()

    def _daily_worker(self, token: str) -> None:
        try:
            self._daily_result = ("ok", account_daily(token))
        except AccountError as exc:
            self._daily_result = ("error", exc)

    def _poll_daily(self) -> None:
        if self._daily_result is None:
            return
        kind, payload = self._daily_result
        self._daily_result = None
        self._daily_busy = False
        self._set_save_status("")
        if kind == "error":
            self._toast(str(payload))
            return
        data = payload if isinstance(payload, dict) else {}
        if not data.get("claimed"):
            self.state.daily_last_day = int(as_number(data.get("day"), local_day()))
            self.state.daily_streak = int(as_number(data.get("streak"), self.state.daily_streak))
            self._refresh_daily_button()
            self._toast(
                tr(
                    "Nagroda dzienna już odebrana — wróć jutro",
                    "The daily reward is already claimed — come back tomorrow",
                )
            )
            return
        streak = int(as_number(data.get("streak"), 1))
        reward = self.state.daily_claim_server(
            int(as_number(data.get("day"), local_day())),
            streak,
            as_number(data.get("minutes"), DAILY_MINUTES[0]),
        )
        self.audio.play("quest")
        self._after_change()
        save_state(self.state)
        self._push_cloud(force=True)
        self._toast(
            tr(
                f"Nagroda dnia {streak}: +{fmt(reward)} monet",
                f"Day {streak} reward: +{fmt(reward)} coins",
            )
        )

    # --- onboarding ---

    def _onboard_goal(self, step: int) -> bool:
        state = self.state
        if step == 0:
            return state.clicks >= 10
        if step == 1:
            return state.purchases >= 1
        if step == 2:
            return state.boost_uses >= 1
        if step == 3:
            return bool(state.account.get("token"))
        return True

    def _tick_onboarding(self) -> None:
        card = getattr(self, "guide_card", None)
        if card is None:
            return
        step = self.state.onboard
        if step >= len(ONBOARD_STEPS):
            if self._guide_step != -1:
                self._guide_step = -1
                card.grid_remove()
            return
        if self._onboard_goal(step):
            self.state.onboard = step + 1
            self._guide_step = -1
            save_state(self.state)
            self._tick_onboarding()
            return
        if self._guide_step != step:
            self._guide_step = step
            text_pl, text_en = ONBOARD_STEPS[step]
            card.set_text(
                tr(
                    f"Krok {step + 1}/{len(ONBOARD_STEPS)}: {text_pl}",
                    f"Step {step + 1}/{len(ONBOARD_STEPS)}: {text_en}",
                )
            )
            card.grid()

    def _skip_onboarding(self) -> None:
        self.state.onboard = len(ONBOARD_STEPS)
        self._guide_step = -1
        if getattr(self, "guide_card", None) is not None:
            self.guide_card.grid_remove()
        save_state(self.state)

    # --- migawki zapisu ---

    def _open_snapshots(self) -> None:
        token = str(self.state.account.get("token") or "")
        if not token:
            self._toast(
                tr(
                    "Migawki są tylko na koncie — najpierw się zaloguj",
                    "Snapshots live on the account — log in first",
                )
            )
            return
        if self._snapshots_busy:
            self._toast(tr("Już pobieram migawki", "Snapshots are already loading"))
            return
        self._snapshots_busy = True
        threading.Thread(target=self._snapshots_worker, args=(token,), daemon=True).start()

    def _snapshots_worker(self, token: str) -> None:
        try:
            self._snapshots_result = ("list", account_snapshots(token))
        except AccountError as exc:
            self._snapshots_result = ("error", exc)

    def _restore_worker(self, token: str, rev: int) -> None:
        try:
            self._snapshots_result = ("restored", account_restore(token, rev))
        except AccountError as exc:
            self._snapshots_result = ("error", exc)

    def _poll_snapshots(self) -> None:
        if self._snapshots_result is None:
            return
        kind, payload = self._snapshots_result
        self._snapshots_result = None
        self._snapshots_busy = False
        if kind == "error":
            self._toast(str(payload))
            return
        if kind == "restored":
            data = payload.get("save") if isinstance(payload, dict) else None
            if isinstance(data, dict):
                self._load_cloud(data)
            self._toast(tr("Przywrócono migawkę zapisu", "Snapshot restored"))
            return

        items = payload.get("snapshots") if isinstance(payload, dict) else None
        if not isinstance(items, list) or not items:
            # przez kolejkę: lista migawek nie może zniknąć pod innym okienkiem
            self._queue_modal(
                lambda: self._open_modal(
                    title=tr("Migawki zapisu", "Save snapshots"),
                    headline=tr(
                        "Brak migawek — pierwsza powstanie przy kolejnym zapisie",
                        "No snapshots yet — the first one appears on the next save",
                    ),
                    buttons=[(tr("OK", "OK"), True, self._close_modal)],
                    glyph="⧉",
                    accent=INFO,
                )
            )
            return
        rows: list[tuple[int, str, str]] = []
        for item in items[:3]:
            try:
                rev = int(item.get("rev") or 0)
                saved_at = float(item.get("saved_at") or 0)
                coins = float(item.get("coins") or 0)
            except (AttributeError, TypeError, ValueError):
                continue
            when = (
                time.strftime("%d.%m.%Y · %H:%M", time.localtime(saved_at)) if saved_at else "—"
            )
            rows.append((rev, when, fmt(coins)))
        if rows:
            self._open_snapshots_window(rows)

    def _open_snapshots_window(self, rows: list[tuple[int, str, str]]) -> None:
        """Lista migawek na tej samej płycie co okno konta: karta + pigułka w wierszu."""
        self._close_snapshots_window()
        window = tk.Toplevel(self.root)
        window.title(tr("Migawki zapisu", "Save snapshots"))
        window.configure(bg=PANEL)
        window.resizable(False, False)
        window.transient(self.root)
        window.protocol("WM_DELETE_WINDOW", self._close_snapshots_window)
        self._snapshots_dialog = window

        panel = ui_rows.DialogPanel(
            window,
            tr("Migawki zapisu", "Save snapshots"),
            tr(
                "Wybierz kopię, do której chcesz wrócić. Przywrócenie nadpisze obecny zapis "
                "na koncie.",
                "Pick the copy to go back to. Restoring overwrites the current save on the "
                "account.",
            ),
            "refresh",
            width=540,
            accent=INFO,
        )
        panel.pack()
        body = panel.body

        for rev, when, coins in rows:
            row = ui_rows.DialogRow(
                body,
                title=when,
                desc=tr(
                    f"{coins} monet  ·  zapis #{rev}", f"{coins} coins  ·  save #{rev}"
                ),
                icon_name="refresh",
                action=tr("Przywróć", "Restore"),
                command=lambda r=rev: self._restore_snapshot(r),
            )
            row.pack(fill="x", pady=(0, 6))

        footer = tk.Frame(body, bg=PANEL)
        footer.pack(fill="x", pady=(6, 0))
        self._button(
            footer, tr("Zamknij", "Close"), self._close_snapshots_window, fg=MUTED
        ).pack(side="left")

        panel.fit()
        window.update_idletasks()
        x = self.root.winfo_x() + max(0, (self.root.winfo_width() - window.winfo_reqwidth()) // 2)
        y = self.root.winfo_y() + max(0, (self.root.winfo_height() - window.winfo_reqheight()) // 3)
        window.geometry(f"+{x}+{y}")

    def _close_snapshots_window(self) -> None:
        window = getattr(self, "_snapshots_dialog", None)
        self._snapshots_dialog = None
        if window is not None and window.winfo_exists():
            window.destroy()

    def _restore_snapshot(self, rev: int) -> None:
        self._close_snapshots_window()
        token = str(self.state.account.get("token") or "")
        if not token:
            return
        self._snapshots_busy = True
        threading.Thread(target=self._restore_worker, args=(token, rev), daemon=True).start()

    # --- pętla i zapis ---

    def _tick_step(self, dt: float) -> bool:
        """Logika gry 30 razy na sekundę. Błąd jednego kroku nie zabija zegara."""
        try:
            self._tick_frame(dt)
        except Exception:  # noqa: BLE001 - gra musi działać dalej, błąd idzie do logu
            now = time.perf_counter()
            if now - getattr(self, "_tick_error_at", 0.0) > 30.0:
                self._tick_error_at = now
                append_error_log(f"tick gry:\n{traceback.format_exc()}")
        return True

    def _tick_frame(self, dt: float) -> None:
        delta = min(max(dt, 0.0), 5.0)
        self._last_tick = time.perf_counter()

        self.state.playtime += delta
        passive = self.state.income() * delta
        if passive > 0:
            self.state.add(passive)

        if getattr(self, "audio", None) is not None:
            self.audio.poll()
        self._tick_golden()
        self._tick_onboarding()
        tint_now = time.perf_counter()
        if tint_now - getattr(self, "_tint_at", 0.0) >= 0.2:
            # po zmianie układu aryny (krok samouczka, karta celu) tła muszą
            # wrócić na gradient — rzadko, bo to kilkanaście wywołań Tcl
            self._tint_at = tint_now
            self._tint_arena()
        self._poll_daily()
        self._poll_events()
        self._poll_snapshots()
        daily_done = self.state.check_daily_quests()
        if daily_done:
            daily_quest, daily_reward = daily_done[-1]
            self.audio.play("quest")
            self._toast(
                tr(
                    f"Quest dnia: {loc(daily_quest.name, daily_quest.en)} +{fmt(daily_reward)} monet",
                    f"Daily quest: {loc(daily_quest.name, daily_quest.en)} +{fmt(daily_reward)} coins",
                )
            )

        fresh = self.state.unlock_achievements()
        done = self.state.check_quests()
        if done:
            quest = done[-1]
            self.audio.play("quest")
            self._toast(
                tr(
                    f"Quest: {loc(quest.name, quest.en)} +{fmt(quest.reward)} monet"
                    f" (+{int(QUEST_BONUS * 100)}% dochodu)",
                    f"Quest: {loc(quest.name, quest.en)} +{fmt(quest.reward)} coins"
                    f" (+{int(QUEST_BONUS * 100)}% income)",
                )
            )
        elif fresh:
            self.audio.play("achieve")
            self._toast(
                tr(
                    f"Osiągnięcie: {loc(fresh[-1].name, fresh[-1].en)} (+{GEM_ACHIEVEMENT} ✦)",
                    f"Achievement: {loc(fresh[-1].name, fresh[-1].en)} (+{GEM_ACHIEVEMENT} ✦)",
                )
            )
        self.refresh()
        self._poll_updates()
        self._poll_sync()
        self._poll_cloud_restore()
        self._poll_players()
        if getattr(self, "_current_tab", "") == "players":
            # ranking sam się odświeża, gdy ktoś na niego patrzy
            self._refresh_players()

    def _autosave(self) -> None:
        if self.state.settings.get("autosave", True):
            save_state_async(self.state)
        if self.state.account.get("token") and time.time() - self._last_push >= SYNC_PUSH_EVERY:
            self._push_cloud()
        self.root.after(AUTOSAVE_MS, self._autosave)

    def _on_boost_key(self, _event: tk.Event) -> str | None:
        """Klawisz R: szał od razu, jeśli gracz może go użyć."""
        if self._modal is not None:
            return None
        focus = self.root.focus_get()
        if isinstance(focus, (tk.Entry, tk.Text)):
            return None  # w polu tekstowym "r" to po prostu litera
        self.activate_boost()
        return "break"

    def _set_language(self, code: str) -> None:
        """Zmienia język całej gry i zapamiętuje wybór (lokalnie i na koncie)."""
        code = "en" if str(code).strip().lower().startswith("en") else "pl"
        if code == self.state.settings.get("lang") and code == LANG:
            return
        self.state.settings["lang"] = code
        set_language(code)
        save_state(self.state)
        self._rebuild_ui()
        if self.state.account.get("token"):
            self._push_cloud(force=True)

    def _rebuild_ui(self) -> None:
        """Buduje okno od nowa, żeby każdy napis był już w nowym języku."""
        if self._celebration is not None:
            self._celebration._finish()
            self._celebration = None
        self._cancel_cinematic_timer()
        self._finish_cinematic()
        if self._cinematic_stage is not None:
            self._cinematic_stage.close()
            self._cinematic_stage = None
        if self._toast_job is not None:
            self.root.after_cancel(self._toast_job)
            self._toast_job = None
        # jeden zegar: żadna animacja nie może zostać z zaplanowaną klatką na
        # zniszczonym płótnie ani odpalić się drugi raz na nowym
        self.animator.stop_all()
        # okno efektu było dzieckiem starego okna — następny efekt zbuduje nowe
        stage = getattr(self, "_celebration_stage", None)
        if stage is not None:
            stage.close()
            self._celebration_stage = None
        current = getattr(self, "_current_tab", "upgrades")
        golden = getattr(self, "golden_coin", None)
        if golden is not None:
            golden.stop()
        for child in self.root.winfo_children():
            child.destroy()
        self._modal = None
        for name in (
            "rows",
            "achievement_rows",
            "world_rows",
            "quest_rows",
            "setting_switches",
            "tabs",
            "tab_buttons",
            "stat_cards",
            "profile_cards",
            "players_buttons",
            "board_sort_buttons",
            "mode_buttons",
            "account_buttons",
            "lang_buttons",
            "scale_buttons",
            "daily_rows",
        ):
            getattr(self, name).clear()
        self.account_dialog_buttons = {}
        self.account_card = None
        self.creator_entry = None
        self.creator_button = None
        self.creator_card = None
        self._creator_text = ""
        self.update_card = None
        self.update_entry = None
        self.volume_slider = None
        self.sfx_slider = None
        self.volume_card = None
        self.sfx_card = None
        self._recover_dialog = None
        self._code_dialog = None
        self._snapshots_dialog = None
        self._help_dialog = None
        self.save_status = None
        self.toast_chip = None
        self.celebration = None
        self.daily_button = None
        self.guide_card = None
        self.goal_card = None
        self.daily_header = None
        self._daily_box = None
        self.avatar_canvas = None
        self._avatar_frames = []
        self._daily_button_text = ""
        self._guide_step = -1
        self._golden_visible = False
        self._golden_next = time.time() + random.uniform(20.0, 45.0)
        self._quest_day = 0
        self._palette_id = None
        self._bg_world = None
        self._bg_item = None
        self._banner_item = None
        self._banner_art = None
        self._background_art = None
        self._build()
        self._start_animations()
        self._select_tab(current)
        self.refresh()
        self._refresh_account_ui()
        self._set_save_status("")

    def _on_space(self, _event: tk.Event) -> str | None:
        if self._modal is not None:
            # spacja trzymana przy otwartym okienku nie może klikać po jego zamknięciu
            self._space_held = True
            return "break"
        focus = self.root.focus_get()
        if isinstance(focus, (tk.Entry, tk.Text)):
            return None  # spacja to spacja w polu tekstowym, nie kliknięcie monety
        if isinstance(focus, tk.Button):
            return None  # spacja ma obsłużyć przycisk, który ma focus

        # Trzymanie spacji w Windows wysyła same KeyPress (autorepeat), więc liczymy
        # tylko pierwsze wciśnięcie; blokadę zdejmuje KeyRelease.
        if self._space_held:
            return "break"
        self._space_held = True
        self._on_coin_click(*self.coin.center())
        return "break"

    def _release_space(self, _event: tk.Event) -> None:
        self._space_held = False

    def _on_close(self) -> None:
        if self._celebration is not None:
            self._celebration._finish()
        stage = getattr(self, "_celebration_stage", None)
        if stage is not None:
            stage.close()
            self._celebration_stage = None
        save_state(self.state)
        token = str(self.state.account.get("token") or "")
        if token:
            # ostatnia próba wgrania postępu; brak internetu nie może blokować wyjścia
            try:
                account_push(token, state_to_dict(self.state), time.time(), timeout=2.5)
            except AccountError:
                pass
            except Exception:  # noqa: BLE001 - okno musi się zamknąć nawet po dziwnym błędzie sieci
                pass
        audio = getattr(self, "audio", None)
        if audio is not None:
            try:
                audio.close()
            except (tk.TclError, OSError):
                pass
        # zaplanowane klatki animacji nie mogą odpalić się po zniszczeniu okna
        if self._toast_job is not None:
            try:
                self.root.after_cancel(self._toast_job)
            except (tk.TclError, ValueError):
                pass
            self._toast_job = None
        self.animator.stop_all()
        set_timer_resolution(False)
        self.root.destroy()


def main() -> None:
    # po aktualizacji stara gra jeszcze się domyka - czekamy na nią, zanim
    # wczytamy zapis i wezniemy sie do serwera kont
    wait_for_process(update_wait_pid())
    clean_update_leftovers()
    root = tk.Tk()
    ClickerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
