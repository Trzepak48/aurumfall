"""Zrzuty z prawdziwego okna gry: karta świata, moneta, odkrycie, podróż."""

from __future__ import annotations

import sys
import time
import pathlib
import tempfile
import tkinter as tk

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import main  # noqa: E402
import ui_cinematic  # noqa: E402
from PIL import ImageGrab  # noqa: E402

OUT = ROOT / "_mockups" / "shots"


def pump(root: tk.Tk, seconds: float, step: float = 0.01) -> None:
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        root.update()
        time.sleep(step)


def grab(name: str) -> None:
    ImageGrab.grab().save(OUT / f"ui_{name}.png")
    print("->", name)


def make_app():
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="aurum_ui_"))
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
    return root, main.ClickerApp(root)


def main_() -> None:
    root, app = make_app()
    try:
        root.state("zoomed")
    except tk.TclError:
        pass
    pump(root, 1.0)
    app.state.coins = 1e30
    app.state.prestige = 999
    app.state.worlds = ["earth", "moon", "mars", "saturn"]
    app.state.world_id = "earth"

    # 1. zakładka światów (karty planet)
    try:
        app.show_tab("worlds")
    except Exception:
        pass
    pump(root, 0.5)
    grab("worlds")

    # 2. złota moneta
    print("spawn start", flush=True)
    app._spawn_golden()
    print("spawn done", flush=True)
    pump(root, 0.25)
    print("moneta:", app.golden_coin.geometry(), "widoczna:", app.golden_coin.winfo_viewable())
    grab("golden")

    # 3. odkrycie Saturna w 55% czasu
    shots = {"n": 0}
    original = ui_cinematic.WorldReveal._render

    def spy(self, t):
        original(self, t)
        shots["n"] += 1
        if t >= 0.55 and shots.get("done") != True:
            shots["done"] = True
            grab("reveal")
            print("reveal grab t=%.2f" % t)
    ui_cinematic.WorldReveal._render = spy

    app._hide_golden()
    app.state.worlds = ["earth", "moon", "mars"]
    app.select_world("saturn")
    pump(root, 1.2)
    pump(root, 3.0)

    original_travel = ui_cinematic.WorldTravel._render
    travel_shot = {"n": 0}

    def spy_travel(self, t):
        original_travel(self, t)
        travel_shot["n"] += 1
        if travel_shot["n"] == 10:
            grab("travel")
            print("travel grab t=%.2f" % t)
    ui_cinematic.WorldTravel._render = spy_travel

    app.state.worlds = ["earth", "moon", "mars", "saturn"]
    app.state.world_id = "mars"
    app.select_world("saturn")
    pump(root, 2.0)
    root.destroy()


if __name__ == "__main__":
    main_()
