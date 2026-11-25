"""Block renderers. Each block is measured (height in points) and then drawn
with its top edge at a given page-space y (measured from the page top).
"""
from reportlab.lib.colors import HexColor

from . import theme
from . import text as T


ASC_GLYPH = 0.76   # baseline sits this far below the glyph-box top, per em


def _delta(size, leading):
    """Distance from a block's top to the first line's glyph-box top.

    Content specs store the glyph-box top of the first line as the block top,
    so no leading offset is applied.
    """
    return 0.0


class Block:
    kind = "block"

    def __init__(self, spec, th):
        self.spec = spec
        self.th = th
        self.height = 0.0

    def measure(self):
        return self.height

    def draw(self, c, x, y):
        raise NotImplementedError


# --------------------------------------------------------------- bands
class Band(Block):
    kind = "band"

    def __init__(self, spec, th):
        super().__init__(spec, th)
        self.fill = HexColor(spec.get("fill") or th["primary"])
        self.title = T.RichText(spec["text"], theme.BAND_TITLE[0], bold=True)
        self.sub = (T.RichText(spec["subtitle"], theme.BAND_SUB[0])
                    if spec.get("subtitle") else None)
        self.height = 50.0 if self.sub else 33.0

    def draw(self, c, x, y):
        c.setFillColor(self.fill)
        c.rect(x, theme.PAGE_H - y - self.height, theme.CONTENT_W, self.height,
               stroke=0, fill=1)
        c.setFillColor(HexColor(theme.WHITE))
        top = y + 53.88 - 42.52
        for line in self.title.wrap(theme.CONTENT_W - 20):
            T.draw_line(c, line, x + 10, top + theme.BAND_TITLE[0] * 0.76)
            top += theme.BAND_TITLE[1]
        if self.sub:
            c.setFillColor(HexColor(theme.WHITE))
            top = y + 75.06 - 42.52
            for line in self.sub.wrap(theme.CONTENT_W - 20):
                T.draw_line(c, line, x + 10, top + theme.BAND_SUB[0] * 0.76)
                top += theme.BAND_SUB[1]


# --------------------------------------------------------------- headings
class Heading(Block):
    def __init__(self, spec, th, kind="h2"):
        super().__init__(spec, th)
        self.kind = kind
        self.size, self.leading = theme.H2 if kind == "h2" else theme.H3
        self.rt = T.RichText(spec["text"], self.size, bold=True)
        self.lines = self.rt.wrap(theme.CONTENT_W)
        self.height = len(self.lines) * self.leading
        self.hang = spec.get("hang", 0)
        self.color = th["primary"] if kind == "h2" else theme.INK

    def draw(self, c, x, y):
        c.setFillColor(HexColor(self.color))
        wt = theme.CONTENT_W
        for i, line in enumerate(self.lines):
            top = y + i * self.leading + _delta(self.size, self.leading)
            T.draw_line(c, line, x, top + self.size * 0.76)


# --------------------------------------------------------------- paragraph
class Para(Block):
    kind = "p"

    def __init__(self, spec, th):
        super().__init__(spec, th)
        self.size, self.leading = spec.get("size", theme.BODY[0]), spec.get("leading", theme.BODY[1])
        self.rt = T.RichText(spec["text"], self.size)
        self.indent = spec.get("indent", 0)
        self.first = spec.get("first_indent", 0)
        self.width = theme.CONTENT_W - self.indent
        self.lines = T.RichText(spec["text"], self.size).wrap(self.width - self.first)
        self.height = len(self.lines) * self.leading

    def draw(self, c, x, y):
        c.setFillColor(HexColor(self.spec.get("color", theme.INK)))
        for i, line in enumerate(self.lines):
            top = y + i * self.leading + _delta(self.size, self.leading)
            T.draw_line(c, line, x + self.indent + (self.first if i == 0 else 0),
                        top + self.size * 0.76)


# --------------------------------------------------------------- bullets
class Bullets(Block):
    kind = "bullets"

    def __init__(self, spec, th):
        super().__init__(spec, th)
        self.size = spec.get("size", theme.BODY[0])
        self.leading = spec.get("leading", theme.BODY[1])
        self.indent = spec.get("indent", 12)
        self.bullet_indent = spec.get("bullet_indent", 2)
        self.gap_inner = spec.get("gap_inner", 1.0)
        self.items = [T.RichText(t, self.size).wrap(theme.CONTENT_W - self.indent)
                      for t in spec["items"]]
        self.height = (sum(len(it) for it in self.items) * self.leading
                       + self.gap_inner * (len(self.items) - 1))

    def draw(self, c, x, y):
        c.setFillColor(HexColor(theme.INK))
        cursor = y
        for it in self.items:
            for i, line in enumerate(it):
                top = cursor + i * self.leading + _delta(self.size, self.leading)
                T.draw_line(c, line, x + self.indent, top + self.size * 0.76)
                if i == 0:
                    c.setFont(theme.BULLET_FONT, theme.BULLET_SIZE)
                    c.drawString(x + self.bullet_indent,
                                 theme.PAGE_H - (top + self.size * 0.76),
                                 "\u2022")
            cursor += len(it) * self.leading + self.gap_inner


