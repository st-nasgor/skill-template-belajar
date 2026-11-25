"""Document flow engine: JSON content -> PDF via ReportLab canvas."""
import os

from reportlab.lib.colors import HexColor
from reportlab.pdfgen import canvas

from . import theme
from . import text as T
from . import blocks as B

# Fixed timestamp so two renders of the same content are byte-identical.
# ReportLab defaults to "now", which would change the /CreationDate and the
# document id on every run.
FIXED_TIMESTAMP = (2000, 1, 1, 0, 0, 0)


class DocRenderer:
    def __init__(self, spec, out_path):
        self.spec = spec
        self.meta = spec.get("meta", {})
        self.th = dict(theme.THEMES[self.meta.get("theme", "amber")])
        self.out = out_path
        self.c = canvas.Canvas(out_path, pagesize=(theme.PAGE_W, theme.PAGE_H),
                               invariant=1)
        self.c.setTitle(self.meta.get("title", ""))
        self.c.setCreator("studypack")
        self.c.setProducer("studypack")
        self.page = 0
        self._new_page()

    # ---------------------------------------------------------------- page
    def _new_page(self):
        if self.page:
            self._footer()
            self.c.showPage()
        self.page += 1
        self._footer_pending = True

    def _footer(self):
        c = self.c
        T.register_fonts()
        c.setFillColor(HexColor(theme.MUTED))
        c.setFont(theme.FONT, theme.FOOTER_SIZE)
        c.drawString(theme.MARGIN_X,
                     theme.PAGE_H - theme.FOOTER_BASELINE,
                     self.meta.get("footer", ""))
        label = f"{self.meta.get('page_word', 'Hal.')} {self.page}"
        c.drawRightString(theme.PAGE_W - theme.MARGIN_X,
                          theme.PAGE_H - theme.FOOTER_BASELINE, label)

    # ---------------------------------------------------------------- flow
    def render(self):
        top = theme.TOP_Y
        first = True
        for spec in self.spec["blocks"]:
            if spec["type"] == "page_break":
                self._new_page()
                top, first = theme.TOP_Y, True
                continue
            blk = B.make(spec, self.th)
            gap = float(spec.get("gap", theme.GAP.get(spec["type"], 0.0)))
            if first:
                gap = max(gap, 0.0)
            y = top + gap
            if not first and y + blk.height > theme.BOTTOM_Y:
                self._new_page()
                y, first = theme.TOP_Y, True
            blk.draw(self.c, theme.MARGIN_X, y)
            top = y + blk.height
            first = False
        self._footer()
        self.c.save()
        return self.page


def render_file(content_path, out_path):
    import json
    with open(content_path, encoding="utf-8") as fh:
        spec = json.load(fh)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    return DocRenderer(spec, out_path).render()
