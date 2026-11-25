"""Debug helper: show detected regions per page, or the block outline of a JSON.

    python tools/inspect_extract.py reference.pdf [amber|teal]
    python tools/inspect_extract.py content/ekonomi_susulan.json
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

import pymupdf  # noqa: E402

from studypack import extract as E  # noqa: E402


def show_regions(pdf, theme_name="amber"):
    doc = pymupdf.open(pdf)
    for pno in range(len(doc)):
        regs, _ = E.detect_regions(doc[pno], theme_name)
        bits = []
        for r in regs:
            cols = len(r.get("col_x") or [])
            bits.append("%s[%.1f-%.1f]%s" % (r["kind"], r["y0"], r["y1"],
                                             (",%dc" % cols) if cols else ""))
        print("p%d  %s" % (pno + 1, "  ".join(bits)))


def show_outline(path):
    spec = json.load(open(path, encoding="utf-8"))
    for blk in spec["blocks"]:
        t = blk["type"]
        extra = ""
        if t == "band":
            extra = blk["text"]
        elif t in ("h2", "h3", "p", "note"):
            extra = blk["text"][:70]
        elif t == "callout":
            extra = (blk.get("title") or "")[:30] + " | %d items" % len(blk.get("items", []))
        elif t == "table":
            extra = "%d cols x %d rows hdr=%s" % (len(blk["widths"]), len(blk["rows"]),
                                                  bool(blk.get("header")))
        elif t == "questions":
            extra = "%d questions" % len(blk["items"])
        elif t == "bullets":
            extra = "%d items" % len(blk["items"])
        print("%7s gap=%6s  %s" % (t, blk.get("gap"), extra))


if __name__ == "__main__":
    if sys.argv[1].endswith(".json"):
        show_outline(sys.argv[1])
    else:
        show_regions(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "amber")
