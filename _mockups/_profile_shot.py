"""Zrzuty nagłówka profilu w zakładce Gracze.

Jedno okno na proces (obrazy Tk należą do pierwszego interpretera):

    python -u _mockups/_profile_shot.py guest [opoznienie_s]
    python -u _mockups/_profile_shot.py account [opoznienie_s]

`guest` to stan bez konta, `account` pokazuje nazwę, datę założenia i odznaki
z przykładowego profilu (bez sieci).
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

mode = sys.argv[1] if len(sys.argv) > 1 else "guest"
delay = float(sys.argv[2]) if len(sys.argv) > 2 else 1.6
OUT = ROOT / "_mockups" / "shots"

DEMO_PROFILE = {
    "display": "Aurumiusz",
    "coins": 5_180_000_000,
    "gems": 48,
    "rebirths": 11,
    "badges": ["owner", "og", "beta"],
    "stats": {"clicks": 128_400, "playtime": 96_000, "worlds": 12, "achievements": 27},
    "created": 1_732_000_000,
    "look": {},
}
DEMO_BOARD = {"me": {"rank": 42, "name": "Aurumiusz", "coins": 5_180_000_000}, "total": 128}

tmp = Path(tempfile.mkdtemp(prefix="aurum_profile_"))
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
app._select_tab("players")
app._show_players("profile")
app.refresh()
root.update_idletasks()
root.lift()
root.attributes("-topmost", True)
end = time.perf_counter() + delay
while time.perf_counter() < end:
    root.update()
    time.sleep(0.016)
if mode == "account":
    # dopiero po pompie, żeby odświeżenie profilu (brak sieci) tego nie nadpisało
    app._render_profile(DEMO_PROFILE, DEMO_BOARD)
root.update()

x, y = root.winfo_rootx(), root.winfo_rooty()
w, h = root.winfo_width(), root.winfo_height()
img = ImageGrab.grab(bbox=(x, y, x + w, y + h), all_screens=True)
OUT.mkdir(parents=True, exist_ok=True)
path = OUT / f"players_{mode}.png"
img.save(path)
header = app.profile_header
print(f"players_{mode}: okno {w}x{h} -> {path.relative_to(ROOT)}")
print(
    "  naglowek:", header.winfo_width(), "x", header.winfo_height(),
    "| awatar:", header.avatar.winfo_width(),
    "| pigulka:", header._action.winfo_width(),
    "| odznaki:", len(header._badges),
)
print("blad w logu:", (ROOT / "aurumfall_error.log").exists())
root.destroy()
