from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .storage import path_size

HOME = Path.home()

# Relatívne k HOME, alebo absolútne
DELETABLE: list[tuple[str, str, str]] = [
    ("Používateľské cache", str(HOME / "Library/Caches"), "Cache aplikácií — znova sa vytvorí"),
    ("Používateľské logy", str(HOME / "Library/Logs"), "Staré logy"),
    ("Xcode DerivedData", str(HOME / "Library/Developer/Xcode/DerivedData"), "Build cache Xcode"),
    ("Xcode Archives (staré)", str(HOME / "Library/Developer/Xcode/Archives"), "Ak nepotrebuješ staré archívy"),
    ("iOS DeviceSupport", str(HOME / "Library/Developer/Xcode/iOS DeviceSupport"), "Symboly starých iOS verzií"),
    ("Homebrew cache", str(HOME / "Library/Caches/Homebrew"), "Stiahnuté fľaše"),
    ("pip cache", str(HOME / "Library/Caches/pip"), "Python wheel cache"),
    ("npm cache", str(HOME / ".npm/_cacache"), "npm balíčky"),
    ("Yarn cache", str(HOME / "Library/Caches/Yarn"), "Yarn cache"),
    ("pnpm store (cache)", str(HOME / "Library/Caches/pnpm"), "pnpm cache"),
    ("Cursor cache", str(HOME / "Library/Application Support/Cursor/Cache"), "Cache editora"),
    ("Chrome cache", str(HOME / "Library/Caches/Google/Chrome"), "Cache prehliadača"),
    ("Safari cache", str(HOME / "Library/Caches/com.apple.Safari"), "Cache Safari"),
    ("Kôš", str(HOME / ".Trash"), "Už vyhodené súbory"),
    ("Xcode cache", str(HOME / "Library/Caches/com.apple.dt.Xcode"), "Xcode cache"),
]

PROTECTED: list[tuple[str, str, str]] = [
    ("macOS System", "/System", "SIP — systém jadra"),
    ("Unix usr", "/usr", "Nástroje a knižnice OS"),
    ("bin", "/bin", "Základné príkazy"),
    ("sbin", "/sbin", "Systémové príkazy"),
    ("Library (systém)", "/Library", "Zdieľané knižnice a frameworky"),
    ("Applications", "/Applications", "Nainštalované appky — maž jednotlivo vedome"),
    ("Kľúčenky", str(HOME / "Library/Keychains"), "Heslá a certifikáty"),
    ("Mail", str(HOME / "Library/Mail"), "Pošta"),
    ("Messages", str(HOME / "Library/Messages"), "iMessage história"),
    ("Fotky", str(HOME / "Pictures/Photos Library.photoslibrary"), "Knižnica Fotiek"),
    ("Predvoľby", str(HOME / "Library/Preferences"), "Nastavenia aplikácií"),
    ("LaunchAgents", str(HOME / "Library/LaunchAgents"), "Prihlasovacie služby"),
    ("iCloud Drive", str(HOME / "Library/Mobile Documents"), "iCloud dáta"),
    ("TCC / súkromie", str(HOME / "Library/Application Support/com.apple.TCC"), "Oprávnenia aplikácií"),
]


SKIP_SIZE = {"/System", "/usr", "/bin", "/sbin", "/Library", "/Applications"}


def _row(label: str, path: str, note: str, risk: str, timeout: int = 12) -> dict:
    p = Path(path)
    exists = p.exists()
    if exists and path in SKIP_SIZE:
        size = 0
    else:
        size = path_size(p, timeout=timeout) if exists else 0
    return {
        "label": label,
        "path": path,
        "note": note,
        "risk": risk,
        "exists": exists,
        "size": size,
        "skip_size": path in SKIP_SIZE,
    }


def scan_deletable() -> list[dict]:
    with ThreadPoolExecutor(max_workers=6) as pool:
        rows = list(pool.map(lambda t: _row(t[0], t[1], t[2], "safe", timeout=35), DELETABLE))
    rows = [r for r in rows if r["exists"]]
    rows.sort(key=lambda r: r["size"], reverse=True)
    return rows


def scan_protected() -> list[dict]:
    with ThreadPoolExecutor(max_workers=6) as pool:
        rows = list(pool.map(lambda t: _row(t[0], t[1], t[2], "protected", timeout=6), PROTECTED))
    rows.sort(key=lambda r: (not r["exists"], -r["size"]))
    return rows
