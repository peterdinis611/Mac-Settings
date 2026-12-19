from __future__ import annotations

import errno
import unittest

from ui.errors import explain_os_error, explain_scan_error, explain_trash_errors


class ErrorMessageTests(unittest.TestCase):
    def test_permission_error_tells_user_what_to_do(self) -> None:
        message = explain_os_error(PermissionError(errno.EPERM, "nope", "/tmp/cache"), "/tmp/cache", "presunúť do Koša")
        self.assertIn("macOS nedovolil", message)
        self.assertIn("cache", message)
        self.assertIn("plný prístup k disku", message)

    def test_missing_item_asks_for_rescan(self) -> None:
        message = explain_os_error(FileNotFoundError(errno.ENOENT, "missing", "/tmp/old"), "/tmp/old")
        self.assertIn("už na disku nie je", message)
        self.assertIn("⌘R", message)

    def test_disk_full_says_trash_does_not_free_space(self) -> None:
        message = explain_os_error(OSError(errno.ENOSPC, "full"), action="presunúť do Koša")
        self.assertIn("Kôš", message)
        self.assertIn("Finderi", message)

    def test_scan_error_wraps_os_error(self) -> None:
        message = explain_scan_error(PermissionError(errno.EACCES, "denied", "/"))
        self.assertIn("meranie disku", message)

    def test_partial_trash_keeps_counts(self) -> None:
        message = explain_trash_errors(["a: busy", "b: busy", "c: busy", "d: busy"], moved=2, total=6)
        self.assertIn("2 z 6", message)
        self.assertIn("Ďalšie chyby: 1", message)
        self.assertIn("Nič sa nemazalo natvrdo", message)


if __name__ == "__main__":
    unittest.main()
