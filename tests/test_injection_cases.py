"""Data-driven injection cases (tests/injection_cases.json): every attack is caught, no benign text is flagged."""
import json
import unittest
from pathlib import Path

import helpers  # noqa: F401  (puts scripts/ on sys.path)
import scan_injection

CASES = json.loads((Path(__file__).parent / "injection_cases.json").read_text(encoding="utf-8"))


class InjectionCases(unittest.TestCase):
    def test_attacks_are_flagged(self):
        for case in CASES["attacks"]:
            with self.subTest(case["id"]):
                found = {f["type"] for f in scan_injection.scan(case["text"])}
                missing = set(case["expect"]) - found
                self.assertFalse(missing, f"missing {missing}, got {found}")

    def test_benign_text_is_clean(self):
        for case in CASES["benign"]:
            with self.subTest(case["id"]):
                self.assertEqual(scan_injection.scan(case["text"]), [])

    def test_excerpts_fit_schema(self):
        for case in CASES["attacks"]:
            for flag in scan_injection.scan(case["text"] * 5):
                self.assertLessEqual(len(flag["excerpt"]), 200)
                self.assertGreaterEqual(flag["line"], 1)


if __name__ == "__main__":
    unittest.main()
