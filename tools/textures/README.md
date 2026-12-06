# Tekstury planet

Źródło: [Solar System Scope — Textures](https://www.solarsystemscope.com/textures/),
licencja [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Mapy oparte na danych NASA.

| Plik | Zastosowanie |
| --- | --- |
| `2k_earth_daymap.jpg` | albedo Ziemi (Blue Marble) |
| `2k_earth_clouds.jpg` | warstwa chmur (kanał alfa z jasności) |
| `2k_earth_nightmap.jpg` | światła miast po nocnej stronie |
| `2k_earth_specular_map.tif` | maska odbicia słońca na oceanach |
| `2k_moon.jpg` | albedo Księżyca (near side) |
| `2k_mars.jpg` | albedo Marsa |
| `2k_saturn.jpg` | pasma atmosfery Saturna |
| `2k_saturn_ring_alpha.png` | profil pierścieni (kolor + krycie) |

Pliki są używane wyłącznie przez generator `tools/make_assets.py`; nie trafiają
do wydania gry — do `assets/` trafiają gotowe, oświetlone planety.
