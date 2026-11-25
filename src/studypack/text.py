"""Rich-text engine: parse <b>/<i>/<super>/<sub> markup, wrap like ReportLab,
draw at explicit baselines on a ReportLab canvas.
"""
import os
import re

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from . import theme

# ------------------------------------------------------------------ fonts
_FONT_FILES = {
    "DejaVuSans": "DejaVuSans.ttf",
    "DejaVuSans-Bold": "DejaVuSans-Bold.ttf",
    "DejaVuSans-Oblique": "DejaVuSans-Oblique.ttf",
}
_SEARCH = [
    # vendored copies ship with the package, so the repo works offline
    os.path.join(os.path.dirname(__file__), "fonts"),
    r"C:\Windows\Fonts",
    "/usr/share/fonts/truetype/dejavu",
    "/Library/Fonts",
    "/System/Library/Fonts",
]


def register_fonts():
    if "DejaVuSans" in pdfmetrics.getRegisteredFontNames():
        return
    for name, fn in _FONT_FILES.items():
        for d in _SEARCH:
            p = os.path.join(d, fn)
            if os.path.exists(p):
                pdfmetrics.registerFont(TTFont(name, p))
                break
        else:
            raise RuntimeError(f"font not found: {fn} (looked in {_SEARCH})")


register_fonts()

# The reference generator broke lines ~0.4% wider than the raw TTF advance
# widths, so the wrap limit is scaled by the same factor to reproduce the
# original line breaks exactly.
WRAP_SCALE = 0.996

SUPER_RATIO = 0.8
SUPER_RISE = 0.33
SUB_RISE = 0.12

_TAG = re.compile(r"(</?[bi]>|</?super>|</?sub>)")


def _font_for(bold, italic):
    if bold:
        return theme.FONT_B
    if italic:
        return theme.FONT_I
    return theme.FONT


class RichText:
    """A parsed markup string: list of runs (text, font, size, rise)."""

    def __init__(self, markup, size, bold=False):
        self.runs = self._parse(markup, size, bold)

    @staticmethod
    def _parse(markup, size, bold_default):
        runs = []
        bold, ital, script, depth = bold_default, False, None, 0
        for piece in _TAG.split(str(markup)):
            if not piece:
                continue
            if piece == "<b>":
                bold = True
                continue
            if piece == "</b>":
                bold = bold_default
                continue
            if piece == "<i>":
                ital = True
                continue
            if piece == "</i>":
                ital = False
                continue
            if piece == "<super>":
                script, depth = "super", depth + 1
                continue
            if piece == "</super>":
                depth = max(0, depth - 1)
                script = "super" if depth else None
                continue
            if piece == "<sub>":
                script, depth = "sub", depth + 1
                continue
            if piece == "</sub>":
                depth = max(0, depth - 1)
                script = "sub" if depth else None
                continue
            sz = size * (SUPER_RATIO ** depth) if depth else size
            rise = 0.0
            if script == "super":
                rise = SUPER_RISE * sz
            elif script == "sub":
                rise = -SUB_RISE * sz
            runs.append({"t": piece, "f": _font_for(bold, ital), "s": sz, "r": rise})
        return runs

    # -------------------------------------------------------------- layout
    def tokens(self):
        """Stream of (text, font, size, rise, is_space) tokens."""
        out = []
        for run in self.runs:
            for part in re.findall(r"\S+|\s+", run["t"]):
                out.append((part, run["f"], run["s"], run["r"], part.isspace()))
        return out

    def wrap(self, width):
        """Greedy wrap -> list of lines; each line is a list of
        (text, font, size, rise, x_offset)."""
        width = width / WRAP_SCALE
        lines, cur, cur_w, pending = [], [], 0.0, None
        for text, font, size, rise, is_space in self.tokens():
            w = pdfmetrics.stringWidth(text, font, size)
            if is_space:
                pending = (text, font, size, rise, w)
                continue
            if cur and cur_w + (pending[4] if pending else 0) + w > width + 1e-6:
                lines.append(cur)
                cur, cur_w, pending = [], 0.0, None
            if cur and pending:
                cur.append((pending[0], pending[1], pending[2], pending[3], cur_w))
                cur_w += pending[4]
                pending = None
            if not cur and pending:          # line started with a space: drop it
                pending = None
            cur.append((text, font, size, rise, cur_w))
            cur_w += w
        if cur:
            lines.append(cur)
        return lines or [[]]

    @staticmethod
    def line_width(line):
        w = 0.0
        for text, font, size, rise, off in line:
            w = max(w, off + pdfmetrics.stringWidth(text, font, size))
        return w


def draw_line(c, line, x, baseline_top):
    """baseline_top is the baseline y measured from the *top* of the page."""
    for text, font, size, rise, off in line:
        c.setFont(font, size)
        c.drawString(x + off, theme.PAGE_H - (baseline_top - rise), text)


def plain(markup):
    return re.sub(r"</?[bi]>|</?super>|</?sub>", "", str(markup))
