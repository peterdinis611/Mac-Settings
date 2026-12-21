from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .breakdown import CACHE_ROOT, LOG_ROOT, is_cache_or_log_child, scan_app_folders
from .control import CancelToken
from .storage import path_size

HOME = Path.home()
TRASH = HOME / ".Trash"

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


def _row(
    label: str,
    path: str,
    note: str,
    risk: str,
    timeout: int = 12,
    cancel: CancelToken | None = None,
) -> dict:
    p = Path(path)
    exists = p.exists()
    if exists and path in SKIP_SIZE:
        size = 0
    else:
        size = path_size(p, timeout=timeout, cancel=cancel) if exists else 0
    return {
        "label": label,
        "path": path,
        "note": note,
        "risk": risk,
        "exists": exists,
        "size": size,
        "skip_size": path in SKIP_SIZE,
    }


def _covered_by_breakdown(path: str) -> bool:
    target = Path(path)
    try:
        resolved = target.expanduser().resolve()
    except OSError:
        resolved = target.expanduser()
    for root in (CACHE_ROOT, LOG_ROOT):
        try:
            base = root.expanduser().resolve()
        except OSError:
            base = root.expanduser()
        if resolved == base:
            return True
        try:
            resolved.relative_to(base)
            return True
        except ValueError:
            continue
    return False


def scan_deletable(cancel: CancelToken | None = None) -> list[dict]:
    if cancel:
        cancel.check()
    rows = scan_app_folders(CACHE_ROOT, "cache", cancel=cancel, timeout=16)
    rows.extend(scan_app_folders(LOG_ROOT, "log", cancel=cancel, timeout=12))
    standalone = [item for item in DELETABLE if not _covered_by_breakdown(item[1])]
    with ThreadPoolExecutor(max_workers=6) as pool:
        extra = list(
            pool.map(
                lambda t: _row(t[0], t[1], t[2], "safe", timeout=35, cancel=cancel),
                standalone,
            )
        )
    rows.extend(row for row in extra if row["exists"])
    rows.sort(key=lambda r: (bool(r.get("summary")), -r["size"]))
    return rows


def scan_protected(cancel: CancelToken | None = None) -> list[dict]:
    with ThreadPoolExecutor(max_workers=6) as pool:
        rows = list(
            pool.map(
                lambda t: _row(t[0], t[1], t[2], "protected", timeout=6, cancel=cancel),
                PROTECTED,
            )
        )
    rows.sort(key=lambda r: (not r["exists"], -r["size"]))
    return rows


def _resolve(path: Path) -> Path | None:
    try:
        return path.expanduser().resolve()
    except OSError:
        return None


def is_safe_path(path: Path) -> bool:
    resolved = _resolve(path)
    if resolved is None:
        return False
    trash = _resolve(TRASH)
    if trash is not None and resolved == trash:
        return True
    if is_cache_or_log_child(path):
        return True
    allowed = set()
    for _label, item, _note in DELETABLE:
        target = _resolve(Path(item))
        if target is not None:
            allowed.add(target)
    return resolved in allowed


def nested_pairs(paths: list[str]) -> list[tuple[str, str]]:
    resolved: list[tuple[str, Path]] = []
    for raw in paths:
        target = _resolve(Path(raw))
        if target is not None:
            resolved.append((raw, target))
    pairs: list[tuple[str, str]] = []
    for parent_raw, parent in resolved:
        for child_raw, child in resolved:
            if parent == child:
                continue
            try:
                child.relative_to(parent)
            except ValueError:
                continue
            pairs.append((parent_raw, child_raw))
    return pairs


def reclaim_size(rows: list[dict]) -> int:
    """Sum sizes without counting a path that already sits inside another counted path."""
    real = [row for row in rows if not row.get("summary")]
    counted: list[Path] = []
    total = sum(int(row.get("size") or 0) for row in rows if row.get("summary"))
    ordered = sorted(real, key=lambda row: len(Path(row["path"]).parts))
    for row in ordered:
        target = _resolve(Path(row["path"]))
        if target is None:
            total += int(row.get("size") or 0)
            continue
        if any(_is_inside(target, parent) for parent in counted):
            continue
        counted.append(target)
        total += int(row.get("size") or 0)
    return total


def _is_inside(path: Path, parent: Path) -> bool:
    if path == parent:
        return True
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False
