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
    checks.append(ok)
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
    for name in ("continue_table", "table_doubts"):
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
    check("batch: both papers have a note on the tables",
          [(papers[s]["reading"], "reading tables (TypeError" in papers[s]["reading_notes"]) for s in (".pdf", ".xml")]
          == [("note", True), ("note", True)], papers)

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
