#!/usr/bin/env python3
"""GJD research helpers: salary merging, the 30-day cache and market-pack allowlists.

Subcommands:
  salary-merge --sources SOURCES_JSON --profile PROFILE_JSON --out SALARY_JSON
      Normalize each source to the profile's currency, period and basis, then
      merge percentiles (median across sources) and set the confidence:
      fewer than 2 usable sources -> low; P50s more than 25% apart -> low;
      2 sources -> medium; 3 or more -> high.
  cache-status FILE [--days 30]
      Whether a cached research file exists and is still fresh.
  allowlist [--markets uae,vn]
      Domains GJD researchers may fetch, from the market packs.

Every subcommand prints JSON. Errors go to stderr with exit code 1.
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from datetime import date, datetime, timezone
from pathlib import Path

MARKETS_DIR = Path(__file__).resolve().parent.parent / "markets"
if not MARKETS_DIR.is_dir():  # flat layouts keep the packs next to the scripts
    MARKETS_DIR = Path(__file__).resolve().parent
CACHE_DAYS = 30
MIN_SOURCES = 2
MAX_P50_SPREAD = 0.25
PERCENTILES = ("p25", "p50", "p75", "p90")
PERIOD_FACTOR = {("year", "month"): 1 / 12, ("month", "year"): 12.0}


class GjdError(Exception):
    pass


def load(path: Path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise GjdError(f"file not found: {path}")
    except json.JSONDecodeError as exc:
        raise GjdError(f"invalid JSON in {path}: {exc}")


def today() -> str:
    return date.today().isoformat()


# --- salary ------------------------------------------------------------------
def salary_expectation(profile: dict, market: str | None = None) -> dict:
    """The user's salary expectations for one market (country code or pack code).

    A market entry's own `salary` wins over the profile-level one."""
    if market:
        for m in profile.get("markets") or []:
            if market.upper() == (m.get("country") or "") or market == m.get("code"):
                if m.get("salary"):
                    return m["salary"]
                break
    return profile.get("salary") or {}


def _fx_rate(fx: list[dict], src: str, dst: str) -> float | None:
    for row in fx:
        if row.get("from") == src and row.get("to") == dst and isinstance(row.get("rate"), (int, float)):
            return float(row["rate"])
    for row in fx:  # accept the inverse quote too
        if row.get("from") == dst and row.get("to") == src and row.get("rate"):
            return 1.0 / float(row["rate"])
    return None


def normalize_source(source: dict, target: dict, fx: list[dict]) -> tuple[dict | None, str | None]:
    """Return ({p25..p90} in target units, None) or (None, reason it was skipped)."""
    name = source.get("name", "?")
    if source.get("basis") != target["basis"]:
        return None, (f"{name}: basis '{source.get('basis')}' differs from the profile's "
                      f"'{target['basis']}'; left out")
    period = source.get("period")
    if period not in ("month", "year"):
        return None, f"{name}: period '{period}' cannot be converted; left out"
    factor = 1.0 if period == target["period"] else PERIOD_FACTOR[(period, target["period"])]
    if source.get("currency") != target["currency"]:
        rate = _fx_rate(fx, source.get("currency"), target["currency"])
        if rate is None:
            return None, (f"{name}: no exchange rate {source.get('currency')}->{target['currency']}; "
                          "left out")
        factor *= rate

    values = {p: source.get(p) for p in PERCENTILES if isinstance(source.get(p), (int, float))}
    approx = False
    if not values and isinstance(source.get("min"), (int, float)) and isinstance(source.get("max"), (int, float)):
        # A posted range: treat its ends as P25/P75, its middle as P50.
        values = {"p25": source["min"], "p50": (source["min"] + source["max"]) / 2, "p75": source["max"]}
        approx = True
    if not values:
        return None, f"{name}: no usable numbers; left out"
    out = {p: round(v * factor, 2) for p, v in values.items()}
    return {"values": out, "approx": approx}, None


def merge_salary(research: dict, profile: dict, market: str | None = None) -> dict:
    expect = salary_expectation(profile, market)
    target = {k: expect.get(k) for k in ("currency", "period", "basis")}
    if not all(target.values()):
        raise GjdError("profile.json needs salary.currency, salary.period and salary.basis")

    fx = research.get("fx") or []
    notes, used = [], []
    for source in research.get("sources", []):
        normalized, reason = normalize_source(source, target, fx)
        if reason:
            notes.append(reason)
            continue
        if normalized["approx"]:
            notes.append(f"{source.get('name')}: posted range used as P25-P75 (approximate)")
        used.append((source, normalized["values"]))

    merged = {}
    for p in PERCENTILES:
        vals = [v[p] for _, v in used if p in v]
        merged[p] = round(statistics.median(vals), 2) if vals else None

    p50s = [v["p50"] for _, v in used if "p50" in v]
    if len(p50s) < MIN_SOURCES:
        confidence = "low"
        notes.append(f"only {len(p50s)} source(s) with a median; at least {MIN_SOURCES} are needed")
    elif (max(p50s) - min(p50s)) / min(p50s) > MAX_P50_SPREAD:
        confidence = "low"
        notes.append(f"source medians differ by more than {int(MAX_P50_SPREAD * 100)}% "
                     f"({min(p50s):,.0f}-{max(p50s):,.0f})")
    else:
        confidence = "medium" if len(p50s) == MIN_SOURCES else "high"

    known = [merged[p] for p in PERCENTILES if merged[p] is not None]
    if known != sorted(known):
        confidence = "low"
        notes.append("merged percentiles are not in order; sources disagree")
    if research.get("market") == "generic":
        confidence = "low"
        notes.append("no market pack for this location (generic): confidence is low")

    return {
        "currency": target["currency"], "period": target["period"], "basis": target["basis"],
        "level": research.get("level"),
        **merged,
        "sources": [{"name": s.get("name"), "url": s.get("url"), "date": s.get("date")} for s, _ in used],
        "confidence": confidence,
        "notes": notes,
    }


