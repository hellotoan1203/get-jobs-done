"""tailor.py, plans.py, offer.py, validate_pack.py and build.py."""
import argparse
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from helpers import EXAMPLES, ROOT, profile

import offer
import plans
import tailor
import validate_pack

RESUME = (EXAMPLES / "resume.md").read_text(encoding="utf-8")
SA_TITLE = "Senior Solution Architect — Example Retail Bank (Ho Chi Minh City)"
EVENT_BUS = "Designed a RabbitMQ-based event bus for card authorization serving 1,200 transactions per second at peak."


def cv(**changes):
    doc = {
        "job_id": "sa-261217", "language": "en", "headline": "Solution Architect, payments",
        "summary": [{"text": "9 years in banking and payments.", "evidence_refs": ["9 years in banking and payments"]}],
        "sections": [{"heading": "Experience", "entries": [{
            "title": SA_TITLE, "dates": "2021 – present",
            "bullets": [{"text": "Built an event bus handling 1,200 transactions per second.",
                         "evidence_ref": EVENT_BUS, "req_ids": ["M1"], "emphasis": True}]}]}],
        "skills": ["Java", "RabbitMQ"], "gaps_not_in_cv": ["M3"],
    }
    doc.update(changes)
    return doc


class TailorTest(unittest.TestCase):
    def test_honest_cv_passes(self):
        self.assertEqual(tailor.check(cv(), RESUME), [])

    def test_dash_and_space_variants_still_match(self):
        doc = cv()
        doc["sections"][0]["entries"][0]["title"] = SA_TITLE.replace("—", "-")
        doc["sections"][0]["entries"][0]["dates"] = "2021 - present"
        self.assertEqual(tailor.check(doc, RESUME), [])

    def test_invented_quote_number_skill_title(self):
        doc = copy.deepcopy(cv())
        bullet = doc["sections"][0]["entries"][0]["bullets"][0]
        bullet["text"] = "Built an event bus handling 5,000 transactions per second."
        doc["skills"].append("Golang")
        doc["summary"][0]["evidence_refs"] = ["12 years leading banks"]
        doc["sections"][0]["entries"][0]["title"] = "Chief Architect — Example Retail Bank"
        text = "\n".join(tailor.check(doc, RESUME))
        for needle in ("5000", "Golang", "12 years leading banks", "role title"):
            self.assertIn(needle, text)

    def test_render_has_no_contact_details(self):
        out = tailor.render(cv())
        self.assertNotIn("@", out)
        self.assertNotIn("+84", out)
        self.assertIn(tailor.CONTACT_PLACEHOLDER, out)
        self.assertIn("## Skills", out)

    def test_diff_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp, "a.md"), Path(tmp, "b.md")
            a.write_text("one\ntwo\n", encoding="utf-8"); b.write_text("one\nthree\n", encoding="utf-8")
            res = tailor.cmd_diff(argparse.Namespace(resume=a, cv=b))
        self.assertEqual((res["added"], res["removed"]), (1, 1))


def write_job(jobs: Path, job_id: str, fit_items, reqs):
    d = jobs / job_id
    d.mkdir(parents=True)
    (d / "jd.extracted.json").write_text(json.dumps({
        "title": job_id, "company": "X", "domain": "banking",
        "must_have": [{"id": r, "text": f"text {r}"} for r in reqs if r.startswith("M")],
        "nice_to_have": [{"id": r, "text": f"text {r}"} for r in reqs if r.startswith("N")]}), encoding="utf-8")
    (d / "fit.json").write_text(json.dumps({"items": [
        {"req_id": r, "kind": "must" if r.startswith("M") else "nice", "status": s} for r, s in fit_items],
        "score": {"pct": 60}}), encoding="utf-8")


class PlansTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.jobs = Path(self.tmp.name, "jobs")
        write_job(self.jobs, "job-a", [("M1", "missing"), ("M2", "match"), ("N1", "partial")], ["M1", "M2", "N1"])
        write_job(self.jobs, "job-b", [("M1", "partial"), ("M2", "missing")], ["M1", "M2"])

    def tearDown(self):
        self.tmp.cleanup()

    def test_gaps_skip_matches(self):
        res = plans.cmd_gaps(argparse.Namespace(jobs_dir=self.jobs, job=None))
        self.assertEqual(sorted(res["by_job"]["job-a"]["gaps"]), ["M1", "N1"])

    def test_unknown_job_errors(self):
        with self.assertRaises(plans.GjdError):
            plans.job_gaps(self.jobs, ["job-z"])

    def plan(self, items):
        path = Path(self.tmp.name, "plan.json")
        path.write_text(json.dumps({"plan_id": "p", "job_ids": ["job-a", "job-b"], "items": items}), encoding="utf-8")
        return path

    def test_rank_orders_by_frequency_and_reports_uncovered(self):
        items = [
            {"id": "H1", "skill": "nice", "horizon": "1m", "weight": 2, "req_refs": [{"job_id": "job-a", "req_id": "N1"}]},
            {"id": "H2", "skill": "shared", "horizon": "1m", "weight": 2,
             "req_refs": [{"job_id": "job-a", "req_id": "M1"}, {"job_id": "job-b", "req_id": "M1"}]},
            {"id": "H3", "skill": "later", "horizon": "3m", "weight": 2, "req_refs": []},
        ]
        res = plans.cmd_rank(argparse.Namespace(plan=self.plan(items), jobs_dir=self.jobs, write=False))
        self.assertEqual([i["id"] for i in res["items"]], ["H2", "H1", "H3"])
        self.assertEqual(res["items"][0]["frequency"], 2)
        self.assertEqual(res["items"][0]["weight"], 3)
        self.assertEqual(res["uncovered_must_haves"], ["job-b/M2"])

    def test_rank_rejects_refs_to_matched_requirements(self):
        items = [{"id": "H1", "skill": "x", "horizon": "1m", "weight": 2, "req_refs": [{"job_id": "job-a", "req_id": "M2"}]}]
        with self.assertRaises(plans.GjdError):
            plans.cmd_rank(argparse.Namespace(plan=self.plan(items), jobs_dir=self.jobs, write=False))


