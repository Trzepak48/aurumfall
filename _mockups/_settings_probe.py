"""Sprawdza, że przebudowane Ustawienia nadal robią wszystko, co robiły."""

from __future__ import annotations

import sys
import tempfile
import time
import tkinter as tk
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import main  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="aurum_setprobe_"))
main.SAVE_FILE = TMP / "save.json"
main.LEGACY_SAVE_FILE = TMP / "legacy.json"
main.PROGRESS_FILE = TMP / "progress.json"
main.rotate_save_backup = lambda: None
main.save_state_async = lambda *a, **k: None
for attr in ("start_account_sync", "sync_account_async", "push_leaderboard"):
    if hasattr(main, attr):
        setattr(main, attr, lambda *a, **k: None)

root = tk.Tk()
app = main.ClickerApp(root)
root.report_callback_exception = lambda *info: traceback.print_exception(*info)
sys.excepthook = lambda *info: traceback.print_exception(*info)


def pump(seconds: float = 0.25) -> None:
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        root.update()
        time.sleep(0.012)


app._select_tab("settings")
pump(0.4)
ok = True


def check(name: str, condition: bool, extra: str = "") -> None:
    global ok
    print(("OK   " if condition else "BŁĄD ") + name + (f" [{extra}]" if extra else ""))
    ok = ok and condition


# 1. przełączniki
check("przełączniki: 6 kart", len(app.setting_switches) == 6, str(len(app.setting_switches)))
# kliknięcie przełącznika = ścieżka _toggle, która woła _on_setting
switch = app.setting_switches["sound"]
switch._toggle(None)
pump(0.15)
check("dźwięki: klik wyłącza", app.state.settings.get("sound") is False,
      str(app.state.settings.get("sound")))
switch._toggle(None)
pump(0.15)
check("dźwięki: klik włącza", app.state.settings.get("sound") is True,
      str(app.state.settings.get("sound")))

# 2. skala interfejsu (w obie strony)
check("skala: chipy 80..125", sorted(app.scale_buttons) == list(main.UI_SCALES),
      str(sorted(app.scale_buttons)))
app._set_ui_scale(80)
pump(0.3)
check("skala 80: karty nadal są", len(app.setting_switches) == 6)
check("skala 80: aktywny chip", app.scale_buttons[80]._active)
app._set_ui_scale(100)
pump(0.3)
check("skala 100: aktywny chip", app.scale_buttons[100]._active)

# 3. język
app._set_language("en")
pump(0.5)
check("język en: zakładka przebudowana", len(app.setting_switches) == 6)
app._select_tab("settings")
pump(0.2)
app._set_language("pl")
pump(0.5)
app._select_tab("settings")
pump(0.3)

# 4. głośność
app._on_volume_preview(60)
pump(0.1)
check("głośność: wartość na karcie", app.volume_card._value_text == "60%",
      app.volume_card._value_text)
app._on_sfx_preview(30)
pump(0.1)
check("efekty: wartość na karcie", app.sfx_card._value_text == "30%", app.sfx_card._value_text)

# 5. zapis
before = app.save_status
app._save_now()
pump(0.2)
check("zapis: plik powstał", main.SAVE_FILE.exists(), str(main.SAVE_FILE.exists()))

# 6. konto (bez logowania) i statusy
app._refresh_account_ui()
pump(0.1)
check("konto: status wpisany", bool(app.account_card._status_text),
      app.account_card._status_text[:40])
vis = {k: bool(b.winfo_manager()) for k, b in app.account_buttons.items()}
check("konto: widać Załóż/Zaloguj", vis.get("register") and vis.get("login"), str(vis))
check("konto: ukryte Wyloguj", not vis.get("logout"), str(vis))

# 7. kod twórcy
app.creator_entry.insert(0, "abc")
app._redeem_creator_code()
check("kod: podpowiedź bez konta", "Zaloguj" in app.creator_card._status_text,
      app.creator_card._status_text[:40])

# 8. aktualizacje
app._set_update_status("test statusu", main.INFO)
pump(0.1)
check("aktualizacje: status", app.update_card._status_text == "test statusu",
      app.update_card._status_text)

# 9. wpis adresu aktualizacji
app.update_entry.delete(0, "end")
app.update_entry.insert(0, "https://example.com/version.json")
app._on_update_feed()
pump(0.1)
check("aktualizacje: adres zapisany",
      app.state.settings.get("update_feed") == "https://example.com/version.json",
      str(app.state.settings.get("update_feed")))

print("WYNIK:", "OK" if ok else "SĄ BŁĘDY")
root.destroy()
