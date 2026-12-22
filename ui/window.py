from __future__ import annotations

import queue
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from tkinter import BOTH, LEFT, RIGHT, X, Y, ttk
import tkinter as tk

from scan.advice import advice_summary, brew_cleanup_estimate, old_xcode_archives
from scan.classify import is_safe_path, nested_pairs, reclaim_size, scan_deletable, scan_protected
from scan.control import CancelToken, ScanCancelled
from scan.deps import brew_deps, scan_dependencies
from scan.files import scan_large_files
from scan.history import compare_snapshots, history_text, load_snapshot, save_snapshot, snapshot_from_scan
from scan.trash import send_to_trash
from scan.storage import (
    HOME,
    LIBRARY_FOCUS,
    format_bytes,
    list_children,
    size_rows,
    volume_stats,
)
from ui.theme import (
    ACCENT,
    BG,
    CLAY,
    FONT_BRAND,
    FONT_HERO,
    FONT_MONO,
    FONT_NUM,
    FONT_SMALL,
    FONT_TINY,
    FONT_TITLE,
    FONT_UI,
    FONT_UI_B,
    INK,
    LINE,
    MUTED,
    SAFE,
    SIDE,
    SIDE_INK,
    SIDE_MUTED,
    SURFACE,
    resolve_fonts,
)
from ui.errors import explain_os_error, explain_scan_error, explain_trash_errors
from ui.widgets import (
    Banner,
    Chip,
    DataTable,
    DepTree,
    DiskRing,
    NavItem,
    PillButton,
    ScanBar,
    ScanHUD,
    SearchField,
    StatusPill,
    confirm_action,
)

TRASH = Path.home() / ".Trash"
NAV = (
    ("guide", "Sprievodca", "00"),
    ("storage", "Úložisko", "01"),
    ("delete", "Môžeš zmazať", "02"),
    ("protect", "Nesmieš zmazať", "03"),
    ("deps", "Závislosti", "04"),
)
PAGE_COPY = {
    "guide": ("Sprievodca", "Krátka prehliadka, ako sa v aplikácii pohybovať."),
        "storage": ("Úložisko", "Kde mizne miesto, vrátane veľkých súborov a zmeny od minula."),
        "delete": ("Môžeš zmazať", "Cache a logy podľa aplikácie. Do Koša až po potvrdení."),
    "protect": ("Nesmieš zmazať", "Systém, heslá, pošta a knižnice."),
    "deps": ("Závislosti", "Homebrew, pip, npm a nainštalované aplikácie."),
}
GUIDE_STEPS = (
    (
        "01",
        "Úložisko",
        "Tu vidíš voľné miesto, Home, Library a veľké súbory v Stiahnutých, na Plochu a v Dokumentoch. Po ďalšom skene je vidieť, čo narástlo. Dvojklik otvorí položku vo Finderi.",
        "storage",
    ),
    (
        "02",
        "Môžeš zmazať",
        "Cache a logy sú rozpísané podľa aplikácie. Nič sa nemaže samo. Návrh brew cleanup a starých archívov je len odhad. Vyberieš položky, potvrdíš a súbory idú do Koša.",
        "delete",
    ),
    (
        "03",
        "Nesmieš zmazať",
        "Systém, kľúčenky, pošta, fotky a predvoľby. Táto stránka je len na kontrolu — mazanie tu nie je, lebo by rozbilo Mac.",
        "protect",
    ),
    (
        "04",
        "Závislosti",
        "Homebrew, pip, npm a nainštalované aplikácie. Pri Homebrew balíku sa vpravo ukáže strom, od čoho závisí.",
        "deps",
    ),
)


