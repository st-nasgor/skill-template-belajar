"""Compare a rendered study pack with a reference PDF.

Rows are rebuilt from spans by baseline so that a bullet glyph and its text
count as one line, exactly like the original generator's paragraph model.

    python tools/verify.py reference.pdf candidate.pdf [-v]
"""
import os
import sys

import pymupdf


def rows_of(path):
    doc = pymupdf.open(path)
    pages = []
    for page in doc:
        spans = []
        for b in page.get_text("dict")["blocks"]:
            if b["type"] != 0:
                continue
            for l in b["lines"]:
                for s in l["spans"]:
                    if s["text"].strip():
                        spans.append((s["origin"][1], s["bbox"][0], s["bbox"][2],
                                      s["size"], s["text"]))
        spans.sort(key=lambda s: (s[0], s[1]))
        groups = []
        for sp in spans:
            if groups and abs(sp[0] - groups[-1]["y"]) < 1.2:
                g = groups[-1]
                g["parts"].append(sp)
                g["x0"] = min(g["x0"], sp[1])
                g["x1"] = max(g["x1"], sp[2])
            else:
                groups.append({"y": sp[0], "x0": sp[1], "x1": sp[2], "parts": [sp]})
        out = []
        for g in groups:
            g["parts"].sort(key=lambda s: s[1])
            out.append({
                "y": g["y"], "x0": g["x0"], "x1": g["x1"],
                "size": max(p[3] for p in g["parts"]),
                "text": "".join(p[4] for p in g["parts"]).strip(),
            })
        out.sort(key=lambda r: (r["y"], r["x0"]))
        pages.append(out)
    doc.close()
    return pages


def compare(ref_path, got_path, verbose=False):
    ref, got = rows_of(ref_path), rows_of(got_path)
    ok = len(ref) == len(got)
    print("pages: ref=%d got=%d" % (len(ref), len(got)))
    total_bad = 0
    for pno in range(min(len(ref), len(got))):
        a, b = ref[pno], got[pno]
        bad = 0
        if len(a) != len(b):
            ok = False
            print("p%d: row count ref=%d got=%d" % (pno + 1, len(a), len(b)))
        dx = dy = 0.0
        for ra, rb in zip(a, b):
            ddx, ddy = rb["x0"] - ra["x0"], rb["y"] - ra["y"]
            dx = ddx if abs(ddx) > abs(dx) else dx
            dy = ddy if abs(ddy) > abs(dy) else dy
            if ra["text"] != rb["text"] or abs(ddx) > 1.0 or abs(ddy) > 1.0:
                bad += 1
                if verbose and bad <= 6:
                    print("  p%d y=%.1f | ref %r" % (pno + 1, ra["y"], ra["text"][:60]))
                    print("        %s | got %r  (dx=%+.2f dy=%+.2f)"
                          % (" " * len("p%d y=%.1f" % (pno + 1, ra["y"])),
                             rb["text"][:60], ddx, ddy))
        total_bad += bad
        print("p%-2d rows=%-3d bad=%-2d maxdx=%+.2f maxdy=%+.2f"
              % (pno + 1, len(a), bad, dx, dy))
        if bad:
            ok = False
    print("total rows off:", total_bad)
    return ok


if __name__ == "__main__":
    ok = compare(sys.argv[1], sys.argv[2], verbose="-v" in sys.argv)
    print("RESULT:", "MATCH" if ok else "DIFFERS")
    sys.exit(0 if ok else 1)
