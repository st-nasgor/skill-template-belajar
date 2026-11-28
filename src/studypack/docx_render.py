"""Editable renderer: JSON content model -> .docx via docx-agent-kit.

This is the *editable* path of the template. It is not pixel-identical to the
ReportLab renderer; it reproduces the visual language (banded section header,
callout boxes, bordered tables, question lists, footer with page number) in
native Word constructs so a teacher can tweak the file in Word/LibreOffice.

Units: the template is measured in PostScript points (1/72 inch). Word uses
twips (1/20 pt) internally and points for the API, so everything below keeps
working in points and lets python-docx convert.

Usage::

    python -m studypack.docx_render content/ekonomi_susulan.json out/ekonomi.docx
"""
import json
import os
import re
import sys

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.shared import Pt, RGBColor

import docx_agent_kit as dk

from . import theme

# --------------------------------------------------------------- constants
FONT_NAME = "DejaVu Sans"
FOOTER_SIZE = theme.FOOTER_SIZE
BODY_SIZE = theme.BODY[0]
BODY_LEADING = theme.BODY[1]


def _rgb(hexcolor):
    return RGBColor.from_string(hexcolor.lstrip("#").upper())


def _strip_markup(markup):
    """Return (plain_text, [(text, bold, italic)])."""
    from .text import unescape

    out = []
    bold = ital = False
    for piece in re.split(r"(</?[bi]>)", unescape(markup)):
        if piece == "<b>":
            bold = True
            continue
        if piece == "</b>":
            bold = False
            continue
        if piece == "<i>":
            ital = True
            continue
        if piece == "</i>":
            ital = False
            continue
        if piece:
            out.append((piece, bold, ital))
    plain = "".join(t for t, _, _ in out)
    return plain, out


def _add_runs(paragraph, markup, size, color=None, bold_default=False):
    """Append markup runs to a paragraph."""
    plain, parts = _strip_markup(markup)
    for txt, b, i in parts:
        run = paragraph.add_run(txt)
        run.font.name = FONT_NAME
        run.font.size = Pt(size)
        run.bold = bool(b) or bold_default
        run.italic = bool(i)
        if color:
            run.font.color.rgb = _rgb(color)
    return plain


def _set_spacing(paragraph, leading, before=0, after=0):
    pf = paragraph.paragraph_format
    pf.space_before = Pt(max(0.0, before))
    pf.space_after = Pt(max(0.0, after))
    pf.line_spacing = Pt(leading)
    pf.line_spacing_rule = 4  # WD_LINE_SPACING.EXACTLY


def _shade(paragraph, fill):
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    pPr = paragraph._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill.lstrip("#").upper())
    pPr.append(shd)


def _pad_element(top=40, bottom=20, left=0, right=0):
    """<w:tcMar> cell padding, in twentieths of a point."""
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    mar = OxmlElement("w:tcMar")
    for edge, val in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        el = OxmlElement("w:" + edge)
        el.set(qn("w:w"), str(val))
        el.set(qn("w:type"), "dxa")
        mar.append(el)
    return mar


def _no_borders(table):
    """Strip every table border (used for layout-only tables)."""
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    tblPr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement("w:" + edge)
        el.set(qn("w:val"), "none")
        el.set(qn("w:sz"), "0")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "auto")
        borders.append(el)
    tblPr.append(borders)


