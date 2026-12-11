"""Pomiar realnych klatek i widoczności monety w trybie Galaxy.

Klatki liczone są z rzeczywistego zegara animacji (nie z czasu trwania kroków),
więc pokazują realne FPS łącznie z odrysowaniem okna. Dodatkowo sprawdza, czy
po wejściu w świat Galaxy moneta nadal jest widoczna i ma sensowny rozmiar.

    python -u _mockups/_fps_probe.py
"""

from __future__ import annotations

import sys
import tempfile
import time
import tkinter as tk
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import main  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="aurum_fps_"))
main.SAVE_FILE = TMP / "save.json"
main.LEGACY_SAVE_FILE = TMP / "legacy.json"
main.PROGRESS_FILE = TMP / "progress.json"
main.rotate_save_backup = lambda: None
main.save_state_async = lambda *a, **k: None
for attr in ("start_account_sync", "sync_account_async", "push_leaderboard"):
    if hasattr(main, attr):
        setattr(main, attr, lambda *a, **k: None)

failures: list[str] = []


def check(ok: bool, label: str, detail: str = "") -> None:
    print(("OK   " if ok else "BLAD ") + label + (f" [{detail}]" if detail else ""))
    if not ok:
        failures.append(label)


root = tk.Tk()
app = main.ClickerApp(root)
app.state.coins = 2_500_000_000.0
root.update()

stamps: list[float] = []
_run = app.animator._run_frame


def timed() -> None:
    stamps.append(time.perf_counter())
    _run()


app.animator._run_frame = timed  # type: ignore[method-assign]


def measure(label: str, seconds: float) -> float:
    stamps.clear()
    started = time.perf_counter()
    end = started + seconds
    while time.perf_counter() < end:
        root.update()
        time.sleep(0.001)
    elapsed = time.perf_counter() - started
    fps = len(stamps) / max(elapsed, 1e-6)
    gaps = [(b - a) * 1000 for a, b in zip(stamps, stamps[1:])]
    worst = max(gaps) if gaps else 0.0
    print(f"  {label:34s} {fps:6.1f} FPS   najdłuższa przerwa {worst:6.1f} ms")
    return fps


print("klatki:")
idle = measure("bezczynność", 3.0)
check(idle >= 45, "bezczynność trzyma płynność", f"{idle:.0f} FPS")

app._celebrate_world(main.WORLDS[1])
celebrate = measure("celebracja świata (nakładka)", 1.6)
check(celebrate >= 20, "celebracja nie zamraża gry", f"{celebrate:.0f} FPS")
app._celebration = None

# --- tryb Galaxy: moneta musi zostać widoczna -----------------------------
world = next((w for w in main.WORLDS if w.id == "galaxy"), None)
check(world is not None, "świat Galaxy istnieje")
if world is not None:
    app.state.world_id = world.id
    for other in main.WORLDS[: main.WORLDS.index(world) + 1]:
        if other.id not in app.state.worlds:
            app.state.worlds.append(other.id)
    app._apply_world_background(world.id)
    app.coin.set_world(world)
    app.refresh()
    root.update()
    app._size = (0, 0)
    app._layout()
    root.update()
    side = int(str(app.coin.cget("width")) or 0)
    mapped = bool(app.coin.winfo_ismapped())
    arena = app._arena
    print(
        f"  moneta w Galaxy: bok {side} px, widoczna {mapped}, "
        f"arena {arena.winfo_width()}x{arena.winfo_height()}, "
        f"potrzebuje {arena.winfo_reqheight()} px"
    )
    check(mapped and side >= 88, "moneta widoczna w trybie Galaxy", f"{side} px")
    check(
        arena.winfo_reqheight() <= arena.winfo_height() + 2,
        "arena mieści się w panelu",
        f"{arena.winfo_reqheight()} ≤ {arena.winfo_height()}",
    )
    from PIL import ImageGrab

    x, y = root.winfo_rootx(), root.winfo_rooty()
    img = ImageGrab.grab(
        bbox=(x, y, x + root.winfo_width(), y + root.winfo_height()), all_screens=True
    )
    img.save(ROOT / "_mockups" / "shots" / "galaxy_mode.png")
    print("  -> _mockups/shots/galaxy_mode.png")

# --- Galaxy na małych oknach: moneta musi przeżyć zmianę rozmiaru ---------
root.attributes("-fullscreen", False)
root.update()
for width, height, scale in ((1366, 768, 100), (1366, 768, 80), (880, 700, 80)):
    if int(round(main.UI_SCALE * 100)) != scale:
        app._set_ui_scale(scale)
        root.update()
    root.geometry(f"{width}x{height}")
    root.update()
    app._size = (0, 0)
    app._layout()
    app.refresh()
    root.update()
    side = int(str(app.coin.cget("width")) or 0)
    arena = app._arena
    tag = f"Galaxy {width}x{height}@{scale}%"
    check(
        app.coin.winfo_ismapped() and side >= 88,
        f"{tag}: moneta widoczna",
        f"{side} px",
    )
    check(
        arena.winfo_reqheight() <= arena.winfo_height() + 2,
        f"{tag}: arena mieści się w panelu",
        f"{arena.winfo_reqheight()} ≤ {arena.winfo_height()}",
    )
    if width == 1366 and scale == 80:
        from PIL import ImageGrab

        x, y = root.winfo_rootx(), root.winfo_rooty()
        img = ImageGrab.grab(
            bbox=(x, y, x + root.winfo_width(), y + root.winfo_height()),
            all_screens=True,
        )
        img.save(ROOT / "_mockups" / "shots" / "galaxy_1366x768_80.png")
        print("  -> _mockups/shots/galaxy_1366x768_80.png")

root.destroy()
print("\nWYNIK:", "OK" if not failures else f"BLEDY ({len(failures)}): {failures}")
sys.exit(0 if not failures else 1)
