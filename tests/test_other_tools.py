"""Tests for evaluation/other_tools.py with made-up output of GROBID, Docling
and PyMuPDF4LLM and made-up runs."""
import contextlib
import csv
import io
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / d) for d in ("evaluation", "tests", "src")]
import other_tools as tools  # noqa: E402
from make_pdf import make_pdf  # noqa: E402

checks = []


def check(name, ok, detail=""):
    checks.append(bool(ok))
    print(("ok  " if ok else "NG  ") + name + ("" if ok else f"\n    {detail}"))


INTRO = "Little is known about how the people of a small town use their library in the winter."
METHODS = "We asked the readers of three reading rooms how often they had come in the week before."
THANKS = "We thank the town for the keys to the reading rooms and for the tea."

# --- GROBID ---------------------------------------------------------------------------
TEI = f"""<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader><fileDesc><titleStmt>
<title level="a">Reading in winter</title></titleStmt></fileDesc><profileDesc><abstract><div><p>A short abstract.</p>
</div></abstract><textClass><keywords><term>towns</term> <term>books</term></keywords></textClass></profileDesc></teiHeader><text><body>
<div><head n="1.">Introduction</head><p>{INTRO} <ref type="bibr">[1]</ref></p></div>
<div><head n="2.">Methods</head><p>{METHODS}</p></div>
<figure><head>Figure 1</head><figDesc>The town.</figDesc></figure>
<figure type="table"><head>Table 1 .</head><label>1</label><figDesc>Books</figDesc><table>
<row><cell cols="2">Town</cell><cell>Books</cell></row>
<row><cell>North</cell><cell>of the river</cell><cell>12</cell></row></table><note><p>Counted twice.</p></note></figure>
<note place="foot">Page 1 of 9</note></body>
<back><div type="acknowledgement"><div><head>Thanks</head><p>{THANKS}</p></div></div>
<listOrg type="funding"><org>The town</org></listOrg>
<div type="references"><listBibl><biblStruct><title>Old book</title></biblStruct></listBibl></div></back></text></TEI>"""

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    (tmp / "P1.xml").write_text(TEI, encoding="utf-8")
    rows, tables = tools.grobid(tmp / "P1.xml")
    check("grobid: headings, paragraphs and what it sets apart",
          rows == [("title", False, "Reading in winter"), ("abstract", False, "A short abstract."),
                   ("abstract", False, "towns books"),
                   ("other", True, "Introduction"), ("other", False, INTRO + " [1]"),
                   ("other", True, "Methods"), ("other", False, METHODS),
                   ("tables_figures", False, "Figure 1 The town."), ("tables_figures", False, "Table 1 . Books"),
                   ("tables_figures", False, "Counted twice."),
                   ("tables_figures", False, "TownBooks"), ("tables_figures", False, "Northof the river12"),
                   ("tables_figures", False, "Page 1 of 9"),
                   ("other", True, "Thanks"), ("other", False, THANKS), ("references", False, "Old book")], rows)
    check("grobid: a cell over two columns moves the next one on",
          [(c["row"], c["col"], c["col_span"], c["role"], c["text"]) for c in tables[0][1]]
          == [(1, 1, 2, "body", "Town"), (1, 3, 1, "body", "Books"), (2, 1, 1, "body", "North"),
              (2, 2, 1, "body", "of the river"), (2, 3, 1, "body", "12")] and len(tables) == 1, tables)


# --- Docling ---------------------------------------------------------------------------
def ref(kind, n):
    return {"$ref": f"#/{kind}/{n}"}


def words(label, text, children=()):
    return dict(label=label, text=text, children=list(children), prov=[dict(page_no=1)])


def box(row, col, text, header=False, col_span=1):
    return dict(start_row_offset_idx=row, start_col_offset_idx=col, text=text, column_header=header,
                row_span=1, col_span=col_span)


