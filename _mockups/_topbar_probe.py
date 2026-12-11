"""Sprawdza paski HUD bez ruszania prawdziwego zapisu.

Kliknięcia i hover plakietek idą przez `tag_bind` na płótnie tła, więc po
przeniesieniu nagłówka do `ui_rows.TopBar` trzeba dowieść, że nadal działają:
pozycje plakietek nie nachodzą na kapsułę mnożnika, hover zmienia kolor,
a kliknięcie wywołuje akcję plakietki. Pasek statusu ma ucinać zbyt długi
napis wielokropkiem.

    python -u _mockups/_topbar_probe.py
"""

from __future__ import annotations

import sys
import tempfile
import tkinter as tk
import tkinter.font as tkfont
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import main  # noqa: E402
import ui_rows  # noqa: E402
import ui_theme as T  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="aurum_topbar_"))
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
root.update()
root.update_idletasks()

bar = app.top_bar
strip = app.status_strip
canvas = app.backdrop
scale = main.UI_SCALE

# --- geometria plakietek ---
boxes: dict[str, tuple[float, int, int]] = {}
for chip in bar._chips:
    width, height = chip["size"]
    boxes[chip["key"]] = (chip["x"], width, height)
    check(width > 40 and height > 16, f"plakietka {chip['key']}: rozmiar", f"{width}x{height}")
check(
    all(info["size"][0] > 0 for info in bar._chips),
    "plakietki: narysowane",
)

tiktok, discord = boxes["tiktok"], boxes["discord"]
check(
    discord[0] > tiktok[0] + tiktok[1],
    "plakietki: Discord po prawej od TikTok",
    f"{tiktok[0]:.0f}+{tiktok[1]} vs {discord[0]:.0f}",
)
mult_left = bar._mult_size[0] and (
    bar._left + bar._width - round(24 * scale) - bar._mult_size[0]
)
check(
    bool(mult_left) and discord[0] + discord[1] <= mult_left,
    "plakietki: nie wchodzą na kapsułę mnożnika",
    f"koniec {discord[0] + discord[1]:.0f} vs kapsuła {mult_left:.0f}",
)
check(
    bar._left + round(96 * scale) + round(320 * scale) < tiktok[0],
    "wordmark: nie zachodzi na plakietki",
)

# --- hover ---
chip = next(c for c in bar._chips if c["key"] == "discord")
bar._hover("discord", True)
check(
    canvas.itemcget(chip["text_item"], "fill") == T.TEXT,
    "hover: rozjaśnia napis",
    canvas.itemcget(chip["text_item"], "fill"),
)
check(str(canvas.cget("cursor")) == "hand2", "hover: kursor łapki")
bar._hover("discord", False)
check(
    canvas.itemcget(chip["text_item"], "fill") == T.TEXT_DIM,
    "hover zdjęty: kolor wraca",
)

# --- kliknięcie w plakietkę ---
fired: list[str] = []
chip["command"] = lambda: fired.append("discord")
x = int(chip["x"] + chip["size"][0] / 2)
y = int(round(48 * scale))
canvas.event_generate("<Button-1>", x=x, y=y)
root.update()
check(fired == ["discord"], "klik: plakietka woła akcję", str(fired))

# --- mnożnik zmienia szerokość kapsuły i przesuwa plakietki ---
before = (bar._mult_size, discord[0])
bar.set_multiplier("mnożnik ×123 456 789")
root.update()
after = bar._mult_size
discord_after = next(c for c in bar._chips if c["key"] == "discord")["x"]
check(after[0] > before[0][0], "mnożnik: szerszy napis = szersza kapsuła", f"{before[0][0]} -> {after[0]}")
check(discord_after < before[1], "mnożnik: szersza kapsuła przesuwa plakietki", f"{before[1]:.0f} -> {discord_after:.0f}")
bar.set_multiplier("mnożnik ×1")
root.update()

