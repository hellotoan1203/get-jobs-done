"""Tests for doc_text.py (Word .docx to Markdown)."""
from __future__ import annotations

import tempfile
import unittest
import zipfile
from pathlib import Path

import helpers  # noqa: F401  (adds scripts/ to sys.path)
import doc_text

NS = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
      'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"')

STYLES = f"""<?xml version="1.0" encoding="UTF-8"?>
<w:styles {NS}>
  <w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/></w:style>
  <w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/></w:style>
  <w:style w:type="paragraph" w:styleId="CvSection"><w:name w:val="CV Section"/><w:pPr><w:outlineLvl w:val="1"/></w:pPr></w:style>
</w:styles>"""


def p(text, style=None, numbered=False):
    ppr = ""
    if style or numbered:
        ppr = "<w:pPr>" + (f'<w:pStyle w:val="{style}"/>' if style else "") + \
              ('<w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr>' if numbered else "") + "</w:pPr>"
    return f"<w:p>{ppr}<w:r><w:t xml:space=\"preserve\">{text}</w:t></w:r></w:p>"


def document(body):
    return f'<?xml version="1.0" encoding="UTF-8"?><w:document {NS}><w:body>{body}<w:sectPr/></w:body></w:document>'


class DocxTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def make(self, body, styles=STYLES, name="cv.docx", raw_doc=None):
        path = self.dir / name
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("[Content_Types].xml", "<Types/>")
            zf.writestr("word/document.xml", raw_doc if raw_doc is not None else document(body))
            if styles:
                zf.writestr("word/styles.xml", styles)
        return path

    def test_headings_lists_paragraphs(self):
        body = (p("Data Engineer", "Title") + p("Experience", "Heading1") + p("Skills", "CvSection")
                + p("Built Spark pipelines", numbered=True) + p("Cut cost by 30%", numbered=True)
                + p("Plain   paragraph  text"))
        md = doc_text.docx_to_markdown(self.make(body))
        self.assertIn("# Data Engineer", md)
        self.assertIn("# Experience", md)
        self.assertIn("## Skills", md)
        self.assertIn("- Built Spark pipelines\n- Cut cost by 30%", md)
        self.assertIn("Plain paragraph text", md)

    def test_runs_tabs_breaks_and_vietnamese(self):
        body = ('<w:p><w:r><w:t>Kỹ sư</w:t></w:r><w:r><w:t xml:space="preserve"> dữ liệu</w:t></w:r>'
                '<w:r><w:tab/><w:t>2020</w:t><w:br/><w:t>Hà Nội</w:t></w:r></w:p>')
        md = doc_text.docx_to_markdown(self.make(body))
        self.assertIn("Kỹ sư dữ liệu 2020\nHà Nội", md)

    def test_table_and_layout_table(self):
        grid = ("<w:tbl><w:tr><w:tc>" + p("Skill") + "</w:tc><w:tc>" + p("Years") + "</w:tc></w:tr>"
                "<w:tr><w:tc>" + p("Python") + "</w:tc><w:tc>" + p("6") + "</w:tc></w:tr></w:tbl>")
        layout = "<w:tbl><w:tr><w:tc>" + p("Summary line") + "</w:tc></w:tr></w:tbl>"
        md = doc_text.docx_to_markdown(self.make(grid + layout))
        self.assertIn("| Skill | Years |\n|---|---|\n| Python | 6 |", md)
        self.assertIn("Summary line", md)
        self.assertNotIn("| Summary line |", md)

    def test_text_box_read_once(self):
        box = ('<w:p><w:r><mc:AlternateContent><mc:Choice Requires="wps"><w:drawing>'
               '<w:txbxContent>' + p("Inside the box") + '</w:txbxContent></w:drawing></mc:Choice>'
               '<mc:Fallback><w:pict><w:txbxContent>' + p("Inside the box") + '</w:txbxContent></w:pict>'
               '</mc:Fallback></mc:AlternateContent></w:r></w:p>')
        md = doc_text.docx_to_markdown(self.make(p("Before") + box))
        self.assertEqual(md.count("Inside the box"), 1)
        self.assertIn("Before", md)

    def test_deleted_text_skipped(self):
        body = "<w:p><w:r><w:t>kept</w:t></w:r><w:del><w:r><w:delText>removed</w:delText></w:r></w:del></w:p>"
        md = doc_text.docx_to_markdown(self.make(body))
        self.assertIn("kept", md)
        self.assertNotIn("removed", md)

    def test_no_styles_part(self):
        md = doc_text.docx_to_markdown(self.make(p("Hello"), styles=None))
        self.assertEqual(md.strip(), "Hello")

    def test_rejects_doctype(self):
        raw = ('<?xml version="1.0"?><!DOCTYPE lolz [<!ENTITY lol "lol">]>'
               f'<w:document {NS}><w:body>{p("&lol;")}</w:body></w:document>')
        with self.assertRaises(doc_text.GjdError):
            doc_text.docx_to_markdown(self.make("", raw_doc=raw))

    def test_rejects_non_docx(self):
        bad = self.dir / "cv.docx"
        bad.write_text("not a zip", encoding="utf-8")
        with self.assertRaises(doc_text.GjdError):
            doc_text.docx_to_markdown(bad)
        old = self.dir / "cv.doc"
        old.write_bytes(b"\xd0\xcf\x11\xe0")
        with self.assertRaisesRegex(doc_text.GjdError, "doc"):
            doc_text.docx_to_markdown(old)
        empty_zip = self.dir / "x.docx"
        with zipfile.ZipFile(empty_zip, "w") as zf:
            zf.writestr("a.txt", "x")
        with self.assertRaisesRegex(doc_text.GjdError, "document.xml"):
            doc_text.docx_to_markdown(empty_zip)

    def test_rejects_compression_bomb(self):
        raw = document(p("a" * (5 * 1024 * 1024)))
        with self.assertRaisesRegex(doc_text.GjdError, "ratio"):
            doc_text.docx_to_markdown(self.make("", raw_doc=raw))

    def test_cli(self):
        src = self.make(p("Experience", "Heading1") + p("Did things"))
        out = self.dir / "out" / "cv.md"
        self.assertEqual(doc_text.main([str(src), "--out", str(out)]), 0)
        self.assertIn("# Experience", out.read_text(encoding="utf-8"))
        self.assertEqual(doc_text.main([str(self.dir / "missing.docx"), "--out", str(out)]), 1)
        blank = self.make("", name="blank.docx")
        self.assertEqual(doc_text.main([str(blank), "--out", str(self.dir / "b.md")]), 1)


if __name__ == "__main__":
    unittest.main()
