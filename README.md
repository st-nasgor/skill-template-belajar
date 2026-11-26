# study-pack

Reusable template for Indonesian school **study-pack PDFs** (paket belajar /
paket ulangan).

Two renderers share one JSON content model:

| Path | Renderer | Use |
|---|---|---|
| `studypack render` | ReportLab canvas | pixel-faithful reproduction of the original PDFs |
| `studypack docx` | python-docx + docx-agent-kit | editable `.docx` for teachers |
| `studypack pdf` | docx + LibreOffice | `.docx` rendered to PDF |

The template was reverse engineered from two production study packs
(`Paket_Ekonomi_Susulan.pdf`, 10 pages, amber; `Paket_Kilat_Kimia_PSAS_Ganjil.pdf`,
12 pages, teal). Both were generated with ReportLab and DejaVu Sans, which is
why the ReportLab path can reproduce them almost exactly.

---

## Install

```bash
git clone <your-repo-url> study-pack
cd study-pack
python -m pip install -e .
```

Dependencies: `reportlab`, `pymupdf`, `python-docx`. DejaVu Sans is vendored
under `src/studypack/fonts/`, so no font install is needed.

The DOCX renderer additionally needs **docx-agent-kit**:

```bash
python -m pip install docx_agent_kit
```

`studypack pdf` (DOCX to PDF) needs LibreOffice. It is auto-detected in
`%ProgramFiles%\LibreOffice\program\soffice.com` on Windows, or on `PATH`
elsewhere.

---

## Quick start

Render one of the bundled examples:

```bash
studypack render content/ekonomi_susulan.json out/ekonomi.pdf
studypack render content/kimia_psas_ganjil.json out/kimia.pdf
```

Editable Word version:

```bash
studypack docx content/ekonomi_susulan.json out/ekonomi.docx
studypack pdf  content/ekonomi_susulan.json out/ekonomi.pdf
```

Author a new subject — copy `examples/make_subject.py`, edit the JSON, render:

```bash
python examples/make_subject.py content/biologi.json
studypack render content/biologi.json out/biologi.pdf
```

Reverse engineer an existing PDF into a content JSON (useful when you get a
new study pack from another teacher and want to re-use its layout):

```bash
studypack extract reference.pdf amber "Footer text here" content/reference.json
```

Inspect a content file:

```bash
studypack outline content/ekonomi_susulan.json
```

Compare a render against a reference PDF, line by line:

```bash
python tools/verify.py reference.pdf out/replica.pdf
```

---

## Content model

A content file is a JSON object with `meta` and `blocks`.

```json
{
  "meta": {
    "title": "PAKET BIOLOGI - KELAS X",
    "subtitle": "Dari kisi-kisi resmi: 15 soal",
    "footer": "Paket Biologi - Kelas X",
    "theme": "amber",
    "page_word": "Hal."
  },
  "blocks": [ ... ]
}
```

`theme` is `amber` or `teal`; it sets the accent colour used by bands,
headings and table headers. `page_word` is the word before the page number in
the footer.

### Inline markup

Text fields accept a small markup vocabulary:

| Tag | Meaning |
|---|---|
| `<b>...</b>` | bold |
| `<i>...</i>` | italic |
| `<super>...</super>` | superscript |
| `<sub>...</sub>` | subscript |

### Block types

Every block may carry a `gap`: the vertical space in points above it. The
renderer honours `gap` exactly, so a content file extracted from a reference
PDF reproduces that reference's spacing. When `gap` is omitted, the default
from `theme.GAP` is used.

| Type | Fields | Purpose |
|---|---|---|
| `band` | `text`, `subtitle`, `fill` | full-width coloured section header |
| `h2` | `text` | numbered section heading, accent colour |
| `h3` | `text` | sub-heading inside an answer key |
| `p` | `text`, `size`, `leading`, `indent` | body paragraph |
| `bullets` | `items[]`, `indent` | bulleted list |
| `callout` | `variant`, `title`, `text`, `items[]` | coloured note box |
| `table` | `header[]`, `rows[][]`, `widths[]`, `size`, `leading`, `row_heights[]` | bordered table |
| `filltable` | same as `table` | table with blank rows for handwriting |
| `questions` | `items[]` of `{n, q, opts[]}` | numbered questions with options |
| `note` | `text`, `size`, `leading` | small caption under a table |
| `page_break` | — | force a new page |

