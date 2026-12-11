class GoldenCoin(tk.Canvas):
    """Ulotna złota moneta — obrazek Pillow z prawdziwym tłem areny.

    Płótno Tk zawsze ma prostokątne, nieprzezroczyste tło, więc moneta stała na
    widocznej kwadratowej płytce. Tutaj przy pojawieniu się moneta pobiera
    fragment ekranu pod sobą i rysuje się na nim — tło areny zostaje bez zmian,
    a poświata monety miękko wtapia się w panel. Klatki błysku są gotowe
    wcześniej, więc animacja to tylko podmiana obrazka.
    """

    SIZE = 74
    STEPS = 170          # tyle pierścieni składa się na metaliczne cieniowanie
    FRAMES = 18          # klatki obracającego się błysku

    def __init__(self, parent: tk.Misc, command: Callable[[], None]) -> None:
        super().__init__(
            parent,
            width=self.SIZE,
            height=self.SIZE,
            bg=PANEL,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self._command = command
        self._phase = 0.0
        self._frame = 0
        self._sprites: list[tk.PhotoImage] = []
        self._frames: list[tk.PhotoImage] = []
        self._backdrop = None
        self._item: int | None = None
        self._keep: tk.PhotoImage | None = None
        self._anim = animator_for(self)
        self._key = f"golden:{id(self)}"
        self.bind("<Button-1>", lambda _event: self._command())

    # --- grafika ---

    @staticmethod
    def _ramp(value: float) -> tuple[int, int, int]:
        """Kolor metalu: 0 = brzeg krążka, 1 = środek."""
        stops = (
            (0.00, (86, 58, 8)),
            (0.07, (146, 100, 18)),
            (0.20, (208, 150, 44)),
            (0.36, (244, 192, 82)),
            (0.54, (255, 224, 132)),
            (0.72, (250, 208, 102)),
            (0.88, (212, 158, 50)),
            (1.00, (166, 118, 28)),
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
        """Krążek z poświatą — bez tła, składany potem na fragmencie areny."""
        size = self.SIZE * scale
        image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        centre = size / 2.0
        radius = size * 0.265

        def disc(r: float, dx: float = 0.0, dy: float = 0.0):
            return [centre + dx - r, centre + dy - r, centre + dx + r, centre + dy + r]

        # poświata: miękkie kręgi, bez ostrej krawędzi
        for step in range(26, 0, -1):
            ratio = step / 26.0
            glow = radius * (1.04 + 0.70 * ratio)
            alpha = int(58 * (1.0 - ratio) ** 2.2)
            if alpha <= 0:
                continue
            draw.ellipse(disc(glow), fill=(255, 196, 92, alpha))

        # metal: pierścienie od brzegu do środka, światło z lewej-góry
        for step in range(self.STEPS, 0, -1):
            t = step / self.STEPS
            r = radius * t
            depth = 1.0 - t
            draw.ellipse(disc(r, -0.30 * radius * 0.26 * depth,
                              -0.34 * radius * 0.26 * depth),
                         fill=self._ramp(t) + (255,))

        # refleks: rozjaśniona górna-lewa część krążka
        sheen = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        ImageDraw.Draw(sheen).ellipse(
            [centre - radius * 0.84, centre - radius * 0.94,
             centre + radius * 0.26, centre - radius * 0.08],
            fill=(255, 246, 208, 66),
        )
        sheen = sheen.filter(ImageFilter.GaussianBlur(radius * 0.18))
        image.alpha_composite(sheen)

        # rant i wytłoczony okrąg
        draw.ellipse(disc(radius), outline=(62, 40, 4, 255), width=max(2, scale))
        draw.ellipse(disc(radius * 0.955), outline=(255, 232, 158, 145),
                     width=max(1, scale // 2))
        draw.ellipse(disc(radius * 0.70), outline=(122, 84, 14, 190),
                     width=max(1, scale // 2))
        draw.ellipse(disc(radius * 0.665), outline=(255, 226, 148, 105),
                     width=max(1, scale // 3))

        # gwiazda: wytłoczona w metalu (cień w prawo-dół, światło w lewo-górę)
        outer = radius * 0.46
        inner = radius * 0.20
        for offset, colour, shrink in (
            (radius * 0.032, (88, 58, 6, 230), 1.0),
            (-radius * 0.028, (255, 228, 156, 155), 1.0),
            (0.0, (166, 114, 20, 255), 0.98),
            (0.0, (206, 152, 44, 255), 0.82),
            (-radius * 0.015, (236, 190, 100, 215), 0.62),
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
                     fill=(255, 244, 214, 125))
        return image

    def _build(self, backdrop) -> bool:
        """Gotowe klatki monety na fragmencie tła areny (bez przezroczystości)."""
        mod = _pil_image()
        if mod is None:
            return False
        try:
            from PIL import Image, ImageDraw, ImageFilter, ImageTk
        except Exception:  # pragma: no cover - brak Pillow
            return False
        scale = 3
        self._sprites = []
        self._frames = []
        for index in range(self.FRAMES):
            phase = index / self.FRAMES * math.tau
            big = self._coin_image(Image, ImageDraw, ImageFilter, scale, phase)
            small = big.resize((self.SIZE, self.SIZE), Image.LANCZOS)
            self._sprites.append(small)
            frame = backdrop.copy()
            frame.alpha_composite(small)
            self._frames.append(ImageTk.PhotoImage(frame.convert("RGB"), master=self))
        return bool(self._frames)

    def _grab_backdrop(self, screen_x: int, screen_y: int):
        """Fragment ekranu pod monetą: dzięki niemu nie widać żadnego kwadratu.

        Moneta jest w tym momencie jeszcze niewidoczna (place_forget), więc
        zrzut pokazuje czyste tło areny, a nie własne płótno.
        """
        mod = _pil_image()
        if mod is None:
            return None
        try:
            from PIL import ImageGrab
            shot = ImageGrab.grab(
                bbox=(screen_x, screen_y, screen_x + self.SIZE, screen_y + self.SIZE)
            )
            return shot.convert("RGBA")
        except Exception:  # noqa: BLE001 - brak podglądu ekranu
            return None

    # --- pozycja ---

    def place(self, **kwargs) -> None:  # type: ignore[override]
        """Pozycja w arenach: najpierw tło spod monety, potem gotowe klatki."""
        try:
            x = int(kwargs.get("x", 0) or 0)
            y = int(kwargs.get("y", 0) or 0)
        except (TypeError, ValueError):
            x = y = 0
        self.place_forget()
        try:
            screen_x = self.master.winfo_rootx() + x
            screen_y = self.master.winfo_rooty() + y
        except tk.TclError:  # pragma: no cover - okno zniknęło
            return
        backdrop = self._grab_backdrop(screen_x, screen_y)
        if backdrop is None:
            mod = _pil_image()
            if mod is None:
                return
            backdrop = mod.new("RGBA", (self.SIZE, self.SIZE), (10, 18, 32, 255))
        if not self._build(backdrop):
            return
        try:
            self.place_configure(x=x, y=y)
            self.lift()
        except tk.TclError:  # pragma: no cover
            return
        self._show_frame(0)

    def place_forget(self) -> None:  # type: ignore[override]
        self._item = None
        self._keep = None
        try:
            super().place_forget()
            self.delete("all")
        except tk.TclError:  # pragma: no cover
            pass

    # --- animacja ---

    def _show_frame(self, index: int) -> None:
        if not self._frames:
            return
        photo = self._frames[index % len(self._frames)]
        try:
            if self._item is None:
                self._item = self.create_image(0, 0, image=photo, anchor="nw")
            else:
                self.itemconfigure(self._item, image=photo)
        except tk.TclError:  # pragma: no cover
            return
        self._keep = photo

    def start(self) -> None:
        """Początek życia: świeży rysunek i jeden wpis w zegarze."""
        self.stop()
        if not self.winfo_exists() or not self._frames:
            return
        self._phase = 0.0
        self._frame = 0
        self._show_frame(0)
        anim = self._anim
        if anim is None:
            return
        anim.track(self._key, self._step, every_ms=33, owner=self, tag="golden")

    def _step(self, dt: float) -> bool:
        if not self.winfo_exists():
            return False
        self._phase += 0.16 * min(3.0, max(0.2, dt / 0.033))
        self._frame = int(self._phase * 6.0) % max(1, len(self._frames))
        self._show_frame(self._frame)
        return True

    def stop(self) -> None:
        """Koniec życia: wpis w zegarze znika, po monecie nie zostaje nic."""
        if self._anim is not None:
            self._anim.stop(self._key)
        self._item = None
        self._keep = None
        try:
            self.delete("all")
        except tk.TclError:  # pragma: no cover - okno już zamknięte
            pass
