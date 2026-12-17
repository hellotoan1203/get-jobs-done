#!/usr/bin/env python3
"""GJD offer comparison.

  compare --offers OFFER_JSON [OFFER_JSON ...] --profile PROFILE_JSON [--market CODE]
          [--anchor N --floor N] [--fx FROM:TO:RATE ...]

Converts every component to the user's currency and to per-month amounts,
splits guaranteed from variable pay, computes the basic share and, where the
market pack defines it, end-of-service gratuity. Compares each offer with the
salary anchor and floor, and flags what is worth raising in a counter.
Prints JSON; never drafts a message to the employer.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import research  # noqa: E402

BASIC_IDS = {"basic", "base"}
LOW_BASIC_SHARE = 0.5
LONG_PROBATION_MONTHS = 6
LONG_NOTICE_DAYS = 90


class GjdError(Exception):
    pass


def load(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise GjdError(f"file not found: {path}")
    except json.JSONDecodeError as exc:
        raise GjdError(f"invalid JSON in {path}: {exc}")


def market_for(profile: dict, market: str | None, offer: dict) -> dict:
    markets = profile.get("markets") or []
    if market:
        for m in markets:
            if market.upper() == m.get("country") or market == m.get("code"):
                return m
    location = (offer.get("location") or "").lower()
    for m in markets:
        if location and any(part.strip().lower() in location for part in (m.get("location") or "").split(",") if part.strip()):
            return m
    return next((m for m in markets if m.get("primary")), markets[0] if markets else {"code": "generic"})


def rate(fx: list[dict], src: str, dst: str) -> float:
    if src == dst:
        return 1.0
    r = research._fx_rate(fx, src, dst)
    if r is None:
        raise GjdError(f"need an exchange rate {src}->{dst}: pass --fx {src}:{dst}:<rate>")
    return r


def summarize(offer: dict, profile: dict, market_code: str | None, fx_extra: list[dict]) -> dict:
    market = market_for(profile, market_code, offer)
    expect = research.salary_expectation(profile, market.get("country") or market.get("code"))
    target_ccy = expect.get("currency") or offer["currency"]
    fx = (offer.get("fx") or []) + fx_extra
    pack = market.get("code") or "generic"

    guaranteed = variable = one_time = basic = 0.0
    lines = []
    for c in offer["components"]:
        amount = c["amount"] * rate(fx, c.get("currency") or offer["currency"], target_ccy)
        if c["period"] == "one_time":
            one_time += amount
            monthly = 0.0
        else:
            monthly = amount / 12 if c["period"] == "year" else amount
            if c["guaranteed"]:
                guaranteed += monthly
            else:
                variable += monthly
        if c["id"] in BASIC_IDS and c["guaranteed"] and c["period"] != "one_time":
            basic += monthly
        lines.append({"id": c["id"], "label": c["label"], "monthly": round(monthly, 2),
                      "one_time": round(amount, 2) if c["period"] == "one_time" else None,
                      "guaranteed": c["guaranteed"]})

    gratuity_days = research.pack_scalar(pack, "gratuity_days_per_year")
    gratuity_monthly = basic * float(gratuity_days) / 365 if gratuity_days and basic else 0.0

    flags = []
    present = {c["id"] for c in offer["components"]}
    missing = [cid for cid in research.pack_list(pack, "offer_expected_components") if cid not in present]
    if missing:
        flags.append({"type": "missing_components", "detail": ", ".join(missing)})
    basic_share = basic / guaranteed if guaranteed else None
    if gratuity_days and basic_share is not None and basic_share < LOW_BASIC_SHARE:
        flags.append({"type": "low_basic_share", "detail": f"basic is {basic_share:.0%} of guaranteed pay; gratuity is computed on basic"})
    if variable:
        flags.append({"type": "variable_pay", "detail": f"{variable:,.0f}/month is not guaranteed"})
    terms = offer.get("terms") or {}
    if (terms.get("probation_months") or 0) > LONG_PROBATION_MONTHS:
        flags.append({"type": "long_probation", "detail": f"{terms['probation_months']} months"})
    if (terms.get("notice_days") or 0) > LONG_NOTICE_DAYS:
        flags.append({"type": "long_notice", "detail": f"{terms['notice_days']} days"})

    return {"offer_id": offer["offer_id"], "company": offer.get("company"), "role": offer.get("role"),
            "market": pack, "currency": target_ccy, "basis": expect.get("basis"),
            "guaranteed_monthly": round(guaranteed, 2), "variable_monthly": round(variable, 2),
            "one_time": round(one_time, 2), "basic_monthly": round(basic, 2),
            "basic_share": round(basic_share, 3) if basic_share is not None else None,
            "gratuity_monthly": round(gratuity_monthly, 2),
            "annual_guaranteed": round(guaranteed * 12, 2),
            "components": lines, "flags": flags, "deadline": offer.get("deadline"), "terms": terms}


def verdict(summary: dict, anchor: float | None, floor: float | None) -> dict:
    value = summary["guaranteed_monthly"]
    if anchor is None:
        return {"verdict": "no_anchor", "counter_target": None, "gap_to_anchor": None}
    if floor is not None and value < floor:
        v = "below_floor"
    elif value < anchor:
        v = "counter"
    else:
        v = "at_or_above_anchor"
    return {"verdict": v, "counter_target": anchor if v != "at_or_above_anchor" else None,
            "gap_to_anchor": round(anchor - value, 2),
            "gap_pct": round((anchor - value) / anchor * 100, 1) if anchor else None}


def cmd_compare(args) -> dict:
    profile = load(args.profile)
    fx_extra = []
    for item in args.fx or []:
        try:
            src, dst, r = item.split(":")
            fx_extra.append({"from": src.upper(), "to": dst.upper(), "rate": float(r)})
        except ValueError:
            raise GjdError(f"bad --fx {item!r}; use FROM:TO:RATE, e.g. USD:AED:3.6725")
    results = []
    for path in args.offers:
        s = summarize(load(path), profile, args.market, fx_extra)
        s.update(verdict(s, args.anchor, args.floor))
        results.append(s)
    currencies = {r["currency"] for r in results}
    if len(currencies) > 1:
        raise GjdError(f"offers resolve to different currencies {sorted(currencies)}; pass --market to compare in one")
    ranked = sorted(results, key=lambda r: -(r["guaranteed_monthly"] + r["gratuity_monthly"]))
    for i, r in enumerate(ranked, 1):
        r["rank"] = i
    return {"anchor": args.anchor, "floor": args.floor, "offers": ranked}


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):  # Windows consoles default to a legacy code page
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="GJD offer comparison")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("compare")
    p.add_argument("--offers", nargs="+", type=Path, required=True)
    p.add_argument("--profile", type=Path, required=True)
    p.add_argument("--market")
    p.add_argument("--anchor", type=float)
    p.add_argument("--floor", type=float)
    p.add_argument("--fx", nargs="*")
    p.set_defaults(func=cmd_compare)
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
