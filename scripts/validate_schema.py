#!/usr/bin/env python3
"""Validate GJD data files against the plugin's JSON schemas (stdlib only).

Supports the subset of JSON Schema that GJD's schemas use: type, enum, const,
required, properties, additionalProperties (boolean), items, minItems,
maxItems, minLength, maxLength, minimum, maximum, pattern and $ref to
"#/$defs/<name>".

Usage:
  validate_schema.py <file.json> [--schema <name>] [--gjd-dir <path>]

Without --schema the schema is chosen from the file's path inside .gjd/.
Exit code: 0 valid (or no schema applies), 1 invalid, 2 usage error.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import sys
from pathlib import Path

SCHEMA_DIR = Path(__file__).resolve().parent.parent / "schemas"

# Paths relative to .gjd/; the first matching pattern wins.
PATH_SCHEMAS = [
    ("profile.json", "profile"),
    ("stories.json", "stories"),
    ("scans/*/*.json", "scan-hits"),
    ("scans/*.json", "scan"),
    ("jobs/*/jd.extracted.json", "jd-extracted"),
    ("jobs/*/jd.flags.json", "injection-flags"),
    ("jobs/*/fit.json", "fit"),
    ("jobs/*/salary.json", "salary"),
    ("jobs/*/salary.sources.json", "salary-research"),
    ("jobs/*/company.json", "company"),
    ("jobs/*/cv.json", "cv"),
    ("offers/*/offer.json", "offer"),
    ("cache/company/*.json", "company"),
    ("cache/salary/*.json", "salary-research"),
    ("jobs/*/questions.json", "questions"),
    ("plans/*.json", "plan"),
    ("sessions/*/*.grades.json", "grading"),
    ("sessions/*/*.json", "session"),
]

_TYPE_CHECKS = {
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
    "string": lambda v: isinstance(v, str),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "boolean": lambda v: isinstance(v, bool),
    "null": lambda v: v is None,
}


def _type_name(value) -> str:
    for name in ("null", "boolean", "integer", "number", "string", "array", "object"):
        if _TYPE_CHECKS[name](value):
            return name
    return type(value).__name__


def load_schema(name: str) -> dict:
    path = SCHEMA_DIR / f"{name}.schema.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    # Flat layouts (ChatGPT, Gemini, claude.ai builds) ship one bundle next to the scripts.
    for bundle in (Path(__file__).resolve().parent / "gjd-schemas.json", Path.cwd() / "gjd-schemas.json"):
        if bundle.exists():
            schemas = json.loads(bundle.read_text(encoding="utf-8"))
            if name in schemas:
                return schemas[name]
    raise FileNotFoundError(f"schema '{name}' not found")


def is_within(path: Path, root: Path) -> bool:
    p = os.path.normcase(os.path.abspath(str(path)))
    r = os.path.normcase(os.path.abspath(str(root)))
    return p == r or p.startswith(r.rstrip("\\/") + os.sep)


def relative_posix(path: Path, root: Path) -> str | None:
    if not is_within(path, root):
        return None
    rel = os.path.relpath(os.path.abspath(str(path)), os.path.abspath(str(root)))
    return rel.replace(os.sep, "/")


def schema_name_for(path: Path, gjd_dir: Path) -> str | None:
    rel = relative_posix(path, gjd_dir)
    if rel is None:
        return None
    rel_cmp = os.path.normcase(rel).replace("\\", "/")
    for pattern, name in PATH_SCHEMAS:
        if fnmatch.fnmatchcase(rel_cmp, os.path.normcase(pattern).replace("\\", "/")):
            return name
    return None


def validate(instance, schema: dict, root: dict | None = None, where: str = "$") -> list[str]:
    """Return a list of human-readable errors; empty means valid."""
    root = root if root is not None else schema
    if "$ref" in schema:
        ref = schema["$ref"]
        if not ref.startswith("#/$defs/"):
            raise ValueError(f"unsupported $ref {ref!r}")
        return validate(instance, root["$defs"][ref[len("#/$defs/"):]], root, where)

    errors: list[str] = []
    expected = schema.get("type")
    if expected is not None:
        types = expected if isinstance(expected, list) else [expected]
        if not any(_TYPE_CHECKS[t](instance) for t in types):
            return [f"{where}: expected {' or '.join(types)}, got {_type_name(instance)}"]

    if "enum" in schema and not any(
        instance == option and type(instance) is type(option) for option in schema["enum"]
    ):
        errors.append(f"{where}: {instance!r} is not one of {schema['enum']}")
    if "const" in schema and instance != schema["const"]:
        errors.append(f"{where}: must be {schema['const']!r}")

    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errors.append(f"{where}: shorter than {schema['minLength']} characters")
        if "maxLength" in schema and len(instance) > schema["maxLength"]:
            errors.append(f"{where}: longer than {schema['maxLength']} characters ({len(instance)})")
        if "pattern" in schema and not re.search(schema["pattern"], instance):
            errors.append(f"{where}: {instance!r} does not match {schema['pattern']}")

    if _TYPE_CHECKS["number"](instance):
        if "minimum" in schema and instance < schema["minimum"]:
            errors.append(f"{where}: {instance} is below the minimum {schema['minimum']}")
        if "maximum" in schema and instance > schema["maximum"]:
            errors.append(f"{where}: {instance} is above the maximum {schema['maximum']}")

    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errors.append(f"{where}: needs at least {schema['minItems']} items")
        if "maxItems" in schema and len(instance) > schema["maxItems"]:
            errors.append(f"{where}: allows at most {schema['maxItems']} items")
        if "items" in schema:
            for i, item in enumerate(instance):
                errors.extend(validate(item, schema["items"], root, f"{where}[{i}]"))

    if isinstance(instance, dict):
        for key in schema.get("required", []):
            if key not in instance:
                errors.append(f"{where}: missing required field '{key}'")
        props = schema.get("properties", {})
        for key, value in instance.items():
            if key in props:
                errors.extend(validate(value, props[key], root, f"{where}.{key}"))
            elif schema.get("additionalProperties") is False:
                errors.append(f"{where}: unexpected field '{key}'")
    return errors


def validate_file(path: Path, schema_name: str) -> list[str]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f"$: invalid JSON ({exc})"]
    return validate(data, load_schema(schema_name))


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):  # Windows consoles default to a legacy code page
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("file", type=Path)
    parser.add_argument("--schema", help="schema name, e.g. plan or profile")
    parser.add_argument("--gjd-dir", type=Path, default=Path.cwd() / ".gjd")
    args = parser.parse_args(argv)

    if not args.file.exists():
        print(f"GJD: file not found: {args.file}", file=sys.stderr)
        return 2
    name = args.schema or schema_name_for(args.file, args.gjd_dir)
    if name is None:
        print(f"GJD: no schema applies to {args.file}")
        return 0
    errors = validate_file(args.file, name)
    if errors:
        print(f"GJD: {args.file} does not match schema '{name}':")
        for err in errors[:50]:
            print(f"  - {err}")
        return 1
    print(f"GJD: {args.file} OK ({name})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