DOC = dict(
    body=dict(children=[ref("texts", 0), ref("groups", 0), ref("tables", 0), ref("texts", 3), ref("tables", 1)]),
    texts=[words("section_header", "1. Introduction"), words("list_item", INTRO), words("caption", "Table 1. Books"),
           words("page_footer", "Page 1 of 9")],
    groups=[dict(children=[ref("texts", 1)])],
    tables=[dict(captions=[ref("texts", 2)], children=[ref("texts", 2)], prov=[dict(page_no=1)], data=dict(
                 table_cells=[box(0, 0, "Town", True), box(0, 1, "Books", True), box(1, 0, "North"), box(1, 1, "12")])),
            dict(captions=[], children=[], prov=[dict(page_no=2)], data=dict(
                 table_cells=[box(0, 0, "TA B L E 2 Rooms", True, 2), box(1, 0, "Town"), box(1, 1, "Rooms", True),
                              box(2, 0, "South"), box(2, 1, "34")]))])

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    (tmp / "in").mkdir()
    (tmp / "in/P1.json").write_text(json.dumps(DOC), encoding="utf-8")
    rows, tables = tools.docling(tmp / "in/P1.json")
    check("docling: reading order, groups opened, page footers and captions apart",
          [r for r in rows if r[0] == "other"] == [("other", True, "1. Introduction"), ("other", False, INTRO)]
          and [r[2] for r in rows if r[0] == "tables_figures"]
          == ["Town", "Books", "North", "12", "Table 1. Books", "Page 1 of 9", "TA B L E 2 Rooms", "Town", "Rooms",
              "South", "34"], rows)
    check("docling: a caption in the first row of the table is no row",
          [(name, [(c["row"], c["text"]) for c in cells if c["col"] == 1]) for name, cells in tables]
          == [("Table 1. Books", [(1, "Town"), (2, "North")]), ("TA B L E 2 Rooms", [(1, "Town"), (2, "South")])],
          tables)
    tools.convert("docling", tmp / "in", tmp / "run")
    with open(tmp / "run/tables.csv", encoding="utf-8-sig", newline="") as f:
        cells = [(c["table"], c["page"], c["role"], c["header"], c["row_label"], c["text"]) for c in csv.DictReader(f)]
    check("convert: cells with their column heading and row label", cells[3] == ("no. 1", "1", "body", "Books", "North", "12")
          and cells[-1] == ("no. 2", "2", "body", "Rooms", "South", "34"), cells)
    check("docling: the first cell of a heading row is a heading too", cells[4][2] == "header" and cells[6][3] == "Town",
          cells)

    # Docling can give a row after the next one: the same cells in another order are the same table
    mixed = json.loads(json.dumps(DOC))
    boxes = mixed["tables"][0]["data"]["table_cells"]
    boxes[:] = [boxes[n] for n in (0, 2, 3, 1)]
    (tmp / "in/P1.json").write_text(json.dumps(mixed), encoding="utf-8")
    check("docling: cells in another order make the same table", tools.docling(tmp / "in/P1.json")[1] == tables,
          tools.docling(tmp / "in/P1.json")[1])

    make_pdf(tmp / "in/P2.pdf", [[INTRO], [METHODS]])
    tools.convert("text", tmp / "in", tmp / "plain")
    text, running, headings, _ = tools.read_text(tmp / "plain/sentences/P2.csv")
    check("text: every page, no headings", text == tools.letters(INTRO + METHODS) and all(running) and headings == {},
          (text, headings))


# --- PyMuPDF4LLM -----------------------------------------------------------------------
def part(kind, *lines, table=None):
    """A box of its JSON; a line is the texts of its spans."""
    return dict(boxclass=kind, table=table and dict(extract=table),
                textlines=[dict(spans=[dict(text=t) for t in line]) for line in lines] or None)


PAGES = dict(pages=[
    dict(page_number=1, boxes=[part("page-header", ["Town news"]), part("title", ["Reading in ", "winter"]),
                               part("section-header", ["1. Introduction"]),
                               part("text", ["Little is known ", "about towns"], ["and their books."])]),
    dict(page_number=2, boxes=[part("caption", ["Table 1. Books"]),
                               part("table", table=[["Town", "Books"], ["North", None], ["South\nend", "12"]]),
                               part("list-item", ["one room"]), part("picture"), part("page-footer", ["2"])])])

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    (tmp / "in").mkdir()
    (tmp / "in/P1.json").write_text(json.dumps(PAGES), encoding="utf-8")
    rows, tables = tools.pymupdf4llm(tmp / "in/P1.json")
    check("pymupdf4llm: titles are headings; captions, page headers and footers are apart",
          rows == [("tables_figures", False, "Town news"), ("other", True, "Reading in winter"),
                   ("other", True, "1. Introduction"), ("other", False, "Little is known about towns and their books."),
                   ("tables_figures", False, "Table 1. Books"), ("tables_figures", False, "Town"),
                   ("tables_figures", False, "Books"), ("tables_figures", False, "North"),
                   ("tables_figures", False, "South end"), ("tables_figures", False, "12"),
                   ("other", False, "one room"), ("tables_figures", False, ""), ("tables_figures", False, "2")], rows)
    check("pymupdf4llm: cells by row and column, lines of one joined, none for an empty one, no heading cells",
          [(c["row"], c["col"], c["text"], c["role"], c["page"]) for c in tables[0][1]]
          == [(1, 1, "Town", "body", 2), (1, 2, "Books", "body", 2), (2, 1, "North", "body", 2),
              (3, 1, "South end", "body", 2), (3, 2, "12", "body", 2)] and len(tables) == 1, tables)
    tools.convert("pymupdf4llm", tmp / "in", tmp / "run")
    with open(tmp / "run/tables.csv", encoding="utf-8-sig", newline="") as f:
        check("convert pymupdf4llm: its cells in the form of a batch run",
              [(c["paper_id"], c["table"], c["row"], c["col"]) for c in csv.DictReader(f)]
              == [("P1", "no. 1", r, c) for r, c in (("1", "1"), ("1", "2"), ("2", "1"), ("3", "1"), ("3", "2"))])

