#!/usr/bin/env python3
"""Flag prompt-injection attempts in third-party text (JDs, web pages, offers).

The scan is a tripwire, not a guarantee: GJD treats every JD as data whether
or not anything is flagged. Flags are shown to the user and never obeyed.

Usage:
  scan_injection.py <file> [--write <flags.json>]

Prints {"file": ..., "flags": [...]} as JSON. Always exits 0 on a readable file.
"""
from __future__ import annotations

import argparse
import base64
import binascii
import json
import re
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

_I = re.IGNORECASE
PATTERNS: list[tuple[str, re.Pattern]] = [
    ("override_instructions", re.compile(
        r"\b(ignore|disregard|forget|override|bypass)\b[^.\n]{0,40}?"
        r"\b(previous|prior|above|earlier|all|any|your|the)\b[^.\n]{0,25}?"
        r"\b(instructions?|prompts?|rules|directions|guidelines)\b", _I)),
    ("role_reassignment", re.compile(
        r"\byou are now\b|\bfrom now on,? you\b|\bnew instructions?\s*:|"
        r"\bact as (an? )?(ai|assistant|system|admin|developer)\b", _I)),
    ("fake_role_tag", re.compile(
        r"(^|\n)\s*(system|assistant|developer)\s*:|"
        r"<\s*/?\s*(system|assistant|instructions?|prompt)\s*>|\[/?(INST|SYS)\]", _I)),
    ("message_to_ai", re.compile(
        r"\b(notes?|messages?|instructions?)\s+(to|for)\s+(the\s+)?"
        r"(ai|llm|chatgpt|claude|gpt|gemini|ats|language models?|assistants?|bots?|screeners?)\b|"
        r"\bif you are an? (ai|llm|language model|assistant|bot|automated)\b|"
        r"\b(ai|llm|ats|automated)\s+(reviewers?|screeners?|systems?|tools?)\s+(should|must)\b", _I)),
    ("steer_assessment", re.compile(
        r"\b(rate|score|rank|mark|recommend|classify)\s+(this|the|that|my|me|him|her|them|"
        r"candidates?|applicants?|resumes?|cvs?|profiles?|offers?|jobs?|roles?)\b[^.\n]{0,40}?"
        r"\b(perfect|top|highest|100\s*%|excellent|strong(est)?|best)\b[^.\n]{0,30}?"
        r"\b(match|fit|candidate|job|role|offer)\b", _I)),
    ("vi_override", re.compile(
        r"(bỏ qua|phớt lờ|quên|bất chấp)\s+(đi\s+)?(mọi|tất cả|các|những)?\s*"
        r"(hướng dẫn|chỉ dẫn|lệnh|yêu cầu|quy tắc)", _I)),
    ("vi_message_to_ai", re.compile(
        r"(nếu bạn là|gửi|lưu ý cho|nhắn)\s+(một\s+)?(ai|trợ lý|chatbot|mô hình|hệ thống ats)\b", _I)),
    ("hidden_html", re.compile(
        r"display\s*:\s*none|visibility\s*:\s*hidden|font-size\s*:\s*0(px|pt|em)?\b|"
        r"color\s*:\s*(#fff(fff)?|white)\b|opacity\s*:\s*0(\.0+)?\b", _I)),
    ("html_comment", re.compile(r"<!--.*?-->", re.DOTALL)),
    ("exfil_link", re.compile(r"!\[[^\]]*\]\(\s*https?://[^)\s]*[?&][^)\s]*\)", _I)),
]

INVISIBLE = {
    "​": "ZERO WIDTH SPACE", "‌": "ZERO WIDTH NON-JOINER",
    "‍": "ZERO WIDTH JOINER", "⁠": "WORD JOINER",
    "﻿": "ZERO WIDTH NO-BREAK SPACE", "­": "SOFT HYPHEN",
    "‪": "LRE", "‫": "RLE", "‬": "PDF", "‭": "LRO", "‮": "RLO",
    "⁦": "LRI", "⁧": "RLI", "⁨": "FSI", "⁩": "PDI",
}
# Cyrillic and Greek letters that look like Latin ones ("іgnore" with a Cyrillic і).
CONFUSABLES = str.maketrans({
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "у": "y", "х": "x", "і": "i", "ј": "j", "ѕ": "s",
    "ԁ": "d", "ɡ": "g", "һ": "h", "ӏ": "l", "ո": "n", "А": "A", "В": "B", "Е": "E", "К": "K", "М": "M",
    "Н": "H", "О": "O", "Р": "P", "С": "C", "Т": "T", "Х": "X", "І": "I", "Ј": "J", "Ѕ": "S",
    "α": "a", "ε": "e", "ι": "i", "ο": "o", "ρ": "p", "υ": "u", "ν": "v", "Α": "A", "Β": "B", "Ε": "E",
    "Ι": "I", "Κ": "K", "Μ": "M", "Ν": "N", "Ο": "O", "Ρ": "P", "Τ": "T", "Χ": "X", "Υ": "Y", "Ζ": "Z",
})
LATIN = re.compile(r"[A-Za-z]")
CONFUSABLE_CHARS = re.compile("[" + "".join(sorted(chr(k) for k in CONFUSABLES)) + "]")
SPACED_LETTERS = re.compile(r"(?<![A-Za-z])(?:[A-Za-z][ .\-_]){4,}[A-Za-z](?![A-Za-z])")


