"""Zrzuty toastu na arenie.

Jedno okno na proces:

    python -u _mockups/_toast_shot.py short [opoznienie_s]
    python -u _mockups/_toast_shot.py long [opoznienie_s]
"""

from __future__ import annotations

import sys
import tempfile
import time
import tkinter as tk
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import main  # noqa: E402

from PIL import ImageGrab  # noqa: E402

mode = sys.argv[1] if len(sys.argv) > 1 else "short"
delay = float(sys.argv[2]) if len(sys.argv) > 2 else 1.6
OUT = ROOT / "_mockups" / "shots"

TEXTS = {
    "short": "Zapisano postęp na koncie",
    "long": (
        "Szał skończony — następny będzie gotowy za 23 min 40 s, "
        "a kolejne ulepszenie kosztuje 2,4 mln monet"
    ),
}

tmp = Path(tempfile.mkdtemp(prefix="aurum_toast_"))
main.SAVE_FILE = tmp / "save.json"
main.LEGACY_SAVE_FILE = tmp / "legacy.json"
main.PROGRESS_FILE = tmp / "progress.json"
main.rotate_save_backup = lambda: None
main.save_state_async = lambda *a, **k: None
for attr in ("start_account_sync", "sync_account_async", "push_leaderboard"):
    if hasattr(main, attr):
        setattr(main, attr, lambda *a, **k: None)

root = tk.Tk()
app = main.ClickerApp(root)
root.update_idletasks()
root.lift()
root.attributes("-topmost", True)
end = time.perf_counter() + delay
while time.perf_counter() < end:
    root.update()
    time.sleep(0.016)
app._toast(TEXTS[mode])
# fade trwa 170 ms — po tym czasie tekst jest w pełnym kolorze
end = time.perf_counter() + 0.45
while time.perf_counter() < end:
    root.update()
    time.sleep(0.016)
root.update()

x, y = root.winfo_rootx(), root.winfo_rooty()
w, h = root.winfo_width(), root.winfo_height()
img = ImageGrab.grab(bbox=(x, y, x + w, y + h), all_screens=True)
OUT.mkdir(parents=True, exist_ok=True)
path = OUT / f"toast_{mode}.png"
img.save(path)
chip = app.toast_chip
print(f"toast_{mode}: okno {w}x{h} -> {path.relative_to(ROOT)}")
print(
    "  chip:", chip.winfo_width(), "x", chip.winfo_height(),
    "| y:", chip.winfo_y(),
    "| tekst:", repr(chip._text[:40]),
)
print("blad w logu:", (ROOT / "aurumfall_error.log").exists())
root.destroy()
