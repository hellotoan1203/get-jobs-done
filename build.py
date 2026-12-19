#!/usr/bin/env python3
"""Build GJD for chat platforms from the plugin's single source.

  python build.py             build every target into dist/
  python build.py --check     build into a temporary folder and verify platform limits

Targets:
  dist/chatgpt/    instructions.md (paste into a Custom GPT) + knowledge/ (upload; Code Interpreter on)
  dist/gemini/     gem-instructions.md (paste into a Gem) + knowledge/ (upload)
  dist/claude-ai/  gjd/ skill folder and gjd.zip (upload under Settings > Capabilities > Skills)
  directory/       GJD Lite, the Claude directory edition: skills and data only (committed; submit this folder)

The Claude Code plugin itself is the repository root and needs no build.
Sources: adapters/chat/instructions.md, skills/*/SKILL.md, agents/*.md,
schemas/*.schema.json, markets/*.yaml, interview/*/*.yaml, scripts/*.py.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CHAT_COMMANDS = ["profile", "analyze", "plan", "mock", "debrief", "stories", "tailor", "offer"]
CHAT_ROLES = ["resume-parser", "jd-extractor", "fit-assessor", "company-researcher", "salary-researcher",
              "plan-builder", "mock-grader", "cv-tailor", "offer-extractor"]
SCRIPTS = ["score.py", "research.py", "scan_injection.py", "validate_schema.py", "tailor.py", "offer.py", "plans.py",
           "interview.py", "stories.py"]

# Published limits at the time of writing; --check fails the build when a target exceeds them.
LIMITS = {
    "chatgpt": {"instructions": 8000, "files": 20},
    "gemini": {"instructions": 8000, "files": 10},
    "claude-ai": {"instructions": None, "files": None},
}
PLATFORM_VALUES = {
    "chatgpt": {
        "CODE_TOOL": "Code Interpreter (Advanced Data Analysis)",
        "COMPUTE_RULE": "Run the attached scripts in Code Interpreter (see Scripts) and report their output. Never do this arithmetic in your head.",
        "RESEARCH_RULE": "For company and salary research, use web browsing. Cite a URL and a date for every claim and number.",
    },
    "gemini": {
        "CODE_TOOL": "code execution",
        "COMPUTE_RULE": "Apply the formulas below exactly and show the working, so the user can check it. Use code execution for the arithmetic if it is available.",
        "RESEARCH_RULE": "For company and salary research, use Google Search. Cite a URL and a date for every claim and number.",
    },
    "claude-ai": {
        "CODE_TOOL": "code execution",
        "COMPUTE_RULE": "Run the bundled scripts with code execution (see Scripts) and report their output. Never do this arithmetic in your head.",
        "RESEARCH_RULE": "For company and salary research, use web search. Cite a URL and a date for every claim and number.",
    },
}

PREFACE = """# GJD command reference (chat platforms)

These are the Claude Code plugin's command instructions, shared unchanged so every platform follows the same steps. Read them with this mapping:

| Plugin wording | On this platform |
|---|---|
| `/gjd:<command>` | `/<command>` |
| "Run the `gjd:<role>` subagent" | Do that role yourself now, following gjd-roles.md, and keep its output to the schema |
| `.gjd/<path>` files | The matching part of gjd-state.json (`profile`, `resume`, `jobs.<job-id>.<file>`, `plans.<plan-id>`, `sessions.<plan-id>.<session-id>`, `offers.<offer-id>`) |
| `${CLAUDE_PLUGIN_ROOT}/scripts/<x>.py`, `markets/<x>.yaml`, `interview/roles/<x>.yaml`, `interview/domains/<x>.yaml`, `schemas/<x>` | The file of that name (in the code folder, or its section in gjd-markets.md / gjd-interview.md) |
| "A hook validates / scans …" | Do it yourself: `validate_schema.py` for files, `scan_injection.py` for third-party text |
| Shell copy commands, `${CLAUDE_PLUGIN_DATA}`, the setup check | Not needed here |
| `/gjd:scan`, `/gjd:analyze <number from a scan>` | Not available; ask the user to paste the JD |