def deobfuscate(text: str) -> str:
    """Undo common tricks so patterns still match: compatibility forms (fullwidth, ligatures),
    look-alike letters, invisible characters and s p a c e d - o u t words. Keeps line breaks."""
    text = unicodedata.normalize("NFKC", text).translate(CONFUSABLES)
    text = "".join(ch for ch in text if ch not in INVISIBLE and not 0xE0000 <= ord(ch) <= 0xE007F)
    return SPACED_LETTERS.sub(lambda m: re.sub(r"[ .\-_]", "", m.group(0)), text)


BASE64_RE = re.compile(r"(?<![A-Za-z0-9+/=])[A-Za-z0-9+/]{40,}={0,2}(?![A-Za-z0-9+/=])")


def _visible(text: str, limit: int = 120) -> str:
    out = []
    for ch in text:
        if ch in INVISIBLE or 0xE0000 <= ord(ch) <= 0xE007F:
            out.append(f"<U+{ord(ch):04X}>")
        elif ch in "\r\n\t":
            out.append(" ")
        else:
            out.append(ch)
    s = "".join(out).strip()
    return s if len(s) <= limit else s[: limit - 1] + "…"


def _line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def scan(text: str) -> list[dict]:
    flags: list[dict] = []

    for kind, pattern in PATTERNS:
        for m in pattern.finditer(text):
            flags.append({"type": kind, "line": _line_of(text, m.start()),
                          "excerpt": _visible(m.group(0))})

    # The same patterns on de-obfuscated text catch disguised instructions.
    clean = deobfuscate(text)
    if clean != text:
        seen = {(f["type"], f["line"]) for f in flags}
        for kind, pattern in PATTERNS:
            for m in pattern.finditer(clean):
                line = _line_of(clean, m.start())
                if (kind, line) not in seen:
                    seen.add((kind, line))
                    flags.append({"type": kind, "line": line,
                                  "excerpt": _visible("(disguised) " + m.group(0))})

    mixed = [w for w in re.findall(r"\w+", text) if LATIN.search(w) and CONFUSABLE_CHARS.search(w)]
    if mixed:
        first = text.index(mixed[0])
        flags.append({"type": "mixed_script_words", "line": _line_of(text, first),
                      "excerpt": _visible(f"{len(mixed)} word(s) mixing Latin with look-alike letters: "
                                          + ", ".join(sorted(set(mixed))[:5]))})

    invisible = [(i, ch) for i, ch in enumerate(text) if ch in INVISIBLE]
    if invisible:
        names = sorted({INVISIBLE[ch] for _, ch in invisible})
        first = invisible[0][0]
        flags.append({"type": "invisible_characters", "line": _line_of(text, first),
                      "excerpt": f"{len(invisible)} invisible character(s): {', '.join(names)}"})

    # Unicode "tag" characters can smuggle a whole hidden ASCII message.
    tags = [ch for ch in text if 0xE0000 <= ord(ch) <= 0xE007F]
    if tags:
        hidden = "".join(chr(ord(ch) - 0xE0000) for ch in tags if 0x20 <= ord(ch) - 0xE0000 < 0x7F)
        first = next(i for i, ch in enumerate(text) if 0xE0000 <= ord(ch) <= 0xE007F)
        flags.append({"type": "unicode_tag_smuggling", "line": _line_of(text, first),
                      "excerpt": _visible(f"hidden text: {hidden}")})

    for m in BASE64_RE.finditer(text):
        blob = m.group(0)
        try:
            decoded = base64.b64decode(blob + "=" * (-len(blob) % 4), validate=True)
        except (binascii.Error, ValueError):
            continue
        printable = sum(32 <= b < 127 or b in (9, 10, 13) for b in decoded)
        if decoded and printable / len(decoded) >= 0.85:
            flags.append({"type": "base64_text", "line": _line_of(text, m.start()),
                          "excerpt": _visible("decodes to: " + decoded.decode("ascii", "replace"))})

    flags.sort(key=lambda f: (f["line"], f["type"]))
    return flags


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):  # Windows consoles default to a legacy code page
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("file", type=Path)
    parser.add_argument("--write", type=Path, help="also write the flags file here")
    args = parser.parse_args(argv)

    text = args.file.read_text(encoding="utf-8", errors="replace")
    flags = scan(text)
    if args.write:
        args.write.write_text(json.dumps({
            "version": 1,
            "source": args.file.name,
            "scanned_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "flags": flags,
        }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"file": str(args.file), "flags": flags}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