# --------------------------------------------------------------- renderer
class DocxRenderer:
    def __init__(self, spec):
        self.spec = spec
        self.meta = spec.get("meta", {})
        self.th = dict(theme.THEMES[self.meta.get("theme", "amber")])
        self.doc = Document()
        self._setup_page()
        self._setup_styles()

    # ---------------------------------------------------------------- page
    def _setup_page(self):
        sec = self.doc.sections[0]
        sec.page_width = Pt(theme.PAGE_W)
        sec.page_height = Pt(theme.PAGE_H)
        sec.left_margin = Pt(theme.MARGIN_X)
        sec.right_margin = Pt(theme.MARGIN_X)
        sec.top_margin = Pt(theme.TOP_Y)
        sec.bottom_margin = Pt(theme.PAGE_H - theme.BOTTOM_Y)
        sec.footer_distance = Pt(theme.PAGE_H - theme.FOOTER_BASELINE - 6)
        self._footer(sec)

    def _footer(self, sec):
        """Footer: left = document label, right = 'Hal. N'.

        A borderless 2-column table is used instead of tab stops because the
        built-in Footer style carries a centre tab at 3.25" that LibreOffice
        and Word both honour over paragraph-level overrides.
        """
        footer = sec.footer
        for p in list(footer.paragraphs):
            p._p.getparent().remove(p._p)
        table = footer.add_table(rows=1, cols=2, width=Pt(theme.CONTENT_W))
        table.alignment = WD_TABLE_ALIGNMENT.LEFT
        table.autofit = False
        _no_borders(table)

        left, right = table.cell(0, 0), table.cell(0, 1)
        left.width = Pt(theme.CONTENT_W * 0.7)
        right.width = Pt(theme.CONTENT_W * 0.3)

        lp = left.paragraphs[0]
        _set_spacing(lp, 9)
        run = lp.add_run(self.meta.get("footer", ""))
        run.font.name = FONT_NAME
        run.font.size = Pt(FOOTER_SIZE)
        run.font.color.rgb = _rgb(theme.MUTED)

        rp = right.paragraphs[0]
        _set_spacing(rp, 9)
        rp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        label = rp.add_run("%s " % self.meta.get("page_word", "Hal."))
        label.font.name = FONT_NAME
        label.font.size = Pt(FOOTER_SIZE)
        label.font.color.rgb = _rgb(theme.MUTED)
        dk.add_page_number(rp)
        for r in rp.runs:
            r.font.name = FONT_NAME
            r.font.size = Pt(FOOTER_SIZE)
            r.font.color.rgb = _rgb(theme.MUTED)

    def _setup_styles(self):
        normal = self.doc.styles["Normal"]
        normal.font.name = FONT_NAME
        normal.font.size = Pt(BODY_SIZE)
        normal.font.color.rgb = _rgb(theme.INK)
        normal.paragraph_format.space_after = Pt(0)
        normal.paragraph_format.space_before = Pt(0)

    # ---------------------------------------------------------------- flow
    def render(self):
        first = True
        for spec in self.spec["blocks"]:
            kind = spec["type"]
            if kind == "page_break":
                self.doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
                continue
            # A negative gap means the reference drew overlapping boxes. Word
            # cannot overlap paragraphs, so the gap is clamped here.
            gap = max(0.0, float(spec.get("gap", theme.GAP.get(kind, 0.0))))
            self._emit(kind, spec, gap)
            first = False
        return self.doc

    def _emit(self, kind, spec, gap):
        handler = getattr(self, "_b_" + kind, None)
        if handler is None:
            raise ValueError("unknown block type: %r" % kind)
        handler(spec, gap)

    # ------------------------------------------------------------- blocks
    def _b_band(self, spec, gap):
        p = self.doc.add_paragraph()
        _set_spacing(p, theme.BAND_TITLE[1], before=gap, after=0)
        _shade(p, self.th["primary"])
        _add_runs(p, spec["text"], theme.BAND_TITLE[0], theme.WHITE, bold_default=True)
        p.paragraph_format.left_indent = Pt(10)
        p.paragraph_format.right_indent = Pt(10)
        if spec.get("subtitle"):
            sp = self.doc.add_paragraph()
            _set_spacing(sp, theme.BAND_SUB[1], before=2, after=0)
            _shade(sp, self.th["primary"])
            _add_runs(sp, spec["subtitle"], theme.BAND_SUB[0], theme.WHITE)
            sp.paragraph_format.left_indent = Pt(10)
            sp.paragraph_format.right_indent = Pt(10)

    def _b_h2(self, spec, gap):
        p = self.doc.add_paragraph()
        _set_spacing(p, theme.H2[1], before=gap + 4, after=2)
        _add_runs(p, spec["text"], theme.H2[0], self.th["primary"], bold_default=True)

    def _b_h3(self, spec, gap):
        p = self.doc.add_paragraph()
        _set_spacing(p, theme.H3[1], before=gap + 2, after=2)
        _add_runs(p, spec["text"], theme.H3[0], theme.INK, bold_default=True)

    def _b_p(self, spec, gap):
        size = spec.get("size", BODY_SIZE)
        leading = spec.get("leading", BODY_LEADING)
        p = self.doc.add_paragraph()
        _set_spacing(p, leading, before=gap, after=0)
        _add_runs(p, spec["text"], size, spec.get("color", theme.INK))

    def _b_note(self, spec, gap):
        size = spec.get("size", theme.NOTE[0])
        leading = spec.get("leading", theme.NOTE[1])
        p = self.doc.add_paragraph()
        _set_spacing(p, leading, before=gap, after=0)
        _add_runs(p, spec["text"], size, spec.get("color", theme.INK))

    def _b_bullets(self, spec, gap):
        size = spec.get("size", BODY_SIZE)
        leading = spec.get("leading", BODY_LEADING)
        first = True
        for item in spec["items"]:
            p = self.doc.add_paragraph()
            _set_spacing(p, leading, before=(gap if first else 1), after=0)
            p.paragraph_format.left_indent = Pt(12)
            p.paragraph_format.first_line_indent = Pt(-10)
            bullet = p.add_run("\u2022 ")
            bullet.font.name = FONT_NAME
            bullet.font.size = Pt(size)
            bullet.font.color.rgb = _rgb(theme.INK)
            _add_runs(p, item, size, theme.INK)
            first = False

    def _b_callout(self, spec, gap):
        """Render the callout as a 1x1 table so the box encloses every line."""
        bg, border = theme.CALLOUTS[spec.get("variant", "note")]
        size = spec.get("size", BODY_SIZE)
        leading = spec.get("leading", BODY_LEADING)

        self._spacer(gap)

        table = self.doc.add_table(rows=1, cols=1)
        table.alignment = WD_TABLE_ALIGNMENT.LEFT
        table.autofit = False
        dk.set_table_borders(table, color=border.lstrip("#"), size=6)
        cell = table.cell(0, 0)
        cell.width = Pt(theme.CONTENT_W)
        dk.set_cell_shading(cell, bg)
        # vertical padding
        cell._tc.get_or_add_tcPr().append(_pad_element())

        first = cell.paragraphs[0]
        _set_spacing(first, leading, before=0, after=0)
        first.paragraph_format.left_indent = Pt(theme.CALLOUT_PAD_X)
        first.paragraph_format.right_indent = Pt(theme.CALLOUT_PAD_X)

        def new_para():
            p = cell.add_paragraph()
            _set_spacing(p, leading, before=1, after=0)
            p.paragraph_format.left_indent = Pt(theme.CALLOUT_PAD_X)
            p.paragraph_format.right_indent = Pt(theme.CALLOUT_PAD_X)
            return p

        if spec.get("title"):
            _add_runs(first, spec["title"], size, theme.INK, bold_default=True)
            first = None
        if spec.get("text"):
            p = first if first is not None else new_para()
            _add_runs(p, spec["text"], size, theme.INK)
            first = None
        for item in spec.get("items", []):
            p = first if first is not None else new_para()
            p.paragraph_format.left_indent = Pt(theme.CALLOUT_PAD_X + 12)
            p.paragraph_format.first_line_indent = Pt(-10)
            bullet = p.add_run("\u2022 ")
            bullet.font.name = FONT_NAME
            bullet.font.size = Pt(size)
            bullet.font.color.rgb = _rgb(theme.INK)
            _add_runs(p, item, size, theme.INK)
            first = None
        if first is not None:
            first.text = ""

    def _b_table(self, spec, gap):
        self._table(spec, gap, fillable=False)

    def _b_filltable(self, spec, gap):
        self._table(spec, gap, fillable=True)

    def _table(self, spec, gap, fillable):
        size = spec.get("size", 8.2)
        leading = spec.get("leading", size + 3.0)
        header = spec.get("header")
        rows = spec.get("rows", [])
        ncols = len(spec["widths"])
        total_w = theme.CONTENT_W

        self._spacer(gap)

        table = self.doc.add_table(rows=0, cols=ncols)
        table.alignment = WD_TABLE_ALIGNMENT.LEFT
        table.autofit = False
        dk.set_table_borders(table, color=theme.GRID.lstrip("#"))

        widths = [w / sum(spec["widths"]) * total_w for w in spec["widths"]]

        def fill_row(values, is_header, height):
            row = table.add_row()
            row.height = Pt(height)
            for ci in range(ncols):
                cell = row.cells[ci]
                cell.width = Pt(widths[ci])
                p = cell.paragraphs[0]
                _set_spacing(p, leading, before=0, after=0)
                val = "" if ci >= len(values) or values[ci] is None else str(values[ci])
                if val:
                    _add_runs(p, val, size,
                              theme.WHITE if is_header else theme.INK,
                              bold_default=is_header or ci in set(spec.get("bold_cols", [0])))
                if is_header:
                    dk.set_cell_shading(cell, self.th["primary"])
                elif fillable:
                    dk.set_cell_shading(cell, theme.WHITE)
                else:
                    dk.set_cell_shading(cell, theme.WHITE)
        if header:
            fill_row(header, True, spec.get("row_heights", [None])[0]
                     if spec.get("row_heights") else leading + 6)
            dk.set_repeat_header(table.rows[0])
        heights = spec.get("row_heights") or []
        off = 1 if header else 0
        for ri, values in enumerate(rows):
            h = heights[ri + off] if ri + off < len(heights) else leading + 6
            fill_row(values, False, h)
    def _b_questions(self, spec, gap):
        size = spec.get("size", BODY_SIZE)
        leading = spec.get("leading", BODY_LEADING)
        q_gap = spec.get("q_gap", 6.0)
        opt_gap = spec.get("opt_gap", 2.0)
        first = True
        for item in spec["items"]:
            p = self.doc.add_paragraph()
            _set_spacing(p, leading, before=(gap if first else q_gap), after=0)
            _add_runs(p, "<b>%s</b> %s" % (item["n"], item["q"]), size, theme.INK)
            first = False
            for opt in item.get("opts", []):
                op = self.doc.add_paragraph()
                _set_spacing(op, leading, before=opt_gap, after=0)
                op.paragraph_format.left_indent = Pt(18)
                _add_runs(op, opt, size, theme.INK)

    def _spacer(self, gap):
        if gap <= 0:
            return
        p = self.doc.add_paragraph()
        _set_spacing(p, 1, before=gap, after=0)


