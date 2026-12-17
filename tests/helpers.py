"""Shared fixtures for GJD tests."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
EXAMPLES = ROOT / "examples"
sys.path.insert(0, str(SCRIPTS))


def profile(**salary) -> dict:
    s = {"currency": "AED", "period": "month", "basis": "total_package", "min": 30000, "target": 38000}
    s.update(salary)
    return {
        "version": 1,
        "headline": "Solution Architect, 9 years in banking payments",
        "years_experience": 9,
        "level": "senior",
        "roles": ["Solution Architect"],
        "domains": ["banking", "payments"],
        "skills": [{"name": "Java", "level": 4, "years": 8, "evidence": "Migrated the card-authorization service to Java 17"}],
        "achievements": [],
        "markets": [{"code": "uae", "country": "AE", "location": "Dubai, United Arab Emirates", "primary": True},
                    {"code": "generic", "country": "SG", "location": "Singapore"}],
        "salary": s,
        "language": {"resume": "en", "reply": "vi"},
        "resume_file": ".gjd/resume.md",
        "updated_at": "2026-12-17",
    }


def rubric() -> dict:
    return {"criteria": ["names the mechanism", "explains a trade-off"],
            "levels": {str(n): f"sample answer for {n}" for n in range(5)}}


def plan() -> dict:
    def item(item_id, kind, weight, source):
        return {"id": item_id, "type": kind, "skill": item_id, "source": source, "req_id": None,
                "weight": weight, "horizon": "1m", "level_now": 1, "level_target": 3,
                "weekly_hours": 4, "tasks": ["practice"], "resources": [],
                "mock_checkpoints": [{"q_id": f"{item_id}-Q1", "prompt_seed": "seed", "rubric": rubric()}]}
    return {"version": 1, "plan_id": "sa-261217-p1", "job_id": "sa-261217", "created_at": "2026-12-17",
            "market": "uae", "domain": "banking",
            "items": [item("H1", "hard", 3, "must_have_gap"), item("H2", "hard", 3, "must_have_partial"),
                      item("S1", "soft", 2, "soft_skill")]}


def session(session_id, started_at, scores, kind="mock") -> dict:
    """scores: list of (item_id, score)."""
    return {"version": 1, "session_id": session_id, "plan_id": "sa-261217-p1", "job_id": "sa-261217",
            "kind": kind, "status": "graded", "started_at": started_at, "language": "en",
            "questions": [{"q_id": f"{item}-Q1", "item_id": item, "question": "q", "answer": "a",
                           "score": score, "quote": "a", "rationale": "r", "borderline": False}
                          for item, score in scores]}
