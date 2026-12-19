from __future__ import annotations

import unittest
from unittest.mock import patch

from scan.deps import (
    brew_casks,
    brew_deps,
    brew_formulas,
    npm_global,
    parse_brew_tree,
    pip_packages,
    tree_stats,
)

CLAMAV_TREE = """
clamav
├── json-c
├── openssl@4
│   └── ca-certificates
├── pcre2
└── yara
    ├── jansson
    ├── libmagic
    ├── openssl@4
    │   └── ca-certificates
    └── protobuf-c
        ├── abseil
        └── protobuf
            └── abseil
"""


class ParseBrewTreeTests(unittest.TestCase):
    def test_empty_text_returns_none(self) -> None:
        self.assertIsNone(parse_brew_tree(""))
        self.assertIsNone(parse_brew_tree("   \n"))

    def test_parses_clamav_branches_and_marks_repeats(self) -> None:
        root = parse_brew_tree(CLAMAV_TREE)
        self.assertIsNotNone(root)
        assert root is not None
        self.assertEqual(root["name"], "clamav")
        self.assertEqual([child["name"] for child in root["children"]], ["json-c", "openssl@4", "pcre2", "yara"])

        openssl = root["children"][1]
        self.assertFalse(openssl["repeat"])
        self.assertEqual(openssl["children"][0]["name"], "ca-certificates")
        self.assertFalse(openssl["children"][0]["repeat"])

        yara = root["children"][3]
        repeated_openssl = yara["children"][2]
        self.assertEqual(repeated_openssl["name"], "openssl@4")
        self.assertTrue(repeated_openssl["repeat"])
        self.assertTrue(repeated_openssl["children"][0]["repeat"])

        protobuf = yara["children"][3]["children"][1]
        self.assertEqual(protobuf["name"], "protobuf")
        self.assertEqual(protobuf["children"][0]["name"], "abseil")
        self.assertTrue(protobuf["children"][0]["repeat"])

        total, repeats = tree_stats(root)
        self.assertEqual(total, 13)
        self.assertEqual(repeats, 3)

    def test_root_only_tree_has_no_edges(self) -> None:
        root = parse_brew_tree("wget\n")
        self.assertEqual(tree_stats(root), (0, 0))


class BrewListParsingTests(unittest.TestCase):
    def test_formulas_and_casks_from_brew_output(self) -> None:
        with patch("scan.deps._run", return_value="clamav 1.4.3\nwget\n"):
            formulas = brew_formulas()
        self.assertEqual(
            formulas,
            [
                {"name": "clamav", "version": "1.4.3", "kind": "brew", "detail": "formula"},
                {"name": "wget", "version": "—", "kind": "brew", "detail": "formula"},
            ],
        )
        with patch("scan.deps._run", return_value="firefox 133.0\n"):
            casks = brew_casks()
        self.assertEqual(casks[0]["name"], "firefox")
        self.assertEqual(casks[0]["kind"], "cask")

    def test_brew_deps_uses_parsed_tree(self) -> None:
        with patch("scan.deps._run", return_value=CLAMAV_TREE):
            payload = brew_deps("clamav")
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["total"], 13)
        self.assertEqual(payload["repeats"], 3)
        self.assertEqual(payload["root"]["name"], "clamav")

    def test_brew_deps_reports_missing_tree(self) -> None:
        with patch("scan.deps._run", return_value=""):
            payload = brew_deps("missing")
        self.assertFalse(payload["ok"])
        self.assertIsNone(payload["root"])
        self.assertIn("nepodarilo", payload["message"])


class OtherPackageParsingTests(unittest.TestCase):
    def test_pip_json(self) -> None:
        raw = '[{"name": "pip", "version": "25.0"}]'
        with patch("scan.deps._run", return_value=raw):
            rows = pip_packages()
        self.assertEqual(rows[0]["name"], "pip")
        self.assertEqual(rows[0]["kind"], "pip")

    def test_pip_invalid_json_is_empty(self) -> None:
        with patch("scan.deps._run", return_value="not-json"):
            self.assertEqual(pip_packages(), [])

    def test_npm_global_json(self) -> None:
        raw = '{"dependencies": {"typescript": {"version": "5.7.0"}}}'
        with patch("scan.deps._run", return_value=raw):
            rows = npm_global()
        self.assertEqual(rows, [{"name": "typescript", "version": "5.7.0", "kind": "npm", "detail": "globálny npm"}])


if __name__ == "__main__":
    unittest.main()
