from __future__ import annotations

import tempfile
import time
import unittest
from pathlib import Path

from scan.advice import advice_summary, old_xcode_archives, parse_brew_cleanup


class AdviceTests(unittest.TestCase):
    def test_parse_brew_cleanup_dry_run(self) -> None:
        text = """
Would remove: /Users/me/Library/Caches/Homebrew/foo (12.3MB)
Would remove: /opt/homebrew/Cellar/wget/1.0 (4.0MB)
==> This operation would free approximately 1.2GB of disk space.
"""
        parsed = parse_brew_cleanup(text)
        self.assertEqual(parsed["count"], 2)
        self.assertEqual(parsed["bytes"], int(1.2 * 1024**3))

    def test_old_archives_ignore_recent_ones(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            day = root / "2024-01-01"
            day.mkdir()
            old = day / "Old.xcarchive"
            old.mkdir()
            (old / "Info.plist").write_text("old", encoding="utf-8")
            recent = day / "New.xcarchive"
            recent.mkdir()
            (recent / "Info.plist").write_text("new", encoding="utf-8")
            past = time.time() - 120 * 86400
            import os

            os.utime(old, (past, past))
            result = old_xcode_archives(root=root, days=90)
            names = [item["name"] for item in result["items"]]
            self.assertEqual(names, ["Old"])
            self.assertEqual(result["count"], 1)

    def test_summary_says_nothing_is_deleted(self) -> None:
        text = advice_summary(
            {"ok": True, "bytes": 2048, "count": 1},
            {"count": 2, "bytes": 4096},
        )
        self.assertIn("Návrh, nič sa nemaže", text)
        self.assertIn("brew cleanup", text)
        self.assertIn("archívy", text)

    def test_empty_archives_are_named(self) -> None:
        text = advice_summary({"ok": True, "bytes": 0, "count": 0}, {"ok": True, "count": 0, "bytes": 0})
        self.assertIn("Žiadne staré Xcode archívy", text)


if __name__ == "__main__":
    unittest.main()
