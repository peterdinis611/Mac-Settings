from __future__ import annotations

import unittest
from pathlib import Path

from scan.classify import DELETABLE, PROTECTED, SKIP_SIZE, is_safe_path, reclaim_size, scan_deletable


HOME = Path.home()
PROTECTED_MARKERS = (
    "/System",
    "/usr",
    str(HOME / "Library/Keychains"),
    str(HOME / "Library/Mail"),
    str(HOME / "Library/Preferences"),
)


class ClassifyAllowlistTests(unittest.TestCase):
    def test_deletable_paths_are_caches_logs_or_trash(self) -> None:
        labels = {label for label, _path, _note in DELETABLE}
        self.assertIn("Používateľské cache", labels)
        self.assertIn("Používateľské logy", labels)
        self.assertIn("Kôš", labels)
        for _label, path, _note in DELETABLE:
            resolved = str(Path(path))
            self.assertNotIn(resolved, PROTECTED_MARKERS)
            self.assertFalse(resolved.startswith("/System"))

    def test_protected_list_covers_system_and_private_data(self) -> None:
        paths = {path for _label, path, _note in PROTECTED}
        self.assertIn("/System", paths)
        self.assertIn(str(HOME / "Library/Keychains"), paths)
        self.assertTrue(SKIP_SIZE <= {"/System", "/usr", "/bin", "/sbin", "/Library", "/Applications"})

    def test_scan_deletable_returns_only_safe_existing_paths(self) -> None:
        rows = scan_deletable()
        for row in rows:
            self.assertTrue(row["exists"])
            self.assertEqual(row["risk"], "safe")
            self.assertGreaterEqual(row["size"], 0)
            if row.get("summary"):
                self.assertFalse(row.get("selectable", True))
                continue
            self.assertTrue(is_safe_path(Path(row["path"])), row["path"])
            self.assertNotEqual(Path(row["path"]).resolve(), (HOME / "Library/Caches").resolve())
            self.assertNotEqual(Path(row["path"]).resolve(), (HOME / "Library/Logs").resolve())

    def test_reclaim_size_counts_nested_path_once(self) -> None:
        rows = [
            {"path": "/tmp/mac-settings-parent", "size": 100},
            {"path": "/tmp/mac-settings-parent/child", "size": 40},
            {"path": "/tmp/mac-settings-other", "size": 10},
        ]
        self.assertEqual(reclaim_size(rows), 110)


if __name__ == "__main__":
    unittest.main()
