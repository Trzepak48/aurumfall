"""Koszt pokazania klatki: PhotoImage, paste, itemconfigure i odrysowanie."""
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
canvas = stage.canvas

frame = Image.new("RGBA", (1920, 1080), (20, 26, 44, 255))
frame2 = frame.copy()
frame2.paste(Image.new("RGBA", (600, 600), (200, 160, 90, 255)), (400, 200))

item = canvas.create_image(0, 0, image=ImageTk.PhotoImage(frame, master=root),
                           anchor="nw")
root.update()

t0 = time.perf_counter()
for _ in range(10):
    photo = ImageTk.PhotoImage(frame2, master=root)
t1 = time.perf_counter()
print(f"PhotoImage: {(t1 - t0) / 10 * 1000:.1f} ms")

t0 = time.perf_counter()
for _ in range(10):
    canvas.itemconfigure(item, image=photo)
    root.update()
t1 = time.perf_counter()
print(f"itemconfigure+redraw: {(t1 - t0) / 10 * 1000:.1f} ms")

# paste do istniejącego PhotoImage
holder = ImageTk.PhotoImage(frame, master=root)
t0 = time.perf_counter()
for _ in range(10):
    holder.paste(frame2)
t1 = time.perf_counter()
print(f"photo.paste: {(t1 - t0) / 10 * 1000:.1f} ms")

# RGB zamiast RGBA
rgb = frame2.convert("RGB")
t0 = time.perf_counter()
for _ in range(10):
    photo_rgb = ImageTk.PhotoImage(rgb, master=root)
t1 = time.perf_counter()
print(f"PhotoImage RGB: {(t1 - t0) / 10 * 1000:.1f} ms")

root.destroy()
