"""Zrzuty pomocy (F1) i okienek modalnych na płycie DialogPanel."""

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

TMP = Path(tempfile.mkdtemp(prefix="aurum_modal_"))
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
shots = Path("_mockups/shots")


def pump(seconds: float = 0.8) -> None:
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        root.update()
        time.sleep(0.012)


def grab(widget: tk.Misc, name: str, pad: int = 20) -> None:
    widget.update_idletasks()
    pump(0.3)
    x, y = widget.winfo_rootx(), widget.winfo_rooty()
    w, h = widget.winfo_width(), widget.winfo_height()
    ImageGrab.grab(bbox=(x - pad, y - pad, x + w + pad, y + h + pad), all_screens=True).save(
        shots / f"{name}.png"
    )
    print(name, w, h)


def panel_in(host: tk.Misc) -> tk.Misc | None:
    for child in host.winfo_children():
        if isinstance(child, main.ui_rows.DialogPanel):
            return child
    return None


pump(0.6)

app._show_help()
pump(1.0)
win = app._help_dialog
x, y = win.winfo_rootx(), win.winfo_rooty()
w, h = win.winfo_width(), win.winfo_height()
ImageGrab.grab(bbox=(x - 6, y - 32, x + w + 6, y + h + 6), all_screens=True).save(
    shots / "win_help.png"
)
print("pomoc", w, h)
win.destroy()
pump(0.4)

app._show_welcome(18500, 5400)
pump(1.0)
overlay = app._modal
panel = panel_in(overlay) if overlay is not None else None
if panel is not None:
    grab(panel, "modal_welcome")
app._close_modal()
pump(0.4)

app._ask(
    title="Nowe życie",
    headline="Zerwać cały postęp i zacząć od nowa?",
    note="Punkty prestiżu i kupione poziomy sklepu zostają.",
    on_yes=lambda: None,
    yes_label="Zerwij",
    no_label="Zostaw",
    glyph="!",
)
pump(1.0)
overlay = app._modal
panel = panel_in(overlay) if overlay is not None else None
if panel is not None:
    grab(panel, "modal_confirm")
app._close_modal()
pump(0.4)

root.destroy()
