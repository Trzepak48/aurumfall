"""Komponenty ekranu głównego: karta ulepszenia i zakładka z ikoną.

Oba rysowane są na Canvasie z prerenderowanym tłem z `ui_gfx`. Tk nie zna
gradientów ani zaokrągleń z antyaliasingiem, a etykiety zawsze zamalowują
tło własnym kolorem — dlatego treść (nazwa, opis, cena, ikona) jest rysowana
na płótnie, a nie w widżetach. Dzięki temu karta wygląda jak w mockupie i
nadal jest jednym, klikalnym elementem.

Moduł nie importuje gry: funkcje formatowania i tłumaczeń wstrzykuje
`setup()`, więc nie ma cyklicznego importu z `main`.
"""

from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from collections.abc import Callable

import ui_gfx
import ui_theme as T

FRAME_MS = 16

# ikona dobrana do typu ulepszenia (symbol zwracany przez `upgrade_badge`)
GLYPH_ICONS = {"★": "star", "▲": "bolt", "◆": "bank"}
TAB_ICONS = {
    "upgrades": "bolt",
    "worlds": "planet",
    "quests": "scroll",
    "achievements": "trophy",
    "players": "users",
    "stats": "chart",
    "settings": "gear",
}

_fmt: Callable[[float], str] = lambda value: str(int(value))
_loc: Callable[..., str] = lambda pl, en="": pl
_tr: Callable[..., str] = lambda pl, en="": pl


_family = "Inter"
_mono = "IBM Plex Mono"
_display = "Inter Display"
_scale = 1.0


def setup(
    fmt: Callable[[float], str],
    loc: Callable[..., str],
    tr: Callable[..., str],
    family: str = "Inter",
    mono: str = "IBM Plex Mono",
    display: str = "",
) -> None:
    """Wstrzykuje funkcje gry (format liczb, tłumaczenia) bez importu `main`."""
    global _fmt, _loc, _tr, _family, _mono, _display
    _fmt, _loc, _tr = fmt, loc, tr
    _family = family or "Inter"
    _mono = mono or "IBM Plex Mono"
    _display = display or family or "Inter Display"


def set_scale(scale: float) -> None:
    """Skala interfejsu — napisy na płótnach mają ją dostać tak samo jak etykiety Tk."""
    global _scale
    _scale = max(0.6, min(1.6, float(scale)))


def _px_font(size: float, weight: str | None = None, mono: bool = False) -> tkfont.Font:
    """Font w pikselach: ujemny rozmiar omija przeliczanie punktów przez DPI.

    Dzięki temu napis na Canvasie ma dokładnie zaplanowaną wysokość i nie
    rozjeżdża się względem układu przy 125% skalowania systemu Windows.
    """
    options = {"family": _mono if mono else _family, "size": -max(6, round(size * _scale))}
    if weight:
        options["weight"] = weight
    return tkfont.Font(**options)


def _pt_font(size: float, weight: str | None = None, display: bool = False) -> tkfont.Font:
    """Font w punktach — dokładnie ta sama reguła co etykiety Tk w grze.

    Karty i wiersze mierzy się w pikselach (`_px_font`), bo ich układ jest
    policzony pod prerenderowaną grafikę. Paski HUD są oprawą okna, więc mają
    rosnąć razem z pozostałymi napisami przy innym skalowaniu systemu — tak
    jak `ui_font` w `main`. Przy przypiętym skalowaniu Tk (96/72) oba zapisy
    dają ten sam rozmiar, więc wygląd przy 100% się nie zmienia.
    """
    options = {
        "family": _display if display else _family,
        "size": max(6, round(size * _scale)),
    }
    if weight:
        options["weight"] = weight
    return tkfont.Font(**options)


def _ellipsize(font: tkfont.Font, text: str, limit: float) -> str:
    """Tekst w jednej linii: dłuższy kończy się wielokropkiem."""
    if font.measure(text) <= limit:
        return text
    while text and font.measure(text + "…") > limit:
        text = text[:-1]
    return text + "…"


class TabButton(tk.Canvas):
    """Zakładka: ikona + nazwa; aktywna złota, z podkreśleniem pod spodem."""

    HEIGHT = 38

    def __init__(
        self,
        parent: tk.Misc,
        key: str,
        label: str,
        command: Callable[[], None],
        compact: bool = False,
    ) -> None:
        self._key = key
        self._label = label
        self._command = command
        self._active = False
        self._hover = False
        self._compact = compact
        self._icon_name = TAB_ICONS.get(key, "star")
        self._fonts = {False: _px_font(12), True: _px_font(11)}
        self._fonts_bold = {False: _px_font(12, "bold"), True: _px_font(11, "bold")}
        self._widths: dict[bool, int] = {}
        self._icon_cache: dict[str, tk.PhotoImage | None] = {}
        width = self.reqwidth(compact)
        super().__init__(
            parent,
            width=width,
            height=self.HEIGHT,
            bg=T.SURFACE,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self.bind("<Button-1>", lambda _event: self._command())
        self.bind("<Enter>", lambda _event: self.set_hover(True))
        self.bind("<Leave>", lambda _event: self.set_hover(False))
        self._draw()

    # --- miary ---

    def reqwidth(self, compact: bool | None = None) -> int:
        """Szerokość zakładki w danym trybie; mierzy raz, potem bierze z cache."""
        compact = self._compact if compact is None else compact
        icon, gap, left, right = self._metrics(compact)
        return icon + gap + self._label_width(compact) + left + right

    @staticmethod
    def _metrics(compact: bool) -> tuple[int, int, int, int]:
        """Ikona, odstęp, lewy i prawy padding — jedyne miejsce z tymi liczbami."""
        return (13, 3, 5, 8) if compact else (14, 4, 6, 10)

    def _label_width(self, compact: bool) -> int:
        if compact not in self._widths:
            self._widths[compact] = self._fonts[compact].measure(self._label)
        return self._widths[compact]

    def _font(self, bold: bool = False) -> tkfont.Font:
        return (self._fonts_bold if bold else self._fonts)[self._compact]

    def set_compact(self, compact: bool) -> None:
        if compact == self._compact:
            return
        self._compact = compact
        self.configure(width=self.reqwidth())
        self._icon_cache.clear()
        self._draw()

    def apply_ui_scale(self) -> None:
        """Nowa skala UI: przebuduj fonty i zmierz nazwy od nowa."""
        self._fonts = {False: _px_font(12), True: _px_font(11)}
        self._fonts_bold = {False: _px_font(12, "bold"), True: _px_font(11, "bold")}
        self._widths.clear()
        self._icon_cache.clear()
        self.configure(width=self.reqwidth())
        self._draw()

    def set_active(self, active: bool) -> None:
        if active == self._active:
            return
        self._active = active
        self._draw()

    def set_hover(self, hover: bool) -> None:
        if hover == self._hover:
            return
        self._hover = hover
        self._draw()

    # --- rysowanie ---

    def _icon(self, color: str) -> tk.PhotoImage | None:
        if color not in self._icon_cache:
            size, _gap, _left, _right = self._metrics(self._compact)
            self._icon_cache[color] = ui_gfx.icon(self._icon_name, size, color)
        return self._icon_cache[color]

    def _draw(self) -> None:
        if not self.winfo_exists():
            return
        self.delete("all")
        icon_size, gap, left, _right = self._metrics(self._compact)
        color = T.GOLD_SOFT if self._active else (T.TEXT if self._hover else T.MUTED)
        icon = self._icon(T.GOLD if self._active else color)
        if icon is not None:
            self.create_image(left, self.HEIGHT / 2 - 2, image=icon, anchor="w")
        self.create_text(
            left + icon_size + gap,
            self.HEIGHT / 2 - 2,
            text=self._label,
            font=self._font(self._active),
            fill=color,
            anchor="w",
        )


class _SurfaceCanvas(tk.Canvas):
    """Płótno z prerenderowaną powierzchnią: szerokość z `<Configure>` i cache.

    Karta listy, karta kosmetyku i nagłówek profilu robiły dokładnie to samo:
    pamiętały ostatnią szerokość, przerysowywały się tylko przy jej zmianie
    i trzymały własny cache obrazów tła. Trzy kopie tej logiki łatwo było
    rozjechać — teraz jest jedno miejsce.
    """

    def __init__(self, parent: tk.Misc, height: int, bg: str, **kwargs) -> None:
        self._width = 0
        self._photos: dict[object, tk.PhotoImage | None] = {}
        super().__init__(parent, height=height, bg=bg, highlightthickness=0, bd=0, **kwargs)
        self.bind("<Configure>", self._on_configure)

    def _on_configure(self, event: tk.Event) -> None:
        # przeciąganie okna wysyła zdarzenie co piksel — rysujemy tylko przy zmianie
        if abs(event.width - self._width) > 2:
            self._width = int(event.width)
            self._draw()

    def _draw(self) -> None:  # pragma: no cover - każda powierzchnia rysuje sama
        raise NotImplementedError


class CardRow(_SurfaceCanvas):
    """Wspólna karta listy: tło, medalik, kapsuła ceny i reakcje na kursor.

    Ulepszenia, planety i questy różnią się tylko treścią — powierzchnie
    (``ui_gfx.card``), medaliki i kapsuła z ceną w monotypie są te same.
    Podklasa nadpisuje ``_draw`` i woła ``_draw_card`` / ``_draw_medallion`` /
    ``_draw_capsule`` / ``_draw_chip``.
    """

    HEIGHT = 76
    MEDALLION = 17
    SIDE_PAD = 14  # odstęp medalika od lewej krawędzi karty

    def __init__(self, parent: tk.Misc, height: int | None = None, anim=None) -> None:
        self._height = int(height or type(self).HEIGHT)
        self._hover = False
        self._hot = False
        self._pulse = 0.0
        self._icon_cache: dict[tuple[str, int, str], tk.PhotoImage | None] = {}
        self._photo = None
        self._anim = anim
        self._key = f"card-pulse:{id(self)}"
        self._build_fonts()
        super().__init__(parent, height=self._height, bg=T.SURFACE, cursor="hand2")
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)

    # --- fonty i stan ---

    def _build_fonts(self) -> None:
        """Jeden zestaw fontów karty — piksele przeliczone przez skalę UI."""
        self._font_name = _px_font(17, "bold")
        self._font_desc = _px_font(12)
        self._font_price = _px_font(16, "bold", mono=True)
        self._font_chip = _px_font(11, "bold")

    def _on_enter(self, _event: tk.Event | None = None) -> None:
        if not self._hover:
            self._hover = True
            self._draw()

    def _on_leave(self, _event: tk.Event | None = None) -> None:
        if self._hover:
            self._hover = False
            self._draw()

    def pulse(self) -> None:
        """Krótkie rozjaśnienie karty po zakupie/odblokowaniu."""
        self._pulse = 1.0
        self._draw()
        if self._anim is not None and self.winfo_exists():
            self._anim.track(self._key, self._pulse_step, every_ms=FRAME_MS, owner=self, tag="row")

    def _pulse_step(self, dt: float) -> bool:
        if not self.winfo_exists():
            return False
        self._pulse = max(0.0, self._pulse - 0.06 * (dt / 0.016))
        self._draw()
        return self._pulse > 0.0

    def apply_ui_scale(self) -> None:
        self._build_fonts()
        self._photos.clear()
        self._icon_cache.clear()
        self._draw()

    # --- rysowanie ---

    def _draw(self) -> None:
        raise NotImplementedError

    def _draw_card(self, width: int) -> None:
        """Tło karty: złota (gotowa), pod kursorem albo zwykła."""
        state = "hot" if self._hot else ("hover" if self._hover else "idle")
        key = (state, width)
        if key not in self._photos:
            if state == "hot":
                self._photos[key] = ui_gfx.panel(
                    width, self._height, T.RADIUS_CARD, "#122440", "#0c1a2e", T.GOLD,
                    glow=T.GOLD, glow_alpha=55, glow_blur=10, sheen=0.05,
                )
            elif state == "hover":
                self._photos[key] = ui_gfx.card(width, self._height, T.RADIUS_CARD, hover=True)
            else:
                self._photos[key] = ui_gfx.card(width, self._height, T.RADIUS_CARD)
        self._photo = self._photos[key]
        if self._photo is not None:
            self.create_image(0, 0, image=self._photo, anchor="nw")
            return
        self.create_rectangle(
            0, 0, width - 1, self._height - 1,
            fill=T.CARD_HOVER if self._hot else T.CARD,
            outline=T.GOLD if self._hot else T.LINE_SOFT,
        )

    def _icon(self, name: str, size: int, color: str) -> tk.PhotoImage | None:
        key = (name, size, color)
        if key not in self._icon_cache:
            self._icon_cache[key] = ui_gfx.icon(name, size, color)
        return self._icon_cache[key]

    def _medallion_radius(self) -> int:
        """Promień medalika razem ze skalą UI — przy 80% karta nie puchnie."""
        return max(9, round(self.MEDALLION * _scale))

    def _medallion_center(self) -> float:
        """Środek medalika: krawędź karty + odstęp + promień.

        Wcześniej był to goły `18 * _scale`, więc przy promieniu 17 px koło
        zaczynało się 1 px od krawędzi i czytało się jak przyklejone do brzegu.
        """
        return round((self.SIDE_PAD + self.MEDALLION) * _scale)

    def _text_x(self) -> float:
        """Początek tekstu karty: medalik + odstęp, w pikselach skali UI."""
        return self._medallion_center() + self._medallion_radius() + round(14 * _scale)

    def _draw_medallion(self, cx: float, cy: float, icon_name: str, accent: str, lit: bool) -> None:
        radius = self._medallion_radius()
        self.create_oval(
            cx - radius, cy - radius, cx + radius, cy + radius,
            fill=T.mix(T.CARD, accent, 0.10 if lit else 0.05),
            outline=T.GOLD if lit else T.LINE, width=1,
        )
        icon = self._icon(
            icon_name, max(11, round(18 * _scale)), accent if lit else T.mix(T.MUTED, accent, 0.7)
        )
        if icon is not None:
            self._icon_photo = icon  # trzymamy referencję: Tk sam jej nie pilnuje
            self.create_image(cx, cy, image=icon)

    def _capsule_width(self, text: str) -> float:
        """Szerokość kapsuły: jedna miara dla rysowania i dla układu treści."""
        return max(round(96 * _scale), self._font_price.measure(text) + round(30 * _scale))

    def _chip_width(self, text: str) -> float:
        """Szerokość plakietki — ta sama w każdej karcie, także dla odznak."""
        return self._font_chip.measure(text) + round(18 * _scale)

    def _right_edge(self) -> float:
        """Prawa krawędź treści karty (kapsuła kończy się przed marginesem)."""
        return self._width - round(16 * _scale)

    def _draw_capsule(self, text: str, right: float, middle: float, lit: bool) -> float:
        """Kapsuła z ceną lub nagrodą przy prawej krawędzi; zwraca jej szerokość."""
        width = self._capsule_width(text)
        height = max(24, round(34 * _scale))
        x = right - width
        y = middle - height / 2
        if lit:
            photo = ui_gfx.panel(
                width, height, height // 2, "#ffe9b0", "#c08a24", T.GOLD_SOFT, sheen=0.2
            )
            color = "#241703"
        else:
            photo = ui_gfx.panel(
                width, height, height // 2, "#132239", "#0c1728", T.LINE, sheen=0.03
            )
            color = T.TEXT_DIM
        if photo is not None:
            self.create_image(x, y, image=photo, anchor="nw")
        else:
            self.create_rectangle(x, y, x + width, y + height, fill=T.CHIP_BG, outline=T.LINE)
        self.create_text(x + width / 2, middle, text=text, font=self._font_price, fill=color)
        return width

    def _draw_chip(
        self, text: str, x: float, y: float, lit: bool, accent: str | None = None
    ) -> float:
        """Mała plakietka (poziom, stan planety, odznaka) przy tekście; zwraca szerokość."""
        height = max(14, round(20 * _scale))
        width = self._chip_width(text)
        photo = ui_gfx.chip(width, height, active=lit, radius=max(4, round(6 * _scale)))
        if photo is not None:
            self.create_image(x, y, image=photo, anchor="w")
        # `y` to środek plakietki: glif musi siedzieć w jej wnętrzu, nie pod nim
        self.create_text(
            x + width / 2, y, text=text, font=self._font_chip,
            fill=accent or (T.GOLD_SOFT if lit else T.MUTED),
        )
        return width

    def _draw_pulse(self, width: int) -> None:
        if self._pulse > 0.01:
            self.create_rectangle(
                1, 1, width - 2, self._height - 2,
                outline=T.mix(T.GOLD, "#ffffff", 0.25), width=1,
            )


