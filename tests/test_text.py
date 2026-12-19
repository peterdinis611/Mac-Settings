from __future__ import annotations

import unittest

from ui.widgets import sk_count


class SlovakCountTests(unittest.TestCase):
    def test_declension(self) -> None:
        self.assertEqual(sk_count(1, "väzba", "väzby", "väzieb"), "1 väzba")
        self.assertEqual(sk_count(3, "väzba", "väzby", "väzieb"), "3 väzby")
        self.assertEqual(sk_count(13, "väzba", "väzby", "väzieb"), "13 väzieb")
        self.assertEqual(sk_count(0, "väzba", "väzby", "väzieb"), "0 väzieb")


if __name__ == "__main__":
    unittest.main()
