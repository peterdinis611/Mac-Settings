from __future__ import annotations

import errno
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scan.trash import send_to_trash


class TrashSafetyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.trash = self.root / "Trash"
        self.trash.mkdir()
        self.trash_patch = patch("scan.trash.TRASH", self.trash)
        self.trash_patch.start()

    def tearDown(self) -> None:
        self.trash_patch.stop()
        self.tmp.cleanup()

    def test_missing_path_raises(self) -> None:
        missing = self.root / "gone"
        with self.assertRaises(FileNotFoundError) as ctx:
            send_to_trash(missing)
        self.assertEqual(ctx.exception.errno, errno.ENOENT)

    def test_refuses_to_empty_trash_itself(self) -> None:
        with self.assertRaises(PermissionError) as ctx:
            send_to_trash(self.trash)
        self.assertIn("Finderi", str(ctx.exception))
        self.assertTrue(self.trash.exists())

    def test_moves_file_into_trash_without_deleting_it(self) -> None:
        source = self.root / "cache.bin"
        source.write_bytes(b"cache-data")
        errors = send_to_trash(source)
        self.assertEqual(errors, [])
        self.assertFalse(source.exists())
        moved = list(self.trash.iterdir())
        self.assertEqual(len(moved), 1)
        self.assertEqual(moved[0].read_bytes(), b"cache-data")
        self.assertTrue(moved[0].name.startswith("mac-settings-cache.bin"))

    def test_keep_folder_moves_children_and_leaves_the_folder(self) -> None:
        keep = self.root / "Caches"
        keep.mkdir()
        child = keep / "com.example.app"
        child.mkdir()
        (child / "blob").write_text("x", encoding="utf-8")
        (keep / ".DS_Store").write_text("skip", encoding="utf-8")

        with patch("scan.trash.KEEP_FOLDERS", {keep}):
            errors = send_to_trash(keep)

        self.assertEqual(errors, [])
        self.assertTrue(keep.exists())
        self.assertTrue((keep / ".DS_Store").exists())
        self.assertFalse(child.exists())
        moved_names = {path.name for path in self.trash.iterdir()}
        self.assertTrue(any(name.startswith("mac-settings-com.example.app") for name in moved_names))

    def test_name_collision_gets_unique_trash_name(self) -> None:
        first = self.root / "one" / "dup"
        second = self.root / "two" / "dup"
        first.parent.mkdir()
        second.parent.mkdir()
        first.write_text("a", encoding="utf-8")
        second.write_text("b", encoding="utf-8")
        send_to_trash(first)
        send_to_trash(second)
        contents = sorted(path.read_text(encoding="utf-8") for path in self.trash.iterdir())
        self.assertEqual(contents, ["a", "b"])
        self.assertEqual(len(list(self.trash.iterdir())), 2)


if __name__ == "__main__":
    unittest.main()
