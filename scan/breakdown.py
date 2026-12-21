"""Rozpad Library/Caches a Library/Logs podľa aplikácie."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from .control import CancelToken, ScanCancelled
from .storage import path_size

HOME = Path.home()
CACHE_ROOT = HOME / "Library/Caches"
LOG_ROOT = HOME / "Library/Logs"

# Priečinky, v ktorých je užitočnejšie ukázať ďalšiu úroveň, napríklad Chrome.
EXPAND_VENDORS = {
    "Google",
    "Mozilla",
    "Microsoft",
    "BraveSoftware",
    "Firefox",
}

KNOWN_NAMES = {
    "Homebrew": "Homebrew",
    "pip": "pip",
    "Yarn": "Yarn",
    "yarn": "Yarn",
    "pnpm": "pnpm",
    "CocoaPods": "CocoaPods",
    "com.apple.Safari": "Safari",
    "com.apple.dt.Xcode": "Xcode",
    "com.apple.helpd": "Pomocník macOS",
    "Chrome": "Chrome",
    "Firefox": "Firefox",
    "Cursor": "Cursor",
    "Code": "VS Code",
    "Slack": "Slack",
    "Spotify": "Spotify",
    "Discord": "Discord",
}

SMALL_BYTES = 256 * 1024
MAX_ROWS = 48


_VENDORS = {
    "microsoft": "Microsoft",
    "google": "Google",
    "apple": "Apple",
    "vercel": "Vercel",
    "mozilla": "Mozilla",
    "brave": "Brave",
}


def friendly_name(name: str) -> str:
    if name in KNOWN_NAMES:
        return KNOWN_NAMES[name]
    parts = name.split(".")
    if len(parts) >= 3 and parts[0] in {"com", "org", "io", "net", "app"}:
        vendor = _VENDORS.get(parts[1].lower(), parts[1])
        rest = parts[2:]
        leaf = rest[-1]
        if leaf in KNOWN_NAMES:
            return KNOWN_NAMES[leaf]
        if len(rest) == 1 and (leaf.islower() or leaf.lower() in {"shipit", "helper", "updater"}):
            return f"{vendor} {leaf}"
        return " ".join(rest)
    return name


def _inside(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except (OSError, ValueError):
        return False


def is_cache_or_log_child(path: Path) -> bool:
    """True for a real item inside Caches or Logs, not the folder itself."""
    raw = path.expanduser()
    try:
        resolved = raw.resolve()
    except OSError:
        return False
    for root in (CACHE_ROOT, LOG_ROOT):
        try:
            base = root.expanduser().resolve()
        except OSError:
            base = root.expanduser()
        if resolved == base:
            continue
        try:
            raw.relative_to(root.expanduser())
        except ValueError:
            continue
        if _inside(resolved, base):
            return True
    return False


def _children(folder: Path) -> list[Path]:
    try:
        entries = list(folder.iterdir())
    except OSError:
        return []
    rows = []
    for item in entries:
        if item.name.startswith("."):
            continue
        rows.append(item)
    return rows


def _expand_targets(root: Path) -> list[tuple[str, Path]]:
    targets: list[tuple[str, Path]] = []
    for child in _children(root):
        if child.is_dir() and child.name in EXPAND_VENDORS:
            nested = [item for item in _children(child) if item.is_dir() or item.is_file()]
            if nested:
                for item in nested:
                    targets.append((friendly_name(item.name), item))
                continue
        targets.append((friendly_name(child.name), child))
    return targets


def scan_app_folders(
    root: Path,
    kind: str,
    cancel: CancelToken | None = None,
    timeout: int = 12,
) -> list[dict]:
    if not root.exists():
        return []
    note = "Cache aplikácie — znova sa vytvorí" if kind == "cache" else "Log aplikácie"
    measured: list[dict] = []
    small_size = 0
    small_count = 0
    targets = [(label, path) for label, path in _expand_targets(root) if not path.is_symlink()]

    def _measure(item: tuple[str, Path]) -> tuple[str, Path, int]:
        label, path = item
        if cancel:
            cancel.check()
        return label, path, path_size(path, timeout=timeout, cancel=cancel)

    sized: list[tuple[str, Path, int]] = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        futs = [pool.submit(_measure, item) for item in targets]
        try:
            for fut in as_completed(futs):
                sized.append(fut.result())
        except ScanCancelled:
            if cancel:
                cancel.cancel()
            raise
    for label, path, size in sized:
        if size <= 0:
            continue
        if size < SMALL_BYTES:
            small_size += size
            small_count += 1
            continue
        measured.append(
            {
                "label": label,
                "path": str(path),
                "note": note,
                "risk": "safe",
                "exists": True,
                "size": size,
                "skip_size": False,
                "group": kind,
            }
        )
    measured.sort(key=lambda row: row["size"], reverse=True)
    kept = measured[:MAX_ROWS]
    overflow = measured[MAX_ROWS:]
    for row in overflow:
        small_size += row["size"]
        small_count += 1
    if small_count:
        kept.append(
            {
                "label": "Menšie cache" if kind == "cache" else "Menšie logy",
                "path": str(root),
                "note": f"{small_count} menších položiek spolu. Do Koša ich táto skupina neposiela.",
                "risk": "safe",
                "exists": True,
                "size": small_size,
                "skip_size": False,
                "group": kind,
                "selectable": False,
                "summary": True,
            }
        )
    return kept
