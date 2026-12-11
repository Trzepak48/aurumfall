"""Pomiar wydajności: klatki, layout przy zmianie rozmiaru, płyta areny i tło.

Mierzy to, co naprawdę robi się w każdej klatce i przy zmianie rozmiaru okna:
zegar animacji, krok sceny (pył/paralaksa), monetę, rysowanie płyty areny oraz
przejście tapety między światami. Wynik: mediana i p95 czasu klatki oraz czas
poszczególnych operacji w milisekundach.

    python -u _mockups/_perf_probe.py [sekundy]
"""

from __future__ import annotations

import statistics
import sys
import tempfile
import time
import tkinter as tk
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import main  # noqa: E402
import ui_gfx  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="aurum_perf_"))
main.SAVE_FILE = TMP / "save.json"
main.LEGACY_SAVE_FILE = TMP / "legacy.json"
main.PROGRESS_FILE = TMP / "progress.json"
main.rotate_save_backup = lambda: None
main.save_state_async = lambda *a, **k: None
for attr in ("start_account_sync", "sync_account_async", "push_leaderboard"):
    if hasattr(main, attr):
        setattr(main, attr, lambda *a, **k: None)

seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 5.0

root = tk.Tk()
app = main.ClickerApp(root)
root.update()

# --- 1. klatki zegara animacji -------------------------------------------
gaps: list[float] = []
original_run_frame = app.animator._run_frame


def timed_run_frame() -> None:
    start = time.perf_counter()
    original_run_frame()
    gaps.append(time.perf_counter() - start)


app.animator._run_frame = timed_run_frame  # type: ignore[method-assign]

end = time.perf_counter() + seconds
while time.perf_counter() < end:
    root.update()
    time.sleep(0.002)

if gaps:
    gaps_ms = sorted(g * 1000 for g in gaps)
    p95 = gaps_ms[min(len(gaps_ms) - 1, int(len(gaps_ms) * 0.95))]
    print(
        f"klatki: {len(gaps_ms)} w {seconds:.1f} s "
        f"({len(gaps_ms) / seconds:.1f}/s), "
        f"mediana {statistics.median(gaps_ms):.2f} ms, p95 {p95:.2f} ms, "
        f"max {max(gaps_ms):.2f} ms"
    )

# --- 2. koszt pojedynczych kroków ----------------------------------------

def timeit(label: str, func, repeat: int = 20) -> float:
    func()  # rozgrzewka cache
    start = time.perf_counter()
    for _ in range(repeat):
        func()
    took = (time.perf_counter() - start) / repeat * 1000
    print(f"  {label:38s} {took:7.2f} ms")
    return took


print("kroki pojedyncze:")
timeit("scena (pył + paralaksa + planeta)", lambda: app._scene_step(0.033))
timeit("moneta _step", lambda: app.coin._step(0.016), repeat=40)
timeit("tapeta: przesunięcie", lambda: app._drift_background(15))
def banner_cold() -> None:
    app._banner_geom = None
    app._paint_banner(430, 120)


def plate_cold() -> None:
    app._arena_plate_size = None
    app._paint_arena_plate(450, 800)


timeit("baner: gradient (bez cache)", banner_cold, repeat=5)
timeit("płyta areny 450x800 (bez cache)", plate_cold, repeat=4)
timeit("refresh()", app.refresh, repeat=20)
timeit("_tick_step", lambda: app._tick_step(0.033), repeat=10)
timeit("_tint_arena", app._tint_arena, repeat=10)

# --- 3. zmiana rozmiaru okna (jak przeciąganie krawędzi) ------------------
sizes = [(1200 + i * 12, 760 + i * 8) for i in range(20)]
start = time.perf_counter()
for width, height in sizes:
    app._size = (0, 0)
    app._canvas_w = width
    app._canvas_h = height
    app._layout(None)
    root.update()
resize_ms = (time.perf_counter() - start) / len(sizes) * 1000
print(f"layout na nowy rozmiar: {resize_ms:.2f} ms/raz (bez realnej zmiany okna)")

# seria <Configure> jak przy przeciąganiu krawędzi: ile razy policzy się układ?
app._size = (0, 0)
app._layout()
runs = [0]
original_layout = app._layout


def counted(event=None) -> None:
    runs[0] += 1
    original_layout(event)


app._layout = counted  # type: ignore[method-assign]
start = time.perf_counter()
for _ in range(30):
    app._on_configure(type("E", (), {"widget": root})())
    root.update()
    time.sleep(0.004)
pump_end = time.perf_counter() + 0.2
while time.perf_counter() < pump_end:
    root.update()
app._layout = original_layout  # type: ignore[method-assign]
print(
    f"30 zdarzeń rozmiaru: {runs[0]} przeliczenie(a) układu "
    f"w {time.perf_counter() - start:.2f} s"
)

# --- 4. przejścia tapety między światami ---------------------------------
worlds = [w.id for w in main.WORLDS][:6]
start = time.perf_counter()
for world_id in worlds:
    app._apply_world_background(world_id)
switch_ms = (time.perf_counter() - start) / max(1, len(worlds)) * 1000
print(f"tapeta nowego świata: {switch_ms:.2f} ms/raz")

print(f"cache grafik: {ui_gfx.cache_size()}")
root.destroy()
