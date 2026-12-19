"""Presun bezpečných cache a logov do Koša."""

from __future__ import annotations

import errno
import os
import subprocess
from collections.abc import Callable
from pathlib import Path

HOME = Path.home()
TRASH = HOME / ".Trash"

# Tieto priečinky macOS nenechá premenovať ani zmazať. Do Koša ide ich obsah.
KEEP_FOLDERS = {
    HOME / "Library/Caches",
    HOME / "Library/Logs",
    HOME / "Library/Caches/com.apple.Safari",
}


def _keep_folder(path: Path) -> bool:
    try:
        resolved = path.expanduser().resolve()
    except OSError:
        resolved = path.expanduser()
    allowed = set()
    for item in KEEP_FOLDERS:
        try:
            allowed.add(item.expanduser().resolve())
        except OSError:
            allowed.add(item.expanduser())
    return resolved in allowed


def _unique_dest(path: Path) -> Path:
    dest = TRASH / f"mac-settings-{path.name}"
    if dest.exists():
        dest = TRASH / f"mac-settings-{path.name}-{os.getpid()}-{os.urandom(2).hex()}"
    return dest


def _rename_trash(path: Path) -> None:
    TRASH.mkdir(parents=True, exist_ok=True)
    os.rename(path, _unique_dest(path))


def _finder_trash(path: Path) -> None:
    proc = subprocess.run(
        [
            "osascript",
            "-e",
            "on run argv",
            "-e",
            'tell application "Finder" to delete (POSIX file (item 1 of argv) as alias)',
            "-e",
            "end run",
            "--",
            str(path),
        ],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "Finder Kôš zlyhal").strip()
        raise OSError(detail)
    if path.exists():
        raise OSError(f"Finder nepresunul {path.name} do Koša")


def _trash_one(path: Path) -> None:
    try:
        _rename_trash(path)
        return
    except OSError:
        _finder_trash(path)


def send_to_trash(path: Path, on_progress: Callable[[int, int, str], None] | None = None) -> list[str]:
    """Move a safe path to Trash. Returns leftover error strings."""
    path = path.expanduser()
    if not path.exists():
        raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), str(path))
    if path.resolve() == TRASH.resolve():
        raise PermissionError(errno.EPERM, "Kôš sa vyprázdňuje vo Finderi", str(path))

    if path.is_dir() and _keep_folder(path):
        errors: list[str] = []
        moved = 0
        try:
            children = [child for child in path.iterdir() if child.name != ".DS_Store"]
        except OSError:
            raise
        total = len(children)
        if not children:
            return []
        for index, child in enumerate(children, start=1):
            if on_progress:
                on_progress(index, total, child.name)
            try:
                _trash_one(child)
                moved += 1
            except OSError as exc:
                errors.append(f"{child.name}: {exc.strerror or exc}")
        if errors and not moved:
            raise OSError(errors[0])
        return errors

    if on_progress:
        on_progress(1, 1, path.name)
    _trash_one(path)
    return []
