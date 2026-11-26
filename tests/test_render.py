"""Rendering tests: both renderers must produce the expected page count."""
import json
import os
import shutil
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

import pymupdf  # noqa: E402

from studypack import render  # noqa: E402

CONTENT_DIR = os.path.join(ROOT, "content")
OUT_DIR = os.path.join(ROOT, "out", "pytest")

# page counts of the two source documents this template was reverse
# engineered from; a regression here means the flow engine drifted.
EXPECTED_PAGES = {
    "ekonomi_susulan.json": 10,
    "kimia_psas_ganjil.json": 12,
}


def soffice():
    exe = shutil.which("soffice.com") or shutil.which("soffice")
    if exe:
        return exe
    for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)")):
        if base:
            cand = os.path.join(base, "LibreOffice", "program", "soffice.com")
            if os.path.exists(cand):
                return cand
    return None


@pytest.mark.parametrize("name,pages", sorted(EXPECTED_PAGES.items()))
def test_pdf_page_count(name, pages):
    os.makedirs(OUT_DIR, exist_ok=True)
    out = os.path.join(OUT_DIR, name.replace(".json", ".pdf"))
    n = render.render_file(os.path.join(CONTENT_DIR, name), out)
    assert n == pages, "renderer reported %d pages, expected %d" % (n, pages)
    doc = pymupdf.open(out)
    assert len(doc) == pages
    assert doc[0].rect.width == pytest.approx(595.2756, abs=0.01)
    assert doc[0].rect.height == pytest.approx(841.8898, abs=0.01)
    doc.close()


@pytest.mark.parametrize("name,pages", sorted(EXPECTED_PAGES.items()))
def test_pdf_has_footer_on_every_page(name, pages):
    os.makedirs(OUT_DIR, exist_ok=True)
    out = os.path.join(OUT_DIR, name.replace(".json", ".pdf"))
    render.render_file(os.path.join(CONTENT_DIR, name), out)
    doc = pymupdf.open(out)
    for i, page in enumerate(doc):
        txt = page.get_text()
        assert "Hal. %d" % (i + 1) in txt, "missing footer on page %d" % (i + 1)
    doc.close()


@pytest.mark.parametrize("name", sorted(EXPECTED_PAGES))
def test_docx_renderer_writes_a_file(name):
    from studypack import docx_render
    os.makedirs(OUT_DIR, exist_ok=True)
    out = os.path.join(OUT_DIR, name.replace(".json", ".docx"))
    docx_render.render_file(os.path.join(CONTENT_DIR, name), out)
    assert os.path.getsize(out) > 5000


@pytest.mark.skipif(soffice() is None, reason="LibreOffice not installed")
@pytest.mark.parametrize("name,pages", sorted(EXPECTED_PAGES.items()))
def test_docx_to_pdf_page_count(name, pages):
    from studypack import docx_render
    os.makedirs(OUT_DIR, exist_ok=True)
    docx_path = os.path.join(OUT_DIR, name.replace(".json", ".docx"))
    docx_render.render_file(os.path.join(CONTENT_DIR, name), docx_path)
    pdf = docx_render.to_pdf(docx_path, OUT_DIR)
    doc = pymupdf.open(pdf)
    # LibreOffice's line breaking and table pagination differ from ReportLab.
    # Dense chemistry content can add up to 6 pages; it must not collapse or
    # explode beyond that range. ReportLab page counts are exact above.
    assert pages <= len(doc) <= pages + 6, \
        "docx->pdf produced %d pages, expected ~%d" % (len(doc), pages)
    doc.close()


def test_render_is_deterministic(tmp_path):
    a = tmp_path / "a.pdf"
    b = tmp_path / "b.pdf"
    src = os.path.join(CONTENT_DIR, "ekonomi_susulan.json")
    render.render_file(src, str(a))
    render.render_file(src, str(b))
    assert a.read_bytes() == b.read_bytes(), "two renders must be byte-identical"
