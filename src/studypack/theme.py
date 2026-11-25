"""Design tokens reverse-engineered from the reference study-pack PDFs.

Every number here was measured from the original files (Paket_Ekonomi_Susulan
and Paket_Kilat_Kimia_PSAS_Ganjil), both produced by ReportLab with the
DejaVu Sans family.
"""

# ---------------------------------------------------------------- geometry
PAGE_W = 595.2756   # A4
PAGE_H = 841.8898
MARGIN_X = 51.0236
CONTENT_W = PAGE_W - 2 * MARGIN_X            # 493.2283
TOP_Y = 42.5197                              # top margin == band top
BOTTOM_Y = PAGE_H - 42.5197                  # 799.3701  (frame bottom)

FOOTER_BASELINE = 813.55                     # from page top
FOOTER_SIZE = 7.5

# ---------------------------------------------------------------- colours
INK = "#111827"
MUTED = "#6B7280"
GRID = "#D1D5DB"
ZEBRA = "#F9FAFB"
WHITE = "#FFFFFF"
BLUE = "#1D4ED8"
RED = "#B91C1C"

THEMES = {
    "amber": {"primary": "#A16207", "name": "amber"},
    "teal":  {"primary": "#0E7490", "name": "teal"},
}

CALLOUTS = {
    "note":    ("#FEF9C3", "#FDE047"),
    "tip":     ("#FFFBEB", "#FCD34D"),
    "info":    ("#EFF6FF", "#93C5FD"),
    "danger":  ("#FEF2F2", "#FCA5A5"),
    "success": ("#ECFDF5", "#6EE7B7"),
    "teal":    ("#ECFEFF", "#67E8F9"),
    "mint":    ("#F0FDFA", "#5EEAD4"),
}

# ---------------------------------------------------------------- type scale
# (size, leading) pairs observed in the originals
BODY = (9.2, 13.0)          # main prose, question text, options
NOTE = (8.4, 11.5)          # small note under a table
SMALL = (8.6, 11.6)         # dense tables (answer key)
H2 = (11.5, 14.4)           # numbered section heading
H3 = (9.6, 14.0)            # sub-heading inside an answer key
BAND_TITLE = (14.0, 16.8)
BAND_SUB = (8.5, 12.0)

ASC = 0.928                 # DejaVu Sans ascender  (em)
DESC = 0.2448               # descent used by the original paragraph engine

FONT = "DejaVuSans"
FONT_B = "DejaVuSans-Bold"
FONT_I = "DejaVuSans-Oblique"
FONT_BI = "DejaVuSans-Bold"
BULLET_FONT = "Helvetica"
BULLET_SIZE = 10.0
BULLET_DY = 4.63            # bullet baseline sits this far above text baseline

# ---------------------------------------------------------------- blocks
# default vertical gaps (pt) used when a block does not carry an explicit gap
GAP = {
    "band": 0, "h2": 9.55, "h3": 6.0, "p": 0, "bullets": 1.0,
    "callout": 6.0, "table": 6.0, "questions": 0, "diagram": 2.0,
    "filltable": 4.0, "note": 4.0, "page_break": 0,
}

TABLE_PAD_V = 3.0
TABLE_PAD_H = 6.0
TABLE_GRID_W = 0.4
CALLOUT_PAD_TOP = 7.21
CALLOUT_PAD_BOTTOM = 2.79
CALLOUT_PAD_X = 8.0
CALLOUT_RULE_W = 0.8
