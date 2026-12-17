#!/usr/bin/env python3
"""Optional GJD scan source: JobSpy (https://github.com/speedyapply/JobSpy).

Runs with the Python of GJD's JobSpy virtualenv, not the system Python:
  <venv python> jobspy_scan.py --term "Solution Architect" [--term ...] --location Dubai
      [--country-indeed "united arab emirates"] [--sites indeed linkedin bayt google]
      [--hours 336] [--n 20] [--remote] --out FILE

Each site runs on its own, so one blocked site (LinkedIn often answers 429)
does not stop the others. Writes the same "hits" JSON as the other scan sources.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import date
from pathlib import Path

MAX_DESCRIPTION = 40000
PERIODS = {"yearly": "year", "monthly": "month", "hourly": "hour"}


def clean(value):
    """pandas gives NaN/NaT for missing values; turn every kind of 'missing' into None."""
    if value is None:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    if str(value) in ("nan", "NaT", "None", ""):
        return None
    return value


def to_hit(row: dict, site: str) -> dict:
    interval = clean(row.get("interval"))
    interval = getattr(interval, "value", interval)
    lo, hi, currency = clean(row.get("min_amount")), clean(row.get("max_amount")), clean(row.get("currency"))
    salary = None
    if (lo or hi) and PERIODS.get(str(interval)):
        salary = {"min": float(lo) if lo else None, "max": float(hi) if hi else None,
                  "currency": currency, "period": PERIODS[str(interval)]}
    posted = clean(row.get("date_posted"))
    description = clean(row.get("description"))
    return {
        "title": str(clean(row.get("title")) or "")[:200],
        "company": clean(row.get("company")),
        "location": clean(row.get("location")),
        "url": clean(row.get("job_url_direct")) or clean(row.get("job_url")),
        "site": site,
        "snippet": None,
        "description": str(description)[:MAX_DESCRIPTION] if description else None,
        "posted": str(posted)[:10] if posted else None,
        "remote": bool(clean(row.get("is_remote"))) if clean(row.get("is_remote")) is not None else None,
        "salary": salary,
    }


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--term", action="append", required=True)
    parser.add_argument("--location", required=True)
    parser.add_argument("--country-indeed")
    parser.add_argument("--sites", nargs="+", default=["indeed", "linkedin", "google"])
    parser.add_argument("--hours", type=int, default=336)
    parser.add_argument("--n", type=int, default=20, help="results wanted per site and term")
    parser.add_argument("--remote", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    try:
        from jobspy import scrape_jobs
    except ImportError:
        print("GJD: JobSpy is not installed in this Python. Run /gjd:scan --setup-jobspy", file=sys.stderr)
        return 1

    hits, notes = [], []
    for term in args.term[:3]:
        for site in args.sites:
            if site == "indeed" and not args.country_indeed:
                notes.append("indeed: skipped (no Indeed country for this market)")
                continue
            kwargs = dict(site_name=[site], search_term=term, location=args.location,
                          results_wanted=args.n, hours_old=args.hours, is_remote=args.remote, verbose=0)
            if site in ("indeed", "glassdoor"):
                kwargs["country_indeed"] = args.country_indeed
            if site == "google":
                kwargs["google_search_term"] = f"{term} jobs near {args.location} since last week"
            try:
                frame = scrape_jobs(**kwargs)
            except Exception as exc:  # JobSpy raises many kinds; one site must not stop the rest
                notes.append(f"{site} '{term}': failed ({type(exc).__name__}: {str(exc)[:120]})")
                continue
            rows = frame.to_dict("records") if frame is not None else []
            found = [to_hit(r, site) for r in rows]
            found = [h for h in found if h["title"] and h["url"]]
            notes.append(f"{site} '{term}': {len(found)} postings")
            hits += found

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({"source": "jobspy", "fetched_at": date.today().isoformat(),
                                    "notes": notes, "hits": hits}, ensure_ascii=False, indent=2, default=str)
                        + "\n", encoding="utf-8")
    print(json.dumps({"hits": len(hits), "notes": notes}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
