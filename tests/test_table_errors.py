"""An error of the tool in reading a table must not lose the paper
(pdf_tables.Sheet, pdf_layout.read_layout, pdf_text.table_rows,
xml_text.XmlReader). The errors are made up: a function is replaced by one
that fails."""
import contextlib
import csv
import io
import sys
import tempfile
import warnings
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
import batch  # noqa: E402
import pdf_layout  # noqa: E402
import pdf_tables  # noqa: E402
import pdf_text  # noqa: E402
import xml_text  # noqa: E402
from make_pdf import make_layout_pdf  # noqa: E402
from matcher import load_profile  # noqa: E402

checks = []


def check(name, ok, detail=""):
    ok = bool(ok)
    checks.append(bool(ok))
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {detail}"))


def fails(*args, **kwargs):
    raise TypeError("made-up fault")


PROFILE = ROOT / "config" / "profiles" / "transparency.yaml"
BODY = [f"The keepers of hall {n} were asked about the lamps they had lit in the night." for n in range(9)]


def page(label):
    """Running text, then a table of three rows and two columns under its caption."""
    items = [("text", 72, 740 - 14 * k, 10, line) for k, line in enumerate(BODY)]
    items.append(("text", 72, 560, 8, f"{label}. Lamps of each hall."))
    for k, (hall, lamps) in enumerate((("Hall", "Lamps"), ("North", "31"), ("East", "42"), ("West", "53"))):
        items += [("text", 72, 540 - 12 * k, 8, hall), ("text", 200, 540 - 12 * k, 8, lamps)]
    return items


XML = """<article><front><article-meta><title-group><article-title>Lamps</article-title></title-group>
</article-meta></front><body><sec><title>Methods</title><p>We counted the lamps.</p>
<table-wrap><label>Table 1</label><caption><p>Lamps of each hall.</p></caption>
<table><thead><tr><th>Hall</th><th>Lamps</th></tr></thead>
<tbody><tr><td>North</td><td>31</td></tr></tbody></table></table-wrap></sec></body></article>"""


def read(path, **options):
    """(sentences, tables, quality) of a paper."""
    tables, quality = [], {}
    if path.suffix == ".xml":
        rows = xml_text.extract_sentences_xml(path, tables=tables, quality=quality, **options)
    else:
        rows = pdf_text.extract_sentences(path, tables=tables, quality=quality, **options)
    return rows, tables, quality


def texts(rows):
    return " ".join(r["sentence"] for r in rows)


def errors(quality):
    return [(where, type(e).__name__) for where, e in quality.get("table_errors", [])]


def halls(table):
    return [c["text"] for c in table["cells"] if c["text"] in ("North", "East", "West", "31", "42", "53")]


