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
_scale = 1.0


def setup(
    fmt: Callable[[float], str],
    loc: Callable[..., str],
    tr: Callable[..., str],
    family: str = "Inter",
    mono: str = "IBM Plex Mono",
) -> None:
    """Wstrzykuje funkcje gry (format liczb, tłumaczenia) bez importu `main`."""
    global _fmt, _loc, _tr, _family, _mono
    _fmt, _loc, _tr = fmt, loc, tr
    _family = family or "Inter"
    _mono = mono or "IBM Plex Mono"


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


class CardRow(tk.Canvas):
    """Wspólna karta listy: tło, medalik, kapsuła ceny i reakcje na kursor.

    Ulepszenia, planety i questy różnią się tylko treścią — powierzchnie
    (``ui_gfx.card``), medaliki i kapsuła z ceną w monotypie są te same.
    Podklasa nadpisuje ``_draw`` i woła ``_draw_card`` / ``_draw_medallion`` /
    ``_draw_capsule`` / ``_draw_chip``.
    """

    HEIGHT = 76
    MEDALLION = 17

    def __init__(self, parent: tk.Misc, height: int | None = None, anim=None) -> None:
        self._height = int(height or type(self).HEIGHT)
        self._width = 0
        self._hover = False
        self._hot = False
        self._pulse = 0.0
        self._photos: dict[tuple[str, int], tk.PhotoImage | None] = {}
        self._icon_cache: dict[tuple[str, int, str], tk.PhotoImage | None] = {}
        self._photo = None
        self._anim = anim
        self._key = f"card-pulse:{id(self)}"
        self._build_fonts()
        super().__init__(
            parent, height=self._height, bg=T.SURFACE, highlightthickness=0, bd=0, cursor="hand2"
        )
        self.bind("<Configure>", self._on_configure)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)

    # --- fonty i stan ---

    def _build_fonts(self) -> None:
        """Jeden zestaw fontów karty — piksele przeliczone przez skalę UI."""
        self._font_name = _px_font(17, "bold")
        self._font_desc = _px_font(12)
        self._font_price = _px_font(16, "bold", mono=True)
        self._font_chip = _px_font(11, "bold")

    def _on_configure(self, event: tk.Event) -> None:
        if abs(event.width - self._width) > 2:
            self._width = int(event.width)
            self._draw()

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
        return round(18 * _scale)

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
            self._photo = ui_gfx.panel(
                width, height, T.RADIUS_PANEL, T.CARD_TOP, T.CARD_BOTTOM, T.LINE, sheen=0.05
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
        color = ui_gfx.gradient_color_at(y, height, T.CARD_TOP, T.CARD_BOTTOM)
        self._tint(self.body, color)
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
        self._draw_medallion(self._medallion_center(), middle, self._icon_name, self._accent, False)
        text_x = self._text_x()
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


class CosmeticCard(tk.Canvas):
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
        self._width = 0
        self._photos: dict[tuple[bool, int], tk.PhotoImage | None] = {}
        self._preview: tk.Misc | None = None
        self._photo = None
        self._well_photo = None
        self._pill_photo = None
        self._build_fonts()
        super().__init__(
            parent, height=self.HEIGHT, bg=T.SURFACE,
            highlightthickness=0, bd=0, cursor="hand2",
        )
        self.bind("<Configure>", self._on_configure)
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

    def _on_configure(self, event: tk.Event) -> None:
        if abs(event.width - self._width) > 2:
            self._width = int(event.width)
            self._draw()

    # --- rysowanie ---

    def _fit_name(self, limit: float) -> str:
        """Nazwa w jednej linii: dłuższa kończy się wielokropkiem, nie wyjeżdża z karty."""
        text = self._name_text
        if self._font_name.measure(text) <= limit:
            return text
        while text and self._font_name.measure(text + "…") > limit:
            text = text[:-1]
        return text + "…"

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