class UpgradeRow(CardRow):
    """Karta ulepszenia: medalik, nazwa, opis, cena na złotej kapsule.

    Stan gotowości zmienia tło i kapsułę na złotą — dokładnie jak w mockupie.
    """

    HEIGHT = 76

    def __init__(self, parent: tk.Misc, app, upgrade) -> None:
        self.app = app
        self.upgrade = upgrade
        self._refresh_key: tuple | None = None
        self._level = 0
        self._cost_text = ""
        self._desc_text = ""
        self._name_text = _loc(upgrade.name, upgrade.en)
        self._level_text = ""
        glyph, self._accent = self._badge()
        self._icon_name = GLYPH_ICONS.get(glyph, "star")
        super().__init__(parent, height=self.HEIGHT, anim=getattr(app, "animator", None))
        self.bind("<Button-1>", lambda _event: self.app.buy_upgrade(self.upgrade.id))

    def _badge(self) -> tuple[str, str]:
        upgrade = self.upgrade
        if upgrade.click and upgrade.cps:
            return "★", T.GOLD_SOFT
        if upgrade.click:
            return "▲", T.GOLD
        return "◆", T.INFO

    # --- dane ---

    def refresh(self, level: int, cost: int, ready: bool, count: int) -> None:
        key = (level, cost, ready, count)
        if key == self._refresh_key:
            return
        self._refresh_key = key
        self._level = level
        if level and self.upgrade.cps:
            suffix = _tr(
                f"   ·   teraz +{_fmt(self.upgrade.cps * level)} / s",
                f"   ·   now +{_fmt(self.upgrade.cps * level)} / s",
            )
        elif level and self.upgrade.click:
            suffix = _tr(
                f"   ·   teraz +{_fmt(self.upgrade.click * level)} za klik",
                f"   ·   now +{_fmt(self.upgrade.click * level)} per click",
            )
        else:
            suffix = ""
        prefix = f"×{count}  ·  " if count > 1 else ""
        self._desc_text = _loc(self.upgrade.desc, self.upgrade.en_desc) + suffix
        self._cost_text = f"{prefix}{_fmt(cost)}"
        self._level_text = _tr(f"poziom {level}", f"level {level}") if level else ""
        self._hot = bool(ready)
        self._draw()

    # --- rysowanie ---

    def _draw(self) -> None:
        if not self.winfo_exists() or self._width < 40:
            return
        width = self._width
        height = self._height
        self.delete("all")
        self._draw_card(width)
        text_x = self._draw_medallion_text()
        name_w = self._font_name.measure(self._name_text)
        if self._level_text:
            # plakietka na linii nazwy (ta jest na y=24), a nie nad nią
            self._draw_chip(self._level_text, text_x + name_w + round(10 * _scale), 24, True)
        self.create_text(
            text_x, 50, text=self._desc_text, font=self._font_desc, fill=T.MUTED, anchor="w"
        )
        self._draw_capsule(self._cost_text, self._right_edge(), height / 2, self._hot)
        self._draw_pulse(width)

    def _draw_medallion_text(self) -> float:
        """Medalik z ikoną i nazwa ulepszenia; zwraca x tekstu."""
        height = self._height
        self._draw_medallion(
            self._medallion_center(), height / 2, self._icon_name, self._accent, self._hot
        )
        text_x = self._text_x()
        self.create_text(
            text_x, 24, text=self._name_text, font=self._font_name,
            fill=T.TEXT if self._hot else T.TEXT_DIM, anchor="w",
        )
        return text_x


class WorldCard(CardRow):
    """Karta planety: miniatura, mnożnik, cena na kapsule i stan odblokowania.

    Cała karta jest klikalna — tak samo jak wiersz ulepszenia.
    """

    HEIGHT = 96
    THUMB = 64

    def __init__(self, parent: tk.Misc, app, world, art: tk.PhotoImage | None = None) -> None:
        self.app = app
        self.world = world
        self._art = art
        self._refresh_key: tuple | None = None
        self._owned = False
        self._active = False
        self._locked = True
        self._affordable = False
        self._price_text = ""
        self._desc_text = _loc(world.desc, world.en_desc)
        super().__init__(parent, height=self.HEIGHT, anim=getattr(app, "animator", None))
        self.bind("<Button-1>", lambda _event: self.app.select_world(self.world.id))

    def set_art(self, art: tk.PhotoImage | None) -> None:
        if art is self._art:
            return
        self._art = art
        self._draw()

    # --- dane ---

    def refresh(self, owned: bool, active: bool, coins: float, prestige: int) -> None:
        price = self.app.state.world_price(self.world)
        affordable = coins >= price
        key = (owned, active, prestige, affordable)
        if key == self._refresh_key:
            return
        was_owned = self._owned
        self._refresh_key = key
        self._owned, self._active = owned, active
        self._locked = not owned and prestige < self.world.rebirths
        self._affordable = affordable
        if self._locked:
            self._desc_text = _tr(
                f"Wymaga {self.world.rebirths} pkt prestiżu (masz {prestige})",
                f"Requires {self.world.rebirths} rebirth points (you have {prestige})",
            )
        else:
            self._desc_text = _loc(self.world.desc, self.world.en_desc)
        if active:
            self._price_text = _tr("Aktywny", "Active")
        elif owned:
            self._price_text = _tr("Wybierz", "Select")
        elif self._locked:
            self._price_text = _tr("Zamknięta", "Locked")
        else:
            self._price_text = _fmt(price)
        self._hot = active or (not self._locked and affordable)
        self._draw()
        if owned and not was_owned:
            self.pulse()

    # --- rysowanie ---

    def _draw(self) -> None:
        if not self.winfo_exists() or self._width < 60:
            return
        width = self._width
        height = self._height
        self.delete("all")
        self._draw_card(width)
        middle = height / 2
        thumb_w = self._art.width() if self._art is not None else round(self.THUMB * _scale)
        if self._art is not None:
            self.create_image(round(20 * _scale) + thumb_w / 2, middle, image=self._art)
        text_x = round(20 * _scale) + thumb_w + round(18 * _scale)
        self.create_text(
            text_x, 20, text=_loc(self.world.name, self.world.en), font=self._font_name,
            fill=T.TEXT if (self._hot or self._owned) else T.TEXT_DIM, anchor="w",
        )
        self._draw_chip(f"×{_fmt(self.world.multiplier)}", text_x, 40, self._active)
        self.create_text(
            text_x, 74, text=self._desc_text, font=self._font_desc,
            fill=T.GOLD_SOFT if self._locked else T.MUTED, anchor="w",
        )
        self._draw_capsule(self._price_text, self._right_edge(), middle, self._hot)
        self._draw_pulse(width)


class QuestCard(CardRow):
    """Karta questa: medalik, nazwa, postęp i nagroda w monotypie."""

    HEIGHT = 76

    def __init__(self, parent: tk.Misc, quest, icon_name: str = "scroll") -> None:
        self.quest = quest
        self._icon_name = icon_name
        self._name_text = _loc(quest.name, quest.en)
        self._desc_text = _loc(quest.desc, quest.en_desc)
        self._progress_text = ""
        self._reward_text = f"+{_fmt(quest.reward)}"
        self._done: bool | None = None
        super().__init__(parent, height=self.HEIGHT)
        self._draw()

    # --- dane ---

    def refresh(self, done: bool, current: float, target: float) -> None:
        if done:
            text = _tr("Ukończony", "Completed")
        else:
            ratio = 0.0 if target <= 0 else min(1.0, current / target)
            text = f"{_fmt(min(current, target))} / {_fmt(target)}  ·  {int(ratio * 100)}%"
        if text == self._progress_text and done == self._done:
            return
        self._progress_text = text
        self._done = done
        self._hot = bool(done)
        self._draw()

    # --- rysowanie ---

    def _draw(self) -> None:
        if not self.winfo_exists() or self._width < 60:
            return
        width = self._width
        height = self._height
        self.delete("all")
        self._draw_card(width)
        done = bool(self._done)
        self._draw_medallion(self._medallion_center(), height / 2,
                             "check" if done else self._icon_name,
                             T.GOLD if done else T.SUCCESS, done)
        text_x = self._text_x()
        self.create_text(
            text_x, 24, text=self._name_text, font=self._font_name,
            fill=T.TEXT if done else T.TEXT_DIM, anchor="w",
        )
        self.create_text(
            text_x, 46, text=self._desc_text, font=self._font_desc,
            fill=T.TEXT_DIM if done else T.MUTED, anchor="w",
        )
        self.create_text(
            text_x, 64, text=self._progress_text, font=self._font_chip,
            fill=T.GOLD_SOFT if done else T.MUTED, anchor="w",
        )
        self._draw_capsule(self._reward_text, self._right_edge(), height / 2, done)
        self._draw_pulse(width)


class AchievementCard(CardRow):
    """Karta osiągnięcia: medalik (zamek/trofeum), opis i bonus w monotypie."""

    HEIGHT = 76

    def __init__(self, parent: tk.Misc, achievement, bonus: str = "+2%") -> None:
        self.achievement = achievement
        self._name_text = _loc(achievement.name, achievement.en)
        self._desc_text = _loc(achievement.desc, achievement.en_desc)
        self._bonus_text = bonus
        self._unlocked: bool | None = None
        super().__init__(parent, height=self.HEIGHT)
        self._draw()

    # --- dane ---

    def refresh(self, unlocked: bool) -> None:
        if unlocked == self._unlocked:
            return
        self._unlocked = unlocked
        self._hot = bool(unlocked)
        self._draw()

    # --- rysowanie ---

    def _draw(self) -> None:
        if not self.winfo_exists() or self._width < 60:
            return
        width = self._width
        height = self._height
        self.delete("all")
        self._draw_card(width)
        unlocked = bool(self._unlocked)
        self._draw_medallion(
            self._medallion_center(), height / 2, "trophy" if unlocked else "lock",
            T.GOLD if unlocked else T.INFO, unlocked,
        )
        text_x = self._text_x()
        self.create_text(
            text_x, 30, text=self._name_text, font=self._font_name,
            fill=T.TEXT if unlocked else T.TEXT_DIM, anchor="w",
        )
        self.create_text(
            text_x, 52, text=self._desc_text, font=self._font_desc,
            fill=T.TEXT_DIM if unlocked else T.MUTED, anchor="w",
        )
        self._draw_capsule(self._bonus_text, self._right_edge(), height / 2, unlocked)
        self._draw_pulse(width)


class StatCard(CardRow):
    """Kafel statystyki: medalik, mała etykieta i wartość monotypem.

    Kafel jest tylko do czytania (bez kursora i hovera), ale stoi na tej samej
    powierzchni co wiersze list — dzięki temu Statystyki nie wyglądają jak
    siatka etykiet Tk.
    """

    HEIGHT = 76

    def __init__(self, parent: tk.Misc, label: str, icon_name: str) -> None:
        self._label_text = label
        self._icon_name = icon_name
        self._value_text = "-"
        super().__init__(parent, height=self.HEIGHT)
        self.configure(cursor="")
        self._draw()

    # --- dane ---

    def set_value(self, text: str) -> None:
        if text == self._value_text:
            return
        self._value_text = text
        self._draw()

    def _on_enter(self, _event: tk.Event | None = None) -> None:
        return

    def _on_leave(self, _event: tk.Event | None = None) -> None:
        return

    # --- rysowanie ---

    def _draw(self) -> None:
        if not self.winfo_exists() or self._width < 60:
            return
        width = self._width
        height = self._height
        self.delete("all")
        self._draw_card(width)
        self._draw_medallion(
            self._medallion_center(), height / 2, self._icon_name, T.INFO, False
        )
        text_x = self._text_x()
        self.create_text(
            text_x, 28, text=self._label_text, font=self._font_desc, fill=T.MUTED, anchor="w",
        )
        self.create_text(
            text_x, 52, text=self._value_text, font=self._font_price, fill=T.TEXT, anchor="w",
        )
        self._draw_pulse(width)


