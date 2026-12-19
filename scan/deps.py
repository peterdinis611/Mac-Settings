from __future__ import annotations

import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .storage import format_bytes, list_children, size_rows

HOME = Path.home()


def _run(cmd: list[str], timeout: int = 25) -> str:
    try:
        out = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return out.stdout or ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def brew_formulas() -> list[dict]:
    text = _run(["brew", "list", "--formula", "--versions"])
    rows = []
    for line in text.splitlines():
        parts = line.split()
        if not parts:
            continue
        name = parts[0]
        ver = parts[1] if len(parts) > 1 else "—"
        rows.append({"name": name, "version": ver, "kind": "brew", "detail": "formula"})
    return rows


def brew_casks() -> list[dict]:
    text = _run(["brew", "list", "--cask", "--versions"])
    rows = []
    for line in text.splitlines():
        parts = line.split()
        if not parts:
            continue
        rows.append(
            {
                "name": parts[0],
                "version": parts[1] if len(parts) > 1 else "—",
                "kind": "cask",
                "detail": "aplikácia cez Homebrew",
            }
        )
    return rows


def parse_brew_tree(text: str) -> dict | None:
    lines = [line.rstrip() for line in text.splitlines() if line.strip()]
    if not lines:
        return None
    root = {"name": lines[0].strip(), "children": [], "repeat": False}
    stack: list[tuple[int, dict]] = [(-1, root)]
    for line in lines[1:]:
        prefix = ""
        rest = line
        while rest.startswith("│   ") or rest.startswith("    "):
            prefix += rest[:4]
            rest = rest[4:]
        if rest.startswith("├── ") or rest.startswith("└── "):
            name = rest[4:].strip()
        else:
            name = rest.strip()
        if not name:
            continue
        depth = len(prefix) // 4
        node = {"name": name, "children": [], "repeat": False}
        while stack and stack[-1][0] >= depth:
            stack.pop()
        if not stack:
            stack = [(-1, root)]
        stack[-1][1]["children"].append(node)
        stack.append((depth, node))
    seen: set[str] = set()

    def mark(node: dict) -> None:
        if node["name"] in seen:
            node["repeat"] = True
        else:
            seen.add(node["name"])
        for child in node["children"]:
            mark(child)

    mark(root)
    return root


def tree_stats(node: dict | None) -> tuple[int, int]:
    if not node:
        return 0, 0
    total = 0
    repeats = 0

    def walk(item: dict, is_root: bool = False) -> None:
        nonlocal total, repeats
        if not is_root:
            total += 1
            if item.get("repeat"):
                repeats += 1
        for child in item.get("children") or []:
            walk(child)

    walk(node, True)
    return total, repeats


def brew_deps(name: str) -> dict:
    tree = _run(["brew", "deps", "--tree", name], timeout=20).strip()
    root = parse_brew_tree(tree) if tree else None
    total, repeats = tree_stats(root)
    if root and root.get("name") != name:
        root["name"] = name
    return {
        "name": name,
        "raw": tree,
        "root": root,
        "total": total,
        "repeats": repeats,
        "ok": bool(root),
        "message": "" if root else "Homebrew strom sa nepodarilo načítať.",
    }


def pip_packages() -> list[dict]:
    text = _run(["python3", "-m", "pip", "list", "--format=json"])
    rows = []
    try:
        data = json.loads(text) if text else []
    except json.JSONDecodeError:
        data = []
    for pkg in data:
        rows.append(
            {
                "name": pkg.get("name", "?"),
                "version": pkg.get("version", "—"),
                "kind": "pip",
                "detail": "Python balík",
            }
        )
    return rows


def npm_global() -> list[dict]:
    text = _run(["npm", "ls", "-g", "--depth=0", "--json"])
    rows = []
    try:
        data = json.loads(text) if text else {}
    except json.JSONDecodeError:
        data = {}
    deps = data.get("dependencies") or {}
    for name, meta in deps.items():
        rows.append(
            {
                "name": name,
                "version": str(meta.get("version", "—")),
                "kind": "npm",
                "detail": "globálny npm",
            }
        )
    return rows


def installed_apps(limit: int = 80) -> list[dict]:
    kids = size_rows(list_children(Path("/Applications")), timeout=12, workers=6)
    rows = []
    for item in kids:
        name = item["name"]
        if not name.endswith(".app"):
            continue
        rows.append(
            {
                "name": name[:-4],
                "version": "—",
                "kind": "app",
                "detail": format_bytes(item["size"]),
                "path": item["path"],
                "size": item["size"],
            }
        )
    if not rows:
        try:
            for p in Path("/Applications").iterdir():
                if p.suffix == ".app":
                    rows.append(
                        {
                            "name": p.stem,
                            "version": "—",
                            "kind": "app",
                            "detail": "—",
                            "path": str(p),
                            "size": 0,
                        }
                    )
        except OSError:
            return []
    rows.sort(key=lambda r: r.get("size", 0), reverse=True)
    return rows[:limit]


def scan_dependencies() -> dict:
    with ThreadPoolExecutor(max_workers=5) as pool:
        f_brew = pool.submit(brew_formulas)
        f_casks = pool.submit(brew_casks)
        f_pip = pool.submit(pip_packages)
        f_npm = pool.submit(npm_global)
        f_apps = pool.submit(installed_apps)
        brew = f_brew.result()
        casks = f_casks.result()
        pip = f_pip.result()
        npm = f_npm.result()
        apps = f_apps.result()
    return {
        "brew": brew,
        "casks": casks,
        "pip": pip,
        "npm": npm,
        "apps": apps,
        "counts": {
            "brew": len(brew),
            "casks": len(casks),
            "pip": len(pip),
            "npm": len(npm),
            "apps": len(apps),
        },
    }
