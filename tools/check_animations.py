"""Smoke test systemu animacji: cykl zycia efektow i brak resztek na plotnach."""
import os
import sys
import time
import tkinter as tk

sys.path.insert(0, r"C:/Users/domin/.config/freebuff-desktop/local-projects/d9cd7d1b-eaa3-468b-b972-5c2d2ac7a236")
os.chdir(r"C:/Users/domin/.config/freebuff-desktop/local-projects/d9cd7d1b-eaa3-468b-b972-5c2d2ac7a236")
import main  # noqa: E402

import pathlib  # noqa: E402
import tempfile  # noqa: E402

_temp = pathlib.Path(tempfile.mkdtemp(prefix="aurumfall_test_"))
main.SAVE_FILE = _temp / "save.json"
main.PROGRESS_FILE = _temp / "progress.json"
main.rotate_save_backup = lambda: None
main.account_push = lambda *a, **k: {"stored": 1, "rev": 1}
main.account_pull = lambda *a, **k: {}
main.fetch_update_info = lambda *a, **k: {}
main.pick_update_info = lambda *a, **k: ({}, "", "")
main.post_report = lambda *a, **k: None
def _log_anim(text):
    if "animacja" in text:
        print("ANIM-ERROR:", text, file=sys.stderr)
main.append_error_log = _log_anim


class DummyAudio:
    def __init__(self, *a, **k):
        pass

    def __getattr__(self, name):
        return lambda *a, **k: None


main.Audio = DummyAudio
main.ClickerApp._send_report = lambda self, *a, **k: None
def _show(self, t, e, tb):  # noqa: ANN001
    import traceback as _tb
    _tb.print_exception(t, e, tb)
main.ClickerApp._on_unhandled = _show
main.ClickerApp._on_tk_error = _show
sys.excepthook = lambda t, e, tb: _show(None, t, e, tb)

failures = []


def check(name, ok, detail=""):
    print(("OK   " if ok else "FAIL ") + name + ((" :: " + detail) if detail else ""))
    if not ok:
        failures.append(name + " " + detail)


def pump(root, seconds, step=0.01):
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        root.update()
        time.sleep(step)


root = tk.Tk()
app = main.ClickerApp(root)
pump(root, 0.6)

# --- 1. rejestracja animacji ---
check("animator: klucze gry", {"game", "scene", "avatar"} <= set(app.animator._order),
      str(app.animator._order))
check("animator: brak duplikatow", len(app.animator._order) == len(set(app.animator._order)))

# --- 2. moneta: powtarzalne efekty, zero resztek ---
coin = app.coin
base = len(coin.find_all())
for _ in range(40):
    app._on_coin_click(coin.center()[0], coin.center()[1])
pump(root, 3.2)
after = len(coin.find_all())
check("moneta: elementy wracaja do bazy", after == base, f"{base} -> {after}")
check("moneta: brak unoszacych sie liczb", len(coin.find_withtag("float")) == 0,
      str(len(coin.find_withtag("float"))))
check("moneta: brak fal", not coin._ripples, str(len(coin._ripples)))
check("moneta: brak czastek", not coin._particles, str(len(coin._particles)))

# --- 3. celebracja swiata ---
app.state.coins = 1e18
worlds_before = 0
try:
    app._celebrate_world(main.WORLDS[1])
    pump(root, 0.45)
    check("celebracja: nakladka istnieje", app._celebration is not None)
    overlay = app._celebration.overlay if app._celebration else None
    canvas = app._celebration.canvas if app._celebration else None
    if canvas is not None:
        check("celebracja: karta na plotnie", len(canvas.find_withtag("cele_card")) == 7,
              str(len(canvas.find_withtag("cele_card"))))
    if overlay is not None:
        check("celebracja: nakladka widoczna",
              float(overlay.attributes("-alpha")) == 1.0,
              str(overlay.attributes("-alpha")))
    if app._celebration is not None:
        app._celebration._finish()
    pump(root, 0.3)
    check("celebracja: obiekt sprzatniety", app._celebration is None)
    check("celebracja: nakladka ukryta",
          overlay is None or float(overlay.attributes("-alpha")) == 0.0)
    check("celebracja: brak wpisu w zegarze",
          not any(k.startswith("celebration:") for k in app.animator._order))
    # drugi efekt korzysta z tej samej puli: brak kosztownego tworzenia okna
    first_overlay = overlay
    t0 = time.perf_counter()
    second = main.WorldCelebration(app, main.WORLDS[1])
    app._celebration = second
    start_ms = (time.perf_counter() - t0) * 1000
    pump(root, 0.12)
    check("celebracja: pula okna uzyta ponownie",
          second is not None and second.overlay is first_overlay)
    check("celebracja: start bez zamrozenia", start_ms < 80, f"{start_ms:.0f} ms")
    if second is not None:
        second._finish()
    pump(root, 0.2)
    check("celebracja: po drugim efekcie czysto", app._celebration is None)