# ------------------------------------------------------------------ api
def render_file(content_path, out_path):
    with open(content_path, encoding="utf-8") as fh:
        spec = json.load(fh)
    doc = DocxRenderer(spec).render()
    out_dir = os.path.dirname(os.path.abspath(out_path))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    doc.save(out_path)
    return out_path


def to_pdf(docx_path, out_dir=None):
    """Convert the .docx to PDF with LibreOffice. Returns the PDF path."""
    import shutil
    import subprocess
    soffice = shutil.which("soffice.com") or shutil.which("soffice")
    if not soffice:
        for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)")):
            if not base:
                continue
            cand = os.path.join(base, "LibreOffice", "program", "soffice.com")
            if os.path.exists(cand):
                soffice = cand
                break
    if not soffice:
        raise RuntimeError("LibreOffice (soffice) not found")
    out_dir = out_dir or os.path.dirname(os.path.abspath(docx_path))
    subprocess.run([soffice, "--headless", "--convert-to", "pdf",
                    "--outdir", out_dir, docx_path], check=True,
                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    pdf = os.path.splitext(docx_path)[0] + ".pdf"
    if not os.path.exists(pdf):
        raise RuntimeError("conversion produced no PDF: %s" % pdf)
    return pdf


if __name__ == "__main__":
    src = sys.argv[1]
    dst = sys.argv[2]
    render_file(src, dst)
    print(dst)
