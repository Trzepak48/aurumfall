"""Zrzuty stanu końcowego: karty, odkrycie, podróż (start + cel), arena."""
import pathlib
import sys
import tempfile
import time
import tkinter as tk

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import main  # noqa: E402
import ui_cinematic  # noqa: E402
from PIL import ImageGrab  # noqa: E402

OUT = ROOT / "_mockups" / "shots"

tmp = pathlib.Path(tempfile.mkdtemp(prefix="aurum_final_"))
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


def pump(root, seconds, step=0.01):
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        root.update()
        time.sleep(step)


def grab(name):
    ImageGrab.grab().save(OUT / f"f_{name}.png")
    print("->", name, flush=True)


root = tk.Tk()
try:
    root.state("zoomed")
except tk.TclError:
    pass
app = main.ClickerApp(root)
pump(root, 1.2)
app.state.coins = 1e30
app.state.prestige = 999
app.state.worlds = ["earth", "moon", "mars", "saturn", "galaxy", "nebula",
                    "quasar", "void", "singularity", "dream"]
app.state.world_id = "earth"

app._select_tab("worlds")
pump(root, 0.8)
grab("worlds")

# odkrycie Pustki (świat jeszcze nie kupiony)
shots = {"n": 0}
original = ui_cinematic.WorldReveal._render


def spy(self, t):
    original(self, t)
    if t >= 0.66 and shots["n"] == 0:
        shots["n"] = 1
        grab("reveal_void")


ui_cinematic.WorldReveal._render = spy
void_world = next(w for w in main.WORLDS if w.id == "void")
app._reveal_world(void_world)
pump(root, 1.2)
pump(root, 4.2)
ui_cinematic.WorldReveal._render = original

# podróż: Ziemia -> Saturn, dwie klatki
travel_shots = {"n": 0}
original_travel = ui_cinematic.WorldTravel._render


def spy_travel(self, t):
    original_travel(self, t)
    if t >= 0.22 and travel_shots["n"] == 0:
        travel_shots["n"] = 1
        grab("travel_leave")
    if t >= 0.62 and travel_shots["n"] == 1:
        travel_shots["n"] = 2
        grab("travel_arrive")


ui_cinematic.WorldTravel._render = spy_travel
app.state.worlds = ["earth", "moon", "mars", "saturn", "galaxy", "nebula",
                    "quasar", "void", "singularity", "dream", "aurum"]
app.state.world_id = "earth"
app.select_world("saturn")
pump(root, 2.6)
ui_cinematic.WorldTravel._render = original_travel

# arena Aurumfallu (baner + tło + moneta)
app.state.world_id = "aurum"
app.state.coins = 1e24
app._rebuild_ui()
pump(root, 1.6)
grab("arena_aurum")
root.destroy()
print("gotowe", flush=True)
