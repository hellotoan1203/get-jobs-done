#!/usr/bin/env python3
"""Story bank (.gjd/stories.json): honesty check, matching and usage tracking.

  stories.py check --stories <stories.json> --resume <resume.md>
      Every evidence quote is verbatim in the resume. A story the user has not confirmed must be
      backed by the resume, and its numbers must appear there.
  stories.py match --stories <stories.json> --plan <plan.json>
      For each STAR checkpoint of the plan, the stories that fit best (competencies and skills).
  stories.py record --stories <stories.json> --session <session.json> [--write]
      After grading, add the session's story uses (questions with story_id) and update best_score.

Every subcommand prints JSON. Errors go to stderr with exit code 1.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tailor  # noqa: E402  (shared text normalisation and number extraction)

COMPETENCY_WORDS = {
    "leadership": ["lead", "led", "leader", "mentor", "team"],
    "ownership": ["own", "ownership", "responsib", "accountab", "initiative"],
    "conflict": ["conflict", "disagree", "pushback", "tension", "difficult"],
    "failure": ["fail", "mistake", "wrong", "setback", "learn from"],
    "influence": ["influence", "convince", "persuade", "stakeholder", "buy-in", "adopt"],
    "delivery": ["deliver", "deadline", "ship", "launch", "migrat", "release"],
    "ambiguity": ["ambigu", "unclear", "uncertain", "vague"],
    "customer": ["customer", "client", "user"],
    "teamwork": ["team", "collaborat", "cross-functional"],
    "learning": ["learn", "new technology", "picked up"],
    "innovation": ["innovat", "new idea", "improve", "automat"],
    "prioritization": ["priorit", "trade-off", "tradeoff", "focus"],
    "communication": ["present", "explain", "communicat", "executive"],
    "pressure": ["pressure", "incident", "outage", "urgent", "crisis"],
}


class GjdError(Exception):
    pass


def load(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise GjdError(f"file not found: {path}")
    except json.JSONDecodeError as exc:
        raise GjdError(f"invalid JSON in {path}: {exc}")


def check(stories: dict, resume: str) -> list[str]:
    body = tailor.norm(resume)
    resume_numbers = tailor.numbers(resume)
    problems, seen = [], set()
    for s in stories.get("stories", []):
        sid = s.get("id", "?")
        if sid in seen:
            problems.append(f"{sid}: duplicate id")
        seen.add(sid)
        refs = s.get("evidence_refs") or []
        for ref in refs:
            if tailor.norm(ref) not in body:
                problems.append(f"{sid}: evidence is not in the resume: {ref[:80]!r}")
        if s.get("confirmed_by_user"):
            continue
        if not refs:
            problems.append(f"{sid}: not confirmed by the user and no resume evidence; ask the user to confirm it")
            continue
        allowed = resume_numbers | set().union(*(tailor.numbers(r) for r in refs))
        text = " ".join(s.get(k, "") for k in ("situation", "task", "action", "result"))
        invented = sorted(n for n in tailor.numbers(text) if n not in allowed)
        if invented:
            problems.append(f"{sid}: numbers not in the resume ({', '.join(invented)}); ask the user to confirm them")
    return problems


def words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9+#.]+", (text or "").lower()))


def competencies_of(text: str) -> set[str]:
    low = (text or "").lower()
    return {c for c, keys in COMPETENCY_WORDS.items() if any(k in low for k in keys)}


def cmd_check(args) -> dict:
    stories = load(args.stories)
    problems = check(stories, Path(args.resume).read_text(encoding="utf-8"))
    if problems:
        raise GjdError("stories need fixing:\n  - " + "\n  - ".join(problems[:40]))
    covered = sorted({c for s in stories["stories"] for c in s["competencies"]})
    missing = sorted(set(COMPETENCY_WORDS) - set(covered))
    return {"ok": True, "stories": len(stories["stories"]), "competencies_covered": covered, "competencies_missing": missing}


def cmd_match(args) -> dict:
    stories = load(args.stories).get("stories", [])
    plan = load(args.plan)
    out = []
    for item in plan.get("items", []):
        for cp in item.get("mock_checkpoints", []):
            if not cp.get("star"):
                continue
            text = f"{item.get('skill', '')} {cp.get('prompt_seed', '')} {' '.join(cp.get('rubric', {}).get('criteria', []))}"
            want_c, want_w = competencies_of(text), words(text)
            ranked = []
            for s in stories:
                c = len(want_c & set(s.get("competencies", [])))
                w = len(want_w & words(" ".join(s.get("skills", [])) + " " + s.get("title", "")))
                if c or w:
                    ranked.append((c * 2 + w, s["id"], s.get("title")))
            ranked.sort(key=lambda r: (-r[0], r[1]))
            out.append({"item_id": item["id"], "q_id": cp["q_id"], "competencies": sorted(want_c),
                        "stories": [{"id": i, "title": t, "score": sc} for sc, i, t in ranked[:3]]})
    unmatched = [m["q_id"] for m in out if not m["stories"]]
    return {"checkpoints": out, "without_story": unmatched}


def cmd_record(args) -> dict:
    doc = load(args.stories)
    session = load(args.session)
    by_id = {s["id"]: s for s in doc.get("stories", [])}
    recorded = []
    for q in session.get("questions", []):
        sid = q.get("story_id")
        if not sid or sid not in by_id or q.get("score") is None:
            continue
        s = by_id[sid]
        uses = [u for u in s.get("used", []) if not (u["session_id"] == session["session_id"] and u["q_id"] == q["q_id"])]
        uses.append({"session_id": session["session_id"], "q_id": q["q_id"], "score": q["score"], "kind": session.get("kind", "mock")})
        s["used"] = uses[-20:]
        scores = [u["score"] for u in s["used"] if u.get("score") is not None]
        s["best_score"] = max(scores) if scores else None
        recorded.append({"story": sid, "q_id": q["q_id"], "score": q["score"]})
    if args.write and recorded:
        doc["updated_at"] = date.today().isoformat()
        Path(args.stories).write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"recorded": recorded}


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("check"); p.add_argument("--stories", type=Path, required=True)
    p.add_argument("--resume", type=Path, required=True); p.set_defaults(func=cmd_check)
    p = sub.add_parser("match"); p.add_argument("--stories", type=Path, required=True)
    p.add_argument("--plan", type=Path, required=True); p.set_defaults(func=cmd_match)
    p = sub.add_parser("record"); p.add_argument("--stories", type=Path, required=True)
    p.add_argument("--session", type=Path, required=True); p.add_argument("--write", action="store_true")
    p.set_defaults(func=cmd_record)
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
