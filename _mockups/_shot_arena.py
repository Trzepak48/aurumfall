"""Zrzut areny dla wybranego świata (tło + baner + moneta)."""
import sys, pathlib, tempfile, time, tkinter as tk

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import main  # noqa: E402
from PIL import ImageGrab  # noqa: E402

WORLD = sys.argv[1] if len(sys.argv) > 1 else "aurum"
tmp = pathlib.Path(tempfile.mkdtemp(prefix="aurum_a_"))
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
end = time.time() + 1.0
while time.time() < end:
    root.update()
    time.sleep(0.01)
app.state.coins = 1e12
app.state.prestige = 999
app.state.worlds = ["earth", "moon", "mars", "saturn", "galaxy", "nebula", "quasar",
                    "void", "singularity", "dream", "aurum"]
app.state.world_id = WORLD
app._rebuild_ui()
end = time.time() + 1.6
while time.time() < end:
    root.update()
    time.sleep(0.01)
ImageGrab.grab().save(ROOT / "_mockups" / "shots" / f"ui_arena_{WORLD}.png")
print("->", WORLD)
root.destroy()
