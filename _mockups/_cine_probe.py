"""PROBE: cinematic zakupu i podróży — buduje scenę i przelicza klatki bez pokazywania okna."""

from __future__ import annotations

import sys
import tkinter as tk
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import ui_cinematic as C  # noqa: E402


class FakeStage:
    def __init__(self, root: tk.Tk, size=(1000, 640)):
        self.root = root
        self.window = tk.Toplevel(root)
        self.window.withdraw()
        self.canvas = tk.Canvas(self.window, width=size[0], height=size[1],
                                bg="#04050a", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.overlay = self.window
        self.size = size
        self.hidden = False

    def prepare(self) -> bool:
        return True

    def reveal(self) -> None:
        pass

    def hide(self) -> None:
        self.hidden = True


root = tk.Tk()
root.withdraw()
stage = FakeStage(root)

fails = []
for world in C.REVEAL_TIME:
    shot = C.WorldReveal(
        stage, None, assets=ROOT / "assets", world_id=world,
        accent="#9fd0ff", title=world.title(),
        subtitle="Opis świata w jednej linii.", chip="dochód ×7",
    )
    if shot._closed:
        fails.append(f"reveal {world}: closed at build")
        continue
    frames = len(stage.canvas.find_all())
    for index in range(45):
        shot._animate(index / 44)
        root.update_idletasks()
    shot.finish()
    left = len(stage.canvas.find_all())
    print(f"reveal {world:12s} hero={len(shot._hero):2d} items={frames:3d} left={left}")

for source, target in (("earth", "saturn"), ("void", "aurum"), ("galaxy", "dream")):
    shot = C.WorldTravel(
        stage, None, assets=ROOT / "assets", world_id=target,
        accent="#f5c542", source_accent="#4e8ae8", title=target.title(),
        subtitle="Podróż", chip="",
    )
    if shot._closed:
        fails.append(f"travel {source}->{target}: closed at build")
        continue
    for index in range(30):
        shot._animate(index / 29)
        root.update_idletasks()
    shot.finish()
    print(f"travel {source:8s}->{target:9s} left={len(stage.canvas.find_all())}")

root.destroy()
print("FAILS:", fails or "none")
