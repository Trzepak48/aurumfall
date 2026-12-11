"""Kinowe odkrycie świata i osobna animacja podróży.

Wydajność: scena NIE składa już całej klatki 1920x1080 w Pillow przy każdym
tyknięciu zegara. Zmierzone koszty takiego podejścia to ~22 ms PhotoImage,
~18 ms przerysowania ekranu i ~30 ms kompozycji — razem ok. 7 klatek na
sekundę. Teraz tło, obiekt i karta tekstowa są wypiekane RAZ na początku sceny
jako sprite'y (Pillow, więc krawędzie i poświaty zostają gładkie), a zegar
zmienia tylko współrzędne elementów płótna Tk. Płótno odrysowuje wtedy jedynie
obszar obiektu, a nie cały ekran.

Dwie różne sceny:

* :class:`WorldReveal` — odkrycie po zakupie (4,2–6,2 s): obiekt wynurza się
  z ciemności i rośnie, dostaje pierścienie, od 52% wjeżdża tytuł i opis.
* :class:`WorldTravel` — podróż przy zmianie świata (1,7–2,4 s): obiekt
  źródłowy maleje i ucieka, lecą miękkie smugi światła, w połowie błyska
  cel, a obiekt celu
  wyłania się z rozmycia i rośnie.

Esc, spacja lub klik pomijają scenę; ustawienie „animacje” w grze ją wyłącza,
a jakość efektów skraca czas (bez zmiany choreografii).
"""

from __future__ import annotations

import math
import random
import time
import tkinter as tk
from pathlib import Path

TAG = "cinematic"
FRAME_MS = 24

# przelot: smugi lecą w trzech falach, żeby ruch trwał do końca sceny
_STREAK_BURST = 0.50
_WAVES = (
    {"count": 10, "start": (0.02, 0.18), "speed": (0.86, 1.14), "inner": (0.00, 0.10)},
    {"count": 4, "start": (0.20, 0.30), "speed": (0.90, 1.10), "inner": (0.00, 0.10)},
    # ostatnia fala: dłuższe smugi, start dalej od środka i miękkie wejście
    {"count": 6, "start": (0.38, 0.50), "speed": (0.55, 0.70), "inner": (0.16, 0.26),
     "longer": 1.35, "fade": (0.30, 0.62)},
)
_STREAK_COUNT = sum(wave["count"] for wave in _WAVES)
_FADE_RUN = (0.10, 0.22)  # postęp, do którego smuga jest jeszcze przygaszona

# rozbłysk w połowie przelotu: krótki i jasny, nie mglista plama
_FLASH_AT = 0.44
_FLASH_LIFE = 0.12  # jak długo widać błysk (ułamek sceny)

# Wspólny cache wypieków dla wszystkich scen na tej samej nakładce. Wypiek
# tła (~100 ms), karty napisów (~90 ms) i smug (~85-270 ms) zależy tylko od
# rozmiaru sceny i kolorów, więc kolejna scena tych samych warunków ich nie
# liczy. Limit w pikselach, żeby pamięć nie rosła ze sceną do sceny.
_BAKE_PIXELS = 26_000_000

REVEAL_TIME = {
    "earth": 4.2, "moon": 4.4, "mars": 4.6, "saturn": 4.9, "galaxy": 5.2,
    "nebula": 5.3, "quasar": 5.5, "void": 5.7, "singularity": 5.9,
    "dream": 6.0, "aurum": 6.2,
}
TRAVEL_TIME = {"earth": 1.7, "moon": 1.8, "mars": 1.8, "saturn": 1.9,
               "galaxy": 2.0, "nebula": 2.0, "quasar": 2.1, "void": 2.1,
               "singularity": 2.2, "dream": 2.3, "aurum": 2.4}

# kolor światła sceny — z palety świata, nie z koloru monety
ACCENT = {
    "earth": "#4e8ae8", "moon": "#b0b6c4", "mars": "#ce6036",
    "saturn": "#e0c484", "galaxy": "#9c8af6", "nebula": "#7ef0d8",
    "quasar": "#6cb0ff", "void": "#4ea88c", "singularity": "#f0983e",
    "dream": "#e8a8ec", "aurum": "#ecc060",
}

# choreografia: co świat robi na ekranie poza samym obiektem
FX = {
    "earth": {"rings": 3, "sparks": 70, "glow": 0.9, "motion": "hold"},
    "moon": {"rings": 2, "sparks": 26, "glow": 0.4, "motion": "drift"},
    "mars": {"rings": 2, "dust": 70, "glow": 0.55, "motion": "hold"},
    "saturn": {"rings": 4, "sparks": 22, "glow": 0.55, "motion": "hold", "wide": True},
    "galaxy": {"rings": 2, "sparks": 40, "glow": 0.7, "motion": "drift", "zoom": 1.2},
    "nebula": {"sparks": 60, "glow": 0.65, "motion": "drift", "zoom": 1.1},
    "quasar": {"jets": True, "rings": 2, "glow": 0.9, "motion": "pulse", "zoom": 1.1,
               "crop": 0.52},
    "void": {"rings": 1, "sparks": 18, "glow": 0.5, "motion": "drift", "zoom": 1.15},
    "singularity": {"rings": 3, "sparks": 30, "glow": 0.9, "motion": "pulse",
                    "zoom": 1.2},
    "dream": {"sparks": 50, "glow": 0.65, "motion": "drift"},
    "aurum": {"flakes": 70, "rings": 3, "glow": 0.85, "motion": "hold"},
}

# fonty gry leżą w assets/fonts — ta sama typografia co reszta interfejsu
FONT_TITLE = "InterDisplay-Bold.ttf"
FONT_NAME = "Inter-SemiBold.ttf"
FONT_BODY = "Inter-Regular.ttf"
FONT_MONO = "IBMPlexMono-SemiBold.ttf"


def _pil():
    try:
        from PIL import (Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter,
                         ImageFont, ImageTk)
        return Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageTk, ImageChops
    except Exception:  # noqa: BLE001 - brak Pillow = scena pomijana
        return None


def _ease_out(value: float) -> float:
    value = max(0.0, min(1.0, value))
    return 1.0 - (1.0 - value) ** 3


def _ease_in_out(value: float) -> float:
    value = max(0.0, min(1.0, value))
    return value * value * (3.0 - 2.0 * value)


_COMET = None
_BURST = None


