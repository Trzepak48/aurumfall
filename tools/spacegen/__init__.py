"""Wypiek grafik światów Aurumfall (build-time only).

`hero(world, size)` zwraca gotową grafikę świata w RGBA — tę samą, którą gra
wczytuje jako `assets/planet_{world}.png` (miniatury, banery, karta zakupu)
oraz w większej rozdzielczości jako `assets/space_hero_{world}.png`
(cinematic zakupu i animacja podróży).

Model zależy od świata: prawdziwe mapy 8K dla Układu Słonecznego, pola gęstości
dla galaktyki i kwazara, własne shadery dla Pustki, Osobliwości, Snu,
Aurumfallu i Mgławicy. Nic z tego nie trafia do runtime gry — tylko PNG.
"""

from __future__ import annotations

from PIL import Image

from . import fantasy, galaxy, nebula as nebula_module, real

WORLDS = ("earth", "moon", "mars", "saturn", "galaxy",
          "nebula", "quasar", "void", "singularity", "dream", "aurum")

_SPIN = ("earth", "moon", "mars")


def hero(world: str, size: int = 448, spin: float = 0.0) -> Image.Image:
    """Grafika świata w RGBA (kwadrat, obiekt wyśrodkowany, kanał alfa)."""
    if world == "earth":
        return real.earth(size, spin=spin)
    if world == "moon":
        return real.moon(size, spin=spin)
    if world == "mars":
        return real.mars(size, spin=spin)
    if world == "saturn":
        return real.saturn(size)
    if world == "galaxy":
        return galaxy.galaxy(size)
    if world == "nebula":
        return nebula_module.nebula(size)
    if world == "quasar":
        return fantasy.quasar(size)
    if world == "void":
        return fantasy.void(size)
    if world == "singularity":
        return fantasy.singularity(size)
    if world == "dream":
        return fantasy.dream(size)
    if world == "aurum":
        return fantasy.aurum(size)
    raise KeyError(world)


def spins(world: str) -> bool:
    """Czy świat ma obrót (klatki do animacji obrotu w grze)."""
    return world in _SPIN
