"""Buduje nowe wydanie gry: exe, zip i version.json dla auto-aktualizacji.

Pierwsze uruchomienie (po utworzeniu wydania na GitHubie):
    python release.py --url "https://github.com/nick/repo/releases/latest/download/Aurumfall.exe" -n "Co nowego"

Kolejne wydania: podbij GAME_VERSION w main.py i uruchom to samo (bez --skip-build).
Samo odświeżenie zipa i version.json bez kompilacji:  python release.py --skip-build
Adres wydania można też trzymać w pliku release_url.txt (jedna linia).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
EXE_NAME = "Aurumfall.exe"
ZIP_NAME = "Aurumfall.zip"
FEED_NAME = "version.json"
URL_FILE = ROOT / "release_url.txt"


def read_version() -> tuple[str, str]:
    text = (ROOT / "main.py").read_text(encoding="utf-8")
    version = re.search(r'GAME_VERSION = "([^"]+)"', text)
    date = re.search(r'BUILD_DATE = "([^"]+)"', text)
    if not version:
        raise SystemExit("Nie znalazłem GAME_VERSION w main.py")
    return version.group(1), (date.group(1) if date else time.strftime("%Y-%m-%d"))


def build() -> None:
    print("Buduję exe (PyInstaller)…")
    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            "--onefile",
            "--windowed",
            "--name",
            "Aurumfall",
            "--icon",
            str(ROOT / "assets" / "icon.ico"),
            "--add-data",
            "assets;assets",
            "main.py",
        ],
        cwd=ROOT,
        check=True,
    )


def drop_spec() -> None:
    """PyInstaller zostawia .spec w katalogu gry — nie jest potrzebny do wydania."""
    for name in ("Aurumfall.spec", "Klikacz Monet.spec"):
        (ROOT / name).unlink(missing_ok=True)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description="Nowe wydanie Aurumfall")
    parser.add_argument("--url", help="adres pliku exe w wydaniu (feed = ten sam katalog + version.json)")
    parser.add_argument("--notes", "-n", default="", help="opis zmian widoczny w grze")
    parser.add_argument("--skip-build", action="store_true", help="tylko zip i version.json")
    parser.add_argument(
        "--channel",
        choices=("stable", "beta"),
        default="stable",
        help="kanal wydania: stable (zwykle wydanie) albo beta (pre-release z tagiem beta)",
    )
    args = parser.parse_args()

    version, date = read_version()
    exe = DIST / EXE_NAME
    if not args.skip_build:
        build()
        drop_spec()
    if not exe.is_file():
        raise SystemExit(f"Brak {exe} — najpierw zbuduj exe.")

    stored = URL_FILE.read_text(encoding="utf-8").strip() if URL_FILE.is_file() else ""
    url = (args.url or stored).strip()
    feed = ""
    if url:
        URL_FILE.write_text(url + "\n", encoding="utf-8")
        feed = url.rsplit("/", 1)[0] + "/" + FEED_NAME
        (DIST / "update_url.txt").write_text(feed + "\n", encoding="utf-8")
    else:
        print("UWAGA: brak adresu wydania (--url / release_url.txt) — auto-update nieaktywny.")

    info = {
        "version": version,
        "channel": args.channel,
        "date": date,
        "notes": args.notes or f"Aktualizacja {version}",
        "url": url,
        "size": exe.stat().st_size,
        "sha256": sha256(exe),
    }
    (DIST / FEED_NAME).write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")

    with zipfile.ZipFile(DIST / ZIP_NAME, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.write(exe, EXE_NAME)
        if feed:
            archive.write(DIST / "update_url.txt", "update_url.txt")

    print(f"\nWersja {version} ({date}) gotowa.")
    print(f"  exe:  {exe}")
    print(f"  zip:  {DIST / ZIP_NAME}")
    print(f"  feed: {DIST / FEED_NAME}")
    if feed and args.channel == "beta":
        print("\nKanał beta: wrzuć pliki do wydania z tagiem \"beta\" i zaznacz je jako pre-release.")
        print("  Wtedy kanał stable (releases/latest) go nie zobaczy, a beta tak:")
        print("  https://github.com/Trzepak48/aurumfall/releases/download/beta/version.json")
    elif feed:
        print(
            f"\nWrzuć na GitHub Release (tag v{version}): {ZIP_NAME} (to pobierają gracze), "
            f"{EXE_NAME} i {FEED_NAME} (tylko dla auto-aktualizacji)"
        )
        print(f"Adres aktualizacji: {feed}")
    else:
        print("\nPo utworzeniu wydania uruchom ponownie z --url, żeby wpisać adres.")


if __name__ == "__main__":
    main()
