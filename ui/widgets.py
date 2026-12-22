from __future__ import annotations

import tkinter as tk
from collections.abc import Callable

from ui import theme
from ui.theme import (
    ACCENT,
    ACCENT_2,
    ACCENT_SOFT,
    BG,
    CLAY,
    CLAY_BG,
    FONT_BRAND,
    FONT_MONO,
    FONT_NAV,
    FONT_NUM,
    FONT_SMALL,
    FONT_TINY,
    FONT_UI,
    FONT_UI_B,
    GHOST,
    INK,
    LINE,
    MUTED,
    ROW,
    ROW_ALT,
    ROW_HOVER,
    SELECT,
    SIDE,
    SIDE_2,
    SIDE_INK,
    SIDE_MUTED,
    SURFACE,
    SURFACE_2,
    font_obj,
    round_rect,
)


def sk_count(n: int, one: str, few: str, many: str) -> str:
    if n == 1:
        return f"{n} {one}"
    if 2 <= n <= 4:
        return f"{n} {few}"
    return f"{n} {many}"


def ellipsize(spec: tuple, text: str, max_w: int) -> str:
    face = font_obj(spec)
    if face.measure(text) <= max_w:
        return text
    trimmed = text
    while trimmed and face.measure(trimmed + "…") > max_w:
        trimmed = trimmed[:-1]
    return (trimmed + "…") if trimmed else "…"


class PillButton(tk.Canvas):
    def __init__(
        self,
        master: tk.Misc,
        text: str,
        command: Callable | None = None,
        kind: str = "solid",
        height: int = 36,
        width: int = 0,
        fill_x: bool = False,
    ) -> None:
        self._kind = kind
        self._text = text
        self._command = command
        self._state = "normal"
        self._hover = False
        self._pressed = False
        self._fill_x = fill_x
        bg = master.cget("bg") if "bg" in master.keys() else BG
        super().__init__(master, height=height, width=width or 120, bg=bg, highlightthickness=0, bd=0, cursor="hand2")
        self.bind("<Configure>", lambda _e: self._draw())
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        if fill_x:
            self.pack_propagate(False)

    def configure(self, cnf=None, **kwargs):  # type: ignore[override]
        if cnf:
            kwargs.update(cnf)
        if "text" in kwargs:
            self._text = kwargs.pop("text")
        if "state" in kwargs:
            self._state = kwargs.pop("state")
            super().configure(cursor="arrow" if self._state == "disabled" else "hand2")
        if "command" in kwargs:
            self._command = kwargs.pop("command")
        if kwargs:
            super().configure(**kwargs)
        self._draw()

    config = configure

    def _palette(self) -> tuple[str, str, str]:
        disabled = self._state == "disabled"
        if self._kind == "solid":
            fill = ACCENT_2 if (self._hover or self._pressed) and not disabled else ACCENT
            if disabled:
                fill = GHOST
            return fill, SURFACE if not disabled else MUTED, fill
        if self._kind == "danger":
            fill = "#c44a3c" if (self._hover or self._pressed) and not disabled else CLAY
            if disabled:
                fill = GHOST
            return fill, SURFACE if not disabled else MUTED, fill
        fill = ROW_HOVER if self._hover and not disabled else SURFACE_2
        return fill, MUTED if disabled else INK, LINE

    def _draw(self) -> None:
        self.delete("all")
        w = max(self.winfo_width(), 8)
        h = max(self.winfo_height(), 8)
        fill, fg, outline = self._palette()
        round_rect(self, 1, 1, w - 1, h - 1, 10, fill=fill, outline=outline)
        spec = FONT_UI_B if self._kind in {"solid", "danger"} else FONT_SMALL
        self.create_text(w / 2, h / 2, text=self._text, fill=fg, font=spec)

    def _on_enter(self, _e=None) -> None:
        self._hover = True
        self._draw()

    def _on_leave(self, _e=None) -> None:
        self._hover = False
        self._pressed = False
        self._draw()

    def _on_press(self, _e=None) -> None:
        if self._state == "disabled":
            return
        self._pressed = True
        self._draw()

    def _on_release(self, _e=None) -> None:
        was = self._pressed
        self._pressed = False
        self._draw()
        if was and self._state != "disabled" and self._command:
            self._command()


class SearchField(tk.Frame):
    def __init__(self, master: tk.Misc, on_change: Callable, placeholder: str = "Filtrovať…") -> None:
        bg = master.cget("bg") if "bg" in master.keys() else BG
        super().__init__(master, bg=bg)
        self._placeholder = placeholder
        self._on_change = on_change
        self._focused = False
        self.shell = tk.Canvas(self, height=36, bg=bg, highlightthickness=0, bd=0)
        self.shell.pack(fill="x")
        self.entry = tk.Entry(
            self.shell,
            bg=SURFACE_2,
            fg=MUTED,
            insertbackground=INK,
            relief="flat",
            font=FONT_UI,
            highlightthickness=0,
            bd=0,
        )
        self.entry.insert(0, placeholder)
        self.entry.bind("<FocusIn>", self._focus_in)
        self.entry.bind("<FocusOut>", self._focus_out)
        self.entry.bind("<KeyRelease>", self._changed)
        self.shell.bind("<Configure>", self._place)
        self.shell.bind("<Button-1>", lambda _e: self.entry.focus_set())

    def _place(self, _e=None) -> None:
        w = max(self.shell.winfo_width(), 40)
        h = 36
        self.shell.delete("all")
        ring = ACCENT if self._focused else LINE
        round_rect(self.shell, 1, 1, w - 1, h - 1, 10, fill=SURFACE_2, outline=ring)
        self.shell.create_text(16, h / 2, text="⌕", fill=MUTED, font=FONT_UI, anchor="w")
        self.entry.place(x=34, y=7, width=max(w - 46, 20), height=22)

    def _focus_in(self, _e=None) -> None:
        self._focused = True
        if self.entry.get() == self._placeholder:
            self.entry.delete(0, "end")
            self.entry.configure(fg=INK)
        self._place()

    def _focus_out(self, _e=None) -> None:
        self._focused = False
        if not self.entry.get().strip():
            self.entry.delete(0, "end")
            self.entry.insert(0, self._placeholder)
            self.entry.configure(fg=MUTED)
        self._place()

    def _changed(self, _e=None) -> None:
        if self.entry.get() == self._placeholder:
            return
        self._on_change()

    def get(self) -> str:
        value = self.entry.get()
        return "" if value == self._placeholder else value

    def focus_set(self) -> None:  # type: ignore[override]
        self.entry.focus_set()


class Banner(tk.Frame):
    def __init__(
        self,
        master: tk.Misc,
        text: str,
        tone: str = "safe",
        on_close: Callable | None = None,
    ) -> None:
        bg = master.cget("bg") if "bg" in master.keys() else BG
        super().__init__(master, bg=bg)
        self._text = text
        self._tone = tone
        self._on_close = on_close
        if tone == "safe":
            fill, fg, bar = "#173024", "#9ee0bf", "#4cbf86"
        elif tone == "danger":
            fill, fg, bar = CLAY_BG, "#f0b2aa", CLAY
        else:
            fill, fg, bar = "#3a2c14", "#f0c98a", "#e0a03a"
        self._fill = fill
        self._fg = fg
        self._bar_color = bar
        self.inner = tk.Frame(self, bg=fill)
        self.inner.pack(fill="x")
        self.bar = tk.Frame(self.inner, bg=bar, width=4)
        self.bar.pack(side="left", fill="y", padx=(10, 0), pady=10)
        self.label = tk.Label(
            self.inner,
            text=text,
            bg=fill,
            fg=fg,
            font=FONT_SMALL,
            anchor="w",
            justify="left",
            wraplength=860,
            padx=12,
            pady=10,
        )
        self.label.pack(side="left", fill="x", expand=True)
        self.close_btn: tk.Label | None = None
        if on_close:
            self.close_btn = tk.Label(
                self.inner,
                text="x",
                bg=fill,
                fg=fg,
                font=FONT_UI_B,
                padx=12,
                pady=8,
                cursor="hand2",
            )
            self.close_btn.pack(side="right", padx=(0, 8))
            self.close_btn.bind("<Button-1>", lambda _e: on_close())
            self.close_btn.bind("<Enter>", lambda _e: self.close_btn.configure(fg=INK))
            self.close_btn.bind("<Leave>", lambda _e: self.close_btn.configure(fg=self._fg))
        self.bind("<Configure>", self._on_configure)

    def set(self, text: str) -> None:
        self._text = text
        self.label.configure(text=text)

    def set_tone(self, tone: str) -> None:
        self._tone = tone
        if tone == "safe":
            fill, fg, bar = "#173024", "#9ee0bf", "#4cbf86"
        elif tone == "danger":
            fill, fg, bar = CLAY_BG, "#f0b2aa", CLAY
        else:
            fill, fg, bar = "#3a2c14", "#f0c98a", "#e0a03a"
        self._fill = fill
        self._fg = fg
        self._bar_color = bar
        self.inner.configure(bg=fill)
        self.bar.configure(bg=bar)
        self.label.configure(bg=fill, fg=fg)
        if self.close_btn is not None:
            self.close_btn.configure(bg=fill, fg=fg)

    def _on_configure(self, event) -> None:
        extra = 88 if self.close_btn is not None else 48
        self.label.configure(wraplength=max(event.width - extra, 240))