class MacSettingsApp:
    def __init__(self) -> None:
        self.root = tk.Tk()
        resolve_fonts(self.root)
        self.root.title("mac-settings")
        self.root.geometry("1280x820+48+36")
        self.root.minsize(1080, 700)
        self.root.configure(bg=BG)
        self.root.lift()
        try:
            self.root.attributes("-alpha", 0.0)
        except tk.TclError:
            pass

        self.q: queue.Queue = queue.Queue()
        self.nav_btns: dict[str, NavItem] = {}
        self.pages: dict[str, tk.Frame] = {}
        self.status = tk.StringVar(value="Pripravené")
        self._delete_rows: list[dict] = []
        self._trashing = False
        self._scanning = False
        self._pending_refresh = False
        self._keep_notice = False
        self._notice_after: str | None = None
        self._scan_done = 0
        self._scan_phase = 0.0
        self._scan_t0 = 0.0
        self._scan_tick_on = False
        self._scan_id = 0
        self._cancel: CancelToken | None = None
        self._active_table: DataTable | None = None
        self._history_groups: dict[str, list[dict]] = {}
        self._home_rows: list[dict] = []
        self._lib_rows: list[dict] = []
        self._file_rows: list[dict] = []
        self._prot_rows: list[dict] = []
        self._file_place = "all"
        self.page_key = "storage"
        self._dep_data = {"brew": [], "casks": [], "pip": [], "npm": [], "apps": []}
        self._dep_token = 0
        self._vol: dict | None = None

        self._style()
        self._build()
        self._bind_keys()
        self.root.after(120, self._pump)
        self.show("guide")
        self.refresh_all()
        self._fade_in(0.0)

    def _fade_in(self, alpha: float) -> None:
        alpha = min(1.0, alpha + 0.08)
        try:
            self.root.attributes("-alpha", alpha)
        except tk.TclError:
            return
        if alpha < 1.0:
            self.root.after(16, lambda: self._fade_in(alpha))

    def _style(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(
            "Vertical.TScrollbar",
            background=LINE,
            troughcolor=SURFACE,
            bordercolor=SURFACE,
            arrowcolor=MUTED,
        )
        self.root.option_add("*Font", FONT_UI)

    def _build(self) -> None:
        shell = tk.Frame(self.root, bg=BG)
        shell.pack(fill=BOTH, expand=True)

        side = tk.Frame(shell, bg=SIDE, width=248)
        side.pack(side=LEFT, fill=Y)
        side.pack_propagate(False)

        brand = tk.Frame(side, bg=SIDE)
        brand.pack(fill=X, padx=22, pady=(26, 8))
        mark = tk.Canvas(brand, width=52, height=52, bg=SIDE, highlightthickness=0)
        mark.pack(anchor="w")
        mark.create_oval(2, 2, 50, 50, outline=ACCENT, width=1)
        mark.create_text(26, 27, text="ms", fill=ACCENT, font=FONT_BRAND)

        tk.Label(side, text="mac-settings", bg=SIDE, fg=SIDE_INK, font=FONT_BRAND, anchor="w").pack(
            fill=X, padx=22, pady=(10, 0)
        )
        tk.Label(
            side,
            text="nočná meracia stanica disku",
            bg=SIDE,
            fg=SIDE_MUTED,
            font=FONT_TINY,
            anchor="w",
        ).pack(fill=X, padx=22, pady=(2, 22))

        for key, label, num in NAV:
            item = NavItem(side, num, label, lambda k=key: self.show(k))
            item.pack(fill=X, pady=1)
            self.nav_btns[key] = item

        foot = tk.Frame(side, bg=SIDE)
        foot.pack(side="bottom", fill=X, padx=18, pady=18)
        tk.Label(foot, text="VOĽNÉ MIESTO", bg=SIDE, fg=SIDE_MUTED, font=FONT_TINY, anchor="w").pack(fill=X)
        self.side_free = tk.Label(foot, text="—", bg=SIDE, fg=SIDE_INK, font=FONT_HERO, anchor="w")
        self.side_free.pack(fill=X, pady=(0, 12))
        self.refresh_btn = PillButton(foot, "Obnoviť sken   ⌘R", self.refresh_all, kind="solid", height=40)
        self.refresh_btn.pack(fill=X)
        self.cancel_btn = PillButton(foot, "Zrušiť sken", self.cancel_scan, kind="ghost", height=36)
        self.cancel_btn.pack(fill=X, pady=(8, 0))
        self.cancel_btn.pack_forget()

        main = tk.Frame(shell, bg=BG)
        main.pack(side=RIGHT, fill=BOTH, expand=True)

        self.scanbar = ScanBar(main)
        self.scanbar.pack(fill=X)

        head = tk.Frame(main, bg=BG)
        head.pack(fill=X, padx=32, pady=(22, 6))
        titles = tk.Frame(head, bg=BG)
        titles.pack(side=LEFT, fill=X, expand=True)
        self.title_lbl = tk.Label(titles, text="", bg=BG, fg=INK, font=FONT_TITLE, anchor="w")
        self.title_lbl.pack(fill=X)
        self.sub_lbl = tk.Label(titles, text="", bg=BG, fg=MUTED, font=FONT_SMALL, anchor="w")
        self.sub_lbl.pack(fill=X, pady=(2, 0))
        self.status_chip = StatusPill(head, self.status)
        self.status_chip.pack(side=RIGHT, pady=(10, 0))

        self.scan_hud = ScanHUD(main, on_cancel=self.cancel_scan)
        self.notice = Banner(main, "", tone="danger", on_close=self._clear_notice)

        body = tk.Frame(main, bg=BG)
        body.pack(fill=BOTH, expand=True, padx=32, pady=(10, 22))
        self.body = body

        self.pages["guide"] = self._page_guide()
        self.pages["storage"] = self._page_storage()
        self.pages["delete"] = self._page_delete()
        self.pages["protect"] = self._page_protect()
        self.pages["deps"] = self._page_deps()

    def _bind_keys(self) -> None:
        self.root.bind("<Command-r>", lambda _e: self.refresh_all())
        self.root.bind("<Command-R>", lambda _e: self.refresh_all())
        self.root.bind("<Command-Key-0>", lambda _e: self.show("guide"))
        self.root.bind("<Command-Key-5>", lambda _e: self.show("guide"))
        for i, key in enumerate(("storage", "delete", "protect", "deps"), start=1):
            self.root.bind(f"<Command-Key-{i}>", lambda _e, k=key: self.show(k))
        self.root.bind("<Command-f>", self._focus_filter)
        self.root.bind("<Down>", self._on_arrow)
        self.root.bind("<Up>", self._on_arrow)
        self.root.bind("<space>", self._on_space)
        self.root.bind("<Return>", self._on_return)

    def _card(self, parent: tk.Misc) -> tk.Frame:
        card = tk.Frame(parent, bg=SURFACE, highlightbackground=LINE, highlightthickness=1)
        return card

    def _page_guide(self) -> tk.Frame:
        f = tk.Frame(self.body, bg=BG)

        intro = self._card(f)
        intro.pack(fill=X, pady=(0, 12))
        tk.Label(
            intro,
            text="Čo táto aplikácia robí",
            bg=SURFACE,
            fg=INK,
            font=FONT_UI_B,
            anchor="w",
        ).pack(fill=X, padx=18, pady=(16, 4))
        tk.Label(
            intro,
            text="mac-settings zmeria disk, ukáže kde mizne miesto a oddelí bezpečné čistenie od vecí, na ktoré sa nesmie siahať. Nižšie je cesta štyrmi sekciami. Sken beží medzitým na pozadí.",
            bg=SURFACE,
            fg=MUTED,
            font=FONT_SMALL,
            anchor="w",
            justify="left",
            wraplength=860,
        ).pack(fill=X, padx=18, pady=(0, 16))

        steps = tk.Frame(f, bg=BG)
        steps.pack(fill=BOTH, expand=True)
        for num, title, text, target in GUIDE_STEPS:
            card = self._card(steps)
            card.pack(fill=X, pady=(0, 8))
            row = tk.Frame(card, bg=SURFACE)
            row.pack(fill=X, padx=16, pady=12)
            tk.Label(row, text=num, bg=SURFACE, fg=ACCENT, font=FONT_NUM, width=3, anchor="w").pack(side=LEFT, padx=(0, 10))
            copy = tk.Frame(row, bg=SURFACE)
            copy.pack(side=LEFT, fill=X, expand=True)
            tk.Label(copy, text=title, bg=SURFACE, fg=INK, font=FONT_UI_B, anchor="w").pack(fill=X)
            tk.Label(
                copy,
                text=text,
                bg=SURFACE,
                fg=MUTED,
                font=FONT_SMALL,
                anchor="w",
                justify="left",
                wraplength=680,
            ).pack(fill=X, pady=(2, 0))
            PillButton(row, "Otvoriť", lambda k=target: self.show(k), kind="ghost", height=34, width=96).pack(
                side=RIGHT, padx=(12, 0)
            )

        foot = tk.Frame(f, bg=BG)
        foot.pack(fill=X, pady=(8, 0))
        tk.Label(
            foot,
            text="⌘0 sprievodca    ⌘1–4 sekcie    ⌘R nový sken    ⌘F filter    medzerník označí    Enter = Finder",
            bg=BG,
            fg=MUTED,
            font=FONT_TINY,
            anchor="w",
        ).pack(side=LEFT)
        PillButton(foot, "Začať úložiskom", lambda: self.show("storage"), kind="solid", height=36, width=160).pack(
            side=RIGHT
        )
        return f

    def _page_storage(self) -> tk.Frame:
        f = tk.Frame(self.body, bg=BG)

        hero = tk.Frame(f, bg=BG)
        hero.pack(fill=X, pady=(0, 8))
        ring_card = self._card(hero)
        ring_card.pack(side=LEFT, padx=(0, 14))
        self.meter = DiskRing(ring_card, size=132)
        self.meter.configure(bg=SURFACE)
        self.meter.pack(padx=8, pady=8)

        stats = self._card(hero)
        stats.pack(side=LEFT, fill=BOTH, expand=True)
        grid = tk.Frame(stats, bg=SURFACE)
        grid.pack(fill=BOTH, expand=True, padx=18, pady=12)
        self.stat_free = self._stat(grid, "Voľné", "—", 0, hero=True)
        self.stat_used = self._stat(grid, "Obsadené", "—", 1)
        self.stat_total = self._stat(grid, "Kapacita", "—", 2)
        self.stat_reclaim = self._stat(grid, "Dá sa uvoľniť", "—", 3)
        self.bar_lbl = tk.Label(grid, text="", bg=SURFACE, fg=MUTED, font=FONT_SMALL, anchor="w")
        self.bar_lbl.grid(row=2, column=0, columnspan=4, sticky="w", pady=(10, 0))

        self.warn_box = Banner(f, "", tone="warn", on_close=self.warn_box_close)
        self.history_strip = Banner(f, "", tone="safe", on_close=self._hide_history)

        views = tk.Frame(f, bg=BG)
        views.pack(fill=X, pady=(12, 0))
        self.storage_views = views
        self.storage_view = "folders"
        self.storage_tabs: dict[str, Chip] = {}
        for key, label in (("folders", "Home a Library"), ("files", "Veľké súbory")):
            chip = Chip(views, label, lambda k=key: self._set_storage_view(k))
            chip.pack(side=LEFT, padx=(0, 6))
            self.storage_tabs[key] = chip
        self._paint_storage_tabs()
        self.storage_filter = SearchField(views, self._filter_storage, placeholder="Filtrovať úložisko…")
        self.storage_filter.pack(side=RIGHT, fill=X, expand=True, padx=(12, 0))

        split = tk.Frame(f, bg=BG)
        split.pack(fill=BOTH, expand=True, pady=(14, 0))
        self.storage_split = split

        left = tk.Frame(split, bg=BG)
        left.pack(side=LEFT, fill=BOTH, expand=True, padx=(0, 8))
        tk.Label(left, text="NAJVÄČŠIE V HOME", bg=BG, fg=MUTED, font=FONT_TINY, anchor="w").pack(fill=X, pady=(0, 6))
        self.home_tree = DataTable(
            left,
            ("name", "kind", "size"),
            ("Názov", "Typ", "Veľkosť"),
            (5, 2, 2),
            on_select=lambda: self._remember_table(self.home_tree),
            on_open=lambda iid: self._reveal_from(self.home_tree, iid),
        )
        self.home_tree.pack(fill=BOTH, expand=True)

        right = tk.Frame(split, bg=BG)
        right.pack(side=LEFT, fill=BOTH, expand=True, padx=(8, 0))
        tk.Label(right, text="LIBRARY — DÔLEŽITÉ PRIEČINKY", bg=BG, fg=MUTED, font=FONT_TINY, anchor="w").pack(
            fill=X, pady=(0, 6)
        )
        self.lib_tree = DataTable(
            right,
            ("name", "kind", "size"),
            ("Názov", "Typ", "Veľkosť"),
            (5, 2, 2),
            on_select=lambda: self._remember_table(self.lib_tree),
            on_open=lambda iid: self._reveal_from(self.lib_tree, iid),
        )
        self.lib_tree.pack(fill=BOTH, expand=True)

        self.files_panel = tk.Frame(f, bg=BG)
        file_head = tk.Frame(self.files_panel, bg=BG)
        file_head.pack(fill=X, pady=(0, 6))
        tk.Label(
            file_head,
            text="VEĽKÉ SÚBORY",
            bg=BG,
            fg=MUTED,
            font=FONT_TINY,
            anchor="w",
        ).pack(side=LEFT)
        self.file_place_tabs: dict[str, Chip] = {}
        places = tk.Frame(file_head, bg=BG)
        places.pack(side=RIGHT)
        for key, label in (("all", "Všetko"), ("Downloads", "Stiahnuté"), ("Plocha", "Plocha"), ("Dokumenty", "Dokumenty")):
            chip = Chip(places, label, lambda k=key: self._set_file_place(k))
            chip.pack(side=LEFT, padx=(6, 0))
            self.file_place_tabs[key] = chip
        self._paint_file_places()
        self.files_tree = DataTable(
            self.files_panel,
            ("name", "kind", "size"),
            ("Názov", "Kde", "Veľkosť"),
            (5, 2, 2),
            on_select=lambda: self._remember_table(self.files_tree),
            on_open=lambda iid: self._reveal_from(self.files_tree, iid),
        )
        self.files_tree.pack(fill=BOTH, expand=True)

        tk.Label(
            f,
            text="Klik na hlavičku zoradí stĺpec. Šípky chodia po riadkoch. Medzerník označí, Enter otvorí Finder.",
            bg=BG,
            fg=MUTED,
            font=FONT_TINY,
            anchor="w",
        ).pack(fill=X, pady=(10, 0))
        return f

    def _stat(self, parent: tk.Frame, caption: str, value: str, col: int, hero: bool = False) -> tk.Label:
        box = tk.Frame(parent, bg=SURFACE)
        box.grid(row=0, column=col, rowspan=2, sticky="nw", padx=(0, 28))
        tk.Label(box, text=caption.upper(), bg=SURFACE, fg=MUTED, font=FONT_TINY, anchor="w").pack(fill=X)
        lbl = tk.Label(box, text=value, bg=SURFACE, fg=INK if not hero else ACCENT, font=FONT_HERO if hero else FONT_NUM, anchor="w")
        lbl.pack(fill=X)
        parent.grid_columnconfigure(col, weight=1)
        return lbl

    def _page_delete(self) -> tk.Frame:
        f = tk.Frame(self.body, bg=BG)
        Banner(
            f,
            "Cache a logy sú podľa aplikácie. Kliknutím označíš celú položku. Nič sa nepresunie, kým to v dialógu nepotvrdíš.",
            tone="safe",
        ).pack(fill=X, pady=(0, 8))
        self.advice_strip = Banner(f, "", tone="warn", on_close=self._hide_advice)

        tools = tk.Frame(f, bg=BG)
        tools.pack(fill=X, pady=(0, 10))
        self.del_filter = SearchField(tools, self._filter_delete)
        self.del_filter.pack(side=LEFT, fill=X, expand=True)
        PillButton(tools, "Zrušiť výber", self._clear_del, kind="ghost", height=36, width=118).pack(side=RIGHT, padx=(8, 0))
        PillButton(tools, "Vybrať všetko", self._select_all_del, kind="ghost", height=36, width=128).pack(side=RIGHT, padx=(8, 0))

        self.del_tree = DataTable(
            f,
            ("label", "kind", "size"),
            ("Položka", "Typ", "Veľkosť"),
            (6, 2, 2),
            selectmode="extended",
            on_select=self._on_del_select,
            on_open=lambda iid: self._reveal_from(self.del_tree, iid),
        )
        self.del_tree.pack(fill=BOTH, expand=True)
        self.del_path = tk.Label(f, text="", bg=BG, fg=MUTED, font=FONT_MONO, anchor="w")
        self.del_path.pack(fill=X, pady=(8, 0))

        row = tk.Frame(f, bg=BG)
        row.pack(fill=X, pady=(12, 0))
        self.del_total = tk.Label(row, text="", bg=BG, fg=SAFE, font=FONT_UI, anchor="w")
        self.del_total.pack(side=LEFT)
        self.trash_btn = PillButton(row, "Presunúť vybrané do Koša", self._trash_selected, kind="danger", height=40, width=230)
        self.trash_btn.pack(side=RIGHT)
        self.trash_btn.configure(state="disabled")
        return f

    def _page_protect(self) -> tk.Frame:
        f = tk.Frame(self.body, bg=BG)
        Banner(
            f,
            "Tieto cesty nesahej. Zmazanie rozbije systém, prihlásenie, poštu alebo heslá.",
            tone="danger",
        ).pack(fill=X, pady=(0, 12))
        self.prot_filter = SearchField(f, self._filter_protect, placeholder="Filtrovať ochranu…")
        self.prot_filter.pack(fill=X, pady=(0, 10))
        self.prot_tree = DataTable(
            f,
            ("label", "size", "note", "path"),
            ("Položka", "Veľkosť", "Prečo nie", "Cesta"),
            (3, 2, 4, 5),
            on_select=lambda: self._remember_table(self.prot_tree),
            on_open=lambda iid: self._reveal_from(self.prot_tree, iid),
        )
        self.prot_tree.pack(fill=BOTH, expand=True)
        tk.Label(
            f,
            text="Dvojklik ukáže umiestnenie vo Finderi. Mazanie tu nie je.",
            bg=BG,
            fg=MUTED,
            font=FONT_TINY,
            anchor="w",
        ).pack(fill=X, pady=(10, 0))
        return f

    def _page_deps(self) -> tk.Frame:
        f = tk.Frame(self.body, bg=BG)
        top = tk.Frame(f, bg=BG)
        top.pack(fill=X, pady=(0, 10))
        self.dep_summary = tk.Label(top, text="Skenujem závislosti…", bg=BG, fg=MUTED, font=FONT_SMALL)
        self.dep_summary.pack(side=LEFT)

        self.dep_kind = tk.StringVar(value="brew")
        tabs = tk.Frame(top, bg=BG)
        tabs.pack(side=RIGHT)
        self.dep_tabs: dict[str, Chip] = {}
        for val, lab in (
            ("brew", "Homebrew"),
            ("casks", "Casks"),
            ("pip", "pip"),
            ("npm", "npm"),
            ("apps", "Aplikácie"),
        ):
            chip = Chip(tabs, lab, lambda v=val: self._set_dep_kind(v))
            chip.pack(side=LEFT, padx=3)
            self.dep_tabs[val] = chip

        self.dep_filter = SearchField(f, self._fill_deps)
        self.dep_filter.pack(fill=X, pady=(0, 10))

        split = tk.Frame(f, bg=BG)
        split.pack(fill=BOTH, expand=True)
        split.grid_columnconfigure(0, weight=1, uniform="deps")
        split.grid_columnconfigure(1, weight=1, uniform="deps")
        split.grid_rowconfigure(0, weight=1)

        left = tk.Frame(split, bg=BG)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.dep_tree = DataTable(
            left,
            ("name", "version", "detail"),
            ("Názov", "Verzia", "Detail"),
            (5, 2, 3),
            on_select=self._on_dep_select,
            on_open=lambda iid: self._reveal_from(self.dep_tree, iid),
        )
        self.dep_tree.pack(fill=BOTH, expand=True)

        right = self._card(split)
        right.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        self.dep_view = DepTree(right, on_pick=self._open_dep_name)
        self.dep_view.pack(fill=BOTH, expand=True)

        self._paint_dep_tabs()
        return f

    def show(self, key: str) -> None:
        self.page_key = key
        title, sub = PAGE_COPY[key]
        self.title_lbl.configure(text=title)
        self.sub_lbl.configure(text=sub)
        for k, page in self.pages.items():
            page.pack_forget()
        self.pages[key].pack(fill=BOTH, expand=True)
        for k, item in self.nav_btns.items():
            item.set_active(k == key)
        self.root.after_idle(self._refresh_visible_tables)
        table = self._page_table()
        if table is not None:
            self._active_table = table
            self.root.after_idle(table.focus_set)

    def _paint_storage_tabs(self) -> None:
        for key, chip in self.storage_tabs.items():
            chip.set_active(key == self.storage_view)

    def _set_storage_view(self, key: str) -> None:
        self.storage_view = key
        self._paint_storage_tabs()
        if key == "files":
            self.storage_split.pack_forget()
            self.files_panel.pack(fill=BOTH, expand=True, pady=(14, 0))
            self._active_table = self.files_tree
            self._filter_storage()
        else:
            self.files_panel.pack_forget()
            self.storage_split.pack(fill=BOTH, expand=True, pady=(14, 0))
            self._active_table = self.home_tree
        self.root.after_idle(self._refresh_visible_tables)

    def _remember_table(self, table: DataTable) -> None:
        self._active_table = table

    def refresh_all(self) -> None:
        if self._scanning:
            self._pending_refresh = True
            return
        if not self._keep_notice:
            self._clear_notice()
        self._scanning = True
        self._scan_id += 1
        self._cancel = CancelToken()
        self._scan_done = 0
        self._scan_t0 = time.monotonic()
        self._history_groups = {}
        self.refresh_btn.configure(state="disabled", text="Skenujem")
        self.cancel_btn.pack(fill=X, pady=(8, 0))
        self.status.set("Skenujem")
        self.status_chip.set_tone(ACCENT)
        self.status_chip.set_live(True)
        self.scanbar.set(0.04)
        self.scanbar.set_scanning(True)
        self.meter.set_scanning(True)
        self.scan_hud.reset()
        self.scan_hud.pack(fill=X, padx=32, pady=(4, 0), before=self.body)
        for table in self._tables():
            table.set_scanning(True)
        self._start_scan_tick()
        scan_id = self._scan_id
        cancel = self._cancel
        threading.Thread(target=self._scan_worker, args=(scan_id, cancel), daemon=True).start()

    def cancel_scan(self) -> None:
        if not self._scanning or self._cancel is None:
            return
        self._cancel.cancel()
        self._scan_id += 1
        self._pending_refresh = False
        self._finish_scan_ui("Sken zrušený", ACCENT)
        self.scan_hud.finish(False)
        self.scan_hud.kicker.configure(text="SKEN ZRUŠENÝ", fg=ACCENT)
        self.scan_hud.title.configure(text="Meranie bolo zrušené")
        self.root.after(900, self._hide_scan_hud)

    def _tables(self) -> tuple[DataTable, ...]:
        return (self.home_tree, self.lib_tree, self.files_tree, self.del_tree, self.prot_tree, self.dep_tree)

    def _refresh_visible_tables(self) -> None:
        mapping = {
            "storage": (self.home_tree, self.lib_tree, self.files_tree),
            "delete": (self.del_tree,),
            "protect": (self.prot_tree,),
            "deps": (self.dep_tree,),
        }
        for table in mapping.get(self.page_key, ()):
            table.refresh_view()

    def _start_scan_tick(self) -> None:
        if self._scan_tick_on:
            return
        self._scan_tick_on = True
        self._scan_tick()

    def _scan_tick(self) -> None:
        if not self._scan_tick_on:
            return
        elapsed = time.monotonic() - self._scan_t0 if self._scan_t0 else 0.0
        self.scan_hud.tick(0, elapsed)
        if self._scanning:
            self.root.after(250, self._scan_tick)
        else:
            self._scan_tick_on = False

    def _emit(self, scan_id: int, kind: str, payload) -> None:
        self.q.put(("scan", (scan_id, kind, payload)))

    def _scan_worker(self, scan_id: int, cancel: CancelToken) -> None:
        try:
            self._emit(scan_id, "stage", ("disk", "run", "Čítam kapacitu disku"))
            cancel.check()
            self._emit(scan_id, "vol", volume_stats("/"))
            self._emit(scan_id, "stage", ("disk", "done", "Čítam priečinky"))
            self._emit(scan_id, "stage", ("list", "run", "Čítam priečinky"))
            home = list_children(HOME)
            lib = list_children(HOME / "Library", names=LIBRARY_FOCUS)
            self._emit(scan_id, "home", home)
            self._emit(scan_id, "lib", lib)
            self._emit(scan_id, "stage", ("list", "done", "Počítam veľkosti a väzby"))
            for key in ("home", "lib", "del", "files", "tips", "prot", "deps"):
                self._emit(scan_id, "stage", (key, "run", "Počítam veľkosti a väzby"))

            def sized_home():
                return size_rows(home, timeout=24, workers=4, cancel=cancel)[:18]

            def sized_lib():
                return size_rows(lib, timeout=24, workers=4, cancel=cancel)

            def tips():
                brew = brew_cleanup_estimate(cancel=cancel)
                archives = old_xcode_archives(cancel=cancel)
                return {"brew": brew, "archives": archives, "text": advice_summary(brew, archives)}

            jobs = {
                "home": sized_home,
                "lib": sized_lib,
                "del": lambda: scan_deletable(cancel),
                "files": lambda: scan_large_files(cancel=cancel),
                "tips": tips,
                "prot": lambda: scan_protected(cancel),
                "deps": scan_dependencies,
            }
            labels = {
                "home": "Home je zmeraný",
                "lib": "Library je zmeraná",
                "del": "Čistenie je zmapované",
                "files": "Veľké súbory sú nájdené",
                "tips": "Návrhy sú pripravené",
                "prot": "Ochrana je skontrolovaná",
                "deps": "Závislosti sú načítané",
            }
            with ThreadPoolExecutor(max_workers=6) as pool:
                futs = {pool.submit(fn): key for key, fn in jobs.items()}
                for fut in as_completed(futs):
                    cancel.check()
                    key = futs[fut]
                    self._emit(scan_id, key, fut.result())
                    self._emit(scan_id, "stage", (key, "done", labels[key]))
            cancel.check()
            self._emit(scan_id, "done", None)
        except ScanCancelled:
            self._emit(scan_id, "cancelled", None)
        except Exception as exc:  # noqa: BLE001
            if cancel.cancelled():
                self._emit(scan_id, "cancelled", None)
            else:
                self._emit(scan_id, "err", explain_scan_error(exc))

    def _pump(self) -> None:
        try:
            while True:
                kind, payload = self.q.get_nowait()
                if kind == "scan":
                    scan_id, kind, payload = payload
                    if scan_id != self._scan_id:
                        continue
                if kind == "vol":
                    self._apply_vol(payload)
                elif kind == "home":
                    self._history_groups["home"] = payload
                    self._home_rows = payload
                    self._filter_storage()
                elif kind == "lib":
                    self._history_groups["lib"] = payload
                    self._lib_rows = payload
                    self._filter_storage()
                elif kind == "files":
                    self._history_groups["files"] = payload
                    self._file_rows = payload
                    self._filter_storage()
                elif kind == "tips":
                    self._show_advice(payload.get("text") or "")
                elif kind == "del":
                    self._history_groups["del"] = payload
                    self._apply_del(payload)
                elif kind == "prot":
                    self._prot_rows = payload
                    self._filter_protect()
                elif kind == "deps":
                    self._dep_data = payload
                    c = payload["counts"]
                    self.dep_summary.configure(
                        text=f"{c['brew']} brew    {c['casks']} casks    {c['pip']} pip    {c['npm']} npm    {c['apps']} apps"
                    )
                    self._fill_deps()
                elif kind == "stage":
                    key, state, label = payload
                    self.scan_hud.mark(key, state, label)
                    if state == "done":
                        self._scan_done = sum(1 for value in self.scan_hud.states.values() if value == "done")
                    total_stages = len(self.scan_hud.states)
                    self.status.set(f"Skenujem {self._scan_done}/{total_stages}")
                    self.scanbar.set(max(0.04, self._scan_done / total_stages))
                elif kind == "done":
                    self._save_history()
                    if self._keep_notice and self.notice._tone == "danger":
                        self._finish_scan_ui("Pozri hlášku hore", CLAY)
                    else:
                        self._finish_scan_ui("Sken hotový", SAFE)
                    self.scanbar.set(1)
                    self.scan_hud.finish(True)
                    self.root.after(1100, self._hide_scan_hud)
                    if self._pending_refresh:
                        self._pending_refresh = False
                        self.root.after(200, self.refresh_all)
                elif kind == "cancelled":
                    if self._scanning:
                        self._finish_scan_ui("Sken zrušený", ACCENT)
                        self.scan_hud.finish(False)
                        self.root.after(900, self._hide_scan_hud)
                elif kind == "err":
                    self._finish_scan_ui("Sken zlyhal", CLAY)
                    self.scan_hud.finish(False)
                    self.root.after(1400, self._hide_scan_hud)
                    self._show_notice(str(payload), tone="danger")
                    self._keep_notice = True
                elif kind == "depdetail":
                    if payload.get("token") == self._dep_token:
                        self._set_detail(payload)
                elif kind == "trashed":
                    self._finish_trash(payload)
                elif kind == "trashprog":
                    done, total, name = payload
                    self.status.set(f"Presúvam {done}/{total}")
                    self.del_total.configure(text=f"Presúvam do Koša  ·  {name}")
        except queue.Empty:
            pass
        self.root.after(120, self._pump)

    def _finish_scan_ui(self, status: str, tone: str) -> None:
        self._scanning = False
        self.refresh_btn.configure(state="normal", text="Obnoviť sken   ⌘R")
        self.cancel_btn.pack_forget()
        self.status.set(status)
        self.status_chip.set_tone(tone)
        self.status_chip.set_live(False)
        self.scanbar.set_scanning(False)
        self.meter.set_scanning(False)
        if self._vol:
            self.meter.set(self._vol["pct"])
        if status != "Sken hotový":
            self.scanbar.set(0)
        for table in self._tables():
            table.set_scanning(False)

    def _save_history(self) -> None:
        if not self._vol:
            return
        current = snapshot_from_scan(self._vol.get("free") or 0, self._history_groups)
        previous = load_snapshot()
        diff = compare_snapshots(previous, current)
        text = history_text(diff)
        try:
            save_snapshot(current)
        except OSError:
            text += " Históriu sa nepodarilo uložiť."
        self._show_history(text)

    def _hide_scan_hud(self) -> None:
        if not self._scanning:
            self.scan_hud.pack_forget()
            self.scanbar.set(0)
            self._refresh_visible_tables()

    def _show_notice(self, text: str, tone: str = "danger") -> None:
        self._cancel_notice_timer()
        self.notice.set_tone(tone)
        self.notice.set(text)
        self.notice.pack(fill=X, padx=32, pady=(8, 0), before=self.body)
        if tone == "safe":
            self._notice_after = self.root.after(4000, self._clear_notice)

    def _cancel_notice_timer(self) -> None:
        if self._notice_after is not None:
            try:
                self.root.after_cancel(self._notice_after)
            except tk.TclError:
                pass
            self._notice_after = None

    def _clear_notice(self) -> None:
        self._cancel_notice_timer()
        self._keep_notice = False
        self.notice.pack_forget()

    def warn_box_close(self) -> None:
        self.warn_box.pack_forget()

    def _show_history(self, text: str) -> None:
        self.history_strip.set(text)
        self.history_strip.pack(fill=X, pady=(8, 0), before=self.storage_views)

    def _hide_history(self) -> None:
        self.history_strip.pack_forget()

    def _show_advice(self, text: str) -> None:
        if not text:
            self.advice_strip.pack_forget()
            return
        self.advice_strip.set(text)
        self.advice_strip.pack(fill=X, pady=(0, 8), before=self.del_filter.master)

    def _hide_advice(self) -> None:
        self.advice_strip.pack_forget()

    def _paint_file_places(self) -> None:
        for key, chip in self.file_place_tabs.items():
            chip.set_active(key == self._file_place)

    def _set_file_place(self, key: str) -> None:
        self._file_place = key
        self._paint_file_places()
        self._filter_storage()

    def _matches(self, query: str, *parts: object) -> bool:
        if not query:
            return True
        blob = " ".join(str(part) for part in parts).lower()
        return query in blob

    def _filter_storage(self) -> None:
        query = (self.storage_filter.get() or "").strip().lower()
        home = [row for row in self._home_rows if self._matches(query, row.get("name"), row.get("kind"), row.get("path"))]
        lib = [row for row in self._lib_rows if self._matches(query, row.get("name"), row.get("kind"), row.get("path"))]
        files = []
        for row in self._file_rows:
            if self._file_place != "all" and row.get("kind") != self._file_place:
                continue
            if self._matches(query, row.get("name"), row.get("kind"), row.get("path")):
                files.append(row)
        self._fill_size_tree(self.home_tree, home)
        self._fill_size_tree(self.lib_tree, lib)
        self._fill_file_tree(files)

    def _filter_protect(self) -> None:
        query = (self.prot_filter.get() or "").strip().lower()
        rows = [
            row
            for row in self._prot_rows
            if self._matches(query, row.get("label"), row.get("note"), row.get("path"))
        ]
        self._apply_prot(rows)

    def _apply_vol(self, v: dict) -> None:
        self._vol = v
        self.stat_used.configure(text=format_bytes(v["used"]))
        self.stat_free.configure(text=format_bytes(v["free"]))
        self.stat_total.configure(text=format_bytes(v["total"]))
        self.meter.set(v["pct"])
        self.bar_lbl.configure(text=f"{v['pct']:.1f} % disku   ·   {v['path']}")
        self.side_free.configure(text=format_bytes(v["free"]))
        if v["pct"] >= 90:
            self.warn_box.set(f"Disk je takmer plný — voľné ostáva {format_bytes(v['free'])}.")
            self.warn_box.pack(fill=X, pady=(10, 0), before=self.storage_views)
        else:
            self.warn_box.pack_forget()

    def _fill_file_tree(self, rows: list[dict]) -> None:
        data = []
        for i, row in enumerate(rows):
            data.append(
                {
                    "iid": row.get("path") or f"file-{i}",
                    "values": (row.get("name"), row.get("kind"), format_bytes(row.get("size", 0))),
                    "path": row.get("path", ""),
                    "size": row.get("size", 0),
                    "selectable": True,
                }
            )
        empty = "Nenašiel som súbory nad 20 MB"
        if self._file_place != "all":
            empty = f"V tejto časti nie je súbor nad 20 MB"
        self.files_tree.set_rows(data, empty_text=empty)

    def _fill_size_tree(self, table: DataTable, rows: list[dict]) -> None:
        data = []
        for i, r in enumerate(rows):
            size = "…" if r.get("pending") else format_bytes(r.get("size", 0))
            data.append(
                {
                    "iid": f"{id(table)}-{i}",
                    "values": (r.get("name"), r.get("kind"), size),
                    "path": r.get("path", ""),
                    "size": 0 if r.get("pending") else r.get("size", 0),
                    "pending": bool(r.get("pending")),
                    "selectable": True,
                }
            )
        table.set_rows(data, empty_text="Zatiaľ nič")

    def _apply_del(self, rows: list[dict]) -> None:
        self._delete_rows = rows
        self._filter_delete()
        total = reclaim_size(rows)
        self.stat_reclaim.configure(text=format_bytes(total) if rows else "—")
        if not self._keep_notice:
            self.del_total.configure(text=f"Spolu sa dá uvoľniť  {format_bytes(total)}")
        self._sync_del_actions()

    def _filter_delete(self) -> None:
        q = (self.del_filter.get() or "").strip().lower()
        data = []
        for i, r in enumerate(self._delete_rows):
            blob = f"{r['label']} {r['note']} {r['path']}".lower()
            if q and q not in blob:
                continue
            trash = Path(r["path"]).resolve() == TRASH.resolve()
            summary = bool(r.get("summary"))
            if summary:
                kind = "súčet"
                tone = "summary"
            elif trash:
                kind = "kôš"
                tone = "locked"
            elif r.get("group") == "log" or "/Library/Logs/" in r["path"]:
                kind = "log"
                tone = ""
            else:
                kind = "cache"
                tone = ""
            data.append(
                {
                    "iid": r["path"],
                    "values": (
                        r["label"],
                        kind,
                        format_bytes(r["size"]) if r.get("pending") is not True else "…",
                    ),
                    "path": r["path"],
                    "size": r["size"],
                    "selectable": (not summary) and not trash,
                    "tone": tone,
                    "iid_key": r["path"] if not summary else f"summary:{r['group']}",
                }
            )
        for item in data:
            item["iid"] = item.pop("iid_key")
        self.del_tree.set_rows(data, empty_text="Nič na čistenie sa nenašlo")
        self._sync_del_actions()

    def _apply_prot(self, rows: list[dict]) -> None:
        data = []
        for i, r in enumerate(rows):
            if not r["exists"]:
                size = "—"
            elif r.get("skip_size"):
                size = "systém"
            else:
                size = format_bytes(r["size"]) if r["size"] else "…"
            data.append(
                {
                    "iid": f"p{i}",
                    "values": (r["label"], size, r["note"], r["path"]),
                    "path": r["path"],
                    "size": 0 if r.get("skip_size") or not r["exists"] else r.get("size", 0),
                    "selectable": True,
                    "tone": "system" if r.get("skip_size") else "",
                }
            )
        self.prot_tree.set_rows(data, empty_text="Žiadne chránené cesty")

    def _set_dep_kind(self, kind: str) -> None:
        self.dep_kind.set(kind)
        self._paint_dep_tabs()
        self._dep_token += 1
        self._reset_dep_detail()
        self._fill_deps()

    def _paint_dep_tabs(self) -> None:
        current = self.dep_kind.get()
        for key, chip in self.dep_tabs.items():
            chip.set_active(key == current)

    def _fill_deps(self) -> None:
        kind = self.dep_kind.get()
        q = (self.dep_filter.get() or "").strip().lower()
        rows = self._dep_data.get(kind) or []
        data = []
        for i, r in enumerate(rows):
            blob = f"{r.get('name', '')} {r.get('detail', '')}".lower()
            if q and q not in blob:
                continue
            data.append(
                {
                    "iid": f"{kind}-{i}",
                    "values": (r.get("name"), r.get("version"), r.get("detail")),
                    "path": r.get("path", ""),
                    "size": r.get("size", 0),
                    "name": r.get("name"),
                    "selectable": True,
                }
            )
        self.dep_tree.set_rows(data)
        if not self.dep_tree.selection():
            self._reset_dep_detail()

    def _reset_dep_detail(self) -> None:
        if self.dep_kind.get() == "brew":
            self.dep_view.set_empty()
        else:
            self.dep_view.set_empty("Vyber položku vľavo.\nDetail sa ukáže tu.")

    def _on_dep_select(self, _evt=None) -> None:
        sel = self.dep_tree.selection()
        if not sel:
            self._reset_dep_detail()
            return
        row = self.dep_tree.row(sel[0])
        if not row:
            return
        name = row.get("name") or (row.get("values") or ("",))[0]
        kind = self.dep_kind.get()
        if kind == "brew":
            self._dep_token += 1
            token = self._dep_token
            self.dep_view.set_loading(name)
            threading.Thread(target=self._dep_worker, args=(name, token), daemon=True).start()
        else:
            source = next((r for r in self._dep_data.get(kind, []) if r.get("name") == name), {})
            self.dep_view.set_plain(
                name,
                str(source.get("version") or "—"),
                str(source.get("detail") or ""),
                str(source.get("path") or ""),
            )

    def _dep_worker(self, name: str, token: int) -> None:
        payload = brew_deps(name)
        payload["token"] = token
        self.q.put(("depdetail", payload))

    def _set_detail(self, payload: dict) -> None:
        self.dep_view.set_tree(payload)

    def _open_dep_name(self, name: str) -> None:
        if self.dep_kind.get() != "brew":
            return
        for row in self.dep_tree.rows:
            if row.get("name") == name:
                self.dep_tree.selection_set([row["iid"]])
                return
        self.status.set(f"{name} nie je v zozname")

    def _select_all_del(self) -> None:
        kids = [r["iid"] for r in self.del_tree.rows if r.get("selectable", True)]
        self.del_tree.selection_set(kids)
        self._sync_del_actions()

    def _clear_del(self) -> None:
        self.del_tree.selection_remove()
        self._sync_del_actions()

    def _on_del_select(self) -> None:
        self._remember_table(self.del_tree)
        self._sync_del_actions()

    def _sync_del_actions(self) -> None:
        sel = self._selected_delete_rows()
        if not sel:
            self.trash_btn.configure(state="disabled")
            self.del_path.configure(text="Cesta sa ukáže po výbere. Pri prejdení myšou ju ukáže aj tooltip.")
            if not self._keep_notice:
                total = reclaim_size(self._delete_rows)
                self.del_total.configure(text=f"Spolu sa dá uvoľniť  {format_bytes(total)}" if self._delete_rows else "")
            return
        total = reclaim_size(sel)
        nested = nested_pairs([row["path"] for row in sel])
        extra = "   ·   vnorené cesty som započítal raz" if nested else ""
        self.trash_btn.configure(state="normal")
        self.del_total.configure(text=f"Vybrané  {len(sel)}   ·   {format_bytes(total)}{extra}")
        if len(sel) == 1:
            self.del_path.configure(text=sel[0]["path"])
        else:
            self.del_path.configure(text=f"{len(sel)} ciest. Posledná: {sel[-1]['path']}")

    def _focus_filter(self, _evt=None):
        if self.page_key == "storage":
            self.storage_filter.focus_set()
        elif self.page_key == "delete":
            self.del_filter.focus_set()
        elif self.page_key == "protect":
            self.prot_filter.focus_set()
        elif self.page_key == "deps":
            self.dep_filter.focus_set()
        return "break"

    def _focus_inside(self, widget: tk.Misc | None, ancestor: tk.Misc) -> bool:
        while widget is not None:
            if widget == ancestor:
                return True
            widget = getattr(widget, "master", None)
        return False

    def _filter_focused(self, focused: tk.Misc | None) -> bool:
        fields = []
        for name in ("storage_filter", "del_filter", "prot_filter", "dep_filter"):
            field = getattr(self, name, None)
            if field is not None:
                fields.append(field.entry)
        return focused in fields

    def _page_table(self) -> DataTable | None:
        if self.page_key == "storage":
            if self.storage_view == "files":
                return self.files_tree
            if self._active_table in {self.home_tree, self.lib_tree}:
                return self._active_table
            return self.home_tree
        if self.page_key == "delete":
            return self.del_tree
        if self.page_key == "protect":
            return self.prot_tree
        if self.page_key == "deps":
            return self.dep_tree
        return None

    def _on_arrow(self, event):
        focused = self.root.focus_get()
        if self._filter_focused(focused):
            return
        delta = 1 if event.keysym == "Down" else -1
        if self.page_key == "deps" and self._focus_inside(focused, self.dep_view):
            self.dep_view.move_selection(delta)
            return "break"
        table = self._page_table()
        if table is None:
            return
        table.move_selection(delta)
        table.focus_set()
        self._active_table = table
        return "break"

    def _on_space(self, _event=None):
        if self._filter_focused(self.root.focus_get()):
            return
        table = self._page_table()
        if table is None:
            return
        table.toggle_current()
        table.focus_set()
        return "break"

    def _on_return(self, _event=None):
        if self._filter_focused(self.root.focus_get()):
            return
        table = self._page_table()
        if table is None:
            return
        table.open_current()
        return "break"

    def _reveal_from(self, table: DataTable, iid: str) -> None:
        row = table.row(iid)
        path = (row or {}).get("path", "")
        if not path:
            vals = (row or {}).get("values") or ()
            if vals and str(vals[-1]).startswith("/"):
                path = str(vals[-1])
        if path:
            self._reveal(path)

    def _reveal(self, path: str) -> None:
        p = Path(path)
        target = str(p if p.exists() else p.parent)
        try:
            subprocess.Popen(["open", "-R", target] if p.exists() else ["open", target])
        except OSError as exc:
            self.status.set("Finder sa neotvoril")
            self.status_chip.set_tone(CLAY)
            self._show_notice(
                explain_os_error(exc, path, action="otvoriť položku vo Finderi"),
                tone="danger",
            )
            self._keep_notice = True

    def _trash_selected(self) -> None:
        if self._trashing:
            return
        sel_rows = self._selected_delete_rows()
        if not sel_rows:
            self.status.set("Nič nie je vybrané")
            self.status_chip.set_tone(ACCENT)
            self._show_notice(
                "Najprv označ aspoň jednu položku v zozname. Kliknutím vyberieš celý riadok.",
                tone="warn",
            )
            return
        chosen = []
        skipped_trash = False
        missing = []
        for r in sel_rows:
            path = Path(r["path"])
            if path.resolve() == TRASH.resolve():
                skipped_trash = True
                continue
            if not _path_present(path):
                missing.append(r)
                continue
            if not _is_safe_path(path):
                self.status.set("Túto cestu nemažem")
                self.status_chip.set_tone(CLAY)
                self._show_notice(
                    f"„{r['label']}“ nie je na zozname bezpečných cache a logov, preto ju aplikácia nepresunie. "
                    f"Cesta: {path}",
                    tone="danger",
                )
                self._keep_notice = True
                return
            chosen.append(r)
        if missing:
            gone = {r["path"] for r in missing}
            self._delete_rows = [r for r in self._delete_rows if r["path"] not in gone]
            self._filter_delete()
            names = ", ".join(f"„{r['label']}“" for r in missing)
            self.status.set("Tabuľka je obnovená")
            self.status_chip.set_tone(CLAY)
            self._show_notice(
                f"{names} už na disku nie je. Riadok som z tabuľky odstránil. Vyber inú položku, alebo obnov sken cez ⌘R.",
                tone="warn",
            )
            self._keep_notice = True
            if not chosen:
                return
        if not chosen:
            self.status.set("Kôš treba vyprázdniť ručne")
            self.status_chip.set_tone(ACCENT)
            self._show_notice(
                "Kôš táto aplikácia nevyprázdňuje. Otvor Kôš vo Finderi a zvoľ Vyprázdniť. "
                "Až potom sa uvoľní miesto na disku.",
                tone="warn",
            )
            return
        if skipped_trash:
            self._show_notice(
                "Kôš som vynechal — vyprázdni ho vo Finderi. Ostatné vybrané položky pôjdu do Koša.",
                tone="warn",
            )
        total = reclaim_size(chosen)
        names = "\n".join(f"• {c['label']}  ({format_bytes(c['size'])})" for c in chosen)
        body = (
            f"Naozaj chceš presunúť {len(chosen)} položiek do Koša?\n"
            f"Spolu {format_bytes(total)}. Súbory ostanú v Koši, kým ho nevyprázdniš.\n"
            f"Presun do Koša miesto na disku neuvoľní.\n\n"
            f"{names}"
        )
        if not confirm_action(self.root, "Naozaj to chceš spraviť?", body, "Áno, do Koša"):
            return
        self._clear_notice()
        self._trashing = True
        self.trash_btn.configure(state="disabled", text="Presúvam…")
        self.status.set("Presúvam do Koša")
        self.status_chip.set_tone(ACCENT)
        threading.Thread(target=self._trash_worker, args=(chosen,), daemon=True).start()

    def _trash_worker(self, chosen: list[dict]) -> None:
        errors = []
        moved = 0
        total = len(chosen)
        try:
            TRASH.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            self.q.put(
                (
                    "trashed",
                    {
                        "errors": [explain_os_error(exc, TRASH, action="otvoriť Kôš")],
                        "moved": 0,
                        "total": total,
                    },
                )
            )
            return
        chosen = sorted(chosen, key=lambda row: len(Path(row["path"]).parts), reverse=True)
        for c in chosen:
            src = Path(c["path"])
            try:
                leftovers = send_to_trash(
                    src,
                    on_progress=lambda done, total, name, label=c["label"]: self.q.put(
                        ("trashprog", (done, total, f"{label}: {name}"))
                    ),
                )
                moved += 1
                for item in leftovers:
                    errors.append(f"{c['label']}: {item}")
            except OSError as exc:
                errors.append(explain_os_error(exc, src, action="presunúť do Koša"))
        self.q.put(
            (
                "trashed",
                {
                    "errors": errors,
                    "moved": moved,
                    "total": total,
                    "paths": [c["path"] for c in chosen],
                },
            )
        )

    def _finish_trash(self, payload: dict) -> None:
        self._trashing = False
        self.trash_btn.configure(text="Presunúť vybrané do Koša")
        errors = payload.get("errors") or []
        moved = int(payload.get("moved") or 0)
        total = int(payload.get("total") or moved)
        if errors:
            self.status.set("Presun sa nepodaril" if not moved else f"Presunuté len {moved} z {total}")
            self.status_chip.set_tone(CLAY)
            self.del_total.configure(text=f"Do Koša išlo {moved} z {total}. Podrobnosti sú v hláške hore.")
            self._show_notice(explain_trash_errors(errors, moved, total), tone="danger")
            self._keep_notice = True
        else:
            self.status.set(f"Presunuté do Koša  ·  {moved}")
            self.status_chip.set_tone(SAFE)
            self.del_total.configure(text="Hotovo. Miesto sa uvoľní až po vyprázdnení Koša.")
            self._show_notice(
                f"Do Koša išlo {moved} položiek. Miesto na disku sa uvoľní až keď Kôš vyprázdniš vo Finderi.",
                tone="safe",
            )
            self._keep_notice = True
        moved_paths = set(payload.get("paths") or [])
        if moved_paths:
            kept = []
            for r in self._delete_rows:
                path = Path(r["path"])
                if r["path"] in moved_paths and not _path_present(path):
                    continue
                if r["path"] in moved_paths and path.is_dir():
                    r = dict(r)
                    r["pending"] = True
                    r["size"] = 0
                kept.append(r)
            self._delete_rows = kept
            self._filter_delete()
        self._sync_del_actions()
        self._refresh_after_trash()

    def _refresh_after_trash(self) -> None:
        try:
            self._apply_vol(volume_stats("/"))
        except OSError:
            pass
        threading.Thread(target=self._delete_rescan_worker, daemon=True).start()

    def _delete_rescan_worker(self) -> None:
        try:
            self.q.put(("del", scan_deletable()))
        except Exception as exc:  # noqa: BLE001
            self.q.put(("err", explain_scan_error(exc)))

    def _selected_delete_rows(self) -> list[dict]:
        wanted = set(self.del_tree.selection())
        chosen = []
        for row in self._delete_rows:
            if row.get("summary"):
                continue
            iid = row["path"]
            if iid in wanted:
                chosen.append(row)
        return chosen

    def run(self) -> None:
        self.root.mainloop()


def _path_present(path: Path) -> bool:
    try:
        path.stat()
        return True
    except FileNotFoundError:
        return False
    except OSError:
        return True


def _is_safe_path(path: Path) -> bool:
    return is_safe_path(path)
