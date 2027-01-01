"""Test the notes on the reading of doubtful PDFs (src/pdf_quality.py) and their
columns in a batch run (src/batch.py), with made-up PDFs."""
import csv
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
from batch import PAPER_COLUMNS, batch  # noqa: E402
from make_pdf import _write, make_layout_pdf, make_pdf  # noqa: E402
from pdf_quality import (READING_COLUMNS, _lost_signs, _odd, reading_notes, reading_row,  # noqa: E402
                         table_quality, text_quality)

PROFILE = ROOT / "config/profiles/thematic_synthesis.yaml"
checks = []


def check(name, ok, detail=""):
    checks.append(bool(ok))
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {detail}"))


def make_scanned_pdf(path, pages=2, strips=1):
    """A PDF whose pages hold only a picture (a 1x1 grey image drawn over
    most of the page, in strips pieces one above another), as a scanned
    paper without a text layer."""
    objects = ["<< /Type /Catalog /Pages 2 0 R >>", None,
               "<< /Type /XObject /Subtype /Image /Width 1 /Height 1 "
               "/ColorSpace /DeviceGray /BitsPerComponent 8 /Length 1 >>\n"
               "stream\n\x80\nendstream"]
    kids = []
    for _ in range(pages):
        high = 700 / strips
        stream = " ".join(f"q 500 0 0 {high:.1f} 50 {70 + k * high:.1f} cm /Im1 Do Q"
                          for k in range(strips))
        objects.append(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
        objects.append("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] "
                       f"/Resources << /XObject << /Im1 3 0 R >> >> "
                       f"/Contents {len(objects)} 0 R >>")
        kids.append(f"{len(objects)} 0 R")
    _write(path, objects, kids)


GOOD = dict(pages=10, chars=30000, odd_chars=0.001, unmapped_chars=0.0,
            image_pages=0.0, chars_per_page=3000.0)

# --- the reasons ------------------------------------------------------------
check("a normal PDF has no reason", reading_notes(GOOD) == [])
check("no text at all: one reason",
      reading_notes(dict(GOOD, chars=0, chars_per_page=0.0, image_pages=1.0))
      == ["no text layer (a scanned PDF?)"])
r = reading_notes(dict(GOOD, odd_chars=0.05))
check("private-use and control characters: garbled", r and r[0].startswith("garbled"), r)
r = reading_notes(dict(GOOD, unmapped_chars=0.03))
check("characters without a Unicode map", r and "Unicode map" in r[0], r)
r = reading_notes(dict(GOOD, words=5000, english_words=0.03, shifted_words=0.0))
check("few common English words: not in English?", r and r[0].startswith("not in English?"), r)
r = reading_notes(dict(GOOD, words=5000, english_words=0.15, shifted_words=0.4))
check("shifted common words: garbled", r and r[0].startswith("garbled text (letters shifted"), r)
r = reading_notes(dict(GOOD, words=5000, english_words=0.15, shifted_words=0.0, lost_letters=0.21))
check("common words without some of their letters: garbled", len(r) == 1 and r[0].startswith("garbled text (letters lost in 21%"), r)
r = reading_notes(dict(GOOD, words=5000, english_words=0.03, shifted_words=0.0, lost_letters=1.0))
check("in another language they say nothing", len(r) == 1 and r[0].startswith("not in English?"), r)
check("a few of them are no reason", reading_notes(dict(GOOD, words=5000, english_words=0.15, shifted_words=0.0,
                                                        lost_letters=0.2)) == [])
check("a short text is not checked for its language",
      reading_notes(dict(GOOD, words=200, english_words=0.0, shifted_words=0.0)) == [])
r = reading_notes(dict(GOOD, image_pages=0.5))
check("half the pages are pictures: scanned pages", r and r[0].startswith("scanned"), r)
r = reading_notes(dict(GOOD, chars_per_page=120.0))
check("little text a page", r and r[0].startswith("little text"), r)
check("tables not rebuilt count only when the profile reads tables",
      reading_notes(GOOD, tables=4, failed=3) == []
      and reading_notes(GOOD, tables=4, failed=3, use_tables=True)
      == ["tables not rebuilt (3 of 4 without a grid)"])
check("doubtful tables: half of them, only when the profile reads tables",
      [reading_notes(GOOD, tables=4, doubtful=n, use_tables=use) for n, use in ((2, False), (1, True), (2, True))]
      == [[], [], ["doubtful tables (2 of 4, see table_check in tables.csv)"]])
check("... tables without a grid are named as such",
      reading_notes(GOOD, tables=4, failed=2, doubtful=3, use_tables=True)
      == ["tables not rebuilt (2 of 4 without a grid)"])
check("lost signs count only when the profile reads tables",
      reading_notes(dict(GOOD, lost_signs=5)) == []
      and reading_notes(dict(GOOD, lost_signs=4), use_tables=True) == []
      and reading_notes(dict(GOOD, lost_signs=5), use_tables=True)[0].startswith("signs not read"))


def lost(text, bad=()):
    return _lost_signs([ord(c) for c in text], {k for k, c in enumerate(text) if c in bad})


check("lost signs: an unreadable character before a number, not a line end or a letter",
      lost("a \x010.5 \x04 2.1 [\x01.35]") == 3 and lost("in\r\n2020 -0.5") == 0
      and lost("x\x012 \x01 a") == 0 and lost("P \x02 0.05", bad="\x02") == 1
      and lost("non\x02 5") == 0)
check("one failed table is not enough",
      reading_notes(GOOD, tables=1, failed=1, use_tables=True) == [])
check("odd characters: private use, U+FFFD and control, not BREAK",
      [_odd(c) for c in "\ue001\ufffd\x07\ufffe\x02a\u00e9"]
      == [True, True, True, False, False, False, False])
cell = lambda r, c: dict(row=r, col=c, text="x")  # noqa: E731
check("a table with one row or no cells has failed",
      table_quality([dict(cells=[cell(0, 0), cell(0, 1), cell(1, 0), cell(1, 1)]),
                     dict(cells=[cell(0, 0), cell(0, 1)]), dict(cells=[])]) == (3, 2))

# --- made-up PDFs ---------------------------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    lines = [f"Line {n} of a made-up paper about the methods of a synthesis of studies."
             for n in range(40)]
    make_pdf(tmp / "good.pdf", [lines, lines])
    make_scanned_pdf(tmp / "scan.pdf")
    make_pdf(tmp / "short.pdf", [["A title only."], [""]])

    q = text_quality(tmp / "good.pdf")
    check("text PDF: numbers", q["pages"] == 2 and q["odd_chars"] == 0
          and q["image_pages"] == 0 and q["chars_per_page"] > 1000, q)
    row = reading_row(tmp / "good.pdf")
    check("text PDF: ok", row["reading"] == "ok" and row["reading_notes"] == "", row)
    check("the row has every column on the reading", list(row) == READING_COLUMNS, list(row))
    make_layout_pdf(tmp / "tagged.pdf", [[("text", 72, 740 - 12 * k, 10, line) for k, line in enumerate(lines)]],
                    tagged=True)
    check("a PDF that says it is tagged, which is no reason to check it",
          [(r["reading_tagged"], r["reading"]) for r in (row, reading_row(tmp / "tagged.pdf"))] == [("no", "ok"), ("yes", "ok")])
    names = ("reading reading_notes reading_odd_chars reading_unmapped_chars reading_image_pages reading_chars_per_page "
             "reading_english_words reading_shifted_words reading_lost_letters reading_lost_signs reading_tables reading_tables_failed "
             "reading_tables_doubtful reading_tagged")
    check("the names of the columns", list(row) == names.split(), list(row))
    said = ["(is is what the keepers said.", "(e lamps were lit, and !ese were old.", ",ere was one hall in use."]
    make_pdf(tmp / "th.pdf", [lines + said * 2])
    q = text_quality(tmp / "th.pdf")
    check("words that lost their Th", q["lost_letters"] == 1.0, q)
    row = reading_row(tmp / "th.pdf")
    check("a PDF that lost its Th gets a note",
          (row["reading"], row["reading_lost_letters"], "letters lost in 100%" in row["reading_notes"])
          == ("note", "1.000", True), row)
    make_pdf(tmp / "th4.pdf", [lines + said])
    check("four such words say nothing", text_quality(tmp / "th4.pdf")["lost_letters"] == 0.0)
    whole = ["This is what the keepers said. The lamps were old. There was a hall."] * 5
    make_pdf(tmp / "th_some.pdf", [lines + whole + said * 2])
    q = text_quality(tmp / "th_some.pdf")
    check("the share is of these words with and without their Th", round(q["lost_letters"], 3) == round(8 / 23, 3), q)
    lost = ["a signi cant di erence in the lamps", "the speci!c in uence of the keeper", "halls we de ned by their modi ed doors"]
    make_pdf(tmp / "fi.pdf", [lines + lost + ["one significant and two different halls"]])
    q = text_quality(tmp / "fi.pdf")
    check("words that lost their fi, ff or fl", round(q["lost_letters"], 3) == round(6 / 8, 3), q)
    make_pdf(tmp / "odd.pdf", [lines + ["and (is it so) or [e] a keeper (e.g. a cook)", "The lamps burned."] * 6
                               + ["This is a hall. The door was shut. These were the keys."] * 9])
    row = reading_row(tmp / "odd.pdf")
    check("words that do stand after a bracket are few beside those with their Th",
          (row["reading_lost_letters"], row["reading"]) == ("0.154", "ok"), row)      # 6 of 6 + 33
    q = text_quality(tmp / "scan.pdf")
    check("picture pages are counted", q["image_pages"] == 1.0 and q["chars"] == 0, q)
    make_scanned_pdf(tmp / "strips.pdf", strips=6)
    q = text_quality(tmp / "strips.pdf")
    check("a page scanned in six strips is a picture page", q["image_pages"] == 1.0, q)
    shifted = [f"Wkh vwxgb ri wkh phwkrgv dqg wkh uhvxowv zdv grqh lq {n} sodfhv zlwk fduh."
               for n in range(40)]
    make_pdf(tmp / "shifted.pdf", [shifted, shifted])
    q = text_quality(tmp / "shifted.pdf")
    check("letters shifted by three: shifted words counted", q["shifted_words"] == 1.0, q)
    check("shifted text: garbled reason",
          reading_row(tmp / "shifted.pdf")["reading_notes"].startswith("garbled text (letters shifted"))
    q = text_quality(tmp / "good.pdf")
    check("English text: common words counted", q["english_words"] > 0.1 and q["shifted_words"] == 0, q)
    row = reading_row(tmp / "scan.pdf")
    check("scanned PDF: a note", row["reading"] == "note"
          and row["reading_notes"] == "no text layer (a scanned PDF?)", row)
    row = reading_row(tmp / "short.pdf")
    check("PDF with little text: a note", row["reading"] == "note"
          and row["reading_notes"].startswith("little text"), row)

    # in a batch: papers.csv has the columns, reading_notes.csv the PDFs with a note
    out = tmp / "out"
    papers = [tmp / "good.pdf", tmp / "scan.pdf", tmp / "short.pdf"]
    batch(PROFILE, papers, out, log=None)
    rows = {r["paper_id"]: r for r in
            csv.DictReader(open(out / "papers.csv", encoding="utf-8-sig"))}
    check("papers.csv has the columns on the reading",
          all(c in PAPER_COLUMNS for c in READING_COLUMNS)
          and set(READING_COLUMNS) <= set(next(iter(rows.values()))), list(rows))
    check("papers.csv: the reading of each PDF",
          [rows[p]["reading"] for p in ("good", "scan", "short")] == ["ok", "note", "note"],
          rows)
    review = list(csv.DictReader(open(out / "reading_notes.csv", encoding="utf-8-sig")))
    check("reading_notes.csv lists the PDFs with a note",
          sorted(r["paper_id"] for r in review) == ["scan", "short"], review)
    check("papers with a note are still in the paper x item table",
          sorted(r["paper_id"] for r in
                 csv.DictReader(open(out / "paper_item_table.csv", encoding="utf-8-sig")))
          == ["good", "scan", "short"])