except Exception as exc:  # noqa: BLE001
    check("celebracja: wyjatek", False, repr(exc))

# --- 3b. cinematic: odkrycie po zakupie i osobna podroz ---
try:
    import ui_cinematic

    app.state.coins = 1e30
    app.state.prestige = 999
    app.state.worlds = ["earth"]
    app.state.world_id = "earth"
    app.select_world("moon")
    # scena powstaje po jednej klatce pulsowania karty swiata
    pump(root, 0.05)
    reveal = app._cinematic
    # klatka jest gotowa od razu po powstaniu sceny; pompowanie zegara po
    # zakupie trwa dluzej (przebudowa planszy) i moze domknac scene
    photo_ok = reveal is not None and reveal._photo is not None
    item_ok = reveal is not None and reveal._image_item is not None
    tracked = any(k.startswith("cinematic:") for k in app.animator._order)
    painted = len(reveal.canvas.find_withtag(ui_cinematic.TAG)) if reveal else 0
    check("cinematic: klatka złożona", photo_ok and item_ok)
    check("cinematic: wpis w zegarze", tracked)
    check("cinematic: obraz na plotnie", painted >= 1, str(painted))
    reveal.finish()
    pump(root, 0.3)
    check("cinematic: po odkryciu czysto", app._cinematic is None)
    # podroz: wybor posiadanego swiata to inna, krotsza scena
    app.state.worlds = ["earth", "moon"]
    app.state.world_id = "earth"
    app.select_world("moon")
    # scena powstaje po jednej klatce pulsowania karty swiata
    pump(root, 0.05)
    travel = app._cinematic
    check("cinematic: podroz po zmianie swiata",
          isinstance(travel, ui_cinematic.WorldTravel))
    # scena powstaje synchronicznie, a przebudowa planszy moze trwac
    # ponad sekunde, wiec nie pompujemy zegara przed tym sprawdzeniem
    pump(root, 0.10)
    if travel is not None:
        check("cinematic: podroz krotsza od odkrycia",
              travel.duration < ui_cinematic.REVEAL_TIME["moon"],
              f"{travel.duration:.2f}s")
        travel.finish()
    pump(root, 0.3)
    check("cinematic: po podrozy czysto", app._cinematic is None)
    check("cinematic: brak wpisow w zegarze",
          not any(k.startswith("cinematic:") for k in app.animator._order))
except Exception as exc:  # noqa: BLE001
    check("cinematic: wyjatek", False, repr(exc))

# --- 4. przebudowa UI: jezyk PL->EN->PL bez dublowania petli ---
try:
    app._set_language("en")
    pump(root, 0.4)
    app._set_language("pl")
    pump(root, 0.6)
    keys = [k for k in app.animator._order if k in ("game", "scene", "avatar")]
    check("przebudowa: po jednym wpisie gry", len(keys) == len(set(keys)) == 3, str(keys))
    check("przebudowa: brak duplikatow kluczy",
          len(app.animator._order) == len(set(app.animator._order)), str(app.animator._order))
except Exception as exc:  # noqa: BLE001
    check("przebudowa: wyjatek", False, repr(exc))

# --- 5. zakladki, hover, przelaczniki, toast, tlo ---
try:
    for tab in ("worlds", "quests", "achievements", "players", "stats", "settings", "upgrades"):
        app._select_tab(tab)
        pump(root, 0.12)
    check("zakladki: wszystkie otwarte", len(app.tabs) >= 7, str(len(app.tabs)))
    app._toast("test")
    app._toast("test 2")
    pump(root, 0.5)
    check("toast: jedna animacja", sum(1 for k in app.animator._order if k == "toast") <= 1)
    row = next(iter(app.rows.values()))
    row._on_enter(None)
    row.pulse()
    pump(root, 0.7)
    row._on_leave(None)
    pump(root, 0.3)
    check("wiersz: brak animacji po zakonczeniu",
          not app.animator.running(f"row-pulse:{id(row)}"))
    row._on_enter(None)
    pump(root, 0.2)
    check("wiersz: hover bez animacji w tle", not app.animator.running(f"row-hover:{id(row)}"))
    row._on_leave(None)
    pump(root, 0.3)