# --- the measures ----------------------------------------------------------------------
check("letters alone are compared", tools.letters("SpO 2 (95%), x\u00b2: \ufb01ne-") == "spoxfine")
check("a heading without its number and spaces", tools.heading("2.1. Study design") == "studydesign"
      and tools.heading("Study 2") == "study2")

# 60 letters of running text; the other text has the first 30 and, after a gap, the last 20 (shorter than a run)
A, B = "abcdefghij" * 3, "klmnopqrstuvwxyzklmnopqrstuvwx"
check("text is found in runs of 25 letters", tools.covered(A + B, [True] * 60, A + "-" + B[10:]) == (30, 60),
      tools.covered(A + B, [True] * 60, A + "-" + B[10:]))
check("letters that are no running text do not count", tools.covered(A + B, [False] * 10 + [True] * 50, A) == (20, 50))
# four pieces of 25 letters in the order 1 3 2 4: the longest series in order has three
P = ["".join(chr(97 + (7 * k * k + 3 * k + n * n * (k % 5 + 1)) % 26) for k in range(25)) for n in range(1, 5)]
check("order: three of four pieces stand in the order of the XML",
      tools.in_order("".join(P), [True] * 100, P[0] + P[2] + P[1] + P[3]) == (3, 4),
      tools.in_order("".join(P), [True] * 100, P[0] + P[2] + P[1] + P[3]))
check("order: the first piece moved to the end leaves three in order",
      tools.in_order("".join(P), [True] * 100, P[1] + P[2] + P[3] + P[0]) == (3, 4))
check("order: a piece that stands twice in either text says nothing",
      tools.in_order("".join(P), [True] * 100, "".join(P) + P[1]) == (3, 3)
      and tools.in_order(P[0] + P[1] + P[0] + P[2], [True] * 100, P[0] + P[1] + P[2]) == (2, 2))


def table_of(rows, name="Table 1", page=""):
    """Cells of a table whose first row is its header."""
    return [dict(c, table=name, page=page) for c in tools.label_cells(
        [tools.cell(r, k, text, r == 1) for r, row in enumerate(rows, 1) for k, text in enumerate(row, 1)])]


XML = {("P1", "1"): table_of([["Town", "Books"], ["North", "12"], ["South", "34"], ["East", "56"]]),
       ("P1", "2"): table_of([["Room", "Chairs"], ["Red", "70"], ["Blue", "81"]])}
first, second = table_of([["Town", "Books"], ["North", "12"]]), table_of([["Town", "Books"], ["South", "34"], ["East", "65"]])
got = tools.table_measures(XML, [second, first])
# XML cells: 6 + 4. Found: North 12 South 34 East = 5, all in their place. Table 2 is missed.
check("tables are matched by their words; the parts of one come together; a missed one counts",
      got == {"tables_found": (1, 2), "cells_found": (5, 10), "cells_placed": (5, 10), "grid_right": (0, 2)}, got)
got = tools.table_measures(XML, [XML["P1", "2"], XML["P1", "1"]])
check("tables without a number are matched too", got == {"tables_found": (2, 2), "cells_found": (10, 10),
                                                         "cells_placed": (10, 10), "grid_right": (2, 2)}, got)
check("a table with other words belongs to none", tools.matched(XML, [table_of([["Year", "Rain"], ["North", "9"]])]) == {})
check("no word on column headings: cells_placed is not measured",
      "cells_placed" not in tools.table_measures(XML, [first], headers=False))