class BoardRow(CardRow):
    """Wiersz rankingu: pozycja, portret, nazwa, odznaki i wartość monotypem.

    Portret to małe płótno wstawione w kartę (`create_window`), więc animowane
    tło i kosmetyki rysują się jak w profilu.
    """

    HEIGHT = 64
    THUMB = 40
    RANK_TEMPLATE = "000."  # rezerwa na trzy cyfry: nazwy w jednej kolumnie

    def __init__(
        self,
        parent: tk.Misc,
        rank: int,
        name: str,
        value: str,
        mine: bool,
        badges: list[str],
        compose,
        look: dict,
        command,
    ) -> None:
        self._rank_text = f"{rank}."
        self._rank_hot = rank <= 3
        self._name_text = name
        self._value_text = value
        self._mine = mine
        self._badges = list(badges)[:3]
        self._compose = compose
        self._look = look
        self._command = command
        self._thumb: tk.Canvas | None = None
        self._thumb_arts: list[tk.PhotoImage] = []
        super().__init__(parent, height=self.HEIGHT)
        self._hot = mine
        self._build_thumb()
        self.bind("<Button-1>", lambda _event: self._command())
        self._draw()

    # --- fonty i portret ---

    def _build_fonts(self) -> None:
        super()._build_fonts()
        self._font_rank = _px_font(15, "bold", mono=True)
        self._font_row = _px_font(15, "bold")
        # stała kolumna rangi: nazwy stoją w jednej linii mimo różnej liczby cyfr
        self._rank_width = self._font_rank.measure(self.RANK_TEMPLATE)

    def _thumb_size(self) -> int:
        return max(24, round(self.THUMB * _scale))

    def _thumb_bg(self) -> str:
        """Tło płótna portretu = kolor karty pod nim (bez kwadratu w rogach)."""
        return "#122440" if self._mine else T.CARD_TOP

    def _build_thumb(self) -> None:
        size = self._thumb_size()
        self._thumb = tk.Canvas(
            self, width=size, height=size, bg=self._thumb_bg(),
            highlightthickness=0, bd=0, cursor="hand2",
        )
        self._thumb_arts = self._compose(self._thumb, size, self._look)

    def apply_ui_scale(self) -> None:
        # płótno portretu trzyma starą rozdzielczość — budujemy je od nowa
        if self._thumb is not None:
            self._thumb.destroy()
            self._thumb = None
        self._build_thumb()
        super().apply_ui_scale()

    # --- rysowanie ---

    def _draw(self) -> None:
        if not self.winfo_exists() or self._width < 80:
            return
        width = self._width
        middle = self._height / 2
        self.delete("all")
        self._draw_card(width)
        pad = round(14 * _scale)
        # ranga wyrównana do prawej w stałej kolumnie — nazwy zawsze od tego samego x
        self.create_text(
            pad + self._rank_width, middle, text=self._rank_text, font=self._font_rank,
            anchor="e", fill=T.GOLD_SOFT if self._rank_hot else T.MUTED,
        )
        x = pad + self._rank_width + round(10 * _scale)
        if self._thumb is not None:
            self.create_window(x, middle, window=self._thumb, anchor="w")
            x += self._thumb_size() + round(12 * _scale)
        self.create_text(
            x, middle, text=self._name_text, font=self._font_row, anchor="w",
            fill=T.TEXT if self._mine else T.TEXT_DIM,
        )
        # odznaki tylko do kapsuły — nadmiar nie wchodzi na wartość
        capsule_right = self._right_edge()
        limit = capsule_right - self._capsule_width(self._value_text) - round(14 * _scale)
        chip_x = x + self._font_row.measure(self._name_text) + round(10 * _scale)
        for glyph in self._badges:
            chip_w = self._chip_width(glyph)
            if chip_x + chip_w > limit:
                break
            self._draw_chip(glyph, chip_x, middle, lit=False, accent=T.GOLD_SOFT)
            chip_x += chip_w + round(6 * _scale)
        self._draw_capsule(self._value_text, capsule_right, middle, self._mine)
        self._draw_pulse(width)


class DialogPanel(tk.Canvas):
    """Okno dialogowe na tej samej prerenderowanej płycie co karty.

    Tytuł i nota są rysowane na płótnie, a treść (pola, przyciski) wchodzi do
    ``panel.body`` — ramki, której tło dostaje kolor płyty, więc nie widać
    prostokątów domyślnych widżetów. Po zbudowaniu treści wołamy ``fit()``:
    płyta ustawia wtedy swoją wysokość pod zawartość.
    """

    PAD = 26

    def __init__(
        self,
        parent: tk.Misc,
        title: str,
        note: str = "",
        icon_name: str = "user",
        width: int = 470,
        accent: str = T.GOLD,
    ) -> None:
        self._title_text = title
        self._note_text = note
        self._icon_name = icon_name
        self._accent = accent
        self._photo: tk.PhotoImage | None = None
        self._photo_key: tuple[int, int] | None = None
        self._body_y = 0.0
        super().__init__(
            parent,
            width=max(320, round(width * _scale)),
            height=round(160 * _scale),
            bg=T.SURFACE,
            highlightthickness=0,
            bd=0,
        )
        self.body = tk.Frame(self, bg=T.SURFACE)
        self.body.grid_columnconfigure(0, weight=1)
        self.bind("<Configure>", lambda _event: self._draw())
        self.fit()

    # --- miary ---

    def _pad(self) -> int:
        return round(self.PAD * _scale)

    def _draw(self) -> None:
        self.delete("all")
        width = self.winfo_width() or max(320, round(470 * _scale))
        height = self.winfo_height() or round(160 * _scale)
        key = (width, height)
        if key != self._photo_key:
            # płyta jednolita: treść (``body``) to zwykła ramka z płaskim tłem,
            # więc gradient pod nią kończył się widoczną krawędzią w środku płyty
            self._photo = ui_gfx.panel(
                width, height, T.RADIUS_PANEL, T.CARD_TOP, T.CARD_TOP, T.LINE, sheen=0.0
            )
            self._photo_key = key
        if self._photo is not None:
            self.create_image(0, 0, image=self._photo, anchor="nw")
        pad = self._pad()
        inner = width - 2 * pad
        icon_size = max(11, round(18 * _scale))
        y = pad + round(10 * _scale)
        # złota kreska z lewej podkreśla tytuł, jak akcent nagłówka sekcji
        self.create_line(pad, y, pad, y + round(22 * _scale), fill=self._accent, width=2)
        text_x = pad + round(12 * _scale)
        if self._icon_name:
            icon = ui_gfx.icon(self._icon_name, icon_size, self._accent)
            if icon is not None:
                self.create_image(text_x + icon_size / 2, y + round(11 * _scale), image=icon)
            text_x += icon_size + round(8 * _scale)
        self.create_text(
            text_x, y + round(11 * _scale), text=self._title_text,
            font=_px_font(17, "bold"), fill=T.TEXT, anchor="w",
        )
        y += round(30 * _scale)
        if self._note_text:
            item = self.create_text(
                pad, y, text=self._note_text, font=_px_font(12), fill=T.MUTED,
                anchor="nw", width=max(120, inner), justify="left",
            )
            y = self.bbox(item)[3] + round(14 * _scale)
        self._body_y = y
        self._tint(self.body, T.CARD_TOP)
        self.create_window(pad, y, window=self.body, anchor="nw", width=inner)

    def _tint(self, widget: tk.Misc, color: str) -> None:
        """Tło treści = kolor płyty (pola tekstowe zostają na własnym tle)."""
        if isinstance(widget, tk.Entry):
            return
        try:
            widget.configure(bg=color)
        except tk.TclError:  # pragma: no cover - widżet bez opcji bg
            return
        for child in widget.winfo_children():
            if isinstance(child, (tk.Frame, tk.Canvas, tk.Label)):
                self._tint(child, color)

    def fit(self) -> None:
        """Dopasowuje wysokość płyty do gotowej treści."""
        self._draw()  # najpierw znamy `_body_y`
        try:
            self.update_idletasks()
        except tk.TclError:  # pragma: no cover - okno już zamknięte
            return
        need = self.body.winfo_reqheight()
        height = int(self._body_y + need + self._pad())
        if height != int(self.cget("height")):
            self.configure(height=max(round(120 * _scale), height))
        self._draw()


class SettingsHeader(tk.Canvas):
    """Nagłówek sekcji ustawień: złoty tytuł monotypem i cienka linia do prawej."""

    HEIGHT = 30

    def __init__(self, parent: tk.Misc, text: str, bg: str = T.SURFACE) -> None:
        self._text = text
        super().__init__(parent, height=self.HEIGHT, bg=bg, highlightthickness=0, bd=0)
        self._font = _px_font(11, "bold", mono=True)
        self.bind("<Configure>", lambda _event: self._draw())
        self._draw()

    def apply_ui_scale(self) -> None:
        self._font = _px_font(11, "bold", mono=True)
        self._draw()

    def _draw(self) -> None:
        self.delete("all")
        width = self.winfo_width() or 640
        pad = round(8 * _scale)
        y = self.HEIGHT - round(11 * _scale)
        label = self._text.upper()
        self.create_text(pad, y, text=label, font=self._font, fill=T.GOLD_SOFT, anchor="w")
        x = pad + self._font.measure(label) + round(10 * _scale)
        if width - x > round(10 * _scale):
            self.create_line(x, y, width - pad, y, fill=T.LINE, width=1)


class SettingsCard(CardRow):
    """Karta ustawień: ta sama powierzchnia i typografia co listy.

    Tytuł, wartość i opis rysujemy na płótnie; kontrolkę (przełącznik, chip,
    suwak, pole) wstawiamy jako okno, a jej tło dostaje kolor gradientu pod nią,
    więc nie widać kwadratu. ``mount`` stawia kontrolkę po prawej stronie,
    ``mount_body`` — pod tekstem, na całą szerokość.
    """

    HEIGHT = 84
    PAD = 14

    def __init__(
        self,
        parent: tk.Misc,
        title: str = "",
        desc: str = "",
        icon_name: str = "",
        value: str = "",
        height: int | None = None,
    ) -> None:
        self._title_text = title
        self._desc_text = desc
        self._value_text = value
        self._status_text = ""
        self._status_color = T.MUTED
        self._icon_name = icon_name
        self._side: tk.Misc | None = None
        self._body: tk.Misc | None = None
        self._body_stretch = False
        super().__init__(parent, height=height or self.HEIGHT)
        self.configure(cursor="")

    # --- treść ---

    def set_title(self, text: str) -> None:
        if text == self._title_text:
            return
        self._title_text = text
        self._draw()

    def set_desc(self, text: str) -> None:
        if text == self._desc_text:
            return
        self._desc_text = text
        self._draw()

    def set_value(self, text: str) -> None:
        """Wartość po prawej stronie tytułu (np. głośność w procentach)."""
        if text == self._value_text:
            return
        self._value_text = text
        self._draw()

    def set_status(self, text: str, color: str = T.MUTED) -> None:
        """Dodatkowa linia pod opisem (stan konta, kodu, aktualizacji)."""
        if text == self._status_text and color == self._status_color:
            return
        self._status_text = text
        self._status_color = color
        self._draw()

    def mount(self, widget: tk.Misc) -> None:
        """Kontrolka przy prawej krawędzi, wyśrodkowana w karcie."""
        self._side = widget
        self._remeasure(widget)
        self._draw()

    def mount_body(self, widget: tk.Misc, stretch: bool = False) -> None:
        """Kontrolka pod tekstem (suwak, pole, rząd przycisków).

        `stretch` rozciąga kontrolkę na całą szerokość karty.
        """
        self._body = widget
        self._body_stretch = stretch
        self._remeasure(widget)
        self._draw()

    @staticmethod
    def _remeasure(widget: tk.Misc) -> None:
        # świeżo zbudowany rząd przycisków zna swoją szerokość dopiero po przeliczeniu
        try:
            widget.update_idletasks()
        except tk.TclError:  # pragma: no cover - okno już zamknięte
            pass

    # --- rysowanie ---

    def _on_enter(self, _event: tk.Event | None = None) -> None:
        return

    def _on_leave(self, _event: tk.Event | None = None) -> None:
        return

    def _place(
        self, widget: tk.Misc, x: float, y: float, anchor: str, width: float = 0.0
    ) -> None:
        """Wstawia kontrolkę w kolor gradientu pod nią i (opcjonalnie) rozciąga."""
        color = ui_gfx.gradient_color_at(y, self._height, T.CARD_TOP, T.CARD_BOTTOM)
        self._tint(widget, color)
        if width:
            self.create_window(x, y, window=widget, anchor=anchor, width=int(width))
        else:
            self.create_window(x, y, window=widget, anchor=anchor)

    def _tint(self, widget: tk.Misc, color: str) -> None:
        """Tło kontrolki = kolor karty, żeby nie było kwadratu (także w ramkach)."""
        if isinstance(widget, tk.Entry):
            return
        try:
            widget.configure(bg=color)
        except tk.TclError:  # pragma: no cover - widżet bez opcji bg
            return
        for child in widget.winfo_children():
            if isinstance(child, (tk.Frame, tk.Canvas)):
                self._tint(child, color)

    def _draw(self) -> None:
        if not self.winfo_exists() or self._width < 80:
            return
        width = self._width
        height = self._height
        middle = height / 2
        self.delete("all")
        self._draw_card(width)
        pad = round(self.PAD * _scale)
        text_x = pad
        if self._icon_name:
            self._draw_medallion(
                self._medallion_center(), middle, self._icon_name, T.GOLD_SOFT, False
            )
            text_x = self._text_x()
        side_w = 0.0
        if self._side is not None and self._side.winfo_exists():
            side_w = self._side.winfo_reqwidth() + round(18 * _scale)
            self._place(self._side, width - pad, middle, "e")
        limit = width - pad - side_w - text_x
        stacked = bool(self._desc_text or self._status_text or self._body is not None)
        title_y = round(30 * _scale) if stacked else middle
        self.create_text(
            text_x, title_y, text=self._title_text, font=self._font_name,
            fill=T.TEXT, anchor="w",
        )
        if self._value_text:
            self.create_text(
                width - pad - side_w, title_y, text=self._value_text,
                font=self._font_price, fill=T.GOLD_SOFT, anchor="e",
            )
        bottom = title_y
        if self._desc_text:
            item = self.create_text(
                text_x, bottom + round(22 * _scale), text=self._desc_text,
                font=self._font_desc, fill=T.MUTED, anchor="nw",
                width=max(60, limit), justify="left",
            )
            bottom = self.bbox(item)[3]
        if self._status_text:
            item = self.create_text(
                text_x, bottom + round(8 * _scale), text=self._status_text,
                font=self._font_desc, fill=self._status_color, anchor="nw",
                width=max(60, limit), justify="left",
            )
            bottom = self.bbox(item)[3]
        if self._body is not None and self._body.winfo_exists():
            body_h = self._body.winfo_reqheight()
            y = bottom + round(12 * _scale)
            if y + body_h > height - pad:
                y = max(bottom + round(6 * _scale), height - pad - body_h)
            if isinstance(self._body, tk.Entry):
                # pola tekstowe mają pełną szerokość karty, pod slotem też
                self._place(self._body, text_x, y, "nw", max(160, width - pad - text_x))
            elif self._body_stretch:
                # suwaki rozciągają się do prawej krawędzi treści
                self._place(self._body, text_x, y, "nw", max(120, limit))
            else:
                self._place(self._body, text_x, y, "nw")
        self._draw_pulse(width)


