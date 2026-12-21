"""Posledný sken a rozdiel oproti predchádzajúcemu meraniu."""

from __future__ import annotations

import json
import time
from pathlib import Path

from .storage import format_bytes

HOME = Path.home()
HISTORY_PATH = HOME / "Library/Application Support/mac-settings/last-scan.json"


def snapshot_from_scan(
    free: int,
    groups: dict[str, list[dict]],
    saved_at: float | None = None,
) -> dict:
    items: dict[str, dict] = {}
    for rows in groups.values():
        for row in rows:
            path = row.get("path")
            if not path or row.get("pending") or row.get("summary"):
                continue
            size = int(row.get("size") or 0)
            label = row.get("label") or row.get("name") or Path(path).name
            items[path] = {"size": size, "label": label}
    return {"saved_at": saved_at if saved_at is not None else time.time(), "free": int(free), "items": items}


def load_snapshot(path: Path | None = None) -> dict | None:
    target = path or HISTORY_PATH
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict) or "items" not in data:
        return None
    return data


def save_snapshot(snapshot: dict, path: Path | None = None) -> None:
    target = path or HISTORY_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".tmp")
    tmp.write_text(json.dumps(snapshot, ensure_ascii=False), encoding="utf-8")
    tmp.replace(target)


def compare_snapshots(previous: dict | None, current: dict, limit: int = 5) -> dict:
    if not previous:
        return {"first": True, "free_delta": 0, "grown": [], "shrunk": []}
    free_delta = int(current.get("free") or 0) - int(previous.get("free") or 0)
    old_items = previous.get("items") or {}
    new_items = current.get("items") or {}
    changes = []
    for path, info in new_items.items():
        before = int((old_items.get(path) or {}).get("size") or 0)
        after = int(info.get("size") or 0)
        delta = after - before
        if delta == 0:
            continue
        changes.append(
            {
                "path": path,
                "label": info.get("label") or Path(path).name,
                "delta": delta,
                "size": after,
            }
        )
    grown = sorted((row for row in changes if row["delta"] > 0), key=lambda row: row["delta"], reverse=True)[:limit]
    shrunk = sorted((row for row in changes if row["delta"] < 0), key=lambda row: row["delta"])[:limit]
    return {"first": False, "free_delta": free_delta, "grown": grown, "shrunk": shrunk}


def history_text(diff: dict) -> str:
    if diff.get("first"):
        return "Toto je prvé meranie. Ďalší sken ukáže, čo odvtedy narástlo."
    free_delta = int(diff.get("free_delta") or 0)
    if free_delta > 0:
        free_bit = f"Voľné miesto narástlo o {format_bytes(free_delta)}"
    elif free_delta < 0:
        free_bit = f"Voľné miesto kleslo o {format_bytes(-free_delta)}"
    else:
        free_bit = "Voľné miesto sa nezmenilo"
    grown = diff.get("grown") or []
    if not grown:
        return free_bit + ". Sledované položky nenarástli."
    names = ", ".join(f"{row['label']} +{format_bytes(row['delta'])}" for row in grown[:3])
    return f"{free_bit}. Najviac narástlo: {names}."
