"""Szum wartościowy i fbm dla generatorów kosmosu (tylko przy wypiekaniu assetów).

Kopia funkcji z mockupów: gra ich nie potrzebuje — dostaje gotowe PNG.
"""

from __future__ import annotations

import numpy as np


def _smooth(t: np.ndarray) -> np.ndarray:
    return t * t * (3.0 - 2.0 * t)


def value_noise(h: int, w: int, gy: int, gx: int, rng: np.random.Generator) -> np.ndarray:
    """Szum wartościowy zawijany w poziomie (tekstura sfery nie ma szwu)."""
    grid = rng.random((gy + 1, gx + 1), dtype=np.float32)
    ys = np.linspace(0, gy, h, endpoint=False, dtype=np.float32)
    xs = np.linspace(0, gx, w, endpoint=False, dtype=np.float32)
    y0 = np.floor(ys).astype(np.int32)
    x0 = np.floor(xs).astype(np.int32)
    ty = _smooth(ys - y0)[:, None]
    tx = _smooth(xs - x0)[None, :]
    y1 = np.minimum(y0 + 1, gy)
    x1 = np.mod(x0 + 1, gx)
    c00 = grid[np.ix_(y0, x0)]
    c01 = grid[np.ix_(y0, x1)]
    c10 = grid[np.ix_(y1, x0)]
    c11 = grid[np.ix_(y1, x1)]
    top = c00 * (1 - tx) + c01 * tx
    bottom = c10 * (1 - tx) + c11 * tx
    return top * (1 - ty) + bottom * ty


def fbm(h: int, w: int, seed: int, octaves: int = 6, base: int = 4,
        persistence: float = 0.5, ridged: bool = False) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    norm = 0.0
    amp = 1.0
    for index in range(octaves):
        gy = base * (2 ** index)
        gx = max(2, gy * 2)
        layer = value_noise(h, w, gy, gx, rng)
        if ridged:
            layer = 1.0 - np.abs(layer * 2.0 - 1.0)
        acc += layer * amp
        norm += amp
        amp *= persistence
    acc /= max(norm, 1e-6)
    return np.clip(acc, 0.0, 1.0)
