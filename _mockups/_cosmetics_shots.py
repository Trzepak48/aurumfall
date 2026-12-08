"""Zrzuty okna kosmetyków: pełny rozmiar i minimalny (680x520)."""

from __future__ import annotations

import sys
import tempfile
import time
import tkinter as tk
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PIL import ImageGrab  # noqa: E402

import main  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="aurum_cos_"))
main.SAVE_FILE = TMP / "save.json"
main.LEGACY_SAVE_FILE = TMP / "legacy.json"
main.PROGRESS_FILE = TMP / "progress.json"
main.rotate_save_backup = lambda: None
main.save_state_async = lambda *a, **k: None
for attr in ("start_account_sync", "sync_account_async", "push_leaderboard"):
    if hasattr(main, attr):
        setattr(main, attr, lambda *a, **k: None)

root = tk.Tk()
app = main.ClickerApp(root)
app.state.gems = 120


def pump(seconds: float = 0.8) -> None:
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        root.update()
        time.sleep(0.012)


def grab(name: str) -> None:
    win = [c for c in app.root.winfo_children() if isinstance(c, tk.Toplevel)][-1]
    x, y = win.winfo_rootx(), win.winfo_rooty()
    w, h = win.winfo_width(), win.winfo_height()
    ImageGrab.grab(bbox=(x, y, x + w, y + h), all_screens=True).save(
        Path("_mockups/shots") / f"{name}.png"
    )
    print(name, w, h)
    return win


pump(0.4)
app._open_cosmetics()
pump(1.0)
win = grab("win_cosmetics")
win.geometry("680x520")
pump(1.0)
grab("win_cosmetics_min")
root.destroy()
