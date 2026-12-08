"""Zrzut ekranu gry bez ruszania prawdziwego zapisu.

Uruchamia ClickerApp na tymczasowym zapisie, pompuje pętlę Tk i zapisuje
obraz okna do `_mockups/shots/<nazwa>.png`. Do weryfikacji wyglądu.

    python -u _mockups/_shot.py [nazwa] [opoznienie_s]
"""

from __future__ import annotations

import os
import sys
import tempfile
import time
import tkinter as tk
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import main  # noqa: E402
import ui_rows  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="aurum_shot_"))
main.SAVE_FILE = TMP / "save.json"
main.LEGACY_SAVE_FILE = TMP / "legacy.json"
main.PROGRESS_FILE = TMP / "progress.json"
main.rotate_save_backup = lambda: None
main.save_state_async = lambda *a, **k: None
for attr in ("start_account_sync", "sync_account_async", "push_leaderboard"):
    if hasattr(main, attr):
        setattr(main, attr, lambda *a, **k: None)

name = sys.argv[1] if len(sys.argv) > 1 else "shot"
delay = float(sys.argv[2]) if len(sys.argv) > 2 else 1.6

root = tk.Tk()
dpi = int(os.environ.get("AURUM_SHOT_DPI", "96") or 96)
if dpi != 96:
    # 125% skali systemu: Tk liczy punkty od 125/72 — gra przypina to do 96/72
    root.tk.call("tk", "scaling", dpi / 72.0)
app = main.ClickerApp(root)
rich = float(os.environ.get("AURUM_SHOT_COINS", "0") or 0)
if rich:
    app.state.coins = rich
prestige = int(os.environ.get("AURUM_SHOT_PRESTIGE", "0") or 0)
if prestige:
    app.state.prestige = prestige
if rich or prestige:
    app.refresh()
ach = int(os.environ.get("AURUM_SHOT_ACH", "0") or 0)
if ach:
    app.state.achievements = [a.id for a in main.ACHIEVEMENTS[:ach]]
    app.refresh()
# poziomy ulepszeń bez zakupu: zrzut ma pokazać chip "poziom N", nie animacje
for upgrade_id in filter(None, (os.environ.get("AURUM_SHOT_LEVELS") or "").split(",")):
    app.state.levels[upgrade_id] = max(1, app.state.levels.get(upgrade_id, 0))
if os.environ.get("AURUM_SHOT_LEVELS"):
    app.refresh()
scale = int(os.environ.get("AURUM_SHOT_SCALE", "100") or 100)
if scale != 100:
    app._set_ui_scale(scale)
tab = os.environ.get("AURUM_SHOT_TAB")
if tab:
    app._select_tab(tab)
    app.refresh()

BOARD_DEMO = [
    ("Vex", 8_420_000_000, 14, ["owner"]),
    ("Aurumiusz", 5_180_000_000, 11, ["og", "beta"]),
    ("Nova", 2_640_000_000, 9, ["partner"]),
    ("Kometa", 940_000_000, 7, []),
    ("Orbita", 512_000_000, 6, ["beta"]),
    ("Pył", 88_400_000, 4, []),
    ("Iskra", 12_900_000, 2, []),
    ("Meteor", 640_000, 1, []),
]


def render_demo_board() -> None:
    """Przykładowy ranking do zrzutu — wiersze bez zależności od sieci."""
    app._board_sort = "coins"
    app.board_view.tkraise()
    app._update_segments()
    players = [
        {
            "rank": index + 1,
            "name": name,
            "coins": coins,
            "rebirths": reb,
            "badges": badges,
            "look": {},
        }
        for index, (name, coins, reb, badges) in enumerate(BOARD_DEMO)
    ]
    me_name = str(app.state.account.get("name") or "")
    app._render_board(
        {
            "players": players,
            "me": {"rank": 42, "name": me_name or "Ty", "coins": app.state.coins},
            "total": 128,
            "generated": time.time(),
            "sort": "coins",
        }
    )
root.update_idletasks()
root.lift()
root.attributes("-topmost", True)
end = time.perf_counter() + delay
while time.perf_counter() < end:
    root.update()
    time.sleep(0.016)
root.update()
if os.environ.get("AURUM_SHOT_BOARD"):
    # po pompie, żeby odpowiedź serwera nie nadpisała przykładowych wierszy
    render_demo_board()
    root.update()
if tab and os.environ.get("AURUM_SHOT_SCROLL"):
    # przewijanie zakładki: 0.0 = góra, 1.0 = dół
    stack = [app.tabs[tab]]
    while stack:
        widget = stack.pop()
        if isinstance(widget, main.ScrollFrame):
            widget.canvas.yview_moveto(float(os.environ["AURUM_SHOT_SCROLL"]))
            break
        stack.extend(widget.winfo_children())
    root.update()

from PIL import ImageGrab  # noqa: E402

x, y = root.winfo_rootx(), root.winfo_rooty()
w, h = root.winfo_width(), root.winfo_height()
img = ImageGrab.grab(bbox=(x, y, x + w, y + h), all_screens=True)
out = ROOT / "_mockups" / "shots"
out.mkdir(parents=True, exist_ok=True)
path = out / f"{name}.png"
img.save(path)
print(f"okno {w}x{h} -> {path.relative_to(ROOT)}")
print(f"scaling po starcie: {float(root.tk.call('tk', 'scaling')):.4f} (docelowo 1.3333)")
print(f"fonty: {main.FONT!r} / {main.FONT_MONO!r} / {main.FONT_DISPLAY!r}")
root.destroy()
