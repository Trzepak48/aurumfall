"""Zrzuty okien dialogowych (konto, odzyskiwanie hasła, kod odzyskiwania)."""

from __future__ import annotations

import os
import sys
import tempfile
import time
import tkinter as tk
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PIL import ImageGrab  # noqa: E402

import main  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="aurum_dlg_"))
main.SAVE_FILE = TMP / "save.json"
main.LEGACY_SAVE_FILE = TMP / "legacy.json"
main.PROGRESS_FILE = TMP / "progress.json"
main.rotate_save_backup = lambda: None
main.save_state_async = lambda *a, **k: None
for attr in ("start_account_sync", "sync_account_async", "push_leaderboard",
             "save_state_async"):
    if hasattr(main, attr):
        setattr(main, attr, lambda *a, **k: None)

root = tk.Tk()
app = main.ClickerApp(root)


def pump(seconds: float = 0.8) -> None:
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        root.update()
        time.sleep(0.012)


pump(0.5)
shots = Path("_mockups/shots")

app._open_account_window()
pump(1.0)
win = app._account_dialog
x, y = win.winfo_rootx(), win.winfo_rooty()
w, h = win.winfo_width(), win.winfo_height()
ImageGrab.grab(bbox=(x - 6, y - 34, x + w + 6, y + h + 6), all_screens=True).save(
    shots / "dialog_account.png"
)
print("konto", w, h, win.winfo_reqwidth(), win.winfo_reqheight())

app._close_account_window()
pump(0.3)
app._open_recover_window()
pump(0.8)
win = app._recover_dialog
x, y = win.winfo_rootx(), win.winfo_rooty()
w, h = win.winfo_width(), win.winfo_height()
ImageGrab.grab(bbox=(x - 6, y - 34, x + 6 + w, y + h + 6), all_screens=True).save(
    shots / "dialog_recover.png"
)
print("odzyskiwanie", w, h)

app._close_recover_window()
root.destroy()
