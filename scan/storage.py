from __future__ import annotations

import os
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from .control import CancelToken, ScanCancelled

HOME = Path.home()

LIBRARY_FOCUS = [
    "Caches",
    "Logs",
    "Developer",
    "Application Support",
    "Containers",
    "Group Containers",
    "Mail",
    "Messages",
    "Safari",
    "Preferences",
]


def format_bytes(n: int) -> str:
    if n < 0:
        n = 0
    units = ["B", "KB", "MB", "GB", "TB"]
    x = float(n)
    for u in units:
        if x < 1024 or u == units[-1]:
            if u == "B":
                return f"{int(x)} {u}"
            return f"{x:.1f} {u}"
        x /= 1024
    return f"{n} B"


def path_size(
    path: Path,
    max_files: int = 80_000,
    timeout: int = 18,
    cancel: CancelToken | None = None,
) -> int:
    """Prefer `du` on macOS. On timeout return 0 instead of a slow walk."""
    if cancel:
        cancel.check()
    if not path.exists():
        return 0
    if path.is_file() or path.is_symlink():
        try:
            return path.stat().st_size
        except OSError:
            return 0

    try:
        if cancel:
            out = cancel.run(["du", "-sk", str(path)], timeout=timeout)
        else:
            out = subprocess.run(
                ["du", "-sk", str(path)],
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
        line = (out.stdout or "").strip().splitlines()
        if line:
            kb = int(line[0].split()[0])
            return kb * 1024
        return 0
    except ScanCancelled:
        raise
    except subprocess.TimeoutExpired:
        return 0
    except (OSError, ValueError):
        pass

    total = 0
    seen = 0
    try:
        for root, dirs, files in os.walk(path, followlinks=False):
            dirs[:] = [d for d in dirs if d not in {".git"} and not d.startswith(".")]
            if cancel and seen % 400 == 0:
                cancel.check()
            for name in files:
                seen += 1
                if seen > max_files:
                    return total
                fp = Path(root) / name
                try:
                    if fp.is_symlink():
                        continue
                    total += fp.stat().st_size
                except OSError:
                    continue
    except OSError:
        return total
    return total


def volume_stats(path: str = "/") -> dict:
    usage = shutil.disk_usage(path)
    used = usage.total - usage.free
    pct = (used / usage.total * 100) if usage.total else 0
    return {
        "path": path,
        "total": usage.total,
        "used": used,
        "free": usage.free,
        "pct": pct,
    }


def list_children(root: Path, names: list[str] | None = None) -> list[dict]:
    rows: list[dict] = []
    try:
        entries = list(root.iterdir())
    except OSError:
        return rows
    wanted = set(names) if names else None
    for p in entries:
        if p.name.startswith("."):
            continue
        if wanted is not None and p.name not in wanted:
            continue
        try:
            is_dir = p.is_dir()
            size = 0 if is_dir else p.stat().st_size
        except OSError:
            is_dir = False
            size = 0
        rows.append(
            {
                "name": p.name,
                "path": str(p),
                "size": size,
                "kind": "priečinok" if is_dir else "súbor",
                "pending": is_dir,
            }
        )
    rows.sort(key=lambda r: r["name"].lower())
    return rows


def size_rows(
    rows: list[dict],
    timeout: int = 20,
    workers: int = 4,
    cancel: CancelToken | None = None,
) -> list[dict]:
    sized = [dict(r) for r in rows]

    def _one(row: dict) -> dict:
        if cancel:
            cancel.check()
        p = Path(row["path"])
        if p.is_dir():
            row["size"] = path_size(p, timeout=timeout, cancel=cancel)
        row["pending"] = False
        return row

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = [pool.submit(_one, r) for r in sized]
        done = []
        try:
            for fut in as_completed(futs):
                done.append(fut.result())
        except ScanCancelled:
            if cancel:
                cancel.cancel()
            raise
    done.sort(key=lambda r: r["size"], reverse=True)
    return done


def scan_home_top(limit: int = 18, cancel: CancelToken | None = None) -> list[dict]:
    rows = list_children(HOME)
    return size_rows(rows, timeout=22, workers=4, cancel=cancel)[:limit]


def scan_library_top(limit: int = 16, cancel: CancelToken | None = None) -> list[dict]:
    rows = list_children(HOME / "Library", names=LIBRARY_FOCUS)
    return size_rows(rows, timeout=22, workers=4, cancel=cancel)[:limit]
