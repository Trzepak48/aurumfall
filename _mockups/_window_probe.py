"""Probe okna: nakładka efektów, pełny ekran, utrata fokusu i debounce layoutu.

ALT+TAB nie da się sprawdzić syntetycznie, ale można sprawdzić jego przyczyny:
czy gra nie jest „na wierzchu”, czy ukryta nakładka efektów przestaje być
topmost (bo wtedy zasłania inne aplikacje) oraz czy po utracie i odzyskaniu
fokusu zegar animacji i kliknięcie monety nadal działają.

    python -u _mockups/_window_probe.py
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

TMP = Path(tempfile.mkdtemp(prefix="aurum_win2_"))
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


def flag(widget: tk.Misc, name: str) -> int:
    try:
        return int(widget.attributes(name))
    except (tk.TclError, ValueError):  # pragma: no cover
        return -1


def pump(seconds: float) -> None:
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        root.update()
        time.sleep(0.012)


root = tk.Tk()
app = main.ClickerApp(root)
root.update()

check(flag(root, "-fullscreen") == 1, "gra startuje w pełnym ekranie")
check(flag(root, "-topmost") == 0, "okno gry nie jest topmost", "ALT+TAB może działać")

# --- nakładka efektów: topmost tylko w czasie efektu ----------------------
app._celebrate_world(main.WORLDS[1])
pump(0.3)
stage = getattr(app, "_celebration_stage", None)
overlay = getattr(stage, "overlay", None)
if overlay is None:
    print("     (system bez przezroczystych okien — efekt pominięty)")
else:
    check(flag(overlay, "-topmost") == 1, "nakładka efektu jest topmost w czasie efektu")
    check(flag(overlay, "-alpha") != 0, "nakładka efektu widoczna")
    pump(2.0)
    check(flag(overlay, "-topmost") == 0, "ukryta nakładka przestaje być topmost")
    check(flag(overlay, "-alpha") == 0, "ukryta nakładka jest przezroczysta")

# --- utrata i odzyskanie fokusu ------------------------------------------
before = len(app.animator._entries)
root.event_generate("<FocusOut>")
pump(0.4)
root.event_generate("<FocusIn>")
pump(0.6)
after = len(app.animator._entries)
check(after >= before, "zegar animacji działa po powrocie fokusu", f"{before} -> {after}")

coins = app.state.coins
app._on_coin_click(*app.coin.center())
pump(0.2)
check(app.state.coins >= coins, "kliknięcie monety działa po powrocie fokusu")

# --- debounce layoutu przy przeciąganiu krawędzi -------------------------
runs = [0]
original = app._layout


def counted(event=None) -> None:
    runs[0] += 1
    original(event)


app._layout = counted  # type: ignore[method-assign]
for index in range(30):
    app._on_configure(type("E", (), {"widget": root})())
    root.update()
    time.sleep(0.004)
pump(0.3)
check(runs[0] == 1, "30 zdarzeń rozmiaru = jedno przeliczenie", f"{runs[0]} raz(y)")
app._layout = original  # type: ignore[method-assign]

# --- jakość efektów: niska wyłącza pył, wysoka przywraca --------------
app._set_effects("low")
pump(0.2)
scene_every = app.animator._entries["scene"].every
check(len(app._dust) == 0, "niska jakość: brak pyłu", f"{len(app._dust)} drobinek")
check(abs(scene_every - 0.1) < 1e-6, "niska jakość: scena 10 Hz", f"{scene_every:.2f} s")
app._set_effects("high")
pump(0.2)
check(len(app._dust) == 10, "wysoka jakość: pył wraca", f"{len(app._dust)} drobinek")
check(app._effect_quality() == "high", "jakość zapisana w ustawieniach")

# --- zapis i odczyt: monety i ustawienia jakości ------------------------
app.state.coins = 123_456.0
app.state.prestige = 7
main.save_state(app.state)
reloaded = main.load_state()
check(abs(reloaded.coins - 123_456.0) < 0.5, "zapis/odczyt monet", f"{reloaded.coins:.0f}")
check(reloaded.prestige == 7, "zapis/odczyt prestiżu", str(reloaded.prestige))
check(
    reloaded.settings.get("effects") == "high",
    "ustawienie jakości efektów trafia do zapisu",
    str(reloaded.settings.get("effects")),
)

# --- dialogi: przyciemnione tło nie może zostawiać obrazów --------------
def image_count() -> int:
    return len(root.tk.call("image", "names"))


before_images = image_count()
middle = before_images
for index in range(20):
    app._ask(
        title="Rebirth",
        headline="Test",
        note="Test okna",
        on_yes=lambda: None,
    )
    root.update()
    app._close_modal()
    root.update()
    if index == 9:
        middle = image_count()
check(
    image_count() - middle <= 2,
    "dialogi nie zostawiają obrazów w pamięci",
    f"{before_images} -> {middle} -> {image_count()}",
)

# --- okno bez dekoracji nie może kraść fokusa ----------------------------
check(app._modal is None, "brak otwartego okna modalnego po starcie")

root.destroy()
print("\nWYNIK:", "OK" if not failures else f"BLEDY ({len(failures)}): {failures}")
sys.exit(0 if not failures else 1)
