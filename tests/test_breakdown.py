from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scan.breakdown import friendly_name, scan_app_folders


class FriendlyNameTests(unittest.TestCase):
    def test_known_and_bundle_names(self) -> None:
        self.assertEqual(friendly_name("Homebrew"), "Homebrew")
        self.assertEqual(friendly_name("com.apple.Safari"), "Safari")
        self.assertEqual(friendly_name("com.google.Chrome"), "Chrome")
        self.assertEqual(friendly_name("com.microsoft.VSCode.ShipIt"), "VSCode ShipIt")
        self.assertEqual(friendly_name("com.vercel.cli"), "Vercel cli")
        self.assertEqual(friendly_name("Cursor"), "Cursor")


class BreakdownTests(unittest.TestCase):
    def test_lists_app_folders_and_expands_google(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            chrome = root / "Google" / "Chrome"
            chrome.mkdir(parents=True)
            (chrome / "blob.bin").write_bytes(b"x" * (300 * 1024))
            brew = root / "Homebrew"
            brew.mkdir()
            (brew / "bottle.bin").write_bytes(b"y" * (400 * 1024))
            rows = scan_app_folders(root, "cache", timeout=8)
            labels = {row["label"] for row in rows}
            self.assertIn("Chrome", labels)
            self.assertIn("Homebrew", labels)
            self.assertNotIn("Google", labels)
            chrome_row = next(row for row in rows if row["label"] == "Chrome")
            self.assertEqual(Path(chrome_row["path"]), chrome)
            self.assertGreaterEqual(chrome_row["size"], 300 * 1024)


if __name__ == "__main__":
    unittest.main()