def an_offer(offer_id="o1", basic=20000, housing=12000, bonus=None, **terms):
    comps = [{"id": "basic", "label": "Basic", "amount": basic, "period": "month", "guaranteed": True},
             {"id": "housing", "label": "Housing", "amount": housing, "period": "month", "guaranteed": True},
             {"id": "transport", "label": "Transport", "amount": 2000, "period": "month", "guaranteed": True},
             {"id": "medical", "label": "Medical", "amount": 0, "period": "month", "guaranteed": True},
             {"id": "flights", "label": "Flights", "amount": 6000, "period": "year", "guaranteed": True}]
    if bonus:
        comps.append({"id": "bonus", "label": "Bonus", "amount": bonus, "period": "year", "guaranteed": False})
    return {"offer_id": offer_id, "company": "C", "role": "SA", "location": "Dubai", "currency": "AED",
            "components": comps, "terms": terms, "injection_flags": []}


class OfferTest(unittest.TestCase):
    def test_totals_and_gratuity(self):
        s = offer.summarize(an_offer(), profile(), None, [])
        self.assertEqual(s["market"], "uae")
        self.assertEqual(s["guaranteed_monthly"], 34500)          # 20,000 + 12,000 + 2,000 + 6,000/12
        self.assertAlmostEqual(s["gratuity_monthly"], round(20000 * 21 / 365, 2))
        self.assertNotIn("low_basic_share", [f["type"] for f in s["flags"]])

    def test_flags(self):
        s = offer.summarize(an_offer(basic=10000, housing=22000, bonus=60000, probation_months=9, notice_days=120),
                            profile(), None, [])
        types = {f["type"] for f in s["flags"]}
        self.assertTrue({"low_basic_share", "variable_pay", "long_probation", "long_notice"} <= types)
        self.assertEqual(s["variable_monthly"], 5000)

    def test_verdicts(self):
        s = {"guaranteed_monthly": 34500}
        self.assertEqual(offer.verdict(s, 38000, 35000)["verdict"], "below_floor")
        self.assertEqual(offer.verdict(s, 38000, 30000)["verdict"], "counter")
        self.assertEqual(offer.verdict(s, 34000, 30000)["verdict"], "at_or_above_anchor")
        self.assertEqual(offer.verdict(s, None, None)["verdict"], "no_anchor")

    def test_fx_and_ranking(self):
        usd = an_offer("o2", basic=5000, housing=0)          # (5,000 + 2,000 + 500) × 3.6725 ≈ 27,544 AED
        usd["currency"] = "USD"
        with tempfile.TemporaryDirectory() as tmp:
            paths = []
            for doc in (an_offer(), usd):
                p = Path(tmp, doc["offer_id"] + ".json"); p.write_text(json.dumps(doc), encoding="utf-8"); paths.append(p)
            prof = Path(tmp, "profile.json"); prof.write_text(json.dumps(profile()), encoding="utf-8")
            ns = argparse.Namespace(offers=paths, profile=prof, market=None, anchor=38000.0, floor=30000.0, fx=None)
            with self.assertRaises(offer.GjdError):
                offer.cmd_compare(ns)
            ns.fx = ["USD:AED:3.6725"]
            res = offer.cmd_compare(ns)
        self.assertEqual([o["offer_id"] for o in res["offers"]], ["o1", "o2"])
        self.assertEqual(res["offers"][1]["currency"], "AED")


class PackAndBuildTest(unittest.TestCase):
    def test_shipped_packs_are_valid(self):
        for pack in sorted((ROOT / "markets").glob("*.yaml")):
            with self.subTest(pack.name):
                self.assertEqual(validate_pack.check_pack(pack), [])

    def test_bad_pack_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp, "xx.yaml")
            bad.write_text("code: yy\ncountries: [ZZZ]\n", encoding="utf-8")
            self.assertTrue(validate_pack.check_pack(bad))

    def test_build_check(self):
        res = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "build.py"), "--check"],
                             capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)


if __name__ == "__main__":
    unittest.main()
