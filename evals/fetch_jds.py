#!/usr/bin/env python3
"""Fetch real job descriptions for the JD x resume eval matrix.

Uses scripts/jobspy_scan.py, so it needs a Python with JobSpy installed (3.10+), for example the
venv /gjd:scan --setup-jobspy creates. The JDs go to evals/.data/jds/ (gitignored): they are
third-party text, kept out of the repo, and treated as untrusted like any JD.

Default searches match the two sample resumes (examples/resume.md, examples/resume-data-engineer.md).

Usage:
  python evals/fetch_jds.py --python <path to JobSpy venv python> [--n 10] [--min-chars 800]
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

EVALS = Path(__file__).resolve().parent
ROOT = EVALS.parent
OUT = EVALS / ".data" / "jds"

# (term, location, Indeed country) per resume
SEARCHES = [
    ("solution architect", "Dubai, United Arab Emirates", "united arab emirates"),
    ("data engineer", "Singapore", "singapore"),
    ("data engineer", "Ho Chi Minh City, Vietnam", "vietnam"),
]


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40] or "jd"


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--python", default=sys.executable, help="a Python that has JobSpy installed")
    ap.add_argument("--n", type=int, default=10, help="JDs to keep in total")
    ap.add_argument("--min-chars", type=int, default=800, help="skip postings shorter than this")
    ap.add_argument("--sites", nargs="+", default=["indeed", "linkedin"])
    args = ap.parse_args(argv)

    OUT.mkdir(parents=True, exist_ok=True)
    per_search = -(-args.n // len(SEARCHES))
    kept: list[dict] = []
    for term, location, country in SEARCHES:
        tmp = EVALS / ".data" / f"hits-{slug(term)}-{slug(location)}.json"
        cmd = [args.python, str(ROOT / "scripts" / "jobspy_scan.py"), "--term", term, "--location", location,
               "--country-indeed", country, "--sites", *args.sites, "--n", "15", "--out", str(tmp)]
        res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
        if res.returncode != 0:
            print(f"{term} / {location}: failed\n{res.stderr.strip()}", file=sys.stderr)
            continue
        hits = json.loads(tmp.read_text(encoding="utf-8"))["hits"]
        good = [h for h in hits if len(h.get("description") or "") >= args.min_chars]
        seen = set()
        picked = []
        for h in good:
            key = (str(h.get("company")).lower(), h["title"].lower())
            if key not in seen:
                seen.add(key)
                picked.append(h)
        kept += picked[:per_search]
        print(f"{term} / {location}: {len(hits)} hits, {len(good)} with a full description, kept {len(picked[:per_search])}")

    for h in kept[: args.n]:
        name = slug(f"{h.get('company') or 'company'}-{h['title']}")
        text = (f"# {h['title']}\n\n**{h.get('company') or 'Unknown company'}** · {h.get('location') or ''}\n\n"
                f"Source: {h['url']}\n\n{h['description'].strip()}\n")
        (OUT / f"{name}.md").write_text(text, encoding="utf-8")
    print(f"wrote {min(len(kept), args.n)} JDs to {OUT}")
    return 0 if kept else 1


if __name__ == "__main__":
    sys.exit(main())