# --------------------------------------------------------------- callout
class Callout(Block):
    kind = "callout"

    def __init__(self, spec, th):
        super().__init__(spec, th)
        bg, border = theme.CALLOUTS[spec.get("variant", "note")]
        self.bg, self.border = HexColor(bg), HexColor(border)
        self.size, self.leading = spec.get("size", theme.BODY[0]), spec.get("leading", theme.BODY[1])
        self.gap_inner = spec.get("gap_inner", 1.0)
        self.items = [T.RichText(t, self.size).wrap(theme.CONTENT_W - 24)
                      for t in spec.get("items", [])]
        pad_w = theme.CONTENT_W - 2 * theme.CALLOUT_PAD_X

        # inline mode: bold lead-in and body share one wrapped paragraph
        self.para = None
        self.title = None
        if not self.items:
            body = spec.get("text") or ""
            if spec.get("title"):
                body = f"<b>{spec['title'].rstrip(':')}:</b> {body}"
            self.para = T.RichText(body, self.size).wrap(pad_w)
        elif spec.get("title"):
            self.title = T.RichText(spec["title"], self.size, bold=True).wrap(pad_w)

        h = theme.CALLOUT_PAD_TOP
        h += len(self.para) * self.leading if self.para else 0
        h += len(self.title) * self.leading if self.title else 0
        if self.items:
            h += sum(len(it) for it in self.items) * self.leading + self.gap_inner * (len(self.items) - 1)
        self.height = h + theme.CALLOUT_PAD_BOTTOM

    def draw(self, c, x, y):
        c.setFillColor(self.bg)
        c.setStrokeColor(self.border)
        c.setLineWidth(theme.CALLOUT_RULE_W)
        c.rect(x, theme.PAGE_H - y - self.height, theme.CONTENT_W, self.height,
               stroke=1, fill=1)
        c.setFillColor(HexColor(theme.INK))
        pad = theme.CALLOUT_PAD_X
        cursor = y + theme.CALLOUT_PAD_TOP
        if self.title:
            for line in self.title:
                top = cursor + _delta(self.size, self.leading)
                T.draw_line(c, line, x + pad, top + self.size * 0.76)
                cursor += self.leading
        if self.para:
            for line in self.para:
                top = cursor + _delta(self.size, self.leading)
                T.draw_line(c, line, x + pad, top + self.size * 0.76)
                cursor += self.leading
        for it in self.items:
            for i, line in enumerate(it):
                top = cursor + i * self.leading + _delta(self.size, self.leading)
                T.draw_line(c, line, x + pad + 12, top + self.size * 0.76)
                if i == 0:
                    c.setFont(theme.BULLET_FONT, theme.BULLET_SIZE)
                    c.drawString(x + pad + 2,
                                 theme.PAGE_H - (top + self.size * 0.76),
                                 "\u2022")
            cursor += len(it) * self.leading + self.gap_inner


# --------------------------------------------------------------- table
class Table(Block):
    kind = "table"

    def __init__(self, spec, th):
        super().__init__(spec, th)
        self.size = spec.get("size", 8.2)
        self.leading = spec.get("leading", self.size + 3.0)
        self.bold_cols = set(spec.get("bold_cols", [0]))
        self.widths = spec["widths"]
        total = sum(self.widths)
        self.cols = [w / total * theme.CONTENT_W for w in self.widths]
        self.header = spec.get("header")
        self.rows = spec["rows"]
        self.pad = spec.get("pad", 6.0)
        self.th.setdefault("_tables", 0)
        self._layout()

    def _layout(self):
        self.rowdata = []
        data = ([self.header] if self.header else []) + self.rows
        heights = self.spec.get("row_heights") or []
        for ri, row in enumerate(data):
            cells = []
            nlines = 1
            for ci, val in enumerate(row):
                val = "" if val is None else str(val)
                lines = T.RichText(val, self.size).wrap(self.cols[ci] - 2 * theme.TABLE_PAD_H)
                nlines = max(nlines, len(lines))
                cells.append(lines)
            h = heights[ri] if ri < len(heights) else 6.0 + nlines * self.leading
            self.rowdata.append({"h": h, "cells": cells, "header": self.header is not None and ri == 0})
        self.height = sum(r["h"] for r in self.rowdata)

    def draw(self, c, x, y):
        c.setLineWidth(theme.TABLE_GRID_W)
        cursor = y
        body_index = 0
        for row in self.rowdata:
            if row["header"]:
                c.setFillColor(HexColor(self.th["primary"]))
            else:
                c.setFillColor(HexColor(theme.WHITE if body_index % 2 == 0 else theme.ZEBRA))
                body_index += 1
            c.rect(x, theme.PAGE_H - cursor - row["h"], theme.CONTENT_W, row["h"],
                   stroke=0, fill=1)
            c.setStrokeColor(HexColor(theme.GRID))
            c.setLineWidth(theme.TABLE_GRID_W)
            c.line(x, theme.PAGE_H - cursor, x + theme.CONTENT_W, theme.PAGE_H - cursor)
            c.line(x, theme.PAGE_H - cursor - row["h"], x + theme.CONTENT_W,
                   theme.PAGE_H - cursor - row["h"])
            cx = x
            for ci, cell in enumerate(row["cells"]):
                if ci:
                    c.line(cx, theme.PAGE_H - cursor, cx, theme.PAGE_H - cursor - row["h"])
                cx += self.cols[ci]
                for i, line in enumerate(cell):
                    base = cursor + (i + 1) * self.leading
                    bold = row["header"] or ci in self.bold_cols
                    if bold:
                        line = [(t, theme.FONT_B, sz, ri, o) for t, f, sz, ri, o in line]
                    c.setFillColor(HexColor(theme.WHITE if row["header"] else theme.INK))
                    T.draw_line(c, line, cx - self.cols[ci] + theme.TABLE_PAD_H, base)
            cursor += row["h"]
        c.setStrokeColor(HexColor(theme.GRID))
        c.setLineWidth(theme.TABLE_GRID_W)
        c.line(x, theme.PAGE_H - cursor, x + theme.CONTENT_W, theme.PAGE_H - cursor)
        c.line(x, theme.PAGE_H - y, x, theme.PAGE_H - cursor)
        c.line(x + theme.CONTENT_W, theme.PAGE_H - y, x + theme.CONTENT_W, theme.PAGE_H - cursor)


