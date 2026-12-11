"""Zrzuty podpowiedzi na arenie: krok samouczka i karta „cel dnia”.

Uruchamia grę na tymczasowym zapisie i zapisuje dwa obrazy okna do
`_mockups/shots/`: `arena_guide.png` (nowy gracz) i `arena_goal.png`
(samouczek zamknięty, więc widać kartę celu).

Jedno okno na proces (obrazy Tk należą do pierwszego interpretera), więc
wywołujemy skrypt dwa razy:

    python -u _mockups/_hint_shot.py guide [opoznienie_s]
    python -u _mockups/_hint_shot.py goal [opoznienie_s]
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

mode = sys.argv[1] if len(sys.argv) > 1 else "guide"
delay = float(sys.argv[2]) if len(sys.argv) > 2 else 1.6
OUT = ROOT / "_mockups" / "shots"


def shoot(name: str, onboard_done: bool) -> None:
    tmp = Path(tempfile.mkdtemp(prefix="aurum_hint_"))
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
    if onboard_done:
        app.state.onboard = len(main.ONBOARD_STEPS)
        app._tick_onboarding()
        app._refresh_goal()
    root.update_idletasks()
    root.lift()
    root.attributes("-topmost", True)
    end = time.perf_counter() + delay
    while time.perf_counter() < end:
        root.update()
        time.sleep(0.016)
    root.update()

    x, y = root.winfo_rootx(), root.winfo_rooty()
    w, h = root.winfo_width(), root.winfo_height()
    img = ImageGrab.grab(bbox=(x, y, x + w, y + h), all_screens=True)
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{name}.png"
    img.save(path)
    print(
        f"{name}: okno {w}x{h}, samouczek={'zamkniety' if onboard_done else 'aktywny'} "
        f"-> {path.relative_to(ROOT)}"
    )
    print(
        "  krok widoczny:",
        bool(app.guide_card.winfo_ismapped()),
        "| cel widoczny:",
        bool(app.goal_card.winfo_ismapped()),
        "| wysokosci:",
        app.guide_card.winfo_height(),
        app.goal_card.winfo_height(),
    )
    root.destroy()


shoot(f"arena_{mode}", onboard_done=mode == "goal")
print("blad w logu:", (ROOT / "aurumfall_error.log").exists())
