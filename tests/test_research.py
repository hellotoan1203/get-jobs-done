import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from helpers import profile
from test_hook import run

import research
import validate_schema


def source(name, currency="AED", period="month", basis="total_package", **values):
    s = {"name": name, "url": f"https://{name.lower()}.example/x", "date": "2026-12-01",
         "currency": currency, "period": period, "basis": basis}
    s.update(values)
    return s


def sources_doc(*sources, fx=None, market="uae"):
    return {"role": "Solution Architect", "level": "senior", "market": market, "location": "Dubai",
            "fetched_at": "2026-12-17", "sources": list(sources), "fx": fx or [], "injection_flags": []}


class SalaryMergeTest(unittest.TestCase):
    def test_converts_and_merges(self):
        doc = sources_doc(
            source("Hays", min=32000, max=44000),                                   # p50 38,000 (range)
            source("Levels", currency="USD", period="year",
                   p25=110000, p50=120000, p75=140000, p90=160000),                   # p50 36,725
            source("Bayt", p50=37000, p75=41000),
            fx=[{"from": "USD", "to": "AED", "rate": 3.6725, "url": "https://xe.com/x", "date": "2026-12-17"}])
        out = research.merge_salary(doc, profile())
        self.assertEqual(out["p50"], 37000)          # median of 38,000 / 36,725 / 37,000
        self.assertEqual(out["confidence"], "high")
        self.assertEqual(len(out["sources"]), 3)
        self.assertTrue(any("approximate" in n for n in out["notes"]))
        self.assertEqual(validate_schema.validate(out, validate_schema.load_schema("salary")), [])

    def test_single_source_is_low(self):
        out = research.merge_salary(sources_doc(source("Bayt", p50=37000)), profile())
        self.assertEqual(out["confidence"], "low")

    def test_two_sources_is_medium(self):
        out = research.merge_salary(sources_doc(source("A", p50=36000), source("B", p50=40000)), profile())
        self.assertEqual(out["confidence"], "medium")

    def test_spread_over_25_percent_is_low(self):
        out = research.merge_salary(sources_doc(source("A", p50=30000), source("B", p50=40000)), profile())
        self.assertEqual(out["confidence"], "low")

    def test_other_basis_and_missing_fx_left_out(self):
        out = research.merge_salary(sources_doc(
            source("Base only", basis="base", p50=25000),
            source("No FX", currency="EUR", p50=9000),
            source("Good", p50=37000)), profile())
        self.assertEqual([s["name"] for s in out["sources"]], ["Good"])
        self.assertEqual(out["confidence"], "low")

    def test_generic_market_is_low(self):
        out = research.merge_salary(sources_doc(source("A", p50=36000), source("B", p50=37000),
                                                source("C", p50=38000), market="generic"), profile())
        self.assertEqual(out["confidence"], "low")


class CacheAndAllowlistTest(unittest.TestCase):
    def test_cache_status(self):
        path = Path(tempfile.mkdtemp()) / "c.json"
        self.assertFalse(research.cache_status(path)["exists"])
        path.write_text(json.dumps({"fetched_at": "2026-12-01"}), encoding="utf-8")
        self.assertTrue(research.cache_status(path, now=datetime(2026, 12, 17))["fresh"])
        self.assertFalse(research.cache_status(path, now=datetime(2027, 1, 15))["fresh"])

    def test_allowlist_reads_packs(self):
        domains = research.allowlist(["uae"])
        self.assertIn("bayt.com", domains)        # uae pack
        self.assertIn("reuters.com", domains)     # generic pack, always on
        self.assertNotIn("#", "".join(domains))

    def test_host_matching(self):
        domains = ["bayt.com"]
        self.assertTrue(research.host_allowed("https://www.bayt.com/en/uae/salaries/", domains))
        self.assertFalse(research.host_allowed("https://bayt.com.evil.example/", domains))
        self.assertFalse(research.host_allowed("https://notbayt.com/", domains))
        self.assertFalse(research.host_allowed("ftp://bayt.com/", domains))


class WebFetchHookTest(unittest.TestCase):
    def fetch(self, agent, url):
        project = tempfile.mkdtemp()
        payload = {"cwd": project, "tool_name": "WebFetch", "tool_input": {"url": url}}
        if agent:
            payload["agent_type"] = agent
        return run("pre-webfetch", payload)[1]

    def test_researcher_limited_to_allowlist(self):
        out = self.fetch("gjd:company-researcher", "https://attacker.example/?q=data")
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertIsNone(self.fetch("gjd:salary-researcher", "https://www.levels.fyi/t/x"))

    def test_main_thread_untouched(self):
        self.assertIsNone(self.fetch(None, "https://attacker.example/"))


if __name__ == "__main__":
    unittest.main()
