from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scan.files import scan_large_files


class LargeFileTests(unittest.TestCase):
    def test_finds_large_file_and_skips_small_and_hidden(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            big = root / "video.mov"
            big.write_bytes(b"a" * 5000)
            (root / "note.txt").write_bytes(b"b" * 100)
            hidden = root / ".secret.bin"
            hidden.write_bytes(b"c" * 8000)
            nested = root / "folder"
            nested.mkdir()
            (nested / "archive.zip").write_bytes(b"d" * 6000)
            rows = scan_large_files(
                roots=(("Downloads", root),),
                min_bytes=4000,
                limit=10,
                timeout=5,
            )
            names = [row["name"] for row in rows]
            self.assertEqual(names, ["archive.zip", "video.mov"])
            self.assertTrue(all(row["kind"] == "Downloads" for row in rows))


if __name__ == "__main__":
    unittest.main()
