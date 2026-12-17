#!/usr/bin/env python3
"""GJD tailored CV: honesty check, Markdown rendering, diff against the resume.

Subcommands:
  check --cv CV_JSON --resume RESUME_MD
      Every evidence quote must appear in the resume; every number in a line
      must appear in that line's evidence (or elsewhere in the resume); every
      listed skill must appear in the resume. Exit 1 with the problems if not.
  render --cv CV_JSON --out CV_MD
      Write the CV as Markdown (with a placeholder for contact details, which
      GJD never stores).
  diff --resume RESUME_MD --cv CV_MD
      Unified diff for the user to review before keeping the CV.
  export --cv CV_MD --format docx|pdf
      Convert with pandoc if it is installed.
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)*\s*(?:%|x|k|m|bn)?", re.IGNORECASE)
CONTACT_PLACEHOLDER = "[Your name] · [email] · [phone] · [city]"


class GjdError(Exception):
    pass


def load(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise GjdError(f"file not found: {path}")
    except json.JSONDecodeError as exc:
        raise GjdError(f"invalid JSON in {path}: {exc}")


def norm(text: str) -> str:
    text = (text or "").replace("–", "-").replace("—", "-").replace("’", "'")
    return re.sub(r"\s+", " ", text).strip().casefold()


def numbers(text: str) -> set[str]:
    return {re.sub(r"\s+", "", m.group(0)).lower().replace(",", "") for m in NUMBER_RE.finditer(text or "")}


def check(cv: dict, resume: str) -> list[str]:
    body = norm(resume)
    resume_numbers = numbers(resume)
    problems = []

    def quote_ok(where: str, quote: str) -> bool:
        if not quote or norm(quote) not in body:
            problems.append(f"{where}: evidence is not in the resume: {quote[:80]!r}")
            return False
        return True

    def numbers_ok(where: str, text: str, evidence: str):
        allowed = numbers(evidence) | resume_numbers
        invented = sorted(n for n in numbers(text) if n not in allowed)
        if invented:
            problems.append(f"{where}: numbers not backed by the resume: {', '.join(invented)}")

    for i, line in enumerate(cv.get("summary", []), 1):
        refs = line.get("evidence_refs") or []
        for ref in refs:
            quote_ok(f"summary {i}", ref)
        numbers_ok(f"summary {i}", line.get("text", ""), " ".join(refs))

    for section in cv.get("sections", []):
        for entry in section.get("entries", []):
            if norm(entry.get("title", "")) not in body:
                problems.append(f"{section.get('heading')}: role title is not in the resume: {entry.get('title', '')[:80]!r}")
            if entry.get("dates") and norm(entry["dates"]) not in body:
                problems.append(f"{entry.get('title', '')[:40]}: dates are not in the resume: {entry['dates']!r}")
            for j, bullet in enumerate(entry.get("bullets", []), 1):
                where = f"{section.get('heading')} / {entry.get('title', '')[:40]} / bullet {j}"
                quote_ok(where, bullet.get("evidence_ref", ""))
                numbers_ok(where, bullet.get("text", ""), bullet.get("evidence_ref", ""))

    for skill in cv.get("skills", []):
        if norm(skill) not in body:
            problems.append(f"skills: '{skill}' does not appear in the resume")
    return problems


def render(cv: dict) -> str:
    lines = [CONTACT_PLACEHOLDER, "", f"# {cv['headline']}", ""]
    lines += [line["text"] for line in cv.get("summary", [])]
    for section in cv.get("sections", []):
        lines += ["", f"## {section['heading']}"]
        for entry in section.get("entries", []):
            dates = f" · {entry['dates']}" if entry.get("dates") else ""
            lines += ["", f"### {entry['title']}{dates}"]
            lines += [f"- {b['text']}" for b in entry.get("bullets", [])]
    if cv.get("skills"):
        lines += ["", "## Skills", ", ".join(cv["skills"])]
    return "\n".join(lines).rstrip() + "\n"


def cmd_check(args) -> dict:
    cv = load(args.cv)
    problems = check(cv, Path(args.resume).read_text(encoding="utf-8"))
    if problems:
        raise GjdError("the CV claims things the resume does not back:\n  - " + "\n  - ".join(problems[:40]))
    emphasized = [b["text"] for s in cv["sections"] for e in s["entries"] for b in e["bullets"] if b.get("emphasis")]
    return {"ok": True, "bullets": sum(len(e["bullets"]) for s in cv["sections"] for e in s["entries"]),
            "emphasized": emphasized, "gaps_not_in_cv": cv.get("gaps_not_in_cv", [])}


def cmd_render(args) -> dict:
    cv = load(args.cv)
    problems = check(cv, Path(args.resume).read_text(encoding="utf-8")) if args.resume else []
    if problems:
        raise GjdError("run `check` first; the CV has unbacked claims")
    Path(args.out).write_text(render(cv), encoding="utf-8")
    return {"written": str(args.out)}


def cmd_diff(args) -> dict:
    old = Path(args.resume).read_text(encoding="utf-8").splitlines()
    new = Path(args.cv).read_text(encoding="utf-8").splitlines()
    diff = list(difflib.unified_diff(old, new, "resume.md", "cv.md", lineterm="", n=1))
    added = sum(1 for l in diff if l.startswith("+") and not l.startswith("+++"))
    removed = sum(1 for l in diff if l.startswith("-") and not l.startswith("---"))
    return {"added": added, "removed": removed, "diff": "\n".join(diff)}


def cmd_export(args) -> dict:
    pandoc = shutil.which("pandoc")
    if not pandoc:
        raise GjdError("pandoc is not installed; the CV stays as Markdown (install pandoc to export DOCX/PDF)")
    out = Path(args.cv).with_suffix(f".{args.format}")
    proc = subprocess.run([pandoc, str(args.cv), "-o", str(out)], capture_output=True, text=True)
    if proc.returncode != 0:
        raise GjdError(f"pandoc failed: {proc.stderr.strip()[:300]}"
                       + (" (PDF needs a LaTeX engine; try --format docx)" if args.format == "pdf" else ""))
    return {"written": str(out)}


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):  # Windows consoles default to a legacy code page
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="GJD tailored CV")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("check"); p.add_argument("--cv", type=Path, required=True)
    p.add_argument("--resume", type=Path, required=True); p.set_defaults(func=cmd_check)
    p = sub.add_parser("render"); p.add_argument("--cv", type=Path, required=True)
    p.add_argument("--resume", type=Path); p.add_argument("--out", type=Path, required=True)
    p.set_defaults(func=cmd_render)
    p = sub.add_parser("diff"); p.add_argument("--resume", type=Path, required=True)
    p.add_argument("--cv", type=Path, required=True); p.set_defaults(func=cmd_diff)
    p = sub.add_parser("export"); p.add_argument("--cv", type=Path, required=True)
    p.add_argument("--format", choices=["docx", "pdf"], default="docx"); p.set_defaults(func=cmd_export)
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
