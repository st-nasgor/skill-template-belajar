# Format notes

What was measured from the two reference PDFs, and why the template is built
the way it is. All numbers are points on A4 (595.2756 x 841.8898), measured
from the **top** of the page.

The references were produced by ReportLab with DejaVu Sans, which is why the
ReportLab renderer can reproduce them: identical font advances give identical
line breaking.

---

## Page frame

| Token | Value | How it was obtained |
|---|---|---|
| `MARGIN_X` | 51.0236 | left edge of the footer text and of every band |
| `CONTENT_W` | 493.2284 | `PAGE_W - 2 * MARGIN_X`; also the band's drawn width |
| `TOP_Y` | 42.5197 | top of the first band on every page |
| `BOTTOM_Y` | 799.3701 | `PAGE_H - 42.5197`; symmetric top/bottom margin |
| `FOOTER_BASELINE` | 813.55 | baseline of the footer text |
| `FOOTER_SIZE` | 7.5 | footer font size |
| `PAGE_W` x `PAGE_H` | 595.2756 x 841.8898 | A4 in points |

The footer shows the document label flush left and `Hal. N` flush right, both
in `#6B7280` at 7.5pt.

---

## Text metrics

pymupdf reports, for **both** reference documents:

```
bbox.y0 = baseline - 0.76 * size
bbox.y1 = baseline + 0.24 * size
origin[1] == baseline
```

So the glyph box of a line is `size` tall, and the baseline sits `0.76 * size`
below its top. The renderer draws a line at `top + 0.76 * size`, where `top`
is the top of the glyph box. `blocks.ASC_GLYPH = 0.76`.

### Line breaking

Measured advance widths from the reference are consistently about **0.3%
narrower** than `pdfmetrics.stringWidth` reports for the same string, e.g.:

| String | Font | Reference | ReportLab | Ratio |
|---|---|---|---|---|
| `Format sama seperti paket sebelumnya: ` | regular | 189.28 | 189.85 | 0.99700 |
| `ringkasan + langkah menjawab` | bold | 162.69 | 163.11 | 0.99744 |
| `kunci dan` | bold | 50.23 | 50.37 | 0.99720 |
| `, lalu ` | regular | 25.22 | 25.35 | 0.99472 |

The reference generator therefore broke lines against a slightly wider limit
than the raw TTF advances imply. `text.WRAP_SCALE = 0.996` divides the wrap
width by that factor, which reproduces the original line breaks for the bulk
of the content. A handful of paragraphs still break one word off.

### Embedded fonts are not usable

`doc.extract_font()` returns **subsetted** fonts whose glyph ids are remapped.
`pdfmetrics.stringWidth` against them gives wrong widths. System fonts or the
vendored DejaVu copies are used instead.

---

## Type scale

| Role | Size | Leading |
|---|---|---|
| band title | 14.0 | 16.8 |
| band subtitle | 8.5 | 12.0 |
| h2 (section heading) | 11.5 | 14.4 |
| h3 (sub-heading) | 9.6 | 14.0 |
| body / questions / options | 9.2 | 13.0 |
| note under a table | 8.4 | 11.5 |
| dense table (answer key) | 8.6 | 11.6 |
| footer | 7.5 | 9.0 |

---

## Bands

A band is a full-width filled rectangle, `CONTENT_W` wide.

| Height | Contents |
|---|---|
| 50 | title + subtitle |
| 33 | title only |

- title: 14pt bold, white, glyph-box top at `band_top + 11.36`
- subtitle: 8.5pt, white, glyph-box top at `band_top + 32.54`
- text starts at `band_x + 10`

The band fill is the theme primary (`#A16207` amber, `#0E7490` teal) or
`#111827` for a dark band.

---

## Tables

```
row height      = n_lines * leading + 6
leading         = size + 3
cell baseline   = row_top + (i + 1) * leading        # i = 0-based line index
horizontal pad  = 6
grid colour     = #D1D5DB, line width 0.4
```

Observed table sizes: 8.0 (page 1), 8.2 (pages 2-5), 8.4 (page 6), 8.6
(answer key on page 9).

Column edges come from the vertical rules in the PDF; the content JSON stores
them as relative `widths`.

Header rows are filled with the theme primary and their text is white. Body
rows alternate white / `#F9FAFB`.

A table whose body rows are all blank becomes a `filltable`: the rows keep
their height but get no text, so students can write in them.

---

## Bullets

- glyph: `•`, Helvetica 10pt
- glyph x: `53.02` in body text, `61.02` inside a callout
- text x: glyph x + 10 (body) / + 12 (callout)
- the glyph sits on the **same baseline** as the text. This was confirmed in
  both references; it is easy to get wrong because the glyph is a different
  font at a different size.
- items are separated by a 1pt gap

---

## Questions

- the number (`12.`) is bold, at x = 51.02
- the first line continues at x = 51.02; wrapped lines at x = 67.02
- options at x = 69.02
- gap between questions: 6pt; gap between the question and its options: 2pt

---

## Callouts

A filled rectangle with a 0.8pt border in a matching, darker colour.

| Variant | Fill | Border |
|---|---|---|
| `note` | `#FEF9C3` | `#FDE047` |
| `tip` | `#FFFBEB` | `#FCD34D` |
| `info` | `#EFF6FF` | `#93C5FD` |
| `danger` | `#FEF2F2` | `#FCA5A5` |
| `success` | `#ECFDF5` | `#6EE7B7` |
| `teal` | `#ECFEFF` | `#67E8F9` |
| `mint` | `#F0DFAFA` -> `#F0FDFA` | `#5EEAD4` |

Padding: 8pt left and right, 7.21pt above the first line, 2.79pt below the
last.

---

## Colours

| Token | Value | Use |
|---|---|---|
| `INK` | `#111827` | body text |
| `MUTED` | `#6B7280` | footer |
| `GRID` | `#D1D5DB` | table rules |
| `ZEBRA` | `#F9FAFB` | alternating table rows |
| `BLUE` | `#1D4ED8` | diagram arrows (not part of the template) |
| `RED` | `#B91C1C` | diagram arrows (not part of the template) |

---

## Why the layout engine is an absolute canvas

ReportLab's Platypus computes spacing from style boxes. The references do not
match Platypus: every gap has its own value, block heights depend on measured
row heights rather than on style leading, and callouts and tables are drawn as
raw rectangles.

So the template draws on a canvas directly:

1. every block reports its own `measure()`d height,
2. every block carries an explicit `gap`,
3. the flow engine places block N at `previous_bottom + gap[N]`.

Because the gap is explicit, a measurement error in one block does not
cascade into the rest of the document. That property is what lets an
extracted content file reproduce a reference closely.

---

## What was measured for the second reference

`Paket_Kilat_Kimia_PSAS_Ganjil.pdf` (teal, 12 pages) shares the same frame,
type scale and table metrics. It adds superscripts and subscripts in the
chemical formulae (`<super>`, `<sub>` in the markup) and a denser mix of
question types. Its extraction produces the right page count but more line
drift than the amber document, because the reference generator's wrap width
differs slightly between the two files.
