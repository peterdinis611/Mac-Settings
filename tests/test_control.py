from __future__ import annotations

import unittest

from scan.control import CancelToken, ScanCancelled
from scan.storage import path_size
from pathlib import Path


class CancelTests(unittest.TestCase):
    def test_cancelled_token_stops_path_size(self) -> None:
        token = CancelToken()
        token.cancel()
        with self.assertRaises(ScanCancelled):
            path_size(Path("/tmp"), cancel=token)

    def test_cancel_kills_running_command(self) -> None:
        token = CancelToken()
        token.cancel()
        with self.assertRaises(ScanCancelled):
            token.run(["sleep", "2"], timeout=5)


if __name__ == "__main__":
    unittest.main()
