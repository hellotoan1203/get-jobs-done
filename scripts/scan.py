#!/usr/bin/env python3
"""GJD job scan: search queries, Greenhouse/Lever public APIs, merge and rank, JD hand-off.

Subcommands:
  queries --profile P [--market CODE] [--role TEXT ...] [--remote]
      Search terms, location and Google X-ray queries for the job-scout subagent.
  ats --hits FILE [FILE ...] --profile P [--market CODE] [--role TEXT ...] [--remote] --out FILE
      Read Greenhouse / Lever boards found in the hits (and listed in the pack)
      through their public APIs; keep postings that match the role and location.
  merge --inputs FILE [FILE ...] --profile P [--market CODE] --seen SEEN --out SCAN [--days N]
      Dedupe across sources, drop old postings, mark ones seen before,
      rank by a rough match with the profile and number them.
  list --scan SCAN [--top N]
      Compact list without descriptions (what the user sees).
  jd --scan SCAN --n N --jobs-dir DIR      or      jd --url URL --jobs-dir DIR
      Write a posting to DIR/<job-id>/jd.raw.md and jd.flags.json without the
      raw text passing through the model. Prints the job-id and the flags.
  jobspy-python --data DIR
      Path of the JobSpy virtualenv's Python, if JobSpy is installed there.

Every subcommand prints JSON. Errors go to stderr with exit code 1.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import research  # noqa: E402
import scan_injection  # noqa: E402

USER_AGENT = "gjd-scan/0.1"
HTTP_TIMEOUT = 25
MAX_BOARDS = 15
MAX_QUERIES = 12
MAX_DESCRIPTION = 40000
LEVELS = ["intern", "junior", "mid", "senior", "lead", "principal", "manager", "director", "executive"]
TITLE_LEVEL_WORDS = {
    "intern": "intern", "graduate": "junior", "junior": "junior", "associate": "junior",
    "senior": "senior", "sr": "senior", "lead": "lead", "staff": "lead", "principal": "principal",
    "head": "director", "director": "director", "vp": "executive", "chief": "executive",
    "manager": "manager",
}
STOPWORDS = {"and", "or", "of", "the", "a", "an", "for", "in", "at", "to", "with", "&", "-", "/"}
WEIGHTS = {"role": 0.45, "skills": 0.35, "seniority": 0.10, "location": 0.10}


class GjdError(Exception):
    pass


def load(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise GjdError(f"file not found: {path}")
    except json.JSONDecodeError as exc:
        raise GjdError(f"invalid JSON in {path}: {exc}")


def dump(path, data) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def tokens(text: str | None) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9+#.]+", (text or "").lower()) if t not in STOPWORDS]


def norm(text: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", "", (text or "").lower())


def slug(text: str, limit: int = 30) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return (s[:limit].rstrip("-") or "job")


# --- profile and market -------------------------------------------------------
def pick_market(profile: dict, code: str | None) -> dict:
    markets = profile.get("markets") or []
    if not markets:
        raise GjdError("profile.json has no markets; run /gjd:profile markets")
    if code:
        for m in markets:
            if m.get("code") == code or (m.get("country") or "").lower() == code.lower():
                return m
        raise GjdError(f"market '{code}' is not in the profile; add it with /gjd:profile markets")
    return next((m for m in markets if m.get("primary")), markets[0])


def search_terms(profile: dict, roles: list[str] | None) -> list[str]:
    terms = [r for r in (roles or []) if r.strip()] or list(profile.get("roles") or [])[:3]
    if not terms and profile.get("headline"):
        terms = [profile["headline"].split(",")[0]]
    seen, out = set(), []
    for t in terms:
        if norm(t) not in seen:
            seen.add(norm(t))
            out.append(t.strip())
    if not out:
        raise GjdError("no role to search for: pass --role or add roles to the profile")
    return out[:3]


def location_parts(market: dict) -> dict:
    location = market.get("location") or ""
    parts = [p.strip() for p in location.split(",") if p.strip()]
    pack = market.get("code") or "generic"
    pack_name = research.pack_scalar(pack, "name")
    country_name = parts[-1] if len(parts) > 1 else (pack_name if pack != "generic" else (parts[0] if parts else ""))
    return {"location": location, "city": parts[0] if parts else "", "country_name": country_name or "",
            "country": market.get("country"), "pack": pack}


def cmd_queries(args) -> dict:
    profile = load(args.profile)
    market = pick_market(profile, args.market)
    loc = location_parts(market)
    terms = search_terms(profile, args.role)
    sites = research.pack_list(loc["pack"], "xray_sites") + research.pack_list("generic", "xray_sites")
    sites = list(dict.fromkeys(sites))
    place = "remote" if args.remote else (loc["city"] or loc["country_name"])
    queries = []
    for site in sites:
        for term in terms:
            queries.append(f'site:{site} "{term}"' + (f' "{place}"' if place else ""))
    # Interleave so every site gets a query before any site gets a second one.
    by_term = [queries[i::len(terms)] for i in range(len(terms))]
    ordered = [q for group in zip(*by_term) for q in group] if len(terms) > 1 else queries
    return {"market": loc["pack"], "country": loc["country"], "location": loc["location"],
            "terms": terms, "remote": bool(args.remote), "queries": ordered[:MAX_QUERIES]}


# --- HTTP and HTML -------------------------------------------------------------
def http_json(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as resp:
        return json.load(resp)


def html_to_text(raw: str | None) -> str:
    text = raw or ""
    if "&lt;" in text and "<" not in text:  # Greenhouse sends its HTML escaped
        text = html.unescape(text)
    text = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", text)
    text = re.sub(r"(?i)<\s*br\s*/?>", "\n", text)
    text = re.sub(r"(?i)<\s*li[^>]*>", "\n- ", text)
    text = re.sub(r"(?i)</\s*(p|div|h[1-6]|li|ul|ol|tr)\s*>", "\n", text)
    text = html.unescape(re.sub(r"<[^>]+>", " ", text))  # decode entities only once tags are gone
    text = re.sub(r"[ \t\r\f\v\xa0]+", " ", text)
    text = re.sub(r"\n\s*\n\s*", "\n\n", text)
    return text.strip()


# Hidden-text tricks live in the HTML itself, so scan the raw HTML too.
def html_flags(raw: str | None) -> list[dict]:
    return scan_injection.scan(html.unescape(html.unescape(raw or "")))


# --- ATS (Greenhouse, Lever) ----------------------------------------------------
GH_RE = re.compile(r"https?://(?:boards|job-boards)(?:\.eu)?\.greenhouse\.io/(?:embed/job_board\?for=)?([A-Za-z0-9_-]+)(?:/jobs/(\d+))?", re.I)
LV_RE = re.compile(r"https?://jobs\.(?:eu\.)?lever\.co/([A-Za-z0-9_.-]+)(?:/([0-9a-f-]{36}))?", re.I)


def board_refs(urls: list[str], extra: list[str]) -> list[tuple[str, str]]:
    refs = []
    for url in urls:
        m = GH_RE.match(url or "")
        if m and m.group(1).lower() not in ("embed",):
            refs.append(("greenhouse", m.group(1)))
        m = LV_RE.match(url or "")
        if m:
            refs.append(("lever", m.group(1)))
    for item in extra:  # pack entries like "greenhouse:examplebank"
        kind, _, token = item.partition(":")
        if kind in ("greenhouse", "lever") and token:
            refs.append((kind, token))
    return list(dict.fromkeys(refs))[:MAX_BOARDS]


def greenhouse_hits(token: str) -> list[dict]:
    data = http_json(f"https://boards-api.greenhouse.io/v1/boards/{urllib.parse.quote(token)}/jobs?content=true")
    out = []
    for j in data.get("jobs", []):
        out.append({"title": j.get("title") or "", "company": j.get("company_name") or token,
                    "location": (j.get("location") or {}).get("name"), "url": j.get("absolute_url"),
                    "site": "greenhouse", "snippet": None,
                    "description": html_to_text(j.get("content"))[:MAX_DESCRIPTION],
                    "posted": (j.get("first_published") or j.get("updated_at") or "")[:10] or None,
                    "remote": None, "salary": None, "_raw_html": j.get("content")})
    return out


def lever_text(p: dict) -> str:
    parts = [p.get("openingPlain") or "", p.get("descriptionPlain") or ""]
    for lst in p.get("lists") or []:
        parts.append(f"{lst.get('text', '')}\n{html_to_text(lst.get('content'))}")
    parts.append(p.get("additionalPlain") or "")
    return "\n\n".join(x.strip() for x in parts if x and x.strip())


def lever_hits(company: str) -> list[dict]:
    data = http_json(f"https://api.lever.co/v0/postings/{urllib.parse.quote(company)}?mode=json")
    out = []
    for p in data if isinstance(data, list) else []:
        created = p.get("createdAt")
        posted = datetime.fromtimestamp(created / 1000, timezone.utc).date().isoformat() if isinstance(created, (int, float)) else None
        cats = p.get("categories") or {}
        out.append({"title": p.get("text") or "", "company": company, "location": cats.get("location"),
                    "url": p.get("hostedUrl"), "site": "lever", "snippet": None,
                    "description": lever_text(p)[:MAX_DESCRIPTION], "posted": posted,
                    "remote": (p.get("workplaceType") == "remote") if p.get("workplaceType") else None,
                    "salary": None, "_raw_html": "".join((l.get("content") or "") for l in p.get("lists") or [])})
    return out


def role_match(title: str, terms: list[str]) -> float:
    title_tokens = set(tokens(title))
    best = 0.0
    for term in terms:
        tt = set(tokens(term))
        if tt:
            best = max(best, len(tt & title_tokens) / len(tt))
    return best


def location_match(location: str | None, remote: bool | None, loc: dict, want_remote: bool) -> bool:
    if want_remote:
        return bool(remote) or "remote" in (location or "").lower()
    text = norm(location)
    if not text:
        return True  # unknown location: keep, the user can judge
    keys = [norm(loc.get("city")), norm(loc.get("country_name")), norm(loc.get("country"))]
    return any(k in text for k in keys if len(k) > 2)


def cmd_ats(args) -> dict:
    profile = load(args.profile)
    market = pick_market(profile, args.market)
    loc = location_parts(market)
    terms = search_terms(profile, args.role)
    urls = []
    for path in args.hits:
        if Path(path).exists():
            urls += [h.get("url") for h in load(path).get("hits", [])]
    refs = board_refs(urls, research.pack_list(loc["pack"], "ats_boards"))
    hits, notes = [], []
    for kind, token in refs:
        try:
            postings = greenhouse_hits(token) if kind == "greenhouse" else lever_hits(token)
        except (urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
            notes.append(f"{kind}:{token}: {exc}")
            continue
        kept = [p for p in postings
                if role_match(p["title"], terms) >= 0.5 and location_match(p["location"], p["remote"], loc, args.remote)]
        notes.append(f"{kind}:{token}: {len(kept)} of {len(postings)} postings match")
        hits += kept
    for h in hits:
        flags = html_flags(h.pop("_raw_html", None))
        if flags:
            h["html_flags"] = sorted({f["type"] for f in flags})
    doc = {"source": "ats", "fetched_at": date.today().isoformat(), "notes": notes, "hits": hits}
    dump(args.out, doc)
    return {"boards": len(refs), "hits": len(hits), "notes": notes}


# --- merge and rank --------------------------------------------------------------
# Click and campaign trackers added by Facebook, Google, Microsoft, Mailchimp, etc.
TRACKING_PARAMS = {"fbclid", "gclid", "gbraid", "wbraid", "dclid", "msclkid", "igshid", "yclid",
                   "twclid", "ttclid", "li_fat_id", "mc_cid", "mc_eid", "_ga", "_gl", "ref_src"}


def is_tracking_param(key: str) -> bool:
    key = key.lower()
    return key.startswith("utm_") or key in TRACKING_PARAMS


def canonical_url(url: str | None) -> str | None:
    """Drop tracking parameters; return None for anything but an http(s) link."""
    if not url:
        return None
    try:
        parts = urllib.parse.urlsplit(url.strip())
    except ValueError:
        return None
    if parts.scheme.lower() not in ("http", "https") or not parts.netloc or any(c in url for c in '<>"`\r\n'):
        return None
    query = [(k, v) for k, v in urllib.parse.parse_qsl(parts.query) if not is_tracking_param(k)]
    # Spaces and parentheses would break a Markdown link [title](url).
    path = parts.path.rstrip("/").replace(" ", "%20").replace("(", "%28").replace(")", "%29")
    return urllib.parse.urlunsplit((parts.scheme.lower(), parts.netloc.lower(), path,
                                    urllib.parse.urlencode(query), ""))


def job_key(hit: dict) -> str:
    city = (hit.get("location") or "").split(",")[0]
    return f"{norm(hit.get('company'))}|{norm(hit.get('title'))}|{norm(city)}"


def title_level(title: str) -> str | None:
    for t in tokens(title):
        if t in TITLE_LEVEL_WORDS:
            return TITLE_LEVEL_WORDS[t]
    return None


def rank(hit: dict, profile: dict, terms: list[str], loc: dict, want_remote: bool) -> tuple[int, list[str]]:
    notes = []
    role = role_match(hit.get("title") or "", terms + list(profile.get("roles") or []))
    text = " ".join(filter(None, [hit.get("title"), hit.get("snippet"), hit.get("description")])).lower()
    skills = sorted(profile.get("skills") or [], key=lambda s: -(s.get("level") or 0))[:15]
    found = [s["name"] for s in skills if s.get("name") and re.search(
        rf"(?<![a-z0-9]){re.escape(s['name'].lower())}(?![a-z0-9])", text)]
    skill = min(1.0, len(found) / 5)
    if found:
        notes.append("skills: " + ", ".join(found[:6]))
    level = title_level(hit.get("title") or "")
    if level is None or profile.get("level") not in LEVELS:
        seniority = 0.5
    else:
        gap = abs(LEVELS.index(level) - LEVELS.index(profile["level"]))
        seniority = 1.0 if gap == 0 else 0.5 if gap == 1 else 0.0
        if gap > 1:
            notes.append(f"level looks like {level}")
    location = 1.0 if location_match(hit.get("location"), hit.get("remote"), loc, want_remote) else 0.0
    if not location:
        notes.append("outside the target location")
    if not hit.get("description"):
        notes.append("snippet only: rough score")
    score = (WEIGHTS["role"] * role + WEIGHTS["skills"] * skill
             + WEIGHTS["seniority"] * seniority + WEIGHTS["location"] * location)
    return round(score * 100), notes


def cmd_merge(args) -> dict:
    profile = load(args.profile)
    market = pick_market(profile, args.market)
    loc = location_parts(market)
    terms = search_terms(profile, args.role)
    today = date.today()
    cutoff = (today - timedelta(days=args.days)).isoformat() if args.days else None

    merged: dict[str, dict] = {}
    by_url: dict[str, str] = {}
    notes, counts = [], {}
    for path in args.inputs:
        if not Path(path).exists():
            continue
        doc = load(path)
        source = doc.get("source", Path(path).stem)
        notes += [f"{source}: {n}" for n in doc.get("notes", [])]
        for hit in doc.get("hits", []):
            if not hit.get("title") or not hit.get("url"):
                continue
            if cutoff and hit.get("posted") and hit["posted"][:10] < cutoff:
                continue
            url = canonical_url(hit["url"])
            if url is None:
                notes.append(f"{source}: skipped a hit with an unsafe or invalid link")
                continue
            counts[source] = counts.get(source, 0) + 1
            key = by_url.get(url) or job_key(hit)
            entry = merged.get(key)
            if entry is None:
                entry = merged[key] = {**hit, "url": url, "sources": [], "sites": [], "html_flags": []}
            else:
                for field in ("company", "location", "snippet", "posted", "remote", "salary"):
                    if not entry.get(field) and hit.get(field):
                        entry[field] = hit[field]
                if hit.get("description") and len(hit["description"]) > len(entry.get("description") or ""):
                    entry["description"], entry["url"] = hit["description"], url
            by_url[url] = key
            if source not in entry["sources"]:
                entry["sources"].append(source)
            if hit.get("site") and hit["site"] not in entry["sites"]:
                entry["sites"].append(hit["site"])
            entry["html_flags"] = sorted(set(entry["html_flags"]) | set(hit.get("html_flags") or []))

    seen_path = Path(args.seen)
    seen = load(seen_path) if seen_path.exists() else {"version": 1, "jobs": {}}
    jobs = []
    for key, e in merged.items():
        match, match_notes = rank(e, profile, terms, loc, args.remote)
        text = "\n".join(filter(None, [e.get("title"), e.get("snippet"), e.get("description")]))
        flags = sorted({f["type"] for f in scan_injection.scan(text)} | set(e.get("html_flags") or []))
        record = seen["jobs"].get(key)
        jobs.append({
            "key": key, "title": e["title"][:200], "company": (e.get("company") or None),
            "location": e.get("location"), "url": e["url"], "sites": e["sites"], "sources": e["sources"],
            "posted": (e.get("posted") or None), "remote": e.get("remote"), "salary": e.get("salary"),
            "match_pct": match, "match_notes": match_notes, "new": record is None,
            "first_seen": record["first_seen"] if record else today.isoformat(),
            "injection_flags": flags, "has_description": bool(e.get("description")),
            "description": (e.get("description") or None), "snippet": (e.get("snippet") or None)[:500] if e.get("snippet") else None,
            "job_id": record.get("job_id") if record else None,
        })
        seen["jobs"][key] = {**(record or {"first_seen": today.isoformat()}),
                             "last_seen": today.isoformat(), "title": e["title"][:200],
                             "company": e.get("company"), "url": e["url"]}
    jobs.sort(key=lambda j: j["posted"] or "0000", reverse=True)       # newest first...
    jobs.sort(key=lambda j: (-j["match_pct"], not j["new"]))           # ...within best match, new first
    for n, job in enumerate(jobs, 1):
        job["n"] = n

    stem = Path(args.out).stem
    scan_id = stem if re.fullmatch(r"\d{6}-\d{4}", stem) else datetime.now().strftime("%y%m%d-%H%M")
    scan = {"version": 1, "scan_id": scan_id, "created_at": datetime.now().isoformat(timespec="seconds"),
            "params": {"market": loc["pack"], "country": loc["country"], "location": loc["location"],
                       "terms": terms, "days": args.days, "remote": bool(args.remote),
                       "inputs": [Path(p).name for p in args.inputs if Path(p).exists()]},
            "stats": {"raw": counts, "unique": len(jobs), "new": sum(j["new"] for j in jobs)},
            "notes": notes, "jobs": jobs}
    dump(args.out, scan)
    dump(seen_path, seen)
    return {"scan": str(args.out), **scan["stats"], "notes": notes,
            "jobs": [compact(j) for j in jobs[:args.top]]}


def compact(job: dict) -> dict:
    keep = ("n", "title", "company", "location", "posted", "remote", "salary", "match_pct", "match_notes",
            "new", "sites", "has_description", "injection_flags", "job_id", "url")
    return {k: job.get(k) for k in keep}


def cmd_list(args) -> dict:
    scan = load(args.scan)
    return {"scan_id": scan["scan_id"], "params": scan["params"], "stats": scan["stats"],
            "jobs": [compact(j) for j in scan["jobs"][:args.top]]}


# --- JD hand-off ---------------------------------------------------------------
def fetch_posting(url: str) -> dict:
    m = GH_RE.match(url)
    if m and m.group(2):
        j = http_json(f"https://boards-api.greenhouse.io/v1/boards/{m.group(1)}/jobs/{m.group(2)}")
        return {"title": j.get("title"), "company": j.get("company_name") or m.group(1),
                "location": (j.get("location") or {}).get("name"), "url": j.get("absolute_url") or url,
                "description": html_to_text(j.get("content")), "raw_html": j.get("content")}
    m = LV_RE.match(url)
    if m and m.group(2):
        p = http_json(f"https://api.lever.co/v0/postings/{m.group(1)}/{m.group(2)}")
        return {"title": p.get("text"), "company": m.group(1),
                "location": (p.get("categories") or {}).get("location"), "url": p.get("hostedUrl") or url,
                "description": lever_text(p),
                "raw_html": "".join((l.get("content") or "") for l in p.get("lists") or [])}
    raise GjdError("only Greenhouse and Lever posting URLs can be fetched; ask the user to paste the JD")


def unique_job_id(jobs_dir: Path, title: str) -> str:
    base = f"{slug(title)}-{date.today().strftime('%y%m%d')}"
    job_id, i = base, 2
    while (jobs_dir / job_id).exists():
        job_id, i = f"{base}-{i}", i + 1
    return job_id


def write_jd(jobs_dir: Path, posting: dict, source: dict) -> dict:
    if not posting.get("description"):
        raise GjdError("this posting has no description; open the link and paste the JD into /gjd:analyze")
    job_id = unique_job_id(jobs_dir, posting.get("title") or "job")
    job_dir = jobs_dir / job_id
    job_dir.mkdir(parents=True)
    header = "\n".join(f"{k}: {v}" for k, v in (("Title", posting.get("title")), ("Company", posting.get("company")),
                                              ("Location", posting.get("location")), ("URL", posting.get("url"))) if v)
    text = f"{header}\n\n{posting['description'][:MAX_DESCRIPTION]}\n"
    (job_dir / "jd.raw.md").write_text(text, encoding="utf-8")
    flags = scan_injection.scan(text) + html_flags(posting.get("raw_html"))
    flags = list({(f["type"], f["excerpt"]): f for f in flags}.values())
    dump(job_dir / "jd.flags.json", {"version": 1, "source": "jd.raw.md",
                                     "scanned_at": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
                                     "flags": [{"type": f["type"], "line": f["line"], "excerpt": f["excerpt"][:200]}
                                               for f in flags]})
    return {"job_id": job_id, "job_dir": str(job_dir), "title": posting.get("title"),
            "company": posting.get("company"), "url": posting.get("url"), "source": source,
            "chars": len(text), "flags": [f"line {f['line']}: {f['type']}" for f in flags]}


def cmd_jd(args) -> dict:
    jobs_dir = Path(args.jobs_dir)
    if args.url:
        posting = fetch_posting(args.url)
        return write_jd(jobs_dir, posting, {"type": "url", "ref": args.url})
    if not args.scan or args.n is None:
        raise GjdError("give --scan and --n, or --url")
    scan = load(args.scan)
    job = next((j for j in scan["jobs"] if j["n"] == args.n), None)
    if job is None:
        raise GjdError(f"scan {scan['scan_id']} has no job number {args.n}")
    if job.get("job_id") and (jobs_dir / job["job_id"]).exists():
        return {"job_id": job["job_id"], "job_dir": str(jobs_dir / job["job_id"]), "existing": True,
                "title": job["title"], "company": job.get("company"), "url": job["url"]}
    posting = dict(job)
    if not posting.get("description"):
        try:
            posting = {**posting, **fetch_posting(job["url"])}
        except (GjdError, urllib.error.URLError, TimeoutError, ValueError) as exc:
            raise GjdError(f"job {args.n} has only a search snippet and could not be fetched ({exc}). "
                           f"Open {job['url']} and paste the JD into /gjd:analyze")
    result = write_jd(jobs_dir, posting, {"type": "scan", "ref": f"{scan['scan_id']}#{args.n}"})
    job["job_id"] = result["job_id"]
    dump(args.scan, scan)
    seen_path = Path(args.scan).resolve().parent.parent / "seen-jobs.json"
    if seen_path.exists():
        seen = load(seen_path)
        if job["key"] in seen.get("jobs", {}):
            seen["jobs"][job["key"]]["job_id"] = result["job_id"]
            dump(seen_path, seen)
    return result


def cmd_jobspy_python(args) -> dict:
    venv = Path(args.data) / "jobspy-venv"
    for candidate in (venv / "Scripts" / "python.exe", venv / "bin" / "python"):
        if candidate.exists():
            return {"installed": True, "python": str(candidate), "venv": str(venv)}
    return {"installed": False, "python": None, "venv": str(venv)}


def latest_scan(directory: Path) -> Path:
    scans = sorted(p for p in Path(directory).glob("*.json"))
    if not scans:
        raise GjdError("no scans yet; run /gjd:scan")
    return scans[-1]


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):  # Windows consoles default to a legacy code page
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="GJD job scan")
    sub = parser.add_subparsers(dest="cmd", required=True)

    def common(p):
        p.add_argument("--profile", type=Path, required=True)
        p.add_argument("--market")
        p.add_argument("--role", action="append", help="search term; repeat for several")
        p.add_argument("--remote", action="store_true")

    p = sub.add_parser("queries"); common(p); p.set_defaults(func=cmd_queries)

    p = sub.add_parser("ats"); common(p)
    p.add_argument("--hits", nargs="+", type=Path, default=[])
    p.add_argument("--out", type=Path, required=True)
    p.set_defaults(func=cmd_ats)

    p = sub.add_parser("merge"); common(p)
    p.add_argument("--inputs", nargs="+", type=Path, required=True)
    p.add_argument("--seen", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--days", type=int, default=14)
    p.add_argument("--top", type=int, default=30)
    p.set_defaults(func=cmd_merge)

    p = sub.add_parser("list")
    p.add_argument("--scan", type=Path, help="scan file; default: the latest in --scans-dir")
    p.add_argument("--scans-dir", type=Path, default=Path(".gjd/scans"))
    p.add_argument("--top", type=int, default=30)
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("jd")
    p.add_argument("--scan", type=Path, help="scan file; default: the latest in --scans-dir")
    p.add_argument("--scans-dir", type=Path, default=Path(".gjd/scans"))
    p.add_argument("--n", type=int)
    p.add_argument("--url")
    p.add_argument("--jobs-dir", type=Path, required=True)
    p.set_defaults(func=cmd_jd)

    p = sub.add_parser("jobspy-python")
    p.add_argument("--data", type=Path, required=True)
    p.set_defaults(func=cmd_jobspy_python)

    args = parser.parse_args(argv)
    try:
        if args.cmd in ("list", "jd") and not args.scan and not getattr(args, "url", None):
            args.scan = latest_scan(args.scans_dir)
        result = args.func(args)
    except GjdError as exc:
        print(f"GJD: {exc}", file=sys.stderr)
        return 1
    except urllib.error.URLError as exc:
        print(f"GJD: network error: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
