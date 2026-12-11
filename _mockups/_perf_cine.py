"""Pomiar klatki cinematyku po przebudowie na elementy płótna."""
import pathlib
import statistics
import sys
import time
import tkinter as tk

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import main  # noqa: E402
import ui_cinematic as C  # noqa: E402

root = tk.Tk()
root.geometry("1920x1080+0+0")
root.update()
stage = main.CelebrationStage(root)
world = sys.argv[1] if len(sys.argv) > 1 else "earth"
source = sys.argv[2] if len(sys.argv) > 2 else "mars"

for cls, kwargs in (
    (C.WorldReveal, dict(assets=ROOT / "assets", world_id=world, accent="#ecc060",
                         title="Test", subtitle="Opis testowy.", chip="dochód ×7")),
    (C.WorldTravel, dict(assets=ROOT / "assets", world_id=world, accent="#f5c542",
                         source_accent="#4e8ae8", source_id=source, title=world.title(),
                         subtitle="", chip="")),
):
    t0 = time.perf_counter()
    shot = cls(stage, None, **kwargs)
    build = (time.perf_counter() - t0) * 1000
    if shot._closed:
        print(f"{cls.__name__}: scena zamknieta od razu")
        continue
    frames = []
    for i in range(24):
        t0 = time.perf_counter()
        shot._render(min(0.99, i / 24))
        root.update()
        frames.append((time.perf_counter() - t0) * 1000)
    mean = statistics.mean(frames)
    print(f"{cls.__name__:12s} start: {build:5.0f} ms  klatka: {mean:5.1f} ms "
          f"({1000 / mean:4.1f} fps)  max: {max(frames):5.1f} ms")
    shot.finish()

root.destroy()