class StatusPill(tk.Canvas):
    def __init__(self, master: tk.Misc, variable: tk.StringVar) -> None:
        bg = master.cget("bg") if "bg" in master.keys() else BG
        super().__init__(master, height=30, width=148, bg=bg, highlightthickness=0, bd=0)
        self._var = variable
        self._fg = MUTED
        self._live = False
        self._var.trace_add("write", lambda *_: self._draw())
        self.bind("<Configure>", lambda _e: self._draw())

    def set_tone(self, fg: str) -> None:
        self._fg = fg
        self._draw()

    def set_live(self, live: bool) -> None:
        self._live = live
        self._draw()

    def tick(self, phase: float) -> None:
        return

    def _draw(self) -> None:
        self.delete("all")
        text = self._var.get()
        face = font_obj(FONT_SMALL)
        width = max(118, face.measure(text) + 28)
        if int(self.cget("width")) != width:
            super().configure(width=width)
        w = width
        h = 30
        round_rect(self, 1, 1, w - 1, h - 1, 14, fill=SURFACE, outline=LINE)
        self.create_oval(12, 12, 18, 18, fill=self._fg, outline=self._fg)
        self.create_text(26, h / 2, text=text, fill=self._fg, font=FONT_SMALL, anchor="w")


class DiskRing(tk.Canvas):
    def __init__(self, master: tk.Misc, size: int = 168) -> None:
        bg = master.cget("bg") if "bg" in master.keys() else BG
        super().__init__(master, width=size, height=size, bg=bg, highlightthickness=0, bd=0)
        self.size = size
        self.pct = 0.0
        self.caption = "obsadené"
        self.scanning = False
        self.phase = 0.0
        self.bind("<Configure>", lambda _e: self._draw())

    def set(self, pct: float, caption: str = "obsadené") -> None:
        self.pct = max(0.0, min(100.0, pct))
        if not self.scanning:
            self.caption = caption
        self._draw()

    def set_scanning(self, scanning: bool) -> None:
        self.scanning = scanning
        self.caption = "meriam" if scanning else "obsadené"
        self._draw()

    def tick(self, phase: float) -> None:
        return

    def _draw(self) -> None:
        self.delete("all")
        s = self.size
        pad = 14
        color = "#4cbf86" if self.pct < 80 else "#e0a03a" if self.pct < 92 else CLAY
        self.create_oval(pad, pad, s - pad, s - pad, outline=LINE, width=12)
        extent = -359.9 * (self.pct / 100.0)
        if self.pct > 0:
            self.create_arc(pad, pad, s - pad, s - pad, start=90, extent=extent, style="arc", outline=color, width=12)
        label = f"{self.pct:.0f}%" if self.pct else ("…" if self.scanning else "0%")
        self.create_text(s / 2, s / 2 - 10, text=label, fill=INK, font=theme.FONT_NUM)
        self.create_text(s / 2, s / 2 + 18, text=self.caption, fill=ACCENT if self.scanning else MUTED, font=FONT_TINY)


class ScanBar(tk.Canvas):
    def __init__(self, master: tk.Misc) -> None:
        bg = master.cget("bg") if "bg" in master.keys() else BG
        super().__init__(master, height=3, bg=bg, highlightthickness=0, bd=0)
        self.progress = 0.0
        self.scanning = False
        self.phase = 0.0
        self.bind("<Configure>", lambda _e: self._draw())

    def set(self, value: float) -> None:
        self.progress = max(0.0, min(1.0, value))
        self._draw()

    def set_scanning(self, scanning: bool) -> None:
        self.scanning = scanning
        self._draw()

    def tick(self, phase: float) -> None:
        return

    def _draw(self) -> None:
        self.delete("all")
        w = max(self.winfo_width(), 10)
        self.create_rectangle(0, 0, w, 3, fill=LINE, outline="")
        fill_w = w * self.progress
        if fill_w > 0:
            self.create_rectangle(0, 0, fill_w, 3, fill=ACCENT, outline="")


class NavItem(tk.Canvas):
    def __init__(self, master: tk.Misc, num: str, label: str, command: Callable) -> None:
        super().__init__(master, height=42, bg=SIDE, highlightthickness=0, bd=0, cursor="hand2")
        self.num = num
        self.label = label
        self.command = command
        self.active = False
        self.hover = False
        self.bind("<Configure>", lambda _e: self._draw())
        self.bind("<Enter>", self._enter)
        self.bind("<Leave>", self._leave)
        self.bind("<Button-1>", lambda _e: self.command())

    def set_active(self, active: bool) -> None:
        self.active = active
        self._draw()

    def _enter(self, _e=None) -> None:
        self.hover = True
        self._draw()

    def _leave(self, _e=None) -> None:
        self.hover = False
        self._draw()

    def _draw(self) -> None:
        self.delete("all")
        w = max(self.winfo_width(), 40)
        h = 42
        if self.active:
            round_rect(self, 8, 3, w - 8, h - 3, 10, fill=SIDE_2, outline=SIDE_2)
            self.create_rectangle(8, 12, 11, h - 12, fill=ACCENT, outline=ACCENT)
            fg, num_fg, weight = SIDE_INK, ACCENT, FONT_UI_B
        elif self.hover:
            round_rect(self, 8, 3, w - 8, h - 3, 10, fill="#141210", outline="#141210")
            fg, num_fg, weight = SIDE_INK, SIDE_MUTED, FONT_NAV
        else:
            fg, num_fg, weight = SIDE_INK, SIDE_MUTED, FONT_NAV
        self.create_text(26, h / 2, text=self.num, fill=num_fg, font=FONT_TINY, anchor="w")
        self.create_text(48, h / 2, text=self.label, fill=fg, font=weight, anchor="w")


class Chip(tk.Canvas):
    def __init__(self, master: tk.Misc, text: str, command: Callable) -> None:
        bg = master.cget("bg") if "bg" in master.keys() else BG
        face = font_obj(FONT_SMALL)
        width = face.measure(text) + 24
        super().__init__(master, height=30, width=width, bg=bg, highlightthickness=0, bd=0, cursor="hand2")
        self._text = text
        self._command = command
        self.active = False
        self.hover = False
        self.bind("<Enter>", lambda _e: self._set_hover(True))
        self.bind("<Leave>", lambda _e: self._set_hover(False))
        self.bind("<Button-1>", lambda _e: self._command())
        self._draw()

    def set_active(self, active: bool) -> None:
        self.active = active
        self._draw()

    def _set_hover(self, hover: bool) -> None:
        self.hover = hover
        self._draw()

    def _draw(self) -> None:
        self.delete("all")
        w = int(self.cget("width"))
        h = 30
        if self.active:
            fill, fg, outline = ACCENT, "#12110e", ACCENT
        elif self.hover:
            fill, fg, outline = ROW_HOVER, INK, LINE
        else:
            fill, fg, outline = SURFACE, INK, LINE
        round_rect(self, 1, 1, w - 1, h - 1, 14, fill=fill, outline=outline)
        self.create_text(w / 2, h / 2, text=self._text, fill=fg, font=FONT_SMALL)


