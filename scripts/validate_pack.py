#!/usr/bin/env python3
"""Check GJD market packs (markets/*.yaml) before they are merged.

  validate_pack.py [PACK.yaml ...]     (default: every pack in markets/)

A pack is plain data in a small YAML subset (top-level keys, block lists and
one level of nested keys). The check enforces the required keys and formats,
that no country is claimed by two packs, and that the text holds nothing the
injection scanner flags: a pack must never carry instructions for the model.
Exit code 1 if any pack fails.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import research  # noqa: E402
import scan_injection  # noqa: E402

MARKETS_DIR = Path(__file__).resolve().parent.parent / "markets"
REQUIRED_TOP = ["code", "name", "countries", "defaults", "salary_sources", "job_boards", "xray_sites",
                "jobspy_sites", "package", "negotiation", "webfetch_allowlist"]
REQUIRED_DEFAULTS = ["currency", "period", "basis", "mock_language"]
JOBSPY_SITES = {"linkedin", "indeed", "zip_recruiter", "glassdoor", "google", "bayt", "naukri", "bdjobs",
                "hellowork", "seek"}
DOMAIN_RE = re.compile(r"^(?=.{3,253}$)([a-z0-9-]+\.)+[a-z]{2,}$")
SITE_RE = re.compile(r"^([a-z0-9-]+\.)+[a-z]{2,}(/[A-Za-z0-9._~/-]*)?$")


def nested_scalar(text: str, block: str, key: str) -> str | None:
    inside = False
    for line in text.splitlines():
        if re.match(rf"^{re.escape(block)}\s*:\s*$", line):
            inside = True
            continue
        if inside:
            if re.match(r"^\S", line):
                return None
            m = re.match(rf"^\s+{re.escape(key)}\s*:\s*(.*?)\s*(#.*)?$", line)
            if m:
                v = m.group(1).strip().strip("'\"")
                return None if v.lower() in ("", "null", "~") else v
    return None


def top_keys(text: str) -> set[str]:
    return {m.group(1) for m in re.finditer(r"^([a-z_]+)\s*:", text, re.MULTILINE)}


def check_pack(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    errors = []
    keys = top_keys(text)
    for key in REQUIRED_TOP:
        if key not in keys:
            errors.append(f"missing top-level key '{key}'")

    code = research.yaml_scalar(text, "code")
    if code != path.stem:
        errors.append(f"code '{code}' must match the file name '{path.stem}'")
    countries = research.yaml_list(text, "countries")
    if path.stem != "generic" and not countries:
        errors.append("countries: list at least one ISO 3166-1 alpha-2 code")
    for c in countries:
        if not re.fullmatch(r"[A-Z]{2}", c):
            errors.append(f"countries: '{c}' is not an ISO alpha-2 code")

    currency = nested_scalar(text, "defaults", "currency")
    if path.stem != "generic" and not (currency and re.fullmatch(r"[A-Z]{3}", currency)):
        errors.append("defaults.currency: ISO 4217 code required, e.g. AED")
    for key in REQUIRED_DEFAULTS[1:]:
        if not nested_scalar(text, "defaults", key):
            errors.append(f"defaults.{key} is required")
    if nested_scalar(text, "defaults", "period") not in (None, "month", "year"):
        errors.append("defaults.period must be month or year")
    if nested_scalar(text, "defaults", "basis") not in (None, "gross", "net", "total_package"):
        errors.append("defaults.basis must be gross, net or total_package")
    lang = nested_scalar(text, "defaults", "mock_language")
    if lang and not re.fullmatch(r"[a-z]{2}", lang):
        errors.append("defaults.mock_language must be an ISO 639-1 code, e.g. en")

    if not re.search(r"^salary_sources:\s*\n(\s+- name: .+\n\s+url: https?://\S+\n?)+", text, re.MULTILINE):
        errors.append("salary_sources: list entries with 'name' and an https URL")
    for site in research.yaml_list(text, "xray_sites"):
        if not SITE_RE.match(site):
            errors.append(f"xray_sites: '{site}' should look like example.com or example.com/jobs")
    for site in research.yaml_list(text, "jobspy_sites"):
        if site not in JOBSPY_SITES:
            errors.append(f"jobspy_sites: '{site}' is not a JobSpy site ({', '.join(sorted(JOBSPY_SITES))})")
    for domain in research.yaml_list(text, "webfetch_allowlist"):
        if not DOMAIN_RE.match(domain):
            errors.append(f"webfetch_allowlist: '{domain}' must be a bare domain (no scheme or path)")
    days = research.yaml_scalar(text, "gratuity_days_per_year")
    if days is not None and not re.fullmatch(r"\d+(\.\d+)?", days):
        errors.append("gratuity_days_per_year must be a number")

    for flag in scan_injection.scan(text):
        errors.append(f"line {flag['line']}: text flagged as {flag['type']}: packs must hold data only")
    return errors


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    argv = sys.argv[1:] if argv is None else argv
    paths = [Path(p) for p in argv] or sorted(MARKETS_DIR.glob("*.yaml"))
    failed = 0
    owners: dict[str, str] = {}
    for path in sorted(MARKETS_DIR.glob("*.yaml")):
        for c in research.yaml_list(path.read_text(encoding="utf-8"), "countries"):
            if c in owners:
                print(f"FAIL: country {c} is claimed by both {owners[c]} and {path.name}")
                failed += 1
            owners[c] = path.name
    for path in paths:
        errors = check_pack(path)
        if errors:
            failed += 1
            print(f"FAIL {path.name}:")
            for e in errors:
                print(f"  - {e}")
        else:
            print(f"OK   {path.name}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
