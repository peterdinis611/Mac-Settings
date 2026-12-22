"""Návrhy na uvoľnenie miesta. Nič nemaže a nespúšťa brew cleanup."""

from __future__ import annotations

import re
import shutil
import subprocess
import time
from pathlib import Path

from .control import CancelToken
from .storage import format_bytes, path_size

HOME = Path.home()
ARCHIVES = HOME / "Library/Developer/Xcode/Archives"
OLD_ARCHIVE_DAYS = 90

_FREE_RE = re.compile(
    r"free approximately\s+([0-9]+(?:\.[0-9]+)?)\s*([KMGT]B)",
    re.IGNORECASE,
)
_WOULD_RE = re.compile(r"^Would remove:\s+(.+?)(?:\s+\((.+)\))?\s*$")
_UNIT = {"KB": 1024, "MB": 1024**2, "GB": 1024**3, "TB": 1024**4}


def parse_brew_cleanup(text: str) -> dict:
    freed = 0
    items: list[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        match = _FREE_RE.search(line)
        if match:
            amount = float(match.group(1))
            unit = match.group(2).upper()
            freed = int(amount * _UNIT.get(unit, 1))
        removed = _WOULD_RE.match(line)
        if removed:
            items.append(removed.group(1).strip())
    return {"bytes": freed, "count": len(items), "items": items}


def brew_cleanup_estimate(cancel: CancelToken | None = None, timeout: int = 25) -> dict:
    if cancel:
        cancel.check()
    brew = shutil.which("brew")
    if not brew:
        return {"ok": False, "bytes": 0, "count": 0, "message": "Homebrew nie je nainštalovaný."}
    try:
        if cancel:
            proc = cancel.run([brew, "cleanup", "-n"], timeout=timeout)
        else:
            proc = subprocess.run(
                [brew, "cleanup", "-n"],
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
    except subprocess.TimeoutExpired:
        return {"ok": False, "bytes": 0, "count": 0, "message": "Odhad brew cleanup trval príliš dlho."}
    except OSError:
        return {"ok": False, "bytes": 0, "count": 0, "message": "brew cleanup sa nepodarilo spustiť."}
    text = (proc.stdout or "") + "\n" + (proc.stderr or "")
    parsed = parse_brew_cleanup(text)
    if proc.returncode not in (0, None) and not parsed["count"] and not parsed["bytes"]:
        return {"ok": False, "bytes": 0, "count": 0, "message": "Homebrew odhad nevrátil."}
    return {
        "ok": True,
        "bytes": parsed["bytes"],
        "count": parsed["count"],
        "message": "",
    }


def old_xcode_archives(
    root: Path | None = None,
    days: int = OLD_ARCHIVE_DAYS,
    now: float | None = None,
    cancel: CancelToken | None = None,
) -> dict:
    folder = root or ARCHIVES
    if not folder.exists():
        return {"ok": True, "bytes": 0, "count": 0, "items": []}
    cutoff = (now if now is not None else time.time()) - days * 86400
    items: list[dict] = []
    try:
        day_dirs = list(folder.iterdir())
    except OSError:
        return {"ok": False, "bytes": 0, "count": 0, "items": []}
    for day in day_dirs:
        if cancel:
            cancel.check()
        if day.name.startswith(".") or not day.is_dir():
            continue
        try:
            archives = list(day.iterdir())
        except OSError:
            continue
        for archive in archives:
            if archive.name.startswith(".") or archive.suffix != ".xcarchive":
                continue
            try:
                mtime = archive.stat().st_mtime
            except OSError:
                continue
            if mtime > cutoff:
                continue
            size = path_size(archive, timeout=10, cancel=cancel)
            items.append({"name": archive.stem, "path": str(archive), "size": size, "mtime": mtime})
    items.sort(key=lambda row: row["size"], reverse=True)
    return {
        "ok": True,
        "bytes": sum(row["size"] for row in items),
        "count": len(items),
        "items": items,
    }


def advice_summary(brew: dict, archives: dict) -> str:
    bits: list[str] = []
    if brew.get("ok") and (brew.get("bytes") or brew.get("count")):
        size = format_bytes(int(brew.get("bytes") or 0))
        count = int(brew.get("count") or 0)
        if brew.get("bytes"):
            bits.append(f"brew cleanup by uvoľnil približne {size}")
        elif count:
            bits.append(f"brew cleanup by odstránil {count} položiek")
    if archives.get("count"):
        bits.append(
            f"staré Xcode archívy (viac ako {OLD_ARCHIVE_DAYS} dní): "
            f"{archives['count']} · {format_bytes(int(archives.get('bytes') or 0))}"
        )
    elif archives.get("ok", True):
        bits.append("žiadne staré Xcode archívy")
    if not bits:
        return ""
    if bits == ["žiadne staré Xcode archívy"]:
        return "Žiadne staré Xcode archívy. brew cleanup teraz nič neuvoľní."
    return "Návrh, nič sa nemaže: " + "  ·  ".join(bits) + ". Spusti to sám, ak to chceš uvoľniť."
