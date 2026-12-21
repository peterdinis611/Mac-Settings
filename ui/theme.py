"""Nočná meracia stanica — teplý atrament, medený signál, Libre Bodoni čísla."""

from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont

from ui.fonts import register_bundled_fonts

BG = "#12110e"
SURFACE = "#1b1916"
SURFACE_2 = "#24211c"
SIDE = "#0c0b09"
SIDE_2 = "#1a1713"
SIDE_INK = "#efe8dc"
SIDE_MUTED = "#8a8174"
INK = "#f3eee4"
MUTED = "#9b9286"
LINE = "#2f2b25"
ACCENT = "#d0893a"
ACCENT_2 = "#b8742c"
ACCENT_SOFT = "#3a2c1c"
SAFE = "#4cbf86"
SAFE_BG = "#173024"
CLAY = "#e15b4a"
CLAY_BG = "#3a1c19"
AMBER = "#e0a03a"
AMBER_BG = "#3a2c14"
SELECT = "#2c261d"
ROW = "#1b1916"
ROW_ALT = "#201d19"
ROW_HOVER = "#2a261f"
GHOST = "#2a261f"

FONT_UI: tuple = ("IBM Plex Sans", 13)
FONT_UI_B: tuple = ("IBM Plex Sans", 13, "bold")
FONT_TITLE: tuple = ("Libre Bodoni", 30)
FONT_BRAND: tuple = ("Libre Bodoni", 22)
FONT_MONO: tuple = ("IBM Plex Mono", 11)
FONT_SMALL: tuple = ("IBM Plex Sans", 11)
FONT_NUM: tuple = ("Libre Bodoni", 28)
FONT_HERO: tuple = ("Libre Bodoni", 36)
FONT_TINY: tuple = ("IBM Plex Sans", 10)
FONT_NAV: tuple = ("IBM Plex Sans", 13)

FONT_NAMES = (
    "FONT_UI",
    "FONT_UI_B",
    "FONT_TITLE",
    "FONT_BRAND",
    "FONT_MONO",
    "FONT_SMALL",
    "FONT_NUM",
    "FONT_HERO",
    "FONT_TINY",
    "FONT_NAV",
)

_FONT_CACHE: dict[tuple, tkfont.Font] = {}


def _pick(families: set[str], candidates: tuple[str, ...], fallback: str) -> str:
    for name in candidates:
        if name in families:
            return name
    return fallback


def resolve_fonts(root: tk.Misc) -> None:
    global FONT_UI, FONT_UI_B, FONT_TITLE, FONT_BRAND, FONT_MONO
    global FONT_SMALL, FONT_NUM, FONT_HERO, FONT_TINY, FONT_NAV

    register_bundled_fonts()
    families = set(root.tk.call("font", "families"))
    ui = _pick(families, ("IBM Plex Sans", "Avenir Next", "Avenir", "Gill Sans", "Futura"), "Avenir Next")
    display = _pick(families, ("Libre Bodoni", "Didot", "Bodoni 72", "Hoefler Text", "Palatino"), "Didot")
    mono = _pick(families, ("IBM Plex Mono", "Menlo", "PT Mono", "Monaco"), "Menlo")

    FONT_UI = (ui, 13)
    FONT_UI_B = (ui, 13, "bold")
    FONT_NAV = (ui, 13)
    FONT_SMALL = (ui, 11)
    FONT_TINY = (ui, 10)
    FONT_TITLE = (display, 30)
    FONT_BRAND = (display, 22)
    FONT_NUM = (display, 26)
    FONT_HERO = (display, 34)
    FONT_MONO = (mono, 11)
    _FONT_CACHE.clear()
    sync_font_modules()


def sync_font_modules() -> None:
    """Widgets import font tuples by value, so refresh those copies after resolve."""
    import sys

    for mod_name in ("ui.widgets", "ui.window"):
        module = sys.modules.get(mod_name)
        if module is None:
            continue
        for name in FONT_NAMES:
            if hasattr(module, name):
                setattr(module, name, globals()[name])


def font_obj(spec: tuple) -> tkfont.Font:
    cached = _FONT_CACHE.get(spec)
    if cached is not None:
        return cached
    family, size, *rest = spec
    weight = rest[0] if rest else "normal"
    face = tkfont.Font(family=family, size=size, weight=weight)
    _FONT_CACHE[spec] = face
    return face


def round_rect(canvas: tk.Canvas, x1: float, y1: float, x2: float, y2: float, r: float, **kwargs):
    r = max(0, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    fill = kwargs.get("fill", "")
    outline = kwargs.get("outline", fill)
    width = kwargs.get("width", 1)
    tags = kwargs.get("tags", ())
    items = []
    if fill:
        items.append(canvas.create_rectangle(x1 + r, y1, x2 - r, y2, fill=fill, outline=fill, tags=tags))
        items.append(canvas.create_rectangle(x1, y1 + r, x2, y2 - r, fill=fill, outline=fill, tags=tags))
        items.append(canvas.create_oval(x1, y1, x1 + 2 * r, y1 + 2 * r, fill=fill, outline=fill, tags=tags))
        items.append(canvas.create_oval(x2 - 2 * r, y1, x2, y1 + 2 * r, fill=fill, outline=fill, tags=tags))
        items.append(canvas.create_oval(x1, y2 - 2 * r, x1 + 2 * r, y2, fill=fill, outline=fill, tags=tags))
        items.append(canvas.create_oval(x2 - 2 * r, y2 - 2 * r, x2, y2, fill=fill, outline=fill, tags=tags))
    if outline and outline != fill:
        items.append(
            canvas.create_arc(x1, y1, x1 + 2 * r, y1 + 2 * r, start=90, extent=90, style="arc", outline=outline, width=width, tags=tags)
        )
        items.append(
            canvas.create_arc(x2 - 2 * r, y1, x2, y1 + 2 * r, start=0, extent=90, style="arc", outline=outline, width=width, tags=tags)
        )
        items.append(
            canvas.create_arc(x2 - 2 * r, y2 - 2 * r, x2, y2, start=270, extent=90, style="arc", outline=outline, width=width, tags=tags)
        )
        items.append(
            canvas.create_arc(x1, y2 - 2 * r, x1 + 2 * r, y2, start=180, extent=90, style="arc", outline=outline, width=width, tags=tags)
        )
        items.append(canvas.create_line(x1 + r, y1, x2 - r, y1, fill=outline, width=width, tags=tags))
        items.append(canvas.create_line(x1 + r, y2, x2 - r, y2, fill=outline, width=width, tags=tags))
        items.append(canvas.create_line(x1, y1 + r, x1, y2 - r, fill=outline, width=width, tags=tags))
        items.append(canvas.create_line(x2, y1 + r, x2, y2 - r, fill=outline, width=width, tags=tags))
    return items
