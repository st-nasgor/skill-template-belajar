"""Reverse-engineer a reference study-pack PDF into the template content JSON.

Structure is inferred from the drawing primitives (bands, callout boxes, table
row bounds, grid lines) plus span metrics (font size / weight / colour), which
is exactly how the original generator laid the document out.
"""
import json
import re
import sys

import pymupdf

from . import theme
from . import blocks as B

BULLET = "\u2022"
ZEBRA_FILLS = {(1.0, 1.0, 1.0), (0.9765, 0.9804, 0.9843)}
CALLOUT_FILLS = {}
for _name, (_bg, _bd) in theme.CALLOUTS.items():
    CALLOUT_FILLS[_bg] = _name


def callout_variant(hexcolor):
    for bg, name in CALLOUT_FILLS.items():
        if near_hex(hexcolor, bg):
            return name
    return None


def near_hex(a, b, tol=3):
    ia = tuple(int(a[i:i + 2], 16) for i in (1, 3, 5))
    ib = tuple(int(b[i:i + 2], 16) for i in (1, 3, 5))
    return all(abs(x - y) <= tol for x, y in zip(ia, ib))


def hx(rgb):
    return "#%02X%02X%02X" % tuple(int(round(c * 255)) for c in rgb)


def near(rgb, target, tol=0.006):
    t = tuple(int(target[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return all(abs(a - b) < tol for a, b in zip(rgb, t))


def spans_of(page):
    out = []
    for b in page.get_text("dict")["blocks"]:
        if b["type"] != 0:
            continue
        for l in b["lines"]:
            for s in l["spans"]:
                out.append({
                    "text": s["text"], "font": s["font"], "size": round(s["size"], 2),
                    "color": s["color"], "x0": s["bbox"][0], "y0": s["bbox"][1],
                    "x1": s["bbox"][2], "y1": s["bbox"][3],
                })
    return out


def lines_of(spans):
    """Group spans into visual lines by vertical overlap (handles bullets,
    superscripts and other spans whose boxes are offset from the text)."""
    rows = []
    for s in spans:
        h = max(1e-6, s["y1"] - s["y0"])
        best, best_ov = None, 0.0
        for row in rows:
            ov = min(row["y1"], s["y1"]) - max(row["y0"], s["y0"])
            need = 0.5 * min(h, row["y1"] - row["y0"])
            if ov >= need and ov > best_ov:
                best, best_ov = row, ov
        if best is None:
            rows.append({"y0": s["y0"], "y1": s["y1"], "spans": [s]})
        else:
            best["spans"].append(s)
            best["y0"] = min(best["y0"], s["y0"])
            best["y1"] = max(best["y1"], s["y1"])
    rows.sort(key=lambda r: r["y0"])
    for r in rows:
        r["spans"].sort(key=lambda s: s["x0"])
        r["x0"] = min(s["x0"] for s in r["spans"])
    return rows


def ty(line):
    """Top of the real text on a visual line (ignores the bullet glyph)."""
    return min((s["y0"] for s in line["spans"] if "DejaVu" in s["font"]),
               default=line["y0"])


def style_of(span):
    f = span["font"]
    b = "Bold" in f
    i = "Oblique" in f or "Italic" in f
    return b, i


def line_markup(line, skip_bullet=True):
    out, cur = [], None
    for s in line["spans"]:
        if skip_bullet and s["text"].strip() in (BULLET, "\u25aa"):
            continue
        if not out and cur is None and not s["text"].strip():
            continue                      # drop bullet/indent filler at line start
        b, i = style_of(s)
        key = (b, i)
        frag = s["text"]
        if cur and cur["key"] == key:
            cur["text"] += frag
        else:
            if cur:
                out.append(cur)
            cur = {"key": key, "text": frag}
    if cur:
        out.append(cur)
    parts = []
    for frag in out:
        t = frag["text"]
        if not t:
            continue
        b, i = frag["key"]
        if b and i:
            t = f"<b><i>{t}</i></b>"
        elif b:
            t = f"<b>{t}</b>"
        elif i:
            t = f"<i>{t}</i>"
        parts.append(t)
    return "".join(parts)


def clean(markup):
    m = re.sub(r"[ \t\u00a0]+", " ", markup)
    m = re.sub(r"</b> <b>", " ", m)
    m = re.sub(r"</i> <i>", " ", m)
    m = re.sub(r"</b> <i><b>", " ", m)
    return m.strip()


def unbold(markup):
    return re.sub(r"</?b>", "", clean(markup))


# ------------------------------------------------------------------ regions
def detect_regions(page, theme_name="amber"):
    regions = []
    rects, verticals = [], []
    for dr in page.get_drawings():
        r = dr["rect"]
        fill = dr.get("fill")
        for it in dr["items"]:
            if it[0] == "l":
                p1, p2 = it[1], it[2]
                if abs(p1.x - p2.x) < 0.01 and abs(p1.y - p2.y) > 1:
                    verticals.append((p1.x, min(p1.y, p2.y), max(p1.y, p2.y)))
        if fill and r.width > 400 and r.height >= 6:
            rects.append({"x0": r.x0, "y0": r.y0, "x1": r.x1, "y1": r.y1,
                          "fill": hx(fill), "h": r.height})
        elif fill and 100 < r.width < 160 and 28 < r.height < 32:
            rects.append({"x0": r.x0, "y0": r.y0, "x1": r.x1, "y1": r.y1,
                          "fill": hx(fill), "h": r.height, "rounded": True})

    # bands
    primary = theme.THEMES[theme_name]["primary"].upper()
    dark = "#111827"
    for r in rects:
        if r.get("rounded"):
            continue
        if (32 <= r["h"] <= 34 or 49 <= r["h"] <= 51) and r["fill"].upper() in (primary, dark):
            regions.append({"kind": "band", **r})

    # callouts
    for r in rects:
        if r.get("rounded"):
            continue
        variant = callout_variant(r["fill"]) if r["h"] > 20 else None
        if variant:
            regions.append({"kind": "callout", "variant": variant, **r})

    # tables: contiguous stack of row rects, split at every header row
    rows = [r for r in rects if not r.get("rounded")
            and 16.5 <= r["h"] <= 41 and r["fill"] not in CALLOUT_FILLS
            and not ((32 <= r["h"] <= 34 or 49 <= r["h"] <= 51)
                     and r["fill"].upper() in (primary, dark))]
    rows.sort(key=lambda r: r["y0"])
    group = []
    for r in rows:
        if group and abs(r["y0"] - group[-1]["y1"]) > 0.6:
            regions.extend(_split_table(group, verticals, primary))
            group = []
        group.append(r)
    if group:
        regions.extend(_split_table(group, verticals, primary))

    # diagram
    # NOTE: circular-flow diagrams are one-off content, not part of the
    # template. Rounded-rectangle clusters are deliberately ignored here.
    regions.sort(key=lambda r: r["y0"])
    return regions, verticals


def _split_table(group, verticals, primary):
    """Split a contiguous run of row rects into one region per header row."""
    header_fills = {primary.upper(), "#111827"}
    subs, cur = [], []
    for r in group:
        if cur and r["fill"].upper() in header_fills and cur[-1]["fill"].upper() not in header_fills:
            subs.append(cur)
            cur = []
        cur.append(r)
    if cur:
        subs.append(cur)
    out = []
    for sub in subs:
        y0, y1 = sub[0]["y0"], sub[-1]["y1"]
        xs = sorted({round(x, 2) for x, a, b in verticals
                     if a <= y0 + 1.2 and b >= y1 - 1.2})
        out.append({"kind": "table", "x0": sub[0]["x0"], "x1": sub[0]["x1"],
                    "y0": y0, "y1": y1, "rows": sub, "col_x": xs,
                    "header_fills": header_fills})
    return out


def _table_region(group, verticals):
    y0, y1 = group[0]["y0"], group[-1]["y1"]
    xs = sorted({round(x, 2) for x, a, b in verticals
                 if a <= y0 + 1 and b >= y1 - 1})
    return {"kind": "table", "x0": group[0]["x0"], "x1": group[0]["x1"],
            "y0": y0, "y1": y1, "rows": group, "col_x": xs}


def region_of(regions, line):
    yc = (line["y0"] + line["y1"]) / 2
    for r in regions:
        if r["y0"] - 1.5 <= yc <= r["y1"] + 1.5:
            return r
    return None


def _cluster_columns(spans):
    """Fallback column detection: cluster cell text left edges."""
    xs = sorted({round(s["x0"], 1) for s in spans})
    groups = []
    for x in xs:
        if groups and x - groups[-1][-1] <= 3.0:
            groups[-1].append(x)
        else:
            groups.append([x])
    starts = [g[0] for g in groups]
    return [round(s - theme.TABLE_PAD_H, 2) for s in starts] + [544.25]


# ------------------------------------------------------------------ tables
def build_table(region, page_spans, theme_name):
    rows = region["rows"]
    xs = region["col_x"]
    if len(xs) < 2:
        xs = _cluster_columns(page_spans)
    out_rows = []
    header = None
    for ri, row in enumerate(rows):
        cells = [[] for _ in xs[:-1]]
        for s in page_spans:
            yc = (s["y0"] + s["y1"]) / 2
            if not (row["y0"] - 1 <= yc <= row["y1"] + 1):
                continue
            ci = 0
            for i in range(len(xs) - 1):
                if xs[i] - 0.6 <= s["x0"] < xs[i + 1] - 0.6:
                    ci = i
                    break
            else:
                ci = len(cells) - 1
            cells[ci].append(s)
        values = []
        for cell in cells:
            cell.sort(key=lambda s: (s["y0"], s["x0"]))
            segs, last_y = [], None
            for s in cell:
                if last_y is None or abs(s["y0"] - last_y) < 0.6:
                    if segs:
                        segs[-1] += s["text"]
                    else:
                        segs.append(s["text"])
                else:
                    segs.append(" " + s["text"])
                last_y = s["y0"]
            values.append(clean("".join(segs)))
        out_rows.append({"y0": row["y0"], "y1": row["y1"],
                         "fill": row["fill"], "values": values})
    primary = theme.THEMES[theme_name]["primary"]
    header_fills = region.get("header_fills") or {primary.upper(), "#111827"}
    widths = [xs[i + 1] - xs[i] for i in range(len(xs) - 1)]
    units = [round(w / sum(widths), 4) for w in widths]
    sizes = {}
    for sp in page_spans:
        key = round(sp["size"], 1)
        sizes[key] = sizes.get(key, 0) + 1
    size = max(sizes.items(), key=lambda kv: kv[1])[0] if sizes else 8.2
    leading = round(size + 3.0, 1)
    subs = []
    cur = []
    for r in out_rows:
        if r["fill"].upper() in header_fills and cur:
            subs.append(cur)
            cur = []
        cur.append(r)
    if cur:
        subs.append(cur)
    specs = []
    for sub in subs:
        hdr = sub[0]["values"] if sub[0]["fill"].upper() in header_fills else None
        body = sub[1:] if hdr else sub
        heights = [round(r["y1"] - r["y0"], 2) for r in sub]
        blank = body and all(not any(str(v).strip() for v in r["values"]) for r in body)
        if blank:
            specs.append({"type": "filltable", "widths": units, "header": hdr,
                          "rows": [r["values"] for r in body], "size": size,
                          "leading": leading, "row_heights": heights})
            continue
        specs.append({"type": "table", "widths": units, "header": hdr,
                      "rows": [r["values"] for r in body], "size": size,
                      "leading": leading, "row_heights": heights})
    return specs


# ------------------------------------------------------------------ blocks
def build_document(pdf_path, theme_name, footer=None):
    doc = pymupdf.open(pdf_path)
    blocks = []
    meta = {"title": "", "subtitle": "", "footer": footer or "", "theme": theme_name,
            "page_word": "Hal."}
    for pno, page in enumerate(doc):
        if pno:
            blocks.append({"type": "page_break"})
        regions, _ = detect_regions(page, theme_name)
        page_spans = spans_of(page)
        lines = lines_of(page_spans)

        # skip page footer
        lines = [l for l in lines if ty(l) < 795]
        consumed = set()

        items = []   # (y, spec)

        # ---- bands
        for r in [r for r in regions if r["kind"] == "band"]:
            inside = [s for s in page_spans if r["y0"] <= s["y0"] < r["y1"]]
            title = "".join(s["text"] for s in inside if s["size"] > 12).strip()
            sub = "".join(s["text"] for s in inside if s["size"] <= 12).strip()
            fill = r["fill"]
            if not meta["title"] and pno == 0:
                meta["title"] = title
                meta["subtitle"] = sub
            items.append((r["y0"], {"type": "band", "text": title, "subtitle": sub or None,
                                    "fill": fill if fill != theme.THEMES[theme_name]["primary"] else None}))
            consumed.update(id(s) for s in inside)

        # ---- callouts
        for r in [r for r in regions if r["kind"] == "callout"]:
            inside = [s for s in page_spans if r["y0"] <= s["y0"] < r["y1"]]
            ilines = lines_of(inside)
            has_bullet = any(s["text"].strip() == BULLET for s in inside)
            spec = {"type": "callout", "variant": r["variant"]}
            if has_bullet:
                title_spans = [s for s in ilines[0]["spans"] if s["text"].strip() != BULLET]
                spec["title"] = clean("".join(s["text"] for s in title_spans))
                spec["items"] = group_bullets(ilines[1:])
            else:
                spec["text"] = clean(join_lines(ilines))
                m = re.match(r"^<b>(.*?)</b>\s*(.*)$", spec["text"], re.S)
                if m:
                    spec["title"] = m.group(1).rstrip(":") + ":"
                    spec["text"] = m.group(2).strip()
            items.append((r["y0"], spec))
            consumed.update(id(s) for s in inside)

        # ---- tables
        for r in [r for r in regions if r["kind"] == "table"]:
            inside = [s for s in page_spans if r["y0"] - 1 <= s["y0"] < r["y1"]]
            for spec in build_table(r, inside, theme_name):
                items.append((r["y0"], spec))
            consumed.update(id(s) for s in inside)

        # ---- free text
        # A line counts as consumed when *any* of its spans belongs to a
        # region. Testing only the first span lets a line that starts outside
        # a region but continues into it survive as free text, which then
        # steals the region's lines and inflates the previous block's height.
        free = [l for l in lines
                if not any(id(s) in consumed for s in l["spans"])]
        blocks_free = group_free(free)
        for top, spec in blocks_free:
            items.append((top, spec))

        items.sort(key=lambda t: t[0])
        prev_bottom = theme.TOP_Y
        first = True
        for y, spec in items:
            blocks.append(spec)
            h = B.make(spec, {"primary": theme.THEMES[theme_name]["primary"]}).measure()
            spec["gap"] = round(y - prev_bottom, 2) if not first else round(y - theme.TOP_Y, 2)
            # The gap can be negative: the reference generator sometimes draws
            # a box that overlaps the block above it. That is faithful, so it
            # is kept here; renderers that cannot overlap clamp it
            # themselves.
            prev_bottom = y + h
            first = False
    return {"meta": meta, "blocks": blocks}


def join_lines(ilines):
    return " ".join(line_markup(l) for l in ilines)


def group_bullets(ilines):
    items = []
    for l in ilines:
        has = any(s["text"].strip() == BULLET for s in l["spans"])
        if has or not items:
            items.append(line_markup(l))
        else:
            items[-1] += " " + line_markup(l)
    return [clean(i) for i in items]


def group_free(lines):
    """Turn free-flowing lines into paragraph / bullets / questions blocks."""
    out = []
    i = 0
    n = len(lines)
    while i < n:
        l = lines[i]
        spans = l["spans"]
        is_bullet = any(s["text"].strip() == BULLET for s in spans)
        size = max(s["size"] for s in spans)
        bold = all(style_of(s)[0] for s in spans if s["text"].strip())
        colors = {s["color"] for s in spans if s["text"].strip()}

        if is_bullet:
            group, text_x = [], None
            start = i
            while i < n:
                cur = lines[i]
                has = any(s["text"].strip() == BULLET for s in cur["spans"])
                tx = next((s["x0"] for s in cur["spans"] if s["text"].strip()
                           and s["text"].strip() != BULLET), None)
                if has:
                    if text_x is None:
                        text_x = tx
                    group.append(line_markup(cur))
                elif text_x is not None and tx is not None and abs(tx - text_x) < 0.6:
                    group[-1] += " " + line_markup(cur)
                else:
                    break
                i += 1
            out.append((ty(lines[start]), {"type": "bullets",
                                           "items": [clean(g) for g in group]}))
            continue

        # question line: bold leading number "12." at the left margin
        first_txt = spans[0]["text"].strip()
        if re.fullmatch(r"\d+\.", first_txt) and style_of(spans[0])[0]:
            y = ty(l)
            qitems = []
            q_start = i
            while i < n:
                cur = lines[i]
                first = cur["spans"][0]
                txt = first["text"].strip()
                if re.fullmatch(r"\d+\.", txt) and style_of(first)[0] and abs(first["x0"] - 51.02) < 0.6:
                    rest = line_markup(cur)[len(f"<b>{txt}</b>"):].strip()
                    qitems.append({"n": txt, "q": rest, "opts": []})
                    i += 1
                elif qitems and abs(cur["x0"] - 69.02) < 0.6:
                    qitems[-1]["opts"].append(clean(line_markup(cur)))
                    i += 1
                elif qitems and abs(cur["x0"] - 67.02) < 0.6:
                    qitems[-1]["q"] += " " + clean(line_markup(cur))
                    i += 1
                else:
                    break
            out.append((y, {"type": "questions", "items": qitems}))
            continue

        # heading
        if size >= 11.4 and bold:
            out.append((ty(l), {"type": "h2", "text": unbold(line_markup(l))}))
            i += 1
            continue
        if abs(size - 9.6) < 0.15 and bold:
            out.append((ty(l), {"type": "h3", "text": unbold(line_markup(l))}))
            i += 1
            continue

        # plain paragraph: absorb following lines at the same left edge
        para = [line_markup(l)]
        y = ty(l)
        i += 1
        while i < n:
            cur = lines[i]
            if abs(cur["x0"] - l["x0"]) > 0.6:
                break
            if ty(cur) - ty(lines[i - 1]) > size * 1.75:
                break
            para.append(line_markup(cur))
            i += 1
        spec = {"type": "p", "text": clean(" ".join(para))}
        if abs(size - theme.BODY[0]) > 0.15:
            spec["size"] = size
            spec["leading"] = round(size * 1.413, 1) if size < 9 else round(size + 3.0, 1)
        if size <= 8.5:
            spec["size"] = size
            spec["leading"] = 11.5 if size < 8.5 else 11.6
        out.append((y, spec))
    return out


# ------------------------------------------------------------------ main
if __name__ == "__main__":
    pdf = sys.argv[1]
    theme_name = sys.argv[2] if len(sys.argv) > 2 else "amber"
    footer = sys.argv[3] if len(sys.argv) > 3 else None
    out = sys.argv[4] if len(sys.argv) > 4 else None
    spec = build_document(pdf, theme_name, footer)
    txt = json.dumps(spec, ensure_ascii=False, indent=1)
    if out:
        open(out, "w", encoding="utf-8").write(txt)
    else:
        sys.stdout.write(txt)