`callout.variant` is one of `note`, `tip`, `info`, `danger`, `success`,
`teal`, `mint`.

`table.widths` are relative weights, not points: `[0.1, 0.45, 0.2, 0.25]`
means 10% / 45% / 20% / 25% of the content width.

### Negative gaps

A `gap` may be negative. The reference generator sometimes draws a box that
overlaps the block above it, and the extractor records that faithfully. The
ReportLab renderer honours it; the DOCX renderer clamps it to zero, because
Word cannot overlap paragraphs.

### Geometry

Everything is measured in PostScript points on A4 (595.2756 x 841.8898):

| Token | Value | Meaning |
|---|---|---|
| `MARGIN_X` | 51.0236 | left and right margin |
| `CONTENT_W` | 493.2284 | usable width |
| `TOP_Y` | 42.5197 | top of the text frame |
| `BOTTOM_Y` | 799.3701 | bottom of the text frame |
| `FOOTER_BASELINE` | 813.55 | footer baseline from page top |

Tokens live in `src/studypack/theme.py`. Colours, the type scale and the
callout palette live there too.

---

## Layout model

The renderer is an **absolute canvas**, not a Platypus flow. Two consequences
worth knowing before you edit the code:

1. **Every block carries an explicit `gap`.** A block's height is computed
   from its own content; the space above it comes from `gap`. This is what
   makes an extracted content file reproduce a reference exactly, and it is
   why a measurement error in one block does not cascade into the next.
2. **Text is anchored at the glyph-box top.** A block's `y` is the top of the
   first line's glyph box. The baseline sits `0.76 * font_size` below that.
   Line breaking is greedy, using `pdfmetrics.stringWidth`.

---

## Reverse engineering a reference PDF

`studypack extract` reads the drawing primitives (filled rectangles for
bands, callouts and table rows; vertical lines for column edges) plus span
metrics (font, size, weight, colour) and rebuilds the content JSON.

It is a starting point, not a perfect converter. Expect to hand-edit the
result, especially for table-heavy documents. The extractor handles:

- section bands (full-width coloured rectangles)
- callout boxes (matched against the known callout palette)
- tables (column edges from vertical rules, split at every header row)
- fill-in tables (rows whose body is blank)
- headings, paragraphs, bullet lists and question blocks

Circular-flow diagrams are **not** extracted: they are one-off artwork, not
part of the template. Replace them with a table or an image in the content
file.

---

## Repository layout

```
src/studypack/
  theme.py        design tokens: geometry, colours, type scale
  text.py         font registration, markup parser, greedy wrap, draw
  blocks.py       one renderer per block type
  render.py       flow engine, page breaks, footer
  docx_render.py  editable Word renderer (docx-agent-kit)
  extract.py      PDF -> content JSON
  cli.py          command line interface
  fonts/          vendored DejaVu Sans
content/          example content JSON
examples/         a script showing how to author a new subject
tools/            verify.py (PDF diff), inspect_extract.py
tests/            pytest suite
```

---

## Tests

```bash
python -m pip install pytest
python -m pytest
```

The suite checks the content model, the block registry, the page count of
both renderers, the footer on every page, and that two renders of the same
content are byte-identical.

---

## Known differences from the originals

- The ReportLab path reproduces the originals almost exactly: same page count,
  same block order, and identical glyph positions on the pages that have no
  table-heavy content. A few paragraphs break one word earlier or later
  because the reference generator's advance widths differ from the raw TTF
  widths by about 0.3%. `src/studypack/text.py` compensates with a
  `WRAP_SCALE` factor.
- The DOCX path is **not** pixel-identical. It reproduces the visual
  language in native Word constructs so the file stays editable. Pagination
  is close but not guaranteed to be identical: the amber document comes out
  at 11 pages against the original's 10, the chemistry document at 17 against
  12, because Word breaks lines and table rows differently than ReportLab.
- The reference PDFs draw a few boxes overlapping the block above them (the
  chemistry document does this). The extractor records the overlap as a
  negative `gap`; the DOCX renderer clamps it, the ReportLab renderer does
  not.

---

## License

MIT. See [LICENSE](LICENSE).
