"""Harness okien: walidacja konta i odzyskiwania + otwarcie pozostałych okien."""

from __future__ import annotations

import sys
import tempfile
import time
import tkinter as tk
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import main  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="aurum_dlgprobe_"))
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
for index in (1, 2):
    fake_backup_path(index).write_text("{}", encoding="utf-8")

main.account_snapshots = lambda token, timeout=0: {
    "snapshots": [
        {"rev": 3, "saved_at": time.time() - 600, "coins": 1200},
        {"rev": 2, "saved_at": time.time() - 7200, "coins": 900},
    ]
}

root = tk.Tk()
app = main.ClickerApp(root)
problems: list[str] = []


def pump(seconds: float = 0.3) -> None:
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        root.update()
        time.sleep(0.01)


def check(name: str, ok: bool, detail: str = "") -> None:
    print(("OK   " if ok else "BŁĄD ") + name + (f" [{detail}]" if detail else ""))
    if not ok:
        problems.append(name)


pump(0.4)
# --- konto ---
app._open_account_window()
pump(0.4)
check("konto: okno otwarte", bool(app._account_dialog and app._account_dialog.winfo_exists()))
check("konto: pola istnieją", app.account_name_entry is not None)
app.account_name_entry.delete(0, "end")
app.account_name_entry.insert(0, "ab")
app._submit_account("login")
pump(0.3)
check(
    "konto: walidacja nazwy",
    "3" in app.account_dialog_error.cget("text") or "Nazwa" in app.account_dialog_error.cget("text"),
    app.account_dialog_error.cget("text"),
)
app.account_name_entry.delete(0, "end")
app.account_name_entry.insert(0, "gracz")
app.account_password_entry.delete(0, "end")
app.account_password_entry.insert(0, "123")
app._submit_account("login")
pump(0.3)
check(
    "konto: walidacja hasła",
    "6" in app.account_dialog_error.cget("text"),
    app.account_dialog_error.cget("text"),
)
check(
    "konto: przyciski pigułek",
    all(hasattr(btn, "set_enabled") for btn in app.account_dialog_buttons.values()),
)
app._open_recover_window()  # z otwartego okna konta (link "Nie pamiętam hasła")
pump(0.4)
check("konto: przycisk odzyskiwania otwiera okno", bool(app._recover_dialog))
app._close_recover_window()
app._close_account_window()
pump(0.2)
check("konto: okno zamknięte", app._account_dialog is None)

# --- odzyskiwanie ---
app._open_recover_window()
pump(0.4)
app.recover_name_entry.delete(0, "end")
app.recover_name_entry.insert(0, "gr")
app._submit_recover()
pump(0.2)
check("odzysk: walidacja nazwy", "3" in app.recover_dialog_error.cget("text"))
app.recover_name_entry.delete(0, "end")
app.recover_name_entry.insert(0, "gracz")
app.recover_code_entry.insert(0, "1234")
app.recover_password_entry.insert(0, "haslo123")
app._submit_recover()
pump(0.2)
check("odzysk: walidacja kodu", "12" in app.recover_dialog_error.cget("text"))
check(
    "odzysk: przyciski pigułek",
    all(hasattr(btn, "set_enabled") for btn in app.recover_dialog_buttons.values()),
)
app._close_recover_window()

# --- kopie zapisu / migawki / kod odzyskiwania: płyta DialogPanel i wiersze-karty ---
def toplevels() -> list[tk.Toplevel]:
    return [c for c in app.root.winfo_children() if isinstance(c, tk.Toplevel) and c.winfo_exists()]


def cards_in(win: tk.Toplevel) -> tuple[bool, int]:
    panels = [w for w in win.winfo_children() if isinstance(w, main.ui_rows.DialogPanel)]
    if not panels:
        return False, 0
    rows = [w for w in panels[0].body.winfo_children() if isinstance(w, main.ui_rows.DialogRow)]
    return True, len(rows)


app._open_backups()
pump(0.5)
wins = toplevels()
has_panel, rows = cards_in(wins[-1]) if wins else (False, 0)
check("kopie: płyta DialogPanel", has_panel)
check("kopie: dwa wiersze-karty", rows == 2, str(rows))
for win in wins:
    win.destroy()
pump(0.2)

app.state.account = {"token": "probe-token", "name": "gracz"}
app._open_snapshots()
pump(1.8)
win = app._snapshots_dialog
check("migawki: okno otwarte", bool(win and win.winfo_exists()))
has_panel, rows = cards_in(win) if win is not None else (False, 0)
check("migawki: płyta DialogPanel", has_panel)
check("migawki: dwa wiersze-karty", rows == 2, str(rows))
app._close_snapshots_window()
pump(0.2)
check("migawki: okno zamknięte", app._snapshots_dialog is None)

