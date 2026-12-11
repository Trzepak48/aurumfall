"""Rozbicie kosztu klatki na etapy + koszt PhotoImage w różnych rozmiarach."""
import pathlib
import sys
import time
import tkinter as tk

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import main  # noqa: E402
import ui_cinematic as C  # noqa: E402
from PIL import Image, ImageTk  # noqa: E402

root = tk.Tk()
root.geometry("1920x1080+0+0")
root.update()
stage = main.CelebrationStage(root)
stage.prepare()
stage.reveal()
root.update()

shot = C.WorldReveal(stage, None, assets=ROOT / "assets", world_id="earth",
                     accent="#4e8ae8", title="Test", subtitle="Opis testowy.",
                     chip="dochód ×7")

# --- 1. PhotoImage w trzech rozmiarach ---
for size in ((960, 540), (1280, 720), (1600, 900), (1920, 1080)):
    frame = Image.new("RGBA", size, (10, 12, 20, 255))
    t0 = time.perf_counter()
    for _ in range(5):
        photo = ImageTk.PhotoImage(frame, master=root)
    t1 = time.perf_counter()
    print(f"PhotoImage {size[0]}x{size[1]}: {(t1 - t0) / 5 * 1000:.1f} ms")

# --- 2. Etapy renderu ---
print("\n--- etapy ---")
t0 = time.perf_counter()
bg = shot._background_image.copy()
t1 = time.perf_counter()
print(f"tlo copy: {(t1 - t0) * 1000:.1f} ms")

t0 = time.perf_counter()
par = shot._parallax(0.5, 0.3, 0.5)
t1 = time.perf_counter()
print(f"parallax: {(t1 - t0) * 1000:.1f} ms")

hero_px = shot._hero_span(shot.height_px * 0.66, 0.74)
t0 = time.perf_counter()
hero = shot._hero(int(hero_px * 0.9))
t1 = time.perf_counter()
print(f"hero resize: {(t1 - t0) * 1000:.1f} ms  ({hero.size if hero else None})")

frame = shot._background_image.copy()
t0 = time.perf_counter()
frame.paste(hero, (300, 100), hero)
t1 = time.perf_counter()
print(f"hero paste: {(t1 - t0) * 1000:.1f} ms")

t0 = time.perf_counter()
rings = shot._ring_layer(0.5, hero_px * 0.62, 3)
t1 = time.perf_counter()
print(f"ring layer: {(t1 - t0) * 1000:.1f} ms")

t0 = time.perf_counter()
comp = Image.alpha_composite(frame, rings)
t1 = time.perf_counter()
print(f"alpha_composite: {(t1 - t0) * 1000:.1f} ms")

t0 = time.perf_counter()
fx = shot._fx_layer(0.5)
t1 = time.perf_counter()
print(f"fx layer: {(t1 - t0) * 1000:.1f} ms")

t0 = time.perf_counter()
comp2 = Image.alpha_composite(comp, fx)
t1 = time.perf_counter()
print(f"alpha_composite 2: {(t1 - t0) * 1000:.1f} ms")

t0 = time.perf_counter()
card = shot._text_card(3)
t1 = time.perf_counter()
print(f"text card (cache?): {(t1 - t0) * 1000:.1f} ms")

t0 = time.perf_counter()
big = comp2.resize((1920, 1080), Image.BILINEAR)
t1 = time.perf_counter()
print(f"resize 1920: {(t1 - t0) * 1000:.1f} ms")

t0 = time.perf_counter()
shot._render(0.55)
t1 = time.perf_counter()
print(f"\ncaly _render: {(t1 - t0) * 1000:.1f} ms")
shot.finish()
root.destroy()