except Exception as exc:  # noqa: BLE001
    check("zakladki/hover: wyjatek", False, repr(exc))

# --- 6. przelacznik i zlota moneta ---
try:
    app._select_tab("settings")
    pump(root, 0.3)
    switches = list(app.setting_switches.values())
    if switches:
        sw = switches[0]
        sw.set(not sw._value)
        pump(root, 0.4)
        check("przelacznik: animacja konczy sie", not app.animator.running(f"toggle:{id(sw)}"))
    app._spawn_golden()
    pump(root, 0.4)
    check("zlota moneta: animacja dziala", app.animator.running(f"golden:{id(app.golden_coin)}"))
    app._hide_golden()
    pump(root, 0.2)
    check("zlota moneta: po ukryciu zero elementow",
          len(app.golden_coin.canvas.find_all()) == 0,
          str(len(app.golden_coin.canvas.find_all())))
    check("zlota moneta: wpis usuniety",
          not app.animator.running(f"golden:{id(app.golden_coin)}"))
except Exception as exc:  # noqa: BLE001
    check("zlota moneta: wyjatek", False, repr(exc))

# --- 7. dlugi soak pod obciazeniem ---
try:
    objects = len(root.tk.call("info", "commands"))
    backdrop_items = len(app.backdrop.find_all())
    app._select_tab("upgrades")
    pump(root, 1.0)
    for cycle in range(6):
        for _ in range(12):
            app._on_coin_click(app.coin.center()[0], app.coin.center()[1])
        app._toast(f"soak {cycle}")
        pump(root, 0.45)
    pump(root, 3.0)
    objects2 = len(root.tk.call("info", "commands"))
    backdrop2 = len(app.backdrop.find_all())
    check("soak: brak narastania obiektow Tcl", objects2 - objects < 400,
          f"{objects} -> {objects2}")
    check("soak: tlo bez resztek", backdrop2 == backdrop_items,
          f"{backdrop_items} -> {backdrop2}")
    check("soak: moneta bez resztek", len(app.coin.find_all()) == base,
          f"{base} -> {len(app.coin.find_all())}")
    check("soak: zegar bez duplikatow",
          len(app.animator._order) == len(set(app.animator._order)))
except Exception as exc:  # noqa: BLE001
    check("soak: wyjatek", False, repr(exc))

# --- 8. autozapis (prawdziwy zapis, ale do katalogu tymczasowego) ---
try:
    import json
    import time as _time
    main._last_push = _time.time()
    app._autosave()
    deadline = _time.perf_counter() + 6.0
    while _time.perf_counter() < deadline and not main.SAVE_FILE.exists():
        pump(root, 0.1)
    check("autozapis: plik zapisu powstaje", main.SAVE_FILE.exists(), str(main.SAVE_FILE))
    ok_json = False
    if main.SAVE_FILE.exists():
        try:
            ok_json = isinstance(json.loads(main.SAVE_FILE.read_text(encoding="utf-8")), dict)
        except ValueError:
            ok_json = False
    check("autozapis: poprawny JSON", ok_json)
    check("autozapis: plik postepu", main.PROGRESS_FILE.exists(), str(main.PROGRESS_FILE))
    deadline = _time.perf_counter() + 6.0
    while (
        _time.perf_counter() < deadline
        and main._SAVE_WORKER is not None
        and main._SAVE_WORKER.is_alive()
    ):
        pump(root, 0.05)
    check("autozapis: watek zakonczony",
          main._SAVE_WORKER is None or not main._SAVE_WORKER.is_alive())
except Exception as exc:  # noqa: BLE001
    check("autozapis: wyjatek", False, repr(exc))

# --- 9. zamkniecie ---
try:
    app._on_close()
    check("zamkniecie: bez wyjatku", True)
except Exception as exc:  # noqa: BLE001
    check("zamkniecie: wyjatek", False, repr(exc))

print("\nWYNIK:", "OK" if not failures else f"{len(failures)} BLEDOW")
for f in failures:
    print("  -", f)
sys.exit(1 if failures else 0)
