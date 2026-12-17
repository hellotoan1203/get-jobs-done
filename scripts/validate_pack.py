#!/usr/bin/env python3
"""Check GJD market packs (markets/*.yaml) and interview packs (interview/*/*.yaml) before they are merged.

  validate_pack.py [PACK.yaml ...]     (default: every pack in markets/ and interview/)

A pack is plain data in a small YAML subset (top-level keys, block lists and
one level of nested keys). Only two kinds of problem fail a pack:
  - things GJD's scripts cannot work with (wrong code, bad country or currency
    codes, a country claimed by two packs, bad period/basis values), and
  - text the injection scanner flags: a pack must never carry instructions for the model.
Everything else (missing optional sections, odd formats) is a warning: GJD falls
back to the generic pack for what is missing. Exit code 1 only on errors.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import research  # noqa: E402
import scan_injection  # noqa: E402

MARKETS_DIR = Path(__file__).resolve().parent.parent / "markets"
INTERVIEW_DIR = Path(__file__).resolve().parent.parent / "interview"
REQUIRED_TOP = ["code", "name", "countries", "defaults"]
RECOMMENDED_TOP = ["salary_sources", "job_boards", "xray_sites", "jobspy_sites", "package", "negotiation",
                   "webfetch_allowlist", "interview_culture", "interview_rounds", "interview_tips"]
ROUND_TYPES = {"recruiter_screen", "assessment", "coding", "technical", "system_design", "case_study", "take_home",
               "presentation", "behavioral", "hiring_manager", "culture_fit", "panel", "executive", "hr_final"}
INTERVIEW_LISTS = ["matches", "probes", "question_seeds", "pitfalls", "tips"]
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


def check_market(path: Path) -> tuple[list[str], list[str]]:
    """(errors, warnings) for a market pack."""
    text = path.read_text(encoding="utf-8")
    errors, warnings = [], []
    keys = top_keys(text)
    for key in REQUIRED_TOP:
        if key not in keys:
            errors.append(f"missing top-level key '{key}'")
    missing = [k for k in RECOMMENDED_TOP if k not in keys]
    if missing:
        warnings.append(f"no {', '.join(missing)}: GJD uses the generic pack for these")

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
    if nested_scalar(text, "defaults", "period") not in (None, "month", "year"):
        errors.append("defaults.period must be month or year")
    if nested_scalar(text, "defaults", "basis") not in (None, "gross", "net", "total_package"):
        errors.append("defaults.basis must be gross, net or total_package")
    for key in ("period", "basis", "mock_language"):
        if not nested_scalar(text, "defaults", key):
            warnings.append(f"defaults.{key} is not set; GJD will ask the user or use the generic default")
    lang = nested_scalar(text, "defaults", "mock_language")
    if lang and not re.fullmatch(r"[a-z]{2}", lang):
        warnings.append("defaults.mock_language should be an ISO 639-1 code, e.g. en")
    days = research.yaml_scalar(text, "gratuity_days_per_year")
    if days is not None and not re.fullmatch(r"\d+(\.\d+)?", days):
        errors.append("gratuity_days_per_year must be a number")

    if "salary_sources" in keys and not re.search(r"^salary_sources:\s*\n(\s+- name: .+\n\s+url: https?://\S+\n?)+", text, re.MULTILINE):
        warnings.append("salary_sources: entries usually have 'name' and an https URL")
    for site in research.yaml_list(text, "xray_sites"):
        if not SITE_RE.match(site):
            warnings.append(f"xray_sites: '{site}' should look like example.com or example.com/jobs")
    for site in research.yaml_list(text, "jobspy_sites"):
        if site not in JOBSPY_SITES:
            warnings.append(f"jobspy_sites: '{site}' is not a known JobSpy site; scan will skip it")
    for domain in research.yaml_list(text, "webfetch_allowlist"):
        if not DOMAIN_RE.match(domain):
            warnings.append(f"webfetch_allowlist: '{domain}' is not a bare domain, so it will never match")
    for i, r in enumerate(research.yaml_dict_list(text, "interview_rounds"), 1):
        if r.get("type") not in ROUND_TYPES:
            warnings.append(f"interview_rounds {i}: type '{r.get('type')}' is unknown, so the round is skipped")
    warnings += plain_scalar_warnings(text)
    errors += injection_errors(text)
    return errors, warnings


def injection_errors(text: str) -> list[str]:
    return [f"line {f['line']}: text flagged as {f['type']}: packs must hold data only" for f in scan_injection.scan(text)]


def plain_scalar_warnings(text: str) -> list[str]:
    """A ': ' inside a list item turns it into a mapping for standard YAML parsers (GJD's own reader is fine)."""
    return [f"line {n}: list item contains ': '; quote it if you want standard YAML tools to read it"
            for n, line in enumerate(text.splitlines(), 1)
            if re.match(r"^\s+-\s+[^'\"#][^#]*:\s", line) and not re.match(r"^\s+-\s+[a-z_]+:\s", line)]


def check_interview(path: Path) -> tuple[list[str], list[str]]:
    """(errors, warnings) for an interview pack."""
    text = path.read_text(encoding="utf-8")
    errors, warnings = [], []
    code = research.yaml_scalar(text, "code")
    if code != path.stem:
        errors.append(f"code '{code}' must match the file name '{path.stem}'")
    kind = research.yaml_scalar(text, "kind")
    if kind not in ("role", "domain") or path.parent.name != f"{kind}s":
        errors.append(f"kind must be role or domain and match the folder (interview/{path.parent.name}/)")
    if not research.yaml_scalar(text, "name"):
        warnings.append("name is not set")
    for key in INTERVIEW_LISTS:
        if key == "matches" and path.stem == "generic":
            continue
        if not research.yaml_items(text, key):
            warnings.append(f"{key} is empty" + (": the pack will never be picked" if key == "matches" else ""))
    for r in research.yaml_list(text, "rounds_emphasis"):
        if r not in ROUND_TYPES:
            warnings.append(f"rounds_emphasis: '{r}' is not a known round type")
    warnings += plain_scalar_warnings(text)
    errors += injection_errors(text)
    return errors, warnings


def is_interview_pack(path: Path) -> bool:
    return path.resolve().parent.parent == INTERVIEW_DIR.resolve()


def check_pack(path: Path) -> list[str]:
    """Errors only (what fails a pack)."""
    return (check_interview(path) if is_interview_pack(path) else check_market(path))[0]


def check_interview_pack(path: Path) -> list[str]:
    return check_interview(path)[0]


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    argv = sys.argv[1:] if argv is None else argv
    paths = [Path(p) for p in argv] or sorted(MARKETS_DIR.glob("*.yaml")) + sorted(INTERVIEW_DIR.glob("*/*.yaml"))
    failed = 0
    owners: dict[str, str] = {}
    for path in sorted(MARKETS_DIR.glob("*.yaml")):
        for c in research.yaml_list(path.read_text(encoding="utf-8"), "countries"):
            if c in owners:
                print(f"FAIL: country {c} is claimed by both {owners[c]} and {path.name}")
                failed += 1
            owners[c] = path.name
    for path in paths:
        errors, warnings = check_interview(path) if is_interview_pack(path) else check_market(path)
        label = f"{path.parent.name}/{path.name}"
        if errors:
            failed += 1
        print(f"{'FAIL' if errors else 'WARN' if warnings else 'OK  '} {label}")
        for e in errors:
            print(f"  - error: {e}")
        for w in warnings:
            print(f"  - warning: {w}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
