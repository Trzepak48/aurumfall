"""Diagnostyka: kto tworzy fonty Tk podczas zwykłych cykli gry.

Uruchamia kilkadziesiąt cykli (zakładki, klik, celebracja, toast) i liczy,
z którego miejsca w kodzie powstały nowe `tkfont.Font`. Font trzyma zasoby
Tk, więc powtarzane tworzenie ich w rysowaniu byłoby wyciekiem.

    python -u _mockups/_leak_diag.py [cykle]
"""

from __future__ import annotations

import sys
import tempfile
import tkinter as tk
import traceback
from collections import Counter
from pathlib import Path
from tkinter import font as tkfont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import main  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="aurum_leak_"))
main.SAVE_FILE = TMP / "save.json"
main.LEGACY_SAVE_FILE = TMP / "legacy.json"
main.PROGRESS_FILE = TMP / "progress.json"
main.rotate_save_backup = lambda: None
main.save_state_async = lambda *a, **k: None
for attr in ("start_account_sync", "sync_account_async", "push_leaderboard"):
    if hasattr(main, attr):
        setattr(main, attr, lambda *a, **k: None)

record = [False]
where: Counter[str] = Counter()
original = tkfont.Font.__init__


def patched(self, *args, **kwargs):  # type: ignore[no-untyped-def]
    if record[0]:
        chain = [
            f"{Path(f.filename).name}:{f.lineno} {f.name}"
            for f in traceback.extract_stack()[:-1]
            if Path(f.filename).name in ("main.py", "ui_rows.py")
        ]
        where[" <- ".join(reversed(chain[-3:]))] += 1
    original(self, *args, **kwargs)


tkfont.Font.__init__ = patched

import ui_rows  # noqa: E402

buttons: Counter[str] = Counter()
original_button = ui_rows.PillButton.__init__


def patched_button(self, *args, **kwargs):  # type: ignore[no-untyped-def]
    if record[0]:
        chain = [
            f"{Path(f.filename).name}:{f.lineno} {f.name}"
            for f in traceback.extract_stack()[:-1]
            if Path(f.filename).name in ("main.py", "ui_rows.py")
        ]
        buttons[" <- ".join(reversed(chain[-4:]))] += 1
    original_button(self, *args, **kwargs)


ui_rows.PillButton.__init__ = patched_button

cycles = int(sys.argv[1]) if len(sys.argv) > 1 else 60
tabs = ("upgrades", "worlds", "quests", "achievements", "stats", "settings")
root = tk.Tk()
app = main.ClickerApp(root)
root.update()
app.state.coins = 5_000_000.0
app._select_tab("upgrades")
root.update()

record[0] = True
for index in range(cycles):
    app._select_tab(tabs[index % len(tabs)])
    app._on_coin_click(*app.coin.center())
    if index % 7 == 0:
        app._celebrate("star", "Rebirth", "+12 pkt prestiżu · +36 ✦")
    if index % 11 == 0:
        app._toast("Zapisywanie postępu na koncie…")
    root.update()
record[0] = False

print(f"cykle: {cycles}, nowe fonty: {sum(where.values())}")
for label, count in where.most_common(6):
    print(f"  {count:4d}  font: {label}")
print(f"nowe przyciski: {sum(buttons.values())}")
for label, count in buttons.most_common(6):
    print(f"  {count:4d}  przycisk: {label}")

root.destroy()
