#!/usr/bin/env python3
"""GJD multi-job plans (/gjd:plan --all).

Subcommands:
  gaps --jobs-dir DIR [--job ID ...]
      Missing and partial requirements of every analyzed job (or the given ones).
  rank --plan PLAN_JSON --jobs-dir DIR [--write]
      Check that each item's req_refs point at real gaps, set `frequency`
      (how many jobs need the item) and `weight` (3 if any job lists it as a
      must-have), and order items: horizon, then frequency, then weight.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HORIZON_ORDER = {"1m": 0, "3m": 1, "open": 2}


class GjdError(Exception):
    pass


def load(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise GjdError(f"file not found: {path}")
    except json.JSONDecodeError as exc:
        raise GjdError(f"invalid JSON in {path}: {exc}")


def job_gaps(jobs_dir: Path, only: list[str] | None = None) -> dict[str, dict]:
    """{job_id: {title, gaps: {req_id: {kind, status, text}}}} for jobs with a scored fit."""
    out = {}
    for job_dir in sorted(p for p in Path(jobs_dir).iterdir() if p.is_dir()):
        if only and job_dir.name not in only:
            continue
        fit_path, jd_path = job_dir / "fit.json", job_dir / "jd.extracted.json"
        if not fit_path.exists() or not jd_path.exists():
            continue
        fit, jd = load(fit_path), load(jd_path)
        texts = {r["id"]: r["text"] for r in jd.get("must_have", []) + jd.get("nice_to_have", [])}
        gaps = {i["req_id"]: {"kind": i["kind"], "status": i["status"], "text": texts.get(i["req_id"], "")}
                for i in fit.get("items", []) if i.get("status") in ("missing", "partial")}
        out[job_dir.name] = {"title": jd.get("title"), "company": jd.get("company"), "domain": jd.get("domain"),
                             "fit_pct": (fit.get("score") or {}).get("pct"), "gaps": gaps}
    missing = sorted(set(only or []) - set(out))
    if missing:
        raise GjdError(f"no analyzed fit for: {', '.join(missing)}; run /gjd:analyze first")
    return out


def cmd_gaps(args) -> dict:
    jobs = job_gaps(args.jobs_dir, args.job)
    return {"jobs": len(jobs), "by_job": jobs}


def cmd_rank(args) -> dict:
    plan = load(args.plan)
    jobs = job_gaps(args.jobs_dir, plan.get("job_ids") or None)
    problems = []
    for item in plan.get("items", []):
        refs = item.get("req_refs") or []
        kinds, job_ids = set(), set()
        for ref in refs:
            gap = jobs.get(ref["job_id"], {}).get("gaps", {}).get(ref["req_id"])
            if gap is None:
                problems.append(f"{item['id']}: {ref['job_id']}/{ref['req_id']} is not a missing or partial requirement")
                continue
            kinds.add(gap["kind"])
            job_ids.add(ref["job_id"])
        item["frequency"] = len(job_ids)
        if refs:
            item["weight"] = 3 if "must" in kinds else 2
    if problems:
        raise GjdError("req_refs do not match the analyzed jobs:\n  - " + "\n  - ".join(problems[:30]))
    plan["items"].sort(key=lambda i: (HORIZON_ORDER.get(i.get("horizon"), 9), -i.get("frequency", 0), -i.get("weight", 0)))
    covered = {(r["job_id"], r["req_id"]) for i in plan["items"] for r in i.get("req_refs") or []}
    uncovered = [f"{j}/{r}" for j, data in jobs.items() for r, g in data["gaps"].items()
                 if g["kind"] == "must" and (j, r) not in covered]
    if args.write:
        Path(args.plan).write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"plan_id": plan.get("plan_id"), "jobs": sorted(jobs),
            "items": [{"id": i["id"], "skill": i["skill"], "horizon": i["horizon"], "frequency": i.get("frequency"),
                       "weight": i["weight"]} for i in plan["items"]],
            "uncovered_must_haves": uncovered}


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):  # Windows consoles default to a legacy code page
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="GJD multi-job plans")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("gaps"); p.add_argument("--jobs-dir", type=Path, required=True)
    p.add_argument("--job", action="append"); p.set_defaults(func=cmd_gaps)
    p = sub.add_parser("rank"); p.add_argument("--plan", type=Path, required=True)
    p.add_argument("--jobs-dir", type=Path, required=True); p.add_argument("--write", action="store_true")
    p.set_defaults(func=cmd_rank)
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
