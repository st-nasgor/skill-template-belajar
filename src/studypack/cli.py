"""Command line interface.

    python -m studypack.cli render   content/ekonomi_susulan.json out/ekonomi.pdf
    python -m studypack.cli docx     content/ekonomi_susulan.json out/ekonomi.docx
    python -m studypack.cli pdf      content/ekonomi_susulan.json out/ekonomi.pdf
    python -m studypack.cli extract  reference.pdf amber "Footer text" out/content.json
    python -m studypack.cli verify   reference.pdf out/replica.pdf
    python -m studypack.cli outline  content/ekonomi_susulan.json
"""
import argparse
import json
import os
import sys

from . import render as R
from . import extract as E
from . import theme


def _cmd_render(args):
    pages = R.render_file(args.content, args.output)
    print("wrote %s (%d pages)" % (args.output, pages))
    return 0


def _cmd_docx(args):
    from . import docx_render as D
    D.render_file(args.content, args.output)
    print("wrote %s" % args.output)
    return 0


def _cmd_pdf(args):
    from . import docx_render as D
    docx_path = os.path.splitext(args.output)[0] + ".docx"
    D.render_file(args.content, docx_path)
    pdf = D.to_pdf(docx_path, os.path.dirname(os.path.abspath(args.output)))
    print("wrote %s" % pdf)
    return 0


def _cmd_extract(args):
    spec = E.build_document(args.pdf, args.theme, args.footer)
    txt = json.dumps(spec, ensure_ascii=False, indent=1)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(txt)
        print("wrote %s (%d blocks)" % (args.output, len(spec["blocks"])))
    else:
        sys.stdout.write(txt)
    return 0


def _cmd_verify(args):
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools"))
    import verify as V
    ok = V.compare(args.reference, args.candidate, verbose=args.verbose)
    print("RESULT:", "MATCH" if ok else "DIFFERS")
    return 0 if ok else 1


def _cmd_outline(args):
    spec = json.load(open(args.content, encoding="utf-8"))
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
    return 0


def build_parser():
    p = argparse.ArgumentParser(prog="studypack",
                                description="Reusable template for Indonesian school study-pack PDFs.")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("render", help="JSON -> PDF (ReportLab, pixel-faithful)")
    r.add_argument("content")
    r.add_argument("output")
    r.set_defaults(func=_cmd_render)

    d = sub.add_parser("docx", help="JSON -> .docx (editable)")
    d.add_argument("content")
    d.add_argument("output")
    d.set_defaults(func=_cmd_docx)

    f = sub.add_parser("pdf", help="JSON -> .docx -> PDF (LibreOffice)")
    f.add_argument("content")
    f.add_argument("output")
    f.set_defaults(func=_cmd_pdf)

    e = sub.add_parser("extract", help="PDF -> content JSON (reverse engineer)")
    e.add_argument("pdf")
    e.add_argument("theme", nargs="?", default="amber", choices=sorted(theme.THEMES))
    e.add_argument("footer", nargs="?", default=None)
    e.add_argument("output", nargs="?", default=None)
    e.set_defaults(func=_cmd_extract)

    v = sub.add_parser("verify", help="compare two PDFs line by line")
    v.add_argument("reference")
    v.add_argument("candidate")
    v.add_argument("-v", "--verbose", action="store_true")
    v.set_defaults(func=_cmd_verify)

    o = sub.add_parser("outline", help="list the blocks of a content JSON")
    o.add_argument("content")
    o.set_defaults(func=_cmd_outline)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