"""


def strip_frontmatter(text: str) -> tuple[dict, str]:
    m = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    if not m:
        return {}, text
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip().strip('"')
    return meta, text[m.end():]


def render_instructions(platform: str, markets: list[str]) -> str:
    text = (ROOT / "adapters" / "chat" / "instructions.md").read_text(encoding="utf-8")

    def keep_block(m: re.Match) -> str:
        return m.group(2) if platform in m.group(1).split(",") else ""
    text = re.sub(r"<!-- platform:([a-z,-]+) -->\n(.*?)<!-- /platform -->\n?", keep_block, text, flags=re.DOTALL)
    values = dict(PLATFORM_VALUES[platform])
    values["MARKET_FILES"] = ", ".join(markets) if platform != "gemini" else "gjd-markets.md"
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", value)
    leftover = re.findall(r"\{\{[A-Z_]+\}\}", text)
    if leftover:
        raise SystemExit(f"unfilled placeholders for {platform}: {leftover}")
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"


def commands_doc() -> str:
    parts = [PREFACE]
    for name in CHAT_COMMANDS:
        meta, body = strip_frontmatter((ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8"))
        body = body.replace("${CLAUDE_PLUGIN_ROOT}/scripts/", "").replace("${CLAUDE_PLUGIN_ROOT}/", "")
        parts.append(f"\n---\n\n<!-- command: {name} | {meta.get('argument-hint', '')} -->\n{body.strip()}\n")
    return "".join(parts)


def roles_doc() -> str:
    parts = ["# GJD roles\n\nIn the plugin each role is a separate assistant with limited tools. Here you play each role yourself, in order, keeping to its rules and its output schema.\n"]
    for name in CHAT_ROLES:
        meta, body = strip_frontmatter((ROOT / "agents" / f"{name}.md").read_text(encoding="utf-8"))
        parts.append(f"\n---\n\n# Role: {name}\n_{meta.get('description', '')}_\n{body.strip()}\n")
    return "".join(parts)


def schemas_bundle() -> str:
    bundle = {p.name.replace(".schema.json", ""): json.loads(p.read_text(encoding="utf-8"))
              for p in sorted((ROOT / "schemas").glob("*.schema.json"))}
    return json.dumps(bundle, ensure_ascii=False, indent=1) + "\n"


def markets_doc(packs: list[Path]) -> str:
    return "# GJD market packs\n" + "".join(
        f"\n## {p.name}\n```yaml\n{p.read_text(encoding='utf-8').strip()}\n```\n" for p in packs)


def interview_doc() -> str:
    parts = ["# GJD interview packs\n\nRole packs (interview/roles) and domain packs (interview/domains): what interviewers probe, "
             "typical questions, pitfalls and tips. Pick the role pack whose `matches` best fit the JD's role_family and title, "
             "and the domain pack whose `matches` fit the JD's domain. Market interview rounds are in the market packs "
             "(`interview_rounds`).\n"]
    for p in sorted((ROOT / "interview").glob("*/*.yaml")):
        parts.append(f"\n## {p.parent.name}/{p.name} (file {p.parent.name[:-1]}-{p.name})\n```yaml\n{p.read_text(encoding='utf-8').strip()}\n```\n")
    return "".join(parts)


def code_files() -> list[tuple[Path, str]]:
    """Everything the scripts need, flat: scripts, market packs, interview packs."""
    files = [(ROOT / "scripts" / n, n) for n in SCRIPTS]
    files += [(p, p.name) for p in sorted((ROOT / "markets").glob("*.yaml"))]
    files += [(p, f"{p.parent.name[:-1]}-{p.name}") for p in sorted((ROOT / "interview").glob("*/*.yaml"))]  # role-x.yaml
    names = [n for _, n in files]
    dupes = sorted({n for n in names if names.count(n) > 1})
    if dupes:
        raise SystemExit(f"file names collide in the flat code folder: {dupes}")
    return files


def scripts_doc() -> str:
    return "# GJD scripts (reference)\n\nIf code execution is available, save a script under its name and run it; otherwise follow the formulas in the instructions.\n" + "".join(
        f"\n## {name}\n```python\n{(ROOT / 'scripts' / name).read_text(encoding='utf-8').strip()}\n```\n" for name in SCRIPTS)


# --- Claude directory edition (GJD Lite) -------------------------------------
# The directory accepts plugins with scripts or hooks only from Verified organizations, so GJD Lite is
# skills and data only: Markdown, YAML and JSON. It is generated into directory/ (committed, because the
# directory reads the repository) and submitted as that folder.
DIRECTORY = ROOT / "directory"
LITE_SRC = ROOT / "adapters" / "directory"
LITE_COMMANDS = ["profile", "scan", "analyze", "plan", "stories", "mock", "debrief", "tailor", "offer"]
LITE_ROLES = CHAT_ROLES[:2] + ["job-scout"] + CHAT_ROLES[2:]
LITE_HEADER = ("> **First read `rules.md` in the `gjd-reference` skill** (this plugin's `skills/gjd-reference/` folder, "
               "next to this skill's folder). Follow its rules on data, safety and formulas. The packs, schemas and roles "
               "it names are in that folder.\n\n")
# The roles and schemas name the full edition's scripts; in Lite, Claude applies the formulas in rules.md.
LITE_SUBS = [
    (r"(?:are )?written by scripts/score\.py fit --write, never by the model",
     "are computed with the fit formula (F1), never estimated"),
    (r"Used by /gjd:(\w+)", r"Used by the \1 skill"),
    (r"`?/gjd:(\w+)`?", r"the \1 skill"),
    (r"`?(?:scripts/)?research\.py(?: salary-merge)?`?", "the salary-merge formula (F2)"),
    (r"(?:JSON )?from `?(?:scripts/)?interview\.py rounds`?", "from the rounds step in rules.md"),
    (r"`?(?:scripts/)?interview\.py rounds`?", "the rounds step in rules.md"),
    (r"`?(?:scripts/)?interview\.py pick`?", "the pack choice in rules.md"),
    (r"`?(?:scripts/)?score\.py fit(?: --write)?`?", "the fit formula (F1)"),
    (r"`?(?:scripts/)?(?:tailor|stories)\.py check`?", "the honesty check (F10)"),
    (r"`?(?:scripts/)?offer\.py`?", "the offer formula (F9)"),
    (r"`?(?:scripts/)?plans\.py`?", "the multi-job formula (F8)"),
    (r"`?(?:scripts/)?scan\.py merge`?", "the scan"),
    (r"\b([Aa]|[Tt]he) script\b", "GJD"),
]
LITE_TEXT_SUFFIXES = {".md", ".json", ".yaml", ".yml"}
LITE_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg"}
LITE_FORBIDDEN = [  # text the directory refuses from unverified publishers, or that names the full edition's code
    (r"\.py\b", "names a Python file"),
    (r"\b(?:pip|npm|uv) (?:install|ci|run)\b", "an install command"),
    (r"\b(?:curl|wget)\s", "a download command"),
    (r"\|\s*(?:ba)?sh\b", "pipes into a shell"),
    (r"\b(?:npx|uvx|pipx|bunx)\b", "a package launcher"),
    (r"CLAUDE_PLUGIN_(?:ROOT|DATA)", "a plugin path variable"),
    (r"!`", "an inline shell line"),
    (r"(?:^|\s)@\.", "attaches a dot file"),
]


def lite_text(text: str) -> str:
    for pattern, repl in LITE_SUBS:
        text = re.sub(pattern, repl, text)
    # A replacement that starts a sentence starts with a capital.
    return re.sub(r"(\. |^|\n- )(the |a )(?=(?:salary-merge|fit|honesty|offer|multi-job|rounds|pack|scan|\w+ skill))",
                  lambda m: m.group(1) + m.group(2).capitalize(), text)


def lite_roles_doc() -> str:
    parts = ["# GJD roles\n\nIn the full edition each role is a separate assistant with limited access. In GJD Lite you do each "
             "role yourself: read only what its input lists, keep to its rules, and keep its output to its schema in "
             "schemas.json. Where a role says GJD computes or checks something, apply the matching formula in rules.md.\n"]
    for name in LITE_ROLES:
        meta, body = strip_frontmatter((ROOT / "agents" / f"{name}.md").read_text(encoding="utf-8"))
        parts.append(f"\n---\n\n# Role: {name}\n_{meta.get('description', '')}_\n{body.strip()}\n")
    return lite_text("".join(parts))


def build_directory(out: Path) -> Path:
    if out.exists():
        shutil.rmtree(out)
    version = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
    manifest = {
        "name": "gjd-lite",
        "version": version,
        "description": "Get Job Done Lite: plan-first interview prep and salary negotiation. Analyze a job description "
                       "against your resume, build a prep plan split by interview round, practise graded mock "
                       "interviews, keep a story bank and get a salary anchor. Skills and data only.",
        "author": {"name": "Get Job Done contributors"},
        "license": "MIT",
        "homepage": "https://github.com/hellotoan1203/get-jobs-done",
        "repository": "https://github.com/hellotoan1203/get-jobs-done",
        "privacyPolicyUrl": "https://github.com/hellotoan1203/get-jobs-done/blob/main/PRIVACY.md",
        "keywords": ["job-search", "interview", "salary", "career"],
    }
    write(out / ".claude-plugin" / "plugin.json", json.dumps(manifest, indent=2) + "\n")
    for icon in ("icon.png", "icon.jpg"):  # added later; copied when present
        if (ROOT / ".claude-plugin" / icon).exists():
            shutil.copy(ROOT / ".claude-plugin" / icon, out / ".claude-plugin" / icon)
    write(out / "README.md", (LITE_SRC / "README.md").read_text(encoding="utf-8"))
    write(out / "LICENSE", (ROOT / "LICENSE").read_text(encoding="utf-8"))
    write(out / "PRIVACY.md", (ROOT / "PRIVACY.md").read_text(encoding="utf-8"))
    for name in LITE_COMMANDS:
        text = (LITE_SRC / "skills" / f"{name}.md").read_text(encoding="utf-8")
        m = re.match(r"^---\n.*?\n---\n", text, re.DOTALL)
        if not m:
            raise SystemExit(f"adapters/directory/skills/{name}.md has no frontmatter")
        write(out / "skills" / name / "SKILL.md", m.group(0) + "\n" + LITE_HEADER + text[m.end():].lstrip("\n"))
    ref = out / "skills" / "gjd-reference"
    write(ref / "SKILL.md", (LITE_SRC / "reference.md").read_text(encoding="utf-8"))
    write(ref / "rules.md", (LITE_SRC / "rules.md").read_text(encoding="utf-8"))
    write(ref / "roles.md", lite_roles_doc())
    write(ref / "schemas.json", lite_text(schemas_bundle()))
    packs = [(p, ref / "markets" / p.name) for p in sorted((ROOT / "markets").glob("*.yaml"))]
    packs += [(p, ref / "interview" / p.parent.name / p.name) for p in sorted((ROOT / "interview").glob("*/*.yaml"))]
    for p, dest in packs:
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(p, dest)
    return out


def check_directory(folder: Path) -> list[str]:
    """The Claude directory's rules for publishers that are not Verified organizations."""
    problems, text_bytes = [], 0
    files = [f for f in folder.rglob("*") if f.is_file()]
    for f in files:
        rel = f.relative_to(folder).as_posix()
        suffix = f.suffix.lower()
        data = f.read_bytes()
        if suffix in LITE_IMAGE_SUFFIXES:
            continue
        if suffix not in LITE_TEXT_SUFFIXES and rel != "LICENSE":
            problems.append(f"directory: {rel}: file type not accepted")
            continue
        if f.name.lower() in {"hooks.json", ".mcp.json", ".lsp.json", "monitors.json", "claude.md", "agents.md"}:
            problems.append(f"directory: {rel}: not accepted from unverified publishers")
        if data.startswith(b"#!") or b"\x00" in data:
            problems.append(f"directory: {rel}: starts with #! or holds a NUL byte")
        text_bytes += len(data)
        text = data.decode("utf-8", errors="replace")
        for pattern, why in LITE_FORBIDDEN:
            m = re.search(pattern, text, re.MULTILINE)
            if m:
                line = text.count("\n", 0, m.start()) + 1
                problems.append(f"directory: {rel}:{line}: {why} ({m.group(0).strip()!r})")
    if text_bytes > 500 * 1024:
        problems.append(f"directory: text files are {text_bytes // 1024} KiB together, over 500 KiB")
    if len(files) > 512:
        problems.append(f"directory: {len(files)} files, over 512")
    for skill in sorted((folder / "skills").iterdir()):
        meta, _ = strip_frontmatter((skill / "SKILL.md").read_text(encoding="utf-8"))
        if meta.get("name") != skill.name:
            problems.append(f"directory: skills/{skill.name}: frontmatter name is {meta.get('name')!r}")
        if not meta.get("description") or len(meta["description"]) > 1024:
            problems.append(f"directory: skills/{skill.name}: description missing or over 1024 characters")
    words = len((folder / "README.md").read_text(encoding="utf-8").split())
    if words < 40:
        problems.append(f"directory: README.md has {words} words, under 40")
    print(f"{'directory':10} {len(files)} files, {text_bytes // 1024} KiB of text (limit 500), "
          f"{len(list((folder / 'skills').iterdir()))} skills")
    return problems