class SlimScroll(tk.Canvas):
    """Tenký tmavý posúvač namiesto bieleho aqua pruhu."""

    def __init__(self, master: tk.Misc, command: Callable, bg: str = SURFACE, width: int = 10) -> None:
        super().__init__(master, width=width, bg=bg, highlightthickness=0, bd=0, cursor="arrow")
        self.command = command
        self.first = 0.0
        self.last = 1.0
        self._hover = False
        self._drag: float | None = None
        self.bind("<Configure>", lambda _e: self._draw())
        self.bind("<Enter>", self._enter)
        self.bind("<Leave>", self._leave)
        self.bind("<Button-1>", self._press)
        self.bind("<B1-Motion>", self._motion)
        self.bind("<ButtonRelease-1>", self._release)
        self.bind("<MouseWheel>", self._wheel)

    def set(self, first: str | float, last: str | float) -> None:
        self.first = float(first)
        self.last = float(last)
        self._draw()

    def _thumb(self) -> tuple[float, float]:
        h = max(self.winfo_height(), 1)
        span = max(self.last - self.first, 0.0)
        if span >= 0.999:
            return 0.0, 0.0
        y1 = self.first * h
        y2 = self.last * h
        if y2 - y1 < 28:
            mid = (y1 + y2) / 2
            y1 = max(0, mid - 14)
            y2 = min(h, y1 + 28)
        return y1, y2

    def _draw(self) -> None:
        self.delete("all")
        y1, y2 = self._thumb()
        if y2 <= y1:
            return
        w = max(self.winfo_width(), 8)
        fill = ACCENT if self._hover or self._drag is not None else LINE
        round_rect(self, 2, y1 + 2, w - 2, y2 - 2, 3, fill=fill, outline=fill)

    def _enter(self, _e=None) -> None:
        self._hover = True
        self.configure(cursor="hand2")
        self._draw()

    def _leave(self, _e=None) -> None:
        self._hover = False
        self._drag = None
        self.configure(cursor="arrow")
        self._draw()

    def _press(self, event) -> None:
        y1, y2 = self._thumb()
        if y2 <= y1:
            return
        if y1 <= event.y <= y2:
            self._drag = event.y - y1
            self._draw()
            return
        self.command("scroll", -1 if event.y < y1 else 1, "pages")

    def _motion(self, event) -> None:
        if self._drag is None:
            return
        h = max(self.winfo_height(), 1)
        span = max(self.last - self.first, 0.01)
        top = (event.y - self._drag) / h
        top = min(max(top, 0.0), 1.0 - span)
        self.command("moveto", top)

    def _release(self, _e=None) -> None:
        self._drag = None
        self._draw()

    def _wheel(self, event) -> None:
        steps = -1 if event.delta > 0 else 1
        self.command("scroll", steps, "units")


