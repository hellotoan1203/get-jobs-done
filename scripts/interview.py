#!/usr/bin/env python3
"""Interview packs and rounds for /gjd:plan and /gjd:mock.

  interview.py pick --role-family "<jd role_family>" --title "<jd title>" --domain "<jd domain>" [--industry "<company industry>"]
      The best role pack (interview/roles/) and domain pack (interview/domains/), by keyword match.
      When nothing matches, the generic pack of that kind (with "fallback": true).

  interview.py rounds --market <code> [--role <role pack code>] [--jd jd.extracted.json] [--company company.json] [--questions questions.json]
      The interview rounds to prepare for, from the most specific source available:
        1. the process the JD states (jd.extracted.json interview_process)
        2. the process candidates reported for the company (company.json interview_process)
        3. the market pack's typical rounds (interview_rounds)
      Only the round type and a short name come from the JD or the web; interviewer, focus and
      duration come from the market pack. Rounds already done for real (questions.json) are marked.
      With --role, a market's typical process is fitted to the role: rounds the role does not have
      (coding for a sales role) are dropped, and the role's own round types (a sales presentation,
      an accounting test) are added before the final rounds.

Every subcommand prints JSON. Errors go to stderr with exit code 1.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import research  # noqa: E402
import scan_injection  # noqa: E402

INTERVIEW_DIR = Path(__file__).resolve().parent.parent / "interview"
if not INTERVIEW_DIR.is_dir():  # flat layouts keep packs next to the scripts
    INTERVIEW_DIR = Path(__file__).resolve().parent
ROUND_TYPES = ["recruiter_screen", "assessment", "coding", "technical", "system_design", "case_study", "take_home",
               "presentation", "behavioral", "hiring_manager", "culture_fit", "panel", "executive", "hr_final"]
GENERAL_ROUNDS = {"recruiter_screen", "behavioral", "hiring_manager", "culture_fit", "panel", "executive", "hr_final"}
ROLE_ROUNDS = ["assessment", "technical", "case_study", "presentation", "take_home", "coding", "system_design"]
DEFAULTS = {  # used when the market pack has no round of that type
    "recruiter_screen": ("Recruiter", "background, motivation, salary expectation", 30),
    "assessment": ("Online test", "aptitude, skills or coding test (for accounting, often an Excel or accounting test)", 60),
    "coding": ("Engineer", "coding problems, thinking aloud", 60),
    "technical": ("Engineer or team lead", "technical depth in the role's skills", 60),
    "system_design": ("Senior engineer or architect", "design at scale, trade-offs", 60),
    "case_study": ("Team member or manager", "a business or technical case from the role's daily work", 60),
    "take_home": ("Team", "walkthrough of a take-home task", 60),
    "presentation": ("Panel", "presenting a solution or a role-play (for sales, a pitch to a customer), then questions", 60),
    "behavioral": ("Manager or panel", "past situations, STAR with results", 45),
    "hiring_manager": ("Hiring manager", "fit, scope, past impact", 45),
    "culture_fit": ("Future teammates", "collaboration and values", 45),
    "panel": ("Panel", "mixed technical and behavioral questions", 60),
    "executive": ("Executive or director", "motivation, long-term fit", 45),
    "hr_final": ("HR", "expectations, logistics, offer", 30),
}
MAX_NAME = 60


class GjdError(Exception):
    pass


def load(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise GjdError(f"file not found: {path}")
    except json.JSONDecodeError as exc:
        raise GjdError(f"invalid JSON in {path}: {exc}")


def packs(kind: str) -> list[Path]:
    folder = INTERVIEW_DIR / f"{kind}s"
    if folder.is_dir():
        return sorted(folder.glob("*.yaml"))
    return sorted(INTERVIEW_DIR.glob(f"{kind}-*.yaml"))  # flat layout: role-<code>.yaml, domain-<code>.yaml


def best_pack(kind: str, text: str) -> dict | None:
    text = " " + re.sub(r"\s+", " ", (text or "").lower()) + " "
    best, generic = None, None
    for path in packs(kind):
        body = path.read_text(encoding="utf-8")
        if research.yaml_scalar(body, "code") == "generic":
            generic = {"code": "generic", "name": research.yaml_scalar(body, "name"), "path": str(path),
                       "score": 0, "matched": [], "fallback": True}
            continue
        hits = [k for k in research.yaml_items(body, "matches")
                if re.search(r"(?<![a-z0-9])" + re.escape(k.lower()) + r"(?![a-z0-9])", text)]
        # longer keywords are more specific ("data engineer" beats "engineer")
        score = sum(len(k.split()) for k in hits)
        if hits and (best is None or score > best["score"]):
            best = {"code": research.yaml_scalar(body, "code"), "name": research.yaml_scalar(body, "name"),
                    "path": str(path), "score": score, "matched": hits}
    return best or generic


def cmd_pick(args) -> dict:
    return {"role": best_pack("role", f"{args.role_family or ''} {args.title or ''}"),
            "domain": best_pack("domain", f"{args.domain or ''} {args.industry or ''}")}


def market_rounds(code: str) -> list[dict]:
    for c in (code, "generic"):
        rounds = [r for r in research.yaml_dict_list(research.pack_text(c), "interview_rounds") if r.get("type") in ROUND_TYPES]
        if rounds:
            return rounds
    return []


def role_emphasis(role: str | None) -> list[str]:
    if not role:
        return []
    for path in packs("role"):
        body = path.read_text(encoding="utf-8")
        if research.yaml_scalar(body, "code") == role:
            return [r for r in research.yaml_list(body, "rounds_emphasis") if r in ROUND_TYPES]
    return []


def fit_to_role(rounds: list[dict], emphasis: list[str]) -> list[dict]:
    """Drop role-specific rounds the role does not have; add the ones it has, before the final rounds."""
    if not emphasis:
        return rounds
    kept = [r for r in rounds if r["type"] in GENERAL_ROUNDS or r["type"] in emphasis]
    present = {r["type"] for r in kept}
    role_rounds = [t for t in emphasis if t in ROLE_ROUNDS]
    # add the role's own rounds only when the market process kept none of them (e.g. sales in a coding-heavy market)
    extra = [] if present & set(role_rounds) else role_rounds
    finals = [i for i, r in enumerate(kept) if r["type"] in ("hiring_manager", "executive", "panel", "hr_final")]
    at = finals[0] if finals else len(kept)
    added = []
    for t in extra:
        who, focus, mins = DEFAULTS[t]
        added.append({"type": t, "name": t.replace("_", " ").capitalize(), "interviewer": who, "focus": focus,
                      "duration_min": mins, "optional": False})
    return kept[:at] + added + kept[at:]


STOP = {"interview", "round", "call", "with", "the", "and", "or", "for", "first", "second", "third", "online", "stage"}


def keywords(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]+", (text or "").lower()) if len(w) > 2 and w not in STOP}


def clean_name(name, fallback: str) -> str:
    name = re.sub(r"\s+", " ", str(name or "")).strip()[:MAX_NAME]
    if not name or scan_injection.scan(name):
        return fallback
    return name


def from_source(steps: list, market: list[dict]) -> list[dict]:
    by_type = {}
    for r in market:
        by_type.setdefault(r["type"], r)
    out = []
    for step in steps:
        kind = step.get("type") if isinstance(step, dict) else None
        if kind not in ROUND_TYPES:
            continue
        base = by_type.get(kind)
        who, focus, mins = (base["interviewer"], base["focus"], base.get("duration_min", 45)) if base else DEFAULTS[kind]
        out.append({"type": kind, "name": clean_name(step.get("name"), base["name"] if base else kind.replace("_", " ").capitalize()),
                    "interviewer": who, "focus": focus, "duration_min": mins, "optional": False})
    return out


def cmd_rounds(args) -> dict:
    market = market_rounds(args.market)
    source = "market"
    rounds = fit_to_role([dict(r, optional=bool(r.get("optional"))) for r in market], role_emphasis(getattr(args, "role", None)))
    notes = []
    if args.company and Path(args.company).exists():
        process = (load(args.company).get("interview_process") or {})
        reported = from_source(process.get("rounds") or [], market)
        if reported:
            source, rounds = "company_reports", reported
            notes.append(f"process reported by candidates ({process.get('reports') or 'unknown number of'} reports, {process.get('url', 'no url')})")
    if args.jd and Path(args.jd).exists():
        stated = from_source(load(args.jd).get("interview_process") or [], market)
        if stated:
            source, rounds = "jd", stated
            notes.append("process stated in the job description")
    if not rounds:
        source, rounds = "default", from_source([{"type": t} for t in ("recruiter_screen", "technical", "hiring_manager")], [])
    done = []
    if args.questions and Path(args.questions).exists():
        done = [r.get("round", "") for r in load(args.questions).get("rounds", [])]
    for i, r in enumerate(rounds, 1):
        r["id"] = f"R{i}"
        r["source"] = source if source != "default" else "market"
        r["done_for_real"] = False
    for real in done:  # each real round marks the first matching round not yet marked
        said = keywords(real)
        for r in rounds:
            if not r["done_for_real"] and said & (keywords(r["name"]) | keywords(r["type"].replace("_", " "))):
                r["done_for_real"] = True
                break
    if source == "market":
        notes.append(f"typical process for the market '{args.market}'; ask the recruiter for the real one")
    return {"source": source, "rounds": rounds, "notes": notes}


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pick")
    p.add_argument("--role-family"); p.add_argument("--title"); p.add_argument("--domain"); p.add_argument("--industry")
    p.set_defaults(func=cmd_pick)
    p = sub.add_parser("rounds")
    p.add_argument("--market", required=True); p.add_argument("--role"); p.add_argument("--jd", type=Path)
    p.add_argument("--company", type=Path); p.add_argument("--questions", type=Path)
    p.set_defaults(func=cmd_rounds)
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
