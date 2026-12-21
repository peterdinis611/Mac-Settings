from __future__ import annotations

import unittest
from pathlib import Path

from scan.classify import DELETABLE, PROTECTED
from scan.trash import send_to_trash
from ui.window import _is_safe_path


class SafePathTests(unittest.TestCase):
    def test_allowlisted_paths_are_safe(self) -> None:
        for _label, path, _note in DELETABLE:
            self.assertTrue(_is_safe_path(Path(path)), path)

    def test_protected_and_home_paths_are_not_safe(self) -> None:
        self.assertFalse(_is_safe_path(Path.home()))
        self.assertFalse(_is_safe_path(Path("/System")))
        self.assertFalse(_is_safe_path(Path("/tmp")))
        self.assertFalse(_is_safe_path(Path.home() / "Documents"))
        self.assertFalse(_is_safe_path(Path.home() / "Downloads"))
        for _label, path, _note in PROTECTED:
            self.assertFalse(_is_safe_path(Path(path)), path)

    def test_trash_itself_is_not_emptied_by_the_app(self) -> None:
        trash = Path.home() / ".Trash"
        with self.assertRaises(PermissionError):
            send_to_trash(trash)
        self.assertTrue(trash.exists())


if __name__ == "__main__":
    unittest.main()