with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    pdf, two, xml = tmp / "a.pdf", tmp / "two.pdf", tmp / "b.xml"
    make_layout_pdf(pdf, [page("Table 1")])
    make_layout_pdf(two, [page("Table 1"), page("Table 1 (continued)")])
    xml.write_text(XML, encoding="utf-8")

    rows, tables, quality = read(pdf)
    check("no fault: the cells, no check, no error",
          (halls(tables[0]), tables[0]["check"], errors(quality)) == (["North", "31", "East", "42", "West", "53"], "", []),
          (tables, quality))
    good = texts(r for r in rows if r["part"] != "tables_figures")

    # --- the cells of a table ---------------------------------------------------
    with mock.patch.object(pdf_tables, "table_cells", fails):
        rows, tables, quality = read(pdf)
    check("cells fail: the table is there without cells, and says why",
          [(t["table"][:7], t["cells"], t["check"]) for t in tables]
          == [("Table 1", [], "an error of the tool while reading it (TypeError)")], tables)
    check("cells fail: the error with its page", set(errors(quality)) == {(1, "TypeError")}, quality)
    check("cells fail: the running text is the same",
          texts(r for r in rows if r["part"] != "tables_figures") == good, rows)
    check("cells fail: the lines of the table are kept as text of the table",
          "North" in texts(r for r in rows if r["part"] == "tables_figures"), rows)
    with mock.patch.object(pdf_tables, "table_cells", fails):
        rows, _, _ = read(pdf, table_text="cells")
    check("cells fail with table_text cells: the lines are kept",
          "North" in texts(r for r in rows if r["part"] == "tables_figures"), rows)

    with mock.patch.object(pdf_tables, "ruled_tables", fails):
        rows, tables, quality = read(two)
    check("tables without a caption are looked for from page 2, and fail: those with one keep their cells",
          [halls(t) for t in tables] == [["North", "31", "East", "42", "West", "53"]] * 2, tables)
    check("tables without a caption fail: the error with its page", errors(quality) == [(2, "TypeError")], quality)

    # --- a table without a caption --------------------------------------------------
    def tags_fail(self, lines, cells, later=False):
        return (self.attempt(None, fails) if later else None) or cells

    def small(y, rows, rules):
        """Rows of three columns from y down, between rules or not."""
        items = [("rect", 72, y + 12, 300, 0), ("rect", 72, y - 4, 300, 0),
                 ("rect", 72, y - 4 - 12 * len(rows), 300, 0)] if rules else []
        for k, row in enumerate((("Hall", "Lamps", "Oil"), *rows)):
            items += [("text", 72 + 100 * n, y - 12 * k, 8, text) for n, text in enumerate(row)]
        return items

    def prose(y, lines=BODY):
        return [("text", 72, y - 14 * k, 10, line) for k, line in enumerate(lines)]

    first, second = [("North", "31", "yes"), ("East", "42", "no")], [("West", "53", "yes"), ("South", "64", "no")]
    fault = "an error of the tool while reading it (TypeError)"
    # after text: a table of its own; with a caption far below it: the table
    # of the caption; at the top of the page: the rest of the table before
    alone = [prose(740), prose(740, BODY[:4]) + small(640, first, True)]
    named = [prose(740), small(760, first, True) + prose(690) + [("text", 72, 540, 8, "Table 1. Lamps of each hall.")]]
    rest = [prose(740, BODY[:4]) + [("text", 72, 620, 8, "Table 1. Lamps of each hall.")] + small(600, first * 21, True),
            small(760, second, False) + prose(690)]
    for name, pages, n in (("a table without a caption", alone, 0), ("a caption and a table apart", named, 0),
                           ("the rest of a table on the next page", rest, 1)):
        make_layout_pdf(tmp / "bare.pdf", pages)
        _, tables, _ = read(tmp / "bare.pdf")
        with mock.patch.object(pdf_tables.Sheet, "better_grid", tags_fail):
            _, faulty, quality = read(tmp / "bare.pdf")
        check(f"{name}: read on page 2", [(t["page"], bool(t["cells"])) for t in tables[n:]] == [(2, True)], tables)
        check(f"{name}: an error of its tags is in its check, and the cells stay",
              [(t["cells"], t["check"].startswith(fault)) for t in faulty] == [(t["cells"], t["page"] == 2) for t in tables]
              and errors(quality) == [(2, "TypeError")], [(t["table"], t["check"]) for t in faulty])

    # --- a whole page -------------------------------------------------------------
    real = pdf_layout.find_floats

    def second_page_fails(sheet, lines, body, repeated, heading, captionless, n, *rest):
        return fails() if n == 2 else real(sheet, lines, body, repeated, heading, captionless, n, *rest)

    with mock.patch.object(pdf_layout, "find_floats", second_page_fails):
        rows, tables, quality = read(two)
    check("a page fails: the table of the other page is read",
          [(t["page"], halls(t)) for t in tables] == [(1, ["North", "31", "East", "42", "West", "53"])], tables)
    check("a page fails: the error with its page", errors(quality) == [(2, "TypeError")], quality)
    check("a page fails: its text is running text",
          "West" in texts(r for r in rows if r["page"] == 2 and r["part"] != "tables_figures"), rows)

    # --- after the pages ------------------------------------------------------------
    for name in ("continue_table", "under_last_names", "table_doubts"):
        with mock.patch.object(pdf_text, name, fails):
            rows, tables, quality = read(two)
        check(f"{name} fails: the cells are kept, and the table says so",
              [halls(t) for t in tables] == [["North", "31", "East", "42", "West", "53"]] * 2
              and tables[1]["check"].startswith("an error of the tool while reading it (TypeError)")
              and (2, "TypeError") in errors(quality), (tables, quality))

    # --- XML ------------------------------------------------------------------------
    with mock.patch.object(xml_text, "table_cells_xml", fails):
        rows, tables, quality = read(xml)
        by_cells, _, _ = read(xml, table_text="cells")
    check("XML: the table without cells, and says why",
          [(t["table"], t["cells"], t["check"]) for t in tables]
          == [("Table 1", [], "an error of the tool while reading it (TypeError)")], tables)
    check("XML: the error, without a page", errors(quality) == [("", "TypeError")], quality)
    check("XML: the text and the rows of the table are read",
          "We counted the lamps." in texts(rows) and "North | 31" in texts(rows), rows)
    check("XML with table_text cells: the rows are read instead", "North | 31" in texts(by_cells), by_cells)

    # --- without a dict for the errors: a warning ------------------------------------
    for reader, module, name, path in ((pdf_text.extract_sentences, pdf_tables, "table_cells", pdf),
                                       (xml_text.extract_sentences_xml, xml_text, "table_cells_xml", xml)):
        with mock.patch.object(module, name, fails), warnings.catch_warnings(record=True) as said:
            warnings.simplefilter("always")
            reader(path, tables=[])
        said = [str(w.message) for w in said if "error of the tool" in str(w.message)]
        check(f"{path.suffix}: a warning names the file and the error",
              len(said) == 1 and path.name in said[0] and "TypeError" in said[0], said)

    # --- a batch run -------------------------------------------------------------------
    def run_batch(out, *options):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            batch.main([str(PROFILE), str(pdf), str(xml), "--out", str(out), *options])
        with open(out / "papers.csv", encoding="utf-8-sig", newline="") as f:
            return {Path(r["file"]).suffix: r for r in csv.DictReader(f)}

    with mock.patch.object(pdf_tables, "table_cells", fails), mock.patch.object(xml_text, "table_cells_xml", fails):
        papers = run_batch(tmp / "out", "--tables")
        for path in (pdf, xml):
            _, _, error = batch.read_one(load_profile(PROFILE), path, False, tables=[], checks={})
            check(f"{path.suffix}: read_one gives no error for the paper", error == "", error)
            try:
                batch.read_one(load_profile(PROFILE), path, False, stop_on_error=True, tables=[], checks={})
                raised = ""
            except TypeError as e:
                raised = str(e)
            check(f"{path.suffix}: stop_on_error raises the error", raised == "made-up fault", raised)
    # an error that has the name of pdfium's is not an unreadable file here
    class PdfiumError(RuntimeError):
        pass

    def pdfium_fails(*args, **kwargs):
        raise PdfiumError("made-up fault")

    with mock.patch.object(pdf_tables, "table_cells", pdfium_fails):
        for name, given in (("", dict(checks={})), (", without a dict for the checks", {})):
            try:
                got = batch.read_one(load_profile(PROFILE), pdf, False, stop_on_error=True, tables=[], **given)
            except PdfiumError as e:
                got = str(e)
            check(f"stop_on_error raises a PdfiumError of a table{name}", got == "made-up fault", got)
        sentences, _, error = batch.read_one(load_profile(PROFILE), pdf, False, tables=[], checks={})
        check("... and without the option the paper is read", bool(sentences) and error == "", error)
    row = batch.quality(pdf, True, "", [], False, {"error": KeyError("x"), "table_errors": [(1, TypeError("y"))]})
    check("both faults are in the note: the tables and the text checks",
          "reading tables (TypeError" in row["reading_notes"]
          and "quality check failed: KeyError" in row["reading_notes"] and row["reading"] == "note", row)
    check("batch: both papers have a note on the tables",
          [(papers[s]["reading"], "reading tables (TypeError" in papers[s]["reading_notes"]) for s in (".pdf", ".xml")]
          == [("note", True), ("note", True)], papers)

# a caption whose table could not be read at first, and then was by its rules
class Finder(pdf_tables.FloatFinder):
    def __init__(self, second):
        cells = [dict(row=r, col=c, row_span=1, col_span=1, role="body", text="5") for r in (1, 2, 3) for c in (1, 2)]
        lines = [mock.Mock(text="5 5", left=50, right=90, bottom=700 - 12 * k, top=708 - 12 * k) for k in range(3)]
        self.lines, self.taken, self.body, self.repeated = lines, set(), 10, lambda text: False
        self.floats = [dict(kind="table", cells=[], error="TypeError", lines=["Table 1"], low=720, reach=90)]
        self.sheet = mock.Mock(attempt=lambda *args: [([0, 1, 2], cells)], drawn=([], []))
        self.later_grid = lambda ks, cells: (cells, second)


for _second in ({}, {"error": "ValueError"}):
    finder = Finder(_second)
    finder.read_ruled_tables(False)
    fl = finder.floats[0]
    check(f"a table that was read after an error keeps only the errors of that reading: {_second}",
          len(fl["cells"]) == 6 and {k: v for k, v in fl.items() if k == "error"} == _second, fl)

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