# --- pasek statusu ---
strip.set_left("Zebrano łącznie " + "9" * 120)
root.update()
shown = canvas.itemcget(strip._left_item, "text")
check(shown.endswith("…"), "status: długi napis ucięty wielokropkiem", shown[-12:])
strip.set_left("Zebrano łącznie 2,41 mln   ·   kliknięć 7 647   ·   2,15 tys. / s")
root.update()
check(
    canvas.itemcget(strip._left_item, "text").startswith("Zebrano łącznie 2,41"),
    "status: krótki napis bez zmian",
)
check(strip._plate is not None, "status: płyta prerenderowana")
check(bar._plate is not None, "nagłówek: płyta prerenderowana")

# --- tło: żaden punkt animacji nie leży pod górnym paskiem ---
bar_bottom = round(112 * scale)
hidden = [
    item
    for item in canvas.find_all()
    if canvas.type(item) == "oval"
    and (canvas.coords(item)[1] + canvas.coords(item)[3]) / 2 < bar_bottom
]
check(not hidden, "tło: brak punktów pod górnym paskiem", f"{len(hidden)} elementów")
dust = getattr(app, "_dust", [])
check(len(dust) == 10, "tło: pył nadal na widocznym obszarze", f"{len(dust)} punktów")
check(
    all(entry[2] >= bar_bottom for entry in dust),
    "tło: pył nie wjeżdża pod pasek",
)

# --- typografia: paski w punktach, jak etykiety Tk ---
label = tkfont.Font(font=main.ui_font(9))
check(
    strip._font.cget("size") == label.cget("size"),
    "status: rozmiar w punktach jak ui_font(9)",
    f"{strip._font.cget('size')} vs {label.cget('size')}",
)

def fresh(font: tkfont.Font) -> tkfont.Font:
    """Nowy font z tej samej specyfikacji — Tk cache'uje metryki istniejących."""
    return tkfont.Font(
        family=font.cget("family"), size=font.cget("size"), weight=font.cget("weight")
    )


base_line = fresh(strip._font).metrics("linespace")
check(
    base_line == fresh(label).metrics("linespace"),
    "status: ta sama wysokość linii co etykiety przy 100%",
    f"{base_line} px",
)
pixel_line = tkfont.Font(family=main.FONT, size=-12).metrics("linespace")
root.tk.call("tk", "scaling", 120 / 72)
grown_label = fresh(label).metrics("linespace")
grown_strip = fresh(strip._font).metrics("linespace")
grown_pixel = tkfont.Font(family=main.FONT, size=-12).metrics("linespace")
check(
    grown_strip == grown_label and grown_strip > base_line,
    "status: rośnie z DPI tak jak etykiety",
    f"96dpi {base_line} -> 120dpi {grown_strip} (etykieta {grown_label})",
)
check(
    grown_pixel == pixel_line,
    "kontrola: rozmiar w pikselach nie rośnie z DPI",
    f"{pixel_line} -> {grown_pixel}",
)
root.tk.call("tk", "scaling", 96 / 72)

# --- awatar nagłówka profilu rośnie ze skalą UI ---
holder = tk.Frame(root, bg=main.PANEL)
header = ui_rows.ProfileHeader(holder, "Kosmetyki", lambda: None)
check(
    header.avatar.winfo_reqwidth() == 96,
    "awatar: 96 px przy 100%",
    f"{header.avatar.winfo_reqwidth()} px",
)
ui_rows.set_scale(0.8)
header.apply_ui_scale()
check(
    header.avatar.winfo_reqwidth() == round(96 * 0.8),
    "awatar: kurczy się razem z kartą przy 80%",
    f"{header.avatar.winfo_reqwidth()} px",
)
ui_rows.set_scale(scale)
holder.destroy()

root.destroy()
print("\nWYNIK:", "OK" if not failures else f"BLEDY ({len(failures)}): {failures}")
sys.exit(0 if not failures else 1)