def cmd_salary_merge(args) -> dict:
    result = merge_salary(load(args.sources), load(args.profile), args.market)
    Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


# --- cache -------------------------------------------------------------------
def cache_status(path: Path, days: int = CACHE_DAYS, now: datetime | None = None) -> dict:
    path = Path(path)
    if not path.exists():
        return {"file": str(path), "exists": False, "fresh": False, "age_days": None}
    try:
        fetched = load(path).get("fetched_at") or ""
        stamp = datetime.fromisoformat(fetched[:10])
    except (GjdError, ValueError):
        return {"file": str(path), "exists": True, "fresh": False, "age_days": None}
    now = now or datetime.now(timezone.utc).replace(tzinfo=None)
    age = (now - stamp).days
    return {"file": str(path), "exists": True, "fresh": 0 <= age <= days, "age_days": age}


def cmd_cache_status(args) -> dict:
    return cache_status(args.file, args.days)


# --- allowlist ---------------------------------------------------------------
def yaml_list(text: str, key: str) -> list[str]:
    """Read a top-level `key:` block list of plain scalars from a market pack."""
    items, inside = [], False
    for line in text.splitlines():
        if re.match(rf"^{re.escape(key)}\s*:\s*$", line):
            inside = True
            continue
        if inside:
            if re.match(r"^\S", line):
                break
            m = re.match(r"^\s+-\s+([^\s#]+)", line)
            if m:
                items.append(m.group(1).strip("'\""))
    return items


def _unquote(value: str) -> str:
    value = re.sub(r"\s+#.*$", "", value).strip()
    return value[1:-1] if len(value) > 1 and value[0] == value[-1] and value[0] in "'\"" else value


def yaml_items(text: str, key: str) -> list[str]:
    """Like yaml_list, but keeps whole lines ("data engineer", sentences)."""
    items, inside = [], False
    for line in text.splitlines():
        if re.match(rf"^{re.escape(key)}\s*:\s*$", line):
            inside = True
            continue
        if inside:
            if re.match(r"^\S", line):
                break
            m = re.match(r"^\s+-\s+(.+?)\s*$", line)
            if m and not m.group(1).startswith("#"):
                items.append(_unquote(m.group(1)))
    return items


def yaml_dict_list(text: str, key: str) -> list[dict]:
    """Read a top-level `key:` list of flat mappings (`- a: 1` / `  b: x`)."""
    items, inside = [], False
    for line in text.splitlines():
        if re.match(rf"^{re.escape(key)}\s*:\s*$", line):
            inside = True
            continue
        if not inside:
            continue
        if re.match(r"^\S", line):
            break
        m = re.match(r"^\s+-\s+([a-z_]+)\s*:\s*(.*)$", line)
        if m:
            items.append({m.group(1): _unquote(m.group(2))})
            continue
        m = re.match(r"^\s+([a-z_]+)\s*:\s*(.*)$", line)
        if m and items:
            items[-1][m.group(1)] = _unquote(m.group(2))
    for item in items:
        for k, v in item.items():
            if re.fullmatch(r"\d+", v):
                item[k] = int(v)
            elif v in ("true", "false"):
                item[k] = v == "true"
    return items


def yaml_scalar(text: str, key: str) -> str | None:
    """Read a top-level `key: value` scalar from a market pack."""
    for line in text.splitlines():
        m = re.match(rf"^{re.escape(key)}\s*:\s*(.*?)\s*(#.*)?$", line)
        if m:
            value = m.group(1).strip().strip("'\"")
            return value if value and value.lower() not in ("null", "~") else None
    return None


def pack_text(code: str) -> str:
    path = MARKETS_DIR / f"{code}.yaml"
    return path.read_text(encoding="utf-8") if path.exists() else ""


def pack_list(code: str, key: str) -> list[str]:
    return yaml_list(pack_text(code), key)


def pack_scalar(code: str, key: str) -> str | None:
    return yaml_scalar(pack_text(code), key)


def allowlist(markets: list[str] | None = None) -> list[str]:
    codes = set(markets or []) | {"generic"}
    domains = set()
    for code in sorted(codes):
        pack = MARKETS_DIR / f"{code}.yaml"
        if pack.exists():
            domains.update(d.lower() for d in yaml_list(pack.read_text(encoding="utf-8"), "webfetch_allowlist"))
    return sorted(domains)


def host_allowed(url: str, domains: list[str]) -> bool:
    m = re.match(r"^https?://([^/:?#]+)", url or "", re.IGNORECASE)
    if not m:
        return False
    host = m.group(1).lower().rstrip(".")
    return any(host == d or host.endswith("." + d) for d in domains)


def cmd_allowlist(args) -> dict:
    markets = [m for m in (args.markets or "").split(",") if m]
    return {"markets": sorted(set(markets) | {"generic"}), "domains": allowlist(markets)}


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):  # Windows consoles default to a legacy code page
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="GJD research helpers")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("salary-merge")
    p.add_argument("--sources", type=Path, required=True)
    p.add_argument("--profile", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--market", help="country code (or pack code) whose salary expectations to use")
    p.set_defaults(func=cmd_salary_merge)

    p = sub.add_parser("cache-status")
    p.add_argument("file", type=Path)
    p.add_argument("--days", type=int, default=CACHE_DAYS)
    p.set_defaults(func=cmd_cache_status)

    p = sub.add_parser("allowlist")
    p.add_argument("--markets", help="comma-separated market codes")
    p.set_defaults(func=cmd_allowlist)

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
