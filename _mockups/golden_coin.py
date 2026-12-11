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
            self.attributes("-alpha", 0.0)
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
        size = self.SIZE * scale
        image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        centre = size / 2.0
        radius = size * 0.305

        def disc(r: float, dx: float = 0.0, dy: float = 0.0):
            return [centre + dx - r, centre + dy - r, centre + dx + r, centre + dy + r]

        # poświata: miękkie kręgi, bez widocznej krawędzi kwadratu
        for step in range(24, 0, -1):
            ratio = step / 24.0
            glow = radius * (1.05 + 0.55 * ratio)
            alpha = int(52 * (1.0 - ratio) ** 2.4)
            if alpha <= 0:
                continue
            draw.ellipse(disc(glow), fill=(255, 198, 92, alpha))

        # cień pod monetą: ciemny, rozmyty owal pod krążkiem
        shadow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        ImageDraw.Draw(shadow).ellipse(
            [centre - radius * 0.94, centre + radius * 0.42,
             centre + radius * 0.94, centre + radius * 1.34],
            fill=(0, 0, 0, 96),
        )
        shadow = shadow.filter(ImageFilter.GaussianBlur(radius * 0.16))
        image.alpha_composite(shadow)

        # metal: pierścienie od brzegu do środka, światło z lewej-góry
        light_x, light_y = -0.30, -0.34
        for step in range(self.STEPS, 0, -1):
            t = step / self.STEPS
            r = radius * t
            depth = 1.0 - t
            dx = light_x * radius * 0.24 * depth
            dy = light_y * radius * 0.24 * depth
            draw.ellipse(disc(r, dx, dy), fill=self._ramp(t) + (255,))

        # refleks: rozjaśniona górna-lewa część krążka
        sheen = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        ImageDraw.Draw(sheen).ellipse(
            [centre - radius * 0.86, centre - radius * 0.96,
             centre + radius * 0.28, centre - radius * 0.10],
            fill=(255, 246, 208, 70),
        )
        sheen = sheen.filter(ImageFilter.GaussianBlur(radius * 0.16))
        image.alpha_composite(sheen)

        # rant i wytłoczony okrąg
        draw.ellipse(disc(radius), outline=(70, 48, 6, 255), width=max(2, scale))
        draw.ellipse(disc(radius * 0.955), outline=(255, 232, 158, 150),
                     width=max(1, scale // 2))
        draw.ellipse(disc(radius * 0.70), outline=(126, 88, 16, 190),
                     width=max(1, scale // 2))
        draw.ellipse(disc(radius * 0.665), outline=(255, 226, 148, 110),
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
        glint = radius * 0.16 * (0.75 + 0.25 * math.sin(phase * 2.0))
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
        return image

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
            self.lift()
            self.attributes("-alpha", 1.0)
        except tk.TclError:  # pragma: no cover
            pass

    def place_forget(self) -> None:  # type: ignore[override]
        self._shown = False
        try:
            self.attributes("-alpha", 0.0)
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
