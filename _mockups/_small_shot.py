"""Zrzut gry w małym oknie — kontrola układu przy 1366×768 i na minimum.

`_shot.py` bierze rozmiar z ekranu (tu 1920×1080), więc małe okno trzeba
ustawić ręcznie: wyłączamy pełny ekran, ustawiamy geometrię, wymuszamy
`_layout` i sprawdzamy, czy żaden widget nie został przycięty poniżej
swojej minimalnej wysokości.

    python -u _mockups/_small_shot.py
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

TMP = Path(tempfile.mkdtemp(prefix="aurum_small_"))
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


def clipped(widget: tk.Misc, depth: int = 0) -> list[str]:
    """Widgety niższe niż ich własna minimalna wysokość, czyli przycięte."""
    found: list[str] = []
    for child in widget.winfo_children():
        if not child.winfo_ismapped():
            continue
        want = child.winfo_reqheight()
        have = child.winfo_height()
        if want > 2 and have < want - 3:
            found.append(f"{child.winfo_class()}:{have}<{want}")
        if depth < 3:
            found.extend(clipped(child, depth + 1))
    return found


root = tk.Tk()
app = main.ClickerApp(root)
root.attributes("-fullscreen", False)
root.update_idletasks()

out = ROOT / "_mockups" / "shots"
out.mkdir(parents=True, exist_ok=True)

for width, height, scale in ((1366, 768, 100), (1366, 768, 80), (880, 700, 80)):
    if int(round(main.UI_SCALE * 100)) != scale:
        app._set_ui_scale(scale)
        root.update()
    root.geometry(f"{width}x{height}")
    root.update()
    app._size = (0, 0)
    app._layout()
    root.update()
    arena, shop = app._arena, app._shop
    ax, aw = arena.winfo_x(), arena.winfo_width()
    sx, sw = shop.winfo_x(), shop.winfo_width()
    tag = f"{width}x{height}@{scale}%"
    check(ax >= 0 and sx + sw <= width, f"{tag}: panele w oknie", f"arena {ax}+{aw}, sklep {sx}+{sw}")
    cuts = clipped(arena) + clipped(shop)
    check(not cuts, f"{tag}: brak przyciętych widgetów", ", ".join(cuts[:4]))
    app.refresh()
    app._celebrate("star", "Rebirth", "+12 pkt prestiżu · +36 ✦")
    end = time.perf_counter() + 0.25
    while time.perf_counter() < end:
        root.update()
        time.sleep(0.016)
    card = app.celebration
    check(
        card.winfo_ismapped() and card._box <= arena.winfo_width(),
        f"{tag}: celebracja mieści się w arenie",
        f"{card._box} ≤ {arena.winfo_width()}",
    )
    if width == 1366:
        from PIL import ImageGrab  # noqa: E402

        x, y = root.winfo_rootx(), root.winfo_rooty()
        img = ImageGrab.grab(
            bbox=(x, y, x + root.winfo_width(), y + root.winfo_height()),
            all_screens=True,
        )
        path = out / f"small_1366x768_{scale}.png"
        img.save(path)
        print(f"     -> {path.relative_to(ROOT)} ({img.width}x{img.height})")
    end = time.perf_counter() + 2.4
    while time.perf_counter() < end:
        root.update()
        time.sleep(0.016)

app._select_tab("achievements")
end = time.perf_counter() + 0.08
while time.perf_counter() < end:
    root.update()
    time.sleep(0.016)
fired = sum(
    1 for row in app.achievement_rows.values() if getattr(row, "_pulse", 0) > 0
)
check(fired >= 3, "wejście na zakładkę rozjaśnia karty", f"{fired} kart")

check(hasattr(main, "default_ui_scale"), "istnieje domyślna skala ekranu")
if hasattr(main, "default_ui_scale"):
    for screen, expected in ((1080, 100), (900, 100), (870, 90), (768, 80), (700, 80)):
        check(
            main.default_ui_scale(screen) == expected,
            f"domyślna skala dla ekranu {screen} px",
            f"{main.default_ui_scale(screen)}%",
        )

root.destroy()
print("\nWYNIK:", "OK" if not failures else f"BLEDY ({len(failures)}): {failures}")
sys.exit(0 if not failures else 1)
