# Kredyty graficzne

Tekstury ciał Układu Słonecznego (Ziemia, Księżyc, Mars, Saturn) pochodzą
z zestawu **Solar System Scope** — <https://www.solarsystemscope.com/textures/> —
udostępnionego na licencji **Creative Commons Attribution 4.0 (CC BY 4.0)**.
Mapy bazują na danych i zdjęciach NASA (Blue Marble, misje Apollo i sondy
księżycowe, Mars Global Surveyor / Mars Reconnaissance Orbiter, Cassini).

Mapy 8K użyte do wypieczenia grafik leżą w `_mockups/source/` (katalog roboczy,
nie jest częścią buildu gry; można go wskazać zmienną `AURUMFALL_MAPS`).
Do gry trafiają wyłącznie gotowe pliki z `assets/`:

* `planet_{świat}.png` — miniatura, baner, karta zakupu,
* `space_hero_{świat}.png` — cinematic zakupu i animacja podróży,
* `bg_*`, `art_*` — tła światów i pasek banera.

Wszystko wypieka `python tools/make_assets.py` (moduły w `tools/spacegen/`).
Pozostałe światy (Galaktyka, Mgławica, Kwazar, Pustka, Osobliwość, Sen,
Aurumfall) są renderowane proceduralnie — bez tekstur zewnętrznych.

## Saturn — mapy i pierścienie

Saturn powstaje z mapy `saturn.jpg` z tego samego zestawu (Solar System Scope,
CC BY 4.0, opracowana na zdjęciach misji Cassini). Pasma, cień planety na
obręczy i pierścienie (profil `saturn_ring.png`, przerwa Cassiniego) liczy
`tools/spacegen/real.py`.

Ze zdjęcia `_mockups/source/saturn_photo.jpg` zrezygnowano: miało czarny klin
na tarczy i zdublowany łuk pierścienia, więc po powiększeniu do kadru
cinematicu wyglądało jak błąd. Plik zostaje tylko w katalogu roboczym.
