from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scan.history import compare_snapshots, history_text, load_snapshot, save_snapshot, snapshot_from_scan


class HistoryTests(unittest.TestCase):
    def test_first_scan_and_growth(self) -> None:
        first = snapshot_from_scan(1000, {"home": [{"path": "/tmp/a", "name": "A", "size": 10}]}, saved_at=1)
        self.assertTrue(compare_snapshots(None, first)["first"])
        second = snapshot_from_scan(
            700,
            {"home": [{"path": "/tmp/a", "name": "A", "size": 40}, {"path": "/tmp/b", "name": "B", "size": 5}]},
            saved_at=2,
        )
        diff = compare_snapshots(first, second)
        self.assertFalse(diff["first"])
        self.assertEqual(diff["free_delta"], -300)
        self.assertEqual(diff["grown"][0]["label"], "A")
        self.assertEqual(diff["grown"][0]["delta"], 30)
        text = history_text(diff)
        self.assertIn("kleslo", text)
        self.assertIn("A", text)

    def test_roundtrip_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "last-scan.json"
            snap = snapshot_from_scan(50, {"del": [{"path": "/tmp/cache", "label": "Cache", "size": 9}]}, saved_at=3)
            save_snapshot(snap, path)
            loaded = load_snapshot(path)
            self.assertEqual(loaded["free"], 50)
            self.assertEqual(loaded["items"]["/tmp/cache"]["size"], 9)


if __name__ == "__main__":
    unittest.main()