class DataTable(tk.Frame):
    HEAD_H = 34
    ROW_H = 36

    def __init__(
        self,
        master: tk.Misc,
        columns: tuple[str, ...],
        headings: tuple[str, ...],
        weights: tuple[int, ...],
        selectmode: str = "browse",
        on_select: Callable | None = None,
        on_open: Callable | None = None,
        anchors: dict[str, str] | None = None,
    ) -> None:
        super().__init__(master, bg=SURFACE, highlightthickness=0)
        self.columns = columns
        self.headings = headings
        self.weights = weights
        self.selectmode = selectmode
        self.on_select = on_select
        self.on_open = on_open
        self.anchors = anchors or {}
        self.rows: list[dict] = []
        self.selected: list[str] = []
        self.hover_iid: str | None = None
        self._anchor_iid: str | None = None
        self.empty_text = "Nič sa nenašlo"
        self.shimmer = 0.0
        self.scanning = False
        self.sort_col: str | None = None
        self.sort_desc = True
        self._row_widgets: dict[str, dict] = {}
        self._tip: tk.Toplevel | None = None
        self._tip_after: str | None = None

        self.checkable = selectmode == "extended"
        self.head = tk.Frame(self, bg=SURFACE_2, height=self.HEAD_H)
        self.head.pack(fill="x")
        self.head.pack_propagate(False)
        self._head_labels: list[tk.Label] = []
        self._head_check: tk.Label | None = None
        if self.checkable:
            self._head_check = tk.Label(self.head, text="", bg=SURFACE_2, fg=MUTED, font=FONT_TINY, width=3)
        for col, title in zip(self.columns, self.headings):
            anchor = self._anchor(col)
            lbl = tk.Label(
                self.head,
                text=title.upper(),
                bg=SURFACE_2,
                fg=MUTED,
                font=FONT_TINY,
                anchor=anchor,
                cursor="hand2",
            )
            lbl.bind("<Button-1>", lambda _e, key=col: self.sort_by(key))
            self._head_labels.append(lbl)

        body_row = tk.Frame(self, bg=SURFACE)
        body_row.pack(fill="both", expand=True)
        self.body = tk.Canvas(body_row, bg=SURFACE, highlightthickness=0, bd=0)
        self.scroll = SlimScroll(body_row, command=self.body.yview, bg=SURFACE)
        self.body.configure(yscrollcommand=self.scroll.set)
        self.inner = tk.Frame(self.body, bg=SURFACE)
        self._inner_id = self.body.create_window((0, 0), window=self.inner, anchor="nw")
        self.empty_lbl = tk.Label(self.inner, text=self.empty_text, bg=SURFACE, fg=MUTED, font=FONT_UI, pady=28)
        self.body.pack(side="left", fill="both", expand=True)
        self.scroll.pack(side="right", fill="y")
        self.configure(takefocus=1)
        self.body.configure(takefocus=1)

        self.head.bind("<Configure>", lambda _e: self._layout_head())
        self.body.bind("<Configure>", self._on_body_configure)
        self.inner.bind("<Configure>", lambda _e: self._sync_scroll())
        self._bind_wheel(self.body)
        self._bind_wheel(self.inner)
        self.bind("<Down>", self._key_down)
        self.bind("<Up>", self._key_up)
        self.bind("<space>", self._key_space)
        self.bind("<Return>", self._key_open)
        self.body.bind("<Down>", self._key_down)
        self.body.bind("<Up>", self._key_up)
        self.body.bind("<space>", self._key_space)
        self.body.bind("<Return>", self._key_open)
        self.bind("<Enter>", lambda _e: self.body.focus_set())
        self.bind("<Map>", lambda _e: self.after_idle(self.refresh_view))
        self.bind("<Configure>", lambda _e: self.after_idle(self._layout_cells))

    def _anchor(self, col: str) -> str:
        if col in self.anchors:
            return "e" if self.anchors[col] == "e" else "w"
        return "e" if col in {"size", "version"} else "w"

    def _bind_wheel(self, widget: tk.Misc) -> None:
        widget.bind("<MouseWheel>", self._wheel)
        widget.bind("<Button-4>", lambda e: self.body.yview_scroll(-1, "units"))
        widget.bind("<Button-5>", lambda e: self.body.yview_scroll(1, "units"))

    def set_scanning(self, scanning: bool) -> None:
        self.scanning = scanning
        if scanning and not self.rows:
            self.empty_text = "Meriam…"
            self.refresh_view()
        elif not scanning and not self.rows and self.empty_text == "Meriam…":
            self.empty_text = "Nič sa nenašlo"
            self.refresh_view()

    def tick(self, phase: float) -> None:
        return

    def sort_by(self, col: str) -> None:
        if col not in self.columns:
            return
        if self.sort_col == col:
            self.sort_desc = not self.sort_desc
        else:
            self.sort_col = col
            self.sort_desc = col == "size"
        self._apply_sort()
        self._paint_headings()
        self._rebuild_rows()
        if self.selected:
            self.see(self.selected[0])

    def _apply_sort(self) -> None:
        if not self.sort_col:
            return
        index = self.columns.index(self.sort_col)

        def key(row: dict):
            if self.sort_col == "size":
                pending = 1 if row.get("pending") else 0
                return (pending, int(row.get("size") or 0))
            values = row.get("values") or ()
            value = values[index] if index < len(values) else ""
            return str(value).lower()

        self.rows = sorted(self.rows, key=key, reverse=self.sort_desc)
        if self.sort_col == "size":
            # Pending rows stay at the bottom in both directions.
            ready = [row for row in self.rows if not row.get("pending")]
            waiting = [row for row in self.rows if row.get("pending")]
            self.rows = ready + waiting

    def _paint_headings(self) -> None:
        for col, title, lbl in zip(self.columns, self.headings, self._head_labels):
            mark = ""
            if self.sort_col == col:
                mark = " ↓" if self.sort_desc else " ↑"
            lbl.configure(text=title.upper() + mark, fg=ACCENT if self.sort_col == col else MUTED)

    def set_rows(self, rows: list[dict], empty_text: str = "Nič sa nenašlo") -> None:
        ordered = list(rows)
        if self.sort_col:
            previous = self.rows
            self.rows = ordered
            self._apply_sort()
            ordered = self.rows
            self.rows = previous
        same = [r["iid"] for r in self.rows] == [r["iid"] for r in ordered] and bool(self._row_widgets)
        scroll = self.body.yview()
        self.rows = ordered
        self.empty_text = empty_text
        keep = [iid for iid in self.selected if any(r["iid"] == iid for r in rows)]
        self.selected = keep
        self.hover_iid = None
        if same:
            self._paint_row_values()
            self._paint_selection()
            self._layout_cells()
        else:
            self._rebuild_rows()
            if scroll:
                self.body.yview_moveto(scroll[0])

    def refresh_view(self) -> None:
        self._layout_head()
        if self.rows and self._row_widgets:
            self._layout_cells()
            self._sync_scroll()
        else:
            self._rebuild_rows()

    def selection(self) -> list[str]:
        return list(self.selected)

    def selection_set(self, iids: list[str]) -> None:
        valid = {r["iid"] for r in self.rows if r.get("selectable", True)}
        self.selected = [iid for iid in iids if iid in valid]
        self._paint_selection()
        if self.on_select:
            self.on_select()

    def selection_remove(self) -> None:
        self.selected = []
        self._paint_selection()
        if self.on_select:
            self.on_select()

    def focus_set(self) -> None:  # type: ignore[override]
        self.body.focus_set()

    def move_selection(self, delta: int) -> None:
        ids = [r["iid"] for r in self.rows if r.get("selectable", True)]
        if not ids:
            return
        if self.selected and self.selected[0] in ids:
            index = ids.index(self.selected[-1] if delta > 0 else self.selected[0])
            index = max(0, min(len(ids) - 1, index + delta))
        else:
            index = 0 if delta > 0 else len(ids) - 1
        iid = ids[index]
        self._anchor_iid = iid
        self.selection_set([iid])
        self.see(iid)

    def see(self, iid: str) -> None:
        widgets = self._row_widgets.get(iid)
        if not widgets:
            return
        self.update_idletasks()
        row_y = widgets["wrap"].winfo_y()
        row_h = max(widgets["wrap"].winfo_height(), self.ROW_H)
        total = max(self.inner.winfo_height(), 1)
        view_top = self.body.canvasy(0)
        view_h = max(self.body.winfo_height(), 1)
        if row_y < view_top:
            self.body.yview_moveto(row_y / total)
        elif row_y + row_h > view_top + view_h:
            self.body.yview_moveto(max(0.0, (row_y + row_h - view_h) / total))

    def _key_down(self, _event=None):
        self.move_selection(1)
        return "break"

    def _key_up(self, _event=None):
        self.move_selection(-1)
        return "break"

    def _key_space(self, _event=None):
        self.toggle_current()
        return "break"

    def _key_open(self, _event=None):
        self.open_current()
        return "break"

    def toggle_current(self) -> None:
        if not self.rows:
            return
        if not self.selected:
            self.move_selection(1)
            return
        iid = self.selected[-1]
        row = self.row(iid)
        if not row or not row.get("selectable", True):
            return
        if self.selectmode == "extended" and iid in self.selected:
            self.selected = [item for item in self.selected if item != iid]
            self._paint_selection()
            if self.on_select:
                self.on_select()
            return
        self.selection_set([iid])

    def open_current(self) -> None:
        iid = self.selected[0] if self.selected else self.hover_iid
        if iid:
            self._open_iid(iid)

    def row(self, iid: str) -> dict | None:
        return next((r for r in self.rows if r["iid"] == iid), None)

    def _layout_head(self) -> None:
        width = max(self.body.winfo_width() or self.head.winfo_width(), 40)
        x = 0
        if self._head_check is not None:
            self._head_check.place(x=0, y=0, width=36, height=self.HEAD_H)
            x = 36
            width = max(width - 36, 40)
        total = sum(self.weights) or 1
        start = x
        usable = width
        for i, (lbl, weight) in enumerate(zip(self._head_labels, self.weights)):
            cw = int(usable * weight / total)
            if i == len(self.weights) - 1:
                cw = start + usable - x
            lbl.place(x=x, y=0, width=cw, height=self.HEAD_H)
            x += cw

    def _on_body_configure(self, event) -> None:
        self.body.itemconfigure(self._inner_id, width=event.width)
        self._layout_head()
        self._layout_cells()
        self._sync_scroll()

    def _sync_scroll(self) -> None:
        self.body.configure(scrollregion=self.body.bbox("all") or (0, 0, 0, 0))

    def _rebuild_rows(self) -> None:
        self._hide_tip()
        for child in self.inner.winfo_children():
            child.destroy()
        self._row_widgets = {}
        if not self.rows:
            self.empty_lbl = tk.Label(
                self.inner,
                text=self.empty_text,
                bg=SURFACE,
                fg=ACCENT if self.scanning else MUTED,
                font=FONT_UI,
                pady=28,
            )
            self.empty_lbl.pack(fill="x")
            self._bind_wheel(self.empty_lbl)
            self._sync_scroll()
            return
        max_size = max((r.get("size") or 0) for r in self.rows) or 1
        for i, row in enumerate(self.rows):
            self._make_row(i, row, max_size)
        self._paint_selection()
        self._sync_scroll()

    def _make_row(self, index: int, row: dict, max_size: int) -> None:
        iid = row["iid"]
        bg = self._base_bg(row, index)
        wrap = tk.Frame(self.inner, bg=bg, height=self.ROW_H)
        wrap.pack(fill="x")
        wrap.pack_propagate(False)
        col_offset = 1 if self.checkable else 0
        check = None
        if self.checkable:
            wrap.grid_columnconfigure(0, weight=0, minsize=36)
            mark = self._check_mark(row, iid)
            check = tk.Label(wrap, text=mark, bg=bg, fg=self._check_fg(row), font=FONT_UI_B, width=3)
            check.grid(row=0, column=0, sticky="nsew")
        for i, weight in enumerate(self.weights):
            wrap.grid_columnconfigure(i + col_offset, weight=weight, uniform=f"c{id(self)}")
        labels = []
        values = row.get("values") or ()
        size = row.get("size") or 0
        for i, (col, value) in enumerate(zip(self.columns, values)):
            fg = self._cell_fg(row, col, size)
            lbl = tk.Label(
                wrap,
                text=str(value),
                bg=bg,
                fg=fg,
                font=FONT_MONO if col == "path" else FONT_UI,
                anchor=self._anchor(col),
                padx=10,
            )
            lbl.grid(row=0, column=i + col_offset, sticky="nsew")
            labels.append(lbl)
        bar = tk.Frame(wrap, bg=ACCENT_SOFT, height=2)
        if size and "size" in self.columns:
            frac = min(1.0, size / max_size)
            bar.place(x=8, rely=1.0, y=-2, relwidth=max(frac, 0.02), width=-16, height=2)
        widgets = {
            "wrap": wrap,
            "labels": labels,
            "bar": bar,
            "index": index,
            "check": check,
            "values": tuple(str(v) for v in values),
        }
        self._row_widgets[iid] = widgets
        self.after_idle(self._layout_cells)
        bindable = [wrap, *labels]
        if check is not None:
            bindable.append(check)
        for widget in bindable:
            widget.bind("<Enter>", lambda _e, key=iid: self._hover(key))
            widget.bind("<Leave>", lambda _e: self._leave_row())
            widget.bind("<Button-1>", lambda e, key=iid: self._click_iid(e, key))
            widget.bind("<Double-1>", lambda _e, key=iid: self._open_iid(key))
            self._bind_wheel(widget)

    def _base_bg(self, row: dict, index: int) -> str:
        tone = row.get("tone")
        if tone == "summary":
            return "#262018"
        if tone == "locked":
            return "#1c1916"
        if tone == "system":
            return "#1a1815"
        return ROW_ALT if index % 2 else ROW

    def _cell_fg(self, row: dict, col: str, size: int) -> str:
        if row.get("tone") in {"summary", "locked", "system"}:
            return MUTED
        if col in {"path", "note", "kind", "detail"}:
            return MUTED
        if col == "size":
            return ACCENT if size else MUTED
        return INK

    def _check_mark(self, row: dict, iid: str) -> str:
        if row.get("tone") == "summary":
            return "Σ"
        if not row.get("selectable", True):
            return "–"
        return "✓" if iid in self.selected else ""

    def _check_fg(self, row: dict) -> str:
        if row.get("tone") == "summary":
            return ACCENT
        if not row.get("selectable", True):
            return MUTED
        return ACCENT

    def _row_bg(self, iid: str, index: int) -> str:
        if iid in self.selected:
            return SELECT
        if iid == self.hover_iid:
            return ROW_HOVER
        row = self.row(iid) or {}
        return self._base_bg(row, index)

    def _leave_row(self) -> None:
        self._hover(None)
        self._hide_tip()

    def _hover(self, iid: str | None) -> None:
        if iid == self.hover_iid:
            return
        self.hover_iid = iid
        self._paint_selection()
        self._hide_tip()
        row = self.row(iid) if iid else None
        path = (row or {}).get("path") or ""
        if path:
            self._tip_after = self.after(280, lambda p=path: self._show_tip(p))

    def _paint_row_values(self) -> None:
        max_size = max((r.get("size") or 0) for r in self.rows) or 1
        for row in self.rows:
            widgets = self._row_widgets.get(row["iid"])
            if not widgets:
                continue
            values = tuple(str(v) for v in (row.get("values") or ()))
            widgets["values"] = values
            size = row.get("size") or 0
            for lbl, col in zip(widgets["labels"], self.columns):
                lbl.configure(fg=self._cell_fg(row, col, size))
            bar = widgets["bar"]
            if size and "size" in self.columns:
                frac = min(1.0, size / max_size)
                bar.place(x=8, rely=1.0, y=-2, relwidth=max(frac, 0.02), width=-16, height=2)
            else:
                bar.place_forget()
        self._layout_cells()

    def _layout_cells(self) -> None:
        if getattr(self, "_laying_out", False):
            return
        labels = [lbl for widgets in self._row_widgets.values() for lbl in widgets["labels"]]
        if labels and min(lbl.winfo_width() for lbl in labels) <= 24:
            if not getattr(self, "_layout_retry", False):
                self._layout_retry = True
                self.after_idle(self._retry_layout_cells)
            return
        self._laying_out = True
        try:
            for widgets in self._row_widgets.values():
                values = widgets.get("values") or ()
                for lbl, col, value in zip(widgets["labels"], self.columns, values):
                    spec = FONT_MONO if col == "path" else FONT_UI
                    max_w = max(lbl.winfo_width() - 20, 24)
                    text = ellipsize(spec, str(value), max_w)
                    if lbl.cget("text") != text:
                        lbl.configure(text=text)
        finally:
            self._laying_out = False

    def _retry_layout_cells(self) -> None:
        self._layout_retry = False
        self._layout_cells()

    def _paint_selection(self) -> None:
        for iid, widgets in self._row_widgets.items():
            bg = self._row_bg(iid, widgets["index"])
            widgets["wrap"].configure(bg=bg)
            for lbl in widgets["labels"]:
                lbl.configure(bg=bg)
            check = widgets.get("check")
            if check is not None:
                row = self.row(iid) or {}
                check.configure(bg=bg, fg=self._check_fg(row), text=self._check_mark(row, iid))

    def _show_tip(self, text: str) -> None:
        self._hide_tip()
        tip = tk.Toplevel(self)
        tip.wm_overrideredirect(True)
        tip.configure(bg=LINE)
        tk.Label(
            tip,
            text=text,
            bg=SURFACE_2,
            fg=INK,
            font=FONT_MONO,
            padx=8,
            pady=4,
        ).pack(padx=1, pady=1)
        x = self.winfo_pointerx() + 14
        y = self.winfo_pointery() + 16
        tip.geometry(f"+{x}+{y}")
        self._tip = tip

    def _hide_tip(self) -> None:
        if self._tip_after is not None:
            try:
                self.after_cancel(self._tip_after)
            except tk.TclError:
                pass
            self._tip_after = None
        if self._tip is not None:
            try:
                self._tip.destroy()
            except tk.TclError:
                pass
            self._tip = None

    def _click_iid(self, event, iid: str) -> None:
        row = self.row(iid)
        if not row or not row.get("selectable", True):
            return
        shift = bool(event.state & 0x0001)
        cmd = bool(event.state & 0x0008) or bool(event.state & 0x0004)
        if self.selectmode == "extended" and shift and self._anchor_iid:
            ids = [r["iid"] for r in self.rows if r.get("selectable", True)]
            if self._anchor_iid in ids and iid in ids:
                a, b = ids.index(self._anchor_iid), ids.index(iid)
                lo, hi = min(a, b), max(a, b)
                self.selected = ids[lo : hi + 1]
            else:
                self.selected = [iid]
        elif self.selectmode == "extended":
            if iid in self.selected:
                self.selected = [x for x in self.selected if x != iid]
            else:
                self.selected.append(iid)
            self._anchor_iid = iid
        else:
            self.selected = [iid]
            self._anchor_iid = iid
        self._paint_selection()
        self.body.focus_set()
        if self.on_select:
            self.on_select()

    def _open_iid(self, iid: str) -> None:
        if self.on_open:
            self.on_open(iid)

    def _wheel(self, event) -> None:
        step = -1 if event.delta > 0 else 1
        self.body.yview_scroll(step, "units")


