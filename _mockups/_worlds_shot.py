"""Zrzut karty światów (1920x1080) do oceny kadrów i planety Saturn."""
import pathlib, sys, tempfile, time, tkinter as tk

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import main  # noqa: E402

tmp = pathlib.Path(tempfile.mkdtemp())
main.SAVE_FILE = tmp / "s.json"
main.PROGRESS_FILE = tmp / "p.json"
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
root = tk.Tk()
root.state("zoomed")
app = main.ClickerApp(root)
for _ in range(60):
    root.update()
    time.sleep(0.01)
app.state.coins = 1e30
app.state.prestige = 999
app.state.worlds = ["earth", "moon", "mars", "saturn"]
app.state.world_id = "saturn"
app._select_tab("worlds")
for _ in range(90):
    root.update()
    time.sleep(0.01)
root.update_idletasks()
from PIL import ImageGrab  # noqa: E402

out = pathlib.Path(__file__).resolve().parent / "shots" / "ui_worlds.png"
out.parent.mkdir(parents=True, exist_ok=True)
ImageGrab.grab(all_screens=True).save(out)
print("zrzut", out)
root.destroy()