# a picture in a form (a page within the page): its place on the page is that of the form
def image_pages(draws, form):
    """image_pages of a page that draws this form, with a picture Im1 in it."""
    with tempfile.TemporaryDirectory() as tmp:
        objects = ["<< /Type /Catalog /Pages 2 0 R >>", None,
                   "<< /Type /XObject /Subtype /Image /Width 1 /Height 1 /ColorSpace /DeviceGray /BitsPerComponent 8 /Length 1 >>\n"
                   "stream\n\x80\nendstream",
                   "<< /Type /XObject /Subtype /Form /BBox [0 0 2000 2000] /Resources << /XObject << /Im1 3 0 R >> >> "
                   f"/Length {len(form)} >>\nstream\n{form}\nendstream",
                   f"<< /Length {len(draws)} >>\nstream\n{draws}\nendstream",
                   "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] /Resources << /XObject << /Fm1 4 0 R >> >> /Contents 5 0 R >>"]
        _write(Path(tmp) / "form.pdf", objects, ["6 0 R"])
        return text_quality(Path(tmp) / "form.pdf")["image_pages"]


_got = image_pages("q 600 0 0 780 6 31 cm /Fm1 Do Q", "q 1 0 0 1 0 0 cm /Im1 Do Q")
check("a scan in a form that the page makes large is a picture over the page", _got == 1, _got)
_got = image_pages("q 0.05 0 0 0.05 6 31 cm /Fm1 Do Q", "q 1900 0 0 1900 0 0 cm /Im1 Do Q")
check("... a logo in a form that it makes small is not", _got == 0, _got)
check("joined letters that the reader spells out are not odd", [_odd(c) for c in "\ue103\ue104\ue09d\ue098\ue001"] == [False] * 4 + [True])

print(f"\n{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