def confirm_action(parent: tk.Misc, title: str, body: str, confirm_text: str = "Áno, pokračovať") -> bool:
    result = {"ok": False}
    root = parent.winfo_toplevel()
    win = tk.Toplevel(root)
    win.title(title)
    win.configure(bg=SURFACE)
    win.transient(root)
    win.resizable(False, False)
    aqua = str(root.tk.call("tk", "windowingsystem")) == "aqua"
    if not aqua:
        win.grab_set()

    head = tk.Frame(win, bg=SURFACE)
    head.pack(fill="x", padx=22, pady=(18, 8))
    tk.Label(head, text=title, bg=SURFACE, fg=INK, font=FONT_UI_B, anchor="w").pack(side="left", fill="x", expand=True)
    close_btn = tk.Label(head, text="x", bg=SURFACE, fg=MUTED, font=FONT_UI_B, padx=6, cursor="hand2")
    close_btn.pack(side="right")
    lines = body.count("\n") + 1
    box_h = min(max(lines, 6), 14)
    listing = tk.Text(
        win,
        bg=SURFACE,
        fg=MUTED,
        font=FONT_SMALL,
        relief="flat",
        highlightthickness=0,
        wrap="word",
        height=box_h,
        width=52,
        padx=0,
        pady=0,
    )
    listing.insert("1.0", body)
    listing.configure(state="disabled")
    listing.pack(fill="both", expand=True, padx=22, pady=(0, 16))

    actions = tk.Frame(win, bg=SURFACE)
    actions.pack(fill="x", padx=22, pady=(0, 18))

    def _close(ok: bool) -> None:
        result["ok"] = ok
        if not aqua:
            try:
                win.grab_release()
            except tk.TclError:
                pass
        try:
            win.destroy()
        except tk.TclError:
            pass
        try:
            root.lift()
            root.focus_force()
        except tk.TclError:
            pass

    PillButton(actions, "Zrušiť", lambda: _close(False), kind="ghost", height=36, width=110).pack(side="right", padx=(8, 0))
    PillButton(actions, confirm_text, lambda: _close(True), kind="danger", height=36, width=190).pack(side="right")
    close_btn.bind("<Button-1>", lambda _e: _close(False))
    close_btn.bind("<Enter>", lambda _e: close_btn.configure(fg=INK))
    close_btn.bind("<Leave>", lambda _e: close_btn.configure(fg=MUTED))

    win.bind("<Escape>", lambda _e: _close(False))
    win.protocol("WM_DELETE_WINDOW", lambda: _close(False))
    win.update_idletasks()
    px = root.winfo_rootx()
    py = root.winfo_rooty()
    pw = root.winfo_width()
    ph = root.winfo_height()
    ww = max(win.winfo_width(), 480)
    wh = min(max(win.winfo_height(), 240), max(ph - 40, 240))
    win.geometry(f"{ww}x{wh}+{px + (pw - ww) // 2}+{py + (ph - wh) // 2}")
    win.lift()
    win.focus_force()
    parent.wait_window(win)
    return bool(result["ok"])


SCAN_STAGES = (
    ("disk", "Disk"),
    ("list", "Priečinky"),
    ("home", "Home"),
    ("lib", "Library"),
    ("del", "Čistenie"),
    ("files", "Súbory"),
    ("tips", "Návrhy"),
    ("prot", "Ochrana"),
    ("deps", "Závislosti"),
)


