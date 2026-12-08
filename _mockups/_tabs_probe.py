"""Diagnostyka paska zakładek: szerokości, tryb i przycięcie."""

from __future__ import annotations

import sys
import tempfile
import time
import tkinter as tk
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import main  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="aurum_tabs_"))
main.SAVE_FILE = TMP / "save.json"
main.PROGRESS_FILE = TMP / "progress.json"
main.rotate_save_backup = lambda: None
main.save_state_async = lambda *a, **k: None

root = tk.Tk()
app = main.ClickerApp(root)
end = time.perf_counter() + 1.2
while time.perf_counter() < end:
    root.update()
    time.sleep(0.016)
root.update()

head = app.tab_buttons["upgrades"].master
print(f"head: {head.winfo_width()} px, compact={getattr(app, '_compact_tabs', None)}")
total = 0
for key, button in app.tab_buttons.items():
    wide, tight = button.reqwidth(False), button.reqwidth(True)
    total += wide
    print(f"  {key:13s} szeroki={wide:3d} kompakt={tight:3d} "
          f"x={button.winfo_x():4d} w={button.winfo_width():3d}")
print(f"suma szerokich: {total}, suma kompakt: "
      f"{sum(b.reqwidth(True) for b in app.tab_buttons.values())}")
root.destroy()