def _comet_mask():
    """Maska smugi światła w przelocie (L): jasna głowa, miękkie halo, gasnący ogon.

    Rysowana RAZ na scenę, potem tylko skalowana i obracana do kąta smugi.
    Samo rozmycie robi całą robotę: płótno Tk umie tylko ostre linie i płaskie
    wielokąty, więc miękki kształt musi przyjść z obrazka.
    """
    global _COMET
    if _COMET is not None:
        return _COMET
    mod = _pil()
    if mod is None:
        return None
    Image, ImageDraw, _Enhance, ImageFilter, _Font, _Tk, ImageChops = mod[:7]
    length, thick, pad = 720, 190, 96
    size = (length + pad * 2, thick + pad * 2)

    # wzdłuż smugi: od zera w ogonie do pełnej jasności w głowie
    ramp = Image.new("L", (96, 1))
    ramp_draw = ImageDraw.Draw(ramp)
    for x in range(96):
        ramp_draw.point((x, 0), fill=int(255 * (x / 95.0) ** 1.45))
    ramp = ramp.resize(size, Image.BILINEAR)

    # szerokie, bardzo miękkie halo — ono daje wrażenie światła, nie rurki
    halo = Image.new("L", size, 0)
    ImageDraw.Draw(halo).rounded_rectangle(
        [pad, pad + thick * 0.37, pad + length, pad + thick * 0.63],
        radius=thick * 0.13, fill=255)
    halo = halo.filter(ImageFilter.GaussianBlur(thick * 0.12))
    halo = ImageChops.multiply(halo, ramp)

    # gorący rdzeń: cienki, jasny, kończy się przed głową
    core = Image.new("L", size, 0)
    ImageDraw.Draw(core).rounded_rectangle(
        [pad + length * 0.28, pad + thick * 0.465, pad + length * 0.97,
         pad + thick * 0.535], radius=thick * 0.035, fill=255)
    core = core.filter(ImageFilter.GaussianBlur(thick * 0.045))
    core = ImageChops.multiply(core, ramp)

    # głowa: jaśniejsza plama, żeby smuga czytała się jak ruch w tę stronę
    head = Image.new("L", size, 0)
    ImageDraw.Draw(head).ellipse(
        [pad + length * 0.88, pad + thick * 0.40, pad + length, pad + thick * 0.60],
        fill=230)
    head = head.filter(ImageFilter.GaussianBlur(thick * 0.085))

    mask = ImageChops.lighter(ImageChops.lighter(halo, core), head)
    tight = mask.getbbox()
    if tight:
        mask = mask.crop(tight)
    _COMET = mask
    return _COMET


def _disc(base: int, radius: float, peak: int, power: float, falloff: float,
          blur: float):
    """Maska koła: pełna w środku, zero na brzegu, lekko rozmyta."""
    mod = _pil()
    if mod is None:
        return None
    Image, ImageDraw, _Enhance, _Filter = mod[:4]
    centre = base / 2.0
    mask = Image.new("L", (base, base), 0)
    draw = ImageDraw.Draw(mask)
    steps = 24
    for index in range(steps, 0, -1):
        ratio = index / steps
        alpha = int(peak * max(0.0, 1.0 - ratio ** power) ** falloff)
        if alpha <= 0:
            continue
        r = base * radius * ratio
        draw.ellipse([centre - r, centre - r, centre + r, centre + r], fill=alpha)
    return mask.filter(_Filter.GaussianBlur(base * blur))


def _burst_mask(base: int = 320):
    """Maska rozbłysku: gorący rdzeń, otoczka i cienkie promienie.

    Pieczona raz w rozmiarze bazowym i skalowana przy każdej klatce. Profil
    alfy jest stromy przy brzegu rdzenia, więc obraz czyta się jak światło,
    a nie jak rozmyta plama w kolorze tła.
    """
    global _BURST
    if _BURST is not None:
        return _BURST
    mod = _pil()
    if mod is None:
        return None
    Image, ImageDraw, _Enhance, _Filter, _Font, _Tk, _Chops = mod[:7]
    centre = base / 2.0

    # promienie: różna długość i grubość, żeby rozbłysk nie był równym kołem
    spike = Image.new("L", (base, base), 0)
    sdraw = ImageDraw.Draw(spike)
    rng = random.Random(5)
    for index in range(10):
        angle = (index / 10) * math.tau + rng.uniform(-0.16, 0.16)
        long_ray = index % 2 == 0
        length = centre * (0.96 if long_ray else rng.uniform(0.26, 0.48))
        width = base * (0.013 if long_ray else 0.009)
        side = math.pi / 2
        sdraw.polygon(
            [(centre + math.cos(angle) * length,
              centre + math.sin(angle) * length),
             (centre + math.cos(angle + side) * width,
              centre + math.sin(angle + side) * width),
             (centre, centre),
             (centre + math.cos(angle - side) * width,
              centre + math.sin(angle - side) * width)],
            fill=225)
    # pozioma flara czyta się jak światło, nie jak kula
    sdraw.polygon(
        [(centre, centre - base * 0.005), (base * 0.99, centre),
         (centre, centre + base * 0.005), (base * 0.01, centre)],
        fill=205)
    spike = spike.filter(_Filter.GaussianBlur(base * 0.010))

    core = _disc(base, 0.155, 255, 1.8, 1.6, 0.016)
    halo = _disc(base, 0.24, 80, 2.0, 1.5, 0.030)
    _BURST = _Chops.lighter(_Chops.lighter(core, halo), spike)
    return _BURST


def _radial_mask(size: int, gain: float = 1.0, power: float = 2.0):
    """Miękka maska radialna: pełna w środku, DOKŁADNIE zero na krawędzi.

    Maska powstaje w 96x96 i jest powiększana — rysowanie 64 elips na pełnym
    rozmiarze zajmowało kilkadziesiąt milisekund przy KAŻDEJ mgławicy w tle.
    """
    mod = _pil()
    if mod is None:
        return None
    Image, ImageDraw, _Enhance, _Filter, _Font, _Tk = mod[:6]
    base = 96
    small = Image.new("L", (base, base), 0)
    draw = ImageDraw.Draw(small)
    steps = 32
    for index in range(steps, 0, -1):
        ratio = index / steps
        alpha = int(255 * gain * max(0.0, 1.0 - ratio) ** power)
        radius = (base / 2.0) * ratio
        if alpha <= 0:
            continue
        draw.ellipse([base / 2 - radius, base / 2 - radius,
                      base / 2 + radius, base / 2 + radius], fill=alpha)
    # rozmycie w małym rozmiarze zdejmuje widoczne pierścienie po powiększeniu
    small = small.filter(_Filter.GaussianBlur(1.4))
    size = max(32, int(size))
    return small.resize((size, size), Image.BICUBIC)


def _hex_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    try:
        return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)
    except (ValueError, IndexError):
        return 240, 220, 170


def _mix(a, b, t: float):
    t = max(0.0, min(1.0, t))
    return (round(a[0] + (b[0] - a[0]) * t),
            round(a[1] + (b[1] - a[1]) * t),
            round(a[2] + (b[2] - a[2]) * t))


def _cover(image, size: tuple[int, int]):
    """Skaluje obraz tak, żeby wypełnił kadr bez zniekształceń (środek kadru)."""
    from PIL import Image as _Image

    width, height = size
    ratio = max(width / image.width, height / image.height)
    scaled = image.resize((max(width, int(image.width * ratio)),
                           max(height, int(image.height * ratio))),
                          _Image.LANCZOS)
    left = (scaled.width - width) // 2
    top = (scaled.height - height) // 2
    return scaled.crop((left, top, left + width, top + height))


def _rgb_hex(colour: tuple[int, int, int]) -> str:
    return "#%02x%02x%02x" % colour


def _bake_cache(stage) -> dict:
    """Cache wypieków trzymany na nakładce scen — żyje tyle, co okno gry."""
    cache = getattr(stage, "bake_cache", None)
    if isinstance(cache, dict) and "entries" in cache:
        return cache
    cache = {"entries": {}, "pixels": 0}
    try:
        stage.bake_cache = cache
    except AttributeError:  # pragma: no cover - nakładka bez atrybutów
        pass
    return cache