class ScanHUD(tk.Frame):
    def __init__(self, master: tk.Misc, on_cancel: Callable | None = None) -> None:
        super().__init__(master, bg=SURFACE, highlightbackground=LINE, highlightthickness=1)
        self.phase = 0.0
        self.elapsed = 0.0
        self.progress = 0.0
        self.done = False
        self.current = "Pripravujem meranie"
        self.states = {key: "wait" for key, _ in SCAN_STAGES}

        self.radar = tk.Canvas(self, width=78, height=78, bg=SURFACE, highlightthickness=0, bd=0)
        self.radar.pack(side="left", padx=(14, 8), pady=10)

        mid = tk.Frame(self, bg=SURFACE)
        mid.pack(side="left", fill="both", expand=True, pady=12)
        self.kicker = tk.Label(mid, text="PREBIEHA SKEN", bg=SURFACE, fg=ACCENT, font=FONT_TINY, anchor="w")
        self.kicker.pack(fill="x")
        self.title = tk.Label(mid, text=self.current, bg=SURFACE, fg=INK, font=FONT_UI_B, anchor="w")
        self.title.pack(fill="x")
        self.stages = tk.Canvas(mid, height=22, bg=SURFACE, highlightthickness=0, bd=0)
        self.stages.pack(fill="x", pady=(8, 0))
        self.stages.bind("<Configure>", lambda _e: self._draw_stages())

        right = tk.Frame(self, bg=SURFACE)
        right.pack(side="right", padx=18, pady=12)
        tk.Label(right, text="ČAS", bg=SURFACE, fg=MUTED, font=FONT_TINY, anchor="e").pack(fill="x")
        self.clock = tk.Label(right, text="0.0 s", bg=SURFACE, fg=INK, font=FONT_NUM, anchor="e")
        self.clock.pack(fill="x")
        self.pct_lbl = tk.Label(right, text="0 %", bg=SURFACE, fg=ACCENT, font=FONT_SMALL, anchor="e")
        self.pct_lbl.pack(fill="x")
        self.cancel_lbl = tk.Label(
            right,
            text="Zrušiť sken",
            bg=SURFACE,
            fg=ACCENT,
            font=FONT_SMALL,
            anchor="e",
            cursor="hand2",
        )
        if on_cancel:
            self.cancel_lbl.pack(fill="x", pady=(6, 0))
            self.cancel_lbl.bind("<Button-1>", lambda _e: on_cancel())
            self.cancel_lbl.bind("<Enter>", lambda _e: self.cancel_lbl.configure(fg=INK))
            self.cancel_lbl.bind("<Leave>", lambda _e: self.cancel_lbl.configure(fg=ACCENT))

    def reset(self) -> None:
        self.done = False
        self.progress = 0.0
        self.elapsed = 0.0
        self.current = "Čítam disk"
        self.states = {key: "wait" for key, _ in SCAN_STAGES}
        self.states["disk"] = "run"
        self.kicker.configure(text="PREBIEHA SKEN", fg=ACCENT)
        self.title.configure(text=self.current)
        self.clock.configure(text="0.0 s")
        self.pct_lbl.configure(text="0 %")
        self._draw_radar()
        self._draw_stages()

    def mark(self, key: str, state: str, label: str | None = None) -> None:
        if key in self.states:
            self.states[key] = state
        if label:
            self.current = label
            self.title.configure(text=label)
        done = sum(1 for value in self.states.values() if value == "done")
        self.progress = done / max(len(self.states), 1)
        self.pct_lbl.configure(text=f"{self.progress * 100:.0f} %")
        self._draw_stages()
        self._draw_radar()

    def finish(self, ok: bool = True) -> None:
        self.done = True
        self.progress = 1.0 if ok else self.progress
        if ok:
            for key in self.states:
                self.states[key] = "done"
            self.kicker.configure(text="SKEN HOTOVÝ", fg="#4cbf86")
            self.title.configure(text="Meranie je kompletné")
            self.pct_lbl.configure(text="100 %", fg="#4cbf86")
        else:
            self.kicker.configure(text="SKEN ZLYHAL", fg=CLAY)
            self.title.configure(text="Meranie sa nepodarilo")
            self.pct_lbl.configure(fg=CLAY)
        self._draw_radar()
        self._draw_stages()

    def tick(self, phase: float, elapsed: float) -> None:
        self.phase = phase
        self.elapsed = elapsed
        self.clock.configure(text=f"{elapsed:.1f} s")

    def _draw_radar(self) -> None:
        c = self.radar
        c.delete("all")
        cx = cy = 39
        for r, shade in ((32, LINE), (22, "#2a261f"), (12, LINE)):
            c.create_oval(cx - r, cy - r, cx + r, cy + r, outline=shade)
        if self.done:
            c.create_oval(cx - 32, cy - 32, cx + 32, cy + 32, outline="#4cbf86", width=2)
            c.create_text(cx, cy, text="OK", fill="#4cbf86", font=FONT_TINY)
            return
        extent = -359.9 * self.progress if self.progress else 0
        if extent:
            c.create_arc(cx - 30, cy - 30, cx + 30, cy + 30, start=90, extent=extent, style="arc", outline=ACCENT, width=4)
        c.create_text(cx, cy, text=f"{self.progress * 100:.0f}%", fill=INK, font=FONT_TINY)

    def _draw_stages(self) -> None:
        c = self.stages
        c.delete("all")
        w = max(c.winfo_width(), 40)
        n = len(SCAN_STAGES)
        slot = w / n
        for i, (key, label) in enumerate(SCAN_STAGES):
            state = self.states.get(key, "wait")
            x = slot * i + 6
            if state == "done":
                fill, fg = "#4cbf86", "#4cbf86"
            elif state == "run":
                fill, fg = ACCENT, ACCENT
            else:
                fill, fg = LINE, MUTED
            c.create_oval(x, 7, x + 8, 15, fill=fill, outline=fill)
            c.create_text(x + 12, 11, text=label, fill=fg, font=FONT_TINY, anchor="w")


