"""Porównuje API main.py (klasy, funkcje, metody, stałe) z HEAD i z kopią sprzed naprawy."""

from __future__ import annotations

import ast
import subprocess
from pathlib import Path


def api(source: str, label: str) -> dict[str, str]:
    """Mapa `nazwa` -> `kind` (class/def/const) z kwalifikacją klas."""
    tree = ast.parse(source)
    out: dict[str, str] = {}
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            out[node.name] = "class"
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    out[f"{node.name}.{sub.name}"] = "method"
                elif isinstance(sub, ast.ClassDef):
                    out[f"{node.name}.{sub.name}"] = "class"
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out[node.name] = "def"
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    out[target.id] = "const"
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            out[node.target.id] = "const"
    print(f"{label}: {len(out)} nazw")
    return out


head_src = subprocess.run(
    ["git", "show", "HEAD:main.py"],
    capture_output=True,
    encoding="utf-8",
    errors="replace",
    check=True,
).stdout
current_src = Path("main.py").read_text(encoding="utf-8").replace("\r\n", "\n")
backup_path = Path("_mockups/_backup_pre_repair.py")
backup_src = (
    backup_path.read_text(encoding="utf-8").replace("\r\n", "\n")
    if backup_path.exists()
    else None
)

head = api(head_src, "HEAD")
current = api(current_src, "obecny")
backup = api(backup_src, "sprzed naprawy (ze zdublowaniem)") if backup_src else None

def report(title: str, a: dict[str, str], b: dict[str, str]) -> None:
    only_a = sorted(set(a) - set(b))
    only_b = sorted(set(b) - set(a))
    print(f"\n=== {title} ===")
    print(f"tylko po lewej ({len(only_a)}):")
    for name in only_a:
        print(f"  - {name} ({a[name]})")
    print(f"tylko po prawej ({len(only_b)}):")
    for name in only_b:
        print(f"  + {name} ({b[name]})")

report("HEAD -> obecny", head, current)
if backup is not None:
    report("sprzed naprawy -> obecny", backup, current)
else:
    print("\n(brak kopii sprzed naprawy — pomijam to porównanie)")

# ile metod ma ClickerApp w każdym pliku
pairs = [("HEAD", head), ("obecny", current)]
if backup is not None:
    pairs.append(("backup", backup))
for label, mapping in pairs:
    count = sum(1 for key in mapping if key.startswith("ClickerApp.") and mapping[key] == "method")
    print(f"metody ClickerApp w {label}: {count}")
