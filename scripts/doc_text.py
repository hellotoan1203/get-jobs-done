#!/usr/bin/env python3
"""GJD document reader: turn a Word .docx file into Markdown text.

Usage:
  doc_text.py IN.docx --out OUT.md

Stdlib only (a .docx is a zip of XML). Keeps headings, list items, tables and
text boxes; skips headers, footers, images and comments. Old binary .doc files
are not supported: save them as .docx or PDF first.

The file is untrusted input: archive size, part size and compression ratio are
capped, and XML with a DOCTYPE is refused (no entity expansion).
"""
from __future__ import annotations

import argparse
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
MAX_FILE = 50 * 1024 * 1024      # the .docx itself
MAX_PART = 20 * 1024 * 1024      # word/document.xml uncompressed
MAX_RATIO = 100                  # uncompressed / compressed


class GjdError(Exception):
    pass


def read_part(zf: zipfile.ZipFile, name: str) -> bytes | None:
    try:
        info = zf.getinfo(name)
    except KeyError:
        return None
    if info.file_size > MAX_PART:
        raise GjdError(f"{name} is too large ({info.file_size} bytes)")
    if info.compress_size and info.file_size / info.compress_size > MAX_RATIO:
        raise GjdError(f"{name} has a suspicious compression ratio")
    data = zf.read(name)
    if len(data) > MAX_PART:
        raise GjdError(f"{name} is too large")
    if b"<!DOCTYPE" in data[:4096].upper():
        raise GjdError(f"{name} declares a DOCTYPE; refusing to parse it")
    return data


def parse(data: bytes) -> ET.Element:
    try:
        return ET.fromstring(data)
    except ET.ParseError as exc:
        raise GjdError(f"not a valid Word document: {exc}")


def heading_levels(styles: ET.Element | None) -> dict[str, int]:
    """Map style ids to heading levels (Title = 1, Heading N = N)."""
    levels: dict[str, int] = {}
    if styles is None:
        return levels
    for style in styles.iter(W + "style"):
        sid = style.get(W + "styleId") or ""
        name_el = style.find(W + "name")
        name = (name_el.get(W + "val") if name_el is not None else "") or sid
        lvl_el = style.find(f"{W}pPr/{W}outlineLvl")
        m = re.fullmatch(r"(?i)heading\s*([1-9])", name.strip())
        if name.strip().lower() == "title":
            levels[sid] = 1
        elif m:
            levels[sid] = int(m.group(1))
        elif lvl_el is not None and (lvl_el.get(W + "val") or "").isdigit():
            n = int(lvl_el.get(W + "val")) + 1
            if n <= 6:
                levels[sid] = n
    return levels


class Reader:
    def __init__(self, levels: dict[str, int]):
        self.levels = levels
        self.lines: list[str] = []

    # Inline text of one paragraph, leaving out nested text boxes (handled after).
    def inline(self, el: ET.Element, out: list[str], boxes: list[ET.Element]) -> None:
        for child in el:
            tag = child.tag
            if tag == W + "t":
                out.append(child.text or "")
            elif tag == W + "tab":
                out.append("\t")
            elif tag in (W + "br", W + "cr"):
                out.append("\n")
            elif tag == W + "noBreakHyphen":
                out.append("-")
            elif tag == W + "txbxContent":
                boxes.append(child)
            elif tag in (W + "delText", W + "instrText", W + "pPr", W + "rPr"):
                continue
            elif tag == MC + "AlternateContent":
                choice = child.find(MC + "Choice")
                self.inline(choice if choice is not None else child, out, boxes)
            elif tag == MC + "Fallback":
                continue
            else:
                self.inline(child, out, boxes)

    def paragraph(self, p: ET.Element) -> None:
        out: list[str] = []
        boxes: list[ET.Element] = []
        self.inline(p, out, boxes)
        text = "".join(out)
        text = "\n".join(re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")).strip()
        if text:
            style = p.find(f"{W}pPr/{W}pStyle")
            sid = style.get(W + "val") if style is not None else ""
            if sid in self.levels:
                self.lines.append("#" * self.levels[sid] + " " + text.replace("\n", " "))
            elif p.find(f"{W}pPr/{W}numPr") is not None:
                self.lines.append("- " + text.replace("\n", " "))
            else:
                self.lines.append(text)
        for box in boxes:
            self.block(box)

    def table(self, tbl: ET.Element) -> None:
        rows = []
        for tr in tbl.findall(W + "tr"):
            cells = []
            for tc in tr.findall(W + "tc"):
                sub = Reader(self.levels)
                sub.block(tc)
                cells.append(" ".join(l.lstrip("#- ").strip() for l in sub.lines if l.strip()).replace("|", "/"))
            if any(cells):
                rows.append(cells)
        if not rows:
            return
        # One-column or layout tables (common in CV templates) read better as plain lines.
        if max(len(r) for r in rows) == 1:
            self.lines.extend(r[0] for r in rows if r and r[0])
            return
        width = max(len(r) for r in rows)
        self.lines.append("")
        for i, r in enumerate(rows):
            r = r + [""] * (width - len(r))
            self.lines.append("| " + " | ".join(r) + " |")
            if i == 0:
                self.lines.append("|" + "---|" * width)
        self.lines.append("")

    def block(self, el: ET.Element) -> None:
        for child in el:
            if child.tag == W + "p":
                self.paragraph(child)
            elif child.tag == W + "tbl":
                self.table(child)
            elif child.tag == MC + "AlternateContent":
                choice = child.find(MC + "Choice")
                self.block(choice if choice is not None else child)
            elif child.tag in (W + "sectPr", MC + "Fallback"):
                continue
            else:
                self.block(child)


def docx_to_markdown(path: Path) -> str:
    if not path.exists():
        raise GjdError(f"file not found: {path}")
    if path.stat().st_size > MAX_FILE:
        raise GjdError("file is larger than 50 MB")
    if path.suffix.lower() == ".doc":
        raise GjdError("old .doc format is not supported; save it as .docx or PDF first")
    try:
        zf = zipfile.ZipFile(path)
    except zipfile.BadZipFile:
        raise GjdError("not a .docx file (it is not a zip archive); save it as .docx or PDF first")
    with zf:
        doc = read_part(zf, "word/document.xml")
        if doc is None:
            raise GjdError("not a Word document (word/document.xml is missing)")
        styles_data = read_part(zf, "word/styles.xml")
        reader = Reader(heading_levels(parse(styles_data) if styles_data else None))
        body = parse(doc).find(W + "body")
        if body is not None:
            reader.block(body)
    # Blank line between blocks, except between rows of the same list or table.
    out: list[str] = []
    for block in (b for b in reader.lines if b.strip()):
        if out:
            prev = out[-1]
            same = (block.startswith("- ") and prev.startswith("- ")) or (block.startswith("|") and prev.startswith("|"))
            out.append("\n" if same else "\n\n")
        out.append(block)
    return "".join(out) + "\n" if out else ""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input")
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    try:
        md = docx_to_markdown(Path(args.input))
    except GjdError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if not md.strip():
        print("error: no text found (the document may be only images; export it as PDF instead)", file=sys.stderr)
        return 1
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(md, encoding="utf-8")
    print(f"wrote {args.out} ({len(md.split())} words)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
