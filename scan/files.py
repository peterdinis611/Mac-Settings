"""Veľké súbory v Downloads, Desktop a Documents. Iba meranie, bez mazania."""

from __future__ import annotations

import os
import time
from pathlib import Path

from .control import CancelToken

HOME = Path.home()
SEARCH_ROOTS = (
    ("Downloads", HOME / "Downloads"),
    ("Plocha", HOME / "Desktop"),
    ("Dokumenty", HOME / "Documents"),
)
MIN_BYTES = 20 * 1024 * 1024
MAX_FILES = 40_000
MAX_ROWS = 30
TIMEOUT = 18


def scan_large_files(
    roots: tuple[tuple[str, Path], ...] | None = None,
    min_bytes: int = MIN_BYTES,
    limit: int = MAX_ROWS,
    cancel: CancelToken | None = None,
    timeout: float = TIMEOUT,
) -> list[dict]:
    found: list[dict] = []
    seen = 0
    started = time.monotonic()
    for place, root in roots or SEARCH_ROOTS:
        if cancel:
            cancel.check()
        if not root.exists():
            continue
        for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
            if cancel:
                cancel.check()
            if time.monotonic() - started > timeout:
                break
            dirnames[:] = [name for name in dirnames if not name.startswith(".") and name != ".git"]
            for name in filenames:
                if name.startswith("."):
                    continue
                seen += 1
                if seen > MAX_FILES or time.monotonic() - started > timeout:
                    break
                path = Path(dirpath) / name
                try:
                    if path.is_symlink():
                        continue
                    size = path.stat().st_size
                except OSError:
                    continue
                if size < min_bytes:
                    continue
                found.append(
                    {
                        "name": name,
                        "path": str(path),
                        "size": size,
                        "kind": place,
                        "pending": False,
                    }
                )
            if seen > MAX_FILES or time.monotonic() - started > timeout:
                break
    found.sort(key=lambda row: row["size"], reverse=True)
    return found[:limit]
