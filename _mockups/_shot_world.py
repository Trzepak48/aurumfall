"""Zrzuty jednego świata: karta, odkrycie i podróż (1920x1080)."""
import sys, pathlib, time, tkinter as tk

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import main  # noqa: E402
import ui_cinematic  # noqa: E402
from PIL import ImageGrab  # noqa: E402

WORLD = sys.argv[1] if len(sys.argv) > 1 else "aurum"
OUT = ROOT / "_mockups" / "shots"


def pump(root, seconds, step=0.01):
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        root.update()
        time.sleep(step)


def grab(name):
    ImageGrab.grab().save(OUT / f"ui_{name}.png")
    print("->", name)


tmp = pathlib.Path(__import__("tempfile").mkdtemp(prefix="aurum_w_"))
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
try:
    root.state("zoomed")
except tk.TclError:
    pass
app = main.ClickerApp(root)
pump(root, 1.0)
app.state.coins = 1e30
app.state.prestige = 999
app.state.worlds = ["earth", "moon", "mars", "saturn", "galaxy", "nebula", "quasar",
                    "void", "singularity", "dream"]
app.state.world_id = "earth"

app._select_tab("worlds")
pump(root, 0.7)
grab(f"worlds_{WORLD}")

shots = {"done": False}
original = ui_cinematic.WorldReveal._render


def spy(self, t):
    original(self, t)
    if t >= 0.62 and not shots["done"]:
        shots["done"] = True
        grab(f"reveal_{WORLD}")
        print("reveal t=%.2f" % t)


ui_cinematic.WorldReveal._render = spy
app.select_world(WORLD)
pump(root, 1.4)
pump(root, 4.0)
root.destroy()
print("gotowe")
