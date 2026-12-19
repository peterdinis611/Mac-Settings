from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scan.storage import format_bytes, list_children, path_size, volume_stats


class FormatBytesTests(unittest.TestCase):
    def test_zero_and_negative_are_zero_bytes(self) -> None:
        self.assertEqual(format_bytes(0), "0 B")
        self.assertEqual(format_bytes(-12), "0 B")

    def test_bytes_stay_whole(self) -> None:
        self.assertEqual(format_bytes(512), "512 B")

    def test_kilobytes_and_megabytes(self) -> None:
        self.assertEqual(format_bytes(1024), "1.0 KB")
        self.assertEqual(format_bytes(1536), "1.5 KB")
        self.assertEqual(format_bytes(1024 * 1024), "1.0 MB")


class PathSizeTests(unittest.TestCase):
    def test_missing_path_is_zero(self) -> None:
        self.assertEqual(path_size(Path("/no/such/mac-settings-path")), 0)

    def test_file_size_matches_stat(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.bin"
            path.write_bytes(b"abcd" * 100)
            self.assertEqual(path_size(path), path.stat().st_size)


class ListChildrenTests(unittest.TestCase):
    def test_skips_dotfiles_and_can_filter_names(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Visible").mkdir()
            (root / ".hidden").mkdir()
            (root / "notes.txt").write_text("ahoj", encoding="utf-8")
            names = [row["name"] for row in list_children(root)]
            self.assertEqual(names, ["notes.txt", "Visible"])
            focused = list_children(root, names=["Visible"])
            self.assertEqual([row["name"] for row in focused], ["Visible"])
            self.assertTrue(focused[0]["pending"])


class VolumeStatsTests(unittest.TestCase):
    def test_root_volume_has_consistent_numbers(self) -> None:
        stats = volume_stats("/")
        self.assertEqual(stats["path"], "/")
        self.assertGreater(stats["total"], 0)
        self.assertGreaterEqual(stats["free"], 0)
        self.assertGreaterEqual(stats["used"], 0)
        self.assertGreaterEqual(stats["pct"], 0)
        self.assertLessEqual(stats["pct"], 100)
        self.assertEqual(stats["used"], stats["total"] - stats["free"])


if __name__ == "__main__":
    unittest.main()