# --------------------------------------------------------------- fill-in table
class FillTable(Table):
    kind = "filltable"

    def __init__(self, spec, th):
        spec = dict(spec)
        spec.setdefault("size", 8.6)
        spec.setdefault("leading", 11.6)
        super().__init__(spec, th)
        self.blank_h = spec.get("row_height", 22.0)
        for row in self.rowdata:
            if not row["header"]:
                row["h"] = self.blank_h
        self.height = sum(r["h"] for r in self.rowdata)


# --------------------------------------------------------------- questions
class Questions(Block):
    kind = "questions"

    def __init__(self, spec, th):
        super().__init__(spec, th)
        self.size = spec.get("size", theme.BODY[0])
        self.leading = spec.get("leading", theme.BODY[1])
        self.q_gap = spec.get("q_gap", 6.0)
        self.opt_gap = spec.get("opt_gap", 2.0)
        self.blocks = []
        first = True
        for item in spec["items"]:
            q = T.RichText(f"<b>{item['n']}</b> {item['q']}", self.size)
            qlines = q.wrap(theme.CONTENT_W - 16)
            opts = [T.RichText(o, self.size).wrap(theme.CONTENT_W - 18)
                    for o in item.get("opts", [])]
            gap = 0 if first else self.q_gap
            first = False
            h = gap + len(qlines) * self.leading
            if opts:
                h += self.opt_gap
                h += sum(len(o) for o in opts) * self.leading
            self.blocks.append({"gap": gap, "qlines": qlines, "opts": opts, "h": h})
        self.height = sum(b["h"] for b in self.blocks)

    def draw(self, c, x, y):
        c.setFillColor(HexColor(theme.INK))
        cursor = y
        for b in self.blocks:
            cursor += b["gap"]
            for i, line in enumerate(b["qlines"]):
                top = cursor + i * self.leading + _delta(self.size, self.leading)
                if i == 0:
                    T.draw_line(c, line, x, top + self.size * 0.76)
                else:
                    T.draw_line(c, line, x + 16, top + self.size * 0.76)
            cursor += len(b["qlines"]) * self.leading
            if b["opts"]:
                cursor += self.opt_gap
                for opt in b["opts"]:
                    for i, line in enumerate(opt):
                        top = cursor + i * self.leading + _delta(self.size, self.leading)
                        T.draw_line(c, line, x + 18, top + self.size * 0.76)
                    cursor += len(opt) * self.leading


# --------------------------------------------------------------- note
class Note(Block):
    kind = "note"

    def __init__(self, spec, th):
        super().__init__(spec, th)
        self.size = spec.get("size", theme.NOTE[0])
        self.leading = spec.get("leading", theme.NOTE[1])
        self.lines = T.RichText(spec["text"], self.size).wrap(theme.CONTENT_W)
        self.height = len(self.lines) * self.leading

    def draw(self, c, x, y):
        c.setFillColor(HexColor(self.spec.get("color", theme.INK)))
        for i, line in enumerate(self.lines):
            top = y + i * self.leading + _delta(self.size, self.leading)
            T.draw_line(c, line, x, top + self.size * 0.76)


# --------------------------------------------------------------- registry
REGISTRY = {
    "band": Band,
    "h2": lambda s, t: Heading(s, t, "h2"),
    "h3": lambda s, t: Heading(s, t, "h3"),
    "p": Para,
    "bullets": Bullets,
    "callout": Callout,
    "table": Table,
    "filltable": FillTable,
    "questions": Questions,
    "note": Note,
}


def make(spec, th):
    return REGISTRY[spec["type"]](spec, th)