# what the tool has that the XML has not. Table 1 of the XML: 12 34 56, each once. The tool: 12 twice, 34, 99 and
# the heading "Books" as a body cell; a table of nothing in the XML (2 cells of two letters or more, "7" too short);
# and one that the XML has without a number
shown = [[dict(c, role="body") for c in table_of([["Town", "Books"], ["North", "12"], ["North", "12"], ["South", "34"]])],
         table_of([["Year", "Rain"], ["Spring", "99"], ["7", "8"]]), table_of([["Word", "Meaning"], ["RCT", "trial"]])]
got = tools.precision_measures(XML, {"Words": shown[2]}, shown)
# body cells of the first: Town Books North 12 North 12 South 34; the second North and 12 are in the XML once only
check("cells_right: each cell counts once, headings of the XML count, tables not in the XML are wrong",
      got["cells_right"] == (6, 10), got)
check("tables_right: a table that the XML has without a number is left out", got["tables_right"] == (1, 2), got)
check("no table and no cell: no share of right ones", tools.precision_measures(XML, {}, []) == {"cells_found_signs": (0, 10)})
signed = {("P1", "1"): table_of([["Town", "Rain"], ["North", "-1.23"], ["South", "<0.05"], ["East", "3\u00b74 \u00b1 1"], ["West", "(50)"]])}
read = [table_of([["Town", "Rain"], ["North", "123"], ["South", "0.05"], ["East", "3.4\u00b11"], ["West", "50"]])]
check("without signs every cell is the same", tools.table_measures(signed, read)["cells_found"] == (8, 8))
check("with signs a lost minus, point and < count, a bracket and a space do not",
      tools.precision_measures(signed, {}, read)["cells_found_signs"] == (6, 8), tools.precision_measures(signed, {}, read))
for name, xml_text_, tool_text_, same in (
        ("a lost point", "1.23", "123", False), ("a middle dot is a point", "3\u00b74", "3.4", True),
        ("a dash for a minus is a minus", "\u22121.2", "\u20131.2", True), ("a lost minus", "\u22121.2", "1.2", False),
        ("a lost plus-minus", "12\u00b13", "123", False), ("less than for at most", "\u22645", "<5", False),
        ("a space and a bracket", "12 (3)", "123", True)):
    check(f"with_signs: {name}", (tools.with_signs(xml_text_) == tools.with_signs(tool_text_)) == same,
          (tools.with_signs(xml_text_), tools.with_signs(tool_text_)))
twice = {("P1", "1"): table_of([["Town", "Books"], ["North", "12"], ["South", "12"], ["East", "56"]])}
got = tools.precision_measures(twice, {}, [table_of([["Town", "Books"], ["North", "12"], ["South", "78"], ["East", "90"]])])
check("cells_found_signs is over all cells, as cells_found is", got["cells_found_signs"] == (5, 6), got)

# --- the comparison ----------------------------------------------------------------------
COLUMNS = ["part", "is_heading", "sentence"]


