"""Zrzut celebracji (rebirth) i kontrola, że karta sama znika.

Celebracja to animacja na arenie: musi się pokazać, wyglądać jak element
HUD-u i po ~2 sekundach wrócić do ukrycia, żeby nie zasłaniała podpowiedzi.

    python -u _mockups/_celebrate_shot.py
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

TMP = Path(tempfile.mkdtemp(prefix="aurum_celebrate_"))
main.SAVE_FILE = TMP / "save.json"
main.LEGACY_SAVE_FILE = TMP / "legacy.json"
main.PROGRESS_FILE = TMP / "progress.json"
main.rotate_save_backup = lambda: None
main.save_state_async = lambda *a, **k: None
for attr in ("start_account_sync", "sync_account_async", "push_leaderboard"):
    if hasattr(main, attr):
        setattr(main, attr, lambda *a, **k: None)

failures: list[str] = []


def check(ok: bool, label: str, detail: str = "") -> None:
    print(("OK   " if ok else "BLAD ") + label + (f" [{detail}]" if detail else ""))
    if not ok:
        failures.append(label)


root = tk.Tk()
app = main.ClickerApp(root)
app.state.coins = 12_345_678.0
app.refresh()
root.update()
app._celebrate("star", "Rebirth", "+12 pkt prestiżu · +36 ✦")

end = time.perf_counter() + 0.45
while time.perf_counter() < end:
    root.update()
    time.sleep(0.016)
card = app.celebration
check(bool(card.winfo_ismapped()), "celebracja: widoczna na arenie")
check(card._plate is not None and card._box > 100, "celebracja: płyta i szerokość", f"{card._box} px")

from PIL import ImageGrab  # noqa: E402

x, y = root.winfo_rootx(), root.winfo_rooty()
out = ROOT / "_mockups" / "shots"
img = ImageGrab.grab(
    bbox=(x, y, x + root.winfo_width(), y + root.winfo_height()), all_screens=True
)
img.crop((x and 0, 0, img.width, img.height)).save(out / "celebrate.png")
print(f"     -> _mockups/shots/celebrate.png ({img.width}x{img.height})")

end = time.perf_counter() + 2.2
while time.perf_counter() < end:
    root.update()
    time.sleep(0.016)
check(not card.winfo_ismapped(), "celebracja: schowana po animacji")

root.destroy()
print("\nWYNIK:", "OK" if not failures else f"BLEDY ({len(failures)}): {failures}")
sys.exit(0 if not failures else 1)