def same_tree(a: Path, b: Path) -> bool:
    def snapshot(root: Path) -> dict:
        return {f.relative_to(root).as_posix(): f.read_bytes().replace(b"\r\n", b"\n")
                for f in root.rglob("*") if f.is_file()} if root.exists() else {}
    return snapshot(a) == snapshot(b)


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build(out: Path) -> dict:
    if out.exists():
        shutil.rmtree(out)
    packs = sorted((ROOT / "markets").glob("*.yaml"))
    pack_names = [p.name for p in packs]
    report = {}

    # ChatGPT: a few Markdown files to read, and the code (scripts + packs) in one zip for Code Interpreter.
    k = out / "chatgpt" / "knowledge"
    write(out / "chatgpt" / "instructions.md", render_instructions("chatgpt", pack_names))
    write(k / "gjd-commands.md", commands_doc())
    write(k / "gjd-roles.md", roles_doc())
    write(k / "gjd-schemas.json", schemas_bundle())
    write(k / "gjd-markets.md", markets_doc(packs))
    write(k / "gjd-interview.md", interview_doc())
    with zipfile.ZipFile(k / "gjd-code.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for src, name in code_files():
            z.write(src, name)
        z.writestr("gjd-schemas.json", schemas_bundle())
    report["chatgpt"] = k

    # Gemini: fewer files, so packs and scripts are bundled into Markdown.
    k = out / "gemini" / "knowledge"
    write(out / "gemini" / "gem-instructions.md", render_instructions("gemini", pack_names))
    write(k / "gjd-commands.md", commands_doc())
    write(k / "gjd-roles.md", roles_doc())
    write(k / "gjd-schemas.json", schemas_bundle())
    write(k / "gjd-markets.md", markets_doc(packs))
    write(k / "gjd-interview.md", interview_doc())
    write(k / "gjd-scripts.md", scripts_doc())
    report["gemini"] = k

    # claude.ai: one skill folder holding everything, zipped for upload.
    skill = out / "claude-ai" / "gjd"
    body = render_instructions("claude-ai", pack_names)
    write(skill / "SKILL.md", "---\nname: gjd\ndescription: Get Job Done - analyze job descriptions against "
          "the user's resume, build prep plans, run graded mock interviews, compare offers and compute a "
          "salary anchor. Use when the user asks for job-search, interview or salary-negotiation help, or "
          "types /profile, /analyze, /plan, /mock, /debrief, /stories, /tailor or /offer.\n---\n\n"
          "All files named below are in this skill's folder.\n\n" + body)
    write(skill / "gjd-commands.md", commands_doc())
    write(skill / "gjd-roles.md", roles_doc())
    write(skill / "gjd-schemas.json", schemas_bundle())
    write(skill / "gjd-interview.md", interview_doc())
    for src, name in code_files():
        shutil.copy(src, skill / name)
    with zipfile.ZipFile(out / "claude-ai" / "gjd.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(skill.rglob("*")):
            z.write(f, f.relative_to(skill.parent).as_posix())
    report["claude-ai"] = skill
    return report


def check(out: Path, report: dict) -> list[str]:
    problems = []
    instructions = {"chatgpt": out / "chatgpt" / "instructions.md", "gemini": out / "gemini" / "gem-instructions.md",
                    "claude-ai": out / "claude-ai" / "gjd" / "SKILL.md"}
    for platform, path in instructions.items():
        n = len(path.read_text(encoding="utf-8"))
        limit = LIMITS[platform]["instructions"]
        files = [f for f in report[platform].iterdir() if f.is_file()]
        print(f"{platform:10} instructions {n:6,} chars" + (f" (limit {limit:,})" if limit else "")
              + f", {len(files)} knowledge files" + (f" (limit {LIMITS[platform]['files']})" if LIMITS[platform]["files"] else ""))
        if limit and n > limit:
            problems.append(f"{platform}: instructions are {n} characters, over the {limit} limit")
        if LIMITS[platform]["files"] and len(files) > LIMITS[platform]["files"]:
            problems.append(f"{platform}: {len(files)} knowledge files, over the {LIMITS[platform]['files']} limit")
        text = path.read_text(encoding="utf-8")
        for name in re.findall(r"\*\*([\w.-]+\.(?:md|json))\*\*", text):
            if name != "gjd-state.json" and not (report[platform] / name).exists():
                problems.append(f"{platform}: instructions mention {name}, which is not in the build")
    tmp = Path(tempfile.mkdtemp(prefix="gjd-code-"))
    with zipfile.ZipFile(report["chatgpt"] / "gjd-code.zip") as z:
        z.extractall(tmp)
    for platform, folder in (("chatgpt", tmp), ("claude-ai", report["claude-ai"])):  # scripts must run from a flat folder
        sys.path.insert(0, str(folder))
        try:
            import importlib
            for mod in ("validate_schema", "research", "interview"):
                sys.modules.pop(mod, None)
            vs = importlib.import_module("validate_schema")
            if "properties" not in vs.load_schema("profile"):
                problems.append(f"{platform}: validate_schema cannot load schemas from the bundle")
            rs = importlib.import_module("research")
            if "bayt.com" not in rs.allowlist(["uae"]):
                problems.append(f"{platform}: research cannot read the market packs in a flat folder")
            iv = importlib.import_module("interview")
            picked = iv.cmd_pick(argparse.Namespace(role_family="data", title="Data Engineer", domain="banking", industry=None))
            if picked["role"]["code"] != "data-engineer" or picked["domain"]["code"] != "banking-payments" \
                    or not iv.market_rounds("jp") or iv.best_pack("role", "chef")["code"] != "generic":
                problems.append(f"{platform}: interview.py cannot read the interview or market packs in a flat folder")
        finally:
            sys.path.remove(str(folder))
            for mod in ("validate_schema", "research", "interview"):
                sys.modules.pop(mod, None)
    shutil.rmtree(tmp, ignore_errors=True)
    return problems


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="build to a temporary folder and verify limits")
    parser.add_argument("--out", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    out = Path(tempfile.mkdtemp()) / "dist" if args.check else args.out
    report = build(out)
    problems = check(out, report)
    lite = build_directory(out / "directory" if args.check else DIRECTORY)
    problems += check_directory(lite)
    if args.check and not same_tree(lite, DIRECTORY):
        problems.append("directory: directory/ is out of date with its sources; run python build.py and commit it")
    if args.check:
        shutil.rmtree(out.parent, ignore_errors=True)
    if problems:
        print("\n".join(f"FAIL: {p}" for p in problems))
        return 1
    print("OK" + ("" if args.check else f": built into {out}"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
