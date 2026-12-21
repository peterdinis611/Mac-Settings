from __future__ import annotations

import tkinter as tk
import unittest

from scan.deps import parse_brew_tree, tree_stats
from ui.theme import resolve_fonts
from ui.widgets import DataTable, DepTree

CLAMAV_TREE = """
clamav
├── json-c
├── openssl@4
│   └── ca-certificates
├── pcre2
└── yara
    ├── jansson
    ├── libmagic
    ├── openssl@4
    │   └── ca-certificates
    └── protobuf-c
        ├── abseil
        └── protobuf
            └── abseil
"""


class TreeArrowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.root = tk.Tk()
        cls.root.withdraw()
        resolve_fonts(cls.root)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.root.destroy()

    def test_down_walks_visible_tree_rows(self) -> None:
        panel = DepTree(self.root)
        root = parse_brew_tree(CLAMAV_TREE)
        total, repeats = tree_stats(root)
        panel.set_tree({"ok": True, "name": "clamav", "root": root, "total": total, "repeats": repeats})
        self.root.update_idletasks()
        self.assertEqual(panel._sel_key, "")
        panel.move_selection(1)
        self.assertEqual(panel._sel_key, "json-c")
        panel.move_selection(1)
        self.assertEqual(panel._sel_key, "openssl@4")
        panel.move_selection(1)
        self.assertEqual(panel._sel_key, "openssl@4/ca-certificates")
        panel.move_selection(-1)
        self.assertEqual(panel._sel_key, "openssl@4")

    def test_package_list_down_changes_selection(self) -> None:
        seen: list[str] = []
        table = DataTable(
            self.root,
            ("name",),
            ("Názov",),
            (1,),
            on_select=lambda: seen.append(table.selection()[0] if table.selection() else ""),
        )
        table.set_rows(
            [
                {"iid": "a", "values": ("clamav",), "selectable": True},
                {"iid": "b", "values": ("wget",), "selectable": True},
            ]
        )
        table.move_selection(1)
        table.move_selection(1)
        self.assertEqual(table.selection(), ["b"])
        self.assertEqual(seen[-1], "b")

    def test_header_sort_orders_by_size(self) -> None:
        table = DataTable(self.root, ("name", "size"), ("Názov", "Veľkosť"), (1, 1))
        table.set_rows(
            [
                {"iid": "small", "values": ("a", "1 B"), "size": 1, "selectable": True},
                {"iid": "big", "values": ("b", "9 B"), "size": 9, "selectable": True},
            ]
        )
        table.sort_by("size")
        self.assertEqual([row["iid"] for row in table.rows], ["big", "small"])
        table.sort_by("size")
        self.assertEqual([row["iid"] for row in table.rows], ["small", "big"])


if __name__ == "__main__":
    unittest.main()