def write_run(folder, texts, tables):
    (folder / "sentences").mkdir(parents=True)
    for pid, rows in texts.items():
        with open(folder / "sentences" / f"{pid}.csv", "w", encoding="utf-8-sig", newline="") as f:
            csv.writer(f).writerows([COLUMNS, *rows])
    with open(folder / "tables.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, tools.CELL_COLUMNS, restval="", extrasaction="ignore")
        w.writeheader()
        w.writerows(dict(c, paper_id=pid) for pid, cells in tables.items() for c in cells)


xml_text = [["title", False, "Reading in winter"], ["introduction", True, "Introduction"], ["introduction", False, INTRO],
            ["methods", True, "2. Methods"], ["methods", False, METHODS], ["tables_figures", True, "Table 1"]]
tool_text = [["other", True, "Received 3 May"], ["other", True, "Reading in winter"], ["other", True, "Introduction"],
             ["other", False, INTRO], ["other", True, "North"], ["other", False, METHODS], ["other", True, "Table 1"],
             ["other", True, "Authors"]]
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    grid, other = (table_of([["Town", f"{delta} books"], ["North", "12"], ["South", "34"]]) for delta in "\u0394\u2206")
    write_run(tmp / "xml", {"P1": xml_text, "P2": xml_text}, {"P1": grid, "P2": grid})
    write_run(tmp / "a", {"P1": xml_text, "P2": xml_text}, {"P1": grid, "P2": grid})
    write_run(tmp / "b", {"P1": tool_text}, {"P1": other})
    sample = [dict(paper_id="P1", journal="J1", weight="3"), dict(paper_id="P2", journal="J2", weight="1")]
    found = tools.compare(sample, tmp / "xml", {"A": tmp / "a", "B": tmp / "b"})
    m = found["B"]["P1"]
    check("headings: one of two found; those before the first and after the last known one are left out: 3 of 4 right",
          m["headings_found"] == (0.5, 1) and m["headings_right"] == (0.75, 1), m)
    # its headings: Received, Reading in winter, Introduction, North, Table 1, Authors
    check("headings_right_all: three of all six", m["headings_right_all"] == (0.5, 1), m)
    check("the increment sign is a Delta", m["cells_placed"] == (4, 4), m)
    m = found["B"]["P2"]
    check("a paper that a tool does not have counts as nothing found",
          m["text_found"] == (0.0, 1) and m["headings_found"] == (0.0, 1) and m["tables_found"] == (0, 1)
          and m["cells_found"] == (0, 4) and "text_in_xml" not in m, m)
    check("papers are weighted: 3 of 4", tools.summarise(sample, found["B"], "text_found")["value"] == 0.75)
    check("a difference is taken on the same papers",
          tools.summarise(sample, found["B"], "cells_found", found["A"])["value"] == -0.25
          and tools.summarise(sample, found["B"], "headings_right", found["A"])["papers"] == 1)
    with open(tmp / "sample.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, sample[0])
        w.writeheader()
        w.writerows(sample)
    with contextlib.redirect_stdout(io.StringIO()):
        tools.main(["compare", str(tmp / "sample.csv"), str(tmp / "xml"), f"A={tmp / 'a'}", f"B={tmp / 'b'}",
                    "--out", str(tmp / "out")])
    page = (tmp / "out/report.md").read_text(encoding="utf-8")
    check("the report has each tool and the difference", "| text_found | 100.0 | 75.0 |" in page
          and "| text_found | -25.0 |" in page, page)

# two tools with different numbers of cells: 80 of 100 and 40 of 80 in all, so 80% - 50% = 30 points
rows = [(4, 5, 1, 2, 1, n) for n in range(10)] + [(4, 5, 3, 6, 1, n) for n in range(10)]
e = tools.share_difference(rows)
check("a difference of shares with different denominators", abs(e["value"] - 0.3) < 1e-12 and e["units"] == 10, e)
check("no spread between the units: no width", abs(e["high"] - e["low"]) < 1e-9, e)
# ten units; one share is 0.5 in all, the other is 1 in five units and 0 in five: by hand its variance is
# 10 / 9 * 10 * 0.05 ** 2 = 1 / 36, and t with 9 degrees of freedom is 2.2622
e = tools.share_difference([(n % 2, 1, 1, 2, 1, n) for n in range(10)])
check("the interval of a difference by hand", abs(e["value"]) < 1e-12 and abs(e["high"] - 2.26216 / 6) < 1e-4, e)
# one unit has 91 of the 100 cells of the first run, and all have the same in the other
check("the cells of one run in few units: no interval",
      tools.share_difference([(1, 91 if n == 0 else 1, 1, 2, 1, n) for n in range(10)])["low"] is None)
check("... or those of the first run", tools.share_difference(
    [(1, 2, 1, 91 if n == 0 else 1, 1, n) for n in range(10)])["low"] is None)
check("fewer than ten units: no interval", tools.share_difference(rows[:9])["low"] is None)
runs = [{"P1": {"cells_right": (1, 2)}, "P2": {}}, {"P1": {"cells_right": (1, 1)}, "P2": {"cells_right": (0, 3)}}]
pair = [dict(paper_id=i, weight="1") for i in ("P1", "P2")]
check("a paper where one tool shows no cell stays in the share of the other: 1/2 - 1/4",
      tools.summarise(pair, runs[0], "cells_right", runs[1])["value"] == 0.25)

# --- the command ----------------------------------------------------------------------
for wrong in ("mine", "=run", "mine="):
    said = io.StringIO()
    try:
        with contextlib.redirect_stderr(said):
            tools.main(["compare", "no.csv", "no", "mine=run", wrong, "--out", "no"])
        code = "not refused"
    except SystemExit as e:
        code = e.code
    check(f"a run given as {wrong!r} is refused", code == 2 and f"not {wrong!r}" in said.getvalue(), (code, said.getvalue()))

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