class DepTree(tk.Frame):
    """Skladací strom závislostí s medenými vetvami."""

    ROW_H = 32
    STEP = 18

    def __init__(self, master: tk.Misc, on_pick: Callable[[str], None] | None = None) -> None:
        super().__init__(master, bg=SURFACE, highlightthickness=0)
        self.on_pick = on_pick
        self._tree: dict | None = None
        self._collapsed: set[str] = set()
        self._rows: list[dict] = []
        self._row_widgets: list[dict] = []
        self._hover_key: str | None = None
        self._sel_key: str | None = None
        self._mode = "empty"
        self._current = ""

        head = tk.Frame(self, bg=SURFACE)
        head.pack(fill="x", padx=16, pady=(14, 0))
        tk.Label(head, text="STROM ZÁVISLOSTÍ", bg=SURFACE, fg=MUTED, font=FONT_TINY, anchor="w").pack(
            side="left"
        )
        self.count_lbl = tk.Label(head, text="", bg=SURFACE, fg=MUTED, font=FONT_TINY, anchor="e")
        self.count_lbl.pack(side="right")

        title_row = tk.Frame(self, bg=SURFACE)
        title_row.pack(fill="x", padx=16, pady=(6, 0))
        self.title_lbl = tk.Label(title_row, text="Vyber balík", bg=SURFACE, fg=INK, font=FONT_BRAND, anchor="w")
        self.title_lbl.pack(side="left", fill="x", expand=True)
        self.actions = tk.Frame(title_row, bg=SURFACE)
        self.actions.pack(side="right")
        self.fold_btn = self._action(self.actions, "Zložiť", self.collapse_all)
        self.open_btn = self._action(self.actions, "Rozbaliť", self.expand_all)
        self.open_btn.pack(side="right")
        self.fold_btn.pack(side="right", padx=(0, 10))

        self.meta_lbl = tk.Label(
            self,
            text="Pri Homebrew sa ukáže strom závislostí.",
            bg=SURFACE,
            fg=MUTED,
            font=FONT_SMALL,
            anchor="w",
            justify="left",
        )
        self.meta_lbl.pack(fill="x", padx=16, pady=(2, 8))
        self.meta_lbl.configure(wraplength=420)

        body_row = tk.Frame(self, bg=SURFACE)
        body_row.pack(fill="both", expand=True, padx=(8, 6), pady=(0, 4))
        self.body = tk.Canvas(body_row, bg=SURFACE, highlightthickness=0, bd=0)
        self.scroll = SlimScroll(body_row, command=self.body.yview, bg=SURFACE)
        self.body.configure(yscrollcommand=self.scroll.set)
        self.inner = tk.Frame(self.body, bg=SURFACE)
        self._inner_id = self.body.create_window((0, 0), window=self.inner, anchor="nw")
        self.body.pack(side="left", fill="both", expand=True)
        self.scroll.pack(side="right", fill="y")
        self.configure(takefocus=1)
        self.body.configure(takefocus=1)

        self.hint = tk.Label(
            self,
            text="",
            bg=SURFACE,
            fg=MUTED,
            font=FONT_TINY,
            anchor="w",
            justify="left",
        )
        self.hint.pack(fill="x", padx=16, pady=(0, 12))
        self.hint.configure(wraplength=420)

        self.body.bind("<Configure>", self._on_body_configure)
        self.inner.bind("<Configure>", lambda _e: self._sync_scroll())
        self._bind_wheel(self.body)
        self._bind_wheel(self.inner)
        self.bind("<Down>", self._key_down)
        self.bind("<Up>", self._key_up)
        self.body.bind("<Down>", self._key_down)
        self.body.bind("<Up>", self._key_up)
        self.bind("<Enter>", lambda _e: self.body.focus_set())
        self.set_empty()

    def _action(self, master: tk.Misc, text: str, command: Callable) -> tk.Label:
        lbl = tk.Label(master, text=text, bg=SURFACE, fg=ACCENT, font=FONT_SMALL, cursor="hand2")
        lbl.bind("<Button-1>", lambda _e: command())
        lbl.bind("<Enter>", lambda _e: lbl.configure(fg=INK))
        lbl.bind("<Leave>", lambda _e: lbl.configure(fg=ACCENT))
        return lbl

    def _show_actions(self, visible: bool) -> None:
        if visible:
            self.actions.pack(side="right")
        else:
            self.actions.pack_forget()

    def _bind_wheel(self, widget: tk.Misc) -> None:
        widget.bind("<MouseWheel>", self._wheel)
        widget.bind("<Button-4>", lambda _e: self.body.yview_scroll(-1, "units"))
        widget.bind("<Button-5>", lambda _e: self.body.yview_scroll(1, "units"))

    def _wheel(self, event) -> None:
        steps = -1 if event.delta > 0 else 1
        self.body.yview_scroll(steps, "units")

    def _on_body_configure(self, event) -> None:
        self.body.itemconfigure(self._inner_id, width=event.width)
        wrap = max(event.width - 8, 180)
        self.meta_lbl.configure(wraplength=wrap)
        self.hint.configure(wraplength=wrap)
        self._layout_names()
        self._sync_scroll()

    def _sync_scroll(self) -> None:
        self.body.configure(scrollregion=self.body.bbox("all") or (0, 0, 0, 0))

    def set_empty(self, text: str = "Vyber balík vľavo.\nPri Homebrew sa ukáže strom závislostí.") -> None:
        self._mode = "empty"
        self._tree = None
        self._current = ""
        self._collapsed.clear()
        self.title_lbl.configure(text="Vyber balík")
        self.count_lbl.configure(text="")
        self.meta_lbl.configure(text=text)
        self.hint.configure(text="")
        self._show_actions(False)
        self._clear_rows()

    def set_loading(self, name: str) -> None:
        self._mode = "loading"
        self._tree = None
        self._current = name
        self.title_lbl.configure(text=name)
        self.count_lbl.configure(text="")
        self.meta_lbl.configure(text="Meriam väzby…")
        self.hint.configure(text="Čítam strom z Homebrew.")
        self._show_actions(False)
        self._clear_rows()

    def set_error(self, name: str, message: str) -> None:
        self._mode = "error"
        self._tree = None
        self._current = name
        self.title_lbl.configure(text=name or "Strom")
        self.count_lbl.configure(text="")
        self.meta_lbl.configure(text=message)
        self.hint.configure(text="Skús balík vybrať znova, alebo spusti sken.")
        self._show_actions(False)
        self._clear_rows()

    def set_plain(self, name: str, version: str, detail: str, path: str = "") -> None:
        self._mode = "plain"
        self._tree = None
        self._current = name
        self.title_lbl.configure(text=name)
        self.count_lbl.configure(text="")
        bits = [part for part in (version, detail) if part and part != "—"]
        self.meta_lbl.configure(text="  ·  ".join(bits) if bits else "Bez stromu závislostí.")
        self.hint.configure(text="Strom závislostí je pri Homebrew formulách.")
        self._show_actions(False)
        self._clear_rows()
        lines = []
        if version:
            lines.append(f"Verzia    {version}")
        if detail:
            lines.append(detail)
        if path:
            lines.append(path)
        if lines:
            self._plain_block("\n".join(lines))

    def set_tree(self, payload: dict) -> None:
        root = payload.get("root")
        name = payload.get("name") or (root or {}).get("name") or ""
        if not payload.get("ok") or not root:
            self.set_error(name, payload.get("message") or "Homebrew strom sa nepodarilo načítať.")
            return
        self._mode = "tree"
        self._tree = root
        self._current = name
        self._sel_key = ""
        self._collapsed = self._default_collapsed(root)
        total = int(payload.get("total") or 0)
        repeats = int(payload.get("repeats") or 0)
        direct = len(root.get("children") or [])
        self.title_lbl.configure(text=name)
        if total:
            self.count_lbl.configure(text=sk_count(total, "väzba", "väzby", "väzieb"))
        else:
            self.count_lbl.configure(text="bez väzieb")
        meta = []
        if direct:
            meta.append(sk_count(direct, "priama väzba", "priame väzby", "priamych väzieb"))
        if repeats:
            meta.append(sk_count(repeats, "opakovaná", "opakované", "opakovaných"))
        if not total:
            meta.append("Balík nemá ďalšie závislosti.")
        elif repeats:
            meta.append("Opakovaný balík je zložený, kým ho nerozbalíš.")
        self.meta_lbl.configure(text="   ·   ".join(meta))
        self.hint.configure(text="Šípky chodia po strome. Klik zloží vetvu, názov otvorí strom toho balíka.")
        self._show_actions(bool(total))
        self._rebuild()

    def collapse_all(self) -> None:
        if not self._tree:
            return
        self._collapsed = self._keys_with_children(self._tree)
        self._rebuild(keep_view=True)

    def expand_all(self) -> None:
        if not self._tree:
            return
        self._collapsed.clear()
        self._rebuild(keep_view=True)

    def _default_collapsed(self, root: dict) -> set[str]:
        collapsed: set[str] = set()

        def walk(node: dict, path: tuple[str, ...]) -> None:
            key = "/".join(path)
            if node.get("repeat") and node.get("children"):
                collapsed.add(key)
            for child in node.get("children") or []:
                walk(child, path + (child["name"],))

        for child in root.get("children") or []:
            walk(child, (child["name"],))
        total, _repeats = self._count(root)
        if total > 48:
            collapsed |= self._keys_with_children(root, min_depth=1)
        return collapsed

    def _keys_with_children(self, root: dict, min_depth: int = 0) -> set[str]:
        keys: set[str] = set()

        def walk(node: dict, path: tuple[str, ...], depth: int) -> None:
            if node.get("children") and depth >= min_depth and path:
                keys.add("/".join(path))
            for child in node.get("children") or []:
                walk(child, path + (child["name"],), depth + 1)

        walk(root, tuple(), 0)
        return keys

    def _count(self, root: dict) -> tuple[int, int]:
        total = 0
        repeats = 0

        def walk(node: dict, is_root: bool = False) -> None:
            nonlocal total, repeats
            if not is_root:
                total += 1
                if node.get("repeat"):
                    repeats += 1
            for child in node.get("children") or []:
                walk(child)

        walk(root, True)
        return total, repeats

    def _clear_rows(self) -> None:
        for child in self.inner.winfo_children():
            child.destroy()
        self._row_widgets = []
        self._rows = []
        self._hover_key = None
        if self._mode != "tree":
            self._sel_key = None

    def _plain_block(self, text: str) -> None:
        box = tk.Frame(self.inner, bg=SURFACE)
        box.pack(fill="x", padx=8, pady=18)
        tk.Label(
            box,
            text=text,
            bg=SURFACE,
            fg=MUTED,
            font=FONT_UI,
            anchor="w",
            justify="left",
            wraplength=360,
        ).pack(fill="x")
        self._bind_wheel(box)
        self.body.yview_moveto(0)

    def _visible_rows(self) -> list[dict]:
        root = self._tree
        if not root:
            return []
        rows = [
            {
                "key": "",
                "name": root["name"],
                "depth": 0,
                "repeat": False,
                "children": bool(root.get("children")),
                "expanded": True,
                "last": True,
                "trail": (),
                "hidden": 0,
            }
        ]

        def walk(node: dict, path: tuple[str, ...], trail: tuple[bool, ...]) -> None:
            children = node.get("children") or []
            for i, child in enumerate(children):
                child_path = path + (child["name"],)
                key = "/".join(child_path)
                last = i == len(children) - 1
                kids = child.get("children") or []
                expanded = bool(kids) and key not in self._collapsed
                hidden = self._count_desc(child) if kids and not expanded else 0
                rows.append(
                    {
                        "key": key,
                        "name": child["name"],
                        "depth": len(child_path),
                        "repeat": bool(child.get("repeat")),
                        "children": bool(kids),
                        "expanded": expanded,
                        "last": last,
                        "trail": trail + (last,),
                        "hidden": hidden,
                    }
                )
                if expanded:
                    walk(child, child_path, trail + (last,))

        walk(root, tuple(), tuple())
        return rows

    def _count_desc(self, node: dict) -> int:
        total = 0
        for child in node.get("children") or []:
            total += 1 + self._count_desc(child)
        return total

    def _rebuild(self, keep_view: bool = False) -> None:
        selected = self._sel_key
        scroll = self.body.yview()
        self._clear_rows()
        self._rows = self._visible_rows()
        for row in self._rows:
            self._make_row(row)
        keys = [row["key"] for row in self._rows]
        while selected and selected not in keys:
            selected = selected.rsplit("/", 1)[0] if "/" in selected else ""
        if selected in keys:
            self._sel_key = selected
        elif keys:
            self._sel_key = keys[0]
        else:
            self._sel_key = None
        self._paint_selection()
        if keep_view and scroll:
            self.body.yview_moveto(scroll[0])
        else:
            self.body.yview_moveto(0)
        self.after_idle(self._layout_names)
        if self._sel_key is not None:
            self.after_idle(lambda: self._see_key(self._sel_key or ""))

    def _make_row(self, row: dict) -> None:
        bg = SURFACE
        frame = tk.Frame(self.inner, bg=bg, height=self.ROW_H)
        frame.pack(fill="x")
        frame.pack_propagate(False)
        gutter_w = 16 + row["depth"] * self.STEP
        gutter = tk.Canvas(frame, width=gutter_w, height=self.ROW_H, bg=bg, highlightthickness=0, bd=0)
        gutter.pack(side="left")
        mark = tk.Label(frame, text="", bg=bg, fg=MUTED, font=FONT_SMALL, width=2, anchor="center")
        mark.pack(side="left")
        name = tk.Label(frame, text=row["name"], bg=bg, fg=INK, font=FONT_MONO, anchor="w")
        name.pack(side="left", fill="x", expand=True)
        badge = tk.Label(frame, text="", bg=bg, fg=MUTED, font=FONT_TINY, anchor="e")
        badge.pack(side="right", padx=(8, 10))
        widgets = {"frame": frame, "gutter": gutter, "mark": mark, "name": name, "badge": badge, "row": row}
        self._row_widgets.append(widgets)
        self._paint_row(widgets, hover=False)
        for widget in (frame, gutter, mark, badge):
            widget.bind("<Enter>", lambda _e, key=row["key"]: self._hover(key))
            widget.bind("<Leave>", lambda _e: self.after_idle(self._sync_hover))
            widget.bind("<Button-1>", lambda _e, item=row: self._click(item, pick=False))
            widget.bind("<Down>", self._key_down)
            widget.bind("<Up>", self._key_up)
            self._bind_wheel(widget)
        name.bind("<Enter>", lambda _e, key=row["key"]: self._hover(key))
        name.bind("<Leave>", lambda _e: self.after_idle(self._sync_hover))
        name.bind("<Button-1>", lambda _e, item=row: self._click(item, pick=True))
        name.bind("<Down>", self._key_down)
        name.bind("<Up>", self._key_up)
        self._bind_wheel(name)
        gutter.bind("<Configure>", lambda _e, item=widgets: self._draw_gutter(item))

    def _paint_row(self, widgets: dict, hover: bool) -> None:
        row = widgets["row"]
        if row["key"] == self._sel_key:
            bg = SELECT
        elif hover:
            bg = ROW_HOVER
        else:
            bg = SURFACE
        fg = MUTED if row["repeat"] else INK
        if row["depth"] == 0:
            fg = ACCENT
        widgets["frame"].configure(bg=bg)
        widgets["gutter"].configure(bg=bg)
        widgets["mark"].configure(bg=bg, fg=ACCENT if row["children"] else MUTED)
        widgets["name"].configure(bg=bg, fg=fg)
        widgets["badge"].configure(bg=bg)
        if row["depth"] == 0:
            widgets["mark"].configure(text="")
        elif row["children"]:
            widgets["mark"].configure(text="▾" if row["expanded"] else "▸")
        else:
            widgets["mark"].configure(text="·")
        badge = ""
        if row["repeat"]:
            badge = "opakované"
        elif row["hidden"]:
            badge = sk_count(row["hidden"], "väzba", "väzby", "väzieb")
        widgets["badge"].configure(text=badge, fg=ACCENT if row["repeat"] else MUTED)
        self._draw_gutter(widgets)

    def _draw_gutter(self, widgets: dict) -> None:
        row = widgets["row"]
        canvas = widgets["gutter"]
        canvas.delete("all")
        w = max(canvas.winfo_width(), 16 + row["depth"] * self.STEP)
        h = self.ROW_H
        mid = h // 2
        if row["depth"] == 0:
            canvas.create_oval(8, mid - 4, 16, mid + 4, fill=ACCENT, outline=ACCENT)
            return
        for depth, last in enumerate(row["trail"][:-1], start=1):
            if last:
                continue
            x = 12 + (depth - 1) * self.STEP
            canvas.create_line(x, 0, x, h, fill="#6d5840", width=1)
        depth = row["depth"]
        x = 12 + (depth - 1) * self.STEP
        canvas.create_line(x, 0, x, mid if row["last"] else h, fill="#6d5840", width=1)
        canvas.create_line(x, mid, w - 2, mid, fill="#6d5840", width=1)
        if row["children"]:
            canvas.create_oval(w - 7, mid - 3, w - 1, mid + 3, outline=ACCENT, fill=canvas.cget("bg"))

    def _layout_names(self) -> None:
        width = max(self.body.winfo_width(), 80)
        for widgets in self._row_widgets:
            row = widgets["row"]
            badge_w = font_obj(FONT_TINY).measure(widgets["badge"].cget("text") or "") + 16
            used = 16 + row["depth"] * self.STEP + 28 + badge_w + 18
            widgets["name"].configure(text=ellipsize(FONT_MONO, row["name"], max(40, width - used)))

    def _paint_selection(self) -> None:
        for widgets in self._row_widgets:
            self._paint_row(widgets, hover=widgets["row"]["key"] == self._hover_key)

    def _hover(self, key: str | None) -> None:
        if key == self._hover_key:
            return
        self._hover_key = key
        self._paint_selection()

    def _sync_hover(self) -> None:
        try:
            widget = self.winfo_containing(self.winfo_pointerx(), self.winfo_pointery())
        except (KeyError, tk.TclError, TypeError):
            widget = None
        key = None
        while widget is not None:
            for widgets in self._row_widgets:
                if widget in {
                    widgets["frame"],
                    widgets["gutter"],
                    widgets["mark"],
                    widgets["name"],
                    widgets["badge"],
                }:
                    key = widgets["row"]["key"]
                    break
            if key is not None:
                break
            widget = getattr(widget, "master", None)
        self._hover(key)

    def _click(self, row: dict, pick: bool = False) -> None:
        self._sel_key = row["key"]
        self._paint_selection()
        self.body.focus_set()
        if row["depth"] == 0:
            return
        if pick and self.on_pick and row["name"] != self._current:
            self.on_pick(row["name"])
            return
        if row["children"]:
            if row["key"] in self._collapsed:
                self._collapsed.discard(row["key"])
            else:
                self._collapsed.add(row["key"])
            self._rebuild(keep_view=True)
            return
        if self.on_pick and row["name"] != self._current:
            self.on_pick(row["name"])

    def focus_set(self) -> None:  # type: ignore[override]
        self.body.focus_set()

    def move_selection(self, delta: int) -> None:
        if self._mode != "tree" or not self._rows:
            return
        keys = [row["key"] for row in self._rows]
        if self._sel_key in keys:
            index = keys.index(self._sel_key)
            index = max(0, min(len(keys) - 1, index + delta))
        else:
            index = 0 if delta > 0 else len(keys) - 1
        self._sel_key = keys[index]
        self._paint_selection()
        self._see_key(self._sel_key)

    def _see_key(self, key: str) -> None:
        index = next((i for i, row in enumerate(self._rows) if row["key"] == key), None)
        if index is None:
            return
        self.update_idletasks()
        row_y = index * self.ROW_H
        total = max(self.inner.winfo_height(), 1)
        view_top = self.body.canvasy(0)
        view_h = max(self.body.winfo_height(), 1)
        if row_y < view_top:
            self.body.yview_moveto(row_y / total)
        elif row_y + self.ROW_H > view_top + view_h:
            self.body.yview_moveto(max(0.0, (row_y + self.ROW_H - view_h) / total))

    def _key_down(self, _event=None):
        self.move_selection(1)
        return "break"

    def _key_up(self, _event=None):
        self.move_selection(-1)
        return "break"

    def current_name(self) -> str:
        return self._current