app._show_recovery_code("AUR7-F2K9-QDM4-XLP2-R8V6")
pump(0.4)
win = app._code_dialog
check("kod: okno otwarte", bool(win and win.winfo_exists()))
check(
    "kod: pole czytelne i skopiowane",
    app._code_entry is not None and app._code_entry.get().startswith("AUR7-"),
)
app._close_code_window()
pump(0.2)
check("kod: okno zamknięte", app._code_dialog is None)

# --- sklep prestiżu: płyta DialogPanel, wiersze-karty, zakup z karty ---
app.state.prestige = 9
app.state.prestige_spent = 0
app.state.perks.clear()
app._open_perks()
pump(0.5)
wins = toplevels()
win = wins[-1] if wins else None
has_panel, rows = cards_in(win) if win is not None else (False, 0)
check("prestiż: płyta DialogPanel", has_panel)
check("prestiż: pięć wierszy-kart", rows == len(main.PERKS), str(rows))
panel = [w for w in win.winfo_children() if isinstance(w, main.ui_rows.DialogPanel)][0]
row = [w for w in panel.body.winfo_children() if isinstance(w, main.ui_rows.DialogRow)][0]
row.event_generate("<Button-1>", x=20, y=20)
pump(0.3)
check("prestiż: klik w kartę kupuje poziom", app.state.perk_level(main.PERKS[0].id) == 1)
for win in wins:
    win.destroy()
pump(0.2)

app.state.perks.clear()
app.state.prestige = 0
app.state.prestige_spent = 0
app._open_perks()
pump(0.5)
wins = toplevels()
panel = [w for w in wins[-1].winfo_children() if isinstance(w, main.ui_rows.DialogPanel)][0]
rows_w = [w for w in panel.body.winfo_children() if isinstance(w, main.ui_rows.DialogRow)]
check("prestiż: bez punktów karty zablokowane", all(not w._enabled for w in rows_w))
for win in wins:
    win.destroy()
pump(0.2)

# --- kosmetyki: karty przedmiotów i zakup z karty ---
def find_all(widget: tk.Misc, cls: type) -> list:
    found: list = []
    for child in widget.winfo_children():
        if isinstance(child, cls):
            found.append(child)
        found.extend(find_all(child, cls))
    return found


app.state.gems = 500
app._open_cosmetics()
pump(1.0)
win = toplevels()[-1]
cards = find_all(win, main.ui_rows.CosmeticCard)
check("kosmetyki: karty przedmiotów na płótnie", len(cards) > 0, str(len(cards)))
buyable = [c for c in cards if c._action_text in ("Kup", "Buy") and c._action_enabled]
if buyable:
    before = app.state.gems
    buyable[0].event_generate("<Button-1>", x=10, y=10)
    pump(0.5)
    check("kosmetyki: klik w kartę kupuje", app.state.gems < before, f"{before} -> {app.state.gems}")
else:
    check("kosmetyki: jest karta do kupienia", False)
for win in toplevels():
    win.destroy()
pump(0.2)

# --- pomoc (F1) i okienka modalne na płycie ---
app._show_help()
pump(0.5)
win = app._help_dialog
check("pomoc: okno otwarte", bool(win and win.winfo_exists()))
has_panel, rows = cards_in(win) if win is not None else (False, 0)
check("pomoc: płyta DialogPanel", has_panel)
check("pomoc: sześć wierszy skrótów", rows == 6, str(rows))
if win is not None:
    win.destroy()
pump(0.3)
check("pomoc: okno zapomniane", app._help_dialog is None)

app._show_welcome(12500, 3600)
pump(0.5)
overlay = app._modal
panel = None
if overlay is not None and overlay.winfo_exists():
    panels = [w for w in overlay.winfo_children() if isinstance(w, main.ui_rows.DialogPanel)]
    panel = panels[0] if panels else None
check("modal: płyta DialogPanel", panel is not None)
pills = find_all(overlay, main.ui_rows.PillButton) if overlay is not None else []
check("modal: pigułki zamiast BuyButton", len(pills) == 1, str(len(pills)))
app._close_modal()
pump(0.3)
check("modal: zamknięty", app._modal is None)

# --- pozostałe okna (sam montaż, bez sieci) ---
for label, opener in (
    ("kopie zapisu", getattr(app, "_open_backups", None)),
    ("migawki", getattr(app, "_open_snapshots", None)),
    ("kosmetyki", getattr(app, "_open_cosmetics", None)),
    ("pomoc", getattr(app, "_open_help", None)),
):
    if opener is None:
        print(f"—    {label}: brak metody")
        continue
    try:
        opener()
        pump(0.4)
        print(f"OK   {label}: otwarte")
        for child in list(app.root.winfo_children()):
            if isinstance(child, tk.Toplevel) and child.winfo_exists():
                child.destroy()
        pump(0.2)
    except Exception as exc:  # noqa: BLE001 - diagnostyka harnessu
        print(f"BŁĄD {label}: {exc!r}")
        problems.append(label)

print("WYNIK: OK" if not problems else "WYNIK: " + ", ".join(problems))
root.destroy()
