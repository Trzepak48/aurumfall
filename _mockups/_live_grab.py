"""Zrzuty z prawdziwego okna gry: podroz i zlota moneta.

Uruchamiane z katalogu projektu: py -3 _mockups/_live_grab.py
Zapisuje _mockups/shots/live_*.png (pelny ekran, zeby widac bylo polozenie nakladki).
"""

from __future__ import annotations

import sys
import time
import pathlib
import tempfile
import tkinter as tk

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import main  # noqa: E402

try:  # pragma: no cover - narzedzie pomocnicze
    from PIL import ImageGrab
except Exception:  # noqa: BLE001
    ImageGrab = None

OUT = ROOT / "_mockups" / "shots"
OUT.mkdir(parents=True, exist_ok=True)


def pump(root: tk.Tk, seconds: float) -> None:
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        root.update()
        time.sleep(0.01)


def grab(name: str) -> None:
    if ImageGrab is None:
        print("brak PIL.ImageGrab")
        return
    path = OUT / f"live_{name}.png"
    ImageGrab.grab().save(path)
    print("->", path.name)


def make_app() -> tuple[tk.Tk, "main.ClickerApp"]:
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="aurum_live_"))
    main.SAVE_FILE = tmp / "save.json"
    main.PROGRESS_FILE = tmp / "progress.json"
    main.rotate_save_backup = lambda: None
    main.account_push = lambda *a, **k: {"stored": 1, "rev": 1}
    main.account_pull = lambda *a, **k: {}
    main.fetch_update_info = lambda *a, **k: {}
    main.pick_update_info = lambda *a, **k: ({}, "", "")
    main.post_report = lambda *a, **k: None

    class DummyAudio:
        def __init__(self, *a, **k):
            pass

        def __getattr__(self, name):
            return lambda *a, **k: None

    main.Audio = DummyAudio
    main.ClickerApp._send_report = lambda self, *a, **k: None
    root = tk.Tk()
    app = main.ClickerApp(root)
    return root, app


def main_() -> None:
    root, app = make_app()
    try:
        root.state("zoomed")
    except tk.TclError:
        pass
    pump(root, 1.0)
    print("root:", root.winfo_width(), root.winfo_height(),
          "@", root.winfo_rootx(), root.winfo_rooty(),
          "screen:", root.winfo_screenwidth(), root.winfo_screenheight())

    # --- zlota moneta ---
    app.state.coins = 1e12
    app._spawn_golden()
    root.update()
    grab("coin")

    # --- podroz: posiadany swiat -> inny ---
    app._hide_golden()
    app.state.coins = 1e30
    app.state.prestige = 999
    app.state.worlds = ["earth", "mars", "saturn"]
    app.state.world_id = "earth"
    pump(root, 0.2)
    # zrzut w trakcie animacji: klatka liczona jest w _render
    import ui_cinematic
    shots = {"n": 0}

    def wrap(cls, name, at):
        original = cls._render

        def spy(self, t):
            original(self, t)
            shots["n"] += 1
            if shots["n"] == at:
                grab(name)
                print("grab przy t=%.2f" % t, "window", self.window, self.height,
                      "render", self.width_px, self.height_px)
        cls._render = spy

    wrap(ui_cinematic.WorldTravel, "travel", 8)
    app.select_world("saturn")
    pump(root, 2.0)
    root.destroy()


if __name__ == "__main__":
    main_()