class _Cinema:
    """Wspólna maszyneria: sprite'y wypiekane raz, zegar przesuwa elementy."""

    def __init__(self, stage, animator, *, assets: Path, world_id: str,
                 accent: str, title: str, subtitle: str, chip: str, kicker: str,
                 duration: float, skip_label: str = "Pomiń  ·  Esc",
                 source_accent: str = "", duration_scale: float = 1.0,
                 source_id: str = "", on_done=None) -> None:
        self.stage = stage
        self.animator = animator
        self.assets = Path(assets)
        self.world_id = world_id
        self.source_id = source_id
        self.accent = ACCENT.get(world_id, accent)
        self.accent_rgb = _hex_rgb(self.accent)
        self.source_rgb = _hex_rgb(source_accent or accent)
        self.title = title
        self.subtitle = subtitle
        self.chip = chip
        self.kicker = kicker
        self.skip_label = skip_label
        self.duration = max(0.6, duration * duration_scale)
        self.on_done = on_done
        self.canvas = stage.canvas
        self._closed = False
        # zegar rusza przy pierwszej klatce: przebudowa interfejsu po
        # kliknięciu świata potrafi trwać pół sekundy i zjadała początek sceny
        self._started = None
        self._key = f"cinematic:{id(self)}"
        self._skip_ids: list[tuple[object, str, str]] = []
        self._photo = None
        self._image_item: int | None = None
        self._sources: dict[str, object] = {}
        self._sprite_cache: dict = {}
        self._last: dict = {}
        self._bg_art = None
        self._built = False
        self._spec: dict = {}
        self._bakes = _bake_cache(stage)
        # kroki krycia karty dopiekane po jednym na klatkę (patrz _bake_card_step)
        self._pending_steps: list[int] = []
        self._centred = False

        self.window = max(640, int(stage.size[0]))
        self.height = max(400, int(stage.size[1]))
        # układ poziomy działa też przy wąskim oknie gry (880x700); układ
        # pionowy jest tylko dla okna wyższego niż szersze
        self._wide = self.window >= self.height

    # --- infrastruktura ---

    def _bind_skip(self, overlay) -> None:
        targets = [overlay]
        if self.canvas is not None:
            targets.append(self.canvas)
        for widget in targets:
            for sequence in ("<Escape>", "<space>", "<Button-1>"):
                try:
                    funcid = widget.bind(sequence, self._on_skip, add="+")
                except tk.TclError:  # pragma: no cover
                    continue
                self._skip_ids.append((widget, sequence, funcid))
        try:
            overlay.focus_force()
        except tk.TclError:  # pragma: no cover
            pass

    def _on_skip(self, _event=None):
        self.finish()
        return "break"

    def _unbind(self) -> None:
        for widget, sequence, funcid in self._skip_ids:
            try:
                widget.unbind(sequence, funcid)
            except tk.TclError:  # pragma: no cover
                pass
        self._skip_ids.clear()

    def finish(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self.animator is not None:
            try:
                self.animator.stop(self._key)
            except Exception:  # noqa: BLE001
                pass
        self._unbind()
        try:
            if self.canvas is not None:
                self.canvas.delete(TAG)
        except tk.TclError:  # pragma: no cover
            pass
        self._photo = None
        self._sprite_cache.clear()
        self.stage.hide()
        try:
            self.stage.root.focus_force()
        except (tk.TclError, AttributeError):  # pragma: no cover
            pass
        callback, self.on_done = self.on_done, None
        if callback is not None:
            callback()

    def _step(self, dt: float) -> bool:
        if self._closed:
            return False
        try:
            if self.stage.overlay is None or not self.stage.overlay.winfo_exists():
                self.finish()
                return False
        except tk.TclError:  # pragma: no cover
            self.finish()
            return False
        if self._started is None:
            self._started = time.perf_counter()
        t = min(1.0, (time.perf_counter() - self._started) / self.duration)
        self._bake_card_step(t)
        try:
            self._render(t)
        except tk.TclError:  # pragma: no cover
            self.finish()
            return False
        if t >= 1.0:
            self.finish()
            return False
        return True

    def _bake_card_step(self, t: float) -> None:
        """Dopieka jeden krok krycia karty na klatkę, zanim karta się pokaże.

        Siedem kroków krycia to siedem obrazów Tk; zrobione naraz zamrażały
        grę na ~100-200 ms. Karta wjeżdża od 52% (odkrycie) i 72% (podróż),
        więc jest na to dużo czasu i żadna klatka nie czeka na wszystkie.
        """
        if not self._pending_steps or t > 0.50:
            return
        self._card(self._centred, self._pending_steps.pop())

    # --- wspólny cache wypieków ---

    def _bake_get(self, key):
        """Wpis ze wspólnego cache; None, gdy go nie ma albo wypadł z limitu."""
        entries = self._bakes["entries"]
        item = entries.pop(key, None)
        if item is None:
            return None
        entries[key] = item  # ostatnio użyte wraca na koniec kolejki
        return item[0]

    def _bake_put(self, key, value, pixels: int):
        """Zapisuje wypiek i usuwa najstarsze wpisy ponad limit pamięci."""
        entries = self._bakes["entries"]
        old = entries.pop(key, None)
        if old is not None:
            self._bakes["pixels"] -= old[1]
        entries[key] = (value, pixels)
        self._bakes["pixels"] += pixels
        while self._bakes["pixels"] > _BAKE_PIXELS and len(entries) > 1:
            oldest = next(iter(entries))
            self._bakes["pixels"] -= entries.pop(oldest)[1]
        return value

    def _bake_add(self, key, pixels: int) -> None:
        """Dolicza pamięć obrazu dopisanego później do istniejącego wpisu."""
        item = self._bakes["entries"].get(key)
        if item is None:
            return
        self._bakes["entries"][key] = (item[0], item[1] + pixels)
        self._bakes["pixels"] += pixels

    # --- sprite'y ---

    def _source(self, world_id: str):
        """Obiekt świata przycięty do swojej zawartości.

        PNG czytamy raz na całą sesję (wspólny cache): dekodowanie 1024 px
        kosztuje ~16 ms, a ta sama planeta wraca w każdej scenie.
        """
        mod = _pil()
        if mod is None or not world_id:
            return None
        Image = mod[0]
        source = self._sources.get(world_id)
        if source is not None:
            return source
        source = self._bake_get(("hero", world_id))
        if source is None:
            path = self.assets / f"space_hero_{world_id}.png"
            if not path.is_file():
                return None
            with Image.open(path) as opened:
                source = opened.convert("RGBA")
            box = source.getbbox()
            if box:
                source = source.crop(box)
            self._bake_put(("hero", world_id), source, source.width * source.height * 2)
        crop = float(self._spec.get("crop", 1.0)) if world_id == self.world_id else 1.0
        if crop < 1.0:
            cw, ch = source.width, source.height
            side_w, side_h = int(cw * crop), int(ch * crop)
            left, top = (cw - side_w) // 2, (ch - side_h) // 2
            source = source.crop((left, top, left + side_w, top + side_h))
        self._sources[world_id] = source
        return source

    def _make_photo(self, image):
        mod = _pil()
        if mod is None:
            return None
        return mod[5].PhotoImage(image, master=self.stage.root)

    def _hero_sizes(self, world_id: str, base_px: float, wide_fraction: float,
                    steps: int, *, from_scale: float = 0.66, to_scale: float = 1.0,
                    blur_from: float = 0.0) -> list[tuple[int, float]]:
        """Rozmiary kolejnych klatek obiektu — bez liczenia obrazów.

        Wcześniej cała lista sprite'ów powstawała przed startem sceny: 12
        obrazów po ~18 ms dawało widoczne zatrzymanie po zakupie świata.
        """
        source = self._source(world_id)
        if source is None:
            return []
        wide = source.width > source.height * 1.35
        if wide:
            span = min(self.window * wide_fraction,
                       base_px * source.width / max(1, source.height))
            # szerokie obiekty (Saturn z pierścieniami) przerysowują duży
            # prostokąt, więc mniej klatek = mniej szarpnięć
            steps = max(6, int(steps * 0.7))
        else:
            span = base_px
        specs: list[tuple[int, float]] = []
        for index in range(max(2, steps)):
            frac = index / (steps - 1)
            size = max(12, int(span * (from_scale + (to_scale - from_scale) * frac)))
            blur = 0.0
            if blur_from > 0.0 and frac < 0.75:
                blur = blur_from * (1.0 - frac / 0.75) ** 1.4
            specs.append((size, blur))
        return specs

    def _hero_base(self, world_id: str, max_px: float):
        """Źródło świata przeskalowane RAZ do największego potrzebnego rozmiaru.

        Bez tego każdy sprite powstawał z oryginału 1024 px i kosztował ~18 ms;
        z gotowej bazy resize jest kilkakrotnie tańszy.
        """
        mod = _pil()
        if mod is None:
            return None
        Image, _Draw, _Enhance, _Filter, _Font, _Tk = mod[:6]
        source = self._source(world_id)
        if source is None:
            return None
        bucket = max(64, int(math.ceil(max_px / 64.0) * 64))
        key = ("base", world_id, bucket)
        cached = self._sprite_cache.get(key)
        if cached is not None:
            return cached
        if max(source.width, source.height) <= bucket:
            art = source
        else:
            ratio = bucket / max(source.width, source.height)
            art = source.resize((max(8, int(source.width * ratio)),
                                 max(8, int(source.height * ratio))), Image.BILINEAR)
        self._sprite_cache[key] = art
        return art

    def _hero_image(self, world_id: str, spec, base_px: float = 0.0):
        """Sprite obiektu jako obraz PIL (bez konwersji do Tk)."""
        mod = _pil()
        if mod is None or not spec:
            return None
        Image, _Draw, _Enhance, ImageFilter, _Font, _Tk = mod[:6]
        size, blur = spec
        source = (self._hero_base(world_id, base_px) if base_px > 0
                  else self._source(world_id))
        if source is None:
            return None
        ratio = size / max(source.width, source.height)
        target = (max(8, int(source.width * ratio)), max(8, int(source.height * ratio)))
        art = source.resize(target, Image.BILINEAR)
        if blur >= 0.6:
            art = art.filter(ImageFilter.GaussianBlur(blur))
        return self._fade_edges(art)

    def _fade_edges(self, art):
        """Wygasza alfa przy krawędzi sprite'a.

        Sprite jest wklejany w wycinek tła; poświata sięgająca krawędzi
        zostawiała widoczny prostokąt wokół planety.
        """
        mod = _pil()
        if mod is None or art is None or art.mode != "RGBA":
            return art
        Image, ImageDraw, _Enhance, _Filter, _Font, _Tk, ImageChops = mod
        w, h = art.size
        fade = max(2, int(min(w, h) * 0.045))
        mask = Image.new("L", (w, h), 255)
        draw = ImageDraw.Draw(mask)
        for step in range(fade):
            value = int(255 * (step / fade) ** 0.8)
            draw.rectangle([step, step, w - 1 - step, h - 1 - step], outline=value)
        art.putalpha(ImageChops.multiply(art.getchannel("A"), mask))
        return art

    def _region_photo(self, world_id: str, spec, cx: float, cy: float,
                      base_px: float = 0.0, cache: bool = True):
        """Sprite wklejony w wycinek tła — zwraca (obraz RGB, x, y).

        Tk miesza kanał alfa piksel po pikselu: miękka poświata Pustki
        kosztowała 200 ms na jedno zdjęcie sprite'a, a zwykły obraz RGB 3 ms.
        Wklejenie w tło liczy się raz i daje szybki obraz bez przezroczystości.
        """
        mod = _pil()
        if mod is None or not spec or self._bg_art is None:
            return None
        Image, ImageDraw = mod[0], mod[1]
        art = self._hero_image(world_id, spec, base_px)
        if art is None:
            return None
        w, h = art.size
        x = int(round(cx - w / 2.0))
        y = int(round(cy - h / 2.0))
        key = ("region", world_id, w, h, int(round(spec[1])), x, y)
        if cache:
            cached = self._sprite_cache.get(key)
            if cached is not None:
                return cached
        base = self._bg_art.crop((x, y, x + w, y + h))
        region = base.convert("RGBA")
        region.alpha_composite(art)
        # brzeg wycinka wraca do tła: bez tego wokół małego, rozmytego
        # obiektu widać ciemny prostokąt
        edge = max(2, int(min(w, h) * 0.10))
        mask = Image.new("L", (w, h), 255)
        mask_draw = ImageDraw.Draw(mask)
        for step in range(edge):
            value = int(255 * (step / edge) ** 1.1)
            mask_draw.rectangle([step, step, w - 1 - step, h - 1 - step], outline=value)
        region = Image.composite(region.convert("RGB"), base, mask)
        result = (self._make_photo(region), x, y)
        if cache:
            self._sprite_cache[key] = result
        return result

    def _fill_photo(self, size: tuple[int, int], colour=(8, 10, 16, 255)):
        mod = _pil()
        if mod is None:
            return None
        Image = mod[0]
        return self._make_photo(Image.new("RGBA", size, colour))

    def _background(self):
        """Tło sceny: gradient, mgławica, gwiazdy i winieta.

        Wypiek trwa ~100 ms i zależy tylko od rozmiaru i świata, więc trafia
        do wspólnego cache: kolejna scena w tym rozmiarze go nie liczy.
        """
        mod = _pil()
        if mod is None:
            return None
        Image, ImageDraw, ImageEnhance, ImageFilter, _Font, _Tk = mod[:6]
        key = ("bg", self.world_id, self.window, self.height)
        cached = self._bake_get(key)
        if cached is not None:
            self._bg_art, photo = cached
            return photo
        w, h = self.window, self.height
        rng = random.Random(hash(self.world_id) & 0xFFFF)

        small = Image.new("RGB", (8, 64))
        draw = ImageDraw.Draw(small)
        dark = (3, 4, 8)
        for y in range(64):
            t = y / 63
            draw.line([(0, y), (8, y)], fill=_mix(dark, self.accent_rgb, 0.16 * t ** 1.5))
        bg = small.resize((w, h), Image.BICUBIC)

        for _ in range(5):
            radius = int(rng.uniform(0.24, 0.58) * h)
            cx = rng.uniform(0.30, 1.05) * w
            cy = rng.uniform(0.10, 0.95) * h
            halo = _radial_mask(radius * 2, gain=0.30, power=2.4)
            tint = Image.new("RGB", (radius * 2, radius * 2), self.accent_rgb)
            bg.paste(tint, (int(cx - radius), int(cy - radius)), halo)

        # gwiazdy w połowie rozdzielczości: 4x mniej elips, po powiększeniu
        # różnicy nie widać na drobnych punktach
        star_layer = Image.new("RGB", (w // 2, h // 2), (0, 0, 0))
        star_draw = ImageDraw.Draw(star_layer)
        stars = int(w * h / 2200)
        for _ in range(stars):
            x = rng.uniform(0, w // 2)
            y = rng.uniform(0, h // 2)
            bright = rng.random() ** 2.4
            value = int(40 + 170 * bright)
            radius = 0.3 + 0.7 * bright
            star_draw.ellipse([x - radius, y - radius, x + radius, y + radius],
                              fill=(value, value, min(255, value + 18)))
        stars_big = star_layer.resize((w, h), Image.BILINEAR)
        bg = Image.composite(stars_big, bg, stars_big.convert("L"))
        draw = ImageDraw.Draw(bg)
        for _ in range(12):
            x = rng.uniform(0.05, 0.95) * w
            y = rng.uniform(0.05, 0.95) * h
            glow = _radial_mask(64, gain=0.55, power=3.2)
            bg.paste(Image.new("RGB", (64, 64), (225, 232, 250)),
                     (int(x - 32), int(y - 32)), glow)
            draw = ImageDraw.Draw(bg)
            draw.line([x - 5, y, x + 5, y], fill=(196, 208, 232), width=1)
            draw.line([x, y - 5, x, y + 5], fill=(196, 208, 232), width=1)

        # winieta
        vignette = Image.radial_gradient("L").resize((w, h), Image.BILINEAR)
        vignette = vignette.point([int((v / 255.0) ** 0.30 * 255) for v in range(256)])
        dark_layer = Image.new("RGB", (w, h), (2, 3, 6))
        bg = Image.composite(dark_layer, bg, vignette)
        self._bg_art = bg.convert("RGB")
        photo = self._make_photo(bg.convert("RGBA"))
        self._bake_put(key, (self._bg_art, photo), w * h * 2)
        return photo

    def _font(self, name: str, size: int):
        mod = _pil()
        if mod is None:
            return None
        ImageFont = mod[4]
        path = self.assets / "fonts" / name
        try:
            return ImageFont.truetype(str(path), size)
        except OSError:
            return ImageFont.load_default()

    def _card(self, centred: bool, step: int):
        """Karta napisów dla jednego kroku krycia.

        Napisy rysujemy RAZ, a kolejne kroki krycia powstają przez
        pomnożenie kanału alfa — rysowanie tekstu siedem razy kosztowało
        ~50 ms i szarpało animacją przy każdym kroku.
        """
        step = max(0, min(6, int(step)))
        key = ("card", centred, step)
        cached = self._sprite_cache.get(key)
        if cached is not None:
            return cached
        entry = self._card_entry(centred)
        art = entry["art"]
        if art is None:
            return None
        photo = entry["steps"].get(step)
        if photo is None:
            mod = _pil()
            if mod is None:
                return None
            Image, _Draw, _Enhance, _Filter, _Font, _Tk, _Chops = mod[:7]
            if step < 6:
                flat = Image.new("L", art.size, int(round(255 * step / 6.0)))
                piece = art.copy()
                piece.putalpha(_Chops.multiply(piece.getchannel("A"), flat))
            else:
                piece = art
            photo = self._make_photo(piece)
            entry["steps"][step] = photo
            self._bake_add(entry["key"], art.width * art.height * 2)
        result = (photo, entry["position"])
        self._sprite_cache[key] = result
        return result

    def _card_entry(self, centred: bool):
        """Wpis karty we wspólnym cache: artefakt PIL i gotowe kroki krycia."""
        key = ("card", self.world_id, centred, self._wide, self.window,
               self.height, self.title, self.subtitle, self.chip,
               self.kicker, self.accent_rgb)
        entry = self._bake_get(key)
        if entry is not None:
            return entry
        entry = {"key": key, "art": None, "position": (0, 0), "steps": {}}
        art, position = self._card_bake(centred) or (None, None)
        entry["art"], entry["position"] = art, position
        pixels = 0
        if art is not None:
            entry["steps"][6] = self._make_photo(art)
            pixels = art.width * art.height * 4
        return self._bake_put(key, entry, pixels)

    def _card_art(self, centred: bool):
        """Karta napisów w pełnym kryciu, przycięta do treści."""
        entry = self._card_entry(centred)
        if entry["art"] is None:
            return None
        return entry["art"], entry["position"]

    def _card_bake(self, centred: bool):
        """Rysuje napisy karty raz — pozostałe kroki to mnożenie alfa."""
        mod = _pil()
        if mod is None:
            return None
        Image, ImageDraw, _Enhance, _Filter, _Font, _Tk = mod[:6]
        wide = self._wide
        if centred:
            card_w = int(self.window * 0.62)
            card_h = int(self.height * 0.19)
            position = ((self.window - card_w) // 2, int(self.height * 0.775))
        else:
            margin = int(self.window * 0.062)
            card_w = int(self.window * (0.44 if wide else 0.86))
            card_h = int(self.height * (0.62 if wide else 0.34))
            # w pionie napisy idą POD planetą, nie na nią
            position = (margin, int(self.height * (0.30 if wide else 0.62)))
        byte = 255
        card = Image.new("RGBA", (max(40, card_w), max(40, card_h)), (0, 0, 0, 0))
        draw = ImageDraw.Draw(card)
        if centred:
            font = self._font(FONT_NAME, max(16, int(self.height * 0.052)))
            kicker_font = self._font(FONT_MONO, max(9, int(self.height * 0.015)))
            text = self.title.upper()
            kicker_w = int(sum(kicker_font.getlength(c) + 3 for c in self.kicker))
            top = int(card.height * 0.32)
            draw.text(((card.width - kicker_w) // 2, top), self.kicker,
                      font=kicker_font, fill=self.accent_rgb + (byte,))
            draw.text(((card.width - font.getlength(text)) // 2,
                       top + kicker_font.size + int(self.height * 0.008)),
                      text, font=font, fill=(248, 244, 234, byte))
        else:
            kicker_font = self._font(FONT_MONO, max(9, int(self.height * 0.017)))
            title_font = self._font(FONT_TITLE, max(22, int(self.height * 0.078)))
            body_font = self._font(FONT_BODY, max(11, int(self.height * 0.026)))
            chip_font = self._font(FONT_NAME, max(10, int(self.height * 0.022)))
            x = 0
            for char in self.kicker:
                draw.text((x, 0), char, font=kicker_font,
                          fill=self.accent_rgb + (byte,))
                x += int(kicker_font.getlength(char) + self.height * 0.004)
            title_y = int(self.height * 0.045)
            draw.text((0, title_y), self.title.upper(), font=title_font,
                      fill=(248, 244, 234, byte))
            words = self.subtitle.split()
            lines: list[str] = []
            current = ""
            for word in words:
                probe = f"{current} {word}".strip()
                if body_font.getlength(probe) > card_w - 8 and current:
                    lines.append(current)
                    current = word
                else:
                    current = probe
            if current:
                lines.append(current)
            body_y = title_y + int(self.height * 0.105)
            line_h = int(self.height * 0.036)
            for index, line in enumerate(lines[:2]):
                draw.text((0, body_y + index * line_h), line, font=body_font,
                          fill=(186, 198, 214, byte))
            if self.chip:
                pad_x = int(self.height * 0.018)
                chip_w = int(chip_font.getlength(self.chip) + pad_x * 2)
                chip_h = int(chip_font.size * 1.75)
                chip_y = body_y + line_h * min(2, len(lines)) + int(self.height * 0.026)
                draw.rounded_rectangle([0, chip_y, chip_w, chip_y + chip_h],
                                       radius=chip_h // 2,
                                       fill=_mix(self.accent_rgb, (255, 255, 255), 0.15)
                                       + (int(byte * 0.95),))
                draw.text((pad_x, chip_y + chip_h / 2 - chip_font.size * 0.62),
                          self.chip, font=chip_font, fill=(30, 24, 12, byte))
        tight = card.getbbox()
        if tight:
            card = card.crop(tight)
            position = (position[0] + tight[0], position[1] + tight[1])
        return card, position

    def _glow_region(self, radius: int, colour, gain: float = 1.0):
        """Rozbłysk wklejony w tło — zwraca (obraz RGB, x, y).

        Maska jest pieczona, więc klatka tylko skaluje i wkleja gotowy obraz.
        `gain` przygasza światło w kolejnych klatkach bez liczenia maski.
        """
        mod = _pil()
        if mod is None or self._bg_art is None or radius < 4:
            return None
        Image, _Draw, _Enhance, _Filter, _Font, _Tk, _Chops = mod[:7]
        gain = max(0.0, min(1.0, gain))
        key = ("glow", int(radius), colour, round(gain, 2))
        cached = self._sprite_cache.get(key)
        if cached is not None:
            return cached
        mask = _burst_mask()
        if mask is None:
            return None
        if gain < 0.999:
            flat = Image.new("L", mask.size, int(round(255 * gain)))
            mask = _Chops.multiply(mask, flat)
        size = radius * 2
        x = int(round(self.window / 2.0 - radius))
        y = int(round(self.height / 2.0 - radius))
        # przycinamy do tła, żeby poza kadrem nie wstawić czarnych narożników
        x0, y0 = max(0, x), max(0, y)
        x1 = min(self._bg_art.width, x + size)
        y1 = min(self._bg_art.height, y + size)
        if x1 - x0 < 2 or y1 - y0 < 2:
            return None
        art = Image.new("RGBA", (size, size), tuple(colour) + (255,))
        art.putalpha(mask.resize((size, size), Image.BILINEAR))
        art = art.crop((x0 - x, y0 - y, x1 - x, y1 - y))
        region = self._bg_art.crop((x0, y0, x1, y1)).convert("RGBA")
        region.alpha_composite(art)
        result = (self._make_photo(region.convert("RGB")), x0, y0)
        self._sprite_cache[key] = result
        return result

    # --- geometria ---

    def _swap(self, item, key: str, photo) -> None:
        """Podmienia obraz tylko wtedy, gdy sprite naprawdę się zmienił.

        Tk przerysowywał cały obszar obiektu przy KAŻDYM itemconfigure, nawet
        z tym samym obrazem — przy szerokim Saturnie to było ~25 ms na klatkę.
        """
        if item is None or photo is None:
            return
        if self._last.get(key) is photo:
            return
        self._last[key] = photo
        self.canvas.itemconfigure(item, image=photo)

    def _show(self, item, visible: bool) -> None:
        if item is None:
            return
        key = ("state", str(item))
        state = "normal" if visible else "hidden"
        if self._last.get(key) == state:
            return
        self._last[key] = state
        self.canvas.itemconfigure(item, state=state)

    def _center(self) -> tuple[float, float]:
        if self._wide:
            return self.window * 0.70, self.height * 0.50
        return self.window * 0.50, self.height * 0.33

    def _bar_height(self) -> int:
        return int(self.height * 0.055)

    def _chrome(self) -> None:
        """Paski kinowe i podpowiedź — raz, jako elementy płótna."""
        bar = self._bar_height()
        self.canvas.create_rectangle(0, 0, self.window, bar, fill="#000000",
                                     width=0, tags=TAG)
        self.canvas.create_rectangle(0, self.height - bar, self.window, self.height,
                                     fill="#000000", width=0, tags=TAG)
        self.canvas.create_text(self.window - 24, self.height - bar - 10,
                                text=self.skip_label, anchor="se",
                                fill="#969fb0", font=("Segoe UI", 10), tags=TAG)


class WorldReveal(_Cinema):
    """Pełnoekranowe odkrycie świata po zakupie."""

    HERO = 0.62

    def __init__(self, stage, animator, *, assets: Path, world_id: str,
                 accent: str, title: str, subtitle: str, chip: str,
                 kicker: str = "O D K R Y C I E", skip_label: str = "Pomiń  ·  Esc",
                 duration_scale: float = 1.0, on_done=None) -> None:
        ready = stage.prepare()
        super().__init__(
            stage, animator, assets=assets, world_id=world_id, accent=accent,
            title=title, subtitle=subtitle, chip=chip, kicker=kicker,
            duration=REVEAL_TIME.get(world_id, 4.6), skip_label=skip_label,
            duration_scale=duration_scale, on_done=on_done,
        )
        self._spec = FX.get(world_id, FX["earth"])
        if not ready or _pil() is None:
            self.finish()
            return
        # elementy powstają na ukrytej nakładce: każda zmiana na widocznej
        # warstwowej nakładce zmusza system do złożenia całego ekranu
        self._build()
        stage.reveal()
        if animator is not None:
            animator.track(self._key, self._step, every_ms=FRAME_MS, tag="cinematic")
        if stage.overlay is not None:
            self._bind_skip(stage.overlay)

    def _build(self) -> None:
        mod = _pil()
        if mod is None:
            return
        Image, _Draw, _Enhance, _Filter, _Font, ImageTk = mod[:6]
        C = self.canvas
        cx, cy = self._center()
        self._cx, self._cy = cx, cy

        # paski kinowe i winieta są częścią jednego obrazu tła
        self._bg_photo = self._background()
        self._photo = self._bg_photo
        self._image_item = C.create_image(0, 0, image=self._bg_photo,
                                          anchor="nw", tags=TAG)
        self._chrome()

        hero_px = self.height * (self.HERO if self._wide else 0.50) * float(
            self._spec.get("zoom", 1.0))
        self._hero_px = hero_px

        # pierścienie: cienkie elipsy, gasną przez przyciemnianie koloru
        self._hero_item = C.create_image(0, 0, anchor="nw", state="hidden", tags=TAG)

        self._ring_items = []
        wide = 1.0 if self._spec.get("wide") else 0.62
        for _ in range(int(self._spec.get("rings", 0))):
            item = C.create_oval(cx - 4, cy - 3, cx + 4, cy + 3,
                                 outline=_rgb_hex(self._accent_dim(0.0)),
                                 width=max(1, int(self.height * 0.0016)),
                                 state="hidden", tags=TAG)
            self._ring_items.append(item)
        self._ring_wide = wide


        # szerokie obiekty (Saturn) muszą zmieścić się po prawej stronie kadru:
        # bohater stoi na 0,70 szerokości, więc zostaje 0,30 na każdą stronę
        self._hero_specs = self._hero_sizes(
            self.world_id, hero_px, 0.58, 14, from_scale=0.66, to_scale=1.0)

        # cząstki: drobne owale, pozycje liczone z zegara
        rng = random.Random(hash(self.world_id) & 0xFFFF)
        self._particles = []
        count = min(26, int(self._spec.get("sparks", 0)) + int(self._spec.get("dust", 0)))
        for _ in range(count):
            size = rng.uniform(0.9, 2.4) * (self.height / 720)
            item = C.create_oval(0, 0, size, size, width=0,
                                 fill=_rgb_hex(self._accent_dim(0.35)), tags=TAG)
            self._particles.append({
                "item": item,
                "x": rng.uniform(0.30, 1.02) * self.window,
                "y": rng.uniform(0.0, 1.0) * self.height,
                "speed": rng.uniform(0.06, 0.22) * self.height,
                "phase": rng.uniform(0.0, math.tau),
                "size": size,
            })

        self._centred = False
        card = self._card(False, 0)
        if card is not None:
            photo, position = card
            self._text_item = C.create_image(position[0], position[1], image=photo,
                                             anchor="nw", state="hidden", tags=TAG)
        else:
            self._text_item = None
        # pozostałe kroki krycia dopiekają się po jednym na klatkę w pierwszych
        # 0,5 s sceny: wszystkie naraz zamrażały grę przed startem
        self._pending_steps = list(range(1, 7))
        self._built = True
        self._render(0.0)

    def _accent_dim(self, fade: float) -> tuple[int, int, int]:
        """Kolor pierścienia: przy fade=0 ciemny, przy 1 jasny akcent."""
        return _mix(self.accent_rgb, (16, 20, 30), 0.74 - 0.42 * fade)

    def _render(self, t: float) -> None:
        if not self._built:
            return
        C = self.canvas
        ease = _ease_out(min(1.0, t / 0.45))
        breathe = 1.0 + 0.012 * math.sin(t * 2.2)
        specs = self._hero_specs
        if self._hero_item is not None and specs:
            grow = (0.66 + 0.34 * ease) * breathe
            frac = max(0.0, min(1.0, (grow - 0.66) / 0.34))
            index = min(len(specs) - 1, int(round(frac * (len(specs) - 1))))
            region = self._region_photo(self.world_id, specs[index],
                                        self._cx, self._cy, specs[-1][0])
            if region is not None:
                self._swap(self._hero_item, "hero", region[0])
                C.coords(self._hero_item, region[1], region[2])
                self._show(self._hero_item, True)

        for index, item in enumerate(self._ring_items):
            local = max(0.0, min(1.0, (t - 0.12 - index * 0.10) / 0.55))
            if local <= 0.0:
                C.itemconfigure(item, state="hidden")
                continue
            radius = self._hero_px * 0.50 * (0.52 + 0.62 * _ease_out(local))
            fade = local ** 1.6
            C.itemconfigure(item, state="normal",
                            outline=_rgb_hex(self._accent_dim(0.35 + 0.65 * fade)))
            C.coords(item, self._cx - radius, self._cy - radius * self._ring_wide,
                     self._cx + radius, self._cy + radius * self._ring_wide)

        for particle in self._particles:
            y = (particle["y"] - particle["speed"] * t * 2.0) % (self.height + 40) - 20
            x = particle["x"] + math.sin(t * 3.4 + particle["phase"]) * 0.008 * self.window
            size = particle["size"]
            C.coords(particle["item"], x, y, x + size, y + size)

        if self._text_item is not None:
            if t > 0.52:
                step = int(min(6, max(0, round((t - 0.52) / 0.20 * 6))))
                card = self._card(False, step)
                if card is not None:
                    self._swap(self._text_item, "text", card[0])
                self._show(self._text_item, True)
            else:
                self._show(self._text_item, False)


class WorldTravel(_Cinema):
    """Podróż między światami: świat źródłowy ucieka, smugi, błysk, cel."""

    def __init__(self, stage, animator, *, assets: Path, world_id: str,
                 accent: str, source_accent: str, title: str, subtitle: str,
                 chip: str, kicker: str = "P O D R Ó Ż",
                 skip_label: str = "Pomiń  ·  Esc", duration_scale: float = 1.0,
                 source_id: str = "", on_done=None) -> None:
        ready = stage.prepare()
        super().__init__(
            stage, animator, assets=assets, world_id=world_id, accent=accent,
            title=title, subtitle=subtitle, chip=chip, kicker=kicker,
            duration=TRAVEL_TIME.get(world_id, 2.0), skip_label=skip_label,
            source_accent=source_accent,
            source_id=source_id, duration_scale=duration_scale, on_done=on_done,
        )
        self._spec = {"glow": 0.85}
        if not ready or _pil() is None:
            self.finish()
            return
        # elementy powstają na ukrytej nakładce: każda zmiana na widocznej
        # warstwowej nakładce zmusza system do złożenia całego ekranu
        self._build()
        stage.reveal()
        if animator is not None:
            animator.track(self._key, self._step, every_ms=FRAME_MS, tag="cinematic")
        if stage.overlay is not None:
            self._bind_skip(stage.overlay)

    def _streak_photo(self, length: float, thick: float, colour, angle: float):
        """Miękka smuga światła: maska komety, przycięta do rozmiaru i obrócona."""
        mod = _pil()
        if mod is None:
            return None
        Image, _Draw, _Enhance, _Filter, _Font, _Tk, _Chops = mod[:7]
        mask = _comet_mask()
        if mask is None:
            return None
        width = max(40, int(length))
        height = max(12, int(thick))
        small = mask.resize((width, height), Image.BILINEAR)
        # obrót na masce (1 bajt/piksel) jest ~4x szybszy niż na RGBA;
        # NEAREST wystarcza, bo krawędź smugi i tak jest rozmyta
        rotated = small.rotate(-math.degrees(angle), resample=Image.NEAREST,
                               expand=True)
        tight = rotated.getbbox()
        if tight:
            rotated = rotated.crop(tight)
        sprite = Image.new("RGBA", rotated.size, tuple(colour) + (255,))
        sprite.putalpha(rotated)
        return self._make_photo(sprite)

    def _streak_plan(self) -> list[dict]:
        """Smugi przelotu: geometria i sprite'y, liczone raz na rozmiar i kolory.

        Wypiek 32 smug trwa ~85-270 ms, a zależy tylko od rozmiaru sceny i
        dwóch kolorów, więc przelot między tą samą parą światów go nie liczy.
        """
        key = ("streaks", self.window, self.height, self.accent_rgb, self.source_rgb)
        cached = self._bake_get(key)
        if cached is not None:
            return cached
        rng = random.Random(11)
        plan: list[dict] = []
        palette = (
            _mix(self.accent_rgb, (255, 255, 255), 0.72),
            _mix(self.source_rgb, (222, 234, 255), 0.76),
            (255, 252, 244),
            _mix(self.accent_rgb, self.source_rgb, 0.45),
        )
        reach = math.hypot(self.window, self.height) * 0.62
        index = 0
        for wave in _WAVES:
            for _ in range(wave["count"]):
                angle = (index / _STREAK_COUNT) * math.tau + rng.uniform(-0.13, 0.13)
                index += 1
                inner = rng.uniform(*wave["inner"]) * self.window
                length = rng.uniform(0.14, 0.30) * self.window
                if index % 5 == 2:
                    length *= 1.55
                length *= wave.get("longer", 1.0)
                thick = length * rng.uniform(0.05, 0.10)
                bright = 0.55 + 0.45 * rng.random() ** 1.1
                colour = _mix((6, 8, 14), rng.choice(palette), bright)
                # przygaszone warianty idą na początek: smuga jaśnieje w locie
                photos = [self._streak_photo(length, thick, colour, angle)]
                for level in wave.get("fade", ()):
                    photos.insert(0, self._streak_photo(
                        length, thick, _mix((6, 8, 14), colour, level), angle))
                plan.append({
                    "photos": photos,
                    "angle": angle,
                    "inner": inner,
                    "distance": max(120.0, reach - inner + rng.uniform(0.0, 240.0)),
                    "start": rng.uniform(*wave["start"]),
                    "speed": rng.uniform(*wave["speed"]),
                })
        pixels = sum(
            photo.width() * photo.height()
            for streak in plan for photo in streak["photos"] if photo is not None
        )
        return self._bake_put(key, plan, pixels * 2)

    def _build(self) -> None:
        mod = _pil()
        if mod is None:
            return
        Image, _Draw, _Enhance, _Filter, _Font, ImageTk = mod[:6]
        C = self.canvas
        cx, cy = self.window / 2.0, self.height / 2.0
        self._cx, self._cy = cx, cy

        self._bg_photo = self._background()
        self._photo = self._bg_photo
        self._image_item = C.create_image(0, 0, image=self._bg_photo,
                                          anchor="nw", tags=TAG)
        self._chrome()

        # rozbłysk: krótkie, jasne światło pod smugami i pod planetą, więc
        # niczego nie zasłania ani nie przecina. Trwa ~0,17 s.
        self._glow_regions = []
        hot = _mix(self.accent_rgb, (255, 255, 255), 0.96)
        for radius, gain in ((64, 1.0), (96, 0.62), (140, 0.30)):
            region = self._glow_region(radius, hot, gain)
            if region is not None:
                self._glow_regions.append(region)
        self._flash_item = C.create_image(0, 0, anchor="nw", state="hidden", tags=TAG)

        # smugi: pieczone sprite'y komety o różnych długościach, grubościach
        # i jasności, wirujące od środka na zewnątrz. Jeden element płótna na
        # smugę — rozmycie jest w obrazku, więc klatka kosztuje tyle, co ruch.
        # element płótna powstaje dopiero, gdy smuga naprawdę leci: 32 obrazy
        # tworzone na zapas kosztowały ~30 ms przed startem sceny
        self._streaks = []
        for plan in self._streak_plan():
            streak = dict(plan)
            streak["item"] = None
            streak["step"] = len(plan["photos"]) - 1
            streak["shown"] = False
            self._streaks.append(streak)

        self._target_specs = self._hero_sizes(
            self.world_id, self.height * 0.58, 0.66, 14,
            from_scale=0.17, to_scale=1.0, blur_from=9.0)
        self._target_item = C.create_image(0, 0, anchor="nw", state="hidden", tags=TAG)

        self._leave_specs = (self._hero_sizes(
            self.source_id, self.height * 0.62, 0.62, 10,
            from_scale=1.0, to_scale=0.10) if self.source_id else [])
        self._leave_item = C.create_image(0, 0, anchor="nw", state="hidden", tags=TAG)

        self._centred = True
        card = self._card(True, 0)
        if card is not None:
            photo, position = card
            self._text_item = C.create_image(position[0], position[1], image=photo,
                                             anchor="nw", state="hidden", tags=TAG)
        else:
            self._text_item = None
        # pozostałe kroki krycia dopiekają się po jednym na klatkę w pierwszych
        # 0,5 s sceny: wszystkie naraz zamrażały grę przed startem
        self._pending_steps = list(range(1, 7))
        self._built = True
        self._render(0.0)

    def _render(self, t: float) -> None:
        if not self._built:
            return
        C = self.canvas

        # 1. świat źródłowy: maleje, ucieka w górę-lewo i znika
        if self._leave_item is not None and self._leave_specs:
            if t < 0.40:
                leave = min(1.0, t / 0.40)
                index = min(len(self._leave_specs) - 1,
                            int(round(leave ** 0.75 * (len(self._leave_specs) - 1))))
                drift = _ease_out(leave)
                region = self._region_photo(
                    self.source_id, self._leave_specs[index],
                    self._cx - self.window * 0.26 * drift,
                    self._cy - self.height * 0.20 * drift,
                    self._leave_specs[0][0], cache=False)
                if region is not None:
                    self._swap(self._leave_item, "leave", region[0])
                    C.coords(self._leave_item, region[1], region[2])
                    self._show(self._leave_item, True)
            else:
                self._show(self._leave_item, False)

        # 2. smugi: lecą od środka na zewnątrz, każda w swoim tempie
        for streak in self._streaks:
            run = (t - streak["start"]) / _STREAK_BURST * streak["speed"]
            if run <= 0.0 or run >= 1.35:
                if streak["shown"]:
                    C.itemconfigure(streak["item"], state="hidden")
                    streak["shown"] = False
                continue
            if streak["item"] is None:
                streak["item"] = C.create_image(
                    0, 0, image=streak["photos"][streak["step"]], anchor="center",
                    state="hidden", tags=TAG)
            if not streak["shown"]:
                C.itemconfigure(streak["item"], state="normal")
                streak["shown"] = True
            photos = streak["photos"]
            step = sum(run >= limit for limit in _FADE_RUN) if len(photos) > 1 else 0
            if step != streak["step"]:
                C.itemconfigure(streak["item"], image=photos[step])
                streak["step"] = step
            travel = streak["distance"] * (run ** 1.5)
            radius = streak["inner"] + travel
            C.coords(streak["item"],
                     self._cx + math.cos(streak["angle"]) * radius,
                     self._cy + math.sin(streak["angle"]) * radius)

        # 3. błysk w połowie przelotu: krótki i jasny
        if self._flash_item is not None and self._glow_regions:
            half = _FLASH_LIFE / 2.0
            left = abs(t - _FLASH_AT)
            if left < half:
                flash = 1.0 - left / half
                index = min(len(self._glow_regions) - 1,
                            int((1.0 - flash) * len(self._glow_regions)))
                region = self._glow_regions[index]
                self._swap(self._flash_item, "flash", region[0])
                C.coords(self._flash_item, region[1], region[2])
                self._show(self._flash_item, True)
            else:
                self._show(self._flash_item, False)

        # 4. cel: z oddali i z rozmycia do pełnej ostrości
        if self._target_item is not None and self._target_specs:
            arrive = max(0.0, min(1.0, (t - 0.44) / 0.54))
            if arrive > 0.0:
                index = min(len(self._target_specs) - 1,
                            int(round(_ease_out(arrive) * (len(self._target_specs) - 1))))
                region = self._region_photo(self.world_id, self._target_specs[index],
                                            self._cx, self._cy, self._target_specs[-1][0])
                if region is not None:
                    self._swap(self._target_item, "target", region[0])
                    C.coords(self._target_item, region[1], region[2])
                    self._show(self._target_item, True)
            else:
                self._show(self._target_item, False)

        # 5. tytuł
        if self._text_item is not None:
            if t > 0.72:
                step = int(min(6, max(0, round((t - 0.72) / 0.20 * 6))))
                card = self._card(True, step)
                if card is not None:
                    self._swap(self._text_item, "text", card[0])
                self._show(self._text_item, True)
            else:
                self._show(self._text_item, False)
