from __future__ import annotations

import unittest
from pathlib import Path

from scan.classify import DELETABLE, PROTECTED, SKIP_SIZE, scan_deletable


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

    def test_scan_deletable_returns_only_existing_allowlisted_paths(self) -> None:
        allowed = {path for _label, path, _note in DELETABLE}
        rows = scan_deletable()
        for row in rows:
            self.assertIn(row["path"], allowed)
            self.assertTrue(row["exists"])
            self.assertEqual(row["risk"], "safe")
            self.assertGreaterEqual(row["size"], 0)


if __name__ == "__main__":
    unittest.main()
