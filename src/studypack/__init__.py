"""studypack - a reusable template for Indonesian school study-pack PDFs.

Two renderers share one JSON content model:

    studypack.render      ReportLab canvas, pixel-faithful to the originals
    studypack.docx_render docx-agent-kit -> .docx, the editable path

Quick start::

    from studypack import render_file
    render_file("content/ekonomi_susulan.json", "out/ekonomi.pdf")
"""
from . import theme
from . import text
from . import blocks
from . import render
from . import extract

__version__ = "1.0.0"
__all__ = ["theme", "text", "blocks", "render", "extract", "render_file",
           "build_document", "__version__"]

render_file = render.render_file
build_document = extract.build_document
