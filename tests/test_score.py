import json
import tempfile
import unittest
from pathlib import Path

from helpers import plan, profile, session

import score


class FitTest(unittest.TestCase):
    def fit(self, *items):
        return {"job_id": "sa-261217", "seniority_gap": None, "domain_gap": None,
                "items": [{"req_id": f"{'M' if k == 'must' else 'N'}{i}", "kind": k, "status": s,
                           "evidence_ref": None, "note": ""} for i, (k, s) in enumerate(items, 1)]}

    def test_points_and_thresholds(self):
        r = score.fit_score(self.fit(("must", "match"), ("must", "partial"), ("nice", "missing")))
        self.assertEqual((r["points"], r["max"]), (4.5, 7.0))
        self.assertEqual(r["pct"], 64.3)
        self.assertEqual(r["recommendation"], "apply_after_1m")

    def test_75_percent_is_apply_now(self):
        # 3 + 3 + 3 + 0 of 12 = 75%
        r = score.fit_score(self.fit(("must", "match"), ("must", "match"), ("must", "match"), ("must", "missing")))
        self.assertEqual(r["pct"], 75.0)
        self.assertEqual(r["recommendation"], "apply_now")

    def test_below_50_is_consider(self):
        r = score.fit_score(self.fit(("must", "missing"), ("must", "partial")))
        self.assertEqual(r["recommendation"], "consider_3m")

    def test_bad_status_rejected(self):
        with self.assertRaises(score.GjdError):
            score.fit_score(self.fit(("must", "maybe")))


class AnchorTest(unittest.TestCase):
    def test_design_doc_example(self):
        # Ceiling 38,000, floor 30,000; one must-have fail (-3%), one soft fail (-2%),
        # one must-have partial (-1.5%): -6.5% -> 35,530 -> anchor 35,500.
        s = session("s1", "2026-12-17T20:00", [("H1", 0), ("S1", 1), ("H2", 2)])
        r = score.compute_anchor(profile(), plan(), [s], None, window=1)
        self.assertEqual(r["ceiling"], 38000)
        self.assertEqual(r["floor"], 30000)
        self.assertEqual(r["deduction_pct"], 6.5)
        self.assertAlmostEqual(r["raw"], 35530)
        self.assertEqual(r["anchor"], 35500)
        self.assertFalse(r["hit_floor"])
        self.assertEqual(r["headroom_pct"], 21.1)

    def test_never_below_floor(self):
        s = session("s1", "2026-12-17T20:00", [("H1", 0)] * 10)
        r = score.compute_anchor(profile(), plan(), [s], None, window=1)
        self.assertEqual(r["anchor"], 30000)
        self.assertTrue(r["hit_floor"])

    def test_market_bounds(self):
        salary = {"currency": "AED", "period": "month", "basis": "total_package",
                  "p25": 28000, "p50": 33000, "p75": 40000, "p90": 45000, "sources": [], "confidence": "medium"}
        # target 50k > P90 -> capped at 45k; floor = max(min 25k, P40 = 28k + 5k*15/25 = 31k)
        b = score.bounds(profile(target=50000, min=25000), salary)
        self.assertEqual(b["ceiling"], 45000)
        self.assertEqual(b["floor"], 31000)
        self.assertEqual(b["confidence"], "medium")

    def test_currency_mismatch(self):
        salary = {"currency": "USD", "period": "month", "basis": "total_package",
                  "p25": 1, "p50": 2, "p75": 3, "p90": 4, "sources": [], "confidence": "low"}
        with self.assertRaises(score.GjdError):
            score.bounds(profile(), salary)

    def test_later_pass_clears_item(self):
        s1 = session("s1", "2026-12-10T20:00", [("H1", 0), ("S1", 1)])
        s2 = session("s2", "2026-12-12T20:00", [("H1", 3)])
        d = score.deductions(plan(), [s1, s2], window=2)
        # s1: H1 cleared, S1 -2%; s2: 0 -> mean 1%
        self.assertEqual(d["total_pct"], 1.0)

    def test_window_one_uses_latest_only(self):
        s1 = session("s1", "2026-12-10T20:00", [("H1", 0)])
        s2 = session("s2", "2026-12-12T20:00", [("S1", 2)])
        self.assertEqual(score.deductions(plan(), [s1, s2], window=1)["total_pct"], 1.0)

    def test_real_interview_weighs_more(self):
        s = session("r1", "2026-12-12T20:00", [("H1", 0)], kind="real")
        self.assertEqual(score.deductions(plan(), [s], window=1)["total_pct"], 4.5)

    def test_round_amount(self):
        self.assertEqual(score.round_amount(35530), 35500)
        self.assertEqual(score.round_amount(45_320_000), 45_500_000)
        self.assertEqual(score.round_amount(980), 980)


class ApplyGradesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        s = session("s1", "2026-12-17T20:00", [("H1", None)])
        s["status"] = "in_progress"
        s["questions"][0].update({"answer": "We would retry and hope the consumer is idempotent.",
                                  "score": None, "quote": None})
        self.session_path = self.tmp / "s1.json"
        self.session_path.write_text(json.dumps(s), encoding="utf-8")

    def run_grades(self, grade):
        grades_path = self.tmp / "s1.grades.json"
        grades_path.write_text(json.dumps({"session_id": "s1", "grades": [grade]}), encoding="utf-8")
        return score.main(["apply-grades", "--session", str(self.session_path), "--grades", str(grades_path)])

    def test_accepts_real_quote(self):
        rc = self.run_grades({"q_id": "H1-Q1", "score": 2, "quote": "retry and hope the consumer",
                              "rationale": "r", "borderline": False})
        self.assertEqual(rc, 0)
        data = json.loads(self.session_path.read_text(encoding="utf-8"))
        self.assertEqual(data["status"], "graded")
        self.assertEqual(data["questions"][0]["score"], 2)

    def test_rejects_invented_quote(self):
        rc = self.run_grades({"q_id": "H1-Q1", "score": 3, "quote": "use Kafka transactions",
                              "rationale": "r", "borderline": False})
        self.assertEqual(rc, 1)

    def test_borderline_keeps_lower(self):
        rc = self.run_grades({"q_id": "H1-Q1", "score": 3, "quote": "retry", "rationale": "r",
                              "borderline": True, "first_pass": [2, 3]})
        self.assertEqual(rc, 1)


if __name__ == "__main__":
    unittest.main()
