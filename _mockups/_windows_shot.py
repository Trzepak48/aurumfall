"""Zrzuty okien rebirthu (potwierdzenie) i sklepu prestiżu — ocena wyglądu.

    python -u _mockups/_windows_shot.py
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

TMP = Path(tempfile.mkdtemp(prefix="aurum_win_"))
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
app.state.coins = 60_000_000.0
app.state.add(0)
root.update()
app.refresh()
root.update()

out = ROOT / "_mockups" / "shots"
out.mkdir(parents=True, exist_ok=True)


def pump(seconds: float) -> None:
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        root.update()
        time.sleep(0.016)


def grab(name: str) -> None:
    from PIL import ImageGrab

    x, y = root.winfo_rootx(), root.winfo_rooty()
    img = ImageGrab.grab(
        bbox=(x, y, x + root.winfo_width(), y + root.winfo_height()), all_screens=True
    )
    img.save(out / name)
    print(f"-> _mockups/shots/{name} ({img.width}x{img.height})")


app.prestige()
pump(0.6)
print("modal rebirth:", "otwarty" if app._modal is not None else "BRAK")
grab("window_rebirth_modal.png")
app._close_modal()
pump(0.4)

app._open_perks()
pump(0.8)
tops = [w for w in root.winfo_children() if isinstance(w, tk.Toplevel)]
print("okna Toplevel:", len(tops), [w.title() for w in tops])
if tops:
    target = tops[-1]
    x, y = target.winfo_rootx(), target.winfo_rooty()
    from PIL import ImageGrab

    img = ImageGrab.grab(
        bbox=(x, y, x + target.winfo_width(), y + target.winfo_height()),
        all_screens=True,
    )
    img.save(out / "window_prestige_shop.png")
    print(f"-> _mockups/shots/window_prestige_shop.png ({img.width}x{img.height})")
    print("tytuł okna:", target.title(), "| chrome:", not target.overrideredirect())
    target.destroy()
pump(0.3)
root.destroy()