class DialogRow(CardRow):
    """Wiersz listy w oknie dialogowym: ta sama karta i typografia co listy zakładek.

    Okna nie mają własnych ramek Tk: nagłówek i nota to płyta ``DialogPanel``,
    a wiersz (kopia zapisu, migawka) jest kartą z medalikiem i pigułką akcji.
    Pigułka jest rysowana na karcie — nie jest widżetem Tk, więc pod nią nie
    widać kwadratu obcego tła. Klikalna jest cała karta.
    """

    HEIGHT = 72

    def __init__(
        self,
        parent: tk.Misc,
        title: str,
        desc: str = "",
        icon_name: str = "info",
        action: str = "",
        status: str = "",
        command: Callable[[], None] | None = None,
        accent: str = T.GOLD_SOFT,
        height: int | None = None,
    ) -> None:
        self._title_text = title
        self._desc_text = desc
        self._status_text = status
        self._icon_name = icon_name
        self._action_text = action
        self._command = command
        self._accent = accent
        self._enabled = True
        super().__init__(parent, height=height or self._natural_height())
        if command is not None:
            self.bind("<Button-1>", self._on_click)
        self._draw()

    # --- miary ---

    def _natural_height(self) -> int:
        """Wysokość z liczby linii: tytuł, opis i mała linia statusu."""
        lines = 24 + (22 if self._desc_text else 0) + (18 if self._status_text else 0)
        return lines + 26

    def _build_fonts(self) -> None:
        super()._build_fonts()
        self._font_action = _px_font(12, "bold")

    def _action_width(self) -> float:
        if not self._action_text.strip():
            return 0.0
        return self._font_action.measure(self._action_text) + round(28 * _scale)

    # --- stan ---

    def set_action(self, text: str) -> None:
        if text == self._action_text:
            return
        self._action_text = text
        self._draw()

    def set_status(self, text: str) -> None:
        if text == self._status_text:
            return
        self._status_text = text
        self._draw()

    def set_enabled(self, enabled: bool) -> None:
        enabled = bool(enabled)
        if enabled == self._enabled:
            return
        self._enabled = enabled
        self.configure(cursor="hand2" if enabled else "arrow")
        self._draw()

    # --- rysowanie ---

    def _draw(self) -> None:
        if not self.winfo_exists() or self._width < 80:
            return
        width = self._width
        height = self._height
        middle = height / 2
        self.delete("all")
        self._draw_card(width)
        if self._icon_name:
            self._draw_medallion(
                self._medallion_center(), middle, self._icon_name, self._accent, False
            )
            text_x = self._text_x()
        else:
            # wiersz bez medalika (np. skróty klawiszowe) — tekst od marginesu karty
            text_x = round(18 * _scale)
        self.create_text(
            text_x, 24, text=self._title_text, font=self._font_name, fill=T.TEXT, anchor="w"
        )
        action_w = self._action_width()
        limit = self._right_edge() - action_w - round(16 * _scale) - text_x
        bottom = 24
        if self._desc_text:
            bottom = 46
            self.create_text(
                text_x, bottom, text=self._desc_text, font=self._font_desc, fill=T.MUTED,
                anchor="nw", width=max(60, limit), justify="left",
            )
        if self._status_text:
            # mała linia statusu (poziomy, podgląd efektu) — mieści się nad dolną krawędzią
            self.create_text(
                text_x, bottom + 20, text=self._status_text, font=self._font_chip,
                fill=T.GOLD_SOFT, anchor="nw", width=max(60, limit), justify="left",
            )
        if action_w:
            self._draw_action(action_w)
        self._draw_pulse(width)

    def _draw_action(self, width: float) -> None:
        """Pigułka akcji przy prawej krawędzi — ta sama powierzchnia co przyciski okien."""
        height = max(24, round(34 * _scale))
        x = self._right_edge() - width
        y = (self._height - height) / 2
        hover = self._hover and self._enabled
        variant = "ghost_hover" if hover else ("ghost" if self._enabled else "disabled")
        photo = ui_gfx.button_background(int(width), int(height), variant, height // 2)
        if photo is not None:
            self._icon_photo = photo  # trzymamy referencję: Tk sam jej nie pilnuje
            self.create_image(x, y, image=photo, anchor="nw")
        else:
            self.create_rectangle(x, y, x + width, y + height, fill=T.CARD, outline=T.LINE)
        self.create_text(
            x + width / 2, self._height / 2, text=self._action_text, font=self._font_action,
            fill=(T.GOLD_SOFT if hover else T.TEXT_DIM) if self._enabled else "#6b7a99",
        )

    def _on_click(self, _event: tk.Event | None = None) -> None:
        if self._enabled and self._command is not None:
            self._command()


class DialogHeader(tk.Canvas):
    """Nagłówek okna: złota kreska, ikona, tytuł, nota i opcjonalny chip z prawej.

    Ta sama typografia i akcent co ``DialogPanel`` — okno, które ma własną
    siatkę (sklep kosmetyków), nie musi już stawać nagłówka z etykiet Tk.
    Nota zawija się do szerokości okna, a płótno dopasowuje do niej wysokość.
    """

    def __init__(
        self,
        parent: tk.Misc,
        title: str,
        note: str = "",
        icon_name: str = "",
        accent: str = T.GOLD,
        chip: str = "",
    ) -> None:
        self._title_text = title
        self._note_text = note
        self._icon_name = icon_name
        self._accent = accent
        self._chip_text = chip
        self._height = round(44 * _scale)
        self._icon_photo = None
        super().__init__(
            parent, height=self._height, bg=T.SURFACE, highlightthickness=0, bd=0
        )
        self.bind("<Configure>", lambda _event: self._draw())
        self._draw()

    # --- treść ---

    def set_chip(self, text: str) -> None:
        if text == self._chip_text:
            return
        self._chip_text = text
        self._draw()

    def set_note(self, text: str) -> None:
        if text == self._note_text:
            return
        self._note_text = text
        self._draw()

    def _chip_size(self) -> tuple[float, float]:
        if not self._chip_text:
            return 0.0, 0.0
        height = max(24, round(28 * _scale))
        return _px_font(12, "bold", mono=True).measure(self._chip_text) + round(30 * _scale), height

    # --- rysowanie ---

    def _draw(self) -> None:
        if not self.winfo_exists():
            return
        self.delete("all")
        width = self.winfo_width() or round(600 * _scale)
        pad = round(6 * _scale)
        icon_size = max(11, round(18 * _scale))
        y = round(8 * _scale)
        mid = y + round(11 * _scale)
        chip_w, chip_h = self._chip_size()
        self.create_line(pad, y, pad, y + round(22 * _scale), fill=self._accent, width=2)
        text_x = pad + round(12 * _scale)
        if self._icon_name:
            icon = ui_gfx.icon(self._icon_name, icon_size, self._accent)
            if icon is not None:
                self._icon_photo = icon  # trzymamy referencję: Tk sam jej nie pilnuje
                self.create_image(text_x + icon_size / 2, mid, image=icon)
            text_x += icon_size + round(8 * _scale)
        self.create_text(
            text_x, mid, text=self._title_text, font=_px_font(17, "bold"),
            fill=T.TEXT, anchor="w",
        )
        if chip_w:
            photo = ui_gfx.panel(
                int(chip_w), int(chip_h), int(chip_h) // 2, "#14233a", "#0d1828",
                T.mix(T.LINE, T.GOLD, 0.5), sheen=0.05,
            )
            if photo is not None:
                self._chip_photo = photo
                self.create_image(width - chip_w, mid - chip_h / 2, image=photo, anchor="nw")
            self.create_text(
                width - chip_w / 2, mid, text=self._chip_text,
                font=_px_font(12, "bold", mono=True), fill=T.GOLD_SOFT,
            )
        bottom = mid + round(14 * _scale)
        if self._note_text:
            limit = width - (chip_w + round(14 * _scale) if chip_w else 0)
            item = self.create_text(
                pad, bottom, text=self._note_text, font=_px_font(12), fill=T.MUTED,
                anchor="nw", width=max(round(160 * _scale), limit), justify="left",
            )
            bottom = self.bbox(item)[3] + round(6 * _scale)
        height = int(bottom + round(4 * _scale))
        if height != self._height:
            self._height = height
            self.configure(height=height)


class CosmeticCard(_SurfaceCanvas):
    """Karta przedmiotu w sklepie: ta sama płyta i typografia co reszta okien.

    Podgląd kosmetyku (animowana kompozycja) wchodzi do wgłębienia o płaskim
    tle, więc jego płótno nie odcina się kwadratem od gradientu karty. Nazwa,
    cena i stan są rysowane na karcie, a pigułka akcji pod nimi — karta nie ma
    ani jednej domyślnej ramki Tk.
    """

    HEIGHT = 218
    PREVIEW = 96
    WELL = "#0c1a2e"  # płaskie dno wgłębienia pod podglądem

    def __init__(
        self,
        parent: tk.Misc,
        name: str,
        command: Callable[[], None] | None = None,
    ) -> None:
        self._name_text = name
        self._command = command
        self._status_text = ""
        self._status_color = T.MUTED
        self._action_text = ""
        self._action_color = T.GOLD
        self._action_enabled = True
        self._hover = False
        self._preview: tk.Misc | None = None
        self._photo = None
        self._well_photo = None
        self._pill_photo = None
        self._build_fonts()
        super().__init__(parent, height=self.HEIGHT, bg=T.SURFACE, cursor="hand2")
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)

    # --- fonty i treść ---

    def _build_fonts(self) -> None:
        self._font_name = _px_font(12, "bold")
        self._font_status = _px_font(11, "bold", mono=True)
        self._font_action = _px_font(11, "bold")

    def apply_ui_scale(self) -> None:
        self._build_fonts()
        self._photos.clear()
        self._draw()

    def mount_preview(self, widget: tk.Misc) -> None:
        self._preview = widget
        self._draw()

    def set_status(self, text: str, color: str = T.MUTED) -> None:
        if text == self._status_text and color == self._status_color:
            return
        self._status_text = text
        self._status_color = color
        self._draw()

    def set_action(self, text: str, color: str = T.GOLD, enabled: bool = True) -> None:
        key = (text, color, bool(enabled))
        if key == (self._action_text, self._action_color, self._action_enabled):
            return
        self._action_text, self._action_color = text, color
        self._action_enabled = bool(enabled)
        self._draw()

    def _on_click(self, _event: tk.Event | None = None) -> None:
        if self._action_enabled and self._command is not None:
            self._command()

    def _on_enter(self, _event: tk.Event | None = None) -> None:
        if not self._hover:
            self._hover = True
            self._draw()

    def _on_leave(self, _event: tk.Event | None = None) -> None:
        if self._hover:
            self._hover = False
            self._draw()

    # --- rysowanie ---

    def _fit_name(self, limit: float) -> str:
        """Nazwa w jednej linii: dłuższa kończy się wielokropkiem, nie wyjeżdża z karty."""
        return _ellipsize(self._font_name, self._name_text, limit)

    def _draw_card(self, width: int) -> None:
        key = (self._hover, width)
        if key not in self._photos:
            self._photos[key] = ui_gfx.card(width, self.HEIGHT, T.RADIUS_CARD, hover=self._hover)
        self._photo = self._photos[key]
        if self._photo is not None:
            self.create_image(0, 0, image=self._photo, anchor="nw")
        else:
            self.create_rectangle(
                0, 0, width - 1, self.HEIGHT - 1,
                fill=T.CARD_HOVER if self._hover else T.CARD, outline=T.LINE_SOFT,
            )

    def _draw(self) -> None:
        if not self.winfo_exists() or self._width < 60:
            return
        width, height = self._width, self.HEIGHT
        self.delete("all")
        self._draw_card(width)
        well = max(64, round(self.PREVIEW * _scale)) + round(16 * _scale)
        x = (width - well) / 2
        y = round(12 * _scale)
        self._well_photo = ui_gfx.panel(
            well, well, round(12 * _scale), self.WELL, self.WELL, T.LINE_SOFT, sheen=0.0
        )
        if self._well_photo is not None:
            self.create_image(x, y, image=self._well_photo, anchor="nw")
        else:
            self.create_rectangle(x, y, x + well, y + well, fill=self.WELL, outline=T.LINE_SOFT)
        if self._preview is not None and self._preview.winfo_exists():
            self.create_window(width / 2, y + well / 2, window=self._preview)
        text_y = y + well + round(18 * _scale)
        self.create_text(
            width / 2, text_y, text=self._fit_name(width - round(24 * _scale)),
            font=self._font_name, fill=T.TEXT,
        )
        self.create_text(
            width / 2, text_y + round(20 * _scale), text=self._status_text,
            font=self._font_status, fill=self._status_color,
        )
        self._draw_action(width, height)

    def _draw_action(self, width: int, height: int) -> None:
        """Pigułka akcji na dole karty — rysowana, więc bez kwadratu widżetu."""
        pill_h = max(26, round(30 * _scale))
        pill_w = max(40, width - 2 * round(10 * _scale))
        px = (width - pill_w) / 2
        py = height - round(10 * _scale) - pill_h
        hover = self._hover and self._action_enabled
        variant = "ghost_hover" if hover else ("ghost" if self._action_enabled else "disabled")
        self._pill_photo = ui_gfx.button_background(int(pill_w), int(pill_h), variant, pill_h // 2)
        if self._pill_photo is not None:
            self.create_image(px, py, image=self._pill_photo, anchor="nw")
        else:
            self.create_rectangle(px, py, px + pill_w, py + pill_h, fill=T.CARD, outline=T.LINE)
        color = self._action_color if self._action_enabled else "#6b7a99"
        if hover:
            color = T.GOLD_SOFT
        self.create_text(
            width / 2, py + pill_h / 2, text=self._action_text,
            font=self._font_action, fill=color,
        )


# ------------------------------------------------------- podpowiedzi ---


class HintCard(tk.Canvas):
    """Jedna podpowiedź na arenie: tekst po lewej, pigułka akcji po prawej.

    Zastępuje parę „ramka + etykieta + domyślny przycisk Tk”, która nie miała
    zaokrągleń ani gradientu. Wysokość rośnie do dwóch linii, więc dłuższe
    zdania („następny świat: …”) mieszczą się w całości.
    """

    MIN_HEIGHT = 44
    PAD = 12

    def __init__(
        self,
        parent: tk.Misc,
        action_text: str,
        command: Callable[[], None],
        accent: str = T.GOLD_SOFT,
        bg: str = T.SURFACE,
    ) -> None:
        self._text = ""
        self._action_text = action_text
        self._command = command
        self._accent = accent
        self._width = 0
        self._height = round(self.MIN_HEIGHT * _scale)
        self._hover = False
        self._photos: dict[tuple[bool, int, int], tk.PhotoImage | None] = {}
        self._pill_photos: dict[bool, tk.PhotoImage | None] = {}
        self._build_fonts()
        super().__init__(
            parent,
            height=self._height,
            bg=bg,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self.bind("<Configure>", self._on_configure)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)

    # --- treść ---

    def _build_fonts(self) -> None:
        self._font_text = _px_font(11)
        self._font_action = _px_font(10, "bold")
        # pigułka ma stały napis, więc jej rozmiar liczymy raz — nie przy każdym rysowaniu
        self._pill_h = max(24, round(26 * _scale))
        self._pill_w = max(
            38, self._font_action.measure(self._action_text) + round(22 * _scale)
        )

    def apply_ui_scale(self) -> None:
        self._build_fonts()
        self._photos.clear()
        self._pill_photos.clear()
        self._draw()

    def set_text(self, text: str) -> None:
        if text == self._text:
            return
        self._text = text
        self._draw()

    # --- zdarzenia ---

    def _on_click(self, _event: tk.Event | None = None) -> None:
        self._command()

    def _on_enter(self, _event: tk.Event | None = None) -> None:
        if not self._hover:
            self._hover = True
            self._draw()

    def _on_leave(self, _event: tk.Event | None = None) -> None:
        if self._hover:
            self._hover = False
            self._draw()

    def _on_configure(self, event: tk.Event) -> None:
        if abs(event.width - self._width) > 2:
            self._width = int(event.width)
            self._draw()

    # --- rysowanie ---

    def _draw(self) -> None:
        if not self.winfo_exists() or self._width < 80:
            return
        width = self._width
        pad = round(self.PAD * _scale)
        pill_w, pill_h = self._pill_w, self._pill_h
        wrap = max(60, width - 2 * pad - pill_w - round(10 * _scale))
        self.delete("all")
        label = self.create_text(
            pad, pad, text=self._text, anchor="nw", width=wrap,
            font=self._font_text, fill=T.TEXT_DIM, justify="left",
        )
        box = self.bbox(label)
        if box is None:
            return
        text_h = max(1, box[3] - box[1])
        height = max(round(self.MIN_HEIGHT * _scale), text_h + 2 * pad)
        if abs(height - self._height) > 1:
            # najpierw dopasowujemy wysokość, potem rysujemy od nowa
            self._height = height
            self.configure(height=height)
            self._draw()
            return

        card_key = (self._hover, width, height)
        if card_key not in self._photos:
            self._photos[card_key] = ui_gfx.card(width, height, T.RADIUS_CARD, hover=self._hover)
        photo = self._photos[card_key]
        if photo is not None:
            card_item = self.create_image(0, 0, image=photo, anchor="nw")
        else:
            card_item = self.create_rectangle(
                0, 0, width - 1, height - 1, fill=T.CARD, outline=T.LINE_SOFT
            )
        self.tag_lower(card_item)
        self.coords(label, pad, (height - text_h) / 2 - box[1])

        pill_x = width - pad - pill_w
        pill_y = (height - pill_h) / 2
        if self._hover not in self._pill_photos:
            self._pill_photos[self._hover] = ui_gfx.button_background(
                pill_w, pill_h, "ghost_hover" if self._hover else "ghost", pill_h // 2
            )
        pill = self._pill_photos[self._hover]
        if pill is not None:
            self.create_image(pill_x, pill_y, image=pill, anchor="nw")
        else:
            self.create_rectangle(
                pill_x, pill_y, pill_x + pill_w, pill_y + pill_h,
                fill=T.CARD, outline=T.LINE,
            )
        self.create_text(
            pill_x + pill_w / 2, pill_y + pill_h / 2, text=self._action_text,
            font=self._font_action, fill=T.GOLD_SOFT if self._hover else self._accent,
        )


# ------------------------------------------------------- przyciski ---


class PillButton(tk.Canvas):
    """Zaokrąglony przycisk z prerenderowanym tłem zamiast widżetu Tk.

    Warianty: `primary` (złoty, ciemny tekst), `ghost` (szklany) i `chip`
    (mały, do pasków narzędzi — `set_active` robi go złotym). Tekst rysujemy
    na płótnie, bo etykieta Tk zamalowałaby gradient i zaokrąglenia.
    """

    def __init__(
        self,
        parent: tk.Misc,
        text: str,
        command: Callable[[], None],
        variant: str = "ghost",
        height: int = 40,
        icon_name: str | None = None,
        font_size: int = 12,
        pad_x: int = 16,
        bg: str = T.SURFACE,
        radius: int | None = None,
        text_color: str | None = None,
    ) -> None:
        self._variant = variant
        self._text = text
        self._command = command
        self._icon_name = icon_name
        self._design_height = max(16, int(height))
        self._design_radius = (
            int(radius)
            if radius is not None
            else (T.RADIUS_CHIP if variant == "chip" else self._design_height // 2)
        )
        self._design_pad_x = max(6, int(pad_x))
        self._font_size = max(7, int(font_size))
        self._metrics()
        self._accent = text_color
        self._enabled = True
        self._hover = False
        self._active = False
        self._icon_cache: dict[str, tk.PhotoImage | None] = {}
        self._photo = None
        width = self.reqwidth()
        super().__init__(
            parent,
            width=width,
            height=self._height,
            bg=bg,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
            takefocus=1,
        )
        self.bind("<Button-1>", lambda _event: self._invoke())
        self.bind("<Enter>", lambda _event: self._set_hover(True))
        self.bind("<Leave>", lambda _event: self._set_hover(False))
        self.bind("<Configure>", lambda _event: self._draw())
        self.bind("<Return>", lambda _event: self._invoke())
        self.bind("<space>", lambda _event: self._invoke())
        self._draw()

    # --- miary ---

    def _metrics(self) -> None:
        """Wysokość, promień, margines i font rosną razem ze skalą UI."""
        self._height = max(16, round(self._design_height * _scale))
        self._radius = max(4, round(self._design_radius * _scale))
        self._pad_x = max(6, round(self._design_pad_x * _scale))
        self._font = _px_font(self._font_size, "bold")

    def _icon_px(self) -> int:
        """Slot ikony i sam znak rosną ze skalą UI (chip 80% nie dusi ikony)."""
        return max(10, round(16 * _scale))

    def _icon_gap(self) -> int:
        return round(7 * _scale)

    def reqwidth(self) -> int:
        width = self._font.measure(self._text)
        if self._icon_name:
            width += self._icon_px() + self._icon_gap()
        return width + self._pad_x * 2

    def apply_ui_scale(self) -> None:
        """Nowa skala UI: font, wysokość i szerokość liczona od nowa."""
        self._metrics()
        self._icon_cache.clear()
        self.configure(height=self._height, width=max(4, self.reqwidth()))
        self._draw()

    # --- stan ---

    def set_text(self, text: str) -> None:
        if text == self._text:
            return
        self._text = text
        self._draw()

    def set_enabled(self, enabled: bool) -> None:
        enabled = bool(enabled)
        if enabled == self._enabled:
            return
        self._enabled = enabled
        self._hover = False
        self.configure(cursor="hand2" if enabled else "arrow")
        self._draw()

    def set_active(self, active: bool) -> None:
        """Dla chipów: wybrany tryb jest złoty, reszta szklista."""
        active = bool(active)
        if active == self._active:
            return
        self._active = active
        self._draw()

    def set_accent(self, color: str | None) -> None:
        """Kolor tekstu (złoty dla aktywnej zakładki, przygaszony dla reszty)."""
        if color == self._accent:
            return
        self._accent = color
        self._draw()

    def configure(self, **kwargs: object) -> None:
        """Gra ustawia `state`, `text` i `fg` tak jak na zwykłym przycisku Tk."""
        state = kwargs.pop("state", None)
        if state is not None:
            self.set_enabled(str(state) != "disabled")
        text = kwargs.pop("text", None)
        if text is not None:
            self.set_text(str(text))
        fg = kwargs.pop("fg", kwargs.pop("foreground", None))
        if fg is not None:
            self.set_accent(str(fg))
        if kwargs:
            super().configure(**kwargs)

    config = configure

    def _invoke(self) -> None:
        if self._enabled:
            self._command()

    def _set_hover(self, hover: bool) -> None:
        if not self._enabled or hover == self._hover:
            return
        self._hover = hover
        self._draw()

    # --- rysowanie ---

    def _background(self, width: int, height: int) -> tk.PhotoImage | None:
        if self._variant == "chip":
            if self._active:
                variant = "chip_active"
            elif self._hover and self._enabled:
                variant = "chip_hover"
            else:
                variant = "chip"
        elif not self._enabled:
            variant = "disabled"
        elif self._variant == "primary":
            variant = "primary_hover" if self._hover else "primary"
        else:
            variant = "ghost_hover" if self._hover else "ghost"
        return ui_gfx.button_background(width, height, variant, self._radius)

    def _text_color(self) -> str:
        if self._variant == "chip" and self._active:
            return "#241703"
        if not self._enabled:
            return "#6b7a99"
        if self._variant == "primary":
            return "#241703"
        if self._hover:
            return T.GOLD_SOFT
        return self._accent or T.TEXT_DIM

    def _icon(self, color: str) -> tk.PhotoImage | None:
        if not self._icon_name:
            return None
        if self._icon_name == "coin":
            # prawdziwa moneta zamiast obrysu — tak samo jak przy cenach w wierszach
            if "coin" not in self._icon_cache:
                self._icon_cache["coin"] = ui_gfx.coin(max(10, round(16 * _scale)))
            return self._icon_cache["coin"]
        if color not in self._icon_cache:
            self._icon_cache[color] = ui_gfx.icon(
                self._icon_name, max(10, round(15 * _scale)), color
            )
        return self._icon_cache[color]

    def _draw(self) -> None:
        if not self.winfo_exists():
            return
        width = max(self.winfo_width(), 4)
        height = self._height
        self.delete("all")
        photo = self._background(width, height)
        self._photo = photo
        if photo is not None:
            self.create_image(0, 0, anchor="nw", image=photo)
        elif self._variant == "primary":
            self.create_rectangle(0, 0, width - 1, height - 1, fill=T.GOLD, outline="")
        else:
            self.create_rectangle(0, 0, width - 1, height - 1, fill=T.CARD, outline=T.LINE)

        color = self._text_color()
        middle = height / 2 + 1
        icon = self._icon(color)
        if icon is not None:
            text_w = self._font.measure(self._text)
            slot = self._icon_px()
            gap = self._icon_gap()
            left = (width - (slot + gap + text_w)) / 2
            self.create_image(left, height / 2, anchor="w", image=icon)
            self.create_text(
                left + slot + gap, middle, text=self._text, fill=color, font=self._font, anchor="w"
            )
            return
        self.create_text(width / 2, middle, text=self._text, fill=color, font=self._font)


class ProfileHeader(_SurfaceCanvas):
    """Nagłówek profilu: karta z portretem, nazwą, „gra od…” i odznakami.

    Ta sama płyta i typografia co ``DialogHeader``, tylko w miejscu ikony stoi
    portret gracza w płaskim wgłębieniu — animowane tło portretu nie odcina
    się kwadratem od gradientu karty. Pigułka akcji (Kosmetyki) leży na karcie.
    """

    PAD = 14
    AVATAR = 96
    WELL = "#0c1a2e"  # płaskie dno wgłębienia pod portretem

    def __init__(
        self,
        parent: tk.Misc,
        action_text: str,
        command: Callable[[], None],
        bg: str = T.SURFACE,
    ) -> None:
        self._name = ""
        self._note = ""
        self._badges: list[tuple[str, str, str, str]] = []
        self._empty_badges = ""
        self._height = round(124 * _scale)
        self._badge_photos: dict[tuple[str, str, str, int], tk.PhotoImage | None] = {}
        self._well_photo = None
        self._build_fonts()
        super().__init__(parent, height=self._height, bg=bg)
        self.avatar = tk.Canvas(
            self, width=self._avatar, height=self._avatar, bg=self.WELL,
            highlightthickness=0, bd=0,
        )
        self._action = PillButton(
            self, action_text, command, variant="chip", height=30,
            font_size=11, icon_name="star", bg=T.CARD_TOP,
        )
    # --- treść ---

    def _build_fonts(self) -> None:
        self._font_name = _px_font(17, "bold")
        self._font_note = _px_font(12)
        self._font_badge = _px_font(10, "bold")
        # portret rośnie razem z kartą — stałe 96 px było za duże przy 80%
        self._avatar = max(48, round(self.AVATAR * _scale))

    def apply_ui_scale(self) -> None:
        self._build_fonts()
        self._photos.clear()
        self._badge_photos.clear()
        self._action.apply_ui_scale()
        self.avatar.configure(width=self._avatar, height=self._avatar)
        self._height = round(124 * _scale)
        self.configure(height=self._height)
        self._draw()

    def set_name(self, text: str) -> None:
        if text != self._name:
            self._name = text
            self._draw()

    def set_note(self, text: str) -> None:
        if text != self._note:
            self._note = text
            self._draw()

    def set_badges(
        self, items: list[tuple[str, str, str, str]], empty: str = ""
    ) -> None:
        """Odznaki jako (etykieta, tło, kolor tekstu, obramowanie)."""
        if items == self._badges and empty == self._empty_badges:
            return
        self._badges = list(items)
        self._empty_badges = empty
        self._draw()

    # --- rysowanie ---

    def _draw(self) -> None:
        if not self.winfo_exists() or self._width < 120:
            return
        width, height = self._width, self._height
        pad = round(self.PAD * _scale)
        self.delete("all")
        if width not in self._photos:
            self._photos[width] = ui_gfx.card(width, height, T.RADIUS_CARD)
        photo = self._photos[width]
        if photo is not None:
            self.create_image(0, 0, image=photo, anchor="nw")
        else:
            self.create_rectangle(
                0, 0, width - 1, height - 1, fill=T.CARD_TOP, outline=T.LINE_SOFT
            )

        avatar_y = (height - self._avatar) / 2
        well = self._avatar + round(8 * _scale)
        well_x = pad - round(4 * _scale)
        well_y = avatar_y - round(4 * _scale)
        self._well_photo = ui_gfx.panel(
            int(well), int(well), round(12 * _scale), self.WELL, self.WELL,
            T.LINE_SOFT, sheen=0.0,
        )
        if self._well_photo is not None:
            self.create_image(well_x, well_y, image=self._well_photo, anchor="nw")
        else:
            self.create_rectangle(
                well_x, well_y, well_x + well, well_y + well,
                fill=self.WELL, outline=T.LINE_SOFT,
            )
        self.create_window(pad, avatar_y, window=self.avatar, anchor="nw")

        # PillButton zna swoją szerokość już z konstruktora, więc nie ma czego zgadywać
        pill_w = self._action.winfo_reqwidth()
        pill_x = width - pad - pill_w
        self.create_window(
            pill_x, round(14 * _scale), window=self._action, anchor="nw"
        )

        text_x = pad + well + round(10 * _scale)
        name_y = avatar_y + round(18 * _scale)
        limit = max(round(60 * _scale), pill_x - text_x - round(12 * _scale))
        self.create_text(
            text_x, name_y, text=_ellipsize(self._font_name, self._name, limit),
            anchor="w", font=self._font_name, fill=T.TEXT,
        )
        self.create_text(
            text_x, name_y + round(24 * _scale), text=self._note, anchor="w",
            font=self._font_note, fill=T.MUTED,
        )
        self._draw_badges(
            text_x, name_y + round(50 * _scale), width - pad - text_x
        )

    def _draw_badges(self, x: float, y: float, limit: float) -> None:
        if not self._badges:
            if self._empty_badges:
                self.create_text(
                    x, y, text=self._empty_badges, anchor="w",
                    font=self._font_badge, fill="#5c6784",
                )
            return
        chip_h = max(20, round(22 * _scale))
        gap = round(6 * _scale)
        cursor = x
        for index, (label, fill, color, edge) in enumerate(self._badges):
            chip_w = self._font_badge.measure(label) + round(20 * _scale)
            if index and cursor + chip_w > x + limit:
                self.create_text(
                    cursor + round(2 * _scale), y, text=f"+{len(self._badges) - index}",
                    anchor="w", font=self._font_badge, fill=T.MUTED,
                )
                break
            key = (label, fill, edge, int(chip_h))
            if key not in self._badge_photos:
                self._badge_photos[key] = ui_gfx.panel(
                    int(chip_w), int(chip_h), int(chip_h) // 2, fill, fill, edge,
                    sheen=0.0,
                )
            chip = self._badge_photos[key]
            if chip is not None:
                self.create_image(cursor, y - chip_h / 2, image=chip, anchor="nw")
            else:
                self.create_rectangle(
                    cursor, y - chip_h / 2, cursor + chip_w, y + chip_h / 2,
                    fill=fill, outline=edge,
                )
            self.create_text(
                cursor + chip_w / 2, y, text=label, font=self._font_badge,
                fill=color,
            )
            cursor += chip_w + gap


class ToastChip(tk.Canvas):
    """Powiadomienie na arenie: prerenderowany chip zamiast etykiety Tk.

    Wysokość stoi, więc dłuższy komunikat nie przesuwa układu — chip rośnie
    symetrycznie od środka, a tekst, który nie mieści się w szerokości areny,
    kończy się wielokropkiem. Fade działa jak wcześniej: `set_fade()` tylko
    miesza kolor napisu, bez przerysowywania chipa.
    """

    HEIGHT = 22
    PAD = 12
    MAX_RATIO = 0.86
    BASE = "#101c30"  # dno chipa — od niego startuje fade tekstu

    def __init__(
        self, parent: tk.Misc, bg: str = T.SURFACE, color: str = T.GOLD_SOFT
    ) -> None:
        self._text = ""
        self._color = color
        self._fade = 1.0
        self._photo = None
        self._text_item: int | None = None
        self._width = 0
        self._metrics()
        super().__init__(
            parent, height=self._height, bg=bg, highlightthickness=0, bd=0
        )

    # --- treść ---

    def _metrics(self) -> None:
        """Wysokość i font zależą tylko od skali UI."""
        self._font = _px_font(10, "bold")
        self._height = round(self.HEIGHT * _scale)

    def apply_ui_scale(self) -> None:
        self._metrics()
        self._width = 0
        self._photo = None
        self.configure(height=self._height)
        self._draw()

    def set_text(self, text: str) -> None:
        if text == self._text:
            return
        self._text = text
        self._draw()

    def set_fade(self, ratio: float) -> None:
        self._fade = max(0.0, min(1.0, ratio))
        if self._text_item is None:
            self._draw()
            return
        self.itemconfigure(
            self._text_item, fill=T.mix(self.BASE, self._color, self._fade)
        )

    # --- rysowanie ---

    def _draw(self) -> None:
        if not self.winfo_exists():
            return
        self.delete("all")
        self._text_item = None
        if not self._text:
            return
        pad = round(self.PAD * _scale)
        height = self._height
        parent_w = self.master.winfo_width() if self.master is not None else 0
        if parent_w <= 1:  # przed pierwszym układem arena nie ma jeszcze szerokości
            parent_w = 340
        limit = max(round(80 * _scale), int(parent_w * self.MAX_RATIO) - 2 * pad)
        text = _ellipsize(self._font, self._text, limit)
        width = self._font.measure(text) + 2 * pad
        if width != self._width:
            self._width = width
            self.configure(width=width)
        self._photo = ui_gfx.chip(width, height, radius=height // 2)
        if self._photo is not None:
            self.create_image(0, 0, image=self._photo, anchor="nw")
        else:
            self.create_rectangle(
                0, 0, width, height, fill=self.BASE, outline=T.LINE
            )
        self._text_item = self.create_text(
            width / 2, height / 2, text=text, font=self._font,
            fill=T.mix(self.BASE, self._color, self._fade),
        )


# ------------------------------------------------------------ HUD areny ---


class CelebrationCard(tk.Canvas):
    """Duże powiadomienie areny: rebirth i nowe osiągnięcia.

    Toast jest zdaniem w pigułce, a rebirth i odznaka zasługują na mocniejszy
    moment. Karta wjeżdża z dołu, trzyma się chwilę i gaśnie, po czym chowa
    się z układu. Animacja tylko przesuwa gotowe elementy i miesza kolor
    napisu — nie przerysowuje grafiki, więc nie kosztuje klatek.
    """

    HEIGHT = 58
    RISE = 0.24
    OUT = 0.30

    def __init__(self, parent: tk.Misc, anim=None, bg: str = T.SURFACE) -> None:
        self._anim = anim
        self._title = ""
        self._detail = ""
        self._color = T.GOLD_SOFT
        self._hold = 1.6
        self._t = 0.0
        self._fade = 0.0
        self._offset = 0.0
        self._plate: tk.PhotoImage | None = None
        self._plate_size = (0, 0)
        self._icon: tk.PhotoImage | None = None
        self._box = 0
        self._configured = 0
        self._build_fonts()
        super().__init__(parent, height=self._height, bg=bg, highlightthickness=0, bd=0)

    # --- miary ---

    def _build_fonts(self) -> None:
        self._font_title = _pt_font(13, "bold")
        self._font_detail = _pt_font(10)
        self._pad = round(15 * _scale)
        self._gap = round(11 * _scale)
        self._icon_px = round(24 * _scale)
        self._height = round((self.HEIGHT + 24) * _scale)

    def apply_ui_scale(self) -> None:
        self._build_fonts()
        self.configure(height=self._height)
        self._plate_size = (0, 0)
        self._measure()
        self._draw()

    # --- treść ---

    def show(
        self,
        icon: str,
        title: str,
        detail: str = "",
        color: str = T.GOLD_SOFT,
    ) -> None:
        """Pokazuje kartę: wejście z dołu, chwila z treścią, łagodne zniknięcie."""
        self._title = title
        self._detail = detail
        self._color = color
        self._icon = ui_gfx.icon(icon, self._icon_px, T.GOLD)
        self._t = 0.0
        self._fade = 0.0
        self._offset = 10 * _scale
        self.grid()
        self._measure()
        self._draw()
        if self._anim is None or not self.winfo_exists():
            return
        self._anim.track(
            "celebrate", self._step, every_ms=FRAME_MS, owner=self, tag="hud"
        )

    def _measure(self) -> None:
        title_w = self._font_title.measure(self._title)
        detail_w = self._font_detail.measure(self._detail) if self._detail else 0
        width = max(
            round(260 * _scale),
            self._pad * 2 + self._icon_px + self._gap + max(title_w, detail_w),
        )
        parent_w = self.master.winfo_width() if self.master is not None else 0
        # wstęga przez całą arenę: wąska pigułka czytała się jak drugi toast
        if parent_w > 120:
            width = max(width, parent_w - round(28 * _scale))
        self._box = width
        if width != self._configured:
            self._configured = width
            self.configure(width=width)
        plate_h = round(self.HEIGHT * _scale)
        if (width, plate_h) != self._plate_size:
            self._plate_size = (width, plate_h)
            self._plate = ui_gfx.plate(
                width, plate_h, round(13 * _scale), "#1b2436", "#0e1727",
                T.mix(T.LINE, T.GOLD, 0.75), light=0.11, glow_alpha=95, glow_blur=16,
            )

    def _step(self, dt: float) -> bool:
        if not self.winfo_exists():
            return False
        self._t += dt
        if self._t < self.RISE:
            k = self._t / self.RISE
            self._offset = (1.0 - k) ** 2 * 10 * _scale
            self._fade = k
        elif self._t < self.RISE + self._hold:
            self._offset = 0.0
            self._fade = 1.0
        else:
            k = min(1.0, (self._t - self.RISE - self._hold) / self.OUT)
            self._offset = -10 * _scale * k
            self._fade = 1.0 - k
        try:
            self._draw()
        except tk.TclError:  # pragma: no cover - okno już zamknięte
            return False
        if self._t >= self.RISE + self._hold + self.OUT:
            self.grid_remove()
            return False
        return True

    # --- rysowanie ---

    def _draw(self) -> None:
        if not self.winfo_exists() or self._box < 80:
            return
        self.delete("all")
        plate_h = round(self.HEIGHT * _scale)
        y = (self._height - plate_h) / 2 + self._offset
        if self._plate is not None:
            self.create_image(0, y, image=self._plate, anchor="nw")
        bg = str(self.cget("bg"))
        title_ls = self._font_title.metrics("linespace")
        detail_ls = self._font_detail.metrics("linespace")
        block = title_ls + (round(2 * _scale) + detail_ls if self._detail else 0)
        top = y + (plate_h - block) / 2
        text_x = self._pad + self._icon_px + self._gap
        limit = self._box - text_x - self._pad
        if self._icon is not None:
            self.create_image(self._pad, y + plate_h / 2, image=self._icon, anchor="w")
        self.create_text(
            text_x, top, anchor="nw",
            text=_ellipsize(self._font_title, self._title, limit),
            font=self._font_title, fill=T.mix(bg, self._color, self._fade),
        )
        if self._detail:
            self.create_text(
                text_x, top + title_ls + round(2 * _scale), anchor="nw",
                text=_ellipsize(self._font_detail, self._detail, limit),
                font=self._font_detail, fill=T.mix(bg, T.TEXT_DIM, self._fade),
            )


class CoinDisplay(tk.Canvas):
    """Licznik monet: miękka poświata, duża liczba i uporządkowany wiersz tempa.

    Wcześniej były to trzy etykiety Tk (liczba, „monet”, „+X / s · klik +N”)
    stojące na płycie bez oprawy: największa rzecz na ekranie nie miała nic
    pod sobą, a tempa mieszały trzy rozmiary w jednej linii. Liczba dostaje
    poświatę, podpis jest o stopień cichszy, a tempa to osobne odcinki —
    wartość jasna, opis przygaszony, akcent (szał, wydarzenie) złoty.
    """

    def __init__(self, parent: tk.Misc, bg: str = T.SURFACE) -> None:
        self._coins = "0"
        self._unit = _tr("monet", "coins")
        self._segments: list[tuple[str, str]] = []
        self._glow: tk.PhotoImage | None = None
        self._glow_size = 0
        self._width = 0
        self._build_fonts()
        super().__init__(parent, height=self._height, bg=bg, highlightthickness=0, bd=0)
        self.bind("<Configure>", self._on_configure)

    # --- treść ---

    def _build_fonts(self) -> None:
        self._num_font = _px_font(46, "bold", mono=True)
        self._unit_font = _px_font(11)
        self._rate_font = _px_font(10, "bold")
        self._dim_font = _px_font(10)
        self._height = max(84, round(110 * _scale))

    def apply_ui_scale(self) -> None:
        self._build_fonts()
        self._glow = None
        self.configure(height=self._height)
        self._draw()

    def set_coins(self, text: str) -> None:
        if text == self._coins:
            return
        self._coins = text
        self._draw()

    def set_unit(self, text: str) -> None:
        """Podpis pod liczbą — zmienia się razem z językiem interfejsu."""
        if text == self._unit:
            return
        self._unit = text
        self._draw()

    def set_rate(self, rate: str, click: str, extra: str = "") -> None:
        """Tempa dochodu: `rate` jasne, `click` przygaszone, `extra` złote."""
        segments = [(rate, "rate"), (click, "dim")]
        if extra:
            segments.append((extra, "accent"))
        if segments == self._segments:
            return
        self._segments = segments
        self._draw()

    # --- rysowanie ---

    def _on_configure(self, event: tk.Event) -> None:
        if abs(event.width - self._width) > 2:
            self._width = int(event.width)
            self._draw()

    def _draw(self) -> None:
        if not self.winfo_exists():
            return
        width = self._width or self.winfo_width()
        if width < 120:
            return
        self.delete("all")
        num_ls = self._num_font.metrics("linespace")
        unit_ls = self._unit_font.metrics("linespace")
        rate_ls = self._rate_font.metrics("linespace")
        block = num_ls + round(4 * _scale) + unit_ls + round(9 * _scale) + rate_ls
        y = max(0, (self._height - block) // 2)
        # szeroki, neutralny refleks: złota plama czytała się jak brud na płycie
        glow_size = max(64, round(num_ls * 3.0))
        if glow_size != self._glow_size:
            self._glow = ui_gfx.halo(glow_size, "#ffffff", alpha=26, power=2.0)
            self._glow_size = glow_size
        if self._glow is not None:
            self.create_image(width / 2, y + num_ls / 2, image=self._glow, anchor="center")
        self.create_text(
            width / 2, y, text=self._coins, anchor="n", font=self._num_font, fill=T.TEXT
        )
        y += num_ls + round(4 * _scale)
        self.create_text(
            width / 2, y, text=self._unit, anchor="n", font=self._unit_font, fill=T.MUTED
        )
        y += unit_ls + round(9 * _scale)
        self._draw_rate(width, y, rate_ls)

    def _draw_rate(self, width: int, y: float, line: float) -> None:
        roles = {
            "rate": (self._rate_font, T.TEXT),
            "dim": (self._dim_font, T.TEXT_DIM),
            "accent": (self._rate_font, T.GOLD_SOFT),
        }
        parts: list[tuple[str, tkfont.Font, str]] = []
        for index, (text, role) in enumerate(self._segments):
            if index:
                parts.append(("·", self._dim_font, T.MUTED))
            font, color = roles[role]
            parts.append((text, font, color))
        if not parts:
            return
        gap = round(8 * _scale)
        total = sum(font.measure(text) for text, font, _ in parts) + gap * (len(parts) - 1)
        x = max(0.0, (width - total) / 2)
        for text, font, color in parts:
            # odcinki o różnej wysokości wyrównane do wspólnej linii pisma
            dy = (line - font.metrics("linespace")) / 2
            self.create_text(x, y + dy, text=text, anchor="nw", font=font, fill=color)
            x += font.measure(text) + gap


class MeterBar(tk.Canvas):
    """Pasek postępu z prerenderowanym obrazem: rowek, wypełnienie i refleks.

    Linie rysowane ręcznie dawały nagi prostokąt, który odcinał się od reszty
    HUD-u. Obraz z `ui_gfx` ma zaokrąglony rowek i połysk, więc pasek czyta
    się jak element tej samej rodziny co karty i pigułki. Wypełnienie jest
    kwantyzowane, bo cache grafik rośnie z każdym nowym kluczem.
    """

    STEPS = 200

    def __init__(self, parent: tk.Misc, height: int = 8, bg: str = T.SURFACE) -> None:
        self._design = max(4, int(height))
        self._ratio = 0.0
        self._gold = True
        self._height = self._px_height()
        super().__init__(parent, height=self._height, bg=bg, highlightthickness=0, bd=0)
        self.bind("<Configure>", lambda _event: self._draw())

    def _px_height(self) -> int:
        return max(4, round(self._design * _scale))

    def apply_ui_scale(self) -> None:
        self._height = self._px_height()
        self.configure(height=self._height)
        self._draw()

    def set(self, ratio: float, gold: bool | None = None) -> None:
        ratio = round(max(0.0, min(1.0, ratio)) * self.STEPS) / self.STEPS
        changed = abs(ratio - self._ratio) > 0.0005
        if gold is not None and gold != self._gold:
            self._gold = gold
            changed = True
        self._ratio = ratio
        if changed:
            self._draw()

    def _draw(self) -> None:
        if not self.winfo_exists():
            return
        width = self.winfo_width()
        if width <= 1:
            return
        height = self._height
        self.delete("all")
        art = ui_gfx.progress_bar(width, height, self._ratio, self._gold)
        if art is not None:
            self.create_image(0, 0, image=art, anchor="nw")
            return
        # bez Pillow zostają dwie linie z okrągłymi końcami
        cap = height / 2
        self.create_line(cap, cap, width - cap, cap, fill=T.LINE, width=height, capstyle="round")
        filled = width * self._ratio
        if filled > height:
            self.create_line(
                cap, cap, filled - cap, cap, width=height, capstyle="round",
                fill=T.GOLD if self._gold else T.INFO,
            )


class WorldHeader(tk.Canvas):
    """Nazwa świata, kapsuła dochodu i opis na jednym płótnie.

    Wcześniej były to trzy osobne etykiety Tk: nazwa, płaski chip z tłem
    ``CHIP_BG`` i opis pod nim. Żadna nie miała oprawy, a chip był zwykłym
    kolorowym prostokątem odcinającym się od gradientu płyty. Tutaj kapsuła
    jest prerenderowaną pigułką — ten sam gradient i krawędź co kapsuła
    mnożnika w nagłówku — a oba napisy mają wspólną kolumnę i typografię.
    """

    CHIP_HEIGHT = 20

    def __init__(self, parent: tk.Misc, bg: str = T.SURFACE) -> None:
        self._name = ""
        self._mult = ""
        self._desc = ""
        self._width = 0
        self._chip: tk.PhotoImage | None = None
        self._chip_size = (0, 0)
        self._build_fonts()
        super().__init__(parent, height=self._height, bg=bg, highlightthickness=0, bd=0)
        self.bind("<Configure>", self._on_configure)

    # --- miary ---

    def _build_fonts(self) -> None:
        self._font_name = _pt_font(20, "bold", display=True)
        self._font_mult = _pt_font(9, "bold")
        self._font_desc = _pt_font(11)
        self._name_line = self._font_name.metrics("linespace")
        self._gap = round(2 * _scale)
        self._height = self._name_line + self._gap + self._font_desc.metrics("linespace")
        self._chip_height = max(16, round(self.CHIP_HEIGHT * _scale))

    def apply_ui_scale(self) -> None:
        self._build_fonts()
        self.configure(height=self._height)
        self._chip_size = (0, 0)
        self._draw()

    # --- treść ---

    def set_world(self, name: str, multiplier: str, description: str) -> None:
        if (name, multiplier, description) == (self._name, self._mult, self._desc):
            return
        self._name, self._mult, self._desc = name, multiplier, description
        self._draw()

    def _on_configure(self, event: tk.Event) -> None:
        if abs(event.width - self._width) > 2:
            self._width = int(event.width)
            self._draw()

    # --- rysowanie ---

    def _chip_metrics(self) -> tuple[int, int]:
        if not self._mult:
            return 0, 0
        pad = round(10 * _scale)
        return self._font_mult.measure(self._mult) + 2 * pad, self._chip_height

    def _draw(self) -> None:
        if not self.winfo_exists():
            return
        width = self._width or self.winfo_width()
        if width < 80:
            return
        self.delete("all")
        middle = self._name_line / 2
        chip_w, chip_h = self._chip_metrics()
        if chip_w > 1:
            if (chip_w, chip_h) != self._chip_size:
                self._chip_size = (chip_w, chip_h)
                self._chip = ui_gfx.panel(
                    chip_w, chip_h, chip_h // 2, "#101d31", "#0a1424",
                    T.mix(T.LINE, T.GOLD, 0.45), sheen=0.05,
                )
            if self._chip is not None:
                self.create_image(
                    width - chip_w, middle - chip_h / 2, image=self._chip, anchor="nw"
                )
            self.create_text(
                width - chip_w / 2, middle, text=self._mult,
                font=self._font_mult, fill=T.GOLD_SOFT,
            )
        limit = width if not chip_w else width - chip_w - round(10 * _scale)
        self.create_text(
            0, middle, anchor="w",
            text=_ellipsize(self._font_name, self._name, max(40, limit)),
            font=self._font_name, fill=T.TEXT,
        )
        self.create_text(
            0, self._name_line + self._gap, anchor="nw",
            text=_ellipsize(self._font_desc, self._desc, width),
            font=self._font_desc, fill=T.MUTED,
        )


class HintLine(tk.Canvas):
    """Drobna linia pod przyciskami: złoty zaczep i przygaszony napis.

    Goła etykieta Tk wisiała na płycie bez oparcia — przy dłuższym komunikacie
    („brakuje 23,8 mln do +1 pkt”) nie było widać, że należy do przycisków nad
    nim, a „Zapisywanie…” zlewało się z tłem. Zaczep z lewej spina linię
    z kolumną przycisków, a tekst dostaje typografię reszty HUD-u.
    """

    def __init__(
        self,
        parent: tk.Misc,
        bg: str = T.SURFACE,
        color: str = T.MUTED,
        accent: str = T.GOLD,
    ) -> None:
        self._text = ""
        self._color = color
        self._accent = accent
        self._build_fonts()
        super().__init__(parent, height=self._height, bg=bg, highlightthickness=0, bd=0)
        self.bind("<Configure>", lambda _event: self._draw())

    def _build_fonts(self) -> None:
        self._font = _pt_font(8)
        self._line = self._font.metrics("linespace")
        self._height = self._line + round(2 * _scale)

    def apply_ui_scale(self) -> None:
        self._build_fonts()
        self.configure(height=self._height)
        self._draw()

    def set_text(self, text: str) -> None:
        if text == self._text:
            return
        self._text = text
        self._draw()

    def _draw(self) -> None:
        if not self.winfo_exists():
            return
        width = self.winfo_width()
        self.delete("all")
        if width < 40 or not self._text:
            return
        middle = self._height / 2
        tick = round(4 * _scale)
        self.create_line(
            1, middle - tick, 1, middle + tick, fill=self._accent,
            width=max(2, round(2 * _scale)), capstyle="round",
        )
        self.create_text(
            round(8 * _scale), middle, anchor="w",
            text=_ellipsize(self._font, self._text, width - round(12 * _scale)),
            font=self._font, fill=self._color,
        )


class TopBar:
    """Górny pasek gry: logo, złoty wordmark, opis, plakietki i mnożnik.

    Wszystko leżało luzem na tapecie — żaden element nie miał powierzchni,
    a linia pod nagłówkiem była zwykłym odcinkiem. Płyta bierze z `ui_gfx`
    ten sam gradient, refleks i krawędź co karty, więc nagłówek czyta się jak
    część interfejsu, a nie naklejka na tle. Jest półprzezroczysta, żeby
    gwiazdy za nią nadal migały.

    To nie widget, a malarz na płótnie tła: tylko elementy z kanałem alfa
    mogą leżeć na tapecie, bo widget Tk zamalowałby ją własnym kolorem.
    """

    HEIGHT = 112
    RADIUS = 18
    CHIP_ICON = 16
    CHIP_HEIGHT = 30

    def __init__(
        self,
        canvas: tk.Canvas,
        loader: Callable[[str, int], tk.PhotoImage | None],
        subtitle: str,
        chips: list[tuple[str, str, str, Callable[[], None]]],
    ) -> None:
        self._canvas = canvas
        self._loader = loader
        self._subtitle = subtitle
        self._logo: tk.PhotoImage | None = None
        self._wordmark: tk.PhotoImage | None = None
        self._plate: tk.PhotoImage | None = None
        self._plate_size = (0, 0)
        self._mult = ""
        self._mult_art: tk.PhotoImage | None = None
        self._mult_size = (0, 0)
        self._left = 0
        self._width = 0
        self._chips = [
            {
                "key": key,
                "label": label,
                "source": source,
                "command": command,
                "icon": None,
                "hover": False,
                "x": -1.0,
                "size": (0, 0),
            }
            for key, label, source, command in chips
        ]
        self._build_fonts()
        self._create()
        self.reload_art()

    # --- treść ---

    def _build_fonts(self) -> None:
        # punkty, nie piksele: to oprawa okna i ma się skalować jak etykiety Tk
        self._sub_font = _pt_font(10)
        self._chip_font = _pt_font(10, "bold")
        self._mult_font = _pt_font(10, "bold")

    def reload_art(self) -> None:
        """Ładuje logo, wordmark i ikony plakietek w bieżącej skali."""
        self._logo = self._loader("logo.png", round(96 * _scale))
        self._wordmark = self._loader("wordmark.png", round(320 * _scale))
        if self._logo is not None:
            self._canvas.itemconfigure(self._logo_item, image=self._logo)
        if self._wordmark is not None:
            self._canvas.itemconfigure(self._wordmark_item, image=self._wordmark)
        for chip in self._chips:
            chip["icon"] = self._loader(chip["source"], round(self.CHIP_ICON * _scale))
        self._plate_size = (0, 0)
        self._mult_size = (0, 0)
        self._place()

    def set_multiplier(self, text: str) -> None:
        """Treść kapsuły („mnożnik ×N”); szerszy napis przesuwa plakietki."""
        if text == self._mult:
            return
        self._mult = text
        self._canvas.itemconfigure(self._mult_text, text=text)
        self._mult_size = (0, 0)
        self._place()

    def apply_ui_scale(self) -> None:
        self._build_fonts()
        self._canvas.itemconfigure(self._subtitle_item, font=self._sub_font)
        self._canvas.itemconfigure(self._mult_text, font=self._mult_font)
        for chip in self._chips:
            self._canvas.itemconfigure(chip["text_item"], font=self._chip_font)
            chip["x"] = -1.0
            chip["size"] = (0, 0)
        self.reload_art()

    # --- budowa ---

    def _create(self) -> None:
        canvas = self._canvas
        tags = ("ui", "topbar")
        self._plate_item = canvas.create_image(0, 0, anchor="nw", tags=tags)
        self._logo_item = canvas.create_image(0, 0, anchor="nw", tags=tags)
        self._wordmark_item = canvas.create_image(0, 0, anchor="nw", tags=tags)
        self._subtitle_item = canvas.create_text(
            0, 0, anchor="nw", text=self._subtitle, font=self._sub_font,
            fill=T.MUTED, tags=tags,
        )
        self._mult_bg = canvas.create_image(0, 0, anchor="nw", tags=tags)
        self._mult_text = canvas.create_text(
            0, 0, anchor="e", text="", font=self._mult_font, fill=T.GOLD_SOFT, tags=tags
        )
        for chip in self._chips:
            chip["bg"] = canvas.create_image(0, 0, anchor="nw", tags=tags)
            chip["icon_item"] = canvas.create_image(0, 0, anchor="w", tags=tags)
            chip["text_item"] = canvas.create_text(
                0, 0, anchor="w", text=chip["label"], font=self._chip_font,
                fill=T.TEXT_DIM, tags=tags,
            )
            for part in ("bg", "icon_item", "text_item"):
                canvas.tag_bind(chip[part], "<Button-1>", lambda _e, c=chip: c["command"]())
                canvas.tag_bind(chip[part], "<Enter>", lambda _e, k=chip["key"]: self._hover(k, True))
                canvas.tag_bind(chip[part], "<Leave>", lambda _e, k=chip["key"]: self._hover(k, False))

    # --- rysowanie ---

    def layout(self, x: int, width: int) -> None:
        """Ustawia pasek na szerokość treści (wywoływane z `_layout`)."""
        if width < 240:
            return
        self._left = x
        self._width = width
        height = max(60, round(self.HEIGHT * _scale))
        if (width, height) != self._plate_size:
            self._plate_size = (width, height)
            self._plate = ui_gfx.plate(
                width, height, round(self.RADIUS * _scale),
                "#0b1626", "#070d18", T.mix(T.LINE, T.GOLD, 0.50),
                light=0.07, glow_alpha=60, glow_blur=20, alpha=240,
            )
            if self._plate is not None:
                self._canvas.itemconfigure(self._plate_item, image=self._plate)
        self._canvas.coords(self._plate_item, x, 0)
        self._canvas.coords(self._logo_item, x + round(18 * _scale), round(6 * _scale))
        self._canvas.coords(self._wordmark_item, x + round(96 * _scale), round(6 * _scale))
        self._canvas.coords(self._subtitle_item, x + round(138 * _scale), round(76 * _scale))
        self._place()

    def _place(self) -> None:
        """Kapsuła mnożnika przy prawym marginesie, plakietki tuż przed nią."""
        if self._width < 240:
            return
        canvas = self._canvas
        pad_x = round(15 * _scale)
        pad_y = round(8 * _scale)
        middle = round(48 * _scale)
        line = self._mult_font.metrics("linespace")
        size = (self._mult_font.measure(self._mult) + 2 * pad_x, line + 2 * pad_y)
        if size != self._mult_size:
            self._mult_size = size
            self._mult_art = ui_gfx.panel(
                size[0], size[1], size[1] // 2, "#101d31", "#0a1424",
                T.mix(T.LINE, T.GOLD, 0.45), sheen=0.05,
            )
            if self._mult_art is not None:
                canvas.itemconfigure(self._mult_bg, image=self._mult_art)
        right = self._left + self._width - round(24 * _scale)
        canvas.coords(self._mult_bg, right - size[0], middle - size[1] / 2)
        canvas.coords(self._mult_text, right - pad_x, middle)
        edge = right - size[0] - round(10 * _scale)
        for chip in reversed(self._chips):
            width, height = self._chip_size(chip)
            x = edge - width
            self._place_chip(chip, x, middle, width, height)
            edge = x - round(8 * _scale)

    def _chip_size(self, chip: dict) -> tuple[int, int]:
        icon = round(self.CHIP_ICON * _scale)
        width = (
            round(12 * _scale) + icon + round(7 * _scale)
            + self._chip_font.measure(chip["label"]) + round(13 * _scale)
        )
        return width, max(18, round(self.CHIP_HEIGHT * _scale))

    def _place_chip(self, chip: dict, x: float, middle: float, width: int, height: int) -> None:
        if (x, width, height) == (chip["x"], *chip["size"]):
            return
        chip["x"] = x
        chip["size"] = (width, height)
        canvas = self._canvas
        canvas.coords(chip["bg"], x, middle - height / 2)
        canvas.coords(chip["icon_item"], x + round(12 * _scale), middle)
        canvas.coords(
            chip["text_item"],
            x + round(12 * _scale) + round(self.CHIP_ICON * _scale) + round(7 * _scale),
            middle,
        )
        self._paint_chip(chip)

    def _paint_chip(self, chip: dict) -> None:
        width, height = chip["size"]
        if width < 2:
            return
        art = ui_gfx.button_background(
            width, height, "chip_hover" if chip["hover"] else "chip", radius=max(6, height // 2)
        )
        if art is not None:
            self._canvas.itemconfigure(chip["bg"], image=art)
        if chip["icon"] is not None:
            self._canvas.itemconfigure(chip["icon_item"], image=chip["icon"])
        self._canvas.itemconfigure(
            chip["text_item"], fill=T.TEXT if chip["hover"] else T.TEXT_DIM
        )

    def _hover(self, key: str, hover: bool) -> None:
        for chip in self._chips:
            if chip["key"] != key:
                continue
            if chip["hover"] == hover:
                return
            chip["hover"] = hover
            self._paint_chip(chip)
            try:
                self._canvas.configure(cursor="hand2" if hover else "")
            except tk.TclError:  # pragma: no cover - okno już zamknięte
                return
            return


class StatusStrip:
    """Dolny pasek statusu: podsumowanie gry z lewej, wersja i skróty z prawej.

    Oba napisy stały wcześniej na tapecie bez żadnego tła, więc dolna krawędź
    okna nie miała oprawy, a literały mieszały się z gwiazdami. Pasek jest tą
    samą powierzchnią co karty, tylko niższą i cichszą — gradient, refleks
    i złotawa krawędź, a tekst dostaje miejsce w środku płyty. Jak `TopBar`
    jest malarzem na płótnie tła, nie widgetem.
    """

    HEIGHT = 26

    def __init__(
        self, canvas: tk.Canvas, right: str = "", left: str = ""
    ) -> None:
        self._canvas = canvas
        self._right_text = right
        self._left_text = left
        self._left_shown = ""
        self._right_width = 0
        self._plate: tk.PhotoImage | None = None
        self._plate_size = (0, 0)
        self._left_edge = 0
        self._bottom = 0
        self._width = 0
        self._height = 0
        self._build_fonts()
        tags = ("ui", "status")
        self._plate_item = canvas.create_image(0, 0, anchor="nw", tags=tags)
        self._left_item = canvas.create_text(
            0, 0, anchor="w", text="", font=self._font, fill=T.TEXT_DIM, tags=tags
        )
        self._right_item = canvas.create_text(
            0, 0, anchor="e", text=right, font=self._font, fill=T.MUTED, tags=tags
        )
        self._right_width = self._font.measure(right)

    def _build_fonts(self) -> None:
        # 9 punktów = 12 px przy 96 dpi, czyli dokładnie dawna stopka
        self._font = _pt_font(9)

    def set_left(self, text: str) -> None:
        """Statystyki gry po lewej (zmieniają się co kliknięcie)."""
        if text == self._left_text:
            return
        self._left_text = text
        self._draw_texts()

    def apply_ui_scale(self) -> None:
        self._build_fonts()
        self._canvas.itemconfigure(self._left_item, font=self._font)
        self._canvas.itemconfigure(self._right_item, font=self._font)
        self._right_width = self._font.measure(self._right_text)
        self._plate_size = (0, 0)
        self._left_shown = ""
        self._place()

    def layout(self, x: int, canvas_height: int, width: int) -> None:
        self._left_edge = x
        self._bottom = canvas_height
        self._width = width
        self._place()

    def _place(self) -> None:
        if self._width < 240 or self._bottom < 60:
            return
        height = max(18, round(self.HEIGHT * _scale))
        y = self._bottom - height - round(4 * _scale)
        self._height = height
        if (self._width, height) != self._plate_size:
            self._plate_size = (self._width, height)
            self._plate = ui_gfx.plate(
                self._width, height, height // 2, "#0a1424", "#070d19",
                T.mix(T.LINE, T.GOLD, 0.32), light=0.05, glow_alpha=45, glow_blur=12,
                alpha=236,
            )
            if self._plate is not None:
                self._canvas.itemconfigure(self._plate_item, image=self._plate)
        self._canvas.coords(self._plate_item, self._left_edge, y)
        self._canvas.coords(self._right_item, self._left_edge + self._width - round(16 * _scale), y + height / 2)
        self._draw_texts()

    def _draw_texts(self) -> None:
        """Lewy napis dostaje tylko tyle miejsca, ile zostawia prawy."""
        if self._width < 240:
            return
        pad = round(16 * _scale)
        limit = self._width - 2 * pad - self._right_width - round(24 * _scale)
        text = _ellipsize(self._font, self._left_text, max(60, limit))
        if text != self._left_shown:
            self._left_shown = text
            self._canvas.itemconfigure(self._left_item, text=text)
        self._canvas.coords(
            self._left_item, self._left_edge + pad, self._bottom - self._height - round(4 * _scale) + self._height / 2
        )


class SlimScrollbar(tk.Canvas):
    """Cienki pasek przewijania z zaokrąglonym suwakiem zamiast ttk.

    `set(first, last)` jest zgodne z `yscrollcommand`, więc podłącza się tak
    samo jak domyślny widget. Tor i suwak to linie z okrągłymi końcami — bez
    motywu systemowego, w kolorach płyty.
    """

    MIN_THUMB = 26

    def __init__(
        self,
        parent: tk.Misc,
        command: Callable[..., None],
        bg: str = T.SURFACE,
        width: int = 10,
    ) -> None:
        super().__init__(parent, width=width, bg=bg, highlightthickness=0, bd=0)
        self._command = command
        self._first = 0.0
        self._last = 1.0
        self._hover = False
        self._grab: float | None = None
        self.bind("<Configure>", lambda _event: self._draw())
        self.bind("<Enter>", lambda _event: self._set_hover(True))
        self.bind("<Leave>", lambda _event: self._set_hover(False))
        self.bind("<Button-1>", self._press)
        self.bind("<B1-Motion>", self._drag)
        self.bind("<ButtonRelease-1>", self._release)

    def set(self, first: str | float, last: str | float) -> None:
        first, last = float(first), float(last)
        if abs(first - self._first) < 0.0005 and abs(last - self._last) < 0.0005:
            return
        self._first, self._last = first, last
        self._draw()

    def _geometry(self) -> tuple[float, float, float, float]:
        height = max(self.winfo_height(), 8)
        pad = 2.0
        span = max(1.0, height - pad * 2)
        size = min(span, max(self.MIN_THUMB, span * (self._last - self._first)))
        top = pad + span * self._first
        return pad, span, min(top, height - pad - size), size

    def _draw(self) -> None:
        if not self.winfo_exists():
            return
        self.delete("all")
        width = self.winfo_width()
        height = self.winfo_height()
        if width < 2 or height < 12:
            return
        cx = width / 2
        pad, _span, top, size = self._geometry()
        self.create_line(
            cx, pad + 4, cx, height - pad - 4, fill=T.LINE_SOFT, width=2, capstyle="round"
        )
        if self._last - self._first >= 0.999:
            return
        color = T.mix(T.LINE, T.GOLD, 0.55) if self._hover else T.mix(T.LINE, T.TEXT_DIM, 0.30)
        self.create_line(
            cx, top + 3, cx, top + size - 3, fill=color, width=6, capstyle="round"
        )

    def _set_hover(self, hover: bool) -> None:
        if hover == self._hover:
            return
        self._hover = hover
        self._draw()

    def _press(self, event: tk.Event) -> None:
        _pad, _span, top, size = self._geometry()
        y = float(event.y)
        if top <= y <= top + size:
            self._grab = y - top
            return
        # klik poza suwakiem: przeskok o stronę we wskazaną stronę
        self._grab = size / 2
        self._drag(event)

    def _drag(self, event: tk.Event) -> None:
        if self._grab is None:
            return
        pad, span, _top, _size = self._geometry()
        ratio = (float(event.y) - self._grab - pad) / span
        limit = max(0.0, 1.0 - (self._last - self._first))
        self._command("moveto", round(max(0.0, min(limit, ratio)), 4))

    def _release(self, _event: tk.Event | None = None) -> None:
        self._grab = None
