"""PROBE: zrzuty klatek cinematicu zakupu i podróży do oceny wyglądu."""

from __future__ import annotations

import sys
import time
import tkinter as tk
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
SHOTS = ROOT / "_mockups" / "shots"
SHOTS.mkdir(parents=True, exist_ok=True)

import ui_cinematic as C  # noqa: E402

W, H = 1200, 700


class Stage:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.window = tk.Toplevel(root)
        self.window.geometry(f"{W}x{H}+60+60")
        self.window.overrideredirect(True)
        self.window.configure(bg="#04050a")
        self.canvas = tk.Canvas(self.window, width=W, height=H, bg="#04050a",
                                highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.overlay = self.window
        self.size = (W, H)

    def prepare(self) -> bool:
        return True

    def reveal(self) -> None:
        self.window.update_idletasks()
        self.window.update()

    def hide(self) -> None:
        pass


def grab(stage: Stage, path: Path) -> None:
    from PIL import ImageGrab

    stage.window.update_idletasks()
    stage.window.update()
    x = stage.window.winfo_rootx()
    y = stage.window.winfo_rooty()
    image = ImageGrab.grab(bbox=(x, y, x + W, y + H))
    image.save(path)
    print("->", path.name, image.size)


root = tk.Tk()
root.withdraw()
stage = Stage(root)
root.update()

for world, hero_accent, times in (("earth", "#f5c542", (0.25, 0.55, 0.92)),
                                  ("aurum", "#f5c542", (0.55,)),
                                  ("quasar", "#cfe4ff", (0.55,))):
    shot = C.WorldReveal(stage, None, assets=ROOT / "assets", world_id=world,
                         accent=hero_accent, title=world.title(),
                         subtitle="Krótki opis świata w jednej linii.",
                         chip="dochód ×7")
    for t in times:
        shot._render(t)
        root.update()
        grab(stage, SHOTS / f"cine_{world}_{int(t * 100)}.png")
        time.sleep(0.05)
    shot.finish()

travel = C.WorldTravel(stage, None, assets=ROOT / "assets", world_id="saturn",
                       accent="#9fd0ff", source_accent="#4e8ae8", title="Saturn",
                       subtitle="", chip="")
travel._render(0.45)
root.update()
grab(stage, SHOTS / "cine_travel_45.png")
travel._render(0.85)
root.update()
grab(stage, SHOTS / "cine_travel_85.png")
travel.finish()

root.destroy()
print("done")
