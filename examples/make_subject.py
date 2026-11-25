"""Author a new subject's study pack.

This is the file you edit when you need a study pack for a different subject.
Everything the layout engine needs is in the JSON; this script only shows the
shape of that JSON and writes it to disk.

    python examples/make_subject.py examples/biologi.json
"""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# A minimal, complete study pack: header band, summary, tips, a table,
# practice questions with options, and the answer key.
BIOLOGI = {
    "meta": {
        "title": "PAKET BIOLOGI - KELAS X",
        "subtitle": "Dari kisi-kisi resmi: 15 soal (10 PG + 5 esai)",
        "footer": "Paket Biologi - Kelas X",
        "theme": "amber",
        "page_word": "Hal.",
    },
    "blocks": [
        {"type": "band",
         "text": "PAKET BIOLOGI - KELAS X",
         "subtitle": "Dari kisi-kisi resmi: 15 soal (10 PG + 5 esai)",
         "gap": 0},

        {"type": "p",
         "text": "Format sama seperti paket sebelumnya: ringkasan, soal latihan, "
                 "lalu kunci dan pembahasan. Baca ringkasan, langsung kerjakan soal, "
                 "baru cocokkan dengan kunci.",
         "gap": 9.55},

        {"type": "callout",
         "variant": "note",
         "title": "Catatan:",
         "text": "Soal PG berbentuk artikel, ilustrasi, atau gambar. Soal esai "
                 "menuntut analisis dan hitungan, jadi-latihan dengan konsep.",
         "gap": 6.0},

        {"type": "h2", "text": "1. Ringkasan Materi", "gap": 9.55},

        {"type": "bullets",
         "items": [
             "<b>Struktur sel:</b> membran plasma, sitoplasma, inti, organel.",
             "<b>Enzim:</b> protein/biokatalis yang mempercepat reaksi.",
             "<b>Metabolisme:</b> respirasi seluler dan fotosintesis.",
         ],
         "gap": 6.0},

        {"type": "h2", "text": "2. Peta kisi-kisi dan tips menjawab", "gap": 9.55},

        {"type": "table",
         "widths": [0.1, 0.45, 0.2, 0.25],
         "header": ["No", "Materi", "Bentuk", "Tips"],
         "rows": [
             ["1", "Struktur dan fungsi sel", "PG (L2)", "Labeli bagian sel."],
             ["2", "Enzim dan faktor yang memengaruhi", "PG (L3)",
              "Hitung suhu dan pH optimum."],
             ["3", "Metabolisme", "Esai (L3)", "Bandingkan ATP dan respirasi."],
         ],
         "gap": 6.0},

        {"type": "page_break"},

        {"type": "band",
         "text": "SOAL LATIHAN BIOLOGI",
         "subtitle": "10 PG + 5 esai, sesuai pola kisi-kisi.",
         "gap": 0},

        {"type": "questions",
         "items": [
             {"n": "1.",
              "q": "Organel yang berperan sebagai tempat sintesis protein adalah ...",
              "opts": ["A. Ribosom", "B. Lisosom", "C. Mitokondria", "D. Golgi"]},
             {"n": "2.",
              "q": "Enzim bekerjaoptimal pada pH ..."},
         ],
         "gap": 6.0},

        {"type": "page_break"},

        {"type": "band",
         "text": "KUNCI DAN PEMBAHASAN BIOLOGI",
         "subtitle": "Kunci PG: 1-A 2-C",
         "gap": 0},

        {"type": "h2", "text": "Model jawaban esai", "gap": 9.55},
        {"type": "p", "text": "Sintesis protein terjadi pada ribosom melalui "
                              "transkripsi dan translasi mRNA.",
         "gap": 6.0},
    ],
}


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "content", "biologi.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(BIOLOGI, fh, ensure_ascii=False, indent=1)
    print("wrote %s" % out)
    print("now:  python -m studypack.cli render %s out/biologi.pdf" % out)


if __name__ == "__main__":
    main()
