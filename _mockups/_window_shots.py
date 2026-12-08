"""Zrzuty pozostałych okien: kosmetyki, kopie zapisu, migawki, kod odzyskiwania."""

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

TMP = Path(tempfile.mkdtemp(prefix="aurum_win_"))
main.SAVE_FILE = TMP / "save.json"
main.LEGACY_SAVE_FILE = TMP / "legacy.json"
main.PROGRESS_FILE = TMP / "progress.json"
main.rotate_save_backup = lambda: None
main.save_state_async = lambda *a, **k: None
for attr in ("start_account_sync", "sync_account_async", "push_leaderboard"):
    if hasattr(main, attr):
        setattr(main, attr, lambda *a, **k: None)


def fake_backup_path(index: int) -> Path:
    return TMP / f"aurumfall_save.backup-{index}.json"


main.save_backup_path = fake_backup_path

NOW = time.time()
for index, size in ((1, 4180), (2, 3970), (3, 3640)):
    path = fake_backup_path(index)
    path.write_text("{}" + " " * size, encoding="utf-8")
    stamp = NOW - index * 6 * 3600
    os.utime(path, (stamp, stamp))

main.account_snapshots = lambda token, timeout=0: {
    "snapshots": [
        {"rev": 128, "saved_at": NOW - 900, "coins": 1_284_000},
        {"rev": 127, "saved_at": NOW - 26 * 3600, "coins": 902_500},
        {"rev": 126, "saved_at": NOW - 3 * 86400, "coins": 640_200},
    ]
}

root = tk.Tk()
app = main.ClickerApp(root)
app.state.gems = 120


def pump(seconds: float = 0.6) -> None:
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        root.update()
        time.sleep(0.012)


def grab(name: str) -> None:
    tops = [c for c in app.root.winfo_children() if isinstance(c, tk.Toplevel) and c.winfo_exists()]
    if not tops:
        print("brak okna", name)
        return
    win = tops[-1]
    win.lift()
    pump(0.3)
    x, y = win.winfo_rootx(), win.winfo_rooty()
    w, h = win.winfo_width(), win.winfo_height()
    ImageGrab.grab(bbox=(x - 6, y - 32, x + w + 6, y + h + 6), all_screens=True).save(
        Path("_mockups/shots") / f"{name}.png"
    )
    print(name, w, h)
    win.destroy()
    pump(0.2)


pump(0.4)
app._open_cosmetics()
pump(1.0)
grab("win_cosmetics")

app._open_backups()
pump(1.0)
grab("win_backups")

app.state.account = {"token": "probe-token", "name": "aurum"}
app._open_snapshots()
pump(1.6)
grab("win_snapshots")

app._show_recovery_code("AUR7-F2K9-QDM4-XLP2-R8V6")
pump(0.8)
grab("win_recovery_code")

app.state.prestige = 13
app.state.prestige_spent = 4
app.state.perks.update({"income": 2, "clicks": 1, "headstart": 4})
app._open_perks()
pump(1.0)
grab("win_perks")

root.destroy()
