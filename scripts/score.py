#!/usr/bin/env python3
"""GJD's deterministic arithmetic, so the model never does sums in its head.

Subcommands:
  fit FIT_JSON [--write]
      Fit % from must-have / nice-to-have statuses and the action it implies.
  apply-grades --session SESSION_JSON --grades GRADES_JSON
      Merge a grader's output into a mock session, checking every quote.
  progress --plan PLAN_JSON --sessions DIR [--write]
      Recompute each plan item's attempts, last score and status.
  anchor --profile PROFILE_JSON --plan PLAN_JSON --sessions DIR
         [--salary SALARY_JSON] [--window N] [--write SESSION_JSON]
      Salary anchor from the latest graded session(s).

Every subcommand prints JSON on stdout. Errors go to stderr with exit code 1.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from research import salary_expectation  # noqa: E402

# --- Fit -------------------------------------------------------------------
MUST_POINTS = {"match": 3.0, "partial": 1.5, "missing": 0.0}
NICE_POINTS = {"match": 1.0, "partial": 0.5, "missing": 0.0}
APPLY_NOW_PCT = 75.0
APPLY_AFTER_1M_PCT = 50.0

# --- Anchor ----------------------------------------------------------------
PASS_SCORE = 3          # 3-4 pass, 2 partial, 0-1 fail
REAL_INTERVIEW_WEIGHT = 1.5   # a real interview counts 1.5x a mock
P40_POSITION = 40


class GjdError(Exception):
    pass


def load(path: Path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise GjdError(f"file not found: {path}")
    except json.JSONDecodeError as exc:
        raise GjdError(f"invalid JSON in {path}: {exc}")


def dump(path: Path, data) -> None:
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# --- fit -------------------------------------------------------------------
def fit_score(fit: dict) -> dict:
    points = maximum = 0.0
    counts = {"must": {"match": 0, "partial": 0, "missing": 0},
              "nice": {"match": 0, "partial": 0, "missing": 0}}
    for item in fit.get("items", []):
        kind, status = item.get("kind"), item.get("status")
        table = MUST_POINTS if kind == "must" else NICE_POINTS if kind == "nice" else None
        if table is None or status not in table:
            raise GjdError(f"fit item {item.get('req_id')!r}: bad kind/status {kind!r}/{status!r}")
        points += table[status]
        maximum += table["match"]
        counts[kind][status] += 1
    pct = round(100.0 * points / maximum, 1) if maximum else 0.0
    if pct >= APPLY_NOW_PCT:
        recommendation = "apply_now"
    elif pct >= APPLY_AFTER_1M_PCT:
        recommendation = "apply_after_1m"
    else:
        recommendation = "consider_3m"
    return {"points": points, "max": maximum, "pct": pct,
            "recommendation": recommendation, "counts": counts}


def cmd_fit(args) -> dict:
    fit = load(args.fit)
    result = fit_score(fit)
    if args.write:
        fit["score"] = {k: result[k] for k in ("points", "max", "pct")}
        fit["recommendation"] = result["recommendation"]
        dump(args.fit, fit)
    return result


# --- sessions ----------------------------------------------------------------
def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip().casefold()


def _answer_text(question: dict) -> str:
    parts = [question.get("answer") or ""]
    parts += [f.get("answer") or "" for f in question.get("follow_ups", [])]
    return " ".join(parts)


def cmd_apply_grades(args) -> dict:
    session = load(args.session)
    grading = load(args.grades)
    if grading.get("session_id") != session.get("session_id"):
        raise GjdError("grades belong to a different session")
    by_id = {q["q_id"]: q for q in session.get("questions", [])}
    problems = []
    for g in grading.get("grades", []):
        q = by_id.get(g.get("q_id"))
        if q is None:
            problems.append(f"{g.get('q_id')}: no such question in the session")
            continue
        score = g.get("score")
        if not isinstance(score, int) or not 0 <= score <= 4:
            problems.append(f"{g['q_id']}: score must be an integer 0-4")
            continue
        quote = g.get("quote") or ""
        if quote and _norm(quote) not in _norm(_answer_text(q)):
            problems.append(f"{g['q_id']}: quote is not in the user's answer: {quote[:80]!r}")
            continue
        first = g.get("first_pass") or []
        if g.get("borderline") and first and score > min(first):
            problems.append(f"{g['q_id']}: borderline answers keep the lower score ({min(first)})")
            continue
        q.update({"score": score, "quote": quote or None,
                  "rationale": g.get("rationale"), "borderline": bool(g.get("borderline"))})
        if g.get("story_id"):
            q["story_id"] = g["story_id"]
    if problems:
        raise GjdError("grades rejected:\n  - " + "\n  - ".join(problems))
    answered = [q for q in session["questions"] if (q.get("answer") or "").strip()]
    ungraded = [q["q_id"] for q in answered if q.get("score") is None]
    if ungraded:
        raise GjdError(f"answered but ungraded: {', '.join(ungraded)}")
    session["status"] = "graded"
    dump(args.session, session)
    return {"session_id": session["session_id"], "graded": len(answered)}


def load_sessions(directory: Path) -> list[dict]:
    directory = Path(directory)
    if not directory.exists():
        return []
    sessions = []
    for path in sorted(directory.glob("*.json")):
        if path.name.endswith(".grades.json"):
            continue
        data = load(path)
        if data.get("status") == "graded":
            sessions.append(data)
    sessions.sort(key=lambda s: (s.get("started_at") or "", s.get("session_id") or ""))
    return sessions


def _graded_questions(session: dict):
    for q in session.get("questions", []):
        if isinstance(q.get("score"), int):
            yield q


def cmd_progress(args) -> dict:
    plan = load(args.plan)
    sessions = load_sessions(args.sessions)
    history: dict[str, list[int]] = {}
    for s in sessions:
        for q in _graded_questions(s):
            history.setdefault(q.get("item_id"), []).append(q["score"])
    summary = []
    for item in plan.get("items", []):
        scores = history.get(item["id"], [])
        if not scores:
            status = "not_started"
        elif scores[-1] >= PASS_SCORE:
            status = "passing"
        else:
            status = "needs_work"
        item["progress"] = {"attempts": len(scores),
                            "last_score": scores[-1] if scores else None,
                            "best_score": max(scores) if scores else None,
                            "status": status}
        summary.append({"id": item["id"], **item["progress"]})
    if args.write:
        dump(args.plan, plan)
    return {"plan_id": plan.get("plan_id"), "items": summary}


# --- anchor ------------------------------------------------------------------
def percentile(salary: dict | None, p: int) -> float | None:
    """Linear interpolation across the known P25/P50/P75/P90 points."""
    if not salary:
        return None
    known = sorted((q, float(salary[f"p{q}"])) for q in (25, 50, 75, 90)
                   if isinstance(salary.get(f"p{q}"), (int, float)))
    for q, v in known:
        if q == p:
            return v
    for (q1, v1), (q2, v2) in zip(known, known[1:]):
        if q1 < p < q2:
            return v1 + (v2 - v1) * (p - q1) / (q2 - q1)
    return None


def bounds(profile: dict, salary: dict | None, market: str | None = None) -> dict:
    expect = salary_expectation(profile, market)
    target, minimum = expect.get("target"), expect.get("min")
    notes = []
    if salary:
        for key in ("currency", "period", "basis"):
            if expect.get(key) and salary.get(key) and expect[key] != salary[key]:
                raise GjdError(f"salary.json {key} '{salary[key]}' differs from the profile's "
                               f"'{expect[key]}'; normalize one of them first")
    p40, p75, p90 = (percentile(salary, p) for p in (P40_POSITION, 75, 90))

    ceiling_candidates = [v for v in (p75, target) if isinstance(v, (int, float))]
    if not ceiling_candidates:
        raise GjdError("need market P75 (salary.json) or a salary target in profile.json")
    ceiling = float(max(ceiling_candidates))
    if p90 is not None and ceiling > p90:
        ceiling = p90
        notes.append("ceiling capped at P90")

    floor_candidates = [v for v in (minimum, p40) if isinstance(v, (int, float))]
    floor = float(max(floor_candidates)) if floor_candidates else 0.0
    if not floor_candidates:
        notes.append("no floor: set salary.min in the profile to get a walk-away number")
    if floor > ceiling:
        notes.append("floor is above ceiling; ceiling raised to floor")
        ceiling = floor

    confidence = (salary or {}).get("confidence") or "low"
    if not salary:
        notes.append("no market data: ceiling and floor come from the user's own numbers")
    return {"ceiling": ceiling, "floor": floor, "currency": expect.get("currency"),
            "period": expect.get("period"), "basis": expect.get("basis"),
            "confidence": confidence, "notes": notes}


def question_deduction(score: int, weight: float) -> float:
    """Percent off the ceiling for one answer: fail = weight %, partial = half."""
    if score >= PASS_SCORE:
        return 0.0
    if score == 2:
        return weight / 2.0
    return float(weight)


def deductions(plan: dict, sessions: list[dict], window: int) -> dict:
    weights = {item["id"]: float(item.get("weight", 2)) for item in plan.get("items", [])}
    recent = sessions[-window:] if window > 0 else []
    # An item whose latest attempt in the window passed clears its older deductions.
    latest: dict[str, int] = {}
    for s in recent:
        for q in _graded_questions(s):
            latest[q.get("item_id")] = q["score"]
    cleared = {item for item, score in latest.items() if score >= PASS_SCORE}

    per_session, lines = [], []
    for s in recent:
        multiplier = REAL_INTERVIEW_WEIGHT if s.get("kind") == "real" else 1.0
        total = 0.0
        for q in _graded_questions(s):
            item = q.get("item_id")
            pct = question_deduction(q["score"], weights.get(item, 2.0))
            if pct and item in cleared:
                lines.append({"session_id": s["session_id"], "q_id": q["q_id"], "item_id": item,
                              "score": q["score"], "pct": 0.0, "note": "cleared by a later pass"})
                continue
            pct *= multiplier
            total += pct
            if pct:
                lines.append({"session_id": s["session_id"], "q_id": q["q_id"], "item_id": item,
                              "score": q["score"], "pct": round(pct, 2)})
        per_session.append({"session_id": s["session_id"], "kind": s.get("kind", "mock"),
                            "pct": round(total, 2)})
    mean = sum(p["pct"] for p in per_session) / len(per_session) if per_session else 0.0
    return {"total_pct": round(mean, 2), "sessions": per_session, "lines": lines}


def round_amount(value: float) -> float:
    """Round to a negotiable figure: 35,530 -> 35,500; 45,320,000 -> 45,500,000."""
    if value <= 0:
        return 0.0
    step = 5 * 10 ** max(int(math.floor(math.log10(value))) - 2, 0)
    return float(round(value / step) * step)


def compute_anchor(profile: dict, plan: dict, sessions: list[dict], salary: dict | None,
                   window: int, market: str | None = None) -> dict:
    b = bounds(profile, salary, market)
    d = deductions(plan, sessions, window)
    raw = b["ceiling"] * (1 - d["total_pct"] / 100.0)
    anchor = max(b["floor"], min(b["ceiling"], round_amount(raw)))
    headroom = (b["ceiling"] - b["floor"]) / b["ceiling"] * 100 if b["ceiling"] else 0.0
    return {**b, "deduction_pct": d["total_pct"], "raw": round(raw, 2), "anchor": anchor,
            "hit_floor": raw <= b["floor"], "headroom_pct": round(headroom, 1),
            "window": window, "breakdown": d}


def cmd_anchor(args) -> dict:
    profile, plan = load(args.profile), load(args.plan)
    salary = load(args.salary) if args.salary and Path(args.salary).exists() else None
    sessions = load_sessions(args.sessions)
    market = args.market or plan.get("country")
    result = compute_anchor(profile, plan, sessions, salary, args.window, market)
    if len(sessions) > 1:
        prev = compute_anchor(profile, plan, sessions[:-1], salary, args.window, market)
        result["previous_anchor"] = prev["anchor"]
    else:
        result["previous_anchor"] = None
    if args.write:
        session = load(args.write)
        session["anchor"] = {k: result[k] for k in (
            "anchor", "ceiling", "floor", "currency", "period", "basis", "deduction_pct",
            "hit_floor", "confidence", "previous_anchor")}
        dump(args.write, session)
    return result


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):  # Windows consoles default to a legacy code page
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="GJD deterministic scoring")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("fit")
    p.add_argument("fit", type=Path)
    p.add_argument("--write", action="store_true")
    p.set_defaults(func=cmd_fit)

    p = sub.add_parser("apply-grades")
    p.add_argument("--session", type=Path, required=True)
    p.add_argument("--grades", type=Path, required=True)
    p.set_defaults(func=cmd_apply_grades)

    p = sub.add_parser("progress")
    p.add_argument("--plan", type=Path, required=True)
    p.add_argument("--sessions", type=Path, required=True)
    p.add_argument("--write", action="store_true")
    p.set_defaults(func=cmd_progress)

    p = sub.add_parser("anchor")
    p.add_argument("--profile", type=Path, required=True)
    p.add_argument("--plan", type=Path, required=True)
    p.add_argument("--sessions", type=Path, required=True)
    p.add_argument("--salary", type=Path)
    p.add_argument("--window", type=int, default=1, help="graded sessions to average (1-3)")
    p.add_argument("--write", type=Path, help="store the result in this session file")
    p.add_argument("--market", help="country code; default: the plan's country")
    p.set_defaults(func=cmd_anchor)

    args = parser.parse_args(argv)
    try:
        result = args.func(args)
    except GjdError as exc:
        print(f"GJD: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
