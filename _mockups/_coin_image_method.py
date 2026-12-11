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
