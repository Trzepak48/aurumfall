"""Soak test: pamięć, cache grafik i animacje po wielokrotnym przejściu gry.

Gra trzyma prerenderowane obrazy w cache — jeśli klucz zależy od zmiennej
wartości, cache rośnie bez końca i pamięć cieknie. Ten skrypt przepuszcza
kilkaset cykli klikania, zakładek, celebracji i odświeżeń i sprawdza, że
rozmiar cache oraz zbiór roboczy procesu przestają rosnąć.

    python -u _mockups/_soak_probe.py [cykle]
"""

from __future__ import annotations

import ctypes
import sys
import tempfile
import time
import tkinter as tk
from ctypes import wintypes
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import main  # noqa: E402
import ui_gfx  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="aurum_soak_"))
main.SAVE_FILE = TMP / "save.json"
main.LEGACY_SAVE_FILE = TMP / "legacy.json"
main.PROGRESS_FILE = TMP / "progress.json"
main.rotate_save_backup = lambda: None
main.save_state_async = lambda *a, **k: None
for attr in ("start_account_sync", "sync_account_async", "push_leaderboard"):
    if hasattr(main, attr):
        setattr(main, attr, lambda *a, **k: None)


class Counters(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD),
        ("PageFaultCount", wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]


KERNEL32 = ctypes.WinDLL("kernel32", use_last_error=True)
KERNEL32.GetCurrentProcess.restype = wintypes.HANDLE
PSAPI = ctypes.WinDLL("psapi", use_last_error=True)
PSAPI.GetProcessMemoryInfo.argtypes = [
    wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD
]
PSAPI.GetProcessMemoryInfo.restype = wintypes.BOOL


def rss_mb() -> float:
    counters = Counters()
    counters.cb = ctypes.sizeof(counters)
    ok = PSAPI.GetProcessMemoryInfo(
        KERNEL32.GetCurrentProcess(), ctypes.byref(counters), counters.cb
    )
    if not ok:
        raise OSError(f"GetProcessMemoryInfo: {ctypes.get_last_error()}")
    return counters.WorkingSetSize / (1024 * 1024)


cycles = int(sys.argv[1]) if len(sys.argv) > 1 else 240
tabs = ("upgrades", "worlds", "quests", "achievements", "stats", "settings", "upgrades")

root = tk.Tk()
app = main.ClickerApp(root)
root.update()
app.state.coins = 5_000_000.0
app.refresh()
root.update()

failures: list[str] = []


def check(ok: bool, label: str, detail: str = "") -> None:
    print(("OK   " if ok else "BLAD ") + label + (f" [{detail}]" if detail else ""))
    if not ok:
        failures.append(label)


def tk_images() -> int:
    return len(root.tk.call("image", "names"))


def tk_fonts() -> int:
    return len(root.tk.call("font", "names"))


import gc  # noqa: E402
from collections import Counter  # noqa: E402

gc.collect()
base_types = Counter(type(obj).__name__ for obj in gc.get_objects())

samples: list[tuple[float, int]] = []
started = time.perf_counter()
# rozgrzewka: zakładki i ich grafiki powstają leniwie, więc pierwsze wejścia
# na nie to budowa cache, a nie wyciek — mierzymy dopiero stan po rozgrzewce
for tab in tabs:
    app._select_tab(tab)
    root.update()
warm_cache = ui_gfx.cache_size()
warm_rss = rss_mb()
images: list[int] = [tk_images()]
fonts: list[int] = [tk_fonts()]
print(f"po rozgrzewce: {warm_rss:.1f} MB, cache {warm_cache}")
for index in range(cycles):
    tab = tabs[index % len(tabs)]
    app._select_tab(tab)
    app._on_coin_click(*app.coin.center())
    if index % 7 == 0:
        app._celebrate("star", "Rebirth", "+12 pkt prestiżu · +36 ✦")
    if index % 11 == 0:
        app._toast("Zapisywanie postępu na koncie…")
    root.update()
    if index % 20 == 0:
        samples.append((rss_mb(), ui_gfx.cache_size()))
        images.append(tk_images())
        fonts.append(tk_fonts())

# co rośnie w pamięci: po cyklach porównujemy typy żywych obiektów
gc.collect()
final_types = Counter(type(obj).__name__ for obj in gc.get_objects())
grown = [
    (name, final_types[name] - base_types[name])
    for name in final_types
    if final_types[name] - base_types[name] > 50
]
grown.sort(key=lambda item: -item[1])
if grown:
    print("największe przyrosty obiektów:", ", ".join(f"{n} +{c}" for n, c in grown[:6]))

elapsed = time.perf_counter() - started
growth = samples[-1][0] - samples[0][0]
cache_growth = samples[-1][1] - samples[0][1]
print(f"cykle: {cycles} w {elapsed:.1f} s  ({cycles / max(elapsed, 0.01):.1f} cykli/s)")
print("pamięć [MB] / cache:", ", ".join(f"{mem:.1f}/{size}" for mem, size in samples))
print("obrazy Tk:", images)
print("fonty Tk:", fonts)
check(
    max(fonts[2:]) - fonts[2] <= 8,
    "fonty Tk: brak wycieku po rozgrzewce",
    f"{fonts[0]} -> {fonts[-1]}",
)
check(
    max(images[2:]) - images[2] <= 4,
    "obrazy Tk: brak wycieku po rozgrzewce",
    f"{images[0]} -> {images[-1]} (max {max(images)})",
)
check(growth < 40.0, "pamięć: wzrost poniżej 40 MB", f"{growth:+.1f} MB")
check(
    cache_growth <= 12,
    "cache grafik: stabilny po rozgrzewce",
    f"{samples[0][1]} -> {samples[-1][1]}",
)
check(
    app.celebration is not None and app.celebration._t >= 0,
    "celebracja: karta żyje po cyklach",
)
check(len(app._stars) == 0 if hasattr(app, "_stars") else True, "brak powrotu warstwy gwiazd")

root.destroy()
print("\nWYNIK:", "OK" if not failures else f"BLEDY ({len(failures)}): {failures}")
sys.exit(0 if not failures else 1)
