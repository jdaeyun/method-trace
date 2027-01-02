"""Test the table cells: the grid rebuilt from PDF positions
(table_grid), the XML reader's cells, and tables.csv. All tables are
made up."""
import csv
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
from errors import MethodTraceError  # noqa: E402
from table_columns import is_value  # noqa: E402
from table_grid import build, continue_table  # noqa: E402
from table_rows import aligned_rows, centred_labels, centred_rows, pitched_rows  # noqa: E402

checks = []


def check(name, ok, detail=""):
    checks.append(bool(ok))
    print(("OK  " if ok else "NG  ") + name + ("" if ok else f"  {detail}"))


def piece(text, x, y, size=8.0, char=4.0):
    """A piece of text at x (left) and y (baseline), about char points
    a letter."""
    return dict(text=text, left=x, bottom=y, right=x + char * len(text), top=y + size)


def grid(cells):
    return {(c["row"], c["col"]): c for c in cells}


# 1. A small table: header, a rule under it, short rows, single lines
pieces = [piece("Study", 50, 700), piece("Year", 150, 700), piece("I2", 250, 700)]
for k, (name, year, i2) in enumerate([("Alpha", "2001", "45%"), ("Beta", "2003", "0%"),
                                      ("Gamma", "2010", "87%")]):
    y = 685 - 10 * k
    pieces += [piece(name, 50, y), piece(year, 150, y), piece(i2, 250, y)]
cells = build(pieces, rules=[(696, 1.0)])
g = grid(cells)
check("header row and three body rows", max(c["row"] for c in cells) == 4
      and all(g[(1, k)]["role"] == "header" for k in (1, 2, 3)), cells)
check("a cell knows its column heading and row label",
      g[(4, 3)]["text"] == "87%" and g[(4, 3)]["header"] == "I2"
      and g[(4, 3)]["row_label"] == "Gamma", g.get((4, 3)))
check("no rule: the first row is the header",
      grid(build(pieces))[(1, 2)]["role"] == "header")

# 2. Long cells over several lines, rows spaced apart
pieces = [piece("Study", 50, 700), piece("Findings", 150, 700)]
pieces += [piece("Alpha 2001", 50, 680), piece("Coping was", 150, 680),
           piece("shaped by", 150, 670), piece("family.", 150, 660),
           piece("Beta 2003", 50, 638), piece("Access was", 150, 638),
           piece("hard.", 150, 628)]
cells = build(pieces, rules=[(696, 1.0)])
g = grid(cells)
check("lines of one cell are joined; rows split at the larger gaps",
      g[(2, 2)]["text"] == "Coping was shaped by family." and g[(3, 1)]["text"] == "Beta 2003",
      [(c["row"], c["col"], c["text"]) for c in cells])

# 3. Long cells, rows not spaced apart: a new row at each first-column label
pieces = [piece("Study", 50, 700), piece("Findings", 150, 700)]
pieces += [piece("Alpha", 50, 680), piece("Coping was", 150, 680),
           piece("shaped by", 150, 670), piece("family.", 150, 660),
           piece("Beta", 50, 650), piece("Access was", 150, 650), piece("hard.", 150, 640)]
cells = build(pieces, rules=[(696, 1.0)])
g = grid(cells)
check("rows not spaced apart: split at each label of the first column",
      g[(2, 2)]["text"] == "Coping was shaped by family."
      and g[(3, 2)]["text"] == "Access was hard." and g[(3, 2)]["row_label"] == "Beta",
      [(c["row"], c["col"], c["text"]) for c in cells])

# 4. A heading over two columns, and a note under the table
pieces = [piece("Pooled estimate", 150, 712, char=5.0), piece("Outcome", 50, 700),
          piece("OR", 150, 700), piece("I2", 220, 700),
          piece("Pain", 50, 685), piece("1.4", 150, 685), piece("30%", 220, 685),
          piece("Mood", 50, 675), piece("0.9", 150, 675), piece("12%", 220, 675),
          piece("Note: random-effects models were used.", 50, 660, char=4.5)]
cells = build(pieces, rules=[(696, 1.0)])
g = grid(cells)
i2 = next(c for c in cells if c["text"] == "30%")
check("a heading over two columns heads both", i2["header"] == "Pooled estimate / I2", i2)
note = [c for c in cells if c["role"] == "note"]
check("the last line across the table is a note",
      len(note) == 1 and note[0]["text"].startswith("Note:"), note)

# A heading centred over several columns, with a short rule under it, and
# a rule over all columns but the first
SPAN = [piece("Grade", 220, 720), piece("Outcome", 50, 700), piece("One", 150, 700),
        piece("Two", 220, 700), piece("Three", 290, 700), piece("All", 380, 700),
        piece("Pain", 50, 680), piece("11", 150, 680), piece("12", 220, 680),
        piece("13", 290, 680), piece("36", 380, 680),
        piece("Mood", 50, 665), piece("21", 150, 665), piece("22", 220, 665),
        piece("23", 290, 665), piece("66", 380, 665)]
g = grid(build(SPAN, rules=[(714, 0.5, 148, 315), (694, 1.0, 50, 395)]))
check("a short rule gives the columns of the heading over it",
      [g[(3, k)]["header"] for k in range(2, 6)] == ["Grade / One", "Grade / Two", "Grade / Three", "All"],
      [(k, c["header"]) for k, c in g.items()])
wide = [dict(p, text="Total") if p["text"] == "All" else p for p in SPAN]
g = grid(build(wide, rules=[(714, 0.75, 148, 395), (694, 1.0, 50, 395)]))
check("a rule over all columns but the first does not end the header",
      g[(2, 1)]["role"] == "header" and g[(3, 5)]["header"] == "Grade / Total",
      [(k, c["role"], c["header"]) for k, c in g.items()])
two = SPAN + [piece("Rate", 150, 720)]
g = grid(build(two, rules=[(714, 0.5, 148, 315), (694, 1.0, 50, 395)]))
check("two headings over one rule keep their own columns",
      g[(3, 2)]["header"] == "Rate / One" and g[(3, 3)]["header"] == "Grade / Two",
      [(k, c["header"]) for k, c in g.items()])

# The first cell of a group of rows labels the rows under it; a group row
# (a label alone) does not
from table_grid import label_cells  # noqa: E402


def body_cell(row, col, text):
    return dict(row=row, col=col, text=text, role="body", row_span=1, col_span=1)


made = label_cells([body_cell(1, 1, "Age"), body_cell(1, 2, "Under 40"), body_cell(1, 3, "12"),
                    body_cell(2, 2, "40 or over"), body_cell(2, 3, "30"),
                    body_cell(3, 1, "Setting"),
                    body_cell(4, 2, "Hospital"), body_cell(4, 3, "9")])
labels = {c["text"]: c["row_label"] for c in made}
check("a row without a first cell takes the label above it, but not that of a group row",
      labels["40 or over"] == "Age" and labels["30"] == "Age" and labels["Hospital"] == "", labels)

# 5. A later part of a table without its own header
first = build([piece("Study", 50, 700), piece("Year", 150, 700),
               piece("Alpha", 50, 685), piece("2001", 150, 685)], rules=[(696, 1.0)])
later = build([piece("Beta", 50, 700), piece("2003", 150, 700),
               piece("Gamma", 50, 690), piece("2010", 150, 690)])
cont = continue_table(first, later)
check("a continued part without a header gets the first part's header",
      all(c["role"] == "body" for c in cont)
      and next(c for c in cont if c["text"] == "2003")["header"] == "Year", cont)
again = build([piece("Study", 50, 700), piece("Year", 150, 700),
               piece("Beta", 50, 685), piece("2003", 150, 685)], rules=[(696, 1.0)])
check("a continued part that repeats the header is kept",
      continue_table(first, again) == again)

# ... its first rows under the names of the page before
from table_grid import rows_after, under_last_names  # noqa: E402


def part_of(*rows):
    """The cells of a part of a table: (indent of the label, label or None, value or None) of each row."""
    return label_cells([dict(body_cell(r, col, text), indent=indent if col == 1 else 0) for r, (indent, label, value) in enumerate(rows, 1)
                        for col, text in ((1, label), (2, value)) if text])


def over_page(before, *rows):
    """[(row group, row label)] of the values of a later part, after these rows before it."""
    done = under_last_names(rows_after([], part_of(*before)), part_of(*rows))
    return [(c["row_group"], c["row_label"]) for c in done if c["col"] == 2]


_sizes = ((0, "Town", "9"), (0, "Lamps", None), (1, "Red", "1"))
check("the first rows of a later part stand under the name of the page before",
      over_page(_sizes, (1, "Blue", "2"), (1, "Green", "3"), (0, "Roofs", None), (1, "Flat", "4"), (0, "Walls", "5"))
      == [("Lamps", "Blue"), ("Lamps", "Green"), ("Roofs", "Flat"), ("", "Walls")])
check("... not after a row that stands as far left as the name", over_page(_sizes, (1, "Blue", "2"), (0, "Roofs", "3"), (1, "Flat", "4"))
      == [("Lamps", "Blue"), ("", "Roofs"), ("Roofs", "Flat")])
check("... under the first of two names, when the second has no more rows",
      over_page(((0, "Lamps", None), (1, "Red", "1"), (2, "Small", "2")), (2, "Large", "3"), (1, "Blue", "4"))
      == [("Lamps / Red", "Large"), ("Lamps", "Blue")])
check("... not when no row stands under a name at the end of that page",
      over_page(((0, "Lamps", None), (1, "Red", "1"), (0, "Roofs", "3")), (1, "Flat", "2")) == [("", "Flat")])
check("... a name alone at the end of that page is none of theirs", over_page(((0, "Town", "9"), (0, "Lamps", None)), (1, "Red", "1")) == [("", "Red")])
check("... not when the last name has another one under it, without rows yet",
      over_page(((0, "Lamps", None), (1, "Red", "1"), (0, "Roofs", None)), (1, "Flat", "2")) == [("", "Flat")])
check("... but the rows after those of the name alone stand under the names before it",
      over_page(((0, "Lamps", None), (1, "Red", "1"), (1, "Blue", None)), (2, "Small", "2"), (1, "Green", "3")) == [("", "Small"), ("Lamps", "Green")])
_blocks = ((0, "Lamps", None), (0, "Red", "1"))      # a title of a block, no row indented under it
check("... of the title of a block, until the next title",
      over_page(_blocks, (0, "Blue", "2"), (0, "Paint", "3"), (1, "Dry", "4"), (0, "Green", "5"), (0, "Roofs", None), (0, "Flat", "6"))
      == [("Lamps", "Blue"), ("Lamps", "Paint"), ("Paint", "Dry"), ("Lamps", "Green"), ("Roofs", "Flat")])
_deep = ((0, "Lamps", None), (1, "Red", None), (2, "Small", "1"))
check("... under the first of two names, before a name of the same level of its own",
      over_page(_deep, (2, "Large", "2"), (1, "Blue", None), (2, "Flat", "3"), (0, "Roofs", None), (1, "Dry", "4"))
      == [("Lamps / Red", "Large"), ("Lamps / Blue", "Flat"), ("Roofs", "Dry")])
check("... a name of its own after a page that ends under no name keeps its own",
      over_page(((0, "Town", "9"),), (0, "Lamps", None), (1, "Red", "1"), (0, "Walls", "2")) == [("Lamps", "Red"), ("", "Walls")])
check("... not under all names of the page before, when its own name stands further right than they do there",
      over_page(_deep, (2, "Blue", None), (3, "Flat", "2")) == [("Blue", "Flat")])
check("... a title of a block, which stands no further left, is not put before a name of its own",
      over_page((*_blocks, (0, "Paint", None), (1, "Dry", "2")), (0, "Glass", None), (1, "Clear", "3")) == [("Glass", "Clear")])
_pages = []
for _rows in (_deep, ((1, "Blue", None), (2, "Flat", "2")), ((2, "Large", "3"), (1, "Green", "4"), (0, "Walls", "5"))):
    _page = under_last_names(_pages, part_of(*_rows))
    _pages = rows_after(_pages, _page)
check("... over three pages, where the second one opens with a name of its own",
      [(c["row_group"], c["row_label"]) for c in _pages if c["col"] == 2]
      == [("Lamps / Red", "Small"), ("Lamps / Blue", "Flat"), ("Lamps / Blue", "Large"), ("Lamps", "Green"), ("", "Walls")], _pages)
_wide = part_of((1, "Blue", "2"))
_wide[1:] = [dict(_wide[1], col=3)]
check("... not when the part has another number of columns",
      [c["row_group"] for c in under_last_names(rows_after([], part_of(*_sizes)), _wide)] == ["", ""])


def three(r, *texts):
    return [body_cell(r, col, text) for col, text in enumerate(texts, 1) if text]


_before = rows_after([], label_cells(three(1, "Alpha", "May", "12") + three(2, "Beta", "May", "15")))
_later = under_last_names(_before, label_cells(three(1, "", "June", "18") + three(2, "Gamma", "May", "21") + three(3, "", "June", "24")))
check("the first rows of a later part without a label take the last one of the page before",
      [(c["text"], c["row_label"]) for c in _later if c["col"] == 3] == [("18", "Beta"), ("21", "Gamma"), ("24", "Gamma")], _later)
check("rows_after: the rows are counted on, without the headings and notes",
      [(c["row"], c["text"]) for c in rows_after(_before, label_cells([dict(body_cell(1, 1, "Town"), role="header"), body_cell(2, 1, "Gamma"), dict(body_cell(3, 1, "A note."), role="note")]))]
      == [(1, "Alpha"), (1, "May"), (1, "12"), (2, "Beta"), (2, "May"), (2, "15"), (4, "Gamma")])

# 6. XML tables: thead, colspan and rowspan
from xml_text import extract_sentences_xml  # noqa: E402


def table_cells_xml_of(path):
    found = []
    extract_sentences_xml(path, tables=found)
    return [c for t in found for c in t["cells"]]

XML = """<?xml version="1.0" encoding="UTF-8"?>
<article><front><article-meta><title-group><article-title>A made-up meta-analysis</article-title></title-group></article-meta></front>
<body><sec><title>Results</title><p>Heterogeneity was high (Table 1).</p>
<table-wrap id="t1"><label>Table 1</label><caption><p>Pooled estimates.</p></caption>
<table>
<thead><tr><th rowspan="2">Outcome</th><th colspan="2">Pooled estimate</th></tr>
<tr><th>OR</th><th>I<sup>2</sup></th></tr></thead>
<tbody>
<tr><td rowspan="2">Pain</td><td>1.4</td><td>30%</td></tr>
<tr><td>1.2</td><td>25%</td></tr>
<tr><td>Mood</td><td>0.9</td><td>12%</td></tr>
</tbody></table></table-wrap>
</sec></body></article>
"""
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "made_up.xml"
    path.write_text(XML, encoding="utf-8")
    tables = []
    sentences = extract_sentences_xml(path, tables=tables)
    check("XML: one table with its label and caption",
          len(tables) == 1 and tables[0]["table"] == "Table 1"
          and tables[0]["caption"] == "Pooled estimates.", tables)
    cells = tables[0]["cells"]
    i2 = next(c for c in cells if c["text"] == "25%")
    check("XML: headings over two header rows and a spanning heading",
          i2["header"] == "Pooled estimate / I2" and i2["col"] == 3, i2)
    check("XML: a label that spans two rows labels both", i2["row_label"] == "Pain", i2)
    brk = XML.replace("<td>Mood</td>", "<td>Mood<break/>Sleep</td>")
    path.write_text(brk, encoding="utf-8")
    check("XML: <break/> in a cell is a space",
          any(c["text"] == "Mood Sleep" for c in table_cells_xml_of(path)))
    path.write_text(XML, encoding="utf-8")
    check("XML: the sentences are as before (table rows stay in the text)",
          any(s["sentence"] == "Pain | 1.4 | 30%" for s in sentences))

    # 7. tables.csv from the batch
    from batch import batch  # noqa: E402
    out = Path(tmp) / "out"
    batch(ROOT / "tests/profiles/thematic_synthesis.yaml", [path], out, log=None, tables_too=True)
    with open(out / "tables.csv", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    check("batch --tables writes one row per cell",
          len(rows) == len(cells) and rows[0]["paper_id"] == "made_up"
          and {"header", "row_label", "text", "file_sha256"} <= set(rows[0]), rows[:1])
    out2 = Path(tmp) / "out2"
    batch(ROOT / "tests/profiles/thematic_synthesis.yaml", [path], out2, log=None)
    check("without --tables no tables.csv", not (out2 / "tables.csv").exists())

    # 8. A PDF table, read from positions
    from make_pdf import make_layout_pdf  # noqa: E402
    from pdf_text import extract_sentences  # noqa: E402
    text = [("text", 72, 760, 10, "Results"),
            ("text", 72, 740, 10, "We found three studies. Table 1 lists them."),
            ("text", 72, 712, 9, "Table 1. Made-up studies"),
            ("rect", 72, 704, 300, 0), ("rect", 72, 688, 300, 0),
            ("text", 72, 692, 8, "Study"), ("text", 172, 692, 8, "Year"),
            ("text", 272, 692, 8, "I2")]
    for k, (name, year, i2) in enumerate([("Alpha", "2001", "45%"), ("Beta", "2003", "0%"),
                                          ("Gamma", "2010", "87%")]):
        y = 676 - 11 * k
        text += [("text", 72, y, 8, name), ("text", 172, y, 8, year), ("text", 272, y, 8, i2)]
    text += [("rect", 72, 648, 300, 0),
             ("text", 72, 620, 10, "The studies were small and the results were mixed overall."),
             ("text", 72, 606, 10, "We report each of them in turn in the sections below here.")]
    pdf = Path(tmp) / "made_up.pdf"
    make_layout_pdf(pdf, [text])
    tables = []
    extract_sentences(pdf, tables=tables)
    check("PDF: the table is found", len(tables) == 1 and tables[0]["page"] == 1, tables)
    cells = tables[0]["cells"] if tables else []
    g = grid(cells)
    check("PDF: rows, columns, heading and row label",
          g.get((4, 3), {}).get("text") == "87%" and g[(4, 3)]["header"] == "I2"
          and g[(4, 3)]["row_label"] == "Gamma",
          [(c["row"], c["col"], c["text"], c["header"]) for c in cells])
    texts = [s["sentence"] for s in extract_sentences(pdf, table_text="cells")]
    check("PDF table_text cells: the grid's cells instead of the lines",
          "Gamma | I2: 87%" in texts and "Beta | Year: 2003" in texts
          and "Study | Year | I2" in texts and "Alpha 2001 45%" not in texts, texts)

# 9. Cells as the unit of matching (profile key table_text: cells)
from table_grid import cell_units, label_cells  # noqa: E402
from run import resolve_profile, run  # noqa: E402
from matcher import load_profile  # noqa: E402


def cell(row, col, text, role="body", row_span=1, col_span=1):
    return dict(row=row, col=col, row_span=row_span, col_span=col_span, role=role, text=text)


units = cell_units(label_cells([
    cell(1, 1, "Outcome", "header"), cell(1, 2, "N:", "header"), cell(1, 3, "I2", "header"),
    cell(2, 1, "Primary outcomes", col_span=3),
    cell(3, 1, "Pain", row_span=2), cell(3, 2, "120"), cell(3, 3, "30%"),
    cell(4, 2, "80"), cell(4, 3, ""),
    cell(5, 1, "I2, heterogeneity.", "note", col_span=3)]))
check("cell units: header row, group row, label | heading: cell, note",
      [u["text"] for u in units] == ["Outcome | N: | I2", "Primary outcomes", "Pain | N: 120",
                                     "Pain | I2: 30%", "Pain | N: 80", "I2, heterogeneity."],
      [u["text"] for u in units])
check("cell units keep row, column and role",
      (units[3]["row"], units[3]["col"], units[3]["role"]) == (3, 3, "body")
      and units[0]["role"] == "header" and units[-1]["role"] == "note", units)

with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "made_up.xml"
    path.write_text(XML, encoding="utf-8")
    texts = [s["sentence"] for s in extract_sentences_xml(path, table_text="cells")]
    check("XML table_text cells: one sentence per cell instead of per row",
          "Pain | Pooled estimate / I2: 25%" in texts and "Mood | Pooled estimate / OR: 0.9" in texts
          and "Pain | 1.4 | 30%" not in texts and "Pooled estimates." in texts, texts)

    profile = load_profile(ROOT / "tests/profiles/thematic_synthesis.yaml")
    tool_xml = XML.replace("<th>OR</th>", "<th>Software</th>").replace("<td>1.2</td>", "<td>NVivo</td>")
    path.write_text(tool_xml, encoding="utf-8")
    _, rows_before = run(profile, path, all_parts=True)
    profile["table_text"] = "cells"
    _, rows_cells = run(profile, path, all_parts=True)
    nvivo = [r["sentence"] for r in rows_cells if r["item"] == "NVivo"]
    check("run with table_text cells matches in the cell unit",
          nvivo == ["Pain | Pooled estimate / Software: NVivo"], nvivo)
    check("without table_text the table row is matched as before",
          [r["sentence"] for r in rows_before if r["item"] == "NVivo"] == ["NVivo | 25%"],
          [r["sentence"] for r in rows_before if r["item"] == "NVivo"])
    where = [(r["table"], r["row"], r["col"]) for r in rows_cells if r["item"] == "NVivo"]
    check("hits name the table, row and column of a cell", where == [("Table 1", 4, 2)], where)
    where = [(r["table"], r["row"], r["col"]) for r in rows_before if r["item"] == "NVivo"]
    check("hits from table rows name the table and the row", where == [("Table 1", 4, "")], where)
    path.write_text(tool_xml.replace("</body>", "<p>We used Excel to chart the data.</p></body>"),
                    encoding="utf-8")
    _, rows_text = run(profile, path, all_parts=True)
    where = [(r["table"], r["row"], r["col"]) for r in rows_text if r["sentence"].startswith("We used")]
    check("hits outside tables leave table, row and column empty",
          where and all(w == ("", "", "") for w in where), where)

    bad = Path(tmp) / "bad.yaml"
    bad.write_text((ROOT / "tests/profiles/thematic_synthesis.yaml").read_text(encoding="utf-8")
                   + "\ntable_text: words\n", encoding="utf-8")
    try:
        load_profile(bad)
        refused = False
    except MethodTraceError:
        refused = True
    check("a profile with another table_text is refused", refused)

# XML tables without a label (decision by the user): "Table (no label:
# section)", numbered from the second in the paper
UNLABELLED = """<?xml version="1.0" encoding="UTF-8"?>
<article><front><article-meta><title-group><article-title>Made up</article-title></title-group></article-meta></front>
<body><sec><title>Methods</title><p>We searched two databases.</p>
<sec><title>Search strategy</title>
<table-wrap id="s1"><table><tr><td>Database</td><td>Terms</td></tr>
<tr><td>MEDLINE</td><td>qualitative AND synthesis</td></tr></table></table-wrap>
<table-wrap id="s2"><table><tr><td>Software</td><td>NVivo</td></tr></table></table-wrap>
</sec></sec>
<sec><title>Results</title><p>See Table 1.</p>
<table-wrap id="t1"><label>Table 1</label><table><tr><td>Study</td><td>Year</td></tr></table></table-wrap>
</sec></body></article>
"""
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "unlabelled.xml"
    path.write_text(UNLABELLED, encoding="utf-8")
    found = []
    extract_sentences_xml(path, tables=found)
    check("XML tables without a label get a name with their section, numbered from the second",
          [t["table"] for t in found] == ["Table (no label: Search strategy)",
                                          "Table (no label 2: Search strategy)", "Table 1"],
          [t["table"] for t in found])
    _, unl_rows = run(load_profile(ROOT / "tests/profiles/thematic_synthesis.yaml"), path, all_parts=True)
    where = [(r["table"], r["row"], r["section"]) for r in unl_rows if r["item"] == "NVivo"]
    check("hits name the unlabelled table; the section stays the section",
          where == [("Table (no label 2: Search strategy)", 1, "Search strategy")], where)

# Paper.row_fields: where a sentence comes from, for the hits columns
from paper import Paper  # noqa: E402

paper = Paper.from_records(
    [dict(sentence="A.", page=1, part="methods", section="M"),
     dict(sentence="B | x: 1", page=2, part="tables_figures", section="Table 1",
          table="Table 1", row=3, col=2),
     dict(sentence="C | D", page="", part="tables_figures", section="", table="", row=4, col="")],
    meta={"paper_id": "p"})
check("Paper.row_fields: page and part; table, row and column when given",
      [paper.row_fields(i) for i in range(3)] ==
      [{"page": 1, "part": "methods"},
       {"page": 2, "part": "tables_figures", "table": "Table 1", "row": 3, "col": 2},
       {"page": "", "part": "tables_figures", "row": 4}],
      [paper.row_fields(i) for i in range(3)])
check("Paper from a plain list: no page, part or cell", Paper(["A."]).row_fields(0) == {})

# 10. Tables without a caption on their page (pdf_reading captionless_tables)
from pdf_layout import read_layout  # noqa: E402
PROSE = ["The studies were small and the results were mixed across the settings.",
         "We report each of them in turn in the sections below with their context.",
         "Reviewers read every paper twice and wrote notes on each of the findings.",
         "Most of the studies took place in cities and few of them were in villages.",
         "The authors of two studies were asked for more data and both sent tables.",
         "Some findings came from one study only and are reported with this caution.",
         "Codes were grouped by meaning and the groups were named in a short phrase.",
         "Two codes were kept apart because they described quite different things.",
         "The next part gives the reference list of the studies named in this text."]


def ruled(y, rows, header=("Study", "Year", "I2")):
    """A table drawn at y (top rule), with a header rule and a bottom rule."""
    ops = [("rect", 72, y, 300, 0), ("text", 72, y - 12, 8, header[0]),
           ("text", 172, y - 12, 8, header[1]), ("text", 272, y - 12, 8, header[2]),
           ("rect", 72, y - 16, 300, 0)]
    for k, (a, b, c) in enumerate(rows):
        yy = y - 28 - 11 * k
        ops += [("text", 72, yy, 8, a), ("text", 172, yy, 8, b), ("text", 272, yy, 8, c)]
    ops.append(("rect", 72, y - 32 - 11 * len(rows), 300, 0))
    return ops


page1 = [("text", 72, 760, 10, "Results")] + [("text", 72, 740 - 14 * i, 10, t)
                                               for i, t in enumerate(PROSE[:3])]
page1 += [("text", 72, 690, 9, "Table 1. Made-up studies")] + ruled(680, [("Alpha", "2001", "45%"),
                                                                          ("Beta", "2003", "0%")])
page2 = ruled(780, [("Gamma", "2010", "87%"), ("Delta", "2012", "12%")])
page2 += [("text", 72, 700 - 14 * i, 10, t) for i, t in enumerate(PROSE[3:6])]
page3 = [("text", 72, 780 - 14 * i, 10, t) for i, t in enumerate(PROSE[6:])]
page3 += ruled(720, [("Code A", "12", "Yes"), ("Code B", "7", "No")], ("Code", "Count", "Kept"))
page3 += [("rect", 72, 600, 300, 0)] + [("text", 72, 588 - 11 * i, 8, f"{i + 1}. Doe J, Roe K. A made-up paper. J Made Up. 2011; 37: 50{i}.")
                                        for i in range(4)] + [("rect", 72, 540, 300, 0)]
with tempfile.TemporaryDirectory() as tmp:
    pdf = Path(tmp) / "captionless.pdf"
    make_layout_pdf(pdf, [page1, page2, page3])
    on = []
    rows_on = extract_sentences(pdf, tables=on, pdf_reading={"captionless_tables": True})
    texts_on = [s["sentence"] for s in rows_on]
    off = []
    rows_off = extract_sentences(pdf, tables=off, pdf_reading={"captionless_tables": False})
    texts_off = [s["sentence"] for s in rows_off]
    gamma_part = {k: [s["part"] for s in rows if "Gamma" in s["sentence"]]
                  for k, rows in (("on", rows_on), ("off", rows_off))}
    code_part = {k: [s["part"] for s in rows if "Code A" in s["sentence"]]
                 for k, rows in (("on", rows_on), ("off", rows_off))}
    labels = [(t["table"], t["page"]) for t in on]
    check("captionless: a continuation at the top of the next page is 'Table 1 (continued)'",
          ("Table 1 (continued)", 2) in labels, labels)
    check("captionless: a ruled table after text has no label", ("Table (no caption, page 3)", 3) in labels,
          labels)
    cont = next((t for t in on if t["table"] == "Table 1 (continued)"), {"cells": []})
    gamma = [c for c in cont["cells"] if c["text"] == "87%"]
    check("captionless: the continuation's cells, with the header of its own rows",
          gamma and gamma[0]["header"] == "I2" and gamma[0]["row_label"] == "Gamma", cont["cells"])
    check("captionless: a numbered reference list between rules stays text",
          any("Doe J, Roe K" in t for t in texts_on) and len(on) == 3, labels)
    check("captionless off: only the continuation of a table on the page before is read",
          [t["table"] for t in off] == ["Table 1. Made-up studies", "Table 1 (continued)"]
          and gamma_part["on"] == gamma_part["off"] == ["tables_figures"]
          and code_part["on"] == ["tables_figures"]
          and code_part["off"] and "tables_figures" not in code_part["off"],
          ([t["table"] for t in off], gamma_part, code_part))

# A tagged table (structure tree): its cells from the tags, columns from
# the x positions of its fullest rows (the header row has no corner cell),
# an empty tagged row left out; the same page untagged is read from
# positions, where two columns 2 points apart are one
def marked(m, x, y, s):
    return ("raw", f"/TD <</MCID {m}>> BDC BT /F1 8 Tf 1 0 0 1 {x} {y} Tm ({s}) Tj ET EMC")


tagged_page = [("text", 72, 760, 10, "Results"),
               ("text", 72, 740, 10, "We found three studies. Table 1 lists them."),
               ("text", 72, 712, 9, "Table 1. Made-up studies"),
               ("rect", 72, 704, 300, 0), ("rect", 72, 688, 300, 0),
               marked(0, 172, 692, "Year"), marked(1, 272, 692, "I2"),
               ("raw", "/TD <</MCID 2>> BDC EMC")]
tag_rows = [[("TH", 0), ("TH", 1)], [("TD", 2)]]
for k, (name, year, i2) in enumerate([("Alpha study", "2001", "45%"), ("Beta study", "2003", "0%"),
                                      ("Gamma study", "2010", "87%")]):
    m, y = 3 + 3 * k, 676 - 11 * k
    tagged_page += [marked(m, 72, y, name), marked(m + 1, 124, y, year), marked(m + 2, 272, y, i2)]
    tag_rows.append([("TD", m), ("TD", m + 1), ("TD", m + 2)])
tagged_page += [("rect", 72, 648, 300, 0),
                ("text", 72, 620, 10, "The studies were small and the results were mixed overall."),
                ("text", 72, 606, 10, "We report each of them in turn in the sections below here.")]
with tempfile.TemporaryDirectory() as tmp:
    read = {}
    for name, tables_tree in (("tagged", {0: [tag_rows]}), ("untagged", None)):
        pdf = Path(tmp) / f"{name}.pdf"
        make_layout_pdf(pdf, [tagged_page], tables=tables_tree)
        found = []
        extract_sentences(pdf, tables=found)
        read[name] = grid(found[0]["cells"]) if found else {}
    g = read["tagged"]
    check("tagged table: cells from the tags, header placed by position, empty row left out",
          g.get((4, 1), {}).get("text") == "Gamma study" and g.get((4, 2), {}).get("text") == "2010"
          and g[(4, 2)]["header"] == "Year" and g.get((1, 2), {}).get("text") == "Year"
          and max(r for r, _ in g) == 4, sorted((k, c["text"]) for k, c in g.items()))
    check("untagged: the same table from positions (two close columns joined)",
          read["untagged"].get((4, 1), {}).get("text") == "Gamma study 2010",
          sorted((k, c["text"]) for k, c in read["untagged"].items()))

# the same from a whole PDF: heading rows in a group (THead) with cells over two rows and two columns
_heads = [marked(0, 74, 696, "Town"), marked(1, 174, 696, "Visits in the year"), marked(2, 174, 684, "Men"), marked(3, 274, 684, "Women")]
_tree = [("THead", [[("TD", 0, {"RowSpan": 2}), ("TD", 1, {"ColSpan": 2})], [("TD", 2), ("TD", 3)]]), ("TBody", [])]
for k, name in enumerate(("Alpha", "Beta", "Gamma")):
    _heads += [marked(4 + 3 * k + n, x, 668 - 12 * k, text) for n, (x, text) in enumerate(((74, name), (174, f"1{k}"), (274, f"4{k}")))]
    _tree[1][1].append([("TD", 4 + 3 * k + n) for n in range(3)])
with tempfile.TemporaryDirectory() as tmp:
    make_layout_pdf(Path(tmp) / "t.pdf", [[*tagged_page[:2], ("text", 72, 712, 9, "Table 1. Made-up towns"), *_heads, *tagged_page[-2:]]], tables={0: [_tree]})
    _found = []
    extract_sentences(Path(tmp) / "t.pdf", tables=_found)
_got = [(c["row"], c["col"], c["row_span"], c["col_span"], c["role"], c["text"]) for t in _found for c in t["cells"]]
check("tagged table: the rows of THead are its headings, with their spans",
      _got == [(1, 1, 2, 1, "header", "Town"), (1, 2, 1, 2, "header", "Visits in the year"), (2, 2, 1, 1, "header", "Men"), (2, 3, 1, 1, "header", "Women")]
      + [(3 + k, 1 + n, 1, 1, "body", text) for k, name in enumerate(("Alpha", "Beta", "Gamma")) for n, text in enumerate((name, f"1{k}", f"4{k}"))], _got)

# ... two lines of headings, one in each column: without the group only the first would be one
_heads = [marked(3 * r + n, x, y, text) for r, (y, row) in enumerate(((696, ("Town", "Homes", "Visits")), (684, ("name", "open", "paid")), (666, ("Alpha", "12", "40")), (654, ("Beta", "13", "41"))))
          for n, (x, text) in enumerate(zip((74, 174, 274), row))]
_tree = [[("TD", 3 * r + n) for n in range(3)] for r in range(4)]
with tempfile.TemporaryDirectory() as tmp:
    make_layout_pdf(Path(tmp) / "t.pdf", [[*tagged_page[:2], ("text", 72, 712, 9, "Table 1. Made-up towns"), *_heads, *tagged_page[-2:]]], tables={0: [[("THead", _tree[:2]), ("TBody", _tree[2:])]]})
    _found = []
    extract_sentences(Path(tmp) / "t.pdf", tables=_found)
_got = [(c["row"], c["text"]) for t in _found for c in t["cells"] if c["role"] == "header"]
check("... all of them, also when each stands over one column", _got == [(1, "Town"), (1, "Homes"), (1, "Visits"), (2, "name"), (2, "open"), (2, "paid")], _got)

# Columns: lines of one wide piece (group rows) do not join two columns
rows3 = [piece("Study", 50, 700), piece("Year", 150, 700), piece("I2", 250, 700)]
y = 690
for k in range(6):
    if k in (1, 4):
        rows3.append(piece("Studies in a group of four", 50, y))
        y -= 10
    rows3 += [piece(f"S{k}", 50, y), piece("2001", 150, y), piece("45%", 250, y)]
    y -= 10
cols = {c["col"] for c in build(rows3, rules=[(696, 1.0)])}
check("columns: group rows over two columns do not join them", cols == {1, 2, 3}, cols)

# Header from bold rows when no rule ends it: two bold rows, then body
bold_pieces = [dict(piece("Outcome", 50, 700), bold=True), dict(piece("Group", 150, 700), bold=True),
               dict(piece("Mean", 150, 690), bold=True), dict(piece("SD", 250, 690), bold=True)]
for k in range(3):
    y = 680 - 10 * k
    bold_pieces += [dict(piece(f"Pain {k}", 50, y), bold=False), dict(piece("4.1", 150, y), bold=False),
                    dict(piece("1.2", 250, y), bold=False)]
cells = build(bold_pieces)
heads = sorted({c["row"] for c in cells if c["role"] == "header"})
check("bold rows at the top: the header (no rule)", heads == [1, 2], heads)
cells = build([dict(p, bold=False) for p in bold_pieces])
heads = sorted({c["row"] for c in cells if c["role"] == "header"})
check("no bold rows: a second row without values, over values, is a header row", heads == [1, 2], heads)

from table_columns import columns  # noqa: E402

# Review 18: cell order, one-row bold header, short last note line, close
# columns measured exactly, bold header in a captionless table
heading_rows = [piece("Outcome", 50, 700), piece("Value", 150, 700)]
for k in range(4):
    y = 688 - 10 * k
    heading_rows += [piece(f"Pain {k}", 50, y), piece("4.1 to 5.9 points", 150, y)]
heading_rows += [piece("Mean", 150, 652), dict(piece("(SD)", 172, 652), top=660.3)]
cells = build(heading_rows, rules=[(697, 1.0)])
order = [c["text"] for c in cells if "SD" in c["text"]]
check("cell: two pieces of one line left to right (a raised top does not come first)",
      order == ["Mean (SD)"], order)

wrapped = [dict(piece("Outcome", 50, 700), bold=True), dict(piece("Mean", 150, 700), bold=True),
           dict(piece("measure", 50, 692), bold=True), dict(piece("(SD)", 150, 692), bold=True)]
for k in range(3):  # body rows of two lines, rows set apart
    y = 670 - 24 * k
    wrapped += [dict(piece(f"Pain {k}", 50, y), bold=False), dict(piece("score", 50, y - 9), bold=False),
                dict(piece("4.1", 150, y), bold=False)]
cells = build(wrapped)
heads = [c["text"] for c in cells if c["role"] == "header"]
check("one bold header row of two lines stays the header (no rule)",
      heads == ["Outcome measure", "Mean (SD)"], [(c["row"], c["role"], c["text"]) for c in cells])

noted = [piece("Study", 50, 700), piece("Year", 150, 700), piece("I2", 250, 700)]
for k in range(3):
    y = 688 - 10 * k
    noted += [piece(f"S{k}", 50, y), piece("2001", 150, y), piece("45%", 250, y)]
noted += [piece("Abbreviations: S, study; I2, heterogeneity; SD, standard", 50, 652),
          piece("deviation.", 50, 642)]
notes = [c["text"] for c in build(noted, rules=[(697, 1.0)]) if c["role"] == "note"]
check("notes: a short last line ends the note above it", notes ==
      ["Abbreviations: S, study; I2, heterogeneity; SD, standard", "deviation."], notes)

close = []
for k in range(5):
    y = 700 - 10 * k
    close += [dict(text="12.3", left=50.6, right=66.9, bottom=y, top=y + 8),
              dict(text="45.6", left=71.3, right=87.6, bottom=y, top=y + 8)]
check("columns: a gap of 4.4 points is measured without rounding",
      len(columns(close, 8.0)) == 2, columns(close, 8.0))

with tempfile.TemporaryDirectory() as tmp:
    page_a = [("text", 72, 760, 10, "Results")] + [("text", 72, 740 - 14 * i, 10, t)
                                                    for i, t in enumerate(PROSE[:3])]
    page_b = [("rect", 72, 780, 300, 0),
              ("text", 72, 768, 8, "Code", "bold"), ("text", 172, 768, 8, "Count", "bold"),
              ("text", 272, 768, 8, "Kept", "bold"),
              ("text", 172, 758, 8, "(n)", "bold"), ("text", 272, 758, 8, "(yes/no)", "bold")]
    for k, (a, b, c) in enumerate([("Code A", "12", "Yes"), ("Code B", "7", "No"), ("Code C", "3", "No")]):
        page_b += [("text", 72, 746 - 10 * k, 8, a), ("text", 172, 746 - 10 * k, 8, b),
                   ("text", 272, 746 - 10 * k, 8, c)]
    page_b += [("rect", 72, 716, 300, 0)] + [("text", 72, 700 - 14 * i, 10, t)
                                             for i, t in enumerate(PROSE[3:6])]
    pdf = Path(tmp) / "bold_ruled.pdf"
    make_layout_pdf(pdf, [page_a, page_b])
    found = []
    extract_sentences(pdf, tables=found, pdf_reading={"captionless_tables": True})
    heads = [c["text"] for t in found for c in t["cells"] if c["role"] == "header"]
    check("captionless table: bold header rows read (the text page is passed on)",
          heads == ["Code", "Count (n)", "Kept (yes/no)"], [(c["row"], c["role"], c["text"]) for t in found for c in t["cells"]])

wild = [dict(left=0, right=5, text="a"), dict(left=1e8, right=1e8 + 5, text="b")]
check("absurd positions: one column, no huge list",
      columns(wild, 10) == [(0, 1e8 + 5)])

# A tagged table whose long cells look like running text (two full lines
# of a quote in the running text's size): the tags keep them in the table
long_page = [("text", 72, 760, 10, "Results"),
             ("text", 72, 740, 10, "We found two studies. Table 2 lists what they said."),
             ("text", 72, 712, 9, "Table 2. Made-up quotes"),
             ("rect", 72, 704, 400, 0),
             marked(0, 72, 692, "Study"), marked(1, 172, 692, "Quote"), ("rect", 72, 686, 400, 0)]
long_rows = [[("TH", 0), ("TH", 1)]]
quotes = [("Alpha", ["Coping was shaped by the family and by friends in all of the",
                     "homes that we visited during the whole of the long study."]),
          ("Beta", ["Access to care was hard for most of the people who took part",
                    "and many of them said that the clinic was too far from home."])]
y, m = 674, 2
for name, (first, second) in quotes:
    long_page += [marked(m, 72, y, name),
                  ("raw", f"/TD <</MCID {m + 1}>> BDC BT /F1 10 Tf 1 0 0 1 172 {y} Tm ({first}) Tj ET EMC"),
                  ("raw", f"/TD <</MCID {m + 2}>> BDC BT /F1 10 Tf 1 0 0 1 172 {y - 13} Tm ({second}) Tj ET EMC")]
    long_rows += [[("TD", m), ("TD", m + 1)], [("TD", m + 2)]]
    m, y = m + 3, y - 30
long_page += [("rect", 72, y + 10, 400, 0),
              ("text", 72, y - 16, 10, "The studies were small and the results were mixed overall."),
              ("text", 72, y - 30, 10, "We report each of them in turn in the sections below here.")]
with tempfile.TemporaryDirectory() as tmp:
    pdf = Path(tmp) / "long_cells.pdf"
    make_layout_pdf(pdf, [long_page], tables={0: [long_rows]})
    rows = extract_sentences(pdf)
    body = [r["sentence"] for r in rows if r["part"] != "tables_figures"]
    check("tagged table: long cells that look like running text stay in the table",
          not any("homes that we visited" in s or "clinic was too far" in s for s in body), body)

# December 2026: a caption's lines whose boxes overlap a little (tall
# letters) are one caption; a line with gaps as wide as a table's (the
# first header row, in the caption's size) is not part of it
from pdf_captions import caption_end  # noqa: E402
from pdf_lines import Line  # noqa: E402


def text_line(text, left, top, size, gaps=()):
    """A Line of text at left, its box from top - size to top; a word
    index in gaps is moved right by 4 sizes."""
    chars, x = [], left
    for w, word in enumerate(text.split(" ")):
        if w:
            x += size * (4.0 if w in gaps else 0.3)
            chars.append((" ", x - size * 0.3, top - size, x, top, len(chars)))
        for ch in word:
            chars.append((ch, x, top - size, x + size * 0.5, top, len(chars)))
            x += size * 0.5
    return Line(chars)


cap = [text_line("Table 3 Scores of the included studies by", 50, 700, 8.0),
       text_line("country and year of publication.", 50, 693.5, 8.0),     # overlaps 1.5
       text_line("Study Year Score", 50, 684, 8.0, gaps=(1, 2)),
       text_line("Smith 2020 4", 50, 674, 8.0, gaps=(1, 2))]
check("caption: overlapping lines are one caption; a header row with table gaps ends it",
      caption_end(cap, 0, 10.0) == 2, caption_end(cap, 0, 10.0))

# December 2026: only a rule under the table crosses all of it (the
# header's rule is short): the table is not all header
pieces = [piece("Variable", 50, 700), piece("Control", 150, 700), piece("Care", 250, 700)]
for k in range(6):
    pieces += [piece(f"Item{k}", 50, 684 - 14 * k), piece(f"{k}.1", 150, 684 - 14 * k),
               piece(f"{k}.2", 250, 684 - 14 * k)]
cells = build(pieces, rules=[(696, 0.5), (606, 1.0)])
g = grid(cells)
check("the rule under the table does not end the header",
      g[(1, 1)]["role"] == "header" and g[(2, 1)]["role"] == "body"
      and g[(7, 3)]["text"] == "5.2" and g[(7, 3)]["header"] == "Care", cells)

# rows of values not spaced apart, under a header set wider apart; a
# group row, a label over two lines, an interval that goes on
pieces = [piece("Mean", 150, 715), piece("Range", 250, 715),
          piece("Factor", 50, 700), piece("(SD)", 150, 700), piece("(years)", 250, 700)]
y = 684
for label, x, a, b in [("Age group", 50, "", ""), ("Young", 58, "1.2", "0.4 (0.1 to"),
                       ("", 58, "", "0.9)"), ("Old adults", 58, "2.3", "0.5 (0.2 to"),
                       ("and carers", 66, "", "0.8)"), ("Site", 50, "", ""),
                       ("Town", 58, "3.1", "0.6"), ("", 58, "3.4", "0.7"),
                       ("", 58, "3.5", "0.8"), ("", 58, "3.6", "0.9"),
                       ("Country", 58, "4.1", "0.2")]:
    pieces += [piece(t, left, y) for t, left in ((label, x), (a, 150), (b, 250)) if t]
    y -= 9
cells = build(pieces, rules=[(696, 1.0)])
rows = {}
for c in cells:
    if c["role"] == "body":
        rows.setdefault(c["row"], []).append(c["text"])
check("a row per line of values, with group rows, long labels and open brackets",
      list(rows.values()) == [["Age group"], ["Young", "1.2", "0.4 (0.1 to 0.9)"],
                              ["Old adults and carers", "2.3", "0.5 (0.2 to 0.8)"], ["Site"],
                              ["Town", "3.1", "0.6"], ["3.4", "0.7"], ["3.5", "0.8"],
                              ["3.6", "0.9"], ["Country", "4.1", "0.2"]],
      rows)
# long cells of words are not cut, though a line of them has numbers
pieces = [piece("Study", 50, 700), piece("Setting", 150, 700), piece("Findings", 260, 700)]
y = 680
for line in [("Alpha", "Two towns in", "Coping was"), ("", "2019 and", "shaped by 3"),
             ("", "2020", "themes")]:
    pieces += [piece(t, x, y) for t, x in zip(line, (50, 150, 260)) if t]
    y -= 9
g = grid(build(pieces, rules=[(696, 1.0)]))
check("cells of words over several lines stay together",
      g[(2, 2)]["text"] == "Two towns in 2019 and 2020", g)

# a tall symbol from another font does not move its cell off the line
row = text_line("Aged >60 12", 50, 700, 8.0, gaps=(2,))
row.chars = [c if c[0] != ">" else (c[0], c[1], c[2] - 4, c[3], c[4] + 1, c[5]) for c in row.chars]
frags = Line(row.chars).fragments(0.6, table=True)
check("a tall symbol does not change the height of its cell",
      len(frags) == 2 and frags[0][2] == frags[1][2] and frags[0][4] == frags[1][4], frags)

# tables_vs_xml: signs are left out of the comparison, so lost ones are counted
sys.path.insert(0, str(ROOT / "evaluation"))
from tables_vs_xml import compare, signs  # noqa: E402
check("signs of a cell", signs("\u22120.5 \u00b1 0.1") == {"minus", "plus-minus"}
      and signs("2010\u20132015") == set() and signs("\u2265 3") == {"comparison"}
      and signs("(\u2212.35, .02)") == {"minus"})
check("... the minus of an exponent is none, as the other tools have it without its \"^\"",
      signs("3 \u00d7 10^-5") == signs("3 \u00d7 10-5") == set())
from tables_vs_xml import load as _load_tables  # noqa: E402
with tempfile.TemporaryDirectory() as tmp:
    (Path(tmp) / "t.csv").write_bytes(b'paper_id,table,text\r\nP,Table 1,"two\r\nlines"\r\n')
    _read = _load_tables(Path(tmp) / "t.csv")
check("a line break inside a cell is read as it is written",
      [c["text"] for c in _read[("P", "1")]] == ["two\r\nlines"], dict(_read))
_c = dict(role="body", header="", row_label="")
_tot, _ = compare({("P", "1"): [dict(_c, text="-0.51"), dict(_c, text="-0.62"), dict(_c, text="0.73")]},
                  {("P", "1"): [dict(_c, text="0.51"), dict(_c, text="\u22120.62"), dict(_c, text="0.73")]})
check("a minus lost in the PDF is counted",
      _tot["found"] == 3 and _tot["signs minus"] == 2 and _tot["lost minus"] == 1, dict(_tot))

# ... and whether the grid is right whatever is a heading, with the mark
from tables_vs_xml import same_grid  # noqa: E402


def csv_rows(rows, head=1, check=""):
    return [dict(role="header" if r <= head else "body", row=str(r), col=str(c), page="1", text=text,
                 header="", row_label="", table_check=check)
            for r, row in enumerate(rows, 1) for c, text in enumerate(row, 1)]


_rows = [["Ward", "Women", "Men"], ["North", "11", "12"], ["South", "13", "14"]]
check("same_grid: a header row tagged as body does not count, a joined column does",
      [same_grid(csv_rows(_rows, head=0), csv_rows(_rows)),
       same_grid(csv_rows(_rows), csv_rows([[a, f"{b} {c}"] for a, b, c in _rows]))] == [1.0, 2 / 12],
      [same_grid(csv_rows(_rows, head=0), csv_rows(_rows)),
       same_grid(csv_rows(_rows), csv_rows([[a, f"{b} {c}"] for a, b, c in _rows]))])
_more = [["Ward", "Women", "Men"], ["East", "21", "22"], ["West", "23", "24"]]
_got = same_grid(csv_rows(_rows) + csv_rows(_more), csv_rows(_rows) + csv_rows(_more))
check("... a table that goes on beside itself, its rows counted from 1 again", _got == 1.0, _got)
_got = same_grid(csv_rows(_rows + _more[1:]), csv_rows(_rows) + csv_rows(_more[1:], head=0))
check("... of its 22 pairs, only the three from one part to the other are lost", _got == 19 / 22, _got)
_joined = [[a, f"{b} {c}"] for a, b, c in _rows]
_tot, _ = compare({("P", str(n)): csv_rows(_rows) for n in range(4)},
                  {("P", "0"): csv_rows(_rows), ("P", "1"): csv_rows(_rows, check="no grid"),
                   ("P", "2"): csv_rows(_joined), ("P", "3"): csv_rows(_joined, check="no grid")})
check("tables by their grid: how many of the right and the wrong ones are marked",
      [_tot[k] for k in ("right tables", "right marked", "wrong tables", "wrong marked", "between tables")]
      == [2, 1, 2, 1, 0], dict(_tot))

# a tagged cell that says it spans endless columns (it filled the memory)
class EndlessSpan:
    def __getattr__(self, name):
        return lambda *args: 1

    def FPDF_StructElement_Attr_GetNumberValue(self, value, out):
        out._obj.value = EndlessSpan.given
        return 1


import pypdfium2  # noqa: E402
import pypdfium2.raw  # noqa: E402
from pdf_tags import _span_attr  # noqa: E402
real_raw = sys.modules["pypdfium2.raw"]
spans = []
try:
    sys.modules["pypdfium2.raw"] = pypdfium2.raw = EndlessSpan()
    for EndlessSpan.given in (float("inf"), 1e9, float("nan"), -3, 2):
        spans.append(_span_attr(None, "ColSpan"))
finally:
    sys.modules["pypdfium2.raw"] = pypdfium2.raw = real_raw
check("tagged table: spans are at most 1000", spans == [1000, 1000, 1, 1, 2], spans)

# whole numbers alone on their lines inside the page are cells, not page
# numbers; the number at the foot of the page is one
_rows = [("text", 72, 780, 10, "Results"),
         ("text", 72, 764, 10, "We found three studies of care homes in this small made-up area."),
         ("text", 72, 730, 9, "Table 1. Homes and visits"), ("rect", 72, 722, 300, 0)]
for _x, _column in ((72, ("Home", "North", "South", "East")), (200, ("Beds", "12", "25", "18")),
                    (320, ("Visits", "30", "41", "7"))):     # stored column by column
    _rows += [("text", _x, 708 - 16 * _k, 9, _t) for _k, _t in enumerate(_column)]
_rows += [("rect", 72, 652, 300, 0),
          ("text", 72, 620, 10, "The homes were small and the visits to them were short overall."),
          ("text", 72, 606, 10, "We report on each of them in turn in the sections below here."),
          ("text", 72, 592, 10, "The staff of the homes were kind and answered all questions."),
          ("text", 300, 40, 9, "17")]
with tempfile.TemporaryDirectory() as tmp:
    pdf = Path(tmp) / "numbers.pdf"
    make_layout_pdf(pdf, [_rows])
    _tables = []
    _sents = extract_sentences(pdf, _tables)
_cells = {c["text"]: (c["header"], c["row_label"]) for t in _tables for c in t["cells"]}
check("whole numbers alone on a line are cells of the table",
      _cells.get("12") == ("Beds", "North") and _cells.get("7") == ("Visits", "East"), _cells)
check("the page number is no cell and no text", "17" not in _cells
      and not any("17" in r["sentence"] for r in _sents), [r["sentence"] for r in _sents])


# headers, rows and groups from coloured bands and rules
BLUE, PALE = (170, 220, 250), (230, 240, 250)


def shape(cells):
    """{(row, column): text}, of the body or all rows."""
    return {(c["row"], c["col"]): c["text"] for c in cells}


def heads(cells):
    return sorted((c["row"], c["col"], c["col_span"], c["text"]) for c in cells if c["role"] == "header")


_rows = [piece("Town", 50, 700), piece("Homes", 150, 700), piece("Visits", 250, 700),
         piece("(name)", 50, 690), piece("(n)", 150, 690), piece("(n)", 250, 690)]
for _k, _name in enumerate(("Alpha", "Beta", "Gamma", "Delta", "Eta")):
    _rows += [piece(_name, 50, 670 - 12 * _k), piece(str(12 + _k), 150, 670 - 12 * _k),
              piece(str(40 + _k), 250, 670 - 12 * _k)]
_cells = build(_rows, fills=[(45, 686, 280, 712, BLUE)])
check("a header on a coloured band ends where the colour ends",
      heads(_cells) == [(1, 1, 1, "Town (name)"), (1, 2, 1, "Homes (n)"), (1, 3, 1, "Visits (n)")], heads(_cells))
_cells = build(_rows, fills=[(45, 610, 280, 712, BLUE)])
check("a colour behind the whole table tells nothing", heads(_cells) == heads(build(_rows)), heads(_cells))

# ... drawn in a PDF; a white band and a black one are none
def headings_on(*band):
    """The headings of a table whose first two lines stand on this band."""
    ops = [("text", 72, 712, 9, "Table 1. Made-up towns"), *band]
    for y, row in [(696, ("Town", "Homes", "Visits")), (686, ("(name)", "(n)", "(n)"))] + [
            (670 - 12 * k, (name, str(12 + k), str(40 + k))) for k, name in enumerate(("Alpha", "Beta", "Gamma", "Delta", "Eta"))]:
        ops += [("text", x, y, 8, text) for x, text in zip((74, 174, 274), row)]
    with tempfile.TemporaryDirectory() as tmp:
        make_layout_pdf(Path(tmp) / "t.pdf", [[*tagged_page[:2], *ops, ("text", 72, 560, 10, "The towns were small, and the homes in them were old.")]])
        found = []
        extract_sentences(Path(tmp) / "t.pdf", tables=found)
    return [c["text"] for t in found for c in t["cells"] if c["role"] == "header"]


_got = [headings_on(*band) for band in ([("fill", 70, 683, 260, 22, (0.7, 0.8, 0.95))], [("fill", 70, 683, 260, 22, (1, 1, 1))],
                                        [("fill", 70, 683, 260, 22, (0, 0, 0))], [])]
check("... also from the page: the headings on a coloured band", _got == [["Town (name)", "Homes (n)", "Visits (n)"]] + [["Town", "Homes", "Visits"]] * 3, _got)

# the last line on the band, under a rule, is a group of rows
_rows = [piece("Town", 50, 700), piece("Homes", 150, 700), piece("Visits", 250, 700), piece("In the north", 50, 686)]
for _k, _name in enumerate(("Alpha", "Beta", "Gamma", "Delta")):
    _rows += [piece(_name, 50, 670 - 12 * _k), piece(str(12 + _k), 150, 670 - 12 * _k),
              piece(str(40 + _k), 250, 670 - 12 * _k)]
_cells = build(_rows, rules=[(697, 1.0)], fills=[(45, 682, 280, 712, BLUE)])
check("a group row on the band of the header is no heading",
      {c["text"] for c in _cells if c["role"] == "header"} == {"Town", "Homes", "Visits"}, heads(_cells))

# headings that repeat: the heading above stands over one repeat
_rows = [piece("Town", 50, 700), piece("Men", 150, 712), piece("Women", 250, 712)]
for _x, _t in ((150, "n"), (200, "%"), (250, "n"), (300, "%")):
    _rows.append(piece(_t, _x, 700))
for _k, _name in enumerate(("Alpha", "Beta", "Gamma")):
    _rows += [piece(_name, 50, 684 - 12 * _k)] + [piece(str(10 * _k + _n + 11), _x, 684 - 12 * _k)
                                                  for _n, _x in enumerate((150, 200, 250, 300))]
_cells = build(_rows, rules=[(696, 1.0)])
_g = grid(_cells)
check("n and % repeat under Men and Women: each heading is over two columns",
      _g[(1, 2)]["col_span"] == 2 and _g[(1, 4)]["col_span"] == 2, heads(_cells))
check("... and heads the cells of both", ["Women" in _g[(3, k)]["header"] for k in (2, 3, 4, 5)]
      == [False, False, True, True], [_g[(3, k)]["header"] for k in (2, 3, 4, 5)])
_other = [p for p in _rows if not (p["text"] == "%" and p["left"] == 300)]
check("other headings under them: nothing repeats, nothing is widened",
      grid(build(_other, rules=[(696, 1.0)]))[(1, 2)]["col_span"] == 1)
_other = [dict(p, text="mean") if p["text"] == "%" and p["left"] == 300 else p for p in _rows]
_g = grid(build(_other, rules=[(696, 1.0)]))
check("... unless the headings share out columns that all have a name (shared_spans)",
      (_g[(1, 2)]["col_span"], _g[(1, 4)]["col_span"]) == (2, 2), _g)

# a rule for each row: the lines between two rules are one row
_rows = [piece("Study", 50, 700), piece("Findings", 150, 700)]
_rules, _y = [(696, 1.0)], 684
for _k in range(5):
    _rows += [piece(f"Home {_k}", 50, _y), piece("the staff were", 150, _y), piece("kind", 150, _y - 10),
              piece("(2001)", 50, _y - 10)]
    _rules.append((_y - 14, 1.0))
    _y -= 28
_cells = build(_rows, rules=_rules)
check("a rule under each row: its lines are one row",
      shape(_cells).get((2, 1)) == "Home 0 (2001)" and shape(_cells).get((6, 2)) == "the staff were kind", shape(_cells))
_bands = [(45, 670 - 56 * _k, 300, 698 - 56 * _k, PALE) for _k in range(3)]
_cells = build(_rows, rules=[(696, 1.0)], fills=_bands)
check("... and so are the lines on one stripe", shape(_cells).get((3, 1)) == "Home 1 (2001)", shape(_cells))

# a rule that leaves out the first column lies inside a group of rows
_rows = [piece("Item", 50, 700), piece("Group", 150, 700), piece("Visits", 250, 700), piece("Days", 330, 700)]
_rules, _y = [(712, 1.0, 45, 360), (696, 1.0, 45, 360)], 684
for _name, _pair in (("Sex", ("Women", "Men")), ("Age", ("Young", "Old")), ("Home", ("Large", "Small"))):
    _rows += [piece(_name, 50, _y - 8)]
    for _k, _t in enumerate(_pair):
        _rows += [piece(_t, 150, _y - 16 * _k), piece(str(20 + _k), 250, _y - 16 * _k),
                  piece(str(60 + _k), 330, _y - 16 * _k)]
    _rules += [(_y - 5, 0.6, 145, 360), (_y - 20, 1.0, 45, 360)]
    _y -= 32
_cells = build(_rows, rules=_rules)
_g = grid(_cells)
check("a label halfway between its rows is one cell over them",
      _g[(2, 1)]["text"] == "Sex" and _g[(2, 1)]["row_span"] == 2
      and [_g[(r, 3)]["row_label"].split()[0] for r in (2, 3, 4)] == ["Sex", "Sex", "Age"], shape(_cells))
# ... also when the table has one column of values only
_rows = [p for p in _rows if p["left"] != 330]
_cells = build(_rows, rules=_rules)
_g = grid(_cells)
check("a label halfway between its rows, one column of values",
      _g[(2, 1)]["text"] == "Sex" and _g[(2, 1)]["row_span"] == 2
      and [_g[(r, 2)]["text"] for r in range(2, 8)] == ["Women", "Men", "Young", "Old", "Large", "Small"]
      and [_g[(r, 3)]["text"] for r in range(2, 8)] == ["20", "21"] * 3, shape(_cells))

# headings of a tagged table
from table_grid import tagged_header  # noqa: E402


def cell(row, col, text, role="body", span=1):
    return dict(row=row, col=col, col_span=span, row_span=1, role=role, text=text)


_t = [cell(1, 1, "Town", "header"), cell(1, 2, "Men", "header", 2), cell(1, 3, "Women", "header", 2),
      cell(2, 2, "n"), cell(2, 3, "%"), cell(2, 4, "n"), cell(2, 5, "%"),
      cell(3, 1, "Alpha"), cell(3, 2, "1"), cell(3, 3, "2"), cell(3, 4, "3"), cell(3, 5, "4")]
_g = grid(tagged_header(_t))
check("tagged table: headings over each other are set side by side", (1, 4) in _g and _g[(1, 4)]["text"] == "Women", _g)
check("... and the row under a heading over several columns is a header too",
      _g[(2, 4)]["role"] == "header" and "Women" in _g[(3, 5)]["header"] and "%" in _g[(3, 5)]["header"], _g[(3, 5)])

# the header found is one cell alone, and the row under it names the columns
def heads(rows, spans=None, head=1):
    """The texts of the header rows after tagged_header: rows of texts
    (None: no cell); spans: {(row, col): col_span}."""
    cells = [cell(r, c, text, "header" if r <= head else "body", (spans or {}).get((r, c), 1))
             for r, row in enumerate(rows, 1) for c, text in enumerate(row, 1) if text is not None]
    out = tagged_header(cells)
    return sorted({c["row"] for c in out if c["role"] == "header"}), {c["text"]: c["header"] for c in out}


NAMES = ["Town", "No. of wards", "Mean", "Median"]
VALUES = [["Alpha", "12", "3.5", "3"], ["Beta", "14", "4.5", "4"]]
got = heads([[None, None, "Visits", None], NAMES] + VALUES)
check("one heading alone: the row that names the columns is a header row",
      got[0] == [1, 2] and got[1]["12"] == "No. of wards" and got[1]["3.5"] == "Visits / Mean", got)
check("... also under a heading over all columns, and one row further down",
      [heads([["Visits in the wards", None, None, None], NAMES] + VALUES, {(1, 1): 4})[0],
       heads([[None, None, "Visits", None], [None, None, "a week", None], NAMES] + VALUES)[0]] == [[1, 2], [1, 2, 3]])
WORDS = [["Alpha", "open", "large", "old"], ["Beta", "shut", "small", "new"]]
check("... not a row of values, a group row, a row of answers, or names over words",
      [heads([[None, None, "Visits", None]] + rows)[0]
       for rows in (VALUES, [["Towns by the sea", None, None, None]] + VALUES,
                    [["Is it open?", "Yes", "No", "Yes"]] + VALUES, [NAMES] + WORDS)] == [[1]] * 4)
check("... and not when two headings were found",
      heads([[None, "Wards", "Visits", None], NAMES] + VALUES)[0] == [1])
check("... a table of which one row alone is left, no header: nothing is a heading", heads([["Alpha", "Beta", "Gamma"]], head=0)[0] == [])
_top = [piece("Visits", 250, 716)] + [piece(t, x, 700) for t, x in zip(NAMES, (50, 150, 250, 350))]
for k in range(6):
    _top += [piece(t, x, 684 - 14 * k) for t, x in zip((f"Alpha {k}", "12", "3.5", "3"), (50, 150, 250, 350))]
got = build(_top, rules=[(712, 1.0)])
check("... in a table read from positions too",
      [[c["text"] for c in got if c["role"] == "header" and c["row"] == r] for r in (1, 2)] == [["Visits"], NAMES],
      [(c["row"], c["role"], c["text"]) for c in got][:9])

# a sideways table whose caption is the last line of the file
from pdf_lines import Line, upright  # noqa: E402
from pdf_tables import CONTINUES, sideways_block  # noqa: E402


def turned(text, x, y):
    """A line that runs up the page: x across the page, y its start."""
    ln = Line([(c, x, y + 4 * k, x + 8, y + 4 * k + 4, -1) for k, c in enumerate(text)])
    ln.angle = 270
    return ln


_lines = [turned("Town Homes", 80, 60), turned("Alpha 12", 92, 60), turned("Beta 14", 104, 60),
          turned("Table 2. Continued", 60, 60)]
_up = [upright(ln) for ln in _lines]
check("a sideways table is found by its place under the caption",
      sideways_block(_lines, _up, 3, {3}, lambda t: False) == [0, 1, 2],
      sideways_block(_lines, _up, 3, {3}, lambda t: False))

check("words that a table goes on are no cell", [bool(CONTINUES.fullmatch(t)) for t in (
    "(Continued)", "(Continues)", "(Continued to the next page)", "Continued care of the old at home")]
    == [True, True, True, False])

# December 2026: labels and headings against the XML of the same papers

# A few long labels reach the first column of values: the column is cut
# where the other lines have their gap
def scores(second="1%d"):
    out = [piece("Setting", 50, 700), piece("Papers", 150, 700), piece("Median", 250, 700)]
    for n, name in enumerate(["Acute care", "Home care", "Day care", "Ward care", "Respite care"]):
        out += [piece(name, 50, 688 - 10 * n), piece(second % n, 150, 688 - 10 * n),
                piece(f"7.{n}", 250, 688 - 10 * n)]
    for n, name in enumerate(["Care for people with long illness", "Care for people after an operation"]):
        out += [piece(name, 50, 638 - 10 * n), piece(f"8.{n}", 250, 638 - 10 * n)]
    return out


g = grid(build(scores(), rules=[(696, 1.0)]))
check("a value beside its label is a cell of its own",
      (g[(2, 1)]["text"], g[(2, 2)]["text"], g[(2, 3)]["row_label"]) == ("Acute care", "10", "Acute care"), g)
g = grid(build(scores("(1%d)"), rules=[(696, 1.0)]))
check("... but not the bracket of a value", g[(2, 1)]["text"] == "Acute care (10)", g[(2, 1)])


def labels(*lines, step=10):
    """Row labels of a table of single lines: (label, whether it has
    values, points further in, points nearer to the line above)."""
    out, y = [piece("Item", 50, 700), piece("Yes", 200, 700), piece("All", 260, 700)], 700 - step
    for text, values, *more in lines:
        x, near = (more + [0, 0])[:2]
        y += near
        out.append(piece(text, 50 + x, y))
        if values:
            out += [piece("12", 200, y), piece("34", 260, y)]
        y -= step
    return [c["text"] for c in build(out, rules=[(697, 1.0)]) if c["role"] == "body" and c["col"] == 1]


check("a label that ends in 'of' goes on in the next line",
      labels(("Age", 1), ("Number of", 1), ("Falls", 0), ("Sex", 1)) == ["Age", "Number of Falls", "Sex"])
check("... also when the values stand in its last line",
      labels(("Age", 1), ("Number of", 0), ("Falls", 1), ("Sex", 1)) == ["Age", "Number of Falls", "Sex"])
check("a line in small letters goes on the label above",
      labels(("Age", 1), ("Fear at the first", 1), ("visit", 0), ("Sex", 1))
      == ["Age", "Fear at the first visit", "Sex"])
check("an open bracket goes on",
      labels(("Age", 1), ("Score (Example", 1), ("Scale)", 0), ("Sex", 1)) == ["Age", "Score (Example Scale)", "Sex"])
check("a group row is no part of a label: capital letter, 'n (%)', footnote letter",
      [labels(("Age", 1), ("Ward", 0), ("Day", 1), ("Night", 1)),
       labels(("Age", 1), ("Women", 0), ("n (%)", 1), ("Night", 1), ("Day", 1), ("Ward", 1), ("Home", 1)),
       labels(("Age (SD) a", 1), ("Ward", 0), ("Day", 1), ("Night", 1))]
      == [["Age", "Ward", "Day", "Night"], ["Age", "Women", "n (%)", "Night", "Day", "Ward", "Home"],
          ["Age (SD) a", "Ward", "Day", "Night"]])
check("a footnote is no part of the last label",
      labels(("Age", 1), ("Ward", 1), ("Night", 1), ("a Studies of", 0)) == ["Age", "Ward", "Night", "a Studies of"])
check("two rows with values are two rows",
      labels(("Age", 1), ("Number of", 1), ("Falls", 1), ("Sex", 1)) == ["Age", "Number of", "Falls", "Sex"])
check("a line far below is no part of the label",
      labels(("Age", 1), ("Number of", 1), ("Falls", 0), ("Sex", 1), step=24) == ["Age", "Number of", "Falls", "Sex"])
check("nor in a table whose labels begin with small letters",
      labels(("age", 1), ("ward", 0), ("day", 1), ("night", 1)) == ["age", "ward", "day", "night"])
SCHOOL = [("Age", 1), ("Home", 1), ("Ward", 1), ("Work", 1), ("Highest School", 1)]
check("an indented line nearer than the rows goes on",
      labels(*SCHOOL, ("Degree", 0, 6, 1), ("Sex", 1)) == ["Age", "Home", "Ward", "Work", "Highest School Degree", "Sex"])
check("... not when it is as far as the rows, or the rows under it are indented too",
      [labels(*SCHOOL, ("Degree", 0, 6, 0), ("Sex", 1))[-2:],
       labels(*SCHOOL, ("Degree", 0, 6, 1), ("Basic", 1, 6))[-2:]] == [["Degree", "Sex"], ["Degree", "Basic"]])


def headed(*top, rules=(), rows=4, bold=()):
    """(header rows, {column: heading}, notes) of a table with the lines
    of pieces top over rows of values."""
    out, y = [], 700
    for n, line in enumerate(top):
        out += [dict(piece(text, x, y), bold=n in bold) for text, x in line]
        y -= 12
    for n in range(rows):
        out += [dict(piece(text, x, y), bold=False) for text, x in
                ((f"Pain {n}", 50), ("4.1", 150), ("12", 210), ("5.3", 270), ("14", 330))]
        y -= 12
    cells = build(out, rules=rules)
    return (max([c["row"] for c in cells if c["role"] == "header"], default=0),
            {c["col"]: c["header"] for c in cells if c["role"] == "body"},
            [c["text"] for c in cells if c["role"] == "note"])


NAMES = [("Item", 50), ("Mean", 150), ("n", 210), ("Mean", 270), ("n", 330)]
got = headed([("Women", 150), ("Men", 270)], NAMES, rules=[(697, 1.0), (685, 1.0)])
check("a row without values over values is a header row, also under a rule",
      got[0] == 2 and got[1][2] == "Women / Mean" and got[1][5] == "Men / n", got)
got = headed(NAMES[1:], [("Ward A", 50), ("1 (ref)", 150), ("none", 210), ("1 (ref)", 270), ("none", 330)],
             rules=[(697, 1.0)])
check("a first row of data is not", got[0] == 1 and got[1][2] == "Mean", got)
got = headed([("Item", 50), ("Mean", 150), ("SD", 210), ("Range", 270), ("Sum", 330)],
             [("Ward A", 50), ("low", 150), ("low", 210), ("high", 270), ("high", 330)], rules=[(697, 1.0)])
check("nor a row of words under a header that names every column", got[0] == 1, got)
got = headed([("Women", 150), ("Men", 270)], [(text, x) for text, x in NAMES if x > 50],
             [("(kg)", 150), ("(all)", 210), ("(cm)", 270), ("(all)", 330)], rules=[(697, 1.0), (685, 1.0), (673, 1.0)])
check("... also with two such rows", got[0] == 3 and got[1][2] == "Women / Mean / (kg)", got)
both = [piece(text, x, 700) for text, x in (("Women", 150), ("Men", 210))]
for n, line in enumerate([("", "Mean", "SD"), ("Pain", "4.1", "1.2"), ("Sleep", "5.3", "1.4"),
                          ("", "Number", "Share"), ("Falls", "12", "30"), ("Wounds", "14", "35")]):
    both += [piece(text, x, 688 - 12 * n) for text, x in zip(line, (50, 150, 210)) if text]
g = grid(build(both, rules=[(697, 1.0)]))
check("nor one of two rows of other words over a group of rows each",
      [g[(r, 2)]["header"] for r in (3, 6)] == ["Women", "Women"] and g[(5, 2)]["text"] == "Number", g)
got = headed([("of the pain scores in the wards of the study by sex", 50)], NAMES, rules=[(697, 1.0), (685, 1.0)])
check("the last line of the caption is a note, not a heading",
      got[0] == 1 and got[1][2] == "Mean" and got[2] == ["of the pain scores in the wards of the study by sex"], got)
got = headed([("of the pain scores in the wards of the study by sex", 50)], [("in both of the years", 50)], NAMES,
             rules=[(685, 1.0), (673, 1.0)])
check("... with a short last line over the rule",
      got[0] == 1 and got[1][1] == "Item" and " ".join(got[2]).endswith("sex in both of the years"), got)
got = headed([("Table 2.", 50), ("Scores of the pain in the wards of the study", 100)], NAMES,
             rules=[(697, 1.0), (685, 1.0)])
check("... and with the number of the table before it", got[0] == 1 and got[1][2] == "Mean" and got[2], got)
got = headed([("What the readers of the papers were asked to do", 50)], [("i.", 50), ("Find the unit", 150)],
             [("ii.", 50), ("Name the unit", 150)], rules=[(697, 1.0)])
check("... but not a heading over the points of a list",
      got[0] == 1 and got[1][1] == "What the readers of the papers were asked to do", got)
got = headed([("What the readers of the papers were asked to do", 50)], [("15", 50), ("Find the unit", 150)],
             [("16", 50), ("Name the unit", 150)], rules=[(697, 1.0)])
check("... nor over numbered rows",
      got[0] == 1 and got[1][1] == "What the readers of the papers were asked to do", got)
got = headed([("(continued)", 50)], NAMES, rules=[(697, 1.0), (685, 1.0)])
check("... and so is (continued)", got[0] == 1 and got[2] == ["(continued)"], got)
got = headed(NAMES, [("Ward A", 50), ("4.0", 150), ("11", 210), ("5.0", 270), ("13", 330)],
             rules=[(685, 1.0)], bold=(0,))
check("a rule under the first row of data: the bold line is the header", got[0] == 1 and got[1][2] == "Mean", got)
got = headed([("Incidence", 235)], [("Item", 50), ("All", 330)], [("Women", 150), ("Men", 210), ("Both", 270)],
             rules=[(696, 0.6, 145, 300), (673, 1.0, 50, 345)])
check("a heading stands over the columns of its rule, with other headings between",
      [got[1][c] for c in (2, 3, 4, 5)] == ["Incidence / Women", "Incidence / Men", "Incidence / Both", "All"], got)

# December 2026: the rule between a caption and the column headings,
# which are in the caption's size
from pdf_captions import caption_to_rule  # noqa: E402
from pdf_tables import split_notes  # noqa: E402


def cap_end(texts, rule, end, step=10, xs={}, gaps={}, wide=(50, 300)):
    """Where the caption of the lines texts ends (step points apart, a rule
    under line rule, end lines by the text alone)."""
    lines = [text_line(text, xs.get(k, 50), 700 - step * k, 8.0, gaps=gaps.get(k, ()))
             for k, text in enumerate(texts)]
    rules = [] if rule is None else [(wide[0], 700 - step * rule - 9, wide[1])]
    return caption_to_rule(lines, 0, end, rules)


PLAIN = ["Table 1 Patients of the three wards", "All patients", "Age 54", "Sex 12"]
check("caption: a rule ends it, the heading under the rule is the table's", cap_end(PLAIN, 0, 2) == 1)
check("... not without a rule, or with a short one",
      [cap_end(PLAIN, None, 2), cap_end(PLAIN, 0, 2, wide=(50, 90))] == [2, 2])
TITLED = ["Table 1", "Patients of the three wards", "All patients", "Age 54"]
check("... not the title under a bare label; the rule under the title does", [
    cap_end(TITLED, 0, 2), cap_end(TITLED, 1, 3)] == [2, 2])
check("... not the rest of a sentence, when the line before is full",     # it ends at 180
      [cap_end(["Table 1 Patients of the three wards", first, "Age 54"], 0, 2, wide=(50, right))
       for first, right in (("and their nurses", 190), ("Nurses", 190), ("n (%)", 300))] == [2, 1, 1])
LONG = ["Table 1 Patients of the three wards", "of the hospital", "and of the clinic", "All patients", "Age 54"]
check("caption: it goes on down to the rule", cap_end(LONG, 2, 1) == 3)
check("... not without a rule under it, or under a rule", [cap_end(LONG, None, 1), cap_end(LONG, 0, 1)] == [1, 1])
_two = [text_line(text, 50, 700 - 10 * k, 8.0) for k, text in enumerate(LONG)]
check("... only the first rule counts",
      caption_to_rule(_two, 0, 1, [(50, 691, 300), (50, 671, 300)]) == 1)
_apart = text_line("Number", 50, 690, 8.0).chars + text_line("Share", 84, 690, 8.0).chars     # 10 points between
_two[1] = Line(_apart)
check("... not over headings with one wide space between them",
      _two[1].blocks == 1 and caption_to_rule(_two, 0, 1, [(50, 671, 300)]) == 1, _two[1].blocks)
check("... not over a line in pieces, one far below, one set aside or another caption",
      [cap_end(LONG, 2, 1, gaps={2: (1,)}), cap_end(LONG, 2, 1, step=24),
       cap_end(LONG, 2, 1, xs={1: 200}), cap_end(LONG[:1] + ["Table 2 Nurses of the wards"] + LONG[2:], 2, 1)]
      == [1, 1, 1, 1])

# The same in a PDF: upright, and on a page turned sideways
from make_pdf import make_layout_pdf  # noqa: E402
from pdf_text import extract_sentences  # noqa: E402
SHEET = [(72, 712, "Table 1. Made-up patients"), (172, 700, "All patients"), (72, 684, "Age"), (172, 684, "54"),
         (72, 673, "Sex"), (172, 673, "12"), (72, 662, "Pain"), (172, 662, "31")]
RULED = [709, 694, 658]
PROSE = [("text", 72, 760, 10, "Results")] + [("text", 72, 740 - 14 * k, 10, text) for k, text in enumerate([
    "We asked the patients of three wards how they had slept in the week before.",
    "The answers were mixed, and most of the patients had slept well in that week.",
    "We report each of the answers in turn in the sections and in the table below."])]
with tempfile.TemporaryDirectory() as tmp:
    for name, page in (
            ("upright", [("text", x, y, 8, text) for x, y, text in SHEET]
             + [("rect", 72, y, 200, 0) for y in RULED]),
            ("turned", [("raw", f"BT /F1 8 Tf 0 1 -1 0 {800 - y} {x} Tm ({text}) Tj ET") for x, y, text in SHEET]
             + [("rect", 800 - y, 72, 0, 200) for y in RULED])):
        make_layout_pdf(Path(tmp) / "made_up.pdf", [PROSE, page])
        tables = []
        extract_sentences(Path(tmp) / "made_up.pdf", tables=tables)
        got = [(c["header"], c["row_label"], c["text"]) for c in tables[0]["cells"]
               if c["role"] == "body" and c["col"] == 2] if tables else []
        check(f"PDF ({name}): a heading under the caption's rule is the table's", got == [
            ("All patients", "Age", "54"), ("All patients", "Sex", "12"), ("All patients", "Pain", "31")], got)

# The rule under the header does not close a table with a rule under its
# last line, although all lines under it look like notes
box = [text_line("Item", 50, 700, 8.0), text_line("of care", 50, 690, 8.0)] + [
    text_line(f"Care of the people in ward number {k}", 50, 675 - 10 * k, 8.0) for k in range(4)]
FRAME = [(45, 701, 320), (45, 679, 320)]
check("notes: the rule under the header is not the one that closes the table",
      [len(split_notes(box, FRAME + [(45, 635, 320)])[1]), len(split_notes(box, FRAME)[1])] == [0, 4],
      [len(split_notes(box, FRAME + [(45, 635, 320)])[1]), len(split_notes(box, FRAME)[1])])

# December 2026: columns that lines of one piece cross (a group heading,
# a heading over some columns)
from table_columns import open_columns  # noqa: E402
from table_grid import table_doubts  # noqa: E402


def body_texts(cells):
    return [[c["text"] for c in cells if c["role"] == "body" and c["row"] == r]
            for r in sorted({c["row"] for c in cells if c["role"] == "body"})]


CRITERIA = [piece("Aspect", 50, 700), piece("Rule", 100, 700)]
for k, (left, right) in enumerate([("Study", "Trials with nurses in the wards of any hospital"), ("Place", "Wards in towns"), ("Age", "Adults only")]):
    CRITERIA += [piece(left, 50, 670 - 14 * k), piece(right, 100, 670 - 14 * k)]
CRITERIA += [piece("The papers we kept", 50, 685), piece("The papers we left out", 50, 625), piece("Study", 50, 611),
             piece("Letters and notes", 100, 611)]
got = body_texts(build(CRITERIA, rules=[(697, 1.0)]))
check("columns: two group headings over the gap do not close it",
      ["Study", "Trials with nurses in the wards of any hospital"] in got and ["Study", "Letters and notes"] in got
      and ["The papers we kept"] in got, got)

NARROW = [(50.0, 200.0)]


def opened(rows, cols=NARROW):
    """The number of columns after open_columns: rows of (text, x)."""
    lines = [[piece(text, x, 700 - 12 * k) for text, x in row] for k, row in enumerate(rows)]
    return len(open_columns(cols, lines, 8.0))


ALONE = [("Of the nurses in the wards", 50)]
PAIR = [("Yes", 50), ("Wards", 120)]
check("columns: a gap with pieces on both sides in enough lines divides the column",
      [opened([PAIR] * 3 + [ALONE] * 2), opened([PAIR] * 3 + [ALONE] * 40), opened([PAIR] * 2 + [ALONE] * 2)] == [2, 1, 1],
      [opened([PAIR] * 3 + [ALONE] * 2), opened([PAIR] * 3 + [ALONE] * 40), opened([PAIR] * 2 + [ALONE] * 2)])
check("columns: one line with pieces on both sides is not enough",
      opened([PAIR, [("Yes", 50), ("Town", 300)], [("Wards", 120), ("Town", 300)]], NARROW + [(300.0, 320.0)]) == 2)
check("columns: bullets and list numbers are no column",
      [opened([[(mark, 50), ("Wards", 120)]] * 3 + [ALONE]) for mark in ("\u2022", "4.", "(ii)", "Yes", "12")]
      == [1, 1, 1, 2, 2],
      [opened([[(mark, 50), ("Wards", 120)]] * 3 + [ALONE]) for mark in ("\u2022", "4.", "(ii)", "Yes", "12")])

# three columns whose gaps long labels close, and values with a word
many = [[piece("Item", 50, 700), piece("Women", 150, 700), piece("Men", 190, 700)]]
for k in range(8):
    many.append([piece(f"Pain {k}", 50, 684 - 14 * k), piece(f"{k}.5", 150, 684 - 14 * k),
                 piece("0 (none)" if k % 2 else "3 (some)", 190, 684 - 14 * k)])
wide = [[piece("Pain in the hands, in the feet or in the back at night", 50, 684 - 14 * k)] for k in (8, 9)]
wide = [[dict(p, right=215.0) for p in line] + [piece("2.5", 220, line[0]["bottom"])] for line in wide]
got = body_texts(build([p for line in many + wide for p in line], rules=[(696, 1.0)]))
check("columns: one column can hold three, and a value can end in a word",
      got[0] == ["Pain 0", "0.5", "3 (some)"], got[:3])

# December 2026: signs that the grid of a table is wrong
def cells_of(rows, head=1, **more):
    """Cells: rows of texts (None: no cell); more: {(row, col): keys}."""
    return [dict(row=r, col=c, role="header" if r <= head else "body", text=text, **more.get(f"r{r}c{c}", {}))
            for r, row in enumerate(rows, 1) for c, text in enumerate(row, 1) if text is not None]


SOUND = [["Item", "Women", "Men"]] + [[f"Pain {k}", "4", "5"] for k in range(6)]
first = lambda cells: [r.split(" (")[0] for r in table_doubts(cells)]  # noqa: E731
check("doubts: none for a sound table", table_doubts(cells_of(SOUND)) == [], table_doubts(cells_of(SOUND)))
check("doubts: no grid", [first(x) for x in ([], cells_of(SOUND[:1]), cells_of([row[:1] for row in SOUND]),
                                             cells_of(SOUND[:2], head=2))]
      == [["no grid"]] * 4)
check("doubts: a wide space inside a body cell, not inside a heading",
      [first(cells_of(SOUND, r3c2=dict(gap=True))), first(cells_of(SOUND, r1c2=dict(gap=True))),
       first(cells_of(SOUND[:1] + SOUND[1:] * 10, r3c2=dict(gap=True)))]
      == [["wide spaces inside cells"], [], []])
ONES = [["Pain", None, None]]
check("doubts: at least three rows with one cell, half of the rows",
      [first(cells_of(SOUND[:1 + n] + ONES * m)) for n, m in ((3, 3), (4, 3), (2, 2))]
      == [["rows with one cell"], [], []],
      [first(cells_of(SOUND[:1 + n] + ONES * m)) for n, m in ((3, 3), (4, 3), (2, 2))])
check("doubts: a row label of six lines, not another cell",
      [first(cells_of(SOUND, **{at: dict(lines=n)})) for at, n in (("r3c1", 6), ("r3c1", 5), ("r3c2", 6))]
      == [["long row labels"], [], []])
check("... in one row of many it is no sign",
      first(cells_of(SOUND[:1] + SOUND[1:] * 10, r3c1=dict(lines=6))) == [])
WIDE = [["Item", "Women", "Men", "All", "Day"]] + [[f"Pain {k}", "4", "5", "9", "2"] for k in range(6)]


def bare(*named, width=5):
    """WIDE with only the headings of these columns, or none."""
    return first(cells_of([[t if c in named else None for c, t in enumerate(WIDE[0], 1)][:width]]
                          + [row[:width] for row in WIDE[1:]]))


check("doubts: more than half of the columns have no heading, in a table of four columns or more",
      [bare(3), bare(1, 3), bare(1, 3, 4), bare(3, width=4), bare(3, width=3), bare(1, 3, width=4)]
      == [["most columns without a heading"], ["most columns without a heading"], [],
          ["most columns without a heading"], [], []],
      [bare(3), bare(1, 3), bare(1, 3, 4), bare(3, width=4), bare(3, width=3), bare(1, 3, width=4)])
_over = dict(r3c1=dict(col_span=2))      # "Pain 1" over the column of its "4"
check("doubts: two texts in one place", first(cells_of(SOUND, **_over)) == ["two texts in one place"], first(cells_of(SOUND, **_over)))
check("... also under a cell over two rows", first(cells_of(SOUND, r3c2=dict(row_span=2))) == ["two texts in one place"])
check("... and in the headings", first(cells_of(SOUND, r1c2=dict(col_span=2))) == ["two texts in one place"])
check("... not in the last rows, where they are notes",
      [first(cells_of(SOUND, **{f"r{r}c1": dict(col_span=2) for r in rows})) for rows in ((7,), (6, 7), (3, 7))]
      == [[], [], ["two texts in one place"]])
_cells = cells_of(SOUND[:3] + [["Pain", None, "5"]] + SOUND[4:], r4c1=dict(col_span=2))
check("... nor for a text over several columns alone", first(_cells) == [], first(_cells))
_long = ["Halls that are open to", "all people of the town", "Halls that are open in", "the first week of May"]
_plain = [["Item", "Who"]] + [[f"Pain {k}", "Nobody"] for k in range(6)]
_with = lambda *texts, **k: first(cells_of(_plain + [[f"Day {n}", t] for n, t in enumerate(texts)], **k))  # noqa: E731
check("doubts: texts that go on in the row below, two of them", [_with(*_long), _with(*_long[:3])]
      == [["texts that go on in the row below"], []], [_with(*_long), _with(*_long[:3])])
_got = [_with(*[t.replace("open to", "open.").replace("open in", "open.") for t in _long]),
        _with(*[t.replace("all", "All").replace("the first", "The first") for t in _long]),
        _with(*[t.replace("Halls that are open to", "Halls to").replace("Halls that are open in", "Halls in") for t in _long])]
check("... not after a full stop, before a capital letter or after a short text", _got == [[], [], []], _got)
_got = [first(cells_of([["Item", "Who"]] + [["Day", t.lower()] for t in _long + _long])),
        first(cells_of(_plain + _plain[1:] * 12 + [["Day", t] for t in _long]))]
check("... nor in a column of texts in small letters, or in few cells of a large table", _got == [[], []], _got)
check("... none for a table without any header", bare() == [], bare())
check("doubts: header rows as many as body rows, two or more",
      [first(cells_of(SOUND[:n], head=h)) for n, h in ((4, 2), (5, 2), (2, 1))]
      == [["as many header rows as body rows"], [], []])
glued = [piece("Item", 50, 700), piece("Women", 150, 700)]
for k in range(5):
    glued += [piece(f"Pain {k}", 50, 684 - 14 * k), piece("Yes", 150, 684 - 14 * k)]
glued[5] = dict(glued[5], right=164.0)
found = build(glued + [piece("No", 173, 670)], rules=[(696, 1.0)])
check("doubts: build marks the cell with the space, and counts its lines",
      [(c["text"], c["gap"], c["lines"]) for c in found if c["row"] in (2, 3) and c["col"] == 2]
      == [("Yes", False, 1), ("Yes No", True, 1)] and first(found) == ["wide spaces inside cells"], found[:8])
with tempfile.TemporaryDirectory() as tmp:
    from batch import batch as batch_run  # noqa: E402
    lone = [("text", 72, 712, 9, "Table 1. Made-up wards"), ("rect", 72, 704, 300, 0)] + [
        ("text", 72, 692 - 12 * k, 8, text) for k, text in enumerate(("Wards", "North", "South", "West"))] + [
        ("rect", 72, 648, 300, 0)]
    make_layout_pdf(Path(tmp) / "lone.pdf", [PROSE, lone])
    make_layout_pdf(Path(tmp) / "sound.pdf", [PROSE, [("text", x, y, 8, text) for x, y, text in SHEET]
                                              + [("rect", 72, y, 200, 0) for y in RULED]])
    batch_run("transparency", [Path(tmp) / "lone.pdf", Path(tmp) / "sound.pdf"], Path(tmp) / "out",
              tables_too=True, log=None)
    read = lambda name: list(csv.DictReader(open(Path(tmp) / "out" / name, encoding="utf-8-sig")))  # noqa: E731
    marks = {r["paper_id"]: r["table_check"] for r in read("tables.csv")}
    levels = {r["paper_id"]: r["table_level"] for r in read("tables.csv")}
    counts = {r["paper_id"]: (r["reading_tables"], r["reading_tables_doubtful"]) for r in read("papers.csv")}
check("doubts: tables.csv says why, papers.csv counts the tables",
      marks == {"lone": "no grid (fewer than two rows or columns)", "sound": ""}
      and counts == {"lone": ("1", "1"), "sound": ("1", "0")}, (marks, counts))
check("level: tables.csv has it for each table", levels == {"lone": "doubtful", "sound": "clear"}, levels)

# How plain the layout of a table is (table_level, December 2026)
from table_grid import label_cells, table_level  # noqa: E402


def level(rows, head=1, check_text="", **more):
    """table_level of cells_of(rows), with their headings and labels."""
    cells = [dict(dict(col_span=1, row_span=1), **c) for c in cells_of(rows, head=head)]
    return table_level([dict(c, **more.get(f"r{c['row']}c{c['col']}", {})) for c in label_cells(cells)], check_text)


check("level: a plain table is clear", level(SOUND) == "clear", level(SOUND))
check("... with a check it is doubtful, however plain", level(SOUND, check_text="no grid") == "doubtful")
_head = [["Item", "Day", None], [None, "First", "Last"], [None, "am", "pm"]]
_got = [level(_head[:n] + SOUND[1:], head=n) for n in (2, 3)]
check("level: two header rows are clear, three are ordinary", _got == ["clear", "ordinary"], _got)
_got = [level([["Item", *texts]] + SOUND[1:]) for texts in (("4.2", "Men"), ("12 (30)", "Men"), ("7 \u00b1 2", "Men"),
                                                            ("2019", "2020"), ("Women (n = 45)", "Men (n = 48)"))]
check("level: a result among the headings is not clear; years and group sizes are headings",
      _got == ["ordinary"] * 3 + ["clear"] * 2, _got)
_got = [level(SOUND, r3c2=dict(header="")), level(SOUND, r3c2=dict(row_label="")),
        level(SOUND, r3c2=dict(header="", text="None of them"))]
check("level: a value without a heading or a row label is not clear, a text without one is",
      _got == ["ordinary", "ordinary", "clear"], _got)
_got = [level(SOUND[:1] + [[a, b, None] for a, b, _ in SOUND[1:1 + n]] + SOUND[1 + n:]) for n in (3, 4)]
check("level: 15 of 18 places of the body filled are clear, 14 are not", _got == ["clear", "ordinary"], _got)
_got = level([SOUND[0]] + [row for k in range(1, 7) for row in ([f"Ward {k}", None, None], SOUND[k])])
check("... a row with a label alone names the rows under it: no empty places", _got == "clear", _got)
_got = [level(SOUND[1:], head=0), level([[a, "Yes"] for a, _, _ in SOUND[1:]], head=0),
        level([[a, None, None] for a, _, _ in SOUND]), table_level([])]
check("level: no header (over values or texts), or nothing beside the labels, is not clear",
      _got == ["ordinary"] * 4, _got)

# Cells over several lines: rows by rules, by two line distances, by what the values say (December 2026)
def lined(*lines, rules=(696,), cols=(50, 150, 250), step=10):
    """Header at 700, then lines of (text or None for each column, distance to the line above)."""
    pieces, y = [piece(name, x, 700) for name, x in zip(("Item", "One", "Two", "Three", "Four"), cols)], 700
    for texts, down in lines:
        y -= down
        pieces += [piece(text, x, y) for text, x in zip(texts, cols) if text]
    return [r[1:] for r in rows_of(build(pieces, rules=[(y, 1.0) for y in rules]))]


def rows_of(cells):
    """The body rows: [row number, text of each cell from the left]."""
    rows = {}
    for c in cells:
        if c["role"] == "body":
            rows.setdefault(c["row"], []).append((c["col"], c["text"]))
    return [[k] + [text for _, text in sorted(rows[k])] for k in sorted(rows)]


_towns = ("North", "South", "West", "East", "Hill")
_two = [((name if k == 0 else None, f"{n}.1" if k == 0 else f"({n}.0 to {n}.2)",
          f"{n}.5" if k == 0 else f"({n}.4 to {n}.6)"), 14 if k == 0 else 10)
        for n, name in enumerate(_towns, 1) for k in (0, 1)]
_joined = [[name, f"{n}.1 ({n}.0 to {n}.2)", f"{n}.5 ({n}.4 to {n}.6)"] for n, name in enumerate(_towns, 1)]
_even = [(texts, 12) for texts, _ in _two]
check("values in brackets under the values are the same row, at one line distance",
      lined(*_even) == _joined, lined(*_even))
check("... not when the lines have labels of their own",
      len(lined(*[((texts[0] or "Interval", *texts[1:]), 12) for texts, _ in _two])) == 10,
      lined(*[((texts[0] or "Interval", *texts[1:]), 12) for texts, _ in _two]))
_cut = [((name if k == 0 else None, f"{n}.1 \u00b1" if k == 0 else f"0.{n}", f"{n}.5 \u00b1" if k == 0 else f"0.{n + 1}"), 12)
        for n, name in enumerate(_towns, 1) for k in (0, 1)]
check("a value cut at its plus-minus sign goes on in the next line",
      lined(*_cut) == [[name, f"{n}.1 \u00b1 0.{n}", f"{n}.5 \u00b1 0.{n + 1}"] for n, name in enumerate(_towns, 1)],
      lined(*_cut))
_words = [((f"{name} town" if k == 0 else None, ("Many people", "went there", "by bus")[k], ("They read", "at home", None)[k]),
           11 if k == 0 else 10) for name in _towns for k in (0, 1, 2)]
check("lines a little nearer than the rows are one cell",
      lined(*_words) == [[f"{name} town", "Many people went there by bus", "They read at home"] for name in _towns],
      lined(*_words))
_groups = [((f"{name} town" if k == 0 else f"Age {k}", *((None, None) if k == 0 else (f"{k}1", f"{k}2"))),
            10 if k == 0 else 11) for name in _towns for k in (0, 1, 2)]
check("... not a group heading that stands nearer to the row above it",
      len(lined(*_groups)) == 15, lined(*_groups))
_pairs = [((name if k == 0 else None, f"{n}{k}", f"{k}{n}"), 11 if k == 0 else 10)
          for n, name in enumerate(_towns, 1) for k in (0, 1)]
check("... and not two rows of values under one label", len(lined(*_pairs)) == 10, lined(*_pairs))
_offset = []
for _n, _name in enumerate(_towns, 1):
    _offset += [((None, f"{_n}.1", None, f"{_n}.5", None), 17), ((_name, None, f"0.{_n}1", None, f"0.{_n}2"), 5),
                ((None, f"({_n}.0, {_n}.2)", None, f"({_n}.4, {_n}.6)", None), 5)]
_rules = [696] + [700 - 27 * k - 5 for k in range(1, 6)]
_found = lined(*_offset, rules=_rules, cols=(50, 150, 250, 300, 400))
check("between two rules, brackets under the values do not make a second row",
      _found == [[name, f"{n}.1 ({n}.0, {n}.2)", f"0.{n}1", f"{n}.5 ({n}.4, {n}.6)", f"0.{n}2"]
                 for n, name in enumerate(_towns, 1)], _found)

# Captions below their tables, in the whole paper
def under_caption(n, y):
    """A table with its caption below it; returns the page's items."""
    rows = [("Town", "Readers", "Books")] + [(f"{name} {n}", f"{n}{k}", f"{k}{n}") for k, name in enumerate(_towns, 1)]
    items = [("text", x, y - 12 * k, 8, text) for k, row in enumerate(rows) for x, text in zip((72, 172, 272), row)]
    return items, [("text", 72, y - 12 * len(rows) - 10, 10, f"Table {n}. Readers of town group {n}")]


from pdf_text import read_pages_and_floats  # noqa: E402
_one, _cap1 = under_caption(1, 760)
_other, _cap2 = under_caption(2, 640)
_prose = [("text", 72, 480 - 14 * k, 10, "People in the town were asked how they used the made-up library, and")
          for k in range(12)]
with tempfile.TemporaryDirectory() as tmp:
    make_layout_pdf(Path(tmp) / "below.pdf", [PROSE, _one + _cap1 + _other + _cap2 + _prose, PROSE])
    _found = read_pages_and_floats(Path(tmp) / "below.pdf", None)[1]
_found = {f["label"][:8]: sorted({c["text"] for c in f["cells"] if c["col"] == 1})
          for f in _found if f["kind"] == "table"}
check("a paper with its captions below the tables: each caption takes the table above it",
      _found == {f"Table {n}.": sorted(["Town"] + [f"{name} {n}" for name in _towns]) for n in (1, 2)}, _found)



def tables_in(*pages):
    """{first word and number of the label: texts of the first column}"""
    with tempfile.TemporaryDirectory() as tmp:
        make_layout_pdf(Path(tmp) / "t.pdf", list(pages))
        found = read_pages_and_floats(Path(tmp) / "t.pdf", None)[1]
    return {(f["label"] or "")[:8]: [c["text"] for c in f["cells"] if c["col"] == 1] for f in found}


_over = [("text", 72, 772, 8, "Methods"), ("rect", 72, 784, 260, 0), ("rect", 72, 694, 260, 0)]
_found = tables_in(PROSE, _over + _one + _cap1 + _other + _cap2 + _prose, PROSE)
check("... with its heading row, between the rules, when that row reads like a heading of the paper",
      _found.get("Table 1.", [""])[0] == "Methods", _found)


def over_table(n, y):
    """The same table, with its caption above it."""
    items, _ = under_caption(n, y - 14)
    return [("text", 72, y, 10, f"Table {n}. Readers of town group {n}")] + items


_loose = [("text", x, 780 - 12 * k, 8, text) for k in range(5) for x, text in ((72, f"Hall {k}"), (172, f"3{k}"), (272, f"4{k}"))]
_found = tables_in(PROSE, _loose + over_table(1, 700) + _prose, over_table(2, 700) + _prose)
check("a paper with its captions above the tables: a caption does not take what stands above it",
      _found.get("Table 1.") == ["Town"] + [f"{name} 1" for name in _towns], _found)

# A part heading between the rules of a table without a caption
_codes = [(f"Code {a}", str(12 + k), "Yes") for k, a in enumerate("ABCDEFGHIJKL")]
_between = [(*item[:3], 10, item[4]) if item[0] == "text" else item     # in letters of the text's size
            for item in ruled(780, _codes, ("Code", "Count", "Kept"))]
_between += [("text", 72, 596, 13, "Discussion", "bold"), ("rect", 72, 588, 300, 0)]
_after = [("text", 72, 566 - 14 * k, 10, "People in the town were asked how they used the made-up library.") for k in range(4)]
with tempfile.TemporaryDirectory() as tmp:
    make_layout_pdf(Path(tmp) / "t.pdf", [PROSE, _between + _after])
    _tables = []
    _rows = extract_sentences(Path(tmp) / "t.pdf", tables=_tables, pdf_reading={"captionless_tables": True})
check("a part heading between the rules of a table without a caption stays a heading",
      [r["part"] for r in _rows if r["is_heading"] and r["sentence"] == "Discussion"] == ["discussion"]
      and [c["text"] for c in _tables[0]["cells"] if c["col"] == 1] == ["Code"] + [row[0] for row in _codes],
      ([(r["part"], r["sentence"][:40]) for r in _rows], _tables))


# The rest of a heading, of a label or of a value in the next line
def laid_out(*lines, xs=(50, 200, 300, 400, 500, 600), step=12, over=0, **more):
    """Rows of texts of a table; a line = its texts from left to right (""
    for none), step points under the one before, the first one over points
    further up."""
    out = [piece(text, x, 700 - step * n + over * (n == 0)) for n, line in enumerate(lines)
           for text, x in zip(line, xs) if text]
    cells = grid(build(out, **more))
    return [(cells[r, 1]["role"] if (r, 1) in cells else "", *(cells[r, c]["text"] if (r, c) in cells else ""
             for c in range(1, max(c for _, c in cells) + 1))) for r in range(1, max(r for r, _ in cells) + 1)]


_wards = [(f"Ward {k}", f"{k}.1", f"{k}.5") for k in range(1, 6)]
_bold = [dict(piece(text, x, y), bold=y > 685) for n, line in enumerate(
    [("Place", "Tea", "Milk"), ("", "(n = 45)", "(n = 44)")] + _wards)
    for text, x in zip(line, (50, 200, 300)) if text for y in [700 - 12 * n]]
_heads = [(c["row"], c["text"]) for c in build(_bold) if c["role"] == "header"]
check("a heading that goes on in the next line is one cell",
      _heads == [(1, "Place"), (1, "Tea (n = 45)"), (1, "Milk (n = 44)")], _heads)
check("... and the rows under it move up", [c["row"] for c in build(_bold) if c["text"].startswith("Ward")] == [2, 3, 4, 5, 6])
_over = [("Tea", 200, 700), ("Kept", 400, 700), ("(all)", 200, 688), ("(some)", 300, 688), ("(n)", 400, 688)]
_over = [dict(piece(*item), bold=True) for item in _over] + [
    dict(piece(text, x, 676 - 12 * n), bold=False) for n, (name, a, b) in enumerate(_wards)
    for text, x in ((name, 50), (a, 200), (b, 300), (a, 400))]
_over[0] = dict(_over[0], right=330)
_heads = [(c["row"], c["text"]) for c in build(_over) if c["role"] == "header"]
check("... not under a heading over two columns", (2, "(all)") in _heads and (2, "(some)") in _heads, _heads)
_far = [dict(p, bottom=p["bottom"] + 6, top=p["top"] + 6) if p["bottom"] == 700 else p for p in _bold]
_heads = [(c["row"], c["text"]) for c in build(_far, rules=[(686, 1.0)]) if c["role"] == "header"]
check("... not when it stands further below",
      (2, "(n = 45)") in _heads, _heads)
_names = [dict(p, text={"(n = 45)": "Mean", "(n = 44)": "Total"}.get(p["text"], p["text"])) for p in _bold]
_heads = [(c["row"], c["text"]) for c in build(_names) if c["role"] == "header"]
check("... nor when the lower line has names of its own",
      (2, "Mean") in _heads and (2, "Total") in _heads, _heads)

_head = ("Name", "Tea", "Milk")
_got = laid_out(_head, ("Age, median", "41", "42"), ("(IQR)", "", ""), *_wards, rules=[(697, 1.0)])
check("a label that is a bracket goes on with the label above it",
      _got[1] == ("body", "Age, median (IQR)", "41", "42") and _got[2][1] == "Ward 1", _got)
_got = laid_out(_head, ("Model 1", "", ""), ("(Constant)", "41", "42"), *_wards, rules=[(697, 1.0)])
check("... not with the name of a group of rows",
      _got[1][1] == "Model 1" and _got[2] == ("body", "(Constant)", "41", "42"), _got)
_got = laid_out(_head, ("Sex (all)", "41", "42"), ("(first visit)", "", ""), *_wards, rules=[(697, 1.0)])
check("... nor under a label that ends with a bracket", _got[1][1:] == ("Sex (all)", "41", "42"), _got)

_got = laid_out(_head, *_wards[:3], ("Average Score", "20.6 \u00b1", "28.1 \u00b1 1.5"), ("Of Six Halls", "13.2", ""),
                *_wards[3:], rules=[(697, 1.0)])
check("a value under an open plus-minus sign goes on with it, also beside the rest of a label",
      _got[4] == ("body", "Average Score Of Six Halls", "20.6 \u00b1 13.2", "28.1 \u00b1 1.5")
      and _got[5][1] == "Ward 4", _got)
_got = laid_out(_head, *_wards[:3], ("Average Score", "20.6", "28.1 \u00b1 1.5"), ("Of Six Halls", "13.2", ""),
                *_wards[3:], rules=[(697, 1.0)])
check("... not under a whole value", _got[4][2] == "20.6" and _got[5][2] == "13.2", _got)

# Lines with fewer and fewer values: seven in the first, two in the last ones
_groups = [("Age", "Young", "21 (4%)", "32 (6%)", "0.31", "1.4", "0.7", "2.8", "0.02"),
           ("", "Old", "22 (5%)", "33 (7%)", "0.32", "1.5", "0.8", "", ""),
           ("Weight", "Low", "23 (5%)", "34 (7%)", "0.33", "", "", "", ""),
           ("", "Middle", "24 (5%)", "35 (7%)", "", "", "", "", ""),
           ("", "High", "25 (6%)", "36 (8%)", "", "", "", "", ""),
           ("Work", "None", "26 (6%)", "37 (8%)", "0.34", "1.6", "0.9", "2.9", "0.03"),
           ("", "Full", "27 (6%)", "38 (8%)", "0.35", "1.7", "1.0", "3.0", "0.04")]
_got = laid_out(("Name", "Kind", "Tea", "Milk", "P", "OR", "Low", "High", "Q"), *_groups,
                xs=(50, 120, 190, 260, 330, 390, 450, 510, 570), over=12, rules=[(705, 1.0)])
check("rows with fewer values than others are rows too", [row[1:] for row in _got[1:]] == _groups, _got)

_list = [("Sex", ""), ("Men", "37"), ("Women", "28"), ("Age", ""), ("Median", "56.5"), ("Mean", "57.1"), ("Weight", ""), ("Median", "61")]
_got = laid_out(("Name", "People"), *_list, over=12, rules=[(705, 1.0)])
check("two columns: names of groups and rows of one value each are rows", [row[1:] for row in _got[1:]] == _list, _got)

_got = laid_out(("Name", "Tea", "Milk"), ("Sex, female", "91 (80%)", "110 (91%)"), *_wards, rules=[(685, 1.0)])
check("a line of values with its own label is no heading, also over the rule",
      _got[0][1:] == ("Name", "Tea", "Milk") and _got[1] == ("body", "Sex, female", "91 (80%)", "110 (91%)"), _got)
_got = laid_out(("", "1st year", "2nd year"), ("Score", "2019", "2020"), *_wards, rules=[(685, 1.0)])
check("... nor when the lines above it leave its own column without a name",
      _got[1] == ("header", "Score", "2019", "2020"), _got)
_got = laid_out(("Rank", "Tea", "Milk"), ("1", "2019", "2020"), *_wards, rules=[(685, 1.0)])
check("... or its label is a number", _got[1] == ("header", "1", "2019", "2020"), _got)
_got = laid_out(("Name", "Tea", "Milk"), ("(unit)", "n = 45 (all)", "n = 44 (all)"), *_wards, rules=[(685, 1.0)])
check("... but group sizes are", [row[0] for row in _got[:2]] == ["header", "body"]
      and _got[0][1:] == ("Name (unit)", "Tea n = 45 (all)", "Milk n = 44 (all)"), _got)

# Headings over several columns without a rule: by the cores of the columns.
# Values 16 points wide at 200, 260, 320, 380 and 446: middles 208, 268, 328, 388, 454
_at = (200, 260, 320, 380, 446)
_quarters = [piece(f"Ward {k}", 50, 676 - 12 * k) for k in range(5)] + [
    piece(f"{k + 1}{c}.5", x, 676 - 12 * k) for k in range(5) for c, x in enumerate(_at, 1)]


def headings(*top, names=("Mean", "Total", "Least", "Most", "Range"), y=700, more=()):
    """The headings of the columns with values, under a first line top: (text, middle).
    more: pieces of a line between the two."""
    line = [piece(text, middle - 2 * len(text), y) for text, middle in top]
    line += [piece(text, x, 688) for text, x in zip(("Hall",) + names, (50,) + _at) if text]
    cells = build(line + list(more) + _quarters, rules=[(686, 1.0)])
    return [next(c["header"] for c in cells if c["text"] == f"1{k}.5") for k in range(1, 6)]


_got = headings(("Tea", 238), ("Milk", 358))
check("a heading in the middle between two cores stands over both columns, above their names",
      _got == ["Tea / Mean", "Tea / Total", "Milk / Least", "Milk / Most", "Range"], _got)
_got = headings(("Tea", 238), ("Milk", 358), y=693)
check("... also when the lines of the header are so close that they are one row",
      _got == ["Tea / Mean", "Tea / Total", "Milk / Least", "Milk / Most", "Range"], _got)
_got = headings(("Tea", 268))
check("... not one over the core of its own column", _got == ["Mean", "Tea / Total", "Least", "Most", "Range"], _got)
_got = headings(("Tea", 240), names=("", "Total", "Least", "Most", "Range"))
check("... nor over a column without a name", _got == ["", "Tea / Total", "Least", "Most", "Range"], _got)
_got = headings(("Milk", 361), ("Mean", 208), ("Total", 268), ("Least", 328), ("Range", 456),
                names=("", "", "", "Most", ""), y=693)
check("... nor the first line of the name of one column (one cell of two lines), beside the other names",
      _got == ["Mean", "Total", "Least", "Milk Most", "Range"], _got)
_got = headings(("Milk", 361), names=("n",) * 5, y=712, more=[
    piece(text, x, 700) for text, x in zip(("Mean", "Total", "Least", "Range"), (200, 260, 320, 446))])
check("... nor one whose next line names the columns beside it but not its own",
      _got == ["Mean / n", "Total / n", "Least / n", "Milk / n", "Range / n"], _got)
_got = headings(("Milk", 361))
check("the nearest middle counts", _got == ["Mean", "Milk / Total", "Milk / Least", "Milk / Most", "Milk / Range"], _got)
_got = headings(("Tea", 238), ("Milk", 361))
check("... but as many headings as possible get their columns",
      _got == ["Tea / Mean", "Tea / Total", "Milk / Least", "Milk / Most", "Range"], _got)

# Two columns whose gap long texts close: the values alone show it
_few = [("Ward 4", "4.1"), ("Ward 5", "5.1"), ("Ward 6", "6.1"), ("Ward 7", "7.1"), ("Ward 10", "10.1")]
_closed = [("Ward 8", "see the note under the table"), ("Ward 9", "see the note under the table")]
_got = laid_out(("Name", "Tea", "Milk"), *_wards[:3], *_few, *_closed, over=12, rules=[(705, 1.0)])
check("two columns of values are two, also when a few long texts lie over both",
      _got[1:4] == [("body", *row) for row in _wards[:3]], _got)
_got = laid_out(("Name", "Tea", ""), _wards[0], *_few, *_closed, over=12, rules=[(705, 1.0)])
check("... not by the values of one line", _got[1] == ("body", "Ward 1", "1.1 1.5"), _got)
_got = laid_out(("Name", "Tea", "Milk"), *_wards[:3], *_few, *_closed, *_closed, over=12, rules=[(705, 1.0)])
check("... nor when more texts lie over the gap than lines have it", _got[1] == ("body", "Ward 1", "1.1 1.5"), _got)
_shares = [(name, a, "(14.5%)") for name, a, _ in _wards[:3]]
_got = laid_out(("Name", "Tea", ""), *_shares, *_few, *_closed, over=12, rules=[(705, 1.0)])
check("... not a number and its share in brackets", _got[1] == ("body", "Ward 1", "1.1 (14.5%)"), _got)

# Cells that go on in the next line
_both = [(f"Ward {k}", f"{k}1 ({k}.5%)", f"{k}2 ({k}.6%)") for k in range(1, 5)]
_got = laid_out(_head, *_both, ("Ward 5", "16", "17 (3.1%)"), ("", "(29.6%)", ""), over=12, rules=[(705, 1.0)])
check("a share in brackets under its number is one cell with it",
      _got[5:] == [("body", "Ward 5", "16 (29.6%)", "17 (3.1%)")], _got)
_got = laid_out(_head, *_both, ("Ward 5", "16", "17 (3.1%)"), ("By the lake", "(29.6%)", ""), over=12, rules=[(705, 1.0)])
check("... also beside the rest of the label", _got[5:] == [("body", "Ward 5 By the lake", "16 (29.6%)", "17 (3.1%)")], _got)
_got = laid_out(_head, *_wards, ("Ward 6", "16", "17"), ("", "(29.6%)", ""), over=12, rules=[(705, 1.0)])
check("... not when no cell of the column has both", _got[6][2] == "16" and _got[7][2] == "(29.6%)", _got)
_got = laid_out(_head, *_wards, ("Ward 6", "Open on", "Daily"), ("", "weekdays only", ""), over=12, rules=[(705, 1.0)])
check("a text that goes on with a small letter is one cell", _got[6:] == [("body", "Ward 6", "Open on weekdays only", "Daily")], _got)
_got = laid_out(_head, *_wards, ("Ward 6", "Monday", "Daily"), ("", "Tuesday", ""), over=12, rules=[(705, 1.0)])
check("... not one with a capital, as far below as the rows", _got[6][2] == "Monday" and _got[7][2] == "Tuesday", _got)
_got = laid_out(_head, *_wards, ("Ward 6", "Monday", "Daily"), ("", "weekdays only", ""), step=16, over=12,
                rules=[(705, 1.0)])
check("... nor a line further below", _got[6][2] == "Monday" and _got[7][2] == "weekdays only", _got)
_days = [piece(text, x, 700 + 12 * (n == 0) - 12 * n) for n, row in enumerate([_head] + _wards + [("Ward 6", "Monday", "Daily")])
         for text, x in zip(row, (50, 200, 300))] + [piece("Tuesday", 200, 700 - 12 * 6 - 9)]
_got = [c["text"] for c in build(_days, rules=[(705, 1.0)]) if c["col"] == 2]
check("... but one nearer than the rows are", _got[-1] == "Monday Tuesday", _got)
_got = laid_out(_head, *_wards, ("Ward 6", "Daily", "Daily"), ("", "mean (SD)", "mean (SD)"), over=12, rules=[(705, 1.0)])
check("... nor the names of values", _got[6][2] == "Daily" and _got[7][2] == "mean (SD)", _got)
_got = laid_out(_head, *_wards, ("Ward 6", "16", "Daily"), ("", "weekdays only", ""), over=12, rules=[(705, 1.0)])
check("... nor a text under a number", _got[6][2] == "16" and _got[7][2] == "weekdays only", _got)

# A list with running numbers, some of its texts over several lines
_steps = [("1", "Open the hall"), ("2", "Set the chairs"), ("", "In two rows"), ("", "By the wall"), ("3", "Close the hall"),
          ("4", "Count the cups"), ("", "And the plates")]
_got = laid_out(("Step", "Task"), *_steps, step=7, over=12, rules=[(705, 1.0)])
check("each running number in the first column starts a row",
      [row[1:] for row in _got[1:]] == [("1", "Open the hall"), ("2", "Set the chairs In two rows By the wall"),
                                       ("3", "Close the hall"), ("4", "Count the cups And the plates")], _got)
_other = [(name.replace("3", "7"), text) for name, text in _steps]
_got = laid_out(("Step", "Task"), *_other, step=7, over=12, rules=[(705, 1.0)])
check("... not other numbers", _got[1][1] == "1 2", _got)
# two numbers of the list side by side: a row for each block of lines with a label, as in other tables
_got = grid(build([piece(text, x, y) for text, x, y in (
    ("Step", 50, 712), ("Task", 200, 712), ("1", 50, 700), ("2", 70, 700), ("Open the hall", 200, 700),
    ("Set the chairs", 200, 693), ("3", 50, 686), ("Close the hall", 200, 686))], rules=[(705, 1.0)]))
check("... nor two of them on one line",
      {at: c["text"] for at, c in _got.items()} == {
          (1, 1): "Step", (1, 2): "Task", (2, 1): "1 2", (2, 2): "Open the hall Set the chairs",
          (3, 1): "3", (3, 2): "Close the hall"}, _got)

# The name of a group with its P value, close under the values of the group before
_groups = [("Sex", "", "", "0.31"), ("Men", "21", "32", ""), ("Women", "22", "33", ""), ("Asthma", "", "", "0.45"),
           ("Yes", "23", "34", ""), ("No", "24", "35", ""), ("Place", "", "", ""), ("Town", "25", "36", ""),
           ("Village", "26", "37", ""), ("Stairs", "", "", ""), ("Lift", "", "", ""), ("Garden", "", "", "")]
_got = laid_out(("Name", "Tea", "Milk", "P"), *_groups, step=7, over=12, rules=[(705, 1.0)])
check("the name of a group with a value of its own is a row", [row[1:] for row in _got[1:]] == _groups, _got)
_middle = [("", "21", "32", ""), ("Men", "", "", "0.31"), ("", "22", "33", ""), ("", "23", "34", ""), ("Women", "", "", "0.45"),
           ("", "24", "35", "")]
_got = laid_out(("Name", "Tea", "Milk", "P"), *_middle, step=7, over=12, rules=[(705, 1.0)])
check("... not a label with its P value half a line under values without a label",
      _got[1] == ("body", "Men", "21", "32", "0.31"), _got)

# Raised signs
_raised = [piece("Hall", 50, 700), piece("R", 200, 700), piece("2", 204, 704, size=5.0), piece("Milk", 300, 700)] + [
    piece(text, x, 676 - 12 * n) for n, row in enumerate(_wards) for text, x in zip(row, (50, 200, 300))]
_got = [c["text"] for c in build(_raised, rules=[(690, 1.0)]) if c["role"] == "header"]
check("a raised sign goes on with the word it touches", _got == ["Hall", "R2", "Milk"], _got)
for _what, _sign in [("on the same line", dict(bottom=700, top=708)), ("under it", dict(left=202, right=205)),
                     ("further up", dict(bottom=706, top=711))]:
    _moved = [dict(p, **_sign) if p["text"] == "2" else p for p in _raised]
    _got = [c["text"] for c in build(_moved, rules=[(690, 1.0)]) if c["role"] == "header"]
    check(f"... not one {_what}", "R2" not in _got and len(_got) == 3, _got)
_word = [dict(p, text="note", right=212) if p["text"] == "2" else p for p in _raised]
_got = [c["text"] for c in build(_word, rules=[(690, 1.0)]) if c["role"] == "header"]
check("... nor a word", "Rnote" not in _got and len(_got) == 3, _got)

# Rows by their cores. Lines at heights of their own: (points under the first line, texts)
def at_heights(*lines, xs=(50, 200, 300, 400), **more):
    """The body rows of a table with the headings Name, Tea, Milk, Bread:
    [text of each column], and {(row, column): rows} of cells over more than one."""
    top = [piece(text, x, 720) for text, x in zip(("Name", "Tea", "Milk", "Bread"), xs)]
    cells = build(top + [piece(text, x, 700 - y) for y, line in lines for text, x in zip(line, xs) if text],
                  rules=[(712, 1.0)], **more)
    body = [c for c in cells if c["role"] == "body"]
    first = min(c["row"] for c in body)
    rows = [["", "", "", ""] for _ in range(max(c["row"] for c in body) - first + 1)]
    for c in body:
        rows[c["row"] - first][c["col"] - 1] = c["text"]
    return rows, {(c["row"] - first + 1, c["col"]): c["row_span"] for c in body if c["row_span"] > 1}


def named(name, x, *others, head=("Name", "Tea", "Milk", "Bread")):
    """The place of a text alone in a row, left edge x, in a table with other rows."""
    rows = others or (("Hall", "good", "poor", "yes"), ("House", "poor", "good", "none"))
    cells = build([piece(t, c, 720) for t, c in zip(head, (50, 200, 300, 400))] + [piece(name, x, 700)]
                  + [piece(t, c, 685 - 15 * n) for n, line in enumerate(rows) for t, c in zip(line, (50, 200, 300, 400)) if t],
                  rules=[(712, 1.0)])
    return next((c["col"], c["col_span"]) for c in cells if c["text"] == name)


# the table reaches from 50 to 420: its middle is 235
check("a text alone in the middle of the table is the name of the rows under it", named("Towns", 225) == (1, 1), named("Towns", 225))
check("... not one beside the middle", named("Towns", 210) == (2, 1), named("Towns", 210))
check("... nor a number", named("12345", 225) == (2, 1), named("12345", 225))
_got = named("Towns by the lake", 201, ("Hall", "good", "poor", "yes"), ("House", "poor", "good", "none"))
check("... nor one set at the left edge of its column", _got == (2, 1), _got)

# a column goes on after an empty line: another row
_parts = [(0, ("", "open on", "old hall", "")), (10, ("", "weekdays", "by the lake", "")), (20, ("Halls", "", "with a", "yes")),
          (30, ("", "", "garden", "")), (40, ("", "closed in", "new hall", "")), (50, ("", "winter", "", ""))]
_got, _ = at_heights(*_parts)
check("a column that goes on after an empty line starts a row",
      _got == [["Halls", "open on weekdays", "old hall by the lake with a garden", "yes"],
               ["", "closed in winter", "new hall", ""]], _got)
_got, _ = at_heights(*[(y, (a, b if y != 40 else "", c, d)) for y, (a, b, c, d) in _parts[:5]])
check("... a text without an empty line does not",
      _got == [["Halls", "open on weekdays", "old hall by the lake with a garden new hall", "yes"]], _got)

# lines 10 apart in a row, rows 13 apart
_long = [("Hall of the old", "town"), ("House of the new", "school"), ("Garden by the", "long wall")]
_two = [line for k, (a, b) in enumerate(_long) for line in ((23 * k, (a, f"{k}.1", f"{k}.2", f"{k}.3")), (23 * k + 10, (b, "", "", "")))]
_got, _ = at_heights(*_two)
check("the rest of a label nearer than the rows are goes on with it, in a short table too",
      _got == [[f"{a} {b}", f"{k}.1", f"{k}.2", f"{k}.3"] for k, (a, b) in enumerate(_long)], _got)
_got, _ = at_heights(*[(2 * y, line) for y, line in _two])
check("... not when the nearer lines are far apart too", len(_got) == 6, _got)
_got, _ = at_heights(*[(y, (a if a != "town" else "Town", *rest)) for y, (a, *rest) in _two[:4]],
                     *[(46 + 23 * k, (f"Shed {k}", "1.1", "", "")) for k in (0, 2, 4)],
                     *[(56 + 23 * k, ("Trees", "", "", "")) for k in (0, 2, 4)])
check("... nor a label with a capital that had room in the line above", ["Shed 0", "1.1", "", ""] in _got, _got)
_got, _ = at_heights(*[(y, (a, b, c, d) if b else (a, "", "", "0.5")) for y, (a, b, c, d) in
                       [(y, (a, b, c, "")) for y, (a, b, c, _) in _two]])
check("... nor a line with a column that the first line has not",
      [row[0] for row in _got] == [part for pair in _long for part in pair], _got)
_got, _ = at_heights(*[(y + 3 * (y % 23 == 0 and y > 0), line) for y, line in _two[:2]],
                     *[(y, (a, *rest)) for y, (a, *rest) in _two[2:]])
check("... also when one step is wider", _got[0][0] == "Hall of the old town", _got)

# cells in the middle of their row: a label of two lines around its values
_mid = [(0, ("Hall", "1.1", "1.2", "1.3")), (12, ("House of", "", "", "")), (18, ("", "2.1", "2.2", "2.3")), (24, ("the school", "", "", "")),
        (36, ("Garden by", "", "", "")), (42, ("", "3.1", "3.2", "3.3")), (48, ("the wall", "", "", "")), (60, ("Shed", "4.1", "4.2", "4.3"))]
_whole = [["Hall", "1.1", "1.2", "1.3"], ["House of the school", "2.1", "2.2", "2.3"], ["Garden by the wall", "3.1", "3.2", "3.3"],
          ["Shed", "4.1", "4.2", "4.3"]]
_got, _ = at_heights(*_mid)
check("the lines of a label above and below its values are one cell", _got == _whole, _got)

_words = [(y, tuple({"1": "open", "2": "closed", "3": "in repair"}.get(text[-1:], text) for text in line)) for y, line in _mid[:7]]
_got, _ = at_heights(*[(y, (a.replace("the", "Old"), *rest)) for y, (a, *rest) in _words])
check("... also in a table of words", _got == [["Hall", "open", "closed", "in repair"], ["House of Old school", "open", "closed", "in repair"],
                                              ["Garden by Old wall", "open", "closed", "in repair"]], _got)

# labels in the middle of several rows
_sexes = [(0, ("", "Men", "21", "")), (6, ("Sex", "", "", "0.31")), (12, ("", "Women", "22", "")), (24, ("", "Young", "23", "")),
          (36, ("Age", "Middle", "24", "0.45")), (48, ("", "Old", "25", "")), (60, ("", "Town", "26", "")), (66, ("Place", "", "", "0.77")),
          (72, ("", "Village", "27", ""))]
_got, _spans = at_heights(*_sexes)
check("a label halfway between rows is one cell over them, and moves to the first",
      _got == [["Sex", "Men", "21", "0.31"], ["", "Women", "22", ""], ["Age", "Young", "23", "0.45"], ["", "Middle", "24", ""],
               ["", "Old", "25", ""], ["Place", "Town", "26", "0.77"], ["", "Village", "27", ""]], _got)
check("... with the number of its rows", _spans == {(1, 1): 2, (1, 4): 2, (3, 1): 3, (3, 4): 3, (6, 1): 2, (6, 4): 2}, _spans)
_got, _spans = at_heights(*[(y, (a, b, c, {"Young": "ref", "Town": "", "Village": ""}.get(b, "" if a == "Place" else d)))
                            for y, (a, b, c, d) in _sexes])
check("... also when the first of its rows has a text of its own there", _got[2] == ["Age", "Young", "23", "ref 0.45"]
      and _spans == {(1, 1): 2, (1, 4): 2, (3, 1): 3, (3, 4): 3, (6, 1): 2}, (_got, _spans))
_top = [(12 * k, row) for k, row in enumerate([("Sex", "Men", "21", "0.31"), ("", "Women", "22", ""), ("Age", "Young", "23", "0.45"),
                                               ("", "Middle", "24", ""), ("", "Old", "25", "")])]
_got, _spans = at_heights(*_top)
check("... not labels on the line of the first row", _got == [list(row) for _, row in _top] and not _spans, (_got, _spans))

# The conditions of these rules, on lines that are rows of their own so far
_cols4 = [(50, 180), (200, 280), (300, 380), (400, 480)]


def joined(rule, *lines):
    """The rows a rule makes of lines (points under the first line, texts), as
    the texts of each; with a second result of the rule: the pieces' row counts."""
    rows = [[piece(text, x, 700 - y) for text, (x, _) in zip(line, _cols4) if text] for y, line in lines]
    names = {id(p): p["text"] for row in rows for p in row}
    out = rule(rows, _cols4, 8.0)
    spans = {names[k]: n for k, n in out[1].items()} if isinstance(out, tuple) else None
    out = [[p["text"] for p in sorted(row, key=lambda p: (p["left"], -p["bottom"]))]
           for row in (out[0] if spans is not None else out)]
    return out if spans is None else (out, spans)


def alone(lines):
    return [[text for text in line if text] for _, line in lines]


# pitched_rows: lines 10 apart in a row, rows 13 apart
_pairs = [(0, ("Hall of the old", "1", "2", "")), (10, ("town", "", "", "")), (23, ("House", "3", "4", "")),
          (36, ("Garden by the", "5", "6", "")), (46, ("wall", "", "", "")), (59, ("Shed", "7", "8", ""))]
_got = joined(pitched_rows, *_pairs)
check("two pairs of nearer lines are enough", _got == [["Hall of the old", "town", "1", "2"], ["House", "3", "4"],
                                                      ["Garden by the", "wall", "5", "6"], ["Shed", "7", "8"]], _got)
_got = joined(pitched_rows, *_pairs[:5])
check("... in a table of five lines too", _got == [["Hall of the old", "town", "1", "2"], ["House", "3", "4"],
                                                  ["Garden by the", "wall", "5", "6"]], _got)


def _changed(change):
    """_pairs with the second line of each pair changed."""
    return [(y, change if n in (1, 4) else line) for n, (y, line) in enumerate(_pairs)]


_lines4 = _changed(("Town", "", "", ""))[:5] + [(59, ("Shed with a very long name", "7", "8", ""))]
check("... not a second line with a capital that had room in the line above",
      joined(pitched_rows, *_lines4) == alone(_lines4), joined(pitched_rows, *_lines4))
_lines4 = _changed(("town", "", "", ""))[:5] + [(59, ("Shed with a very long name", "7", "8", ""))]
_got = joined(pitched_rows, *_lines4)
check("... but one with a small letter", len(_got) == 4, _got)
_lines4 = _changed(("Townspeople and others", "", "", ""))
_got = joined(pitched_rows, *_lines4)
check("... but one whose first word had none", len(_got) == 4, _got)
_lines4 = _changed(("", "", "", "9"))
check("... not a line with a column that the first line leaves empty",
      joined(pitched_rows, *_lines4) == alone(_lines4), joined(pitched_rows, *_lines4))
_lines4 = _changed(("town", "of old", "of new", ""))
check("... nor a line with a label and most of the other cells",
      joined(pitched_rows, *_lines4) == alone(_lines4), joined(pitched_rows, *_lines4))
_lines4 = [(0, ("Hall", "1", "2", "")), (13, ("House", "3", "4", "")), (23, ("the towns", "", "", "")), (39, ("Garden", "5", "6", "")),
           (52, ("Shed", "7", "8", "")), (62, ("the villages", "", "", "")), (78, ("Barn", "9", "9", "")), (91, ("Mill", "9", "8", ""))]
check("... nor a label further from the next row than the rows are: the heading of the rows after it",
      joined(pitched_rows, *_lines4) == alone(_lines4), joined(pitched_rows, *_lines4))

# ... in a table of texts, a second line has a label and other cells often
_texts4 = [(0, ("Hall of the", "Meetings of all", "Monday", "")), (10, ("old town", "readers and", "Tuesday", "with tea")),
           (23, ("House", "Lessons", "Friday", "no tea")), (36, ("Garden by the", "Walks for old", "Sunday", "with a")),
           (46, ("long wall", "and young", "Monday", "picnic")), (59, ("Shed", "Repairs", "Friday", "no tea"))]
_got = joined(pitched_rows, *_texts4)
check("a second line with a label and all cells belongs to the row when its texts go on",
      _got == [["Hall of the", "old town", "Meetings of all", "readers and", "Monday", "Tuesday", "with tea"], ["House", "Lessons", "Friday", "no tea"],
               ["Garden by the", "long wall", "Walks for old", "and young", "Sunday", "Monday", "with a", "picnic"],
               ["Shed", "Repairs", "Friday", "no tea"]], _got)
_lines4 = [(y, tuple(text[:1].upper() + text[1:] for text in line)) for y, line in _texts4]
check("... not when most of them start with a capital",
      joined(pitched_rows, *_lines4) == alone(_lines4), joined(pitched_rows, *_lines4))

_lines4 = [(y, line[:3] + (("(9%)",) if n in (1, 4) else ("",))) for n, (y, line) in enumerate(_texts4)]
check("... a number in brackets may stand in a column that the first line leaves empty",
      len(joined(pitched_rows, *_lines4)) == 4, joined(pitched_rows, *_lines4))
_lines4 = [(y, line[:3] + (("9",) if n in (1, 4) else ("",))) for n, (y, line) in enumerate(_texts4)]
check("... another number may not", joined(pitched_rows, *_lines4) == alone(_lines4), joined(pitched_rows, *_lines4))

# aligned_rows: all lines 10 apart, so only the places of the cells tell the rows
_LONG = ("readers of the town", "who came to the old", "house by the river", "and to the garden", "in the years after", "the great flood")


def cells_set(place, *sizes, starts=("Hall", "Many", "Some", "Most"), gaps={}):
    """(lines, rows) of a table of texts. sizes: how many lines each cell of a
    row has; place: "top" or "middle", where the cells stand; starts: their
    first words; gaps: points more above a row."""
    at, rows, y = {}, [], 0
    for n, size in enumerate(sizes):
        y += gaps.get(n, 0)
        # a cell of one line is a whole text: one that ends in "of the" would go on in the next row
        texts = [[start if lines == 1 else f"{start} of the" if k == 0 else _LONG[k % 6] for k in range(lines)] for start, lines in zip(starts, size)]
        for c, cell in enumerate(texts):
            above = 0 if place == "top" else 5 * (max(size) - len(cell))
            for k, text in enumerate(cell):
                at.setdefault(y + above + 10 * k, ["", "", "", ""])[c] = text
        rows.append([text for cell in texts for text in cell])
        y += 10 * max(size)
    return [(y, tuple(at[y])) for y in sorted(at)], rows


def aligned(lines):
    return joined(aligned_rows, *lines)


_SIZES = [(1, 4, 2, 3), (2, 3, 1, 2), (1, 2, 4, 1), (2, 4, 3, 1)]
_lines, _rows = cells_set("top", *_SIZES)
check("cells that start together, their lines as far apart as the rows: a text after an empty line starts a row",
      aligned(_lines) == _rows, aligned(_lines))
_lines, _rows = cells_set("middle", *_SIZES)
check("cells around the middle of their row: the lines that have one middle are a row", aligned(_lines) == _rows, aligned(_lines))
_lines, _rows = cells_set("top", (2, 2, 2, 2), *_SIZES)
check("two rows without an empty line between them cannot be told apart", aligned(_lines) == [
    [t for a, b in zip((_rows[0][:2], _rows[0][2:4], _rows[0][4:6], _rows[0][6:]), (_rows[1][:1], _rows[1][1:5], _rows[1][5:7], _rows[1][7:]))
     for t in a + b]] + _rows[2:], aligned(_lines))
_lines, _rows = cells_set("top", (2, 2, 2, 2), *_SIZES, gaps={1: 5})
check("... but not with a wider space between them", aligned(_lines) == _rows, aligned(_lines))
_lines, _rows = cells_set("top", *_SIZES[:2])
check("not in a table with few cells shorter than their row", aligned(_lines) == alone(_lines), aligned(_lines))
_lines, _rows = cells_set("top", *_SIZES)
_more = [(y, line[:3] + (str(y),)) for y, line in _lines]
check("... nor in one with many values", aligned(_more) == alone(_more), aligned(_more))
_more = [(y, ("",) + line[1:]) for y, line in _lines]
check("... nor in one whose rows have no label", aligned(_more) == alone(_more), aligned(_more))
_lines, _rows = cells_set("middle", *_SIZES, *_SIZES)
check("eight such rows", aligned(_lines) == _rows, aligned(_lines))
_moved = {}
for _y, _line in _lines:            # the third cell of four rows stands a line higher
    _up = 10 * any(_top <= _y < _top + 70 for _top in (0, 150))
    for _at, _texts in ((_y, _line[:2] + ("", _line[3])), (_y - _up, ("", "", _line[2], ""))):
        _moved[_at] = tuple(a or b for a, b in zip(_moved.get(_at, ("",) * 4), _texts))
_more = [(y, _moved[y]) for y in sorted(_moved) if any(_moved[y])]
check("... nor when several cells are not set like the others", aligned(_more) == alone(_more), aligned(_more))

_lines, _rows = cells_set("top", *_SIZES)
_more = [(1.4 * y, line) for y, line in _lines]
check("... nor when the lines are as far apart as rows are", aligned(_more) == alone(_more), aligned(_more))
_more = [(y, tuple(text.capitalize() for text in line)) for y, line in _lines]
check("... nor when most lines start with a capital", aligned(_more) == alone(_more), aligned(_more))
_lines, _rows = cells_set("middle", *_SIZES)
_got, _ = at_heights(*_lines)
check("a whole table with cells around the middle of their row",
      [" ".join(row).split() for row in _got] == [" ".join(row).split() for row in _rows], _got)
_lines, _rows = cells_set("top", *_SIZES)


def on_heights(*ends, over=()):
    """_lines as rows that end at the heights ends, with a cell over all columns under those in over."""
    out, start, down = [], 0, 0
    for end in ends:
        out.append([piece(t, x, 700 - y - down) for y, line in _lines if start <= y < end for t, (x, _) in zip(line, _cols4) if t])
        if end in over:
            out.append([dict(piece("Towns and villages by the lakes, one after the other", 50, 700 - end - down), right=390)])
            down += 10
        start = end
    return out


_got = aligned_rows(on_heights(*sorted({y + 10 for y, _ in _lines}), over=(40, 110)), _cols4, 8.0)
check("a cell over several columns is a row of its own", [len(row) for row in _got] == [10, 1, 8, 8, 1, 10], [len(row) for row in _got])
_two = on_heights(40, 70, 110, 150)
for _p in _two[0]:
    _p["text"] = _p["text"].capitalize()
_got = aligned_rows(_two, _cols4, 8.0)
check("rows found before are not cut where their cells start a new sentence", [len(row) for row in _got] == [10, 8, 8, 10], [len(row) for row in _got])
_got = aligned_rows(on_heights(70, 110, 150), _cols4, 8.0)
check("a table of three rows is left as it is", [len(row) for row in _got] == [18, 8, 10], [len(row) for row in _got])

# centred_rows: labels of two lines, 6 above and 6 below their values
_around = [(0, ("Hall", "1", "2", "3")), (12, ("House of", "", "", "")), (18, ("", "4", "5", "6")), (24, ("Old Town", "", "", "")),
           (36, ("Garden by", "", "", "")), (42, ("", "7", "8", "9")), (48, ("Long Wall", "", "", "")), (60, ("Shed", "1", "3", "5"))]
_got = joined(centred_rows, *_around)
check("two lines around the line of the other cells are one label",
      _got == [["Hall", "1", "2", "3"], ["House of", "Old Town", "4", "5", "6"], ["Garden by", "Long Wall", "7", "8", "9"],
               ["Shed", "1", "3", "5"]], _got)
_got = joined(centred_rows, *_around[:4], (36, ("Shed", "1", "3", "5")))
check("... not when there is only one such label", _got == alone(_around[:4]) + [["Shed", "1", "3", "5"]], _got)
_more = _around + [(72 + 24 * k, (f"Barn {k}", "", "", "")) for k in range(6)]
check("... nor when many lines do not fit", joined(centred_rows, *_more) == alone(_more), joined(centred_rows, *_more))
_more = _around + [(72 + 12 * k, ("", "1", "2", "3")) for k in range(6)]
check("... nor when many rows have no label", joined(centred_rows, *_more) == alone(_more), joined(centred_rows, *_more))
_more = [(0, ("", "Men", "aged", "")), (6, ("Sex", "", "", "")), (12, ("", "Women", "aged", "")),
         (24, ("", "Town", "small", "")), (30, ("Place", "", "", "")), (36, ("", "Village", "large", ""))]
check("... nor a label in the middle of two rows", joined(centred_rows, *_more) == alone(_more), joined(centred_rows, *_more))

# centred_labels: labels in the middle of two or three rows
_groups2 = [(0, ("", "Men", "21", "")), (6, ("Sex", "", "", "")), (12, ("", "Women", "22", "")),
            (24, ("", "Town", "23", "")), (30, ("Place", "", "", "")), (36, ("", "Village", "24", ""))]
_got = joined(centred_labels, *_groups2)
check("a label between two rows goes to the first and counts both",
      _got == ([["Sex", "Men", "21"], ["Women", "22"], ["Place", "Town", "23"], ["Village", "24"]], {"Sex": 2, "Place": 2}), _got)
_more = _groups2 + [(48 + 12 * k, ("", f"Year {k}", "25", "")) for k in range(3)]
_got = joined(centred_labels, *_more)
check("... not when many rows are left without a label", _got == (alone(_more), {}), _got)
_got = joined(centred_labels, *_groups2[:3], (24, ("", "Town", "23", "")), (54, ("Place", "", "", "")), (84, ("", "Village", "24", "")))
check("... nor rows much further from each other than the others are", _got[1].get("Place") is None, _got)

# names in the second column with values beside them
_names5 = [("Sex", "Men", "21", "0.31"), ("", "Women", "22", ""), ("Age", "Young", "23", "0.45"), ("", "Middle", "24", ""), ("", "Old", "25", "")]
_got, _ = at_heights(*[(9 * k, line) for k, line in enumerate(_names5)])
check("names in a later column, each with its value, are rows", _got == [list(line) for line in _names5], _got)
_texts = [("Sex", "Men who", "21", "0.31"), ("", "live here", "", ""), ("", "for long", "", ""), ("Age", "Young", "23", "0.45"),
          ("", "people of", "1990", ""), ("", "the town", "", "")]
_got, _ = at_heights(*[(9 * k, line) for k, line in enumerate(_texts)])
check("... not the lines of a text, few of them with a value",
      [row[1] for row in _got] == ["Men who live here for long", "Young people of the town"], _got)

_texts = [("Hall", "Men who", "old", "1990"), ("", "live here", "small", "1991"), ("", "for long", "", ""), ("House", "Women who", "new", "2003"),
          ("", "work here", "large", "2004"), ("", "by day", "", "")]
_got, _ = at_heights(*[(9 * k, line) for k, line in enumerate(_texts)])
check("... nor lines with more words than the name", [row[1] for row in _got] == ["Men who live here for long", "Women who work here by day"], _got)

_airy = [(0, ("1", "Old hall", "21", "31")), (12, ("2", "New hall", "22", "32")), (24, ("", "Hall of the", "", "")), (30, ("3", "", "23", "33")),
         (36, ("", "Town", "", "")), (48, ("4", "Far hall", "24", "34")), (60, ("", "Hall by the", "", "")), (66, ("5", "", "25", "35")),
         (72, ("", "River", "", "")), (84, ("6", "Low hall", "26", "36"))]
_got, _spans = at_heights(*_airy)
check("a name of two lines in a later column, around the line of its row, is one cell",
      _got == [["1", "Old hall", "21", "31"], ["2", "New hall", "22", "32"], ["3", "Hall of the Town", "23", "33"],
               ["4", "Far hall", "24", "34"], ["5", "Hall by the River", "25", "35"], ["6", "Low hall", "26", "36"]] and not _spans,
      (_got, _spans))

# The table seen as a whole: how many columns and rows it has
def placed(*items, rules=(), size=8.0):
    """Rows of a table: [(column, columns, text) of each cell], one list a
    row. items: (text, x, y)."""
    rows = {}
    for c in build([piece(text, x, y, size) for text, x, y in items], rules=list(rules)):
        if c["role"] != "note":
            rows.setdefault(c["row"], []).append((c["col"], c["col_span"], c["text"]))
    return [sorted(rows[k]) for k in sorted(rows)]


# a table of one row: each gap that nothing covers ends a column
_got = placed(("Men", 150, 700), ("Women", 250, 700), ("Weight (kg)", 50, 685), ("80.5", 150, 685), ("60.5", 250, 685), rules=[(696, 1.0)])
check("a table of one row: its label is a column of its own",
      _got == [[(2, 1, "Men"), (3, 1, "Women")], [(1, 1, "Weight (kg)"), (2, 1, "80.5"), (3, 1, "60.5")]], _got)
# 60 lines, two of them with a label: at most one piece may lie over a gap, and two do here
_long = [("Men", 200, 700), ("Women", 300, 700)] + [(f"{k}.5", x, 700 - 12 * k) for k in range(1, 61) for x in (200, 300)]
_got = placed(*_long, ("Hall", 50, 688), ("House", 50, 328), rules=[(696, 1.0)])
check("a column with two labels only is a column",
      _got[1] == [(1, 1, "Hall"), (2, 1, "1.5"), (3, 1, "1.5")] and _got[2] == [(2, 1, "2.5"), (3, 1, "2.5")], _got[:3])

# the fullest lines show the columns, long texts in the others lie over them
def full_lines(n_full, n_long, right=lambda k: "yes", x=lambda k: 300):
    """n_full lines of four pieces; n_long lines whose label runs into the second column."""
    items = [("Name", 50, 700), ("Kind", 170, 700), ("Read", 400, 700)]
    for k in range(n_full):
        items += [(f"Hall {k}", 50, 688 - 12 * k), ("wood", 170, 688 - 12 * k), (right(k), x(k), 688 - 12 * k), (f"{k}.5", 400, 688 - 12 * k)]
    for k in range(n_full, n_full + n_long):
        items += [(f"A hall by the river with many rooms {k}", 50, 688 - 12 * k), (f"{k}.5", 400, 688 - 12 * k)]
    return placed(*items, rules=[(696, 1.0)])


_got = full_lines(4, 12)
check("the lines with the most texts show the columns that long labels hide",
      _got[1] == [(1, 1, "Hall 0"), (2, 1, "wood"), (3, 1, "yes"), (4, 1, "0.5")], _got[:3])
_got = full_lines(2, 12)
check("... not two lines", _got[1] != [(1, 1, "Hall 0"), (2, 1, "wood"), (3, 1, "yes"), (4, 1, "0.5")], _got[:3])
_stat = [("Name", 50, 700), ("Test", 200, 700)]
for k in range(4):
    _stat += [(f"Hall {k}", 50, 688 - 12 * k), ("t", 200, 688 - 12 * k), (f"= {k}.75", 215, 688 - 12 * k)]
for k in range(4, 12):
    _stat += [(f"Hall {k}", 50, 688 - 12 * k), ("not tested here", 200, 688 - 12 * k)]
_got = placed(*_stat, rules=[(696, 1.0)])
check("... nor pieces that go on with the text before them", [len(row) for row in _got] == [2] * 13 and _got[1][1][2] == "t = 0.75", _got[:3])

from table_columns import whole_lines  # noqa: E402
_line = lambda *xs, y=0: [piece("word", x, y) for x in xs]
_old = [(50, 66), (100, 320)]
check("places of a line that share a left end are columns",
      whole_lines(_old, [_line(50, 100, 200, 304)] * 3 + [_line(50, 100)] * 9, 8) == [(50, 66), (100, 116), (200, 216), (304, 320)],
      whole_lines(_old, [_line(50, 100, 200, 304)] * 3 + [_line(50, 100)] * 9, 8))
_loose_lines = [_line(50, 100, x, 304) for x in (160, 200, 240)]
check("... not places without a common end or middle", whole_lines(_old, _loose_lines + [_line(50, 100)] * 9, 8) == _old,
      whole_lines(_old, _loose_lines + [_line(50, 100)] * 9, 8))
_across = [[piece("word", 50, 0), piece("a long text over three places of the line", 100, 0)]] * 3
check("... nor with as many texts over a gap as there are such lines",
      whole_lines(_old, [_line(50, 100, 200, 304)] * 3 + _across, 8) == _old, whole_lines(_old, [_line(50, 100, 200, 304)] * 3 + _across, 8))

# rows by the values: the lines of a label are as far from each other as the rows are
from table_rows import even_lines, whole_rows, whole_values  # noqa: E402
_cols3 = [(50, 120), (200, 230), (300, 330)]


def by_values(*rows, cols=_cols3):
    """rows: each [(text, x, y)]; the texts of each row after whole_rows."""
    out = whole_rows([[piece(text, x, y) for text, x, y in row] for row in rows], cols, 8)
    return [[p["text"] for p in row] for row in out]


_tall = [("Hall", 50, 700), ("House", 50, 690), ("Barn", 50, 680), ("1.5", 200, 700), ("2.5", 200, 690), ("3.5", 200, 680)]
_next = [("Mill", 50, 670), ("4.5", 200, 670)]
check("one column with a value at even distances over the whole table: each is a row",
      by_values(_tall, _next) == [["Hall", "1.5"], ["House", "2.5"], ["Barn", "3.5"], ["Mill", "4.5"]], by_values(_tall, _next))
_uneven = [("1.5", 200, 700), ("2.5", 200, 690), ("3.5", 200, 664)], [("4.5", 200, 652)], [("5.5", 200, 633)]
check("... not at uneven distances", len(by_values(*_uneven)) == 3, by_values(*_uneven))
_wordy = [("a hall of", 50, 700 - 10 * k) for k in range(8)] + [("1.5", 200, 700), ("2.5", 200, 690)], [("3.5", 200, 620)], [("4.5", 200, 610)], [("5.5", 200, 600)]
check("... nor when most lines have no value", len(by_values(*_wordy)) == 4, by_values(*_wordy))
_pair = [(text, x, y) for y, a, b in ((700, "1.5", "6.5"), (690, "2.5", "7.5"), (664, "3.5", "8.5")) for text, x in ((a, 200), (b, 300))]
_rest = [("4.5", 200, 652), ("9.5", 300, 652)]
_got = placed(("Word", 45, 700), ("Case", 95, 700), ("Near", 202, 700), ("Read", 265, 700), ("Far", 305, 700), ("Read", 370, 700),
              *[(text, x, 684 - 11 * k) for k, line in enumerate([
                  ("One", "Naming", "you", "1,108", "yours", "28"), ("", "After words", "to", "571", "", ""),
                  ("", "Object", "thee", "3,314", "him/her", "*"), ("Many", "Naming", "all", "87", "alls", "1"),
                  ("", "Object", "them", "196", "theirs", "*"), ("Total", "", "", "5,276", "", "29")])
                for text, x in zip(line, (45, 95, 202, 265, 305, 370)) if text], rules=[(695, 1.0)])
check("a table with labels in some rows only, by its one column of numbers",
      [[text for _, _, text in row] for row in _got[1:]] == [
          ["One", "Naming", "you", "1,108", "yours", "28"], ["After words", "to", "571"], ["Object", "thee", "3,314", "him/her", "*"],
          ["Many", "Naming", "all", "87", "alls", "1"], ["Object", "them", "196", "theirs", "*"], ["Total", "5,276", "29"]], _got)
check("two columns with a value in the same lines divide a row at any distance",
      by_values(_pair, _rest) == [["1.5", "6.5"], ["2.5", "7.5"], ["3.5", "8.5"], ["4.5", "9.5"]], by_values(_pair, _rest))
_got = [whole_values([piece(a, 200, 700), piece(b, 200, 690)], _cols3) for a, b in
        (("1.5", "2.5"), ("0.72\u2013", "0.81"), ("73.5", "\u00b15.2"), ("73.5 \u00b1", "5.2"), ("none", "2.5"))]
check("values cut at the end of the line, and their rest, are no whole values",
      _got == [[(2, 704.0), (2, 694.0)], [], [], [], [(2, 694.0)]], _got)
check("even distances: also with a line left out, not with three heights in all",
      [even_lines(ys, 8) for ys in ((50, 40, 30, 10), (50, 40, 30), (50, 41, 22, 10))] == [True, False, False],
      [even_lines(ys, 8) for ys in ((50, 40, 30, 10), (50, 40, 30), (50, 41, 22, 10))])

# Where the header ends, and what a heading stands over
_body3 = [(text, x, 676 - 12 * k) for k in range(4) for text, x in ((f"Hall {k}", 50), (f"{k}.5", 150), (f"{k}.7", 250), (f"{k}.9", 350))]


def under_heads(*second, first=(("Men", 200, 700),), rules=((696, 1.0),)):
    """Number of header rows of a table with the headings first, then second."""
    cells = build([piece(text, x, y) for text, x, y in (*first, *second, *_body3)], rules=list(rules))
    return len({c["row"] for c in cells if c["role"] == "header"})


_got = placed(("Men", 200, 700), ("Name", 50, 688), ("Mean", 150, 688), ("95%", 250, 692), ("CI", 250, 684), ("Range", 350, 688),
              *[(text, x, y - 4) for text, x, y in _body3], rules=[(696, 0.5, 150, 370)])
check("a row of headings in which one has two lines (\"95%\" over \"CI\") is a header row, under the rule of the heading over it",
      _got[0] == [(2, 3, "Men")] and [text for _, _, text in _got[1]] == ["Name", "Mean", "95% CI", "Range"], _got[:3])
check("\"No (n = 41)\" is a heading, not an answer",
      under_heads(("Yes (n = 44)", 150, 688), ("No (n = 41)", 250, 688), ("All", 350, 688)) == 2,
      under_heads(("Yes (n = 44)", 150, 688), ("No (n = 41)", 250, 688), ("All", 350, 688)))
check("... \"No (41)\" is an answer", under_heads(("Yes (44)", 150, 688), ("No (41)", 250, 688), ("All", 350, 688)) == 1,
      under_heads(("Yes (44)", 150, 688), ("No (41)", 250, 688), ("All", 350, 688)))
_doses = (("Name", 50, 688), ("Dose 1", 150, 688), ("Dose 2", 250, 688), ("Dose 3", 350, 688))
check("names with a number are headings while most columns have none", under_heads(*_doses) == 2, under_heads(*_doses))
_named2 = (("First", 150, 700), ("Second", 250, 700))
check("... not under a header that names most columns", under_heads(*_doses, first=_named2) == 1, under_heads(*_doses, first=_named2))

_cases = [("Case", 50, 700), ("Size", 150, 700), ("Depth", 250, 700)]
_cases += [(text, x, 688 - 12 * k) for k in range(4) for text, x in ((f"Case {k + 1}", 50), (f"{k}.5", 150), (f"{k}.7", 250))]
_got = [(c["role"], c["text"]) for c in build([piece(*item) for item in _cases], rules=[(686, 1.0)]) if c["col"] == 1]
check("\"Case 1\" over the rule, with \"Case 2\" under it, is a row and no heading",
      _got == [("header", "Case")] + [("body", f"Case {k}") for k in (1, 2, 3, 4)], _got)

_even_body = [(text, x, 676 - 12 * k) for k in range(4) for text, x in
              ((f"Hall {k}", 50), (f"{k}.1", 150), (f"{k}.2", 200), (f"{k}.3", 250), (f"{k}.4", 300), (f"{k}.5", 350))]
_got = placed(("Name", 50, 688), ("Weights of the men", 145, 688), *_even_body, rules=[(684, 1.0)])
check("a heading over some columns also stands over those right of it without a name",
      _got[0] == [(1, 1, "Name"), (2, 5, "Weights of the men")], _got[0])
_got = placed(("Name", 50, 688), ("Weights of the men", 145, 688), ("Age", 350, 688), *_even_body, rules=[(684, 1.0)])
check("... up to the next one with a name", _got[0] == [(1, 1, "Name"), (2, 4, "Weights of the men"), (6, 1, "Age")], _got[0])
_got = placed(("Name", 50, 688), ("Men", 150, 688), ("Age", 350, 688), *_even_body, rules=[(684, 1.0)])
check("... not a heading over one column", _got[0] == [(1, 1, "Name"), (2, 1, "Men"), (6, 1, "Age")], _got[0])

_six = [(text, x, 676 - 12 * k) for k in range(4) for text, x in
        ((f"Hall {k}", 50), (f"{k}.1", 120), (f"{k}.2", 170), (f"Mill {k}", 250), (f"{k}.4", 320), (f"{k}.5", 370))]
_subs = [(text, x, 688) for text, x in (("Name", 50), ("Rank", 120), ("Read", 170), ("Name", 250), ("Rank", 320), ("Read", 370))]
_got = placed(("Halls", 165, 702), ("Mills", 365, 702), *_subs, *_six,
              rules=[(698, 0.4, 50, 190), (698, 0.4, 250, 390), (684, 1.0, 50, 390)])
check("two short rules side by side: also the first heading stands over the columns of its rule",
      _got[0] == [(1, 3, "Halls"), (4, 3, "Mills")], _got[0])


# What lies outside the table on the page
def table_page(*above, caption="Table 1. Readers of the towns", y=700, below=(), rest=(), cells=()):
    """(floats, sentences) of a paper with a table of five rows on page
    2. above: items before the caption's in the file, rest: after the
    caption's, below: after the rows."""
    rows = [("Town", "Readers", "Books")] + [(name, f"{k}1", f"{k}2") for k, name in enumerate(_towns, 1)]
    items = [("text", 72, y, 10, caption), *rest]
    items += [("text", x, y - 20 - 12 * k, 8, text) for k, row in enumerate(rows) for x, text in zip((72, 172, 272), row)]
    page = [*above, *items, *cells, *below, *_prose]
    with tempfile.TemporaryDirectory() as tmp:
        make_layout_pdf(Path(tmp) / "t.pdf", [PROSE, page, PROSE])
        found = read_pages_and_floats(Path(tmp) / "t.pdf", None)[1]
        text = " ".join(r["sentence"] for r in extract_sentences(Path(tmp) / "t.pdf"))
    return [f for f in found if f["kind"] == "table"], text


def firsts(fl, role=("header", "body")):
    return [c["text"] for c in fl["cells"] if c["col"] == 1 and c["role"] in role]


_got, _text = table_page(rest=[("text", 72, 770, 8, "Smith and Jones 917")])
check("a running head after the caption in the file is no row, and no sentence",
      firsts(_got[0]) == ["Town", *_towns] and "Smith and Jones" not in _text, (_got, _text[:200]))
_got, _text = table_page(rest=[("text", 72, 740, 10, "The hall was open to all people of the town.")])
check("a line of the text above the caption goes back to the text",
      firsts(_got[0]) == ["Town", *_towns] and "The hall was open to all people of the town." in _text, (_got, _text[:200]))
_first_table = [("text", 72, 770, 10, "Table 1. Books of the halls")] + [
    ("text", x, 752 - 12 * k, 8, text) for k in range(4) for x, text in ((72, f"Hall {k}"), (172, f"{k}5"), (272, f"{k}6"))]
_got, _ = table_page(*_first_table, caption="Table 2. Readers of the towns", y=680,
                     rest=[("text", 72, 704, 8, "Note. The halls were open to all.")])
check("a note of the table above, after the caption in the file, goes to that table",
      [firsts(f) for f in _got] == [[f"Hall {k}" for k in range(4)], ["Town", *_towns]]
      and [[c["text"] for c in f["cells"] if c["role"] == "note"] for f in _got] == [["Note. The halls were open to all."], []], _got)
_got, _ = table_page(caption="Table 1. Readers of the towns", rest=[("text", 214, 704, 10, "(mean).")])
check("the end of a line of the caption, set as a line of its own, belongs to it",
      _got[0]["caption"] == "Table 1. Readers of the towns (mean)." and firsts(_got[0]) == ["Town", *_towns], _got)
from pdf_tables import is_copy, lines_by_place, words_in_any_order  # noqa: E402


def by_place(*extra, body=10.0):
    """(texts of the table, its caption, texts given back) for a caption at
    50 to 185, 690 to 700, with three rows and the extra lines (text, left, top, size)."""
    lines = [text_line("Table 1 Readers in the town", 50, 700, 10)]
    lines += [text_line(f"Hall {k}", 50, 690 - 12 * k, 8) for k in (1, 2, 3)] + [text_line(*x) for x in extra]
    table = dict(at=0, end=1, table_lines=lines[1:], label=lines[0].text, caption=lines[0].text, top=700, bottom=690)
    head = text_line("A heading at the top", 50, 760, 12)
    taken = set(range(len(lines)))
    lines_by_place(lines + [head], lines + [head], [table], taken, body)
    return [ln.text for ln in table["table_lines"]], table["caption"], [lines[k].text for k in range(len(lines)) if k not in taken]


_rows3, _name3 = ["Hall 1", "Hall 2", "Hall 3"], "Table 1 Readers in the town"
_end = text_line(_name3, 50, 700, 10).right
_got = by_place(("(mean)", _end + 5, 700, 10))
check("a text right beside the caption's line ends it", _got == (_rows3, _name3 + " (mean)", []), _got)
_got = by_place(("(mean)", _end + 60, 700, 10))
check("... not one further to the right", _got == (_rows3 + ["(mean)"], _name3, []), _got)
_got = by_place(("a small line of the text", 50, 740, 8))
check("a small line above the caption, not the highest of the page, goes back to the text",
      _got == (_rows3, _name3, ["a small line of the text"]), _got)
_got = by_place(("a small line of the text", 50, 780, 8))
check("... the highest one is a running head", _got == (_rows3, _name3, []), _got)
_got = by_place(*[(f"Mill {k}", 50, 800 - 12 * k, 8) for k in range(4)])
check("... none when more lines lie above the caption than under it: the table is above it",
      _got == (_rows3 + [f"Mill {k}" for k in range(4)], _name3, []), _got)

_got, _ = table_page(below=[("text", 72, 606, 8, "BMI, body mass index; all the people.")])
check("a list of abbreviations under the table is a note",
      firsts(_got[0]) == ["Town", *_towns] and firsts(_got[0], ("note",)) == ["BMI, body mass index; all the people."], _got)
_got, _ = table_page(below=[("text", 72, 608, 8, "BMI, body mass"), ("text", 172, 608, 8, "61"), ("text", 272, 608, 8, "62")])
check("... not a row that starts like one", firsts(_got[0]) == ["Town", *_towns, "BMI, body mass"], _got)
_got, _ = table_page(below=[("text", 72, 608, 8, "(Continued)")])
check("\"(Continued)\" is no row of the table", [c["text"] for c in _got[0]["cells"] if c["col"] == 1] == ["Town", *_towns], _got)
_got, _ = table_page(below=[("text", 72, 608, 8, "Lake"), ("text", 172, 608, 8, "Continued"), ("text", 272, 608, 8, "62")])
check("... but a cell of it", [c["text"] for c in _got[0]["cells"]][-3:] == ["Lake", "Continued", "62"], _got)

from pdf_tables import table_cells  # noqa: E402
_rows5 = [text_line(text, x, 700 - 12 * k, 8) for k in range(6) for text, x in ((f"Hall {k}", 50), (f"{k}.5", 200))]


def noted(*extra):
    return [ln.text for ln in split_notes(_rows5 + [text_line(text, x, y, 8) for text, x, y in extra], [])[1]]


_note = "BMI, body mass index of all"
_got = noted((_note, 50, 628)), noted((_note, 50, 628), ("a longer word", 200, 628)), noted((_note, 120, 628))
check("a note by its words: alone in its line, at the left edge of the table", _got == ([_note], [], []), _got)
_got = noted((_note, 50, 628), ("a longer word", 200, 628), ("Note. All halls were asked.", 50, 612), ("The halls were open to all.", 50, 602))
check("... not the row above the notes that starts like one", _got == ["Note. All halls were asked.", "The halls were open to all."], _got)
_got = noted(("a", 50, 624), (_note, 56, 621))
check("... with its mark, set as a line of its own over it", _got == ["a", _note], _got)
_own = "https://doi.org/10.1234/journal.0001.t002"
_got = noted((_own, 50, 628))
check("the DOI of the table under it is a note", _got == [_own], _got)
_got = noted((_own, 50, 628), ("The halls were open to all.", 50, 616))
check("... and what follows it", _got == [_own, "The halls were open to all."], _got)
_got = noted((_note, 50, 640), (_own, 50, 628))
check("... and the note over it", _got == [_note, _own], _got)


def ruled_doi(rules, *extra):
    """The notes of three rows of two lines each, extra lines (text, top)
    and the table's DOI at 610, with lines across the table at rules."""
    rows = [text_line(text, 50, y, 8) for text, y in (
        ("Town People", 712), ("North many people of", 696), ("the old town", 687), ("South few people of", 671), ("the new town", 662))]
    return [ln.text for ln in split_notes(rows + [text_line(text, 50, y, 8) for text, y in extra] + [text_line(_own, 50, 610, 8)],
                                          [(48, y, 300) for y in rules])[1]]


_last = ("All of them live", 646), ("in the two towns", 637)
_got = ruled_doi((715, 700, 675, 650, 625), *_last)
check("... with a line under each row, the last row is no note", _got == [_own], _got)
_got = ruled_doi((715, 700, 650, 625), *_last)
check("... with lines at the top, under the headings and at the end, the lines under the last one but one are notes",
      _got == [text for text, _ in _last] + [_own], _got)
_got = ruled_doi((715, 700, 687, 675, 650), *_last)
check("... the lines under the last of many lines are notes", _got == [text for text, _ in _last] + [_own], _got)
_got = ruled_doi((715, 700, 687, 675, 662, 650, 636, 600), *_last)
check("... the DOI under single lines with a line under each, itself with one, is a note", _got == [_own], _got)
_got = [noted((text, 50, 628)) for text in ("https://doi.org/10.1234/journal.0001", "Halls https://doi.org/10.1234/journal.0001.t002")]
check("... not another DOI, nor one after a row's name", _got == [[], []], _got)
_got = [[c["text"] for c in table_cells(_rows5 + [text_line(text, x, 628, 8) for text, x in extra], []) if c["row"] > 6]
        for extra in ((("Continued", 200),), (("Lake", 50), ("Continued", 200)))]
check("a line \"Continued\" is left out, a cell \"Continued\" is kept", _got == [[], ["Lake", "Continued"]], _got)


# a note tagged as a row of the table
from pdf_tags import NOTE_START, cells_from_tags  # noqa: E402


def tagged_rows(*texts, apart=0):
    """Cells of a tagged table: its rows, each a list of the texts of the
    cells; the first rows (apart) are tagged as a table of their own."""
    lines, tables, marks = [], [[], []], 0
    for r, row in enumerate(texts, 1):
        for c, text in enumerate(row, 1):
            ln = text_line(text, 50 + 100 * (c - 1), 700 - 12 * r, 8)
            ln.chars = [(*ch[:5], marks) for ch in ln.chars]
            lines.append(ln)
            tables[r > apart].append(dict(row=r, col=c, row_span=1, col_span=1, head=r == 1, th=r == 1, mcids={marks}))
            marks += 1
    return [(c["role"], c["text"]) for c in cells_from_tags(lines, [cells for cells in tables if cells], list(range(marks)))]


_tagged_table = (["Town", "Read"], ["North", "11"], ["South", "12"])
_got = tagged_rows(*_tagged_table, ["CI: confidence interval of the mean."], ["All the towns were asked."])
check("a note tagged as a row, and what follows it, are notes",
      _got[-3:] == [("body", "12"), ("note", "CI: confidence interval of the mean."), ("note", "All the towns were asked.")], _got)
_got = tagged_rows(*_tagged_table, ["All the towns were asked."])
check("... not a last row of one cell that does not start like a note", _got[-1] == ("body", "All the towns were asked."), _got)
_many = [[f"Hall by the river {k}", f"{k}1"] for k in range(12)]
_got = tagged_rows(["Town", "Read"], ["All", "Now"], *_many, apart=2)
check("headings tagged as a table of their own: the table with the most letters gives the cells",
      [text for role, text in _got if role != "note"][-24:] == [text for row in _many for text in row], _got[:6])
_notes = ("Note. All", "Abbreviations: CI", "Values are means", "* p < 0.05 for the men", "* The towns were asked", "CI, confidence interval", "BMI: body mass index",
          "Models adjusted for age", "P values were", "Source: the town")
_cells = ("Noted by all", "North, South", "Value", "p value", "*", "Age, years", "BMI, kg", "Model 1", "Data", "Sources", "Total")
check("how a note starts", [bool(NOTE_START.match(text)) for text in _notes + _cells] == [True] * len(_notes) + [False] * len(_cells),
      [text for text in _notes + _cells if NOTE_START.match(text)])

from pdf_tags import MARKED_NOTE  # noqa: E402
_notes = ("a Data were", "a, b These", "a b c These", "* Data", "*1 Asked", "\u2020Halls", "\ufffd People", "\ufffdPeople")
_cells = ("a hall", "A Hall", "o People", "mHealth", "aHall", "b. Halls", "1 Hall", "a HIV", "*", "*12 Halls", "ab Halls")
check("... with a mark before a sentence", [text for text in _notes + _cells if MARKED_NOTE.match(text)] == list(_notes),
      [text for text in _notes + _cells if MARKED_NOTE.match(text)])
_got = tagged_rows(*_tagged_table, ["a Data were read twice."])
check("... in a tagged table too", _got[-1] == ("note", "a Data were read twice."), _got)


def raised_note(mark, text, *, up=3, size=5, own_line=False, left=50):
    """The notes under a table whose last line starts with a small mark,
    up points higher than the letters after it, or with it as a line of its own."""
    small, line = text_line(mark, left, 620 + up + size, size), text_line(text, left + 3, 628, 8)
    lines = [small, line] if own_line else [Line([*small.chars, *line.chars])]
    return [ln.text for ln in split_notes(_rows5 + lines, [])[1]]


_got = [raised_note(*what) for what in (("1", "Halls were read twice."), ("a", "HIV was not asked."), ("b", "One of the halls was read."))]
check("a line under the table with a raised mark is a note",
      _got == [["1Halls were read twice."], ["aHIV was not asked."], ["bOne of the halls was read."]], _got)
_got = [raised_note(*what, own_line=True) for what in (("1", "Halls were read twice."), ("a", "Halls were read twice."))]
check("... also with the mark as a line of its own", _got == [["1", "Halls were read twice."], ["a", "Halls were read twice."]], _got)
_got = [raised_note("m", "Health in all of the halls"), raised_note("1", "Halls were read twice.", up=0),
        raised_note("a", "Halls were read twice.", up=0), raised_note("1", "of the halls was read."),
        raised_note("1", "Halls were read twice.", up=0, own_line=True), raised_note("1", "Halls were read twice.", left=120)]
check("... not another letter, one that is not raised, one before a small letter, nor one away from the left edge", _got == [[]] * 6, _got)
_got = noted(("\u2020", 50, 630), ("Halls of the town", 56, 628))
check("... a sign as a line of its own needs not be raised", _got == ["\u2020", "Halls of the town"], _got)
_got = noted(("* Halls of the town", 120, 632), ("and the river", 50, 626))
check("... a longer line beside it is no mark", _got == [], _got)
_got = noted(("a", 50, 640), ("Halls of the town", 50, 628))
check("... nor is a short row over it", _got == [], _got)

# December 2026: where a table ends. The lines between its rules
from pdf_tables import are_cells, lines_between_rules, under_columns  # noqa: E402

_wide = "The halls of the town were open to all people in the week"      # a line of running text


def between(*rows, rules=(), own=1, step=12, others=(), taken=(), xs=(50, 200, 300), cap="Table 1 Readers in the town", number=False, again=None):
    """Texts of the table after lines_between_rules: a caption at 690 to
    700, rows of texts (step apart, the first at 688, at xs), of which the
    table had the first own lines. rules: (left, y, right). others: lines
    of another table. number: a bare number is a repeated text. again: which
    texts are repeated ones."""
    lines = [text_line(cap, 50, 700, 10)]
    count = 1
    for k, row in enumerate(rows):
        lines += [text_line(text, x, 688 - step * k, 10) for x, text in zip(xs, row) if text]
        count = len(lines) if k + 1 == own else count
    table = dict(at=0, end=1, table_lines=lines[1:count], label=cap, caption=cap, top=700, bottom=690, left=50, right=185)
    held = set(range(count))
    tables = [table]
    if others:
        tables.append(dict(at=0, end=0, own_side=True, table_lines=[lines[k] for k in others]))
        held |= set(others)
    lines_between_rules(lines, lines, tables, held, 10.0, again or (lambda text: number and text.isdigit()), list(rules))
    return [ln.text for ln in table["table_lines"]]


def flat(*rows):
    return [text for row in rows for text in row if text]


_head = ("Town", "Readers", "Books")
_rows = [(name, f"{k}1", f"{k}2") for k, name in enumerate(_towns, 1)]
_rules = [(50, 689, 400), (50, 677, 400), (50, 616, 400)]       # over and under the heading, under the rows
check("the rows between the rules of a table are its rows", between(_head, *_rows, rules=_rules) == flat(_head, *_rows),
      between(_head, *_rows, rules=_rules))
check("... to the last rule with the same ends, not to a longer one",
      between(_head, *_rows, rules=_rules[:2] + [(50, 640, 400), (30, 616, 500)]) == flat(_head, *_rows[:3]),
      between(_head, *_rows, rules=_rules[:2] + [(50, 640, 400), (30, 616, 500)]))
check("... without rules nothing is added", between(_head, *_rows) == flat(_head), between(_head, *_rows))
check("... nor with a rule that does not reach over the table's first lines",
      between(_head, *_rows, rules=[(200, y, 400) for _, y, _ in _rules]) == flat(_head))
_text = [(_wide,)] * 6
check("... running text between two rules ends the table",
      between(_head, *_rows[:2], *_text, rules=[(50, 677, 400), (50, 653, 400), (50, 580, 400)]) == flat(_head, *_rows[:2]))
_groups3 = [(_wide,), _rows[0], _rows[1]]
check("... a whole line between two rules is a heading of the rows under them",
      between(_head, *_groups3, rules=[(50, 677, 400), (50, 665, 400), (50, 640, 400)]) == flat(_head, *_groups3))
check("... but not when nothing follows", between(_head, _rows[0], (_wide,), rules=[(50, 677, 400), (50, 665, 400), (50, 653, 400)])
      == flat(_head, _rows[0]))
check("... another caption ends the table",
      between(_head, _rows[0], (), ("Table 2 Books in the town",), *_rows[1:], *_rows[1:], rules=[(50, 677, 400), (50, 665, 400), (50, 550, 400)])
      == flat(_head, _rows[0]))
check("... and a line of another table", between(_head, *_rows, rules=_rules, others=[8]) == flat(_head),
      between(_head, *_rows, rules=_rules, others=[8]))
check("... and a wide empty space between two rules",
      between(_head, _rows[0], (), (), (), (), _rows[1], rules=[(50, 677, 400), (50, 665, 400), (50, 624, 400), (50, 600, 400)])
      == flat(_head, _rows[0]))
check("... a narrow one does not",
      between(_head, _rows[0], (), _rows[1], rules=[(50, 677, 400), (50, 665, 400), (50, 653, 400), (50, 638, 400)])
      == flat(_head, _rows[0], _rows[1]))
check("... a line of signs only is no row", between(_head, _rows[0], ("....", "...."), _rows[1], rules=_rules)
      == flat(_head, _rows[0], _rows[1]))
check("... nor a line beside the rules", between(_head, (*_rows[0], "Now"), _rows[1], rules=_rules, xs=(50, 200, 300, 450))
      == flat(_head, _rows[0], _rows[1]))
check("... a number alone is a cell, though numbers repeat at the edges of the pages",
      between(_head, *_rows, rules=_rules[:2] + [(50, 629, 400)], number=True) == flat(_head, *_rows[:4]),
      between(_head, *_rows, rules=_rules[:2] + [(50, 629, 400)], number=True))
_got = between(_head, _rows[0], ("77",), _rows[1], rules=_rules[:2] + [(50, 665, 400), (50, 653, 400), (50, 641, 400)], number=True)
check("... also when it is alone between two rules", _got == flat(_head, _rows[0], ("77",), _rows[1]), _got)
_again = lambda text: text in ("North", "11", "12", "Town Reading 7")  # noqa: E731
_got = between(_head, *_rows, rules=_rules, again=_again)
check("a row that stands in several tables is a row, though repeated lines are running heads",
      _got == flat(_head, *_rows), _got)
_got = between(_head, *_rows[1:3], ("Town Reading 7",), _rows[3], again=_again,
               rules=_rules[:2] + [(50, 653, 400), (50, 641, 400), (50, 629, 400)])
check("... a running head alone between two rules is none", _got == flat(_head, *_rows[1:4]), _got)
_said = ["Open to all people of the", "town and of the villages", "around it in every week", "of the year but for two"]
_two = [_head[:2]] + [(name, text) for name, text in zip(_towns, _said)] + [("", text) for text in _said]
_long = lambda rows, xs=(50, 200): between(*rows, xs=xs, rules=[(50, 677, 400), (50, 580, 400)])  # noqa: E731
_got = _long([row if row[0] else ("", row[1]) for row in _two])
check("whole lines that start under the headings of two columns are rows", _got == flat(*_two), _got)
_got = _long(_two[:1] + [("", text) for text in _said + _said])
check("... not when all start under one of them", _got == flat(_two[0]), _got)
_columns = [text_line("Town Readers", 50, 700, 10, (1,))]        # two cells, at 50 and at 110
_starts = lambda *lefts: under_columns([text_line(_wide, x, 688 - 12 * k, 10) for k, x in enumerate(lefts)], _columns)  # noqa: E731
_got = [_starts(50, 110, 110, 110, 80), _starts(50, 110, 110, 80, 80)]
check("... four of five must start there, not three", _got == [True, False], _got)
_got = [_starts(52, 108, 112), _starts(54, 106, 114)]
check("... 2 points off are there, 4 points are not", _got == [True, False], _got)
_got = [_starts(50, 110, 110), _starts(110, 110, 110), _starts(50, 50, 50)]
check("... at two cells of the row, not at one alone", _got == [True, False, False], _got)
_sized = lambda rows, size: [text_line(text, x, 688 - 12 * k, size) for k, row in enumerate(rows)  # noqa: E731
                             for x, text in zip((50, 110), row) if text]
_got = [under_columns(_sized(_two[1:], size), [text_line("Town Readers", 50, 700, 10, (1,)), *_sized(_two[1:3], 10)])
        for size in (10, 12)]
check("... nor in larger letters than the table's: the running text", _got == [True, False], _got)
_all = [_head, *[(_wide,)] * 7, *_rows[:2]]
_got = between(*_all, rules=[(50, 677, 400), (50, 641, 400), (50, 593, 400), (50, 569, 400)])     # three, four, and the rows
check("a few whole lines in each of several rows between rules are the table's", _got == flat(*_all), _got)
_all = [_head] + [(_wide,)] * 6 + [_rows[0]]
_got = between(*_all, rules=[(50, 677, 400), (50, 605, 400), (50, 593, 400)])
check("... six between two rules are running text", _got == flat(_head), _got)


def held_twice(shift):
    """Texts of a table whose heading the page has again, shift points to
    the right, with a row under it that the table has not."""
    lines = [text_line("Table 1 Readers in the town", 50, 700, 10), text_line("Town", 50, 688, 10),
             text_line("Town", 50 + shift, 687, 10), text_line("North", 50, 676, 10), text_line("11", 200, 676, 10)]
    table = dict(at=0, end=1, table_lines=lines[1:2], top=700, bottom=690, left=50, right=185)
    lines_between_rules(lines, lines, [table], {0, 1}, 10.0, lambda text: False, [(50, 660, 400)])
    return [ln.text for ln in table["table_lines"]]


check("... a page that holds the table twice: the table stays as it is",
      [held_twice(2), held_twice(120)] == [["Town"], ["Town", "Town", "North", "11"]], [held_twice(2), held_twice(120)])


def cells_at(*lines):
    """are_cells for lines of (text, left, row[, gaps])."""
    return are_cells([text_line(text, x, 700 - 12 * row, 10, *more) for text, x, row, *more in lines])


check("lines are cells: beside a short text, a line in pieces, numbers",
      [cells_at((_wide, 50, 0), ("Yes", 400, 0)), cells_at((_wide, 50, 0, (3,))), cells_at(("Age 54 12 61", 50, 0))] == [True] * 3)
check("... not running text, alone or in two columns", [
    cells_at((_wide, 50, 0)), cells_at(*[(_wide, x, row) for row in range(3) for x in (50, 400)])] == [False, False])
check("... two long texts side by side are, when one of them is cut",
      cells_at((_wide, 50, 0), ("South of the river and all of the hills", 400, 0, (4,))))
check("... six lines of text in a row are text, whatever stands with them; five may be a cell",
      [cells_at(*[(_wide, 50, row) for row in range(n)], *[(_wide, 50, 6 + row, (3,)) for row in range(20)]) for n in (5, 6)]
      == [True, False])
check("... with less than half of the letters in cells", not cells_at((_wide, 50, 0), (_wide, 50, 1), (_wide, 50, 2, (3,))))

from pdf_tables import is_cut, number_cell  # noqa: E402


def one_line(*words):
    """A Line of (text, left) pieces, top 700, size 10."""
    return Line([ch for text, x in words for ch in text_line(text, x, 700, 10).chars])


_got = [is_cut(one_line(("Yes", 50), ("No", 200))), is_cut(one_line(("All of the town", 50), ("read", 127))),
        is_cut(one_line(*[(word, 50 + 32 * k) for k, word in enumerate(("Most", "read", "them", "here"))]))]
check("a line is cut at a wide gap: far, or wider than its other gaps; not when all its gaps are as wide", _got == [True, True, False], _got)
_got = [number_cell([text_line(text, 50, 700 - 12 * k, 10) for k, text in enumerate(["a", "b", "c", text, "d", "e", "f"][cut:])], 3 - cut)
        for text, cut in (("61", 0), ("202012", 0), ("61 b", 0), ("61", 1))]
check("a number alone, not among the first or last three lines of the page, is a cell", _got == [True, True, False, False], _got)

# The letters of the table: long lines in them, of another size than the running text (10)
_notes3 = ["All people of the towns were asked and most of them gave an answer to us",
           "in the week after they had been to the hall with the books that were new",
           "to them, and the others gave theirs when they came back in the next week."]


def long_lines(size, rows=9.5, gap=0, count=6, after=()):
    """Which of the long lines and the texts after them are lines of a
    table of count rows in letters of the size rows. The long lines
    (size) stand gap points further down than a row would; after: (points
    further down than the next line would be, text)."""
    items = [("text", 72, 700, 10, "Table 1. Readers of the towns")]
    items += [("text", x, 680 - 12 * k, rows, text) for k, row in enumerate([_head, *_rows][:count]) for x, text in zip((72, 172, 272), row)]
    low = 680 - 12 * count - gap
    items += [("text", 72, low - 10 * k, size, text) for k, text in enumerate(_notes3)]
    items += [("text", 72, low - 30 - up, 9.5, text) for up, text in after]
    with tempfile.TemporaryDirectory() as tmp:
        make_layout_pdf(Path(tmp) / "t.pdf", [PROSE, items + _prose, PROSE])
        found = read_pages_and_floats(Path(tmp) / "t.pdf", None)[1]
    return [text for text in found[0]["lines"] if text in _notes3 + [text for _, text in after]]


check("long lines in the letters of the table are its rows or notes", long_lines(9.5) == _notes3, long_lines(9.5))
check("... not those in the letters of the running text, nor when the table is in them too",
      [long_lines(10), long_lines(10, rows=10), long_lines(10.6)] == [[], [], []], [long_lines(10), long_lines(10, rows=10), long_lines(10.6)])
check("... nor further down than a text height and a half", [long_lines(9.5, gap=gap) for gap in (8, 16)] == [_notes3, []],
      [long_lines(9.5, gap=gap) for gap in (8, 16)])
check("... and what comes further down after them is not the table's",
      [long_lines(9.5, after=[(up, "Map of the river")])[3:] for up in (0, 30)] == [["Map of the river"], []],
      [long_lines(9.5, after=[(up, "Map of the river")])[3:] for up in (0, 30)])

# A caption right under the last row of a table, in the letters of the rows
from pdf_captions import is_caption  # noqa: E402
_label = "Table 2 Books in the town"
_got = [is_caption([text_line(text, 50, 700, 10, gaps), text_line(_label, 50, 689, 10)], 1, 10)
        for text, gaps in (("North 11 12", (1, 2)), ("the books of the halls are listed in", ()))]
check("a label after the cells of a table starts a caption, one after a line of text does not", _got == ["table", None], _got)


# The rest of a caption's line, cut at a raised letter, before the rule
def cut_caption(left, top=690):
    """The end of a caption whose second line goes on at left, top; a rule lies at 660."""
    lines = [text_line(text, x, y, 10) for text, x, y in (
        ("Table 1 Readers in the town and", 50, 700), ("the values of R2", 50, 690), ("and p", left, top),
        ("in the week", 50, 680), ("Town", 50, 655))]
    return caption_to_rule(lines, 0, 2, [(50, 666, 400)])


_edge = text_line("the values of R2", 50, 690, 10).right
check("the rest of a line of the caption, cut at a raised letter, goes on with it",
      [cut_caption(_edge + 2), cut_caption(_edge + 60), cut_caption(_edge + 2, 682)] == [4, 2, 2],
      [cut_caption(_edge + 2), cut_caption(_edge + 60), cut_caption(_edge + 2, 682)])

check("... a line under it, set in, does not", cap_end(LONG, 2, 1, xs={1: 100}) == 1, cap_end(LONG, 2, 1, xs={1: 100}))

# Captions below the tables: several on a page, their rows after all captions in the file
_g1, _c1 = under_caption(1, 760)
_g2, _c2 = under_caption(2, 640)
_groups2 = {f"Table {n}.": ["Town"] + [f"{name} {n}" for name in _towns] for n in (1, 2)}
_plain1, _plaincap = under_caption(3, 760)
_first = _plain1 + _plaincap + _prose       # a page that shows the side of the captions
for _name, _page in (("the rows of the lower table first", _c2 + _c1 + _g2 + _g1),
                     ("the rows of the upper table first", _c2 + _c1 + _g1 + _g2),
                     ("those of the upper table after the lower caption", _c1 + _c2 + _g1 + _g2)):
    _found = tables_in(PROSE, _first, _page + _prose, PROSE)
    check(f"captions below the tables, before all rows in the file, {_name}",
          {k: v for k, v in _found.items() if k in _groups2} == _groups2, _found)
_lines = [("rect", 72, y, 260, 0) for y in (770, 718, 706, 692, 672, 652)]        # rules from one table to the next
_found = tables_in(PROSE, _first, _lines + _c2 + _c1 + _g2 + _g1 + _prose, PROSE)
check("... and rules close to each other do not lead from one table into the next",
      {k: v for k, v in _found.items() if k in _groups2} == _groups2, _found)
_c1long = _c1 + [("text", 72, 666, 10, "in the week")]
_found = tables_in(PROSE, _first, [("rect", 72, y, 260, 0) for y in (675.5, 652)] + _c2 + _c1long + _g2 + _g1 + _prose, PROSE)
check("... nor to the last line of the caption of the next", {k: v for k, v in _found.items() if k in _groups2} == _groups2, _found)

# A paper with captions below: running text above a caption is no table
_columns = [("text", x, 772 - 12 * k, 9.2, "People in the town were asked") for x in (72, 215) for k in range(8)]
_found = tables_in(PROSE, _first, _columns + over_table(1, 660) + _prose, PROSE)
check("... two columns of text above a caption are no table: the caption keeps the rows under it",
      _found.get("Table 1.") == _groups2["Table 1."], _found)


# Parts of a table on several pages
def labels_in(*pages, **reading):
    """[(label, page, first texts of the rows)] with the tables without a caption."""
    with tempfile.TemporaryDirectory() as tmp:
        make_layout_pdf(Path(tmp) / "t.pdf", list(pages))
        out = []
        extract_sentences(Path(tmp) / "t.pdf", tables=out, pdf_reading={"captionless_tables": True, **reading})
    return [(f["table"][:26], f["page"], f["caption"][:26], [c["text"] for c in f["cells"] if c["col"] == 1]) for f in out]


_letters = "ABCDEFGH"


def part(n, y, count):
    """count rows between rules, the first one at y; no caption."""
    return ruled(y, [(f"Code {a}{n}", f"{k}{n}", "Yes") for k, a in enumerate(_letters[:count], 1)], ("Code", "Count", "Kept"))


_top_text = [("text", 72, 780 - 14 * k, 10, text) for k, text in enumerate(line[4] for line in PROSE[1:])]
_foot = [("text", 72, 700, 10, "Table 1. Codes of the town")]
_title = "Table 1. Codes of the town"
_own = [f"Code {a}" for a in _letters]
_got = labels_in(PROSE, _top_text + part(1, 160, 8), part(2, 780, 4) + _foot + _prose)
check("a caption under the end of a table names its first part on the page before",
      [x[:3] for x in _got] == [(_title, 2, _title), (_title, 3, _title)], _got)
_got = labels_in(PROSE, _top_text + part(1, 160, 8), [(*x[:2], x[2] + 80, *x[3:]) for x in _foot] + _prose)
check("... also when only the caption stands on the next page", [x[:3] for x in _got][:1] == [(_title, 2, _title)], _got)
_got = labels_in(PROSE, _top_text + part(1, 160, 8), part(2, 780, 8), part(3, 780, 4) + _foot + _prose)
check("... and all parts before", [x[:3] for x in _got] == [(_title, n, _title) for n in (2, 3, 4)], _got)
_got = labels_in(PROSE, part(1, 780, 8) + _prose, part(2, 780, 4) + _foot + _prose)
check("... not a table with running text under it", [x[0] for x in _got] == ["Table (no caption, page 2)", _title], _got)
_got = labels_in(PROSE, _top_text + part(1, 160, 8), [("text", 72, 760, 10, _wide + ".")] + _foot + _prose)
check("... nor when text stands over the caption", "Table (no caption, page 2)" in [x[0] for x in _got], _got)

_got = labels_in(PROSE, _top_text + part(1, 160, 8), _foot + part(2, 686, 4) + _prose)
check("... nor a caption over its own rows", [x[0] for x in _got] == ["Table (no caption, page 2)", _title], _got)
_got = labels_in(PROSE, _top_text + part(1, 160, 8), [("text", 72, 760, 10, _wide + ".")] + part(2, 160, 8), part(3, 780, 4) + _foot + _prose)
check("... nor a part before a page that begins with text",
      [x[0] for x in _got] == ["Table (no caption, page 2)", _title, _title], _got)

# captions over the tables: a part at the top of the next page
def titled(n, y, count):
    return [("text", 72, y, 10, f"Table {n}. Codes of town {n}")] + part(n, y - 14, count)


_got = labels_in(PROSE, _top_text + titled(1, 300, 8), part(1, 780, 6) + titled(2, 500, 8), part(2, 780, 6) + _prose)
check("a part at the top of a page continues the table before, though other tables stand under it",
      [x[:2] for x in sorted(_got, key=lambda x: (x[1], x[0]))] == [
          ("Table 1. Codes of town 1", 2), ("Table 1 (continued)", 3), ("Table 2. Codes of town 2", 3), ("Table 2 (continued)", 4)], _got)
_got = labels_in(PROSE, _top_text + titled(1, 300, 8), part(1, 780, 6) + part(3, 600, 5) + titled(2, 400, 8))
check("... only the first part of the page", sorted(x[0] for x in _got if x[1] == 3)
      == ["Table (no caption, page 3)", "Table 1 (continued)", "Table 2. Codes of town 2"], _got)
_got = labels_in(PROSE, _top_text + titled(1, 300, 8), part(1, 780, 6) + [("text", 72, 660, 10, "Figure 1. Codes of the town")] + _prose)
check("... not over the caption of a figure: it may be the figure", [x[0] for x in _got if x[1] == 3] == ["Table (no caption, page 3)"], _got)
_got = labels_in(PROSE, _top_text + titled(1, 300, 8), [("text", 72, 760, 10, "Figure 1. Codes of the town")] + _prose, part(1, 780, 6) + _prose)
check("... nor two pages later", [x[0] for x in _got if x[1] == 4] == ["Table (no caption, page 4)"], _got)
_under = [("text", 72, 40, 10, "Table 1. Codes of the town")]
_got = labels_in(PROSE, _top_text + part(1, 160, 8) + _under, part(2, 780, 6),
                 part(2, 780, 6) + [("text", 72, 680, 10, "Table 2. Books of the town")] + _prose)
check("captions below: what follows a table with its caption is the next table",
      [x[0] for x in _got] == ["Table 1. Codes of the town"] + ["Table 2. Books of the town"] * 2, _got)

# Rows in the letters of the running text, the first column before the others in the file
_answers = ["The hall is open to all people", "The hall is warm in the winter", "The books are easy to find", "The readers are asked first"]
_items = [("text", 72, 700, 10, "Table 1. Answers of the towns"), ("text", 72, 680, 10, "Question"), ("text", 332, 680, 10, "Yes")]
_items += [("text", 72, 664 - 13 * k, 10, text) for k, text in enumerate(_answers)]
_items += [("text", 332, 664 - 13 * k, 10, f"{k + 1}7") for k in range(4)]
_found = [tables_in(PROSE, _items + rules + _prose, PROSE).get("Table 1.") for rules in
          ([("rect", 72, y, 300, 0) for y in (694, 676, 618)], [])]
check("rows that look like running text are read between the rules of the table", _found[0] == ["Question", *_answers], _found)
check("... and end a table without rules", _found[1] != ["Question", *_answers], _found)

# A column that holds two, seen by the lines with a piece in each
from table_columns import split_columns  # noqa: E402


def _piece(text, left, right):
    return {"text": text, "left": left, "right": right, "bottom": 0.0, "top": 10.0}


_pairs = [[_piece("Age", 0, 40), _piece("61", 60, 70), _piece("58", 120, 160)] for _ in range(4)]
_over = [[_piece("A long text over both columns", 0, 160)] for _ in range(8)]
check("a column with the same gap in its lines is two; lines over several columns do not count in it",
      split_columns([(0, 100), (120, 160)], _pairs + _over, 10.0) == [(0, 40), (60, 100), (120, 160)])
_alone = [[_piece("A long name of a town", 0, 90)] for _ in range(8)]
check("... but lines with one piece in it do",
      split_columns([(0, 100), (120, 160)], _pairs + _alone, 10.0) == [(0, 100), (120, 160)])

# Columns set close to each other: one piece with a wide space (half a text height) in each line
from table_columns import columns_of_body, cut_at_wide_spaces  # noqa: E402
from table_rows import half_lines, rows_between_rules  # noqa: E402


def worded(x, y, *words, size=8.0, char=4.0):
    """A piece of (space before the word, word), about char points a letter."""
    out, right = [], x
    for space, word in words:
        out.append((word, right + space, right + space + char * len(word)))
        right = out[-1][2]
    return dict(text=" ".join(w[0] for w in out), left=out[0][1], bottom=y, right=right, top=y + size, words=out)


def body_texts(cells):
    rows = {}
    for c in cells:
        if c["role"] == "body":
            rows.setdefault(c["row"], []).append(c["text"])
    return list(rows.values())


def close_table(*pairs, gap=4.0, more=()):
    """A name of two words, and two texts with a gap between them, in each line."""
    out = [worded(50, 700, (0, "Name"), (1.8, "here")), worded(200, 700, (0, "First"), (gap, "Other"))]
    for k, (a, b) in enumerate(pairs):
        out += [worded(50, 686 - 10 * k, (0, f"Town{k}"), (1.8, "north")), worded(200, 686 - 10 * k, (0, a), (gap, b))]
    return build(out + list(more), rules=[(697, 1.0)])


_values = [("0.050", "0.567"), ("0.121", "0.834"), ("0.348", "0.912"), ("0.777", "0.101")]
_got = body_texts(close_table(*_values))
check("two columns set close to each other are two", _got == [[f"Town{k} north", a, b] for k, (a, b) in enumerate(_values)], _got)
_three = [worded(50, 700, (0, "Town"), (1.8, "name")), worded(200, 700, (0, "First"), (4, "Other"), (4, "Third"))]
for _k, (_a, _b) in enumerate(_values):
    _three += [worded(50, 686 - 10 * _k, (0, f"Town{_k}"), (1.8, "north")), worded(200, 686 - 10 * _k, (0, _a), (4, _b), (4, f"0.99{_k}"))]
_got = body_texts(build(_three, rules=[(697, 1.0)]))
check("... and three are three", _got == [[f"Town{k} north", a, b, f"0.99{k}"] for k, (a, b) in enumerate(_values)], _got)
_texts = [("north", "red"), ("south", "blue"), ("east", "green"), ("west", "brown")]
_got = body_texts(close_table(*_texts, gap=1.8))
check("... not with the space that all words have between them",
      _got == [[f"Town{k} north", f"{a} {b}"] for k, (a, b) in enumerate(_texts)], _got)
_got = body_texts(close_table(*_values, gap=1.8))
check("... but two decimals are two cells with that space too",
      _got == [[f"Town{k} north", a, b] for k, (a, b) in enumerate(_values)], _got)
_shares = [("41", "(8.2%)"), ("52", "(9.3%)"), ("63", "(7.4%)"), ("74", "(6.5%)")]
_got = body_texts(close_table(*_shares))
check("... nor a number and its share in brackets",
      _got == [[f"Town{k} north", f"{a} {b}"] for k, (a, b) in enumerate(_shares)], _got)
_open = [("n =", "41"), ("n =", "52"), ("n =", "63"), ("n =", "74")]
_got = body_texts(close_table(*_open))
check("... nor a sign and its value",
      _got == [[f"Town{k} north", f"{a} {b}"] for k, (a, b) in enumerate(_open)], _got)
_got = body_texts(close_table(*_values[:1]))
check("... nor from two lines", _got == [["Town0 north", "0.050 0.567"]], _got)
_marks = [("1.", "Abstract"), ("2.", "Aims"), ("3.", "Methods"), ("4.", "Results")]
_got = body_texts(close_table(*_marks))
check("... nor the number of a list and its text",
      _got == [[f"Town{k} north", f"{a} {b}"] for k, (a, b) in enumerate(_marks)], _got)
_long = [worded(200, 686 - 10 * k, (0, "words"), (1.8, "of"), (1.8, "one"), (1.8, "text")) for k in range(4, 34)]
_got = body_texts(close_table(*_values[:3], more=_long))
check("... nor from few of the lines", ["0.050 0.567"] == [c for row in _got for c in row if "0.050" in c], _got)

_apart = [worded(50, 700, (0, "Name")), worded(150, 700, (0, "First")), worded(190, 700, (0, "Other"))]
for _k, (_a, _b) in enumerate(_values):
    _apart += [worded(50, 686 - 10 * _k, (0, "Town")), worded(150, 686 - 10 * _k, (0, _a)), worded(190, 686 - 10 * _k, (0, _b))]
_apart += [worded(50, 646, (0, "Town")), worded(150, 646, (0, "11.050"), (3.2, "11.567")),
           worded(50, 636, (0, "Town")), worded(150, 636, (0, "both"), (1.8, "the"), (1.8, "same"), (1.8, "here"))]
_got = body_texts(build(_apart, rules=[(697, 1.0)]))
check("a piece that lies over two columns is cut at its wide space between them",
      _got[4] == ["Town", "11.050", "11.567"], _got)
check("... and stays whole without one", _got[5] == ["Town", "both the same here"], _got)

_got = body_texts(build(_apart + [worded(50, 626, (0, "The"), (4, "hall")), worded(150, 626, (0, "11.050")), worded(190, 626, (0, "11.567"))],
                        rules=[(697, 1.0)]))
check("... and so does a wide space inside one column", _got[6] == ["The hall", "11.050", "11.567"], _got)


# A heading over two columns closes the gap between them: the rows below show it
def _under_heading(rows, heads=2, words=True):
    out = [worded(50, 700 - 9 * k, (0, a), (1.8, "name")) for k, a in enumerate(["Town", "full"][:heads])]
    out += [worded(180, 700 - 9 * k, (0, a), (1.8, "and"), (1.8, "share")) for k, a in enumerate(["Cost", "year"][:heads])]
    out += [worded(320, 700 - 9 * k, (0, a)) for k, a in enumerate(["Total", "count"][:heads])]
    for k in range(rows):
        y = 676 - 12 * k
        out += [worded(50, y, (0, f"Town{k}")), worded(190, y, (0, f"{k}1.5")), worded(209.6, y, (0, f"{k}2.5")), worded(320, y, (0, f"{k}7"))]
    return [p if words else {k: v for k, v in p.items() if k != "words"} for p in out]


_got = body_texts(build(_under_heading(4), rules=[(688, 1.0)]))
check("the rows below the header show two columns under one heading", _got == [[f"Town{k}", f"{k}1.5", f"{k}2.5", f"{k}7"] for k in range(4)], _got)
_pairs = [p for p in _under_heading(4) if p["left"] < 300]
_pairs += [dict(p, left=p["left"] + 120, right=p["right"] + 120, words=[(w, a + 120, b + 120) for w, a, b in p["words"]]) for p in _pairs if p["left"] > 100]
_got = body_texts(build(_pairs, rules=[(688, 1.0)]))
check("... and under two such headings, numbers side by side", _got == [[f"Town{k}"] + [f"{k}1.5", f"{k}2.5"] * 2 for k in range(4)], _got)
for _p in _pairs:       # words as long as the numbers: "01.5" "02.5" -> "sand" "wood"
    if "." in _p["text"]:
        _p["text"] = "sand" if _p["text"][1] == "1" else "wood"
        _p["words"] = [(_p["text"],) + _p["words"][0][1:]]
_got = body_texts(build(_pairs, rules=[(688, 1.0)]))
check("... but not two such headings: rows of text have chance gaps too", _got == [[f"Town{k}"] + ["sand wood"] * 2 for k in range(4)], _got)


def _lowest(*heads):
    """The columns under these lines of headings. Two values stand close to each other in each of five
    rows; the texts of the last column have a wide space at one place, but not in the first two rows."""
    rows = [[worded(50, y, (0, "Town")), worded(190, y, (0, "1.5")), worded(206, y, (0, "2.5"))]
            + ([worded(320, y, (0, "red")), worded(336, y, (0, "box"))] if y < 660 else [worded(320, y, (0, "redbrown"))])
            for y in (676, 664, 652, 640, 628)]
    split = [(True, [p for line in heads for p in line])] + [(False, row) for row in rows]
    found = columns_of_body(split, [(50, 66), (190, 218), (320, 352)], 8.0, 302.0)
    return found and [round(left) for left, _ in found]


_names = [worded(190, 688, (0, "Sum")), worded(206, 688, (0, "Part")), worded(320, 688, (0, "Colours"))]
_got = _lowest(_names)
check("the lowest line of headings shows which gaps lie inside a column", _got == [50, 190, 206, 320], _got)
_got = _lowest(_names[:2])
check("... without a heading over the gap there are two columns more: none is taken", _got is None, _got)
_got = _lowest([worded(180, 712, (0, "Cost"), (1.8, "and"), (1.8, "share"))], [worded(180, 700, (0, "in"), (1.8, "one"), (1.8, "year"))],
               _names)
check("... the lines above it do not count: their headings stand over several columns", _got == [50, 190, 206, 320], _got)
_got = body_texts(build(_under_heading(2), rules=[(688, 1.0)]))
check("... not two rows", _got == [[f"Town{k}", f"{k}1.5 {k}2.5", f"{k}7"] for k in range(2)], _got)
_got = body_texts(build(_under_heading(4, words=False), rules=[(688, 1.0)]))
check("... nor to tell whether lines are a table", _got == [[f"Town{k}", f"{k}1.5 {k}2.5", f"{k}7"] for k in range(4)], _got)

_lines_cut = [worded(50, 700 - 10 * k, (0, "Town"), (4, "hall")) for k in range(4)] + [worded(150, 700 - 10 * k, (0, "12")) for k in range(4)]
_got = cut_at_wide_spaces(_lines_cut, [(50, 66), (90, 110), (150, 158)], 8.0)[1]
check("columns that were found are not lost when the cut pieces show fewer", _got == [(50, 66), (90, 110), (150, 158)], _got)

# A bullet before a label: the gap after it is no gap between cells, the next one is
from pdf_lines import Line  # noqa: E402


def _set(*parts):
    """A line of (left, text), 5 points a letter, 10 high."""
    chars = [(ch, x + 5 * k, 700.0, x + 5 * k + 5, 710.0, 0) for x, text in parts for k, ch in enumerate(text)]
    return Line(chars)


_got = [f[0] for f in _set((50, "\u2022 "), (60, "Male"), (200, "41.3")).fragments(0.6, table=True)]
check("a line with a bullet is cut at the gap between its cells", _got == ["\u2022 Male", "41.3"], _got)
_got = [f[0] for f in _set((50, "\u2022 "), (70, "Male"), (200, "41.3")).fragments(0.6, table=True)]
check("... not at the wide gap after the bullet", _got == ["\u2022 Male", "41.3"], _got)

# Rows and the rules between them
_cols = [(50, 100), (150, 200), (250, 300)]
_two = [piece("Alpha", 50, 700), piece("one", 150, 700), piece("Beta", 50, 688), piece("two", 150, 688)]


def _texts(rows):
    return [[p["text"] for p in row] for row in rows]


_got = _texts(rows_between_rules([_two], _cols, [(698, 1.0)], 8.0))
check("a rule between two lines with cells in several columns ends a row", _got == [["Alpha", "one"], ["Beta", "two"]], _got)
_got = _texts(rows_between_rules([_two], _cols, [(698, 0.2)], 8.0))
check("... not a short one", _got == [["Alpha", "one", "Beta", "two"]], _got)
_got = _texts(rows_between_rules([_two[:3]], _cols, [(698, 1.0)], 8.0))
check("... nor one over a line with one cell", _got == [["Alpha", "one", "Beta"]], _got)
_got = _texts(rows_between_rules([_two], _cols, [(720, 1.0), (680, 1.0)], 8.0))
check("... nor one over or under both lines", _got == [["Alpha", "one", "Beta", "two"]], _got)

_ruled = [piece("Name", 50, 716), piece("Text", 150, 716), piece("Note", 250, 716), piece("some words", 150, 700),
          piece("other words", 250, 700), piece("and more", 150, 690), piece("and last", 250, 690)]
_got = body_texts(build(_ruled, rules=[(712, 1.0), (698.5, 0.7)]))
check("... also in the table: two rows by the rule", _got == [["some words", "other words"], ["and more", "and last"]], _got)
_got = body_texts(build(_ruled, rules=[(712, 1.0)]))
check("... and one row without it", _got == [["some words and more", "other words and last"]], _got)

# Cells of two lines beside a cell of one line, all centred: lines half a line apart
_half = [[piece("Median (1st;", 150, 700)], [piece("Total", 50, 695.4), piece("3.2", 250, 695.4)], [piece("3rd quartile)", 150, 690.8)]]
_got = _texts(half_lines(_half, _cols, 8.0))
check("lines half a line apart in other columns are one row", _got == [["Median (1st;", "Total", "3.2", "3rd quartile)"]], _got)
_got = _texts(half_lines([[dict(p, bottom=p["bottom"] * 2, top=p["top"] * 2) for p in row] for row in _half], _cols, 8.0))
check("... not a line apart", _got == [["Median (1st;"], ["Total", "3.2"], ["3rd quartile)"]], _got)
_got = _texts(half_lines(_half[:2], _cols, 8.0))
check("... nor two alone: a label beside the first of its rows", _got == [["Median (1st;"], ["Total", "3.2"]], _got)
_same = [[piece("one", 150, 700)], [piece("Total", 50, 695.4), piece("two", 150, 695.4)], [piece("Rest", 50, 690.8)]]
_got = _texts(half_lines(_same, _cols, 8.0))
check("... nor lines over each other in a column", _got == [["one"], ["Total", "two"], ["Rest"]], _got)
_values = [[piece("12.1", 150, 700), piece("13.1", 250, 700)], [piece("Total", 50, 695.4)], [piece("14.1", 150, 690.8), piece("15.1", 250, 690.8)]]
_got = _texts(half_lines(_values, _cols, 8.0))
check("... nor values over values: two rows and a label between them", _got == [["12.1", "13.1"], ["Total"], ["14.1", "15.1"]], _got)

_centred = [piece(text, x, 716) for text, x in (("Name", 50), ("Kind", 150), ("Score", 250), ("Other", 350), ("Range", 450))]
for _k in range(4):
    _y = 700 - 18 * _k
    _centred += [piece("Median (1st;", 150, _y), piece("3.4 (3.2;", 450, _y), piece(f"Total{_k}", 50, _y - 4.6), piece(f"3.{_k}", 250, _y - 4.6),
                 piece(f"4.{_k}", 350, _y - 4.6), piece("3rd quartile)", 150, _y - 9.2), piece("3.7)", 450, _y - 9.2)]
_got = body_texts(build(_centred, rules=[(712, 1.0)]))
check("... also in the table: one row for each name", _got == [
    [f"Total{k}", "Median (1st; 3rd quartile)", f"3.{k}", f"4.{k}", "3.4 (3.2; 3.7)"] for k in range(4)], _got)

# In a PDF: a gap of 5.5 points between numbers of 25 points, letters 10 high
def _near(top, name="Town"):
    out = [("text", 72, top, 10, f"{name} here"), ("text", 200, top, 10, "First"), ("rect", 72, top - 4, 300, 0)]
    for k, (a, b) in enumerate([("0.050", "0.567"), ("0.121", "0.834"), ("0.348", "0.912"), ("0.777", "0.101")]):
        out += [("text", 72, top - 16 - 12 * k, 10, f"{name} {k} north"), ("text", 200, top - 16 - 12 * k, 10, a),
                ("text", 230.5, top - 16 - 12 * k, 10, b)]
    return out + [("rect", 72, top + 11, 300, 0), ("rect", 72, top - 58, 300, 0)]


def _columns(items, **reading):
    with tempfile.TemporaryDirectory() as tmp:
        make_layout_pdf(Path(tmp) / "t.pdf", [PROSE, items + _prose])
        out = []
        extract_sentences(Path(tmp) / "t.pdf", tables=out, pdf_reading=reading)
    return [[c["text"] for c in f["cells"] if c["row"] == 2] for f in out]


_got = _columns([("text", 72, 720, 10, "Table 1. Shares of the towns")] + _near(700))
check("close columns are found in the table of a PDF", _got == [["Town 0 north", "0.050", "0.567"]], _got)
_alone = [item for k, a in enumerate(["0.05", "0.12", "0.34", "0.77", "0.81"])
          for item in (("text", 72, 700 - 12 * k, 10, a), ("text", 97, 700 - 12 * k, 10, "of the town"))]
_got = _columns(_alone + [("rect", 72, 711, 300, 0), ("rect", 72, 646, 300, 0)], captionless_tables=True)
check("... but lines between rules are no table by close columns alone", _got == [], _got)


def _next_page(gap):
    """A page that ends with Table 1, and lines in small letters at the top
    of the next: a number, gap points, and words."""
    top = [item for k, a in enumerate(["0.05", "0.12", "0.34", "0.77", "0.81"])
           for item in (("text", 72, 720 - 10 * k, 7, a), ("text", 72 + 14 + gap, 720 - 10 * k, 7, f"of town {k} here"))]
    first = [("text", 72, 160, 8, "Table 1. Shares of the towns"), ("rect", 72, 152, 300, 0), ("rect", 72, 112, 300, 0)]
    for k in range(3):
        first += [("text", 72, 140 - 11 * k, 8, f"Town {k}"), ("text", 200, 140 - 11 * k, 8, f"{k}.5")]
    with tempfile.TemporaryDirectory() as tmp:
        make_layout_pdf(Path(tmp) / "t.pdf", [PROSE, _prose + first, top + _prose])
        out = []
        extract_sentences(Path(tmp) / "t.pdf", tables=out, pdf_reading={"captionless_tables": True})
    return [f["page"] for f in out]


_got = _next_page(20)
check("small lines in columns at the top of the next page are a table", _got == [2, 3], _got)
_got = _next_page(4)
check("... not by close columns alone: a list with numbers", _got == [2], _got)

# The lines of a tall label beside rows of values
from table_rows import off_line_cells  # noqa: E402

_cols = [(50, 120), (150, 200), (250, 300)]


def _beside(*labels, step=12, texts=("one", "two", "six", "ten"), others=("Kiln", "Fire", "Pots", "Pans", "Bowls", "Spoons")):
    """The labels of four rows with values, 12 points apart, for the lines of a label: (text, points below
    the row's line). others: the labels of more rows."""
    rows = [[piece(text, 150, 700 - step * k), piece(f"{k}.5", 250, 700 - step * k)] for k, text in enumerate(texts)]
    for k, label in enumerate(labels):
        if label:
            rows[k].insert(0, piece(label[0], 50, 700 - step * k - label[1]))
    more = [[piece(name, 50, 600 - step * k), piece("one", 150, 600 - step * k)] for k, name in enumerate(others)]
    return [[p["text"] for p in row if p["left"] == 50] for row in off_line_cells(rows + more, _cols, 8.0)][:4]


_got = _beside(("Nutri\ufffe", 0), ("tional\ufffe", 0), ("quality", 0))
check("a label cut at a hyphen goes back to the row it begins in", _got == [["Nutri\ufffe", "tional\ufffe", "quality"], [], [], []], _got)
_got = _beside(("Stove used", 0), ("for all meals", 3))
check("the rest of a label off the line of its row goes back too", _got == [["Stove used", "for all meals"], [], [], []], _got)
_got = _beside(("Stove used", 0), ("(in months)", 3))
check("... a bracket", _got == [["Stove used", "(in months)"], [], [], []], _got)
_got = _beside(("Stove and", 0), ("Oven", 3))
check("... after an open end", _got == [["Stove and", "Oven"], [], [], []], _got)
_got = _beside(("Stove (gas", 0), ("Oven)", 3))
check("... and the end of a bracket", _got == [["Stove (gas", "Oven)"], [], [], []], _got)
_got = _beside(("Stove used", 0), ("mean", 3))
check("... not \"mean\" and the like, rows of their own", _got == [["Stove used"], ["mean"], [], []], _got)
_got = _beside(("Stove used", 0), ("for all meals", 0))
check("... not on the line of its row", _got == [["Stove used"], ["for all meals"], [], []], _got)
_got = _beside(("Stove used", 0), ("Oven", 3))
check("... nor a label that does not go on", _got == [["Stove used"], ["Oven"], [], []], _got)
_got = _beside(("Stove used", 0), ("for all meals", 3), ("(in months)", 6))
check("... from row to row", _got == [["Stove used", "for all meals", "(in months)"], [], [], []], _got)
_got = _beside(("Stove", 0), ("yes", 3), ("Oven", 0), ("yes", 3))
check("... nor a row name in small letters", _got == [["Stove"], ["yes"], ["Oven"], ["yes"]], _got)
_got = _beside(("stove", 0), ("grill", 3), ("oven", 0), ("fire", 3), others=())
check("... nor in a table whose labels all have small letters", _got == [["stove"], ["grill"], ["oven"], ["fire"]], _got)
_got = [[p["text"] for p in row] for row in off_line_cells(
    [[piece("Stove used", 50, 700), piece("1.5", 250, 700)], [piece("for all meals", 50, 685)]], _cols, 8.0)]
check("... and a row of a label alone is left to wrapped_labels", _got == [["Stove used", "1.5"], ["for all meals"]], _got)
_got = [[p["text"] for p in row] for row in off_line_cells(
    [[piece("0.5\ufffe", 250, 700), piece("one", 150, 700)], [piece("0.7", 250, 688), piece("two", 150, 688)]], _cols, 8.0)]
check("a value stays in its row", _got == [["0.5\ufffe", "one"], ["0.7", "two"]], _got)

_rows = [piece("Town", 50, 700), piece("Kind", 150, 700), piece("Mean", 250, 700)]
for _k, _text in enumerate(("one", "two", "six", "ten", "all", "few")):
    _rows += [piece(_text, 150, 686 - 12 * _k), piece(f"{_k}.5", 250, 686 - 12 * _k)]
_rows += [piece("Nutri\ufffe", 50, 686), piece("tional", 50, 674), piece("Kiln", 50, 650), piece("Pots", 50, 638), piece("Pans", 50, 626)]
_got = [(c["row"], c["text"]) for c in build(_rows, rules=[(697, 1.0)]) if c["col"] == 1 and c["role"] == "body"]
check("... in a whole table (the reader takes the hyphen out later)", _got == [(2, "Nutri\ufffetional"), (5, "Kiln"), (6, "Pots"), (7, "Pans")], _got)


# Headings that share out the columns under them
def _shared(tops, names, width=60):
    """{column: headings over it} of a table with a column of names and columns of values at 150, 210, ..."""
    out = [piece("Town", 50, 688)] + [piece(text, x, 700) for text, x in tops]
    out += [piece(text, 150 + width * k, 688) for k, text in enumerate(names) if text]
    for r in range(4):
        out += [piece(f"Name{r}", 50, 670 - 12 * r)]
        out += [piece(f"{r}{k}.5", 150 + width * k, 670 - 12 * r) for k in range(len(names))]
    return [c["header"].replace(" / ", " ") for c in build(out, rules=[(684, 1.0)])
            if c["role"] == "body" and c["row_label"] == "Name1" and c["col"] > 1]


_names = ["Low", "Mid", "High", "Sum", "Gap", "Rate"]
_two_groups = ["Alpha Low", "Alpha Mid", "Alpha High", "Beta Sum", "Beta Gap", "Beta Rate"]
_got = _shared([("Alpha", 150), ("Beta", 330)], _names)
check("headings at the left edge of equal groups of columns stand over all of them", _got == _two_groups, _got)
_got = _shared([("Alpha", 150), ("Beta", 390)], _names)
check("... not when the groups are not equal",
      _got == ["Alpha Low", "Mid", "High", "Sum", "Beta Gap", "Rate"], _got)
_got = _shared([("Alpha", 150), ("Beta", 270)], _names[:5])
check("... nor when a column would be left", _got == ["Alpha Low", "Mid", "Beta High", "Sum", "Gap"], _got)
_got = _shared([("Alpha", 158), ("Beta", 330)], _names)
check("... nor away from the left edge", _got == ["Alpha Low", "Mid", "High", "Beta Sum", "Gap", "Rate"], _got)
_got = _shared([("Alpha", 150)], _names)
check("... nor one heading alone", _got == ["Alpha Low", "Mid", "High", "Sum", "Gap", "Rate"], _got)
_got = _shared([("Alpha", 190), ("Beta", 380)], _names)
check("headings near the middle of their columns share out all columns", _got == _two_groups, _got)
_got = _shared([("Alpha", 190), ("Beta", 358)], _names[:5] + [""])
check("... up to the last one with a name; the one after it goes with them (spans_to_next)",
      _got == _two_groups[:5] + ["Beta"], _got)


# "100+" is a whole label, "Beta +" is not
def _under(label):
    out = [piece("Town", 50, 700), piece("Homes", 150, 700)]
    for k, (a, b) in enumerate([("Kiln", "41"), (label, "52"), ("Country", ""), ("Iran", "63"), ("Peru", "74")]):
        out += [piece(text, x, 684 - 12 * k) for text, x in ((a, 50), (b, 150)) if text]
    return [c["text"] for c in build(out, rules=[(697, 1.0)]) if c["col"] == 1 and c["role"] == "body"]


_got = _under("Beta +")
check("a label that ends in a plus goes on", _got == ["Kiln", "Beta + Country", "Iran", "Peru"], _got)
_got = _under("100+")
check("... not one that ends in a number and a plus", _got == ["Kiln", "100+", "Country", "Iran", "Peru"], _got)

from table_heads import shared_spans  # noqa: E402

_places = [(50, 100)] + [(150 + 60 * k, 170 + 60 * k) for k in range(6)]
_tops = [piece("Alpha", 150, 700), piece("Beta", 270, 700)]
_low = [piece(text, 150 + 60 * k, 688) for k, text in enumerate(["Low", "Mid", "High", "Sum"])]


def _spans(below, now, tops=_tops):
    got = shared_spans(tops, below, _places, {id(p): s for p, s in zip(tops, now)}, 8.0)
    return [got.get(id(p)) for p in tops]


_got = _spans([_low], [(2, 1), (4, 1)])
check("two headings over four names take two columns each", _got == [(2, 2), (4, 2)], _got)
_got = _spans([_low[:2], _low[2:]], [(2, 1), (4, 1)])
check("... not when the names are in two lines", _got == [None, None], _got)
_middle = [piece("Alpha", 176, 700), piece("Beta", 298, 700)]
_got = _spans([_low], [(2, 1), (5, 1)], _middle)
check("... also in the middle of their columns", _got == [(2, 2), (4, 2)], _got)
_got = _spans([_low, [piece("Rate", 450, 676)]], [(2, 3), (5, 1)], _middle)
check("... nor when every one of the names has a heading already", _got == [None, None], _got)


# Rows under the header with the sizes of the groups, and with short names
def _header(second, first=("Town", "All", "North", "South"), row=("Alpha", "41", "52", "63")):
    out = [piece(text, 50 + 80 * k, 700) for k, text in enumerate(first) if text]
    out += [piece(text, 50 + 80 * k, 686) for k, text in enumerate(second) if text]
    for r in range(4):
        out += [piece(text if k else f"{text}{r}", 50 + 80 * k, 672 - 12 * r) for k, text in enumerate(row)]
    return [c["text"] for c in build(out, rules=[(697, 1.0)]) if c["role"] == "header"]


_got = _header(["", "(n = 45)", "(n = 20)", "(n = 25)"])
check("a row of group sizes under the rule belongs to the header", "(n = 25)" in " ".join(_got), _got)
_got = _header(["", "45", "20", "25"])
check("... not a row of numbers", " ".join(_got) == "Town All North South", _got)
_got = _header(["", "L1", "L2", "L3"], first=("", "All", "", ""))
check("... and short names with a digit under a heading over them", " ".join(_got) == "All L1 L2 L3", _got)
_got = _header(["", "L1", "L2", "L3"])
check("... not when each column has a heading", " ".join(_got) == "Town All North South", _got)
_got = _header(["Alpha", "(n = 45)"], first=("Town", "All"), row=("Alpha", "41"))
check("... nor in a table of two columns", " ".join(_got) == "Town All", _got)


# Headings over a rule: together over all named columns under it
from table_grid import interval_columns  # noqa: E402
from table_heads import headings_on_rule, over_table, rest_of_heading  # noqa: E402
from table_rows import labels_over_rows  # noqa: E402

_five = [piece(text, x, 684) for text, x in (("Low", 150), ("High", 210), ("Sum", 270), ("Low", 330), ("High", 390))]


def _ruled(tops, rules, below=(_five,), now=None):
    """The columns of the headings tops over the rules."""
    now = now or [(next(k for k, (_, b) in enumerate(_places, 1) if p["left"] < b), 1) for p in tops]
    got = headings_on_rule(tops, list(below), _places, {id(p): s for p, s in zip(tops, now)}, rules, 8.0)
    return [got.get(id(p)) for p in tops]


_two = [piece("Alpha", 150, 700), piece("Beta", 330, 700)]
_got = _ruled(_two, [(696, 0.8, 148, 410)])
check("two headings over one rule stand over all columns under it", _got == [(2, 3), (5, 2)], _got)
_ruled_page = _two + _five + [piece("Item", 50, 684)] + [
    piece(text, x, 664 - 14 * k) for k in range(3) for text, x in (
        (f"Label {k}", 50), (f"1{k}", 150), (f"2{k}", 210), (f"3{k}", 270), (f"4{k}", 330), (f"5{k}", 390))]
_got = [c["text"] for c in build(_ruled_page, rules=[696.0]) if c["role"] == "header"]
check("... in a table whose rules are given by their heights only", set(_got) == {"Item", "Alpha", "Beta", "Low", "High", "Sum"}, _got)
_got = _ruled(_two, [])
check("... not without the rule: they may go on in the next line", _got == [None, None], _got)
_got = _ruled(_two, [(680, 0.8, 148, 410)])
check("... nor with a rule under the next line", _got == [None, None], _got)
_got = _ruled(_two, [(696, 0.3, 148, 240), (696, 0.5, 241, 410)])
check("... also when the rule is drawn in parts that touch", _got == [(2, 3), (5, 2)], _got)
_got = _ruled([piece("Alpha", 150, 700), piece("Beta", 390, 700)], [(696, 0.2, 148, 230), (696, 0.4, 265, 410)], now=[(2, 1), (6, 1)])
check("... parts with a space between are the rules of a heading each", _got == [(2, 2), (4, 3)], _got)
_got = _ruled([piece("Alpha", 212, 700), piece("Beta", 362, 700)], [(696, 0.8, 148, 410)], now=[(3, 1), (5, 1)])
check("... and in the middle of their columns", _got == [(2, 3), (5, 2)], _got)
_got = _ruled([piece("Alpha", 180, 700), piece("Beta", 390, 700)], [(696, 0.8, 148, 410)], now=[(2, 1), (6, 1)])
check("... not when one is neither in the middle nor at the left of them", _got == [None, None], _got)
_got = _ruled([piece("Alpha", 150, 700), piece("Beta", 362, 700)], [(696, 0.8, 148, 410)])
check("... nor when one is at the left and one in the middle", _got == [None, None], _got)
_got = _ruled(_two, [(696, 0.8, 148, 410)], below=[_five[:2] + _five[3:]])
check("... nor when a column between has no heading", _got == [None, None], _got)
_got = _ruled([piece("Alpha", 340, 700)], [(696, 0.6, 208, 410)], below=[_five[3:], _five[:3]], now=[(5, 1)])
check("one heading over a rule takes its columns, with names in two lines", _got == [(3, 4)], _got)
_got = _ruled([piece("Alpha", 270, 700)], [(696, 1.0, 48, 410)], now=[(4, 1)])
check("a heading over a rule over the table stands in the middle of the other columns", _got == [(2, 5)], _got)
_got = _ruled([piece("Alpha", 150, 700)], [(696, 1.0, 48, 410)], now=[(2, 1)])
check("... at the left it is the heading of one column", _got == [None], _got)
_got = _ruled([piece("Alpha", 212, 700), piece("Beta", 362, 700)], [(696, 1.0, 48, 410)], now=[(3, 1), (5, 1)])
check("... and two headings over such a rule are left alone", _got == [None, None], _got)

_long = [piece("Intake (cups", 150, 700), piece("/week)", 198, 700), piece("Beta", 330, 700)]
_got = rest_of_heading(_long, {id(p): s for p, s in zip(_long, [(2, 3), (3, 1), (5, 1)])}, 8.0)
check("the rest of a heading over several columns stands over the same", _got == {id(_long[1]): (2, 3)}, _got)
_got = rest_of_heading(_long, {id(p): s for p, s in zip(_long, [(2, 1), (3, 1), (5, 1)])}, 8.0)
check("... beside a heading of one column it is the next heading", _got == {}, _got)
_got = rest_of_heading(_long, {id(p): s for p, s in zip(_long, [(2, 1), (2, 2), (5, 1)])}, 8.0)
check("... which keeps its columns when it is the wider one", _got == {}, _got)
_long[1]["left"] += 4
_got = rest_of_heading(_long, {id(p): s for p, s in zip(_long, [(2, 3), (3, 1), (5, 1)])}, 8.0)
check("... and so is one behind a wider gap", _got == {}, _got)


def _title(x, rules, more=()):
    return over_table([piece("Alpha", x, 700), *more], _five, 50, 410, rules, 8.0)


check("a heading in the middle of the table, over a rule, stands over all of it", _title(220, [(696, 1.0)]))
check("... not without the rule", not _title(220, []))
check("... not over a rule over a part of the table", not _title(220, [(696, 0.4)]))
check("... not off the middle", not _title(230, [(696, 1.0)]))
check("... not beside another heading", not _title(220, [(696, 1.0)], [piece("Beta", 330, 700)]))


def _whole(rows, rules):
    """The columns of the headings of a table."""
    return [(c["text"], c["col"], c["col_span"]) for c in build(rows, rules=rules) if c["role"] == "header"]


_table = [piece(text, x, 684) for text, x in (("Town", 50), ("Low", 150), ("High", 210), ("Sum", 270), ("Low", 330),
                                              ("High", 394))]
_table += [piece(f"{k + 1}.{k}" if x > 50 else f"Place{k}", x, 670 - 12 * k) for k in range(5) for x in (50, 150, 210, 270, 330, 394)]
_got = _whole(_two + _table, [(696, 0.8, 148, 410), (681, 1.0, 48, 410)])
check("... in a table: headings over a rule", ("Alpha", 2, 3) in _got and ("Beta", 5, 2) in _got, _got)
_got = _whole([piece("Survey", 218, 700)] + _table, [(696, 1.0, 48, 410), (681, 1.0, 48, 410)])
check("... a heading over the whole table", ("Survey", 1, 6) in _got, _got)
_got = _whole([piece("Intake of nuts (cups", 150, 700), piece("/day)", 230, 700), _two[1]] + _table,
              [(681, 1.0, 48, 410)])
check("... and the rest of a heading", ("Intake of nuts (cups /day)", 2, 2) in _got, _got)


# The two limits of an interval under one heading
def _limits(name, upper=(), right="1.9", heads=()):
    cells = [dict(row=2, col=k, col_span=1, role="header", text=text)
             for k, text in ((1, "Town"), (2, "Rate"), (3, name), *heads)]
    cells += [dict(row=1, col=a, col_span=n, role="header", text="Year") for a, n in upper]
    cells += [dict(row=r, col=k, col_span=1, role="body", text=text)
              for r in (3, 4) for k, text in ((1, "Kiln"), (2, "1.2"), (3, "0.8"), (4, right))]
    interval_columns(cells, 4)
    return next(c["col_span"] for c in cells if c["text"] == name)


check("95% CI stands over the lower and the upper limit", _limits("95% CI") == 2)
check("... another heading does not", _limits("Lower") == 1)
check("... nor when the next column has a heading", _limits("95% CI", heads=[(4, "p")]) == 1)
check("... nor over a column of words", _limits("95% CI", right="red") == 1)
check("... under a heading over both columns it does", _limits("95% CI", upper=[(2, 3)]) == 2)
check("... not when the heading above ends between them", _limits("95% CI", upper=[(2, 2)]) == 1)


# Labels of several lines beside the rows they stand for
def _groups(labels, others=("18", "25", "35", "45", "55", "65"), pitch=12.0, more=()):
    """The texts of the first column, row by row."""
    rows = [[piece(text, x, 600 - pitch * k) for text, x in ((label, 50), (other, 150), (other and "1.5", 210)) if text]
            for k, (label, other) in enumerate(zip(labels, others))]
    return [[p["text"] for p in row if p["left"] == 50] for row in labels_over_rows(rows, _places[:3], 8.0)]


_got = _groups(["Age of guests", "(years)", "", "", "Colour", ""])
check("a bracket in the row under a label belongs to it", _got == [["Age of guests", "(years)"], [], [], [], ["Colour"], []], _got)
_got = _groups(["Reason to choose", "at the shop", "today", "", "Colour", ""])
check("... and so do lines in small letters", _got == [["Reason to choose", "at the shop", "today"], [], [], [], ["Colour"], []], _got)
_got = _groups(["Age of guests", "Colour", "", "", "Town", ""])
check("... not another label", _got == [["Age of guests"], ["Colour"], [], [], ["Town"], []], _got)
_got = _groups(["Age of guests", "(years)", "", "", "Colour", ""], pitch=16.0)
check("... nor one further off than the lines of a cell", _got == [["Age of guests"], ["(years)"], [], [], ["Colour"], []], _got)
_got = _groups(["Age of guests", "(years)", "Colour", "Town", "Reason", ""])
check("... nor where nearly every row has a label", _got == [["Age of guests"], ["(years)"], ["Colour"], ["Town"], ["Reason"], []], _got)
_got = _groups(["Reason", "at the shop", "", "", "", "today"])
check("... nor in small letters when other labels are too", _got == [["Reason"], ["at the shop"], [], [], [], ["today"]], _got)
_got = _groups(["Age of guests", "(years)", "", "", "Colour", ""], others=("", "25", "35", "45", "55", "65"))
check("... nor under a label alone in its row", _got == [["Age of guests"], ["(years)"], [], [], ["Colour"], []], _got)
_got = _groups(["12.5", "(3.1)", "", "", "14.5", ""])
check("... nor in a column of values", _got == [["12.5"], ["(3.1)"], [], [], ["14.5"], []], _got)
_got = [[p["text"] for p in row] for row in labels_over_rows(
    [[piece(text, x, 600 - 12 * k) for text, x in ((label, 50), (f"Text{k}", 150)) if text]
     for k, label in enumerate(["Age of guests", "(years)", "", "", "Colour", ""])], _places[:2], 8.0)]
check("... nor in two columns, which may be columns of text", _got[:3] == [["Age of guests", "Text0"], ["(years)", "Text1"], ["Text2"]], _got)
_got = _groups(["Mode", "of travel to", "Wien", "", "Colour", ""])
check("... each line goes on with all lines above it", _got == [["Mode", "of travel to", "Wien"], [], [], [], ["Colour"], []], _got)
_second = [[piece(text, x, 600 - 12 * k) for text, x in ((f"Place{k}", 50), (word, 150), ("1.5", 210)) if text]
           for k, word in enumerate(["Mode of", "travel", "", "Colour", "", ""])]
_got = [[p["text"] for p in row if p["left"] == 150] for row in labels_over_rows(_second, _places[:3], 8.0)]
check("... in a later column of names too", _got == [["Mode of", "travel"], [], [], ["Colour"], [], []], _got)
_table = [piece(text, x, 700) for text, x in (("Group", 50), ("Class", 150), ("Rate", 250), ("95% CI", 310))]
_table += [piece(text, x, 684 - 12 * k) for k, (label, name) in enumerate([
    ("Age of guests", "18-24"), ("(years)", "25-34"), ("", "35-44"), ("", "45-54"), ("Colour", "Red"), ("", "Blue")])
    for text, x in ((label, 50), (name, 150), (f"1.{k}", 250), (f"0.{k}", 310), (f"2.{k}", 360)) if text]
_got = build(_table, rules=[(697, 1.0)])
check("... in a table: all rows of the group have the whole label",
      [c["row_label"] for c in _got if c["col"] == 3 and c["role"] == "body"] == ["Age of guests (years)"] * 4 + ["Colour"] * 2, _got)
check("... and both limits of the interval have their heading",
      {c["header"] for c in _got if c["col"] in (4, 5) and c["role"] == "body"} == {"95% CI"}, _got)

# What the form of numbers says about cells: a whole value and a number
# after it, two decimals, two numbers side by side, an open number
from table_columns import beside_values, number_ends  # noqa: E402
from table_rows import open_numbers  # noqa: E402


def _cuts(text):
    """The parts of a text at the places where a number ends."""
    words, parts = text.split(), [[]]
    for k, word in enumerate(words):
        if k and number_ends(" ".join(words[:k]), " ".join(words[k:])):
            parts.append([])
        parts[-1].append(word)
    return [" ".join(part) for part in parts]


for _text_in, _want in (
        ("0.41** [0.22, 0.60] 0.35 [0.19, 0.51]", ["0.41** [0.22, 0.60]", "0.35 [0.19, 0.51]"]),
        ("48.2 \u00b1 11.5 0.034", ["48.2 \u00b1 11.5", "0.034"]),
        ("12 (24.5) <0.001", ["12 (24.5)", "<0.001"]),
        ("1.15 (95% CI 0.92 to 1.44) 0.21", ["1.15 (95% CI 0.92 to 1.44)", "0.21"]),
        ("3.46 0.52 .018", ["3.46", "0.52", ".018"]),
        ("48.2 \u00b1 11.5 (30 to 71)", ["48.2 \u00b1 11.5 (30 to 71)"]),
        ("1.15 (0.92, 1.44)", ["1.15 (0.92, 1.44)"]), ("(0.92, 1.44)", ["(0.92, 1.44)"]),
        ("2.50 \u20134.30", ["2.50 \u20134.30"]), ("21 350 (44%)", ["21 350 (44%)"]),
        ("0.41 (tertiles 0.22 0.35 0.51)", ["0.41 (tertiles 0.22 0.35 0.51)"]),
        ("12 (24.5) of them", ["12 (24.5) of them"]), ("Model 2 15", ["Model 2 15"])):
    check(f"where the numbers of {_text_in!r} end", _cuts(_text_in) == _want, _cuts(_text_in))


def _close_rows(n):
    """n lines of a label, a value and its interval, and a second value a
    word space behind it, as one piece with its words."""
    lines = [piece("Item", 50, 700), piece("First", 150, 700), piece("Second", 216, 700)]
    for k in range(n):
        words = [("0.4%d" % k, 150, 166), ("[0.2,", 168, 184), ("0.6]", 186, 200), ("0.3%d" % k, 202.4, 218), ("[0.1,", 220, 236), ("0.5]", 238, 252)]
        lines += [piece(f"Label {k}", 50, 684 - 12 * k),
                  dict(piece(" ".join(w[0] for w in words), 150, 684 - 12 * k), right=252, words=words)]
    return lines


_got = build(_close_rows(5), rules=[(697, 1.0)])
check("two whole values a word space apart are two cells",
      [c["text"] for c in _got if c["row"] == 2] == ["Label 0", "0.40 [0.2, 0.6]", "0.30 [0.1, 0.5]"], [c["text"] for c in _got])


def _side(rows, others=()):
    """The columns that one column from 150 to 250 becomes; rows: [(text,
    left), ...] of each line; others: more lines."""
    lines = [[piece(text, x, 600 - 12 * k) for text, x in row] for k, row in enumerate(list(rows) + list(others))]
    return [(round(a), round(b)) for a, b in beside_values([(50, 100), (150, 250)], lines, 8.0)]


_pairs = [[("0.4%d" % k, 150), ("0.3%d" % k, 180)] for k in range(4)]
check("numbers side by side in four lines are two columns", _side(_pairs) == [(50, 100), (150, 166), (180, 250)], _side(_pairs))
check("... in three lines not", _side(_pairs[:3]) == [(50, 100), (150, 250)], _side(_pairs[:3]))
_got = _side(_pairs, [[(".210 / .450", 156)]])
check("... also with a text alone in its line over both", _got == [(50, 100), (150, 166), (180, 250)], _got)
_got = _side(_pairs, [[("1.52 more", 156), ("7", 220)]])
check("... but not when a line of several goes over the gap", _got == [(50, 100), (150, 250)], _got)
_got = _side([[("4%d" % k, 150), ("(3.%d)" % k, 180)] for k in range(4)])
check("... nor when the second is the rest of the first", _got == [(50, 100), (150, 250)], _got)
_got = _side([[("4%d (" % k, 150), ("3.%d)" % k, 180)] for k in range(4)])
check("... or the first is open", _got == [(50, 100), (150, 250)], _got)
_got = _side([[("Yes", 150), ("0.3%d" % k, 180)] for k in range(4)])
check("... nor with a word", _got == [(50, 100), (150, 250)], _got)
_got = _side([[("0.4%d" % k, 150), ("0.3%d" % k, 167)] for k in range(4)])
check("... nor when they nearly touch", _got == [(50, 100), (150, 250)], _got)
_got = _side([row + [("0.2%d" % k, 220)] for k, row in enumerate(_pairs)])
check("... three beside each other are three columns", _got == [(50, 100), (150, 166), (180, 196), (220, 250)], _got)


def _opened(above, below, gap=12, last="0.02"):
    """The texts of the two rows of a table in which a value goes over a line break."""
    rows = [[piece("Age", 50, 600), piece(above, 150, 600)], [piece("Weight", 50, 600 - gap), piece(below, 150, 600 - gap), piece(last, 260, 600 - gap)]]
    return [[p["text"] for p in row] for row in open_numbers(rows, [(50, 100), (150, 210), (260, 290)], 8.0)]


for _above, _below in (("61.50 (52.10,", "70.90)"), ("61.50 (52.10\u2013", "70.90)"), ("61.50 (", "52.10, 70.90)"), ("61.50 \u00b1", "9.40")):
    _got = _opened(_above, _below)
    check(f"the rest of a number goes back to its row ({_above} / {_below})",
          _got == [["Age", _above, _below], ["Weight", "0.02"]], _got)
for _above, _below in (("61.50 (52.10)", "70.90)"), ("61.50 (52.10,", "70.90 (60.1, 80.2)"), ("61.50 \u00b1", "9.40 (3)"), ("61.50", "70.90")):
    _got = _opened(_above, _below)
    check(f"... but not after a whole one, or when more follows ({_above} / {_below})",
          _got == [["Age", _above], ["Weight", _below, "0.02"]], _got)
_broken = [piece("Item", 50, 700), piece("Mean (95% CI)", 150, 700), piece("P", 260, 700)]
for _k, _name in enumerate(("Age", "Height", "Weight")):      # all lines the same distance apart
    _broken += [piece(_name, 50, 684 - 24 * _k), piece(f"{_k}1.50 (52.10,", 150, 684 - 24 * _k), piece(f"0.0{_k}", 260, 684 - 24 * _k),
                piece("70.90)", 150, 672 - 24 * _k)]
_got = body_texts(build(_broken, rules=[(697, 1.0)]))
check("... in a table whose lines are all the same distance apart",
      _got == [[a, f"{k}1.50 (52.10, 70.90)", f"0.0{k}"] for k, a in enumerate(("Age", "Height", "Weight"))], _got)
for _above, _below in (("12.3 \u00b1", "4.5*"), ("12.3 \u00b1", "4.5\u2020")):
    _got = _opened(_above, _below)
    check(f"... with the mark of a note ({_below})", _got == [["Age", _above, _below], ["Weight", "0.02"]], _got)
# 8 points high: the lines of one cell are at most 12.8 points apart, from baseline to baseline
_got = _opened("61.50 (52.10,", "70.90)", gap=12.7)
check("... as far apart as the lines of a cell are", _got == [["Age", "61.50 (52.10,", "70.90)"], ["Weight", "0.02"]], _got)
_got = _opened("61.50 (52.10,", "70.90)", gap=13)
check("... not farther", _got == [["Age", "61.50 (52.10,"], ["Weight", "70.90)", "0.02"]], _got)
_got = _opened("61.50 (52.10,", "70.90)", gap=40)
check("... nor from far below", _got == [["Age", "61.50 (52.10,"], ["Weight", "70.90)", "0.02"]], _got)


# ... a last column with a number in one line, under a heading of its own
_one = [[("48%", 180), ("61.5", 210)], [("44%", 178)], [("45%", 176)]]
_got = _side([[("%", 180), ("Mean", 206)]] + _one)
check("one line of two numbers is enough under two headings", _got == [(50, 100), (150, 192), (206, 250)], _got)
_got = _side(_one)
check("... not without them", _got == [(50, 100), (150, 250)], _got)
_got = _side(_one + [[("%", 180), ("Mean", 206)]])
check("... nor when they stand under the numbers", _got == [(50, 100), (150, 250)], _got)
_got = _side([[("Share of all guests", 160), ("Mean", 240)]] + _one)
check("... nor when their gap is elsewhere", _got == [(50, 100), (150, 250)], _got)
_got = _side([[("n", 170), ("%", 182)]] + _one)
check("... nor when both stand over the first number", _got == [(50, 100), (150, 250)], _got)
_got = _side([[("%", 180), ("7", 206)]] + _one)
check("... nor when one of them is a number", _got == [(50, 100), (150, 250)], _got)

# the indent of the labels as a column of its own
from table_grid import join_indent  # noqa: E402


def _grid(*rows):
    """Cells from rows of (column, text) or (column, text, span)."""
    return [dict(row=r, col=c[0], col_span=(c + (1,))[2], row_span=1, role="header" if r == 1 else "body", text=c[1])
            for r, row in enumerate(rows, 1) for c in row]


_indented = [[(1, "Item", 2), (3, "Group A"), (4, "Group B")], [(1, "Sex")], [(2, "Male"), (3, "31"), (4, "42")]]
_got = [(c["text"], c["col"], c["col_span"]) for c in join_indent(_grid(*_indented))]
check("the indent of the labels is no column", _got == [("Item", 1, 1), ("Group A", 2, 1), ("Group B", 3, 1), ("Sex", 1, 1),
                                                       ("Male", 1, 1), ("31", 2, 1), ("42", 3, 1)], _got)
_got = join_indent(_grid(*_indented) + [dict(row=4, col=1, col_span=4, row_span=1, role="note", text="A note.")])
check("... a note under the table is no label", next(c["col"] for c in _got if c["text"] == "Male") == 1, _got)
_over = _grid(*_indented[:2], _indented[2][:1], [(1, "Age"), (3, "32"), (4, "43")])
next(c for c in _over if c["text"] == "Male")["row_span"] = 2
_got = [(c["text"], c["col"]) for c in join_indent(_over)]
check("... not when a label of two rows stands beside another in its second row",
      ("Male", 2) in _got and ("Age", 1) in _got and ("43", 4) in _got, _got)
_got = [(c["text"], c["col"]) for c in tagged_header(_grid(*_indented))]
check("... in a tagged table too", _got == [("Item", 1), ("Group A", 2), ("Group B", 3), ("Sex", 1), ("Male", 1), ("31", 2), ("42", 3)], _got)
_lines = [piece("Item", 50, 700), piece("Group A", 150, 700), piece("Group B", 230, 700)]
for _k, (_name, _x) in enumerate((("Sex", 50), ("Male", 72), ("Female", 72), ("Age", 50), ("Young", 72), ("Old", 72))):
    _lines += [piece(_name, _x, 684 - 12 * _k)] + ([piece(f"3{_k}", 150, 684 - 12 * _k), piece(f"4{_k}", 230, 684 - 12 * _k)] if _x > 50 else [])
_got = [(c["col"], c["header"], c["row_label"]) for c in build(_lines, rules=[(697, 1.0)]) if c["text"] in ("Old", "45")]
check("... in a table on a page", _got == [(1, "Item", "Old"), (3, "Group B", "Old")], _got)

# a note with numbers side by side, or with wide spaces, is one text
def _with_words(text, x, y, gap=2.0):
    """A piece with the places of its words, gap points apart."""
    words, at = [], x
    for word in text.split():
        words.append((word, at, at + 4.0 * len(word)))
        at += 4.0 * len(word) + gap
    return dict(piece(text, x, y), right=words[-1][2], words=words)


_body = [_with_words(text, x, 700) for text, x in (("Item", 50), ("Group A", 150), ("Group B", 230))]
_body += [_with_words(text, x, 684 - 12 * k) for k in range(5) for text, x in ((f"Label {k}", 50), (f"3{k}", 150), (f"4{k}", 230))]
for _text_of_note, _gap in (("Note: limits of 0.05 0.01 were used for the tests", 2.0), ("Note: each of the halls was seen by two of us", 7.0)):
    _got = [(c["role"], c["text"]) for c in build(_body + [_with_words(_text_of_note, 50, 616, _gap)], rules=[(697, 1.0)]) if c["row"] > 6]
    check(f"a note is one text ({_gap:g} points between its words)", _got == [("note", _text_of_note)], _got)

# a label in the second column, under a group in the first
from table_grid import label_cells  # noqa: E402
_rows = [[(1, "Item"), (2, "Part"), (3, "Rate")], [(1, "Sex")], [(2, "Male"), (3, "31")], [(2, "Female"), (3, "33")]]


def _labels(rows, column):
    return [c["row_label"] for c in label_cells(_grid(*rows)) if c["role"] == "body" and c["col"] == column]


check("under a group row, a text in the second column is the label", _labels(_rows, 3) == ["Male", "Female"], _labels(_rows, 3))
check("... and has none itself", _labels(_rows, 2) == ["", ""], _labels(_rows, 2))
_values = [_rows[0], [(1, "Sex")], [(2, "21"), (3, "31")]]
check("... but not a value", _labels(_values, 3) == [""], _labels(_values, 3))
_groups = [_rows[0], [(1, "Sex"), (2, "Male"), (3, "31")], [(2, "Female"), (3, "33")]]
check("... nor under a label with cells of its own beside it", _labels(_groups, 3) == ["Sex", "Sex"], _labels(_groups, 3))

# Column headings and row labels (December 2026). In these tables every text is made up
def placed(cells, *texts):
    """{text: (row, column, heading, row label)} of the body cells with these texts."""
    return {c["text"]: (c["row"], c["col"], c["header"], c["row_label"]) for c in cells if c["role"] == "body" and c["text"] in texts}


def heading_rows(cells):
    """The texts of each header row, from the left."""
    rows = {}
    for c in sorted((c for c in cells if c["role"] == "header"), key=lambda c: (c["row"], c["col"])):
        rows.setdefault(c["row"], []).append(c["text"])
    return [rows[r] for r in sorted(rows)]


# ... a line of headings of the other columns between the two others
def halfway(between=694, over=(("Age of the guest", 208),), lower=(("5-8", 200), ("9-12", 260), ("13-16", 320)), side=(("Hall", 50), ("Trend", 380))):
    """Headings of the four columns of values: a line at 700, the lower one at 688, and one between."""
    line = [piece(text, x, 700) for text, x in over] + [piece(text, x, between) for text, x in side] + [piece(text, x, 688) for text, x in lower]
    line += [piece(text, x, 676 - 12 * k) for k in range(5) for text, x in ((f"Ward {k}", 50), *((f"{k + 1}{c}.5", 140 + 60 * c) for c in range(1, 5)))]
    cells = build(line, rules=[(686, 1.0)])
    return [next(c["header"] for c in cells if c["text"] == f"1{k}.5") for k in range(1, 5)]


_got = halfway(over=(("Age of the guest", 236),))
check("a heading stands over all the headings of the lower line, when a line between them names the other columns",
      _got == ["Age of the guest / 5-8", "Age of the guest / 9-12", "Age of the guest / 13-16", "Trend"], _got)
_got = halfway(over=(("Age", 264),), lower=(("5-8", 200), ("9-12", 260), ("13-16", 320)))
check("... also a short one over the middle one of three", _got == ["Age / 5-8", "Age / 9-12", "Age / 13-16", "Trend"], _got)
_got = halfway(over=(("Age", 264),), side=(("Hall", 50), ("Trend", 380), ("only", 264)))
check("... not when the line between names one of them", _got == ["5-8", "Age only / 9-12", "13-16", "Trend"], _got)
_got = halfway(over=(("Age", 264),), between=700)
check("... not when they stand in the line of the heading", _got == ["5-8", "Age / 9-12", "13-16", "Trend"], _got)


def over_labels(x):
    """The headings of the labels (a wide column) and of the values: "Hall" at x in the line at 700, all columns but the last named at 688."""
    line = [piece("Hall", x, 700), piece("p", 420, 694)] + [piece(text, at, 688) for text, at in (("Ward of the town", 50), ("5-8", 300), ("9-12", 360))]
    line += [piece(text, at, 676 - 12 * k) for k in range(5)
             for text, at in ((f"The rooms on the way to the old library, number {k}", 50), (f"{k + 1}1.5", 300), (f"{k + 1}2.5", 360), (f"{k + 1}3.5", 415))]
    return heading_rows(build(line, rules=[(686, 1.0)])), [c["header"] for c in build(line, rules=[(686, 1.0)]) if c["text"] in ("11.5", "12.5")]


_got = over_labels(204)
check("... nor one in the middle of the table over the column of labels",
      _got == ([["Hall"], ["p"], ["Ward of the town", "5-8", "9-12"]], ["5-8", "9-12"]), _got)
_got = halfway(over=(("Age", 324),))
check("... nor one over the last of them", _got == ["5-8", "9-12", "Age / 13-16", "Trend"], _got)

# ... the one heading of the first line at the left edge, over a rule across the table
def first_line(text, x=50, y=700, rules=((697, 1.0), (680, 1.0)), above=()):
    line = [*above, piece(text, x, y)] + [piece(name, at, 684) for name, at in (("Hall", 50), ("Tea", 150), ("Milk", 250))]
    line += [piece(value, at, 668 - 12 * k) for k in range(5) for value, at in ((f"Ward {k}", 50), (f"1{k}.5", 150), (f"2{k}.5", 250))]
    return next(c["header"] for c in build(line, rules=rules) if c["text"] == "20.5")


_got = first_line("Guests of the year")
check("one heading at the left edge over a rule across the table is the heading of all columns", _got == "Guests of the year / Milk", _got)
_got = first_line("Guests of the year", rules=((680, 1.0),))
check("... not without the rule", _got == "Milk", _got)
_got = first_line("Hall", y=700, above=[piece("Drinks", 188, 712)], rules=((697, 1.0), (680, 1.0)))
check("... nor in a later line", _got == "Drinks / Milk", _got)

# ... the second header row over two lines, the first of which names one column
_lines = [(712, ((190, "Women"), (396, "Men"))), (700, ((260, "Other group"),)),
          (691, ((50, "Hall"), (150, "First group n = 14"), (260, "n = 24"), (350, "First group n = 21"), (460, "Other group n = 23")))]
_lines += [(679 - 12 * k, ((50, f"Ward {k}"), (150, f"1{k}.5 (3, 4)"), (260, f"2{k}.5 (3, 4)"), (350, f"3{k}.5 (3, 4)"), (460, f"4{k}.5 (3, 4)"))) for k in range(5)]
_got = placed(build([piece(text, x, y, size=6.5, char=3.5) for y, line in _lines for x, text in line], rules=[(y, 1.0) for y in (722, 710, 688, 676, 664, 652, 640, 628)]),
              "22.5 (3, 4)", "42.5 (3, 4)")
check("a header row whose lines are joined with the rows of the body is one too",
      [v[2].split(" / ")[-1] for v in _got.values()] == ["Other group n = 24", "Other group n = 23"], _got)

# ... names that look like values, once for each half of the table
_halves = [("", "Men of the whole town, all ages", "", "Women of the whole town, all", ""), ("", "z2", "df", "z2", "df")] + [(f"Ward {k}", f"{k}.1", f"{k}2", f"{k}.3", f"{k}4") for k in range(1, 6)]
_wide_names = [text for text in _halves[0] if text]
_symbols = [tuple("\u03c72" if text == "z2" else text for text in row) for row in _halves]


def built(rows, step=12, xs=(50, 200, 300, 400, 500, 600), rules=((697, 1.0),), **more):
    return build([piece(text, x, 700 - step * n) for n, row in enumerate(rows) for text, x in zip(row, xs) if text], rules=rules, **more)


_got = heading_rows(built(_symbols))
check("a line that names the same things twice, without a label, is a header row", _got == [_wide_names, ["\u03c72", "df", "\u03c72", "df"]], _got)
for _pair in (("Yes", "No"), ("Ref", "NS")):
    _got = heading_rows(built([_symbols[0], ("", *_pair, *_pair)] + _symbols[2:]))
    check(f"... not when they are values: {_pair}", _got == [_wide_names], _got)
_got = heading_rows(built([_symbols[0], ("", "Tea", "Milk", "Tea", "Milk")] + [(f"Ward {k}", "often", "seldom", "often", "never") for k in range(1, 6)]))
check("... nor when no values stand under them", _got == [_wide_names], _got)
_got = heading_rows(built([_symbols[0], ("", "\u03c72", "df", "\u03c73", "df")] + _symbols[2:]))
check("... not when the halves differ", _got == [_wide_names], _got)
_got = heading_rows(built([_symbols[0], ("", "31", "42", "31", "42")] + _symbols[2:]))
check("... nor numbers", _got == [_wide_names], _got)

_asked = [("Hall", "Asked", ""), ("", "No (n (%))", "Yes (n (%))")] + [(f"Ward {k}", f"{k}1 (2{k})", f"{k}2 (3{k})") for k in range(1, 6)]
_got = heading_rows(built(_asked))
check("\"Yes (n (%))\" is a heading", _got == [["Hall", "Asked"], ["No (n (%))", "Yes (n (%))"]], _got)
_got = heading_rows(built([_asked[0], ("", "No (12)", "Yes (13)")] + _asked[2:]))
check("... \"Yes (13)\" is a value", _got == [["Hall", "Asked"]], _got)

# ... the last line of the headings, under the rule, in a table of words
def last_line(*row, after="Ward 1"):
    rows = [("Hall", "Reason for", "Remark"), row, (after, "To read", "None")] + [(f"Ward {k}", "To meet others", "Asked twice") for k in range(2, 6)]
    cells = grid(built(rows))
    last = max(r for r, _ in cells)
    return [cells[last, c]["header"] for c in (1, 2, 3)]


_got = last_line("", "the visit", "")
check("a line without a label that goes on with a heading belongs to the headings", _got == ["Hall", "Reason for / the visit", "Remark"], _got)
_got = last_line("", "the visit", "(all)")
check("... also with a bracket alone beside it", _got == ["Hall", "Reason for / the visit", "Remark / (all)"], _got)
for _name, _row in (("one that starts with a capital", ("", "The visit", "")), ("one with words behind a bracket", ("", "the visit", "(all) halls")),
                    ("one with a label", ("All", "the visit", ""))):
    _got = last_line(*_row)
    check(f"... not {_name}", _got == ["Hall", "Reason for", "Remark"], _got)
_got = last_line("men", "the visit", "")
check("... nor one with a label in small letters", _got == ["Hall", "Reason for", "Remark"], _got)
_got = last_line("", "(12)", "(13)")
check("... nor values in brackets", _got == ["Hall", "Reason for", "Remark"], _got)
_got = last_line("", "the visit", "", after="")
check("... nor one with another line without a label under it", _got == ["Hall", "Reason for", "Remark"], _got)

# ... labels in the middle of three or five rows
def in_the_middle(*sizes, label=lambda k: f"Hall {k}"):
    """[(heading, row label) of the last column] of a table whose first column names blocks of these numbers of rows."""
    rows = [("Hall", "Drink", "Cups")]
    for k, size in enumerate(sizes, 1):
        rows += [(label(k) if r == size // 2 else "", f"Drink {k}{r}", f"{k}{r}.5") for r in range(size)]
    cells = built(rows)
    return {c["text"]: c["row"] for c in cells if c["col"] == 1 and c["role"] == "body"}, {c["text"]: c["row_span"] for c in cells if c["col"] == 1 and c["role"] == "body"}


_got = in_the_middle(3, 5, 3)
check("labels beside the middle one of three or five rows stand for all of them",
      _got == ({"Hall 1": 2, "Hall 2": 5, "Hall 3": 10}, {"Hall 1": 3, "Hall 2": 5, "Hall 3": 3}), _got)
_got = in_the_middle(1, 3, 3)
check("... not when the first row has a label of its own", _got[0].get("Hall 1") == 2 and _got[1]["Hall 2"] == 1, _got)

_got = in_the_middle(3, 1, 3)
check("... nor when a label has one row", _got[1] == {"Hall 1": 1, "Hall 2": 1, "Hall 3": 1}, _got)
_got = in_the_middle(3, 3, 3, 2)
check("... nor when a row is left over", _got[1] == {"Hall 1": 1, "Hall 2": 1, "Hall 3": 1, "Hall 4": 1}, _got)

_got = in_the_middle(3, 3, 3, 1, label=lambda k: f"Hall {k}" if k < 4 else "")
check("... nor when a row without a label follows", _got[1] == {"Hall 1": 1, "Hall 2": 1, "Hall 3": 1}, _got)

# ... the number of a reference under a label, and a bracket half a line under one
_cited = [("Study", "Year", "Note")] + [row for k in range(1, 6) for row in (
    (f"Author {k} et al.", f"200{k}", f"All of hall {k} came."), (f"[{k}]", "", f"They came in week {k}."))]
_got = [[text for _, text in sorted((c["col"], c["text"]) for c in built(_cited) if c["row"] == r)] for r in (2, 3)]
check("the number of a reference goes on with the label above it, beside further lines of a cell",
      _got == [[f"Author {k} et al. [{k}]", f"200{k}", f"All of hall {k} came. They came in week {k}."] for k in (1, 2)], _got)
_numbers = [("Study", "Year", "Note")] + [(f"[{k}]", f"200{k}", f"Hall {k}") for k in range(1, 6)]
_got = [c["row"] for c in built(_numbers, step=10) if c["col"] == 1 and c["role"] == "body"]
check("... not a number with cells of its own in all columns", _got == [2, 3, 4, 5, 6], _got)
_numbers = [_numbers[0]] + [row for k in range(1, 5) for row in ((f"Author {k}", f"200{k}", f"Hall {k}"), (f"[{k}]", f"201{k}", f"Ward {k}"))]
_got = [c["row"] for c in built(_numbers, step=10) if c["col"] == 1 and c["role"] == "body"]
check("... also under a name", _got == [2, 3, 4, 5, 6, 7, 8, 9], _got)
from table_rows import wrapped_labels  # noqa: E402


def label_rows(*rows):
    """The texts of the rows after wrapped_labels: rows of (distance to the row above, texts), 8 points high."""
    out, y = [], 700
    for down, texts in rows:
        y -= down
        out.append([piece(text, x, y) for text, x in zip(texts, (50, 150, 250)) if text])
    return [[p["text"] for p in row] for row in wrapped_labels(out, [(50, 140), (150, 240), (250, 340)], 8.0)]


_after = [(16, ("Ward 1", "11", "12")), (16, ("Ward 2", "21", "22"))]
_got = label_rows((0, ("Smith et al.", "2001", "Hall")), (10, ("[1]", "2002", "Ward")), *_after)
check("... a number in the label's column is not joined with a full row above it", _got[1] == ["[1]", "2002", "Ward"], _got)
_got = label_rows((0, ("Weight",)), (4.7, ("(all)", "61.5", "62.5")), *_after)
check("a bracket beside values, half a line under a label, goes on with the label", _got[0] == ["Weight", "(all)", "61.5", "62.5"], _got)
_got = label_rows((0, ("Weight",)), (10, ("(all)", "61.5", "62.5")), *_after)
check("... not a full line under it", _got[:2] == [["Weight"], ["(all)", "61.5", "62.5"]], _got)

# ... a row whose label and texts all go on
_names = [("Plant", "Use", "Part")] + [row for k, (a, b) in enumerate((("Rosa", "canina"), ("Salix", "alba"), ("Malus", "domestica"), ("Tilia", "cordata"))) for row in (
    (a, "Decoction or", f"Leaf {k}"), (b, "maceration", ""))]
_got = [[text for _, text in sorted((c["col"], c["text"]) for c in built(_names) if c["row"] == r)] for r in (2, 3)]
check("a row with a label goes on with the one above when all its texts do",
      _got == [["Rosa canina", "Decoction or maceration", "Leaf 0"], ["Salix alba", "Decoction or maceration", "Leaf 1"]], _got)
_own = [tuple({"maceration": "Maceration", "Decoction or": "Decoction"}.get(text, text) for text in row) for row in _names]
_got = len({c["row"] for c in built(_own) if c["role"] == "body"})
check("... not when one starts with a capital, and nothing above it asks for more", _got == 8, _got)
_full = [row if row[2] else (*row[:2], "root") for row in _names]
_got = len({c["row"] for c in built(_full) if c["role"] == "body"})
check("... nor when all columns are filled again", _got == 8, _got)
_new = [(*_names[0], "Season", "Yield")] + [(*row, *(("Summer", "") if row[2] else ("", "low"))) for row in _names[1:]]
_got = len({c["row"] for c in built(_new) if c["role"] == "body"})
check("... nor with a text under none", _got == 8, _got)
_got = len({c["row"] for c in built(_names, step=20) if c["role"] == "body"})
check("... nor from further below", _got == 8, _got)

# ... an indent whose labels are mostly ages
_ages = [[(1, "Item", 2), (3, "Group A"), (4, "Group B")], [(1, "Sex")], [(2, "Male"), (3, "31"), (4, "42")], [(2, "Female"), (3, "33"), (4, "44")], [(1, "Age")],
         *([(2, f"{k}0-{k}9"), (3, f"5{k}"), (4, f"6{k}")] for k in range(2, 7))]
_got = [c["col"] for c in join_indent(_grid(*_ages)) if c["text"] in ("Male", "20-29", "52")]
check("an indent is no column though most labels in it are ages", _got == [1, 1, 2], _got)
_got = [c["col"] for c in join_indent(_grid(*_ages[:2], *_ages[4:])) if c["text"] in ("20-29", "52")]
check("... not when there are no names among them", _got == [2, 3], _got)
_got = [c["col"] for c in join_indent(_grid(*_ages[:5], *([row[0]] for row in _ages[5:]))) if c["text"] in ("Male", "20-29")]
check("... nor when most have no cell to the right", _got == [2, 2], _got)


# ... tagged tables: what the tags leave out is taken from the positions
def tagged_cells(rows, tags, cut=0, later=False, rules=((677, 1.0),)):
    """cells_from_tags for rows of (x, text): tags gives (column, column
    span, header) for each text; the first cut rows are not tagged. The
    table rebuilt from positions is given too. None for a text without a
    tag."""
    lines, cells, pieces, mark = [], [], [], 0
    for r, (row, tag) in enumerate(zip(rows, tags), 1):
        for (x, text), tagged in zip(row, tag):
            ln = text_line(text, x, 712 - 12 * r, 8)
            number = -1 if r <= cut else mark
            ln.chars = [(*ch[:5], mark) for ch in ln.chars]
            lines.append(ln)
            pieces.append(piece(text, x, 704 - 12 * r))
            if r > cut and tagged:
                col, span, head = tagged
                cells.append(dict(row=r - cut, col=col, row_span=1, col_span=span, head=head, th=head, mcids={number}))
            mark += 1
    from_places = build(pieces, rules=rules)
    return cells_from_tags(lines, [cells], list(range(mark)), from_places, later), from_places


_powers = [[(50, "Hall"), (200, "Seeds")]] + [[(50, f"Ward {k}"), (200, f"{k} x 10^5")] for k in range(1, 5)]


def without_index(line):
    """The line with its "^" as the PDF reader puts it in: with no place in pdfium's list."""
    line.chars = [(*c[:5], -1) if c[0] == "^" else c for c in line.chars]
    return line


_lines = [without_index(ln) for ln in (text_line(text, x, 712 - 12 * r, 8) for r, row in enumerate(_powers, 1) for x, text in row)]
for _n, _ln in enumerate(_lines):
    _ln.chars = [(*c[:5], _n if c[5] >= 0 else -1) for c in _ln.chars]
_got = cells_from_tags(_lines, [[dict(row=n // 2 + 1, col=n % 2 + 1, row_span=1, col_span=1, head=n < 2, th=n < 2, mcids={n})
                                 for n in range(len(_lines))]], list(range(len(_lines))))
check("tagged table: the mark of a power, which has no tag, stays in its cell",
      [c["text"] for c in _got if c["col"] == 2] == ["Seeds"] + [f"{k} x 10^5" for k in range(1, 5)], _got)

_over_two = [[(50, "Hall"), (238, "Drinks")], [(200, "Tea"), (300, "Milk")]] + [[(50, f"Ward {k}"), (200, f"{k}.1"), (300, f"{k}.5")] for k in range(1, 6)]
_plain = [[(1, 1, True), (2, 1, True)], [(2, 1, True), (3, 1, True)]] + [[(1, 1, False), (2, 1, False), (3, 1, False)]] * 5
_got = placed(tagged_cells(_over_two, _plain)[0], "3.1", "3.5")
check("a heading whose tag has no span stands over the columns that it has on the page",
      [v[2] for v in _got.values()] == ["Drinks / Tea", "Drinks / Milk"], _got)
_wide_rows = [[(296, "Drinks")], [(50, "Hall"), (500, "Trend")], [(200, "Tea"), (300, "Milk"), (400, "Soup")]] + [
    [(50, f"Ward {k}"), (200, f"{k}.1"), (300, f"{k}.5"), (400, f"{k}.7"), (500, f"{k}.9")] for k in range(1, 6)]
for _span_of_tag, _columns_of_it in ((1, 3), (2, 2)):
    _tags = [[(2, _span_of_tag, True)], [(1, 1, True), (5, 1, True)], [(c, 1, True) for c in (2, 3, 4)]] + [[(c, 1, False) for c in (1, 2, 3, 4, 5)]] * 5
    _got = placed(tagged_cells(_wide_rows, _tags, rules=((665, 1.0),))[0], "3.1", "3.5", "3.7", "3.9")
    check(f"... {'also over three' if _span_of_tag == 1 else 'but a span in the tag is kept'}",
          sum("Drinks" in v[2] for v in _got.values()) == _columns_of_it, _got)
_title = [[(50, "Guests of the year")], [(50, "Hall"), (200, "Tea"), (300, "Milk")]] + _over_two[2:]
_title_tags = [[(1, 1, True)], [(1, 1, True), (2, 1, True), (3, 1, True)]] + _plain[2:]
_got = placed(tagged_cells(_title, _title_tags, rules=((701 - 12, 1.0), (701 - 24, 1.0)))[0], "3.1", "3.5")
check("... and one over the whole table", [v[2] for v in _got.values()] == ["Guests of the year / Tea", "Guests of the year / Milk"], _got)

_simple = [[(50, "Hall"), (200, "Tea"), (300, "Milk")]] + [[(50, f"Ward {k}"), (200, f"{k}.1"), (300, f"{k}.5")] for k in range(1, 7)]
_body_tags = [[(1, 1, True), (2, 1, True), (3, 1, True)]] + [[(1, 1, False), (2, 1, False), (3, 1, False)]] * 6
_got, _places = tagged_cells(_simple, _body_tags, cut=1)
check("a tagged table without its headings: the table from the positions is used (None)", _got is None and _places, _got)
_got, _ = tagged_cells(_simple, _body_tags, cut=1, later=True)
check("... not for a later part of a table", _got is not None and [(c["text"], c["role"]) for c in _got if c["col"] == 1] == [
    ("Hall", "header"), *((f"Ward {k}", "body") for k in range(1, 7))], _got)
check("... whose headings come from the page", placed(_got, "2.1", "2.5") == {"2.1": (3, 2, "Tea", "Ward 2"), "2.5": (3, 3, "Milk", "Ward 2")}, _got)
_got, _ = tagged_cells(_simple, [[(1, 1, True), (2, 1, True), (2, 1, True)]] + [[(1, 1, False), (2, 1, False), (2, 1, False)]] * 6, cut=1, later=True)
check("... unless the page shows more columns than the tags: then all of it does", _got is None, _got)

# ... the tags leave out cells
from pdf_tags import _leaves_out  # noqa: E402
_whole = [cell(r, c, f"{name} {10 + r}") for r in range(1, 11) for c, name in enumerate(("Hall", "Tea", "Milk", "Bread"), 1)]
_got = [_leaves_out(_whole[n:], _whole) for n in (0, 1, 2, 8)]
check("tags without the text of two cells or more leave cells out", _got == [False, False, True, True], _got)
_body = (1, 1, False), (2, 1, False), (3, 1, False)
_got = [tagged_cells(_simple, [_body_tags[0], *[_body] * 3, (*_body[:2], last), (*_body[:2], None), _body])[0] is None for last in (_body[2], None)]
check("... then the table from the positions is used", _got == [False, True], _got)
_long = _whole + [cell(11, 1, "The guests of the hall came in the morning and had their tea. " * 12)]
check("... not two short cells of a table with long texts", not _leaves_out(_long[2:], _long), "")
_got = _leaves_out([dict(c, text=c["text"].replace(" ", "")) for c in _whole], [dict(c, text=c["text"].upper() + ".") for c in _whole])
check("... nor other spaces, capitals and stops", not _got, _got)
_got, _ = tagged_cells(_simple, _body_tags)
check("... nor when the headings are tagged", _got is not None and heading_rows(_got) == [["Hall", "Tea", "Milk"]], _got)

_shifted = [[(1, 1, True), (2, 1, True)], *[[(1, 1, False), (1, 1, False)]] * 6]
_got, _places = tagged_cells([row[:2] for row in _simple], _shifted)
check("tags that put two cells of a row in the first column are not used", _got is None and _places, _got)

# ... by hand: which spans are taken over
from pdf_tags import spans_from_grid, untagged_head  # noqa: E402


def spanned(tagged, places, width=6):
    """[(column, columns, text)] of the header row tagged, each a (column, text) of one column, with the spans of places.
    width: the columns of the tagged table; the grid has six."""
    cells = [cell(1, c, text, role="header") for c, text in tagged] + [cell(2, width, "7")]
    spans_from_grid(cells, [cell(1, c, text, role="header", span=n) for c, n, text in places] + [cell(2, 6, "7")], {id(c) for c in cells})
    return [(c["col"], c["col_span"], c["text"]) for c in cells if c["row"] == 1]


for _name, _tagged_row, _places, _expected in (
        ("a heading with a free column beside it takes both, the empty cell goes", [(1, "Hall"), (2, "Tea"), (3, "")], [(2, 2, "Tea")], [(1, 1, "Hall"), (2, 2, "Tea")]),
        ("not when a heading stands there", [(1, "Hall"), (2, "Tea"), (3, "Milk")], [(2, 2, "Tea")], [(1, 1, "Hall"), (2, 1, "Tea"), (3, 1, "Milk")]),
        ("not from another heading", [(1, "Hall"), (2, "Tea"), (3, "")], [(2, 2, "Milk")], [(1, 1, "Hall"), (2, 1, "Tea"), (3, 1, "")]),
        ("not over the labels and a part of the columns", [(1, ""), (2, "Tea")], [(1, 2, "Tea")], [(1, 1, ""), (2, 1, "Tea")]),
        ("over the labels and all columns", [(1, "Tea")], [(1, 6, "Tea")], [(1, 6, "Tea")])):
    _got = spanned(_tagged_row, _places)
    check(f"spans from the page: {_name}", _got == _expected, _got)
_got = [spanned([(1, "Hall"), (2, "Tea"), (3, "")], [(2, 4, "Tea")], 3), spanned([(1, "Hall"), (2, "Tea"), (3, "")], [(2, 2, "Tea")], 7)]
check("... not from a grid with more columns or fewer", _got == [[(1, 1, "Hall"), (2, 1, "Tea"), (3, 1, "")]] * 2, _got)
_top = [text_line(text, 50, 700 - 12 * k, 8) for k, text in enumerate(("Hall Tea", "Ward 11"))]
_got = [untagged_head(_top, inside, [cell(1, c, text, role="header") for c, text in enumerate(names, 1)])
        for inside, names in (([0, 6], ("Hall", "Tea")), ([7, 6], ("Hall", "Tea")), ([0, 6], ("Hall", "Milk")), ([0, 6], ("Hall",)), ([0, 6], ()))]
check("headings without a tag: two or more, all of them above the first line with a tag", _got == [True, False, False, False, False], _got)

# ... a table that goes on on the next page, where the headings are printed again without a tag
def on_two_pages(caption):
    """The tables of a tagged PDF: a table on page 1, its next part on page 2."""
    pages, trees = [], {}
    for n in (0, 1):
        page = [("text", 72, 740, 10, "We found many halls in the town. Table 1 lists them all.")] if n == 0 else []
        page += [("text", 72, 712, 9, "Table 1. Made-up halls")] if n == 0 else [("text", 72, 712, 9, caption)] if caption else []
        page += [("rect", 72, 704, 300, 0), ("rect", 72, 688, 300, 0)]
        page += [marked(k, x, 692, text) if n == 0 else ("text", x, 692, 8, text) for k, (x, text) in enumerate(((72, "Hall"), (172, "Cups"), (272, "Guests")))]
        tree = [[("TH", 0), ("TH", 1), ("TH", 2)]] if n == 0 else []
        for k in range(1, 7):
            m = 3 * k
            page += [marked(m, 72, 688 - 12 * k, f"Ward {n}{k}"), marked(m + 1, 172, 688 - 12 * k, f"{k}{n}"), marked(m + 2, 272, 688 - 12 * k, f"{k}{n}5")]
            tree.append([("TD", m), ("TD", m + 1), ("TD", m + 2)])
        page += [("rect", 72, 610, 300, 0), ("text", 72, 560, 10, "The halls were small and the guests were many in this town."),
                 ("text", 72, 546, 10, "We tell of each of them in turn in the sections below here.")]
        pages.append(page)
        trees[n] = [tree]
    calls = []
    keep = pdf_tables.cells_from_tags
    pdf_tables.cells_from_tags = lambda *args: calls.append(keep(*args)) or calls[-1]
    try:
        with tempfile.TemporaryDirectory() as tmp:
            pdf, found = Path(tmp) / "a.pdf", []
            make_layout_pdf(pdf, pages, tables=trees)
            extract_sentences(pdf, tables=found)
    finally:
        pdf_tables.cells_from_tags = keep
    return found, [c is not None for c in calls]


import pdf_tables  # noqa: E402
_found, _used = on_two_pages("")
_got = placed(_found[1]["cells"], "315") if len(_found) > 1 else _found
check("the next part of a tagged table keeps its tags, with the headings of the first part",
      _used == [True, True] and _got == {"315": (4, 3, "Guests", "Ward 13")}, (_used, _got))

# ... the rows with the most cells have no label: a text left of them is the label
_unlabelled = [[(50, "Hall"), (150, "Tea"), (250, "Milk"), (350, "Soup")]] + [
    row for k in range(1, 5) for row in ([(50, f"Ward {k}"), (150, f"{k}.1")], [(150, f"{k}.2"), (250, f"{k}.3"), (350, f"{k}.4")])]
_columns = [[(1, 1, False), (2, 1, False)], [(2, 1, False), (3, 1, False), (4, 1, False)]] * 4
_got, _ = tagged_cells(_unlabelled[1:], _columns)
_got = {c["text"]: c["col"] for c in _got or [] if c["text"] in ("Ward 2", "2.1", "2.2", "2.4")}
check("in a tagged table, a text left of the columns is a label of its own column", _got == {"Ward 2": 1, "2.1": 2, "2.2": 2, "2.4": 4}, _got)

# ---- lines in short strokes, vertical lines, header rows ----
from table_columns import boxed_columns, cut_at_sides  # noqa: E402
from table_heads import boxed_spans  # noqa: E402


def drawn_lines(operators):
    """The lines of a page with these drawing operators, rounded."""
    import pypdfium2
    with tempfile.TemporaryDirectory() as tmp:
        pdf = Path(tmp) / "a.pdf"
        make_layout_pdf(pdf, [[("raw", operators)]])
        doc = pypdfium2.PdfDocument(pdf)
        lines, _ = pdf_tables.rules_and_fills(doc[0])
        doc.close()
    return sorted({tuple(round(v) for v in line) for line in lines})


def strokes(*ends):
    """Black lines, half a point wide, from (a, b) to (c, d)."""
    return "0 0 0 rg " + " ".join(f"{a} {b} {c - a or 0.5} {d - b or 0.5} re f" for a, b, c, d in ends)


_got = drawn_lines(strokes((50, 700, 70, 700), (70, 700, 95, 700), (95, 700, 115, 700)))
check("strokes that are each too short for a rule are one rule when they touch", [(a, c) for a, _, c, _ in _got] == [(50, 115)], _got)
_got = drawn_lines(strokes((50, 700, 70, 700), (80, 700, 100, 700)))
check("... and two when there is a gap between them", [(a, c) for a, _, c, _ in _got] == [(50, 70), (80, 100)], _got)
_got = drawn_lines(strokes((60, 600, 60, 612), (60, 612, 60, 624), (60, 624, 60, 636)))
check("... also strokes one above the other", [(b, d) for _, b, _, d in _got] == [(600, 636)], _got)
_got = drawn_lines(strokes((50, 700, 55, 700)))
check("one stroke of five points is no line", _got == [], _got)
_got = drawn_lines(strokes((50, 700.2, 70, 700.2), (70, 700.3, 95, 700.3)))
check("strokes that are level but for a tenth of a point are one line, wherever they stand", [(a, c) for a, _, c, _ in _got] == [(50, 95)], _got)
_got = drawn_lines(strokes((50, 700, 70, 700), (70, 701.5, 95, 701.5)))
check("... not when one is 1.5 points higher", [(a, c) for a, _, c, _ in _got] == [(50, 70), (70, 95)], _got)
_got = drawn_lines(strokes((50, 700, 130, 700), (130, 700, 200, 700), (50, 600, 70, 600)))
check("two long lines are not joined here", [(a, c) for a, b, c, _ in _got if b == 700] == [(50, 130), (130, 200)], _got)
_wide = [piece("x" * 70, 30, 700 - 12 * k) for k in range(3)] + [piece("y" * 62, 72, 664 - 12 * k) for k in range(3)]
_got = boxed_columns([(20, 150), (160, 330)], _wide, [(175, 600, 710), (190, 600, 710)], 8)
check("where every piece lies across a vertical line, the columns stay as they are", _got == [(20, 150), (160, 330)], _got)
_got = drawn_lines(strokes((50, 700, 130, 700), (130, 700, 150, 700)))
check("a short stroke makes the long one beside it longer", (50, 150) in [(a, c) for a, _, c, _ in _got], _got)
_band = "q 0.5 0.6 0.7 rg 50 650 200 20 re f 50 670 25 1 re f Q"
_got = drawn_lines(_band)
check("the edge of a coloured band, in its colour, is no line", _got == [], _got)
_got = drawn_lines(_band + " q 0.5 0.6 0.7 rg 50 600 25 1 re f Q")
check("... but one in this colour away from the band is", len(_got) == 1 and _got[0][1] in (599, 600), _got)

# a table in boxes: vertical lines at 45, 95, 145, 195, 245, 295; the one at
# 145 and the one at 245 start under the first line of headings
_sides = [(x, 640, 718) for x in (45, 95, 195, 295)] + [(x, 640, 704) for x in (145, 245)]
_boxes = [piece("Spring", 164, 707), piece("Autumn", 264, 707),
          piece("Oak", 98, 693), piece("Elm", 148, 693), piece("Fir", 198, 693), piece("Ash", 248, 693)]
for _k in range(4):
    _boxes += [piece(text, x, 680 - 11 * _k) for text, x in
               ((f"Plot {_k + 1}", 50), (f"1{_k}", 98), (f"2{_k}", 148), (f"3{_k}", 198), (f"4{_k}", 248))]
_g = grid(build(_boxes, rules=[(690, 1.0)], sides=_sides))
_got = [(_g[1, c]["text"], c, _g[1, c]["col_span"]) for c in range(1, 6) if (1, c) in _g]
check("a heading at the right of its box stands over all columns of the box",
      _got == [("Spring", 2, 2), ("Autumn", 4, 2)], _got)
_got = {c["text"]: c["header"] for c in build(_boxes, rules=[(690, 1.0)], sides=_sides) if c["text"] in ("10", "43")}
check("... so each value has both of its headings", _got == {"10": "Spring / Oak", "43": "Autumn / Ash"}, _got)
_got = pdf_tables.table_cells([text_line(p["text"], p["left"], p["top"], 8) for p in _boxes],
                              [(45, 690, 295, 690.5)] + [(x, low, x + 0.5, high) for x, low, high in _sides])
_got = {c["text"]: c["header"] for c in _got if c["text"] in ("10", "43")}
check("... also from the lines drawn on the page", _got == {"10": "Spring / Oak", "43": "Autumn / Ash"}, _got)
_five = [(50, 70), (98, 110), (148, 160), (198, 210), (248, 260)]      # the columns
_got = [boxed_spans(_boxes[:1], _five, sides, 8.0) for sides in (_sides, [(x, 640, 718) for x in (45, 295)])]
check("... which the box around the whole table does not tell", [list(g.values()) for g in _got] == [[(2, 2)], []], _got)

# long texts beside each other leave no gap of white: the line shows the columns
_long = []
for _k in range(5):
    _long += [piece("abcdefghi" if _k % 2 else "abc", 50, 680 - 11 * _k), piece("abcdefghi" if _k % 2 else "abcdefg", 87 if _k % 2 else 82, 680 - 11 * _k),
              piece("xy", 150, 680 - 11 * _k)]
_lines = [(84.5, 630, 690), (140, 630, 690)]
_got = sorted({c["col"] for c in build([dict(p, right=min(p["right"], 84)) if p["left"] == 50 else dict(p, left=max(p["left"], 85)) for p in _long], sides=_lines)})
check("vertical lines show the columns", _got == [1, 2, 3], _got)
_worded = dict(piece("one two", 98, 700), right=126, words=[("one", 98, 112), ("two", 114, 126)])
_got = [[(p["text"], p["left"], p["right"]) for p in cut_at_sides([_worded], [line])]
        for line in ((113, 670, 712), (105, 670, 712), (113, 670, 690))]
check("a text over a vertical line is two cells", _got[0] == [("one", 98, 112), ("two", 114, 126)], _got[0])
check("... but no word is cut", _got[1] == [("one two", 98, 126)], _got[1])
check("... nor by a line that ends below it", _got[2] == [("one two", 98, 126)], _got[2])
_got = {c["text"] for c in build([piece("Oak", 50, 700 - 11 * k) for k in range(3)] + [dict(
    _worded, bottom=700 - 11 * k, top=708 - 11 * k) for k in range(3)], sides=[(80, 670, 712), (113, 670, 712)])}
check("... in a table", _got == {"Oak", "one", "two"}, _got)

# a row that stands over the row with all the names
_names = [piece("Views of the visitors", 50, 720), piece("1.", 38, 720, char=3),
          piece("Item", 100, 700), piece("Age", 300, 700),
          piece("No.", 38, 688), piece("Answer", 100, 688), piece("North", 150, 688), piece("South", 200, 688),
          piece("p", 250, 688), piece("Median", 300, 688)]
for _k in range(4):
    _names += [piece(text, x, 674 - 11 * _k) for text, x in
               ((f"1.{_k + 1}", 38), ("Often", 100), (f"1{_k}", 150), (f"2{_k}", 200), (f"0.{_k}", 250), (f"3{_k}", 300))]
_got = {c["text"]: c["role"] for c in build(_names, rules=[(716, 1.0), (697, 1.0), (684, 1.0)])}
check("a row of headings over the row that names every column is in the header",
      [_got[t] for t in ("Item", "Age", "No.", "Median")] == ["header"] * 4 and _got["Often"] == "body", _got)

# classes of values as the names of columns
def classes(first):
    """Roles of a table with a heading over the columns ("Depth"), and one
    over the first column or not."""
    rows = [piece(first, 50, 706)] if first else []
    rows += [piece("Depth", 150, 706), piece("Test", 250, 706), piece("Site", 50, 690), piece("0\u201310", 150, 690), piece("10\u201320", 200, 690), piece("p-value", 250, 690)]
    for k in range(4):
        rows += [piece(text, x, 676 - 11 * k) for text, x in
                 ((f"Field {'ABCD'[k]}", 50), (f"3{k}.1", 150), (f"2{k}.4", 200), (f"0.{k}2", 250))]
    return {c["text"]: c["role"] for c in build(rows, rules=[(702, 1.0), (686, 1.0)])}


_got = classes("")
check("classes of values under a heading are names of columns", _got["0\u201310"] == _got["Site"] == "header" and _got["31.1"] == "body", _got)
_got = classes("Place")
check("... not when the first column has its heading already", _got["0\u201310"] == "body", _got)

# three lines of headings under a rule over all columns but the first; the last of them has one heading
_steps = [piece("Trees", 57, 686), piece("Seen in the wood", 200, 686),
          piece("All", 200, 675), piece("Few", 292, 675), piece("Many", 400, 675), piece("p", 510, 675),
          piece("Weighed", 200, 663), piece("Weighed share", 292, 663), piece("Weighed share", 400, 663), piece("share", 200, 653),
          piece("Kinds", 57, 641), piece("0.02", 510, 641)]
for _k in range(6):
    _steps += [piece(text, x, 630 - 11 * _k) for text, x in ((f"Kind {_k + 1}", 57), (f"1{_k} (4.1)", 200), (f"2{_k} (5.2)", 292), (f"3{_k} (6.3)", 400))]
_rules = [(697, 1.0, 57, 539), (686, 0.7, 199, 539), (674, 0.65, 199, 510), (652, 1.0, 57, 539)]
_got = [c["text"] for c in build(_steps, rules=_rules) if c["role"] == "body"]
check("a shorter rule on the way: three lines of headings lie between the two rules",
      _got[:3] == ["Kinds", "0.02", "Kind 1"], _got)

# small letters under the last rule of a table are its notes
_lines = [text_line("Table 9. Trees", 50, 690, 9)] + [text_line(t, x, 670 - 14 * k, 10)
          for k in range(4) for t, x in ((f"Oak {k}", 50), (f"4{k}", 250))]


def with_note(size):
    """The texts that a table takes when a line in this size lies under its
    last rule, over the rule at the foot of the page."""
    lines = _lines + [text_line("a counted twice", 50, 600, size)]
    fl = {"kind": "table", "at": 0, "end": 1, "label": "Table 9", "table_lines": [lines[1]], "lines": [lines[1].text],
          "top": lines[0].top, "bottom": lines[0].bottom, "left": 50, "right": 300}
    lines_between_rules(lines, lines, [fl], {0, 1}, 10.0, lambda text: False, [(48, 685, 300), (48, 620, 300), (48, 590, 300)])
    return [ln.text for ln in fl["table_lines"]]


_got = with_note(7)
check("a line in small letters under the last rows is a note of the table", _got[-1] == "a counted twice" and "Oak 3" in _got, _got)
_got = with_note(10)
check("... not one in letters as large as the text", "a counted twice" not in _got and "Oak 3" in _got, _got)

# where the headings of a table end and how far they reach
def heads_of(rows, rules, **more):
    """[(text, column, columns)] of the headings of a table; rows: lists of
    (text, x, y)."""
    cells = build([piece(*p) for row in rows for p in row], rules=rules, **more)
    return [(c["text"], c["col"], c["col_span"]) for c in cells if c["role"] == "header"]


def tree_rows(y, xs=(50, 200, 300, 400), n=5):
    return [[(text, x, y - 12 * k) for text, x in zip((f"Kind {'ABCDE'[k]}", f"1{k}.5", f"2{k}.5", f"3{k}.5"), xs)] for k in range(n)]


_top = [[("Trees counted in both of the two old woods", 50, 712)], [("Tree", 50, 700), ("North", 200, 700), ("South", 300, 700), ("East", 400, 700)]]
_got = [heads_of(_top + tree_rows(684), rules) for rules in ([(697, 1.0, 50, 416), (722, 1.0, 50, 416)], [(697, 1.0, 50, 416)])]
check("a line under the first rule of a table is a heading, not the rest of the caption",
      [any(text.startswith("Trees counted") for text, _, _ in heads) for heads in _got] == [True, False], _got)

_outcomes = [[("Outcomes", 50, 700)]] + [[(f"{what}, n (%)", 50, 684 - 12 * k), (f"{k + 4} (6.{k}%)", 250, 684 - 12 * k)]
                                         for k, what in enumerate(("Falls", "Visits", "Calls", "Letters"))]
_got = heads_of(_outcomes, [(y - 2.5, 1.0, 50, 290) for y in (700, 684, 672, 660, 648)])
check("a heading alone over the labels: the first row of values is no heading", [text for text, _, _ in _got] == ["Outcomes"], _got)
_years = [[("Visits", 50, 700)], [("Hall", 50, 684), ("2019", 200, 684), ("2020", 300, 684)]] + [
    [(f"Hall {'ABCD'[k]}", 50, 668 - 12 * k), (f"1{k}", 200, 668 - 12 * k), (f"2{k}", 300, 668 - 12 * k)] for k in range(4)]
_got = heads_of(_years, [(681, 1.0, 50, 316)])
check("... but a row of years under it is one", [text for text, _, _ in _got][-2:] == ["2019", "2020"], _got)


def off_centre(rules):
    """Headings over pairs of columns, all as far to the right of the middle."""
    xs = (50, 200, 260, 330, 390)
    rows = [[("Model one", 250, 712), ("Model two", 380, 712)], [(t, x, 700) for t, x in zip(("Tree", "HR (range)", "p", "HR (range)", "p"), xs)]]
    rows += [[(text, x, 684 - 12 * k) for text, x in zip((f"Kind {'ABCDE'[k]}", f"1.5 (1.{k})", f"0.{k}", f"2.5 (2.{k})", f"0.{k}"), xs)] for k in range(5)]
    return [h for h in heads_of(rows, rules) if h[0].startswith("Model")]


_full = [(697, 1.0, 50, 420), (724, 1.0, 50, 420)]
_got = off_centre(_full + [(710, 0.7, 170, 420)])
check("headings off the middle of their columns in the same way, over a rule", _got == [("Model one", 2, 2), ("Model two", 4, 2)], _got)
_got = off_centre(_full)
check("... without the rule the next line may go on with them", _got != [("Model one", 2, 2), ("Model two", 4, 2)], _got)

_middle = [[("Old towns", 190, 724)], [("All halls (N = 45)", 172, 712)], [("Hall", 50, 700), ("Median", 330, 700)]] + [
    [(f"Hall {'ABCDE'[k]}", 50, 684 - 12 * k), (f"6{k} (5\u201368)", 330, 684 - 12 * k)] for k in range(5)]
_got = heads_of(_middle, [(697, 1.0, 50, 370), (710, 1.0, 50, 370)])
check("two lines in the middle over a full rule: both stand over the whole table",
      len({col + span for text, col, span in _got if text != "Hall" and text != "Median"}) == 1
      and all(col == 1 and span > 1 for text, col, span in _got if text not in ("Hall", "Median")), _got)


# the end of the caption
from pdf_captions import goes_on, title_end  # noqa: E402
from pdf_tables import headings_again  # noqa: E402

_full_line = "Table 4. Visits to the old halls of the town by people of all ages in the summer."
_width = text_line(_full_line, 50, 700, 9).right
_got = [goes_on(text_line(_full_line, 50, 700, 9), text_line(text, 50, 686, 9), _width + 2) for text in (
    "HR = a ratio of two rates; CI = an interval of values.", "Tree North South", "and go on with it")]
check("under a full line of the caption: a line that ends like a sentence goes on with it, bare headings do not", _got == [True, False, True], _got)
_got = goes_on(text_line("Table 4. Visits", 50, 700, 9), text_line("HR = a ratio of two rates.", 50, 686, 9), _width)
check("... nor does it under a short line", _got is False, _got)

_beside = [text_line("Table 2. Sizes of trees", 50, 700, 9), text_line("All", 250, 688, 9), text_line("(n = 27)", 246, 678, 9)]
_got = title_end(_beside, 0, 10.0), title_end([_beside[0], text_line("in both woods", 50, 688, 9)], 0, 10.0)
check("a line to the right of the caption and under it is a heading of the table", _got == (1, 2), _got)

_heads = "Question Share Number"
_page = [text_line("Table 4. Practices.", 50, 700, 9), text_line(_heads, 50, 684, 9, (1, 2)), text_line("Every day 32 129", 50, 668, 9, (2, 3))]
_got = [headings_again(_page, 1, 1, lambda text: text == _heads), headings_again(_page[:2], 1, 1, lambda text: text == _heads),
        headings_again(_page, 1, 0, lambda text: text == _heads),
        headings_again(_page[:2] + [text_line("Every day 32 129", 50, 600, 9, (2, 3))], 1, 1, lambda text: text == _heads),
        headings_again(_page, 1, 1, lambda text: True)]
check("the same column headings in table after table are no running head: right after the caption, with a row close below", _got == [True] + [False] * 4, _got)

_pages = []
for _n in range(1, 5):
    _pages.append([("text", 72, 780, 9, f"Table {_n}. {('Reading', 'Writing', 'Walking', 'Singing')[_n - 1]} in the hall"),
                   *[("text", x, 764, 9, t) for x, t in ((72, "Question"), (250, "Share"), (350, "Number"))], ("rect", 72, 760, 330, 0),
                   *[("text", x, 746 - 14 * k, 9, t) for k in range(4) for x, t in ((72, ("Oak", "Elm", "Ash", "Fir", "Yew", "Box", "Bay", "Fig")[_n + k - 1]), (250, f"{_n}{k}.5"), (350, f"1{_n}{k}"))],
                   ("rect", 72, 700, 330, 0), *[("text", 72, 660 - 14 * k, 10, "The people of the town read their letters at home in the evening.") for k in range(6)]])
with tempfile.TemporaryDirectory() as tmp:
    make_layout_pdf(Path(tmp) / "again.pdf", _pages)
    _floats = read_pages_and_floats(Path(tmp) / "again.pdf", None)[1]
_got = [[c["text"] for c in f["cells"] if c["role"] == "header"] for f in _floats if f["kind"] == "table"]
check("... and all the tables keep them", _got == [["Question", "Share", "Number"]] * 4, _got)


# headings that the tags put in the wrong columns
from pdf_tags import places_from_grid  # noqa: E402


def moved(tagged, places, width=6):
    """[(column, columns, text)] of the header row tagged after
    places_from_grid; tagged and places: (column, columns, text)."""
    cells = [cell(1, c, text, "header", n) for c, n, text in tagged] + [cell(2, width, "7")]
    places_from_grid(cells, [cell(1, c, text, "header", n) for c, n, text in places] + [cell(2, 6, "7")])
    return [(c["col"], c["col_span"], c["text"]) for c in cells if c["row"] == 1]


_right = [(1, 1, "Hall"), (2, 2, "Tea"), (4, 3, "Milk")]
for _name, _tagged_row, _places, _expected in (
        ("headings that lie over each other", [(1, 1, "Hall"), (2, 2, "Tea"), (3, 3, "Milk")], _right, _right),
        ("a wide one that starts over the labels", [(1, 2, "Tea"), (3, 3, "Milk")], _right[1:], _right[1:]),
        ("not headings side by side", [(1, 1, "Hall"), (2, 1, "Tea"), (3, 3, "Milk")], _right, [(1, 1, "Hall"), (2, 1, "Tea"), (3, 3, "Milk")]),
        ("not when the page does not show one of them", [(1, 1, "Hall"), (2, 2, "Tea"), (3, 3, "Milk")], _right[:2],
         [(1, 1, "Hall"), (2, 2, "Tea"), (3, 3, "Milk")]),
        ("not when the page shows a wide one over a single column", [(1, 1, "Hall"), (2, 2, "Tea"), (3, 3, "Milk")], [*_right[:2], (4, 1, "Milk")],
         [(1, 1, "Hall"), (2, 2, "Tea"), (3, 3, "Milk")]),
        ("one over the row labels that the tags draw into the next column", [(1, 2, "Hall"), (2, 2, "Tea"), (4, 3, "Milk")], _right, _right),
        ("one over the labels too that the page shows over a single column", [(1, 2, "Tea"), (3, 1, "Milk")], [(2, 1, "Tea"), (3, 1, "Milk")],
         [(2, 1, "Tea"), (3, 1, "Milk")]),
        ("one over a single column that lies under another", [(1, 1, "Hall"), (3, 1, "Tea"), (3, 2, "Milk")],
         [(1, 1, "Hall"), (2, 1, "Tea"), (3, 2, "Milk")], [(1, 1, "Hall"), (2, 1, "Tea"), (3, 2, "Milk")]),
        ("not to two places", [(2, 2, "Tea"), (3, 3, "Tea")], [(2, 2, "Tea"), (4, 3, "Tea")], [(2, 2, "Tea"), (3, 3, "Tea")]),
        ("nor when one could go to two places", [(1, 1, "Hall"), (2, 2, "Tea"), (3, 3, "Milk")], [*_right, (5, 1, "Milk")], [(1, 1, "Hall"), (2, 2, "Tea"), (3, 3, "Milk")]),
        ("not when they would still lie over each other", [(2, 2, "Tea"), (3, 3, "Milk")], [(2, 3, "Tea"), (4, 3, "Milk")], [(2, 2, "Tea"), (3, 3, "Milk")])):
    _got = moved(_tagged_row, _places)
    check(f"places from the page: {_name}", _got == _expected, _got)
_got = moved([(2, 2, "Tea"), (3, 3, "Milk")], [(2, 2, "Tea"), (4, 3, "Milk")], 7)
check("... not from a grid with more columns or fewer", _got == [(2, 2, "Tea"), (3, 3, "Milk")], _got)
_under_pairs = [[(50, "Hall"), (200, "Tea"), (300, "Milk"), (400, "Plum"), (500, "Pear")]] + [
    [(50, f"Ward {k}"), (200, f"{k}.1"), (300, f"{k}.5"), (400, f"{k}.7"), (500, f"{k}.9")] for k in range(1, 6)]
_pair_tags = [[(2, 3, True), (4, 2, True)], [(c, 1, True) for c in range(1, 6)]] + [[(c, 1, False) for c in range(1, 6)]] * 5
for _left, _drinks in ((238, "Drinks"), (207, "Hot drinks of the old town")):
    _got = [(c["col"], c["col_span"], c["text"])
            for c in tagged_cells([[(_left, _drinks), (438, "Cakes")], *_under_pairs], _pair_tags)[0] if c["row"] == 1]
    check(f"... in a tagged table: {_drinks}", _got == [(2, 2, _drinks), (4, 2, "Cakes")], _got)

# the first column has no heading yet: the header of a tagged table goes on
_NAMED, _COUNTED = ["Town", "No. of wards", "Mean", "Median"], [["Alpha", "12", "3.5", "3"], ["Beta", "14", "4.5", "4"]]
_got = heads([[None, "Visits", "Meals", None], [None, "a week", "a day", None], ["Town", "n", "n", "Trend"]] + _COUNTED)[0]
check("tagged table: a row without a label under headings without one is a header row", _got[:2] == [1, 2], _got)
_got = [heads([["Town", "Visits", "Meals", "Trend"], [None, "a week", "a day", "a year"]] + _COUNTED)[0],
        heads([[None, "Visits", "Meals", "Trend"], [None, "3", "4", "5"]] + _COUNTED)[0]]
check("... not when the first column has its heading, nor a row of values", _got == [[1], [1]], _got)
_got = [heads([[None, "Visits", None, "Meals"], _NAMED] + _COUNTED, {(1, 2): 2})[0],
        heads([[None, "Visits", None, "Meals"], ["Towns by the sea", None, None, None]] + _COUNTED, {(1, 2): 2})[0]]
check("... and a row with a text in every column under a wide heading, not a group row", _got == [[1, 2], [1]], _got)


# rows of the body with several lines
from table_columns import cut_at_wide_spaces, join_raised, number_ends  # noqa: E402
from table_rows import full_lines, short_labels  # noqa: E402

_three = [(50, 130), (200, 280), (300, 380)]


def in_lines(rule, *lines, cols=_three, size=8.0):
    """The rows that a rule makes of the first of two rows; the second has
    long texts. lines: the texts of a line, column after column (None: none)."""
    row = [piece(text, left, 700 - 10 * n) for n, line in enumerate(lines) for (left, _), text in zip(cols, line) if text]
    rows = [row, [piece("m" * 20, left, 600) for left, _ in cols]]
    return [[p["text"] for p in sorted(got, key=lambda p: (-p["bottom"], p["left"]))] for got in rule(rows, cols, size)][:-1]


_got = in_lines(full_lines, ("Oak", "12", "high"), ("Elm", "15", "low"), ("Ash", "18", "low"))
check("lines with a text in every column are rows", _got == [["Oak", "12", "high"], ["Elm", "15", "low"], ["Ash", "18", "low"]], _got)
_got = in_lines(full_lines, ("Oak", "12", "high"), ("(old)", None, None), ("Elm", "15", "low"))
check("... a line with fewer stays with the row above", _got == [["Oak", "12", "high", "(old)"], ["Elm", "15", "low"]], _got)
for _name, _lines_of_it in (
        ("texts that go on in small letters", (("Oak", "Seen", "Much"), ("trees", "often", "liked"))),
        ("texts after an open word", (("Oaks and", "Seen by", "Much"), ("Elms", "Guests", "Liked"))),
        ("values that go on", (("Oak", "5.07 \u00b1", "6.01 \u00b1"), ("Old", "0.06", "0.08"))),
        ("texts without room on the line above", (("Oaks beside the ha", "Seen often by them", "Much liked by them"), ("Trees", "Guests", "Often")))):
    _got = in_lines(full_lines, *_lines_of_it)
    check(f"... not {_name}", len(_got) == 1, _got)
_got = in_lines(full_lines, ("Oak", "12"), ("Elm", "15"), cols=_three[:2])
check("... nor in a table of two columns", len(_got) == 1, _got)
_got = in_lines(full_lines, ("Oak", "5.07 \u00b1", "12"), ("Elm", "6.02 \u00b1", "15"))
check("... one open text alone does not keep the lines together", len(_got) == 2, _got)
_four = [*_three, (400, 480), (500, 580)]
_talk = [("Talk", "Seen", "Much"), ("Trust", "Heard", "Some"), ("Long ago", None, "Often"), (None, None, "By guests")]
_got = in_lines(full_lines, *_talk)
check("... in a table of few columns not when less than two thirds of the lines are full: the cells hold several lines", len(_got) == 1, _got)
_got = in_lines(full_lines, *_talk[:3])
check("... with two thirds they are rows", _got == [["Talk", "Seen", "Much"], ["Trust", "Heard", "Some", "Long ago", "Often"]], _got)
_got = in_lines(full_lines, ("Talk", "12", "Much"), ("Trust", "15", "Some"), *_talk[2:])
check("... and with a value in two full lines", len(_got) == 2, _got)
_got = in_lines(full_lines, ("Talk", "12", "Much"), *_talk[1:])
check("... not with a value in one of them", len(_got) == 1, _got)
_got = [len(in_lines(full_lines, *(line + line[1:1 + n] for line in _talk), cols=_four[:3 + n])) for n in (1, 2)]
check("... four columns are few, five are not", _got == [1, 2], _got)


def label_rows(*lines, longest="Trees of the old wood"):
    """The rows that short_labels makes of the first of two rows; the second has the longest label."""
    rows = [[piece(text, left, 700 - 10 * n) for n, line in enumerate(lines) for (left, _), text in zip(_three, line) if text],
            [piece(longest, 50, 600), piece("3", 200, 600)]]
    return [[p["text"] for p in sorted(got, key=lambda p: (-p["bottom"], p["left"]))] for got in short_labels(rows, _three, 8.0)][:-1]


_got = label_rows(("Kind", None, None), ("Oak", "12", "30%"))
check("two short labels in one row: the values go to the label at their height", _got == [["Kind"], ["Oak", "12", "30%"]], _got)
for _name, _lines_of_it in (
        ("a label that goes on in small letters", (("Kind", None, None), ("of tree", "12", "30%"))),
        ("a label that goes on with an abbreviation", (("Kind", None, None), ("UK only", "12", "30%"))),
        ("a label after an open word", (("Kinds of", None, None), ("Oak", "12", "30%"))),
        ("a label that was full", (("Trees of the wood", None, None), ("Lancaster", "12", "30%"))),
        ("a label beside nothing", (("Kind", None, None), ("Oak", None, None))),
        ("a text of another column on both lines", (("Kind", "Seen in", None), ("Oak", "Spring", None))),
        ("a value that goes on in a bracket", (("Kind", "16", None), ("Oak", "(29.6%)", None)))):
    _got = label_rows(*_lines_of_it)
    check(f"... not {_name}", len(_got) == 1, _got)
_got = label_rows(("Kind", "16", None), ("Oak", "29", None))
check("... but a value on each line is one of each label", _got == [["Kind", "16"], ["Oak", "29"]], _got)

def rows_built(lines, xs, rules):
    """[(whether it is a heading, [text, ...]), ...] of the rows of a table; lines: (y, text of each column)."""
    rows = {}
    for c in build([piece(text.strip(), x + 8 * (text[0] == " "), y) for y, *texts in lines for text, x in zip(texts, xs) if text], rules=rules):
        rows.setdefault((c["row"], c["role"] == "header"), []).append(c["text"])
    return [(head, texts) for (_, head), texts in sorted(rows.items())]


_ratios = [("Tree", "Ratio", "Range"), ("Total",), ("Kind",), (" Oak", "Reference"), (" Elm", "1.50", "0.12-1.34"), ("Place",), (" North", "Reference"),
           (" South", "2.50", "0.42-3.34"), ("Trees of the old wood", "2.10", "0.32-3.34")]
_got = rows_built([(700 - 10 * k - 6 * (k > 0), *row) for k, row in enumerate(_ratios)], (50, 200, 300), [(696, 1.0, 50, 340)])
check("... in a table: Kind and Place are not a part of the label under them",
      [texts for _, texts in _got[2:4] + _got[5:7]] == [["Kind"], ["Oak", "Reference"], ["Place"], ["North", "Reference"]], _got)
_habits = [(700, "Tree", "Habit of the tree", "Place"), (678, "Ash", "Grows in the shade", "Left of the old hall"), (667, "", "of other old trees", ""),
           (645, "Yew", "Stands by the river", "Right of the old hall"), (634, "", "", "and by the new mill"), (612, "Oak", "Seldom cut", "Left of the mill"),
           (601, "Elm", "Grows in the shade", "Right of the mill"), (590, "", "of the town walls", ""), (568, "Fir", "Stands on the hills", "Left of the new hall"),
           (557, "", "behind the river", "")]
_got = rows_built(_habits, (50, 150, 300), [(696, 1.0, 50, 390)])
check("... and full lines in one with wider gaps between other rows",
      [texts for _, texts in _got[3:5]] == [["Oak", "Seldom cut", "Left of the mill"], ["Elm", "Grows in the shade of the town walls", "Right of the mill"]], _got)

# headings alone over a rule, the first column has none
_lone = [(712, "", "Middle height"), (700, "", "% (n)"), (688, "Trees", "")] + [(676 - 12 * k, f"Kind {'ABCDE'[k]}", f"4{k}.5") for k in range(5)]
_rule = [(698, 1.0, 50, 270)]
_got = rows_built(_lone, (50, 200), _rule)[:3]
check("two headings over a rule, the first column has none: both are headings", _got == [(True, ["Middle height"]), (True, ["% (n)"]), (False, ["Trees"])], _got)
_got = rows_built(_lone, (50, 200), _rule + [(686, 1.0, 50, 270), (674, 1.0, 50, 270)])[:3]
check("... also when each row has a rule under it", _got == [(True, ["Middle height"]), (True, ["% (n)"]), (False, ["Trees"])], _got)
_depth = [(712, "", "", "Depth of soil", ""), (698, "Kind of", "", "", ""), (693, "", "low", "middle", "high"), (688, "tree", "", "", "")] + [
    (670 - 12 * k, f"Kind {'ABCDE'[k]}", f"1.{k}", f"2.{k}", f"3.{k}") for k in range(5)]
_got = rows_built(_depth, (50, 200, 260, 330), [(709, 1.0, 50, 350), (685, 1.0, 50, 350)])
check("... not alone when the row under the rule names the columns", {text for head, texts in _got if head for text in texts} == {
    "Depth of soil", "Kind of tree", "low", "middle", "high"}, _got)
_trial = [[("Trees of the old wood", 210, 712)], [("Year", 50, 700), ("10", 200, 700), ("20", 260, 700), ("30", 320, 700)]] + [
    [(text, x, 684 - 12 * k) for text, x in zip((f"Kind {'ABCDE'[k]}", f"1.{k}", f"2.{k}", f"3.{k}"), (50, 200, 260, 320))] for k in range(5)]
_got = {text for text, _, _ in heads_of(_trial, [(709, 1.0, 50, 332), (697, 1.0, 50, 332)])}
check("... nor is a title over several columns the whole header, when the next row has a rule under it too", {"Year", "10", "20", "30"} <= _got, _got)

# a wide space inside a heading that has no column under its second part
def spaced(*words, x=50.0, y=700.0):
    """A piece of (text, left) words, four points a letter."""
    words = [(text, left, left + 4.0 * len(text)) for text, left in words]
    return dict(text=" ".join(w[0] for w in words), left=words[0][1], right=words[-1][2], bottom=y, top=y + 8, words=words)


_columns = [(50, 110), (200, 230), (320, 350)]
check("two numbers with footnote numbers are two cells, not one with its interval",
      [number_ends(*pair) for pair in (("0.47^2", "0.51^3"), ("5^1 (3-7)", "9^1"), ("5^1", "(3-7)"))] == [True, True, False])
check("a raised number of three digits on a line of its own is joined to its number",
      [p["text"] for p in join_raised([dict(text="2021", left=50, bottom=100, right=66, top=108),
                                       dict(text="^134", left=66, bottom=104, right=74, top=109)], 8.0)] == ["2021^134"])
_heading = spaced(("Old", 200), ("trees", 214), ("n", 239), ("(%)", 245))
_got = cut_at_wide_spaces([_heading], _columns, 8.0)
check("a wide space with no column behind it does not cut a heading", [p["text"] for p in _got[0]] == ["Old trees n (%)"] and _got[1] == _columns, _got)
_got = cut_at_wide_spaces([spaced(("Old", 200), ("oak", 214), ("elm", 228), ("n", 322), ("(%)", 328))], _columns, 8.0)
check("... with a column there it does", [p["text"] for p in _got[0]] == ["Old oak elm", "n (%)"], _got)

from table_rows import open_brackets  # noqa: E402


def _closed(*rows, size=8.0):
    """The texts of the rows of a table of three columns: (label, text, value), None for no cell."""
    at_x = (50, 150, 260)
    lines = [[piece(text, x, 600 - 12 * k) for text, x in zip(row, at_x) if text] for k, row in enumerate(rows)]
    return [[p["text"] for p in sorted(row, key=lambda p: (p["left"], -p["top"]))]
            for row in open_brackets(lines, [(50, 140), (150, 250), (260, 290)], size)]


_got = _closed(("Oak", "leaves (dried", "12"), (None, "in spring)", None), ("Elm", "bark", "14"))
check("a row that closes the bracket of a cell goes on with its row",
      _got == [["Oak", "leaves (dried", "in spring)", "12"], ["Elm", "bark", "14"]], _got)
_got = _closed(("Oak", "leaves [dried", "tall"), (None, "in spring", "tree"), (None, "or autumn]", None))
check("... with the rows between them", _got == [["Oak", "leaves [dried", "in spring", "or autumn]", "tall", "tree"]], _got)
_got = _closed(("Oak", "leaves (dried", "tall"), ("Elm", "in spring)", "small"))
check("... only the cell, between rows with labels", _got == [["Oak", "leaves (dried", "in spring)", "tall"], ["Elm", "small"]], _got)
_got = _closed(("Oak", "leaves (dried", "12"), (None, "in spring)", "14"))
check("... or with values under each other", _got == [["Oak", "leaves (dried", "in spring)", "12"], ["14"]], _got)
for _name, _rows_of in (("no bracket is open", (("Oak", "leaves (dried)", "12"), (None, "in spring)", None))),
                        ("the lower cell opens another", (("Oak", "leaves (dried", "12"), (None, "in spring) (cut", None))),
                        ("a row between has no such cell", (("Oak", "leaves (dried", "12"), ("Elm", None, "14"), (None, "in spring)", None))),
                        ("it closes four rows further down", (("Oak", "leaves (dried", "12"),) + ((None, "or cut", None),) * 3 + ((None, "in spring)", None),))):
    _got = _closed(*_rows_of)
    check(f"... not when {_name}", _got == [[t for t in row if t] for row in _rows_of], _got)
_got = _closed(("Oak (a tree", "leaves", "12"), ("of the wood)", None, None), ("Elm", "bark", "14"))
check("... in the column of the labels too", _got == [["Oak (a tree", "of the wood)", "leaves", "12"], ["Elm", "bark", "14"]], _got)

from table_rows import bracket_rows  # noqa: E402


def _bracketed(*rows, apart=10):
    """The texts of the rows of a table of a label and three values, the lines apart points from each other."""
    lines = [[piece(text, x, 600 - apart * k) for text, x in zip(row, (50, 150, 210, 270)) if text] for k, row in enumerate(rows)]
    return [[p["text"] for p in sorted(row, key=lambda p: (p["left"], -p["top"]))]
            for row in bracket_rows(lines, [(50, 140), (150, 200), (210, 260), (270, 330)], 8.0)]


_got = _bracketed(("Lamps out", "495", "432", "843"), ("before noon, n (%)", "(3.9%)", "(0.7%)", "(3.4%)"), ("Lamps lit", "7", "8", "9"))
check("values in brackets under their numbers are in one row, when the label goes on",
      _got == [["Lamps out", "before noon, n (%)", "495", "(3.9%)", "432", "(0.7%)", "843", "(3.4%)"], ["Lamps lit", "7", "8", "9"]], _got)
_got = _bracketed(("Light", "88.6", "88.4", "87.1 (72.5, 95.6)"), (None, "(73.8, 95.2)", "(74.3, 94.9)", None))
check("... without a label, when another column has both on one line",
      _got == [["Light", "88.6", "(73.8, 95.2)", "88.4", "(74.3, 94.9)", "87.1 (72.5, 95.6)"]], _got)
for _name, _rows_of, _apart in (
        ("a row has a label of its own", (("Lamps", "495", "432", "843"), ("Share", "(3.9%)", "(0.7%)", "(3.4%)")), 10),
        ("nothing shows that a row without a label goes on", (("Age", "0.35", "0.46", "0.26"), (None, "(0.05)", "(0.06)", "(0.07)")), 10),
        ("the number of another column stands alone", (("Age", "0.35", "0.46", "88"), (None, "(0.05)", "(0.06)", None)), 10),
        ("the row above has brackets too", (("Lamps out", "4 (2)", "3 (1)", "5 (1)"), ("before noon", "(3.9)", "(0.7)", "(3.4)")), 10),
        ("one value has no brackets", (("Lamps out", "495", "432", "843"), ("before noon", "(3.9)", "(0.7)", "34")), 10),
        ("only one value is there", (("Lamps out", "495", None, None), ("before noon", "(3.9)", None, None)), 10),
        ("there is no value above", (("Lamps out", "495", None, "843"), ("before noon", "(3.9)", "(0.7)", "(3.4)")), 10),
        ("the row is far below", (("Lamps out", "495", "432", "843"), ("before noon", "(3.9)", "(0.7)", "(3.4)")), 16)):
    _got = _bracketed(*_rows_of, apart=_apart)
    check(f"... not when {_name}", _got == [[t for t in row if t] for row in _rows_of], _got)

from table_rows import lines_as_rows, rows_that_go_on  # noqa: E402

_THREE = [(50, 140), (150, 250), (260, 290)]


def _placed(rule, *rows, size=8.0):
    """The texts of the rows after a rule; a row is lines of (height, label, text, value), None for no cell."""
    drawn = [[piece(text, x, y) for y, *line in row for text, x in zip(line, (50, 150, 260)) if text] for row in rows]
    return [[p["text"] for p in sorted(row, key=lambda p: (-p["bottom"], p["left"]))] for row in rule(drawn, _THREE, size)]


def _as_is(rows):
    """The texts of such rows when nothing is changed."""
    return [[text for _, *line in row for text in line if text] for row in rows]


_TREES = [[(600, "Oak", "tall", "12")], [(580, "Elm", "small", "14")], [(560, "Ash", "tall", "16")]]
_got = _placed(lines_as_rows, *_TREES, [(540, "Fir", "small", "18"), (520, "Yew", "Dark", None)])
check("a line as far below as the rows are apart is a row of its own", _got[3:] == [["Fir", "small", "18"], ["Yew", "Dark"]], _got)
_got = _placed(lines_as_rows, *_TREES, [(540, "Fir", "small", "18"), (520, "Yew", None, None)])
check("... with one text that starts", _got[3:] == [["Fir", "small", "18"], ["Yew"]], _got)
for _name, _row in (("it is nearer", [(540, "Fir", "small", "18"), (530, "Yew", "Dark", None)]),
                    ("its text starts with a small letter", [(540, "Fir", "small", "18"), (520, "of the wood", None, None)]),
                    ("the text above is open", [(540, "Fir and", "small", "18"), (520, "Yew", None, None)]),
                    ("the value above is open", [(540, "Fir", "small", "18 (2,"), (520, None, None, "3)")]),
                    ("one of its texts goes on", [(540, "Fir", "small and", "18"), (520, "Yew", "Dark", None)]),
                    ("its texts are all in columns with nothing above", [(540, "Fir", None, "18"), (520, None, "Dark", None)])):
    _got = _placed(lines_as_rows, *_TREES, _row)
    check(f"... not when {_name}", _got == _as_is(_TREES + [_row]), _got)
_wrapped = [(540, "Fir", "small and", "18"), (520, None, "dark", None)]
_got = _placed(lines_as_rows, *_TREES, _wrapped, [(500, "Yew", "Small", "20"), (480, None, "Dark", None)])
check("... nor when a text of its column goes on in a line this far down elsewhere", _got[4:] == [["Yew", "Small", "20", "Dark"]], _got)
_got = _placed(lines_as_rows, *_TREES, _wrapped, [(500, "Yew", "small", "20"), (480, "Box", None, None)])
check("... which says nothing of another column", _got[4:] == [["Yew", "small", "20"], ["Box"]], _got)
_got = _placed(lines_as_rows, _TREES[0], [(580, "Elm", "small", "14"), (560, "Ash", "tall", "16")])
check("... and two rows do not tell how far rows are apart", _got == [["Oak", "tall", "12"], ["Elm", "small", "14", "Ash", "tall", "16"]], _got)

_numbers = [[(600, "1", "Oak", "12")], [(580, "2", "Elm", "14"), (560, None, "Ash", None)], [(540, "3", "Fir", "16")], [(520, "4", "Yew", "18")]]
_got = _placed(lines_as_rows, *_numbers)
check("... nor do lines between the running numbers of a list start a row", _got == _as_is(_numbers), _got)

_FAR = [[(600, "Oak", "tall", "12")], [(580, "Elm", "small", "14")]]
_got = _placed(rows_that_go_on, *_FAR, [(560, "Ash", "tall trees", "16")], [(550, None, "of the wood", None)], [(530, "Fir", "dark", "18")])
check("a nearer row that goes on is joined to the row above", _got[2:] == [["Ash", "tall trees", "16", "of the wood"], ["Fir", "dark", "18"]], _got)
_got = _placed(rows_that_go_on, *_FAR, [(560, "Ash", "tall trees", "16")], [(550, None, "of the", None)], [(540, None, "old wood", None)], [(520, "Fir", "dark", "18")],
               [(500, "Yew", "dark", "19")])
check("... and the row after that", _got[2] == ["Ash", "tall trees", "16", "of the", "old wood"] and len(_got) == 5, _got)
for _name, _above, _below in (
        ("after an open text", (560, "Ash and", "Tall", "16"), (550, "Elder", None, None)),
        ("with the end of a bracket", (560, "Ash", "Tall [in summer", "16"), (550, None, "], not in winter", None)),
        ("with a bracket", (560, "Ash", "Tall", "16"), (550, None, "(in the wood)", None)),
        ("with more texts that go on than start", (560, "Ash trees", "tall trees", "16"), (550, "of old", "of the wood", "18"))):
    _rows_of = _FAR + [[_above], [_below], [(530, "Fir", "dark", "18")]]
    _got = _placed(rows_that_go_on, *_rows_of)
    check(f"... {_name}", _got[2:] == [[t for t in _above[1:] + _below[1:] if t], ["Fir", "dark", "18"]], _got)
for _name, _above, _below in (
        ("as many texts start as go on", (560, "Ash trees", "Tall", "16"), (550, "of old", "Small", None)),
        ("it only has texts with nothing above", (560, "Ash", None, "16"), (550, None, "of the wood", None)),
        ("the text above is at its end", (560, "Ash", "Tall trees.", "16"), (550, None, "of the wood", None)),
        ("both texts are in brackets", (560, "Ash", "(n of 14)", "16"), (550, None, "(n of 12)", None)),
        ("the text above is a mark", (560, "Ash", "x", "16"), (550, None, "x", None)),
        ("the text above is a value", (560, "Ash", "0.10", "16"), (550, None, "b", None)),
        ("both are values", (560, "Ash", "Tall", "12"), (550, None, None, "(14)"))):
    _rows_of = _FAR + [[_above], [_below], [(530, "Fir", "dark", "18")]]
    _got = _placed(rows_that_go_on, *_rows_of)
    check(f"... not when {_name}", _got == _as_is(_rows_of), _got)
_rows_of = _FAR + [[(560, "Ash", "tall trees", "16")], [(540, None, "of the wood", None)]]
_got = _placed(rows_that_go_on, *_rows_of)
check("... nor when it is as far down as the others", _got == _as_is(_rows_of), _got)
_got = _placed(rows_that_go_on, *_FAR, [(560, "Ash", "tall trees", None)], [(550, None, "of the wood", "dark")], [(530, "Fir", "dark", "18")])
check("... a text with nothing above it does not count", _got[2:] == [["Ash", "tall trees", "of the wood", "dark"], ["Fir", "dark", "18"]], _got)
_rows_of = [[(600, "Oak", "tall trees", "12")], [(590, None, "of the wood", None)]]
_got = _placed(rows_that_go_on, *_rows_of)
check("... or when there are only two rows", _got == _as_is(_rows_of), _got)

# both rules in a whole table: rows parted by rules, and a list of long texts
_sorts = [(12 * (3 * n + k), line) for n, (name, size) in enumerate((("Oak", "30 ha"), ("Elm", "14 ha"), ("Ash", "25 ha")))
          for k, line in enumerate(((name, "North Park", "Sand", f"{n + 5} days"), (size, "East Park", "Clay", f"{n + 7} days"),
                                    ("", "West Park", "Loam", f"{n + 9} days")))]
_got, _ = at_heights(*_sorts)
check("a table of words: lines as far apart as rows are rows", _got == [[*line] for _, line in _sorts], _got)
_walks = [(0, ("Hill walk", "Paths in the", "Town", "Trees and")), (10, ("[14]", "old woods", "Park", "small ponds")),
          (26, ("Lake walk", "Shores of the", "Region", "Birds and")), (36, ("[15]", "two lakes", "", "their nests")),
          (52, ("Night walk", "Sounds of the", "Town", "Owls and")), (62, ("[16]", "dark woods", "Park", "other birds"))]
_got, _ = at_heights(*_walks)
check("... and a nearer line with more texts that go on than start goes on with its row",
      _got == [["Hill walk [14]", "Paths in the old woods", "Town Park", "Trees and small ponds"],
               ["Lake walk [15]", "Shores of the two lakes", "Region", "Birds and their nests"],
               ["Night walk [16]", "Sounds of the dark woods", "Town Park", "Owls and other birds"]], _got)

# Headings in the middle of more columns than their own
from table_grid import over_unnamed  # noqa: E402
from table_heads import names_in_body, widest_on_rule  # noqa: E402

_NAMES = [(50, 90, "Town"), (150, 170, "Low"), (210, 230, "Mid"), (270, 290, "High"), (330, 350, "Rate"), (390, 410, "Sum")]
_COLS = [(left, right) for left, right, _ in _NAMES]


def at(left, right, text, y=700):
    return dict(text=text, left=left, right=right, bottom=y, top=y + 8)


def _widest(tops, now, rules=((697, 1.0, 50, 410),), below=_NAMES):
    line = [at(*top) for top in tops]
    got = widest_on_rule(line, [[at(*name, y=684) for name in below]] if below else [], _COLS,
                         {id(p): s for p, s in zip(line, now)}, rules, 8.0)
    return [got.get(id(p)) for p in line]


_got = _widest([(180, 260, "Soil depth")], [(3, 1)])
check("a heading over a rule stands over all columns that it is in the middle of", _got == [(2, 3)], _got)
_got = _widest([(180, 260, "Soil depth")], [(3, 1)], rules=())
check("... not without the rule", _got == [None], _got)
_got = _widest([(180, 260, "Soil depth")], [(3, 1)], rules=((697, 0.5, 150, 410),))
check("... nor when the rule does not reach the first column", _got == [None], _got)
_got = _widest([(180, 260, "Soil depth")], [(3, 1)], rules=((697, 0.5, 50, 240),))
check("... or ends before the heading", _got == [None], _got)
_got = _widest([(180, 260, "Soil depth")], [(3, 1)], rules=((720, 1.0, 50, 410),))
check("... or is over the heading", _got == [None], _got)
_got = _widest([(180, 260, "Soil depth")], [(3, 1)], rules=((680, 1.0, 50, 410),))
check("... or under the names", _got == [None], _got)
_got = _widest([(210, 230, "Soil")], [(3, 1)])
check("... nor at the left edge of its own column", _got == [None], _got)
_got = _widest([(200, 280, "Soil depth")], [(3, 1)])
check("... nor away from the middle", _got == [None], _got)
_got = _widest([(180, 260, "Soil depth"), (270, 290, "Rain")], [(3, 1), (4, 1)])
check("... nor over the column of another heading", _got == [None, None], _got)
_got = _widest([(180, 260, "Soil depth")], [(3, 1)], below=_NAMES[:3] + _NAMES[4:])
check("... nor over a column without a name", _got == [None], _got)
_got = _widest([(180, 260, "Soil depth")], [(3, 1)], below=())
check("... nor in the last line of the header", _got == [None], _got)
_got = _widest([(60, 160, "Places")], [(1, 1)])
check("... nor the heading of the labels", _got == [None], _got)
_got = _widest([(180, 320, "Soil depth")], [(3, 2)])
check("a heading over two columns can stand over four", _got == [(2, 4)], _got)
_got = _widest([(240, 320, "Soil depth")], [(4, 1)])
check("the most columns count (four beside it, not two)", _got == [(2, 5)], _got)
_got = _widest([(100, 180, "Soil depth")], [(2, 1)])
check("... without that of the labels", _got == [None], _got)
_got = _widest([(180, 260, "Soil depth"), (270, 350, "Rain")], [(3, 1), (5, 1)])
check("... and without those that another heading got", _got == [(2, 3), None], _got)


def _in_body(header, body, is_header=False):
    split = [(True, [at(*p) for p in header]), (is_header, [at(*p, y=684) for p in body])]
    return [[p["text"] for p in line] for line in names_in_body(split, 1, _COLS, 8.0)]


_PAIRS = [(50, 90, "Homes"), (150, 170, "N"), (210, 230, "M (SD)"), (270, 290, "N"), (330, 350, "M (SD)")]
_got = _in_body([(50, 90, "Town"), (180, 200, "Men")], _PAIRS)
check("a first row of names shows the columns of the headings", _got == [["Homes", "N", "M (SD)", "N", "M (SD)"]], _got)
_got = _in_body([(50, 90, "Town"), (180, 200, "Men")], _PAIRS[:3] + [(270, 290, "14")])
check("... not with a value in it", _got == [], _got)
_got = _in_body([(50, 90, "Town"), (330, 350, "Men")], _PAIRS[:2])
check("... nor with one name only", _got == [], _got)
_got = _in_body([(150, 170, "Men"), (210, 230, "Women"), (270, 290, "All"), (330, 350, "Rest")], _PAIRS)
check("... nor when all its columns have a heading", _got == [], _got)
_got = _in_body([(50, 90, "Town"), (180, 200, "Men")], _PAIRS, is_header=True)
check("... nor a row of the header, which is read anyway", _got == [], _got)
check("... and a header alone has no row under it",
      names_in_body([(True, [at(*p) for p in _PAIRS])], 1, _COLS, 8.0) == [])


def _unnamed(*heads, cores=_COLS):
    """The (column, number of columns) of headings (left, right, column, columns, row) after over_unnamed"""
    rows = max(h[4] for h in heads)
    split = [(True, [at(a, b, f"H{n}", y=700 - 12 * r) for n, (a, b, _, _, r) in enumerate(heads) if r == k])
             for k in range(1, rows + 1) for r in [k]]
    cells = [dict(role="header", text=f"H{n}", row=r, col=c, col_span=s) for n, (_, _, c, s, r) in enumerate(heads)]
    over_unnamed(cells, split, _COLS, cores, 8.0)
    return [(c["col"], c["col_span"]) for c in cells]


_got = _unnamed((240, 260, 3, 1, 1), (330, 350, 5, 1, 1))
check("a heading in the middle of columns without a name stands over them", _got == [(3, 2), (5, 1)], _got)
_got = _unnamed((240, 260, 3, 1, 1))
check("... over as many as it is in the middle of", _got == [(2, 4)], _got)
_got = _unnamed((190, 250, 3, 1, 1))
check("... not one in the middle of its own column", _got == [(3, 1)], _got)
_got = _unnamed((210, 290, 3, 1, 1))
check("... one at the left edge of it stands over the columns right of it", _got == [(3, 4)], _got)
_got = _unnamed((150, 230, 3, 1, 1))
check("... one at the right edge of it stays there", _got == [(3, 1)], _got)
_got = _unnamed((222, 262, 3, 1, 1))
check("... nor away from the middle of all", _got == [(3, 1)], _got)
_got = _unnamed((240, 260, 3, 1, 1), (270, 290, 4, 1, 1))
check("... nor over the column of another heading", _got == [(3, 1), (4, 1)], _got)
_got = _unnamed((240, 260, 3, 1, 1), (210, 230, 3, 1, 2))
check("... nor when a name stands under it", _got == [(3, 1), (3, 1)], _got)
_got = _unnamed((240, 260, 3, 1, 2), (210, 230, 3, 1, 1))
check("... but one over it does not matter", _got == [(2, 4), (3, 1)], _got)
_got = _unnamed((80, 140, 1, 1, 1))
check("... nor the heading of the labels", _got == [(1, 1)], _got)
_got = _unnamed((240, 260, 3, 1, 1), cores=_COLS[:4] + [None, None])
check("... nor beside a column without cells", _got == [(3, 1)], _got)
_got = _unnamed((172, 212, 3, 1, 1), (270, 290, 4, 1, 1))
check("... also to the left", _got == [(2, 2), (4, 1)], _got)
_got = _unnamed((240, 260, 3, 1, 1), (390, 410, 6, 1, 2))
check("... with a name in a lower row right of its own column", _got == [(2, 4), (6, 1)], _got)
_got = _unnamed((240, 260, 3, 1, 1), (150, 170, 2, 1, 2))
check("... or left of it", _got == [(3, 2), (2, 1)], _got)
_got = _unnamed((180, 200, 3, 1, 1))
check("... not one that stands beside the column it was given", _got == [(3, 1)], _got)
_got = _unnamed((230, 257, 3, 1, 1))
check("... nor 0.8 heights off the middle", _got == [(3, 1)], _got)
_got = _unnamed((214, 286, 3, 1, 1))
check("... half a height off the left edge of its own column is at the edge", _got == [(3, 4)], _got)
_got = _unnamed((216, 292, 3, 1, 1))
check("... 0.75 heights off is not", _got == [(3, 1)], _got)
_got = _unnamed((210, 290, 3, 1, 1), (330, 350, 5, 1, 2))
check("... and it ends before a column with a name", _got == [(3, 2), (5, 1)], _got)
_got = _unnamed((210, 270, 3, 1, 1), (292, 332, 5, 1, 1))
check("... or before one that a heading in the middle takes", _got == [(3, 1), (4, 2)], _got)
_got = _unnamed((216.4, 275.6, 3, 1, 1))
check("... nor when it is not much nearer to the middle than to that edge", _got == [(3, 1)], _got)
_got = _unnamed((170, 226, 3, 1, 1), (270, 290, 4, 1, 1), cores=[(50, 90), (166, 170)] + _COLS[2:])
check("... nor half a height off the right edge", _got == [(3, 1), (4, 1)], _got)


# ... in whole tables: headers by column of the row "Elm"
def _heads(top, second, rules, words=False):
    xs = (50, 150, 210, 270, 330)
    out = [piece(text, x, 700) for text, x in top]
    out += [piece(text, x, 684) for text, x in zip(second, xs) if text]
    for r, name in enumerate(("Oak", "Elm", "Ash", "Yew")):
        out += [piece(text, x, 664 - 12 * r) for text, x in zip(
            (name,) + (("long", "wide", "deep", "tall") if words else (f"{r}1.5", f"{r}2.5", f"{r}3.5", f"{r}4.5")), xs)]
    return [c["header"] for c in build(out, rules=rules) if c["role"] == "body" and c["row_label"] == "Elm" and c["col"] > 1]


_full = [(710, 1.0, 50, 350), (696, 1.0, 50, 350), (680, 1.0, 50, 350)]
_got = _heads([("Soil depth", 199)], ("Town", "Low", "Mid", "High", "Rate"), _full)
check("a heading over a full rule, in the middle of three columns, in a whole table",
      _got == ["Soil depth / Low", "Soil depth / Mid", "Soil depth / High", "Rate"], _got)
_got = _heads([("Town", 50), ("Men", 185), ("Women", 305)], ("Homes", "Kind", "Remarks", "Kind", "Remarks"),
              [(710, 1.0, 50, 350), (696, 1.0, 50, 350)], words=True)
check("headings over a first row of names that stays in the body", _got == ["Men", "Men", "Women", "Women"], _got)
_got = _heads([("Town", 50), ("Women", 238), ("All", 330)], (), [(710, 1.0, 50, 350), (696, 1.0, 50, 350)])
check("a heading in the middle of columns that nothing names", _got == ["", "Women", "Women", "All"], _got)

# The group a row stands under: indented labels, and titles of a block
from table_grid import common_columns, fitted_columns, row_groups  # noqa: E402


def _under(*rows):
    """{row label: row_group} of rows (label, indent, value)."""
    cells = [dict(cell(r, 1, label), indent=indent) for r, (label, indent, _) in enumerate(rows, 1)]
    cells += [cell(r, 2, value) for r, (_, _, value) in enumerate(rows, 1) if value]
    return {c["row_label"]: c["row_group"] for c in label_cells(cells) if c["col"] == 2}


def _group_case(name, rows, want):
    got = _under(*rows)
    check(name, got == want, got)


_group_case("indented labels stand under the one above them", [("Sex", 0, ""), ("Male", 1, "42"), ("Female", 1, "41"), ("Age", 0, "35")],
            {"Male": "Sex", "Female": "Sex", "Age": ""})
_group_case("... also when that row has values", [("Visits", 0, "83"), ("Alone", 1, "42"), ("Age", 0, "35")],
            {"Visits": "", "Alone": "Visits", "Age": ""})
_group_case("... and over two steps", [("Town", 0, ""), ("Sex", 1, ""), ("Male", 2, "42"), ("Trees", 1, "7"), ("Age", 0, "35")],
            {"Male": "Town / Sex", "Trees": "Town", "Age": ""})
_group_case("a difference of less than half a letter is no indent", [("Halls", 0, "9"), ("Oaks", 0.3, "42"), ("Elms", 0, "41")],
            {"Halls": "", "Oaks": "", "Elms": ""})
_group_case("a row with a label alone is the title of those below, up to the next",
            [("Sex", 0, ""), ("Male", 0, "42"), ("Female", 0, "41"), ("Work", 0, ""), ("Baker", 0, "35")],
            {"Male": "Sex", "Female": "Sex", "Baker": "Work"})
_group_case("... and stays over indented groups", [("Guests", 0, ""), ("Sex", 0, "83"), ("Male", 1, "42"), ("Age", 0, "35")],
            {"Sex": "Guests", "Male": "Guests / Sex", "Age": "Guests"})
_group_case("... and ends an indented group", [("Sex", 0, "83"), ("Male", 1, "42"), ("Work", 0, ""), ("Baker", 0, "35")],
            {"Sex": "", "Male": "Sex", "Baker": "Work"})
for _level in ("Never (ref.)", "Never (RC)", "Never, reference", "Never [reference group]", "Ref", "<40", "\u226440a", "Never (Ref)*"):
    _group_case(f"the level that others are compared with is no title: {_level}",
                [("Visits", 0, ""), (_level, 0, ""), ("Often", 0, "35")], {"Often": "Visits"})
for _title in ("Dependent variable (ref. no visit)", "Model 1", "Preference", "Visits before 2019"):
    _group_case(f"... but this is one: {_title}", [("Visits", 0, ""), (_title, 0, ""), ("Often", 0, "35")], {"Often": _title})
_made = label_cells([dict(cell(1, 1, "Sex"), indent=0), dict(cell(2, 1, "Male"), indent=1), cell(2, 2, "Oaks"), cell(2, 3, "42"),
                     cell(3, 2, "Elms"), cell(3, 3, "41")])
_got = [(c["row_label"], c["row_group"]) for c in _made if c["col"] == 3]
check("a row that takes the label above takes its group too", _got == [("Male", "Sex")] * 2, _got)
_got = [c["row_group"] for c in label_cells([cell(1, 1, "Item", "header"), cell(1, 2, "Rate", "header"), cell(2, 1, "Sex"), cell(3, 1, "Male"),
                                             cell(3, 2, "42"), cell(4, 1, "A note", "note")])]
check("cells of the header and notes have no group", _got == ["", "", "", "Sex", "Sex", ""], _got)
_made = label_cells([dict(cell(1, 1, "Age"), row_span=2), cell(1, 2, ""), cell(2, 2, "41"), cell(3, 1, "Sex"), cell(3, 2, "42")])
_got = [(c["row_label"], c["row_group"]) for c in _made if c["col"] == 2 and c["text"]]
check("a label over two rows with a value in the second one only is no title of the rows below",
      _got == [("Age", ""), ("Sex", "")], _got)
check("no body rows: no groups", row_groups([cell(1, 1, "Item", "header")]) == {})

_pieces = [piece("Item", 50, 700), piece("Rate", 150, 700)]
for k, (_text, _shift, _value) in enumerate((("Sex", 0, None), ("Male", 8, "42"), ("Female", 8, "41"), ("Age", 0, "35"))):
    _pieces += [piece(_text, 50 + _shift, 680 - 12 * k)] + ([piece(_value, 150, 680 - 12 * k)] if _value else [])
_got = {c["row_label"]: c["row_group"] for c in build(_pieces, rules=[(696, 1.0)]) if c["col"] == 2 and c["role"] == "body"}
check("the indent of a label in a PDF table", _got == {"Male": "Sex", "Female": "Sex", "Age": ""}, _got)


def _xml_groups(rows, label_columns=1):
    """{row label: row_group} of an XML table with these rows."""
    text = re.sub(r"<tbody>.*</tbody>", lambda m: "<tbody>" + rows + "</tbody>", XML, flags=re.S)
    text = text.replace('<th rowspan="2">', f'<th rowspan="2" colspan="{label_columns}">')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "made_up.xml"
        path.write_text(text, encoding="utf-8")
        return {c["row_label"]: c["row_group"] for c in table_cells_xml_of(path) if c["role"] == "body" and c["col"] == 2}


_want_groups = {"Sex": "", "Male": "Sex", "Age": ""}
for _name, _cell in (("fixed spaces", "<td>\n &#160;&#8195;Male</td>"), ("its style", '<td style="padding-left: 10px">Male</td>'),
                     ("the style of its text", '<td><p style="text-indent:1em">Male</p></td>')):
    _got = _xml_groups("<tr><td>Sex</td><td>83</td></tr><tr>" + _cell + "<td>42</td></tr><tr><td>\n   Age</td><td>35</td></tr>")
    check(f"the indent of a label in XML: {_name}", _got == _want_groups, _got)
_got = _xml_groups('<tr><td colspan="2">Sex</td><td>83</td></tr><tr><td/><td>Male</td><td>42</td></tr><tr><td colspan="2">Age</td><td>35</td></tr>', label_columns=2)
check("... a column that is empty but for the upper labels", _got == _want_groups, _got)
_got = [_xml_groups(f"<tr><td>Sex</td><td>83</td></tr><tr>{_cell}<td>42</td></tr>")["Male"] for _cell in (
    '<td style="PADDING-LEFT: 2em">Male</td>', '<td style="padding-left:1rem">Male</td>', '<td style="padding-left:.8em">Male</td>',
    '<td><p><span style="padding-left:2em">Male</span></p></td>', '<td style="padding-left:2em;text-indent:-1em">Male</td>')]
check("... also in capitals, in other units, in the inner elements and with a first line that hangs out", _got == ["Sex"] * 5, _got)
_got = [_xml_groups(f"<tr><td>Sex</td><td>83</td></tr><tr>{_cell}<td>42</td></tr>").popitem()[1] for _cell in (
    '<td style="padding-left:1em;text-indent:-1em">Male</td>', '<td style="text-indent:-1em">Male</td>',
    '<td>Male<sup style="padding-left:2em">a</sup></td>', '<td><p>Male</p><p style="padding-left:2em"/></td>')]
check("... not when the first line starts at the left, nor by the style of what follows its text", _got == [""] * 4, _got)
_got = _xml_groups('<tr><td style="text-indent:-1em">Sex</td><td>83</td></tr><tr><td>Male</td><td>42</td></tr>')
check("... a label that hangs out is not further left than the others", _got == {"Sex": "", "Male": ""}, _got)

# Labels in three columns, and labels beside several rows
_levels = [[(1, "Item", 3), (4, "Rate")], [(1, "People")], [(2, "Sex")], [(3, "Male"), (4, "42")], [(3, "Female"), (4, "41")],
           [(2, "Age"), (4, "35")]]
_got = {c["row_label"]: c["row_group"] for c in label_cells(join_indent(_grid(*_levels))) if c["text"] in ("42", "41", "35")}
check("labels indented by one and by two columns", _got == {"Male": "People / Sex", "Female": "People / Sex", "Age": "People"}, _got)
_rows = _grid([(1, "Item"), (2, "Level"), (3, "Rate")], [(1, "People")], [(1, "Sex"), (2, "Male"), (3, "42")], [(2, "Female"), (3, "41")])
next(c for c in _rows if c["text"] == "Sex")["row_span"] = 2
_got = [(c["row_label"], c["row_group"]) for c in label_cells(_rows) if c["text"] in ("42", "41")]
check("a label beside two rows: both stand under the title over it", _got == [("Sex", "People")] * 2, _got)
_rows = _grid([(1, "Item"), (2, "Level"), (3, "Rate")], [(1, "Sex")], [(2, "Male"), (3, "42")], [(2, "Female"), (3, "41")])
_got = [(c["row_label"], c["row_group"]) for c in label_cells(_rows) if c["text"] in ("Male", "42", "41")]
check("labels in the second column stand under the title in the first", _got == [("", "Sex"), ("Male", "Sex"), ("Female", "Sex")], _got)
_block = [(1, "Item"), (2, "Level"), (3, "Rate")], [(1, "People")], [(1, "Sex")]
_after = lambda *rows: [(c["row_label"], c["row_group"]) for c in label_cells(_grid(*_block, *rows)) if c["col"] == 3 and c["row"] > 1]  # noqa: E731
_got = _after([(2, "Male"), (3, "42")], [(1, "Weight"), (2, "in kg"), (3, "70")])
check("... which is no title of the labels after them: they stand under the one before", _got == [("Male", "People / Sex"), ("Weight", "People")], _got)
_got = [_after(row, [(1, "Weight"), (2, "in kg"), (3, "70")])[-1] for row in ([(2, "Mean"), (3, "Median")], [(2, "20-30"), (3, "42")])]
check("... it is one when the row under it has no level, or no values (headings)", _got == [("Weight", "Sex")] * 2, _got)
_rows = _grid([(1, "Item"), (2, "Level"), (3, "Rate")], [(2, "Male"), (3, "42")])
_got = [(c["row_label"], c["row_group"]) for c in label_cells(_rows) if c["text"] == "42"]
check("... under nothing without one", _got == [("Male", "")], _got)


# A table over two pages of which the second shows fewer columns
def _part(rows, xs=(50, 150, 200, 250), y=700):
    return build([piece(text, x, y - 12 * r) for r, row in enumerate(rows) for text, x in zip(row, xs) if text], rules=[(y - 4, 1.0)])


_heads_of = ("Town", "Oaks", "Elms", "Firs")
_one = _part([_heads_of, ("Ayton", "11", "12", "13"), ("Beford", "21", "22", "23"), ("Cewick", "31", "32", "33")])
_width = lambda cells: max(c["col"] + c["col_span"] - 1 for c in cells)  # noqa: E731
_long = _part([("Town", "Trees", "", "Firs"), ("Deham", "all oaks of the town", "", "43"), ("Eastby", "every oak of it", "", "53")])
check("the parts as each page shows them", [_width(p) for p in (_one, _long)] == [4, 3], [_width(p) for p in (_one, _long)])
_got = common_columns([_one, _long])
check("a text that lies across two columns of the other part: each keeps its own", _got[0] is _one and _got[1] is _long, _got)
_less = build([piece(text, x, 700 - 12 * r) for r, row in enumerate([("Deham", "41", "", "43"), ("Eastby", "51", "", "53")])
               for text, x in zip(row, (80, 180, 230, 280)) if text])
check("a part with an empty column shows three", _width(_less) == 3, _width(_less))
for _name, _order in (("first", 0), ("last", 1)):
    _parts = [_one, _less] if _order == 0 else [_less, _one]
    _got = {c["text"]: c["col"] for c in common_columns(_parts)[1 - _order] if c["col"] > 1}
    check(f"... with those of the wider part, which stands {_name}, it has four", _got == {"41": 2, "43": 4, "51": 2, "53": 4}, _got)
_got = common_columns([_one, [cell(1, 1, "Deham"), cell(1, 2, "41")], []])
check("cells that were not made from positions stay as they are", _got[1:] == [[cell(1, 1, "Deham"), cell(1, 2, "41")], []], _got[1:])
check("... and nothing else is there", common_columns([[], []]) == [[], []])


class _Body:
    """What fitted_columns reads of a table."""
    size = 10.0

    def __init__(self, *spans):
        self.body = [dict(left=a, right=b) for a, b in spans]


_cols = [(0, 40), (100, 120), (150, 170)]
_got = fitted_columns(_cols, _Body((30, 60), (128, 155), (182, 195)))
check("columns moved to the start of the part, as wide as what stands in them", _got == [(30, 60), (128, 155), (182, 195)], _got)
_got = fitted_columns(_cols, _Body((0, 30), (155, 165)))
check("... or as they were where nothing stands", _got == [(0, 30), (100, 120), (155, 165)], _got)
_got = fitted_columns(_cols, _Body((0, 60), (100, 135), (150, 165)))
check("a text that reaches into the gap from the left", _got == [(0, 60), (100, 135), (150, 165)], _got)
_got = fitted_columns(_cols, _Body((0, 30), (90, 118), (140, 165)))
check("... or from the right", _got == [(0, 30), (90, 118), (140, 165)], _got)
_got = fitted_columns(_cols, _Body((0, 30), (110, 160)))
check("... but not one across it", _got is None, _got)


# ... and in the outputs: tables.csv, values.csv, the JSON of a paper
from parse import parse_paper  # noqa: E402

_XML_IN = XML.replace("<td>1.2</td><td>25%</td></tr>", '<td>1.2</td><td>25%</td></tr>\n<tr><td>&#160;&#160;Night</td><td>1.3</td><td>20%</td></tr>')
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "made_up.xml"
    path.write_text(_XML_IN, encoding="utf-8")
    batch(ROOT / "tests/profiles/thematic_synthesis.yaml", [path], Path(tmp) / "out", log=None, tables_too=True)
    with open(Path(tmp) / "out" / "tables.csv", encoding="utf-8-sig") as f:
        _got = {r["text"]: (r["row_group"], r["row_label"]) for r in csv.DictReader(f)}
    _want = {"25%": ("", "Pain"), "20%": ("Pain", "Night"), "12%": ("", "Mood")}
    check("tables.csv has the group of a row", {k: _got.get(k) for k in _want} == _want, _got)
    _got = {c["text"]: (c["row_group"], c["row_label"]) for c in parse_paper(path)["tables"][0]["cells"]}
    check("the JSON of a paper has it", {k: _got.get(k) for k in _want} == _want, _got)

_said = ["The halls were counted in the spring by two people of the town.", "They wrote the numbers of the trees down in a book of the library.",
         "The next part tells what the guests thought of the trees and halls."]
_two_pages = [[("text", 72, 760, 10, "Results"), ("text", 72, 740, 10, _said[0]), ("text", 72, 690, 9, "Table 1. Made-up halls")]
              + ruled(680, [("Ayton", "11", "12"), ("Beford", "21", "22"), ("Cewick", "31", "32")], ("Town", "Oaks", "Elms")),
              [("text", 72, 780, 9, "Table 1. (continued)")]
              + ruled(770, [("Deham", "", "42"), ("Eastby", "", "52")], ("", "", ""))
              + [("text", 72, 700 - 14 * i, 10, t) for i, t in enumerate(_said)]]
with tempfile.TemporaryDirectory() as tmp:
    pdf = Path(tmp) / "two_pages.pdf"
    make_layout_pdf(pdf, _two_pages)
    _tables = []
    extract_sentences(pdf, tables=_tables)
    _got = [(t["page"], c["col"], c["header"]) for t in _tables for c in t["cells"] if c["text"] in ("32", "42", "52")]
check("a second page with an empty column has the columns and the headings of the first",
      _got == [(1, 3, "Elms"), (2, 3, "Elms"), (2, 3, "Elms")], [(t["table"], t["cells"]) for t in _tables])

_m = tagged_page.index(marked(6, 72, 665, "Beta study"))
_indented = tagged_page[:_m] + [marked(6, 81, 665, "Beta study")] + tagged_page[_m + 1:]
with tempfile.TemporaryDirectory() as tmp:
    pdf = Path(tmp) / "tagged.pdf"
    make_layout_pdf(pdf, [_indented], tables={0: [tag_rows]})
    _tables = []
    extract_sentences(pdf, tables=_tables)
    _got = {c["row_label"]: c["row_group"] for c in _tables[0]["cells"] if c["col"] == 2 and c["role"] == "body"}
check("the indent of a label in a tagged table", _got == {"Alpha study": "", "Beta study": "Alpha study", "Gamma study": ""}, _got)

_group_case("from two steps in, back to the edge", [("Town", 0, ""), ("Sex", 1, ""), ("Male", 2, "42"), ("Age", 0, "35")], {"Male": "Town / Sex", "Age": ""})
_group_case("a title among indented rows ends their group", [("Town", 0, "83"), ("Male", 1, "42"), ("Work", 1, ""), ("Baker", 1, "35")],
            {"Town": "", "Male": "Town", "Baker": "Work"})
_group_case("... and the word alone is no mark of such a level", [("Visits", 0, ""), ("Cost of the reference", 0, ""), ("Often", 0, "35")],
            {"Often": "Cost of the reference"})
_got = _xml_groups("<tr><td>Sex</td><td>83</td></tr><tr><td>&#8195;Male</td><td>42</td></tr><tr><td>Age</td><td>35</td></tr>")
check("one wide space is an indent in XML", _got == _want_groups, _got)

# Headings and rows of a table that rules one after the other change (review 22)
_got = _unnamed((182, 198, 2, 1, 1), (242, 262, 4, 1, 1))
check("a column without a name goes to one heading only", _got == [(2, 2), (4, 1)], _got)
_both = [at(230, 270, "Soil depth"), at(210, 230, "Loam", y=684), at(270, 290, "Clay", y=684)]
_got = widest_on_rule(_both[:1], [_both[1:]], _COLS, dict(zip(map(id, _both), [(3, 1), (3, 1), (4, 1)])), ((697, 1.0, 50, 410),), 8.0)
check("a heading over a rule may stand over the columns of names under it in its own row", list(_got.values()) == [(3, 2)], _got)


def _centre(x, text, y):
    return piece(text, x - 2 * len(text), y)


_joined = [piece("Hall", 50, 720)] + [_centre(x, text, y) for x, y, text in (
    (160, 720, "Tea"), (280, 720, "Milk"), (160, 708, "(n = 4)"), (280, 708, "(n = 5)"),
    (160, 690, "Cups"), (250, 690, "Jugs"), (340, 690, "Pots"), (400, 690, "Pans"))]
for _k in range(5):
    _joined += [piece(f"Place {_k}", 50, 670 - 14 * _k)] + [_centre(x, f"{_k}.{x // 60}", 670 - 14 * _k) for x in (160, 220, 280, 340, 400)]
_got = [(c["row"], c["col"], c["col_span"], c["text"]) for c in build(_joined, rules=[(684, 1.0)]) if c["role"] == "header"]
check("a heading between two columns stands over both, also under two rows of headings that were joined",
      (1, 2, 1, "Tea (n = 4)") in _got and (2, 3, 2, "Jugs") in _got and (2, 2, 1, "Cups") in _got, _got)

for _value in ("-0.4", "\u2212 3.1", "\u2013", ".05"):
    _got = _placed(lines_as_rows, *_TREES, [(540, "Fir", "small", "18"), (520, "Yew", None, _value)])
    check(f"a line with the value {_value} is a row of its own", _got[3:] == [["Fir", "small", "18"], ["Yew", _value]], _got)
_got = _placed(lines_as_rows, *_TREES, [(540, "Fir", "small", "18"), (520, "Yew", "- by the lake", None)])
check("... not a dash before words", _got[3:] == [["Fir", "small", "18", "Yew", "- by the lake"]], _got)

from table_rows import rows_left  # noqa: E402
_r = [[piece(f"{c}{k}", 50 + 100 * c, 700 - 10 * k) for c in range(2)] for k in range(5)]
_tall = {id(_r[0][0]): 3, id(_r[3][0]): 2, id(_r[4][1]): 1}
_got = lambda after: list(rows_left(_tall, _r, after).values())  # noqa: E731
check("a cell over three rows stands over three when nothing is joined", _got(_r) == [3, 2, 1], _got(_r))
_after = [_r[0], _r[1] + _r[2], _r[3], _r[4]]
check("... over two when two of them become one row", _got(_after) == [2, 2, 1], _got(_after))
_after = [_r[0], _r[1], _r[2], _r[3] + _r[4]]
check("... and the others as before", _got(_after) == [3, 1, 1], _got(_after))
_after = [_r[0], _r[1], _r[2] + _r[3], _r[4]]
check("... to the end of the row that its last row is in", _got(_after) == [3, 2, 1], _got(_after))
_got = _got([_r[0], _r[1], _r[2], _r[4], _r[3]])
check("... at least over its own row, when the last one moves up", _got == [3, 1, 1], _got)
_got = lambda after: list(rows_left(_tall, _r, after).values())  # noqa: E731
_tall = {id(_r[3][0]): 9}
check("... at most to the end of the table", _got(_r) == [2], _got(_r))
# ... in a whole table: names in the middle of blocks between rules, and two rows that the last rules join
from unittest import mock  # noqa: E402
import table_rows  # noqa: E402
_blocks = [piece(text, x, 700) for text, x in zip(("Hall", "Drink", "Cups"), (50, 200, 300))]
_lines_drawn = [(696, 1.0, 50, 330)]
for _k in range(9):
    _blocks += [piece(f"Drink {_k}", 200, 684 - 14 * _k), piece(f"{_k}.5", 300, 684 - 14 * _k)]
    _lines_drawn.append((680 - 14 * _k, *((1.0, 50, 330) if _k % 3 == 2 else (0.5, 200, 330))))
    if _k % 3 == 1:
        _blocks.append(piece(f"Hall {_k // 3 + 1}", 50, 684 - 14 * _k))
_labels = lambda cells: {c["text"]: c["row_label"] for c in cells if c["role"] == "body" and c["col"] == 2}  # noqa: E731
_got = _labels(build(_blocks, rules=_lines_drawn))
check("a name in the middle of a block is the label of its rows", list(_got.values()) == ["Hall 1"] * 3 + ["Hall 2"] * 3 + ["Hall 3"] * 3, _got)
with mock.patch.object(table_rows, "rows_that_go_on", lambda rows, cols, size: rows[:4] + [rows[4] + rows[5]] + rows[6:]):
    _got = [(c["text"], c["row_span"]) for c in build(_blocks, rules=_lines_drawn) if c["role"] == "body" and c["col"] == 1]
check("... and stands over the rows that are left when two of them became one", _got == [("Hall 1", 3), ("Hall 2", 2), ("Hall 3", 3)], _got)

# The lines of one heading, one under the other in the middle of its columns
from types import SimpleNamespace  # noqa: E402
from table_heads import _heading_spans, goes_on_below  # noqa: E402


def _goes_on(top, below, rules=(), spans=None, gap=1):
    """The columns that the headings `top` (left, right) take over from the
    line below, gap points under them; the letters are 8 points high."""
    line = [dict(left=a, right=b, top=708, bottom=700) for a, b in top]
    under = [dict(left=a, right=b, top=700 - gap, bottom=692 - gap) for a, b in below]
    got = goes_on_below(line, under, {id(q): s for q, s in zip(under, spans or [(2, 3)] * len(under))}, list(rules), 8.0)
    return [got.get(id(p)) for p in line]


_got = [_goes_on([(200, 260)], [(190, 270)]), _goes_on([(203, 263)], [(190, 270)])]
check("a heading over the middle of the next line is part of it, not one beside the middle", _got == [[(2, 3)], [None]], _got)
_got = [_goes_on([(200, 260)], [(190, 270)], [(699.5, 0.8, *ends)]) for ends in ((190, 270), (300, 400))]
check("... not over a rule; one beside it does not count", _got == [[None], [(2, 3)]], _got)
_got = [_goes_on([(180, 280)], [(200, 260), (270, 320)]), _goes_on([(215, 245), (250, 270)], [(190, 270)])]
check("... nor over two headings, or two over one", _got == [[None], [None, None]], _got)
_got = [_goes_on([(200, 260)], [(190, 270)], gap=gap) for gap in (3, 12)]
check("... nor far above it", _got == [[(2, 3)], [None]], _got)
_line = lambda y, *texts: [piece(text, x, y) for text, x in texts]  # noqa: E731
_mid = lambda text, x: (text, x - 2 * len(text))  # noqa: E731  (4 points a letter)
_at = [50, 100] + [160 + 60 * k for k in range(8)]
_names = _line(686, *zip(["No", "Hall"] + ["Low", "High"] * 4, _at))
_row = _line(713, _mid("Open to guests", 198)) + _line(703, *[_mid(text, x) for text, x in (
    ("(days)/per week", 198), ("In early May", 318), ("In early June", 438), ("In early July", 558))])
_cols = [(x, x + 24) for x in _at]
_got = _heading_spans([(True, _row), (True, _names), (False, _line(668, *[("1.250", x) for x in _at]))], 1, _cols, _cols,
                      SimpleNamespace(rules=[(700, 0.8, 155, 610)], spanning=[(700, 155, 610)], share=[(700, 0.8)],
                                      left=50, right=610, sides=[]), 8.0)
check("... among the headings of a table: over two columns, as its second line",
      [_got[id(p)] for p in _row] == [(3, 2), (3, 2), (5, 2), (7, 2), (9, 2)], [_got[id(p)] for p in _row])

# ... from the same left edge, or in the row of headings below
from table_heads import wrapped_headings  # noqa: E402
_five = [(50, 90), (150, 190), (220, 230), (260, 300), (330, 340)]


def _wrapped(*lines, first=1, spans=(), rules=()):
    """{text: (first column, columns)} that wrapped_headings gives, for lines of (text, left); the first ones are the row of
    headings, the others are the rows below. spans: the columns of the first line so far."""
    rows = [_line(700 - 10 * k, *line) for k, line in enumerate(lines)]
    known = {id(p): span for p, span in zip(rows[0], spans)}
    known.update((id(p), (1, 1)) for row in rows[1:first] for p in row)
    got = wrapped_headings(rows[:first], rows[first:], known, _five, list(rules), 8.0)
    return {p["text"]: got[id(p)] for row in rows for p in row if id(p) in got}


_ratios = [("Crude OR", 150), ("Adjusted OR", 260)], [("(95% CI)", 150), ("P", 220), ("(95% CI) ", 260), ("P ", 330)]
_got = _wrapped(*_ratios, first=2, spans=[(2, 2), (4, 2)])
check("a heading that goes on in the next line with a bracket stands over the columns of its text",
      _got == {"Crude OR": (2, 1), "(95% CI)": (2, 1), "Adjusted OR": (4, 1), "(95% CI) ": (4, 1)}, _got)
_got = _wrapped(*_ratios, spans=[(2, 2), (4, 2)])
check("... also when the next line is the next row of headings", _got == {"Crude OR": (2, 1), "Adjusted OR": (4, 1)}, _got)
_got = _wrapped([("Crude ratio", 150)], [("(CI)", 164), ("P", 220)], spans=[(2, 2)])
check("... or has the same middle", _got == {"Crude ratio": (2, 1)}, _got)
for _name, _lines, _more in (
        ("a word with a capital letter under it is a heading of its own", ([("Crude OR", 150)], [("Tea", 150), ("P", 220)]), {}),
        ("not from another edge and middle", ([("Crude OR", 150)], [("(CI)", 174), ("P", 220)]), {}),
        ("not over a rule", _ratios, dict(rules=[(699, 1.0)])),
        ("not over the headings of a group", ([("Halls", 150)], [("(n = 12)", 150)], [("Tea", 150), ("Milk", 220)]), {})):
    _got = _wrapped(*_lines, spans=[(2, 2), (4, 2)][:len(_lines[0])], **_more)
    check(f"... {_name}", _got == {}, _got)
_got = _wrapped([("Crude OR", 150)], [("(95% CI)", 150)], [("Tea", 150), ("P", 218)], [("value", 220)], spans=[(2, 2)])
check("... nor when a heading further down has none but it above", _got == {}, _got)
_got = _wrapped([("Crude OR", 150), ("P", 220)], [("(95% CI)", 150), ("value", 218)], [("low", 150), ("two", 222)], spans=[(2, 2), (3, 1)])
check("... but when that has a heading of its own above", _got.get("Crude OR") == (2, 1), _got)

_got = _wrapped([("Share", 150)], [("of all", 150)], [("guests seen in all", 150)], first=3, spans=[(2, 2)])
check("a heading of three lines has one place for all of them, over the columns of the longest",
      _got == {"Share": (2, 2), "of all": (2, 2), "guests seen in all": (2, 2)}, _got)
# ... in a whole table with a rule under its headings
_items = [("Hall", 50, 694), ("Crude OR", 150, 705), ("Adjusted OR", 300, 705), ("(95% CI)", 150, 694), ("P", 230, 694), ("(95% CI)", 300, 694), ("P", 380, 694)]
_items += [(text, x, 676 - 12 * k) for k in range(4) for text, x in ((f"Ward {k + 1}", 50), (f"1.{k}2 (0.9, 1.8)", 150), (f"0.{k}3", 230), (f"2.{k}4 (1.1, 2.9)", 300), (f"0.{k}5", 380))]
_cells = build([piece(text, x, y) for text, x, y in _items], rules=[(690, 1.0)])
_got = {c["text"]: c["header"] for c in _cells if c["role"] == "body" and c["text"] in ("1.02 (0.9, 1.8)", "0.03", "2.04 (1.1, 2.9)", "0.05")}
check("the P values beside such a heading are not under its first line",
      _got == {"1.02 (0.9, 1.8)": "Crude OR (95% CI)", "0.03": "P", "2.04 (1.1, 2.9)": "Adjusted OR (95% CI)", "0.05": "P"}, _got)

# Labels of a few lines in the middle of the rows between two rules
from table_rows import ruled_labels  # noqa: E402
_scenes = [(0, ("", "Tea", "21", "")), (10, ("Hall", "Milk", "22", "")), (15, ("with garden", "", "", "")), (20, ("", "Bread", "23", "")),
           (40, ("", "Tea", "31", "")), (47, ("Ward", "", "", "")), (53, ("of the town", "", "", "")), (60, ("", "Bread", "33", ""))]
_across = [(708, 1.0), (690 - 7, 1.0), (690 - 60, 1.0)]


def _in_rules(lines, rules=_across):
    return joined(lambda rows, cols, size: ruled_labels(rows, cols, rules, size), *lines)


_scenes[1] = (8, ("Hall", "", "", ""))
_scenes.insert(1, (10, ("", "Milk", "22", "")))
_scenes[3] = (14, ("with garden", "", "", ""))
_got = _in_rules(_scenes)
check("labels in the middle of the rows between two rules go to the first of them",
      _got == ([["Hall", "with garden", "Tea", "21"], ["Milk", "22"], ["Bread", "23"], ["Ward", "of the town", "Tea", "31"], ["Bread", "33"]],
               {"Hall": 3, "with garden": 3, "Ward": 2, "of the town": 2}), _got)
_plain_rows = (alone(_scenes), {})
_got = _in_rules(_scenes, [(708, 1.0), (683, 0.5), (630, 1.0)])
check("... not of rules over a part of the table", _got == _plain_rows, _got)
_got = _in_rules(_scenes[:5])
check("... nor when only one group is like this", _got == (alone(_scenes[:5]), {}), _got)
_high = _scenes[:5] + [(40, ("Ward", "Tea", "31", "")), (60, ("", "Bread", "33", ""))]
check("... or the label stands beside the first row", _in_rules(_high) == (alone(_high), {}), _in_rules(_high))
_own = _scenes[:5] + [(40, ("Ward", "Tea", "31", "")), (60, ("Shed", "Bread", "33", ""))]
check("... or each row has its own", _in_rules(_own) == (alone(_own), {}), _in_rules(_own))

_items = [("Scene", 50, 700), ("Drink", 150, 700), ("Guests", 250, 700)]
for _n, (_top_line, _label) in enumerate(((680, "Hall"), (640, "Ward"), (600, "Shed"))):
    _items += [(text, x, _top_line - 10 * k) for k, name in enumerate(("Tea", "Milk", "Bread")) for text, x in ((name, 150), (f"{_n + 2}{k}", 250))]
    _items += [(_label, 50, _top_line - 5), (f"no. {_n + 1}", 50, _top_line - 15)]
_cells = build([piece(text, x, y) for text, x, y in _items], rules=[(695, 1.0), (647 + 2, 1.0), (607 + 2, 1.0)])
_got = [(c["row"], c["row_span"], c["text"]) for c in _cells if c["role"] == "body" and c["col"] == 1]
check("... in a whole table each label is one cell over its rows",
      _got == [(2, 3, "Hall no. 1"), (5, 3, "Ward no. 2"), (8, 3, "Shed no. 3")], _got)

# A table of one row whose rules go on below it
from pdf_tables import is_box_text, rules_go_on  # noqa: E402
from pdf_text import table_rows  # noqa: E402
from table_grid import label_cells  # noqa: E402
from sentences import Vocabulary  # noqa: E402
_top_rows = [text_line("Hall Tea Milk", 50, 700, 8), text_line("Ward 1 2.1 2.5", 50, 688, 8)]
_below = [text_line(f"Ward {k} {k}.1 {k}.5", 50, 640 - 12 * k, 8) for k in range(2, 6)]
_one = [cell(1, 1, "Hall", role="header"), cell(1, 2, "Tea", role="header"), cell(2, 1, "Ward 1"), cell(2, 2, "2.1")]


def _cut(below=570, x0=50, x1=134, cells=_one, lines=_top_rows + _below):
    return rules_go_on(lines, _top_rows, 680, cells, [(50, 712, 134), (50, 698, 134), (x0, below, x1)])


check("one row, and a rule of the table far below it with lines between: the table may be cut", _cut(), "")
_near = _top_rows + [text_line("Ward 2 2.1 2.5", 50, 676, 8)]
check("... not a rule that closes it, or near it", not _cut(679) and not _cut(650, lines=_near), (_cut(679), _cut(650, lines=_near)))
check("... nor a rule with other ends", not _cut(x0=40, x1=300), "")
check("... nor with nothing between", not _cut(lines=_top_rows), "")
_ruled = [(50, 712, 134), (50, 698, 134), (50, 672, 134), (50, 606, 134), (50, 570, 134)]
_next = _top_rows + [text_line("Table 2. Halls of the north", 50, 660, 8)] + _below


def _rules_on(rules, lines=_top_rows + _below, rows=_top_rows):
    return rules_go_on(lines, rows, 680, _one, rules)


check("... a near rule and lines between those after it: the table has one after each row", _rules_on(_ruled), "")
check("... not when lines stand before the last one only", not _rules_on(_ruled[:3] + _ruled[4:]), "")
check("... nor for the rules of the next table", not _rules_on(_ruled, _next), "")
check("... nor when only a rule far above the table has the same ends", not _rules_on([(50, 780, 134), (50, 570, 134)]), "")
_turned = [SimpleNamespace(**dict({k: getattr(ln, k) for k in ("size", "left", "right", "top", "bottom", "text")}, angle=90)) for ln in _top_rows]
check("... nor for a table turned sideways", _rules_on(_ruled, rows=_turned) is False, "")
check("... nor when it has two rows", not _cut(cells=_one + [cell(3, 1, "Ward 2")]), "")
_got = [table_rows([dict(kind="table", label="Table 1. Halls", page=1, caption="", cells=label_cells([dict(c) for c in _one]), cut=cut)], Vocabulary(["Halls"]))[0]["check"] for cut in (True, False)]
check("... which table_check says", ["rows missing" in text for text in _got] == [True, False], _got)

# The lines of a text box, not of a flow chart
_got = [is_box_text(text_line(text, 50, 700, 10), 10) for text in (
    "The guests came to the hall in the morning and had tea.", "GUESTS ASKED IN THE TOWN HALL AND THE LIBRARY (n = 24)",
    "2001 2002 2003 2004 2005 the hall and tea 2006 2007 2008 2009 2010", "Hall Ward Shed Garden Library Museum Theatre of the Town")]
check("running text in a box has words in small letters, labels and numbers have not", _got == [True, False, False, False], _got)

# Tables turned sideways, headings set up the page, and tables that go on (December 2026)
from pdf_layout import name_parts, turned_page  # noqa: E402
from pdf_tables import (  # noqa: E402
    GOES_ON, headings_over, lines_beside, ruled_tables, sideways_page, table_cells, upended_headings)


def _upright(text, x, y, angle=270, size=8):
    """A line set up the page (angle 270) or down it (90): x its left side, y its foot (its top when it runs down)."""
    step = 4 if angle == 270 else -4
    ln = Line([(c, x, min(y + step * k, y + step * (k + 1)), x + size, max(y + step * k, y + step * (k + 1)), -1)
               for k, c in enumerate(text)])
    ln.angle, ln.size = angle, size
    return ln


_towns_rows = [text_line(text, x, 690 - 12 * k, 8) for k, name in enumerate(("Ayton", "Beford", "Cewick", "Deham"))
               for text, x in ((name, 50), (f"{k}1", 152), (f"{k}2", 202), (f"{k}3", 252))]
for _angle in (270, 90):
    _foot = 700 if _angle == 270 else 760
    _set_up = [_upright(text, x, _foot, _angle) for text, x in (("Oaks in all", 150), ("Elms", 200), ("Old", 250), ("firs", 259))]
    _want = {150: "Oaks in all", 200: "Elms", 250: "Old firs" if _angle == 270 else "firs Old"}
    _got = {round(p["left"]): p["text"] for p in upended_headings(_set_up + _towns_rows, 0)}
    check(f"headings set {'up' if _angle == 270 else 'down'} the page, one of them in two lines", _got == _want, _got)
    _got = {c["text"]: c["header"] for c in table_cells(_set_up + _towns_rows, [(50, 698, 270, 698.5)]) if c["text"] in ("01", "12", "33")}
    check("... are the headings of the columns under them", _got == {"01": _want[150], "12": _want[200], "33": _want[250]}, _got)
_got = [upended_headings(lines, 0) for lines in (_set_up[:2] + _towns_rows, _set_up + _towns_rows[:4])]
check("... not two alone, nor over one row", _got == [[], []], _got)
_got = [p["text"] for p in upended_headings(_set_up[:3] + [_upright("Elms", 200, _foot, _angle)] + _towns_rows, 0)]
check("... one drawn twice in the same place is there once", _got == ["Oaks in all", "Elms", "Old"], _got)
_low = [_upright(text, x, 600, 270) for text, x in (("Oaks", 150), ("Elms", 200), ("Firs", 250))]
check("... nor beside the rows", upended_headings(_low + _towns_rows, 0) == [], upended_headings(_low + _towns_rows, 0))
_long = [_upright(text, x + 9 * k, 700) for x in (150, 200, 250) for k, text in enumerate(("Trees", "of the", "town"))]
_got = [c["text"] for c in table_cells(_long + _towns_rows[:8], [], side=0)]
check("... of more lines than the rows have: the caption says that the rows run across the page",
      [t for t in _got if t[0] in "AB0"] == ["Ayton", "01", "02", "03", "Beford"], _got)

_turned_rows = [_upright(text, 80 + 12 * k, y) for k, row in enumerate((("Town", "Oaks", "Elms"), ("Ayton", "11", "12"), ("Beford", "21", "22")))
                for text, y in zip(row, (60, 160, 260))]
_footer = [text_line(c, 300 + 6 * k, 40, 8) for k, c in enumerate("DOWNLOADED")]
_got = [[c["text"] for c in table_cells(_turned_rows + _footer, [], side=side)] for side in (270, None)]
check("the caption says which way a table is turned, when more lines run the other way",
      _got[0] == ["Town", "Oaks", "Elms", "Ayton", "11", "12", "Beford", "21", "22"] and "Ayton" not in _got[1], _got)
_got = [c["text"] for c in table_cells(_turned_rows[:1] + _footer, [], side=270)]
check("... not when one line only runs its way", "Town" not in _got and _got, _got)

_no = lambda text: False  # noqa: E731
_side = [*_turned_rows, text_line("Journal of Small Homes", 50, 800, 8)]
_up = [upright(ln) for ln in _side]
check("a page turned sideways without a caption is a table that goes on", sideways_page(_side, _up, {0}, _no) == list(range(1, 9)))
_named = [_upright("Table 4. Trees of the towns", 66, 60), *_side]
check("... not with a caption on it", sideways_page(_named, [upright(ln) for ln in _named], set(), _no) == [])
check("... nor when most lines run across the page", sideways_page(_side[7:] + _towns_rows, [upright(ln) for ln in _side[7:] + _towns_rows], set(), _no) == [])
check("a page is turned when more than half of its lines are", [turned_page(p) for p in (_side, _side[8:], _towns_rows)] == [True, False, False])


class _Finder(pdf_tables.FloatFinder):
    """A page with a table turned sideways, the caption last. The grid of
    its own rows is good or not; the lines of small print below are always one."""
    def __init__(self, good):
        cells = [cell(r, c, "5") for r in (1, 2, 3) for c in (1, 2)]
        super().__init__(SimpleNamespace(lines=_page_lines, grid=lambda rows, side: cells if good else [],
                                         block_grid=lambda rows: cells if rows else []), 10.0, _no, _no, False)
        self.taken = {0, 3}


_page_lines = [_upright(text, x, 60) for text, x in (("Town Homes", 80), ("Alpha 12", 92), ("Beta 14", 104), ("Table 2. Homes", 60))]
_got = []
with mock.patch.object(pdf_tables, "small_block", lambda *args, **kw: [2]):
    for _good in (True, False):
        _found = _Finder(_good).find_grid(dict(at=3, bottom=60, top=68, left=60, right=68, label="Table 2. Homes", lines=[]), _page_lines[:1])
        _got.append([ln.text for ln in _found[0]])
check("a table turned sideways with more lines beside it than it has gets those, not small print lower on the page",
      _got == [["Town Homes", "Alpha 12", "Beta 14"], ["Town Homes", "Beta 14"]], _got)

check("words at the end of a table that goes on", [bool(GOES_ON.fullmatch(t)) for t in (
    "(Table 1 continues on next page)", "Table 2 continued on the following page", "Table 1 continues on page 5", "(continues on next page)")]
    == [True, True, False, False])
check("... also of a table of the online part, with two spaces", bool(GOES_ON.fullmatch("(eTable  1 continues on next page)")))
check("... and at the start of its next part", [bool(CONTINUES.fullmatch(t)) for t in ("Table 2 continued", "(Table 2 continues)", "(continued)")]
      == [True, True, True])
_part = [dict(kind="table", page=n, label=label, caption=caption, lines=lines) for n, label, caption, lines in (
    (4, "Table (no caption, page 4)", "", ["Ayton 11", "(Table 1 continues on next page)"]),
    (5, "Table 2: Halls", "Table 2: Halls", []), (6, "Table 1: Trees", "Table 1: Trees of the towns", ["Beford 21"]))]
name_parts(_part)
check("a part without a caption that says which table goes on has the name of that table",
      [(f["label"], f["caption"]) for f in _part][0] == ("Table 1: Trees", "Table 1: Trees of the towns"), _part)
_part[0].update(label="Table (no caption, page 4)", caption="", lines=["Ayton 11", "(Table 3 continues on next page)"])
name_parts(_part)
check("... not of another one", _part[0]["label"] == "Table (no caption, page 4)", _part)
_part[0].update(lines=["Ayton 11", "(eTable  1 continues on next page)"])
name_parts(_part)
check("... Table 1 is not eTable 1", _part[0]["label"] == "Table (no caption, page 4)", _part)
_part[2].update(label="eTable 1: Trees")
name_parts(_part)
check("... eTable 1 is, however many spaces there are", _part[0]["label"] == "eTable 1: Trees", _part)


def _ruled(end="", over=(), size=8.0, repeated=_no):
    """The first column of the tables without a caption on a page: a rule
    over the table, one under its first row and, when end is empty, one under the last."""
    lines = [text_line(text, x, 712, s) for text, x, s in over]
    lines += [text_line(text, x, 694 - 12 * k, size) for k, name in enumerate(("Town", "Ayton", "Beford", "Cewick", "Deham"))
              for text, x in ((name, 50), (f"{k}1", 200), (f"{k}7", 350))]
    lines += [text_line(end, 50, 632, size)] if end else []
    rules = [(50, 698, 400, 698.5), (50, 683, 400, 683.5)] + ([] if end else [(50, 634, 400, 634.5)])
    found = ruled_tables(None, lines, 10.0, set(), repeated, page_rules=rules)
    return [[c["text"] for c in cells if c["col"] == 1] for _, cells in found]


_towns5 = ["Town", "Ayton", "Beford", "Cewick", "Deham"]
_got = [_ruled(), _ruled("(Table 1 continues on next page)"), _ruled("The trees are old.")]
check("the words that a table goes on end it as a rule does", _got == [[_towns5], [_towns5], []], _got)
_over = [("Place", 50, 8.0), ("Oaks", 200, 8.0), ("Elms", 350, 8.0)]
_next = "(Table 1 continues on next page)"
_got = [_ruled(_next, _over), _ruled(_next, _over[:1]), _ruled(_next, [(t, x, 10.0) for t, x, _ in _over])]
check("a row of headings right over the top rule is part of a table that goes on, not one piece or larger letters",
      _got == [[["Place", *_towns5]], [_towns5], [_towns5]], _got)
_got = [_ruled(_next, _over, size=10.0), _ruled(over=_over)]
check("... nor over a table in letters as large as the text, or one that says nothing of the kind", _got == [[_towns5], [_towns5]], _got)


def _tables_between(*rows, gaps=()):
    """How many tables two rules with these rows between them make: small print, the pieces of a row from x = 50, 90 and 350
    on; a wide gap before the words gaps of a piece."""
    lines = [text_line(text, x, 694 - 12 * k, 8, gaps) for k, row in enumerate(rows) for text, x in zip(row, (50, 90, 350)) if text]
    bottom = 694 - 12 * len(rows) + 6
    return len(ruled_tables(None, lines, 10.0, set(), _no,
                            page_rules=[(50, 706, 400, 706.5), (50, bottom, 400, bottom + 0.5)]))


_oaks = [("Town", "", "Oaks"), ("Ayton", "", "12"), ("Beford", "", "14"), ("Cewick", "", "16"), ("Deham", "", "18")]
_long = "The halls of the town are paid for by all who live there or come to see the old oaks"
_got = [_tables_between(*_oaks, *[(_long,)] * n) for n in (0, 6, 20)]     # 0, 6 of 16 and 20 of 30 lines
check("small print between rules is text when most lines run from side to side", _got == [1, 1, 0], _got)
_got = [_tables_between(*_oaks, *[row] * 20) for row in ((_long[:40],), ("", _long[:70]), ("Ayton " + "12 14 16 18 20 22 24 26 28 30 " * 3,))]
check("... not when they are short, stand in the second column or are numbers", _got == [1, 1, 1], _got)
_got = _tables_between(*_oaks, *[(_long[:70],)] * 20, gaps=(8,))
check("... nor when they are in two pieces", _got == 1, _got)


def _numbered(*rows):
    """The cells of the tables on a page with two rules, where the numbers 5 and 7 stand on page after page."""
    lines = [text_line("Journal of Trees", 50, 760, 8)] + [text_line("The trees are old.", 50, 748 - 10 * k, 8) for k in range(2)]
    lines += [text_line(t, x, 694 - 12 * k, 8) for k, row in enumerate(rows) for t, x in zip(row, (50, 200, 350)) if t]
    lines += [text_line("The halls are old too.", 50, 600 - 10 * k, 8) for k in range(3)]
    found = ruled_tables(None, lines, 10.0, set(), lambda t: t in ("5", "7"),
                         page_rules=[(50, 706, 400, 706.5), (50, 683, 400, 683.5), (50, 694 - 12 * len(rows) + 6, 400, 694.5 - 12 * len(rows) + 6)])
    return [[[c["text"] for c in cells if c["row"] == r + 1] for r in range(len(rows))] for _, cells in found]


_numbers = [("Town", "Oaks", "Elms"), ("Ayton", "5", "12"), ("Beford", "14", "7"), ("Cewick", "16", "5")]
_got = _numbered(*_numbers)
check("a number in a table is a cell, also when it stands on page after page", _got == [[list(row) for row in _numbers]], _got)
_got = _numbered(("", "7", "5"), ("Year", "5", "7"), ("", "7", "5"), ("", "5", "7"))
check("... but such numbers do not make a table", _got == [], _got)


def _two_captions(*wide):
    """(texts of the first table, of the second) in two columns, all lines given to the first."""
    lines = [text_line("Table 2 Trees", 50, 700, 9), text_line("Table 2 Continued", 320, 700, 9)]
    lines += [text_line(f"{side} {k}", x, 684 - 12 * k, 8) for side, x in (("left", 50), ("right", 322)) for k in range(3)]
    lines += [text_line(*w) for w in wide]
    tables = [dict(at=k, end=k + 1, left=lines[k].left, right=lines[k].right, bottom=691, table_lines=lines[2:] if not k else [], lines=[]) for k in (0, 1)]
    lines_beside(lines, tables)
    return [[ln.text for ln in t["table_lines"]] for t in tables]


_got = _two_captions()
check("two parts of a table side by side: each caption has the lines under it",
      _got == [["left 0", "left 1", "left 2"], ["right 0", "right 1", "right 2"]], _got)
_got = _two_captions(("a line of many words that lies in both of the columns of the page, from the left to the right", 50, 620, 8))
check("... not when a line lies in both columns", _got[1] == [], _got)
_got = _two_captions(("above", 330, 760, 8))
check("... a line above the second caption is not its", _got[1] == ["right 0", "right 1", "right 2"] and "above" in _got[0], _got)

# ... in a paper: a table over four pages turned sideways, with its caption on the first of them only


def _sideways(*rows, caption=""):
    """A page turned sideways: a caption and rows of texts, all running up the page."""
    texts = ([(caption, 60, 60, 10)] if caption else []) + [
        (text, 84 + 14 * k, y, 8) for k, row in enumerate(rows) for text, y in zip(row, (60, 260, 460)) if text]
    return [("raw", f"BT /F1 {size} Tf 0 1 -1 0 {x} {y} Tm ({text}) Tj ET") for text, x, y, size in texts]


_town_rows = [[(f"{name} {'abcd'[n]}", f"{n}{k}.5", f"{n}{k}.7") for k, name in enumerate(_towns)] for n in range(4)]
_pages = [_sideways(("Town", "Oaks in all", "Elms"), *rows, caption="" if n else "Table 1. Trees of the towns") for n, rows in enumerate(_town_rows)]
with tempfile.TemporaryDirectory() as tmp:
    make_layout_pdf(Path(tmp) / "t.pdf", [PROSE, *_pages, PROSE])
    _tables = []
    _rows = extract_sentences(Path(tmp) / "t.pdf", tables=_tables)
_got = [(t["page"], [c["text"] for c in t["cells"] if c["col"] == 1 and c["role"] == "body"]) for t in _tables]
check("a table goes on over pages turned sideways that have no caption",
      _got == [(n + 2, [row[0] for row in rows]) for n, rows in enumerate(_town_rows)], _got)
_got = {(c["header"], t["table"][:7]) for t in _tables for c in t["cells"] if c["role"] == "body" and c["col"] == 2}
check("... under the headings that stand on each of them, which are no running header", _got == {("Oaks in all", "Table 1")}, _got)
_got = {r["part"] for r in _rows if "Oaks" in r["sentence"] or " c 2" in r["sentence"]}
check("... and all of it is a table in the sentences too", _got == {"tables_figures"}, _got)


def _tables_of(*pages):
    """(page, label, text of each cell) of the tables of a paper with these pages between two pages of text."""
    with tempfile.TemporaryDirectory() as tmp:
        make_layout_pdf(Path(tmp) / "t.pdf", [PROSE, *pages, PROSE])
        tables = []
        extract_sentences(Path(tmp) / "t.pdf", tables=tables)
    return [(t["page"], t["table"][:7], [c["text"] for c in t["cells"]]) for t in tables]


_page = _sideways(("Town", "Oaks", "Elms"), *_town_rows[0], caption="Table 1. Trees of the towns")
_got = [[c for c in cells if c[-2:] == " a"] for _, _, cells in _tables_of(_page[1:-6] + _page[:1] + _page[-6:])]
check("a table turned sideways has all its rows, also when most come before the caption in the file", _got == [[f"{name} a" for name in _towns]], _got)
_set_up = [("raw", f"BT /F1 8 Tf 0 1 -1 0 {x + 9 * k} 660 Tm ({text}) Tj ET") for x in (204, 304, 404) for k, text in enumerate(("Trees", "of the", "town"))]
_page = [("text", 60, 710, 8, "Table 1. Trees of the towns"), *_set_up,
         *(("text", x, 640 - 14 * k, 8, text) for k, row in enumerate(_town_rows[0][:4]) for x, text in zip((60, 200, 300, 400), (*row, "7")))]
_got = [[c for c in cells if c[-2:] == " a" or "Trees" in c] for _, _, cells in _tables_of(_page)]
check("a table with more lines in its headings, set up the page, than in its rows",
      _got == [["Trees of the town"] * 3 + [f"{name} a" for name in _towns[:4]]], _got)

# in letters as large as the text of the paper the lines turned sideways alone show the next part
_large = [[("raw", op[1].replace("/F1 8 Tf", "/F1 10 Tf")) for op in page] for page in _pages[:2]]
_got = _tables_of(*_large)
check("... also in letters as large as the running text", [(p, name, [x for x in c if x[-2:] in (" a", " b")]) for p, name, c in _got]
      == [(2, "Table 1", [f"{name} a" for name in _towns]), (3, "Table 1", [f"{name} b" for name in _towns])], _got)

# the parts of a table side by side in the two columns of a page, the second caption last in the file


def _half(x, letter):
    """The rows of one part, at x."""
    rows = [("Town", "Oaks", "Elms")] + [(f"{name} {letter}", f"{k}1.4", f"{k}2.8") for k, name in enumerate(_towns)]
    return [("text", x + dx, 690 - 14 * k, 8, text) for k, row in enumerate(rows) for text, dx in zip(row, (0, 90, 160))]


_page = [("text", 60, 710, 8, "Table 1. Trees of the towns"), *_half(60, "a"), *_half(330, "b"), ("text", 330, 710, 8, "Table 1. Continued")]
_got = [[c for c in cells if c[-2:] in (" a", " b")] for _, _, cells in _tables_of(_page)]
check("two parts of a table side by side in a paper have their own rows",
      _got == [[f"{name} {letter}" for name in _towns] for letter in "ab"], _got)

from pdf_lines import CaptionsBeside  # noqa: E402

# ... also when both captions, and the rows of both parts, are lines of pdfium's that go over the whole page
_captions = [("text", 60, 710, 8, "Table 1. Trees of the towns"), ("text", 330, 710, 8, "Table 1. (Continued)")]
_a, _b = _half(60, "a"), _half(330, "b")
for _name, _parts in (("one part after the other", _a + _b), ("row by row", [t for k in range(0, len(_a), 3) for t in _a[k:k + 3] + _b[k:k + 3]])):
    _got = _tables_of(_captions + _parts)
    check(f"two captions on one line are two, {_name}",
          [[c for c in cells if c[-2:] in (" a", " b")] for _, _, cells in _got] == [[f"{name} {letter}" for name in _towns] for letter in "ab"], _got)


def _cut(*lines):
    """The texts of lines ((text, x), ...) after CaptionsBeside, each letter 4 points wide and 8 high."""
    beside, out = CaptionsBeside(), []
    for line in lines:
        chars = [(c, x + 4 * k, 0, x + 4 * k + 4, 8, 1) for text, x in line for k, c in enumerate(text + " ")]
        out.append(["".join(c[0] for c in piece).strip() for piece in beside.split(chars)])
    return out


_two = (("Table 1 Trees", 60), ("Table 1 (Continued)", 330))
_got = _cut(_two, (("Ayton 5", 60), ("Beford 7", 330)), (("Cewick 5", 60),), (("Dunham 7", 330),), (("Ayton 5", 60), ("Beford 7", 326)))
check("the lines after two captions side by side are cut at the same place",
      _got == [["Table 1 Trees", "Table 1 (Continued)"], ["Ayton 5", "Beford 7"], ["Cewick 5"], ["Dunham 7"], ["Ayton 5", "Beford 7"]], _got)
_line = "Hall 5 of the town with all of its lamps, which stand in rows from the door to the gate"
_got = _cut(_two, ((_line, 60),), (("Ayton 5", 60), ("Beford 7", 330)))
check("... up to one that runs over it", _got[1:] == [[_line], ["Ayton 5 Beford 7"]], _got)
_got = [len(line) for line in _cut((("Table 1 Trees and", 60), ("Table 2 Lamps", 134)), (("Trees", 60), ("Table 1 (Continued)", 330)),
                                   (("Table 1 Trees", 60), ("Table 1 has more", 330)), (("Ayton 5", 60), ("Beford 7", 330)))]
check("... not without a gap, a first caption or a second one, nor the lines after that", _got == [1, 1, 1, 1], _got)

# a table with its caption under the last part, on the next page
_part1 = [("text", x, 700 - 14 * k, 8, t) for k, row in enumerate([("Town", "Oaks", "Elms"), *_town_rows[0]]) for x, t in zip((60, 220, 380), row)]
_part2 = [("text", x, 700 - 14 * k, 8, t) for k, row in enumerate([("Town", "Oaks", "Elms"), *_town_rows[1]]) for x, t in zip((60, 220, 380), row)]
_ends = [("text", 300, 616, 8, "(Table 1 continues on next page)")]
_rules_at = lambda *ys: [("rect", 60, y, 400, 0) for y in ys]  # noqa: E731
_got = _tables_of(_part1 + _ends + _rules_at(712, 695), PROSE,
                  _part2 + _rules_at(712, 695, 634) + [("text", 60, 618, 8, "Table 1: Trees of the towns")])
check("the part before the page with the caption has the name of the table, also with a page of text between them",
      [(p, name) for p, name, _ in _got] == [(2, "Table 1"), (4, "Table 1")], _got)

# A rule under a heading: the headings under it
from table_heads import _under_rule  # noqa: E402
_below = [piece("p value", 200, 688), *(piece(t, x, 676) for t, x in (("Oaks", 150), ("Elms", 220), ("Firs", 290))), piece("old", 150, 664)]
_got = [p["text"] for p in _under_rule(piece("Trees", 215, 710), _below, [(705, 140, 330)], 8.0)]
check("the headings under a rule are in the first two lines", _got == ["p value", "Oaks", "Elms", "Firs"], _got)

# The title of a group of rows in bold, near the row under it
from table_rows import group_titles_off  # noqa: E402
_three = [(50, 90), (150, 180), (250, 280)]


def _titled(*lines):
    """The first text of each row that group_titles_off makes of lines (bold, texts), 12 points apart."""
    row = [dict(piece(text, x, 700 - 12 * k), bold=bold) for k, (bold, texts) in enumerate(lines)
           for text, x in zip(texts, (50, 150, 250)) if text]
    return [[p["text"] for p in part] for part in group_titles_off(row, _three, 8.0)]


_ay, _be = (False, ("Ayton", "11", "12")), (False, ("Beford", "21", "22"))
_got = _titled((True, ("North",)), _ay, (False, ("", "more", "")))
check("a title in bold over a row is a row", _got == [["North"], ["Ayton", "11", "12", "more"]], _got)
_got = _titled(_ay, (True, ("South",)), _be)
check("... also between two rows", _got == [["Ayton", "11", "12"], ["South"], ["Beford", "21", "22"]], _got)
_got = [_titled((bold, ("North", *beside)), (under, texts)) for bold, beside, under, texts in (
    (False, (), False, _ay[1]), (True, ("10",), False, _ay[1]), (True, (), True, _ay[1]), (True, (), False, ("goes on",)))]
check("... not without bold, with a cell beside it, over more in bold, or over the rest of its cell", [len(g) for g in _got] == [1, 1, 1, 1], _got)
_got = _titled(_ay, (True, ("South",)), (False, ("of the river", "21")))
check("... nor inside a row over a line of two cells: a long text may stand beside a label in bold", len(_got) == 1, _got)
# rows of two lines, 20 points apart, with a title 9 points over the third
_lines3 = [("Town", 50, 700, 1), ("Oaks", 150, 700, 1), ("Elms", 250, 700, 1)]
for _y, _name, _n in ((680, "Ayton", 1), (660, "Beford", 2), (631, "Cewick", 3), (611, "Deham", 4)):
    _lines3 += [(_name, 50, _y, 0), (f"small town {_n}", 150, _y, 0), ("by the river", 250, _y, 0), ("of the north", 150, _y - 9, 0)]
_lines3.append(("South", 50, 640, 1))
_got = [[c["text"] for c in build([dict(piece(t, x, y), bold=bool(b)) for t, x, y, b in _lines3]) if c["col"] == 1]]
check("... in a whole table", _got == [["Town", "Ayton", "Beford", "South", "Cewick", "Deham"]], _got)

# Two rows of headings: which columns a heading of the upper one stands over
def _heads_of(*items, rules=(), bold=(), rows=4, at=(50, 150, 250, 350, 450)):
    """[(row, column, columns, text)] of the headings over a table; items: (text, middle or left edge "<x", y)."""
    pieces = []
    for text, x, y in items:
        left = float(x[1:]) if isinstance(x, str) else x - 2 * len(text)
        pieces.append(dict(piece(text, left, y), bold=text in bold))
    pieces += [dict(piece(f"Ward {k}" if x == at[0] else f"{k}.{c}0", x, 676 - 14 * k), bold=False)
               for k in range(rows) for c, x in enumerate(at)]
    return [(c["row"], c["col"], c["col_span"], c["text"]) for c in build(pieces, rules=list(rules)) if c["role"] == "header"]


_base = [("Name", "<50", 698)]
_low_high = [("Low", 158, 706), ("dose", 158, 698), ("95% CI", 258, 702), ("High", 358, 706), ("dose", 358, 698), ("95% CI", 458, 702)]
_got = _heads_of(*_base, *_low_high, rules=[(686, 1.0, 50, 480)])
check("a heading beside the middle of one in two lines is under none of them",
      not any(span > 1 for _, _, span, _ in _got) and any(text.startswith("95% CI") for *_, text in _got), _got)
_got = _heads_of(*_base, ("Low dose", 208, 708), ("High dose", 408, 708), ("Mean", 158, 698), ("SD", 258, 698), ("Mean", 358, 698), ("SD", 458, 698),
                 rules=[(686, 1.0, 50, 480)])
check("... headings under a line of others are",
      [(1, 2, 2, "Low dose"), (1, 4, 2, "High dose")] == [h for h in _got if h[2] > 1], _got)
check("headings over others in one part of the header, without a rule between, are in two rows",
      _got == [(1, 1, 1, "Name"), (1, 2, 2, "Low dose"), (1, 4, 2, "High dose"), (2, 2, 1, "Mean"), (2, 3, 1, "SD"), (2, 4, 1, "Mean"), (2, 5, 1, "SD")], _got)

_got = _heads_of(("Hours of sleep in all", 308, 724), ("P", 358, 710), *[(t, x, 698) for t, x in (("Name", "<50"), ("All", 158), ("Men", 258), ("Women", 358), ("Rest", 458))],
                 rules=[(720, 0.7, 145, 480), (706, 0.5, 245, 480), (692, 1.0, 50, 480)])
check("a heading over a rule stands over the columns of the rule, also with one heading alone in the next line",
      next(h for h in _got if h[3].startswith("Hours"))[1:3] == (2, 4), _got)

_names = [("Author", "<50"), ("Year", "<150"), ("Place", "<250"), ("Kind", "<350"), ("Outcome", "<450")]


def _words(second_bold, later=()):
    """The roles of the second and third row: words in each cell, a rule under the first row."""
    rows = [[("Study", 50), ("Design", 350)], [(t, int(x[1:])) for t, x in _names]]
    rows += [[(f"{w} {k}", x) for w, x in zip(("Doe", "spring", "town", "survey", "sleep"), (50, 150, 250, 350, 450))] for k in "abcd"]
    pieces = [dict(piece(t, x, 708 - 18 * k), bold=k == 0 or k == 1 and second_bold or k in later) for k, row in enumerate(rows) for t, x in row]
    roles = {}
    for c in build(pieces, rules=[(702, 1.0, 50, 480)]):
        roles.setdefault(c["row"], c["role"])
    return roles[2], roles[3]


check("names in bold under the first rule are headings, over words too", _words(True) == ("header", "body"), _words(True))
_pair = [dict(piece(t, x, 708 - 18 * k), bold=k < 2) for k, row in enumerate(
    [("Study", "", "Design"), ("Doe", "", "survey"), *((n, "spring", k) for n, k in (("Roe", "trial"), ("Poe", "survey"), ("Moe", "trial")))])
         for t, x in zip(row, (50, 200, 350)) if t]
_got = [c["role"] for c in build(_pair, rules=[(702, 1.0, 50, 480)]) if c["text"] in ("Study", "Doe", "Roe")]
check("... two in bold are not", _got == ["header", "body", "body"], _got)
check("... not without bold, or when a later row is in bold too", [_words(False), _words(True, (4,))] == [("body", "body")] * 2,
      (_words(False), _words(True, (4,))))

from table_grid import stacked_headings  # noqa: E402


def _stack(*cells):
    """stacked_headings of one header row (column, columns, top, text) and a body row."""
    row = [dict(row=1, col=c, col_span=n, row_span=1, role="header", text=t, top=top) for c, n, top, t in cells]
    got = stacked_headings(row + [dict(row=2, col=1, col_span=1, row_span=1, role="body", text="Ayton", top=600)])
    return [(c["row"], c["col"], c["col_span"], c["row_span"], c["text"]) for c in got]


_got = _stack((1, 1, 700, "Name"), (2, 2, 710, "Tea"), (2, 1, 700, "Low"), (3, 1, 700, "High"), (4, 1, 705, "P"))
check("a heading over others in its row: one row above theirs, and those beside it reach over both",
      _got == [(1, 1, 1, 2, "Name"), (1, 2, 2, 1, "Tea"), (1, 4, 1, 2, "P"), (2, 2, 1, 1, "Low"), (2, 3, 1, 1, "High"), (3, 1, 1, 1, "Ayton")], _got)
_got = _stack((2, 3, 720, "Drinks"), (2, 2, 710, "Tea"), (2, 1, 700, "Low"), (3, 1, 700, "High"), (4, 1, 700, "Milk"))
check("... three rows of them", [h[:2] + h[3:] for h in _got] == [
    (1, 2, 1, "Drinks"), (2, 2, 1, "Tea"), (2, 4, 2, "Milk"), (3, 2, 1, "Low"), (3, 3, 1, "High"), (4, 1, 1, "Ayton")], _got)
_got = _stack((2, 2, 710, "Tea"), (2, 1, 700, "low"), (3, 1, 700, "high"))
check("... in small letters too, when more than one stands under it", [h[4] for h in _got] == ["Tea", "low", "high", "Ayton"], _got)
_got = _stack((1, 1, 720, "Name"), (2, 1, 710, "tea"), (2, 1, 700, "Low"))
check("... and one that stands over another does not go on with it", [(h[0], h[4]) for h in _got] == [(1, "Name"), (1, "tea"), (2, "Low"), (3, "Ayton")], _got)
_got = _stack((1, 1, 700, "Name"), (2, 2, 710, "Tea"), (2, 1, 700, "(n = 45)"))
check("... a line alone under one that goes on with it is joined to it", _got[:2] == [(1, 1, 1, 1, "Name"), (1, 2, 2, 1, "Tea (n = 45)")] and len(_got) == 3, _got)
_got = _stack((1, 1, 700, "Name"), (2, 1, 700, "Tea"), (3, 1, 690, "Milk"))
check("... and headings side by side stay in one row", {h[0] for h in _got[:3]} == {1} and _got[3][0] == 2, _got)

# a rule a little above the first line of a table tells its heading from the rest of the caption
from pdf_tables import table_cells  # noqa: E402

_lines = [text_line("Trees counted in both of the two old woods", 50, 720, 10)] + [
    text_line(t, x, 704, 10) for t, x in (("Tree", 50), ("North", 200), ("South", 300), ("East", 400))] + [
    text_line(t, x, 684 - 14 * k, 10) for k in range(4) for t, x in ((f"Kind {'ABCD'[k]}", 50), (f"1{k}.5", 200), (f"2{k}.5", 300), (f"3{k}.5", 400))]


def _first(above):
    """The role of the first line when a rule lies so many points above it."""
    cells = table_cells(_lines, [(48, 690, 422, 690.4), (48, 720 + above, 422, 720.4 + above)])
    return next(c["role"] for c in cells if c["text"].startswith("Trees counted"))


check("a rule up to a letter's height above the first line: this line is a heading, not the rest of the caption",
      [_first(k) for k in (0, 5, 8)] == ["header"] * 3, [_first(k) for k in (0, 5, 8)])
check("... a rule further up is that of the page or over the caption", _first(20) == "note", _first(20))

# but it is no rule of the table's rows: with it five rules, one for each row
_pieces = [piece("Theme", 50, 330), piece("Taste", 50, 316), piece("Price", 50, 246), piece("What is cheap", 130, 170),
           piece("What the shop has", 130, 108), piece("Place", 50, 86)]
_rules = [(y, 1.0, 50, 290) for y in (96, 202, 257, 327)]
_got = [[c["text"] for c in build(_pieces, rules=r) if c["row"] == 4] for r in (_rules, _rules + [(341, 1.0, 50, 290)])]
check("... and it is not counted with the rules between the rows", _got == [["What is cheap"]] * 2, _got)

# a heading set at the left of its columns
def _left_set(x, at=(200, 260, 340)):
    """The columns of the heading at x over the column at 200; the one at 260 has no heading."""
    rows = [[("Tree", 50, 700), ("Size", x, 700), ("South", at[2], 700)]]
    rows += [[(t, a, 684 - 12 * k) for t, a in zip((f"Kind {'ABCDE'[k]}", f"from 1{k}.5", f"to 2{k}.5", f"3{k}.5"), (50, *at))] for k in range(5)]
    return [h[1:] for h in heads_of(rows, [(697, 1.0, 50, 360)]) if h[0] == "Size"]


check("a heading at the left edge of its column stands over the next one too, which has none", _left_set(200) == [(2, 2)], _left_set(200))
check("... not one in the middle of its column", _left_set(210) == [(2, 1)], _left_set(210))

# XML: a raised number after a number in a cell gets a "^"
_CELLS = [("a number with a footnote", "4<sup>1</sup>", "4^1"),
          ("... with a link to it", '4<xref ref-type="table-fn" rid="f1"><sup>1</sup></xref>', "4^1"),
          ("... inside the raised letters", '4<sup><xref ref-type="table-fn" rid="f1">1</xref></sup>', "4^1"),
          ("... with two", "0.36%<sup>1,2</sup>", "0.36%^1,2"),
          ("... with more after it", "25<sup>3</sup> (7)", "25^3 (7)"),
          ("a space before it", "25 <sup>3</sup>", "25 3"),
          ("a power of ten", "6 x 10<sup>5</sup>", "6 x 10^5"),
          ("a list after a 10 is no exponent", "10<sup>12,13</sup>", "1012,13"),
          ("a raised number after a word", "Elm<sup>2</sup>", "Elm2"),
          ("a raised letter", "7.1<sup>a</sup>", "7.1a"),
          ("a lowered number", "4<sub>1</sub>", "41"),
          ("a citation has its brackets", '2011<sup><xref ref-type="bibr" rid="r1">13</xref></sup>', "2011[13]")]
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "raised.xml"
    path.write_text(XML.replace("<p>Heterogeneity was high", "<p>We met 45<sup>1</sup> guests. Heterogeneity was high").replace(
        "<tr><td>Mood</td><td>0.9</td><td>12%</td></tr>",
        "".join(f"<tr><td>Ward {k}</td><td>{inner}</td><td>{k}%</td></tr>" for k, (_, inner, _) in enumerate(_CELLS))),
        encoding="utf-8")
    _got = {c["row_label"]: c["text"] for c in table_cells_xml_of(path) if c["col"] == 2 and c["role"] == "body"}
    for k, (_name, _, _want) in enumerate(_CELLS):
        check(f"XML cell: {_name}", _got.get(f"Ward {k}") == _want, _got.get(f"Ward {k}"))
    _said = [u["sentence"] for u in extract_sentences_xml(path)]
    check("... also in the text of the row", "Ward 0 | 4^1 | 0%" in _said, _said)
    check("... and in the running text it is a plain number", "We met 451 guests." in _said, _said)

import pdf_lines  # noqa: E402
# The "^" has no size: a cell stands where it stood without it
_number, _mark, _raised = ("4", 50, 100, 54, 108, 0), ("^", 54, 104, 54, 104, -1), ("1", 54, 104, 56, 108, 1)
_got = [Line(chars).fragments() for chars in ([_number, _raised], [_number, _mark, _raised])]
check("the mark of a raised number does not move its cell", _got == [[("41", 50, 100, 56, 108)], [("4^1", 50, 100, 56, 108)]], _got)
# ... also at the start of a line, where pdfium may cut it; but after a 10 it is left to with_powers
_got = []
for _text in ("14", "10", "4%", "Elm"):
    _chars = [(ch, 50 + 4 * k, 100, 54 + 4 * k, 108, k) for k, ch in enumerate(_text)]
    _end = _chars[-1][3]
    _next = [(ch, _end + 2 * k, 104, _end + 2 * k + 2, 108, 10 + k) for k, ch in enumerate("3,4")]
    with mock.patch.object(pdf_lines, "char_origin", lambda textpage, k, angle=0: 104 if k >= 10 else 100):
        _got.append([ln.text for ln in pdf_lines.with_raised_numbers(None, [Line(_chars), Line(_next)])])
check("a raised number at the start of a line has its mark, not after a 10 or a word",
      _got == [["14", "^3,4"], ["10", "3,4"], ["4%", "^3,4"], ["Elm", "3,4"]], _got)
# ... nor after a line that runs in another direction, or next to a character that is not in pdfium's list (index -1)
_got = []
for _angle, _low, _high in ((0, 1, 10), (90, 1, 10), (0, -1, 10), (0, 1, -1)):
    _ends = Line([("1", 50, 100, 54, 108, 0), ("4", 54, 100, 58, 108, _low)])
    _ends.angle = _angle
    with mock.patch.object(pdf_lines, "char_origin", lambda textpage, k, angle=0: {10: 104, 0: 100, 1: 100}.get(k, 104 if _high < 0 else 100)):
        _got.append([ln.text for ln in pdf_lines.with_raised_numbers(None, [_ends, Line([("3", 58, 104, 60, 108, _high)])])])
check("... nor after a line in another direction or next to a character without a place",
      _got == [["14", "^3"], ["14", "3"], ["14", "3"], ["14", "3"]], _got)
# A tagged table: pdfium may start a new line at a raised number; its "^" has no tag
_lines = [text_line(text, x, y, size) for text, x, y, size in (
    ("Hall", 50, 700, 8), ("Seeds", 200, 700, 8), ("Elm", 50, 688, 8), ("4", 200, 688, 8), ("^1", 204, 690, 5))]
for _n, _ln in enumerate(_lines):
    _ln.chars = [(*c[:5], -1 if c[0] == "^" else min(_n, 3)) for c in _ln.chars]
_got = cells_from_tags(_lines, [[dict(row=n // 2 + 1, col=n % 2 + 1, row_span=1, col_span=1, head=n < 2, th=n < 2, mcids={n})
                                 for n in range(4)]], list(range(4)))
check("tagged table: the mark of a raised number on a line of its own stays in its cell",
      [c["text"] for c in _got if c["col"] == 2] == ["Seeds", "4^1"], _got)
from pdf_tables import outside_text, ruled_above  # noqa: E402

# A table between rules with its caption under the last rule, in letters of the running text
_halls = [("Hall", "Seeds", "Trees"), ("Elm", "14", "31"), ("Oak", "25", "42"), ("Ash", "36", "53"), ("Fir", "47", "64")]


def over_caption(rows):
    """A page with rows [(x, y, text)] between rules, the caption right under the last one, and running text."""
    return ([("rect", 72, y, 300, 0) for y in (760, 744, 688)] + [("text", x, y, 10, text) for x, y, text in rows]
            + [("text", 72, 672, 10, "Table 1. Seeds of each hall")]
            + [("text", 72, 640 - 14 * k, 10, _prose[0][4]) for k in range(12)])


def grids_in(*pages):
    """The rows of each table with "Table" in its label."""
    with tempfile.TemporaryDirectory() as tmp:
        make_layout_pdf(Path(tmp) / "g.pdf", list(pages))
        found = read_pages_and_floats(Path(tmp) / "g.pdf", None)[1]
    out = []
    for f in found:
        if f["kind"] == "table" and f["label"].startswith("Table"):
            rows = {}
            for c in f["cells"]:
                rows.setdefault(c["row"], []).append(c["text"])
            out.append([rows[r] for r in sorted(rows)])
    return out


_want = [list(row) for row in _halls]
_found = grids_in(PROSE, over_caption([(72 + 100 * c, 748 - 13 * r, text) for r, row in enumerate(_halls)
                                       for c, text in enumerate(row)]), PROSE)
check("a table between rules right over its caption, in letters of the running text, is read", _found == [_want], _found)
_side = [("rect", x, 72, 0, 300) for x in (82, 98, 154)] + [
    ("raw", f"BT /F1 10 Tf 0 1 -1 0 {x} {y} Tm ({text}) Tj ET") for x, y, text in
    [(94 + 13 * r, 72 + 100 * c, text) for r, row in enumerate(_halls) for c, text in enumerate(row)]
    + [(170, 72, "Table 1. Seeds of each hall")]]
_found = grids_in(PROSE, _side, PROSE)
check("... also on a page turned sideways", _found == [_want], _found)
_up = [text_line("Hall", 72, 756, 10), text_line("Elm", 72, 735, 10), text_line("Oak", 72, 722, 10),
       text_line("Table 1. Seeds of each hall", 72, 672, 10)]


def over(rules, lines=_up, taken=(), at=3, repeated=lambda text: False):
    return ruled_above(lines, at, set(taken), repeated, rules)


_three = [(72, 760, 372), (72, 744, 372), (72, 688, 372)]
check("... its lines are those between the rules with the same ends", over(_three) == [0, 1, 2], over(_three))
check("... not up to a rule of another width", over([(72, 790, 200), (72, 760, 300), (72, 744, 372), (72, 688, 372)]) == [1, 2],
      over([(72, 790, 200), (72, 760, 300), (72, 744, 372), (72, 688, 372)]))
check("... nothing when the last rule stands far over the caption", over([(72, 800, 372), (72, 780, 372), (72, 716, 372)]) == [])
check("... nor when a line stands between them", over(_three, _up + [text_line("as we said", 72, 680, 10)]) == [])
check("... nor the lines of another table", over(_three, taken={1}) == [])
_two = _up[:2] + [text_line("Table 2. Trees of each hall", 72, 722, 10), _up[3]]
check("... nor over another caption", over(_three, _two) == [], over(_three, _two))

# ... the text of the other column of the page is beside the rules, whatever its height
_beside = [text_line("as we said of it", 400, y, 10) for y in (764, 750, 741, 728, 715, 702, 689, 680, 667)]
_found = over(_three, _up + _beside)
check("... nor the running text beside the rules, which does not keep the table from being read", _found == [0, 1, 2], _found)
_wide = _up[:2] + [text_line("as we said of the halls of the town and of the trees in the yards behind them, all of them", 72, 722, 10), _up[3]]
check("... nor a line that goes on over the ends of the rules", _wide[2].right > 400 and over(_three, _wide) == [], over(_three, _wide))
_titled = _up[:2] + [text_line("Trees", 72, 722, 13), _up[3]]
check("... nor a heading in larger letters: such rules part the sections of a page", over(_three, _titled) == [], over(_three, _titled))
_words = [a + b for a in ("red", "blue", "green", "grey", "pink") for b in ("bird", "leaf", "wood", "lamp", "moon", "hill", "pond", "gate", "bell", "ship")]
_rows = _halls + [("All the halls of the town in the years of the long war",)]
_left = ([("rect", 54, y, 240, 0) for y in (760, 744, 675)]
         + [("text", 54 + 80 * c, 748 - 13 * r, 10, text) for r, row in enumerate(_rows) for c, text in enumerate(row)]
         + [("text", 54, 656, 10, "Table 1. Seeds of each hall")]
         + [("text", 54, 628 - 12 * k, 10, f"{_words[k + 30]} people of the town were asked twice.")
            for k in range(20)])
for _up_by in (0, 6):
    _found = grids_in(PROSE, _left + [("text", 320, 762 + _up_by - 12 * k, 10, f"{word} people of the town were asked twice.")
                                      for k, word in enumerate(_words[:30])], PROSE)
    check(f"a table over its caption in the left column of a page, the lines of the right one {_up_by} points higher",
          _found == [[list(row) for row in _rows]], _found)

# Whole numbers alone in their line are cells, not page numbers
_counted = [["Group", "Halls", "Kept"], ["2", "Elm and Oak", "Ash"], ["3", "Fir and Yew", "Box"], ["4", "Bay and Ivy", "Fig"],
            ["5", "Nut and Pear", "Plum"]]
_order = [(0, c) for c in range(3)] + [(r, 0) for r in range(1, 5)] + [(r, c) for r in range(1, 5) for c in (1, 2)]
_page = ([("text", 72, y, 10, text) for y, text in ((828, "Made-up Journal of Halls"), (816, "Spring"))]
         + over_caption([((72, 220, 300)[c], 748 - 13 * r, _counted[r][c]) for r, c in _order]))
_found = grids_in(PROSE, _page, PROSE)
check("a column of whole numbers, each alone in its line, stays in a table over its caption", _found == [_counted], _found)
_numbers = [text_line(text, 72, 700 - 12 * k, 10) for k, text in enumerate(["12", "Hall", "Elm", "3", "Oak", "Ash", "Fir", "Yew", "7"])]
_found = [k for k in range(9) if outside_text(_numbers, k, lambda text: text.isdigit())]
check("... a number on the first or last lines of the page is a page number", _found == [0, 8], _found)

# Review 34: tables with a letter or a part in their number, tables in the columns of a page, and tags
def _two_tables(first, second, later_head=("Town", "Halls")):
    """(roles of the first row, headings of the last cell) of the second of two tables of two columns."""
    def made(head, *rows):
        return label_cells([cell(r, c, text, "header" if r == 1 else "body") for r, row in enumerate([head, *rows], 1) for c, text in enumerate(row, 1)])
    _cells = [made(("Tree", "Seeds"), ("Oak", "12"), ("Elm", "14")), made(later_head, ("Ayton", "3"), ("Beford", "5"))]
    got = table_rows([dict(kind="table", label=text.partition("|")[0], caption=text.replace("|", " "), page=n, cells=cells)
                      for n, (text, cells) in enumerate(zip((first, second), _cells), 1)], Vocabulary([""]))[1]["cells"]
    return [c["role"] for c in got if c["row"] == min(c["row"] for c in got)], got[-1]["header"]


_own, _goes = (["header"] * 2, "Halls"), (["body"] * 2, "Seeds")
_got = [_two_tables(a, b) for a, b in (("Table 1a", "Table 1b"), ("Table 1", "eTable 1"), ("Table 1.1", "Table 1.2"), ("Table 2-1", "Table 2-2"))]
check("Table 1a and 1b, Table 1 and eTable 1, Table 1.1 and 1.2, Table 2-1 and 2-2 are tables of their own", _got == [_own] * 4, _got)
_got = [_two_tables(a, b) for a, b in (("Table 1a", "Table 1A (continued)"), ("Table 1", "TABLE 1Continued"), ("Table 1.", "Table 1."),
                                      ("Table 1.|Trees of the town", "Table 1.|(cont.) Halls"), ("Table 1.|Trees of the town", "Table 1.|Trees of the to"))]
check("... a later part with the same number goes on: it says so, has no title or the same one", _got == [_goes] * 5, _got)
_got = _two_tables("Table 1.|Trees of the town", "Table 1.|Halls of the town")
check("... not one with the same number and another title (a supplement)", _got == _own, _got)
_got = _two_tables("Table 1 (Continued)", "Table 1.|Trees of the town")
check("... a first part that says it goes on has no title", _got == _goes, _got)

_hall_rows = [("Town", "Oaks", "Elms"), ("Ayton", "11", "17"), ("Beford", "21", "27"), ("Cewick", "31", "37"), ("Deham", "41", "47")]


def _beside_text(*right, rules=(), size=8.0):
    """The rows of the tables without a caption on a page with one in the left
    column, next to lines (text, x, top, size) in the right one."""
    lines = [text_line(t, x, 694 - 12 * k, size) for k, row in enumerate(_hall_rows) for t, x in zip(row, (50, 140, 210))]
    lines += [text_line(*x) for x in right]
    found = ruled_tables(None, lines, 10.0, set(), lambda t: False,
                         page_rules=[(50, y, 250, y + 0.5) for y in (698, 683, 634)] + list(rules))
    return [[[c["text"] for c in cells if c["row"] == r] for r in sorted({c["row"] for c in cells})] for _, cells in found]


_halls_read = [[list(row) for row in _hall_rows]]
_asked = "The people of the town were asked what they thought of it."
_got = [_beside_text(*[(_asked, 300, 694 - 12 * k, 10) for k in range(n)], size=size) for n, size in ((4, 8.0), (1, 10.0))]
check("a table between rules in the left column: the lines of the right one are not its rows", _got == [_halls_read] * 2, _got)
_mills = [("Mill", "Wheels"), ("North", "51"), ("South", "61"), ("West", "71")]
_got = _beside_text(*[(t, x, 688 - 12 * k, 8) for k, row in enumerate(_mills) for t, x in zip(row, (300, 420))],
                    rules=[(300, y, 500, y + 0.5) for y in (692, 677, 640)])
check("... two tables side by side, with rules at other heights", sorted(_got) == sorted(_halls_read + [[list(row) for row in _mills]]), _got)

# a column with few texts between others
_few = [dict(piece(t, x, 700 - 10 * k), right=r) for k in range(50)
        for t, x, r in [("Oak", 10, 40)] * (k < 30) + [("5", 70, 90)] * (k < 3) + [("7", 160, 190), ("8", 220, 250), ("9", 280, 310)]]
_got = columns(_few, 8.0)
check("a column with three texts in a table of 183 is one, also after another column", _got == [(10, 40), (70, 90), (160, 190), (220, 250), (280, 310)], _got)
_got = columns([p for p in _few if p["text"] != "5" or p["bottom"] == 700], 8.0)
check("... one text alone is none", _got == [(10, 40), (160, 190), (220, 250), (280, 310)], _got)
_got = columns([dict(p, left=-p["right"], right=-p["left"]) for p in _few if p["text"] != "7"], 8.0)
check("... a column of three texts next to last", _got == [(-310, -280), (-250, -220), (-90, -70), (-40, -10)], _got)

# a raised letter stays when its piece is cut at a wide space
_raised = [dict(piece("1.23 4.56", 150, 700), right=200, words=[("1.23", 150, 166), ("4.56", 184, 200)]), dict(piece("a", 200, 704, 5, 3))]
_got = [(p["text"], p["left"], p["right"]) for p in cut_at_wide_spaces(join_raised(_raised, 8.0), [(150, 166), (184, 203)], 8.0)[0]]
check("a raised letter stays when its piece is cut at a wide space", _got == [("1.23", 150, 166), ("4.56a", 184, 203)], _got)
check("... and the pieces given are not changed", _raised[0]["words"][-1] == ("4.56", 184, 200), _raised)

# a tagged table that holds one letter of the lines
_lines = [text_line(text, x, 712 - 12 * r, 8) for r, row in enumerate(_hall_rows) for text, x in zip(row, (50, 140, 210))]
for _n, _ln in enumerate(_lines):
    _ln.chars = [(*c[:5], 99 if (_n, k) == (6, 0) else 0) for k, c in enumerate(_ln.chars)]
_stray = [dict(row=r, col=1, row_span=1, col_span=1, head=False, th=False, mcids={m}) for r, m in ((1, 99), (2, 98))]
for _ln in _lines[9:10]:
    _ln.chars[0] = (*_ln.chars[0][:5], 98)
_got = cells_from_tags(_lines, [_stray], list(range(100)))
check("a tagged table with one letter of two lines is not that of the lines", _got is None, _got)

# a bare label in the size of the running text over a rule and the headings
_heads8 = text_line("Town Oaks Elms", 50, 686, 8, (1, 2))
_got = [title_end([text_line("Table 2", 50, 700, 10), ln, text_line("Ayton 11 17", 50, 674, 8, (1, 2))], 0, 10.0)
        for ln in (_heads8, text_line("Trees of each town", 50, 686, 8), text_line("Trees of each town", 50, 688, 10))]
check("under a bare label, a row of headings is no title; a line in one piece is", _got == [1, 2, 2], _got)

# rows without a text, and cells over several rows
_rowed = [(1, 1, 1, "Tree"), (1, 2, 1, "Seeds"), (2, 1, 3, "Oak"), (2, 2, 1, "12"), (3, 2, 1, ""), (4, 2, 1, "14"), (5, 1, 1, "Elm"), (5, 2, 1, "16")]
_lines, _cells = [], []
for _n, (_r, _c, _high, _text) in enumerate(_rowed):
    _cells.append(dict(row=_r, col=_c, row_span=_high, col_span=1, head=_r == 1, th=_r == 1, mcids={_n}))
    if _text:
        _ln = text_line(_text, 50 if _c == 1 else 200, 712 - 12 * _r, 8)
        _ln.chars = [(*c[:5], _n) for c in _ln.chars]
        _lines.append(_ln)
_got = [(c["row"], c["row_span"], c["text"], c["row_label"]) for c in cells_from_tags(_lines, [_cells], list(range(9))) if c["text"]]
check("a cell over an empty tagged row, which is left out, has one row less", _got == [
    (1, 1, "Tree", ""), (1, 1, "Seeds", ""), (2, 2, "Oak", "Oak"), (2, 1, "12", "Oak"), (3, 1, "14", "Oak"), (4, 1, "Elm", "Elm"), (4, 1, "16", "Elm")], _got)

from pdf_tags import _tagged_place  # noqa: E402
_places = [(1, (50, 90)), (2, (150, 180)), (3, (230, 260)), (4, (310, 340))]
_got = [_tagged_place((195, 215), 2, _places), _tagged_place((275, 295), 2, _places), _tagged_place((195, 215), 1, _places)]
check("a short heading between two columns stands over both, by its tag", _got == [(2, 2), (3, 2), (2, 1)], _got)
_got = [_tagged_place((312, 330), 2, [_places[0], _places[2], _places[3]]), _tagged_place((240, 250), 2, [_places[0], _places[2], _places[3]])]
check("... two columns are two when a column without texts lies further left", _got == [(3, 2)] * 2, _got)

_got = [(c["col"], c["text"]) for c in tagged_header([cell(1, 1, "", "header"), cell(1, 2, "Trees", "header", 2), cell(1, 3, "", "header"),
                                                      cell(1, 4, "Halls", "header"), cell(1, 5, "", "header"), *(cell(r, c, f"{r}{c}") for r in (2, 3, 4) for c in range(1, 6))])
        if c["role"] == "header"]
check("an empty heading cell under a heading over two columns does not push the next one to the right",
      _got == [(1, ""), (2, "Trees"), (4, "Halls"), (5, "")], _got)
_got = [c["role"] for c in tagged_header([cell(1, 1, "", "header"), cell(1, 2, "Trees", "header", 2), cell(2, 1, ""), cell(2, 2, "Oaks"), cell(2, 3, "Elms"),
                                          *(cell(r, c, f"{r}{c}") for r in (3, 4, 5) for c in (1, 2, 3))]) if c["row"] == 2]
check("the row made a header row has all its cells in it", _got == ["header"] * 3, _got)

_empties = _grid([(1, "Item", 2), (3, "Group A"), (4, "Group B")], [(1, "Sex"), (2, ""), (3, ""), (4, "")],
                 [(1, ""), (2, "Male"), (3, "31"), (4, "42")], [(1, ""), (2, "Female"), (3, "33"), (4, "44")])
_got = [(c["row"], c["col"], c["text"], c["row_label"]) for c in tagged_header(_empties) if c["text"]]
check("the indent of the labels is no column either when its cells are there, empty", _got == [
    (1, 1, "Item", ""), (1, 2, "Group A", ""), (1, 3, "Group B", ""), (2, 1, "Sex", "Sex"), (3, 1, "Male", "Male"), (3, 2, "31", "Male"), (3, 3, "42", "Male"),
    (4, 1, "Female", "Female"), (4, 2, "33", "Female"), (4, 3, "44", "Female")], _got)
_high = [dict(cell(2, 1, "Oak"), row_span=2), cell(2, 2, "12"), cell(3, 1, ""), cell(3, 2, "14"), cell(4, 1, ""), cell(4, 3, "9")]
_got = [c["row_label"] for c in label_cells([cell(1, 1, "Tree", "header"), cell(1, 2, "Seeds", "header"), *_high]) if c["text"] in ("12", "14", "9")]
check("an empty cell under a label of two rows does not take its place", _got == ["Oak", "Oak", ""], _got)

_got = moved([(1, 1, "Hall"), (2, 2, "Tea"), (3, 1, "Milk"), (5, 2, "Ale")], [(1, 1, "Hall"), (2, 2, "Tea"), (4, 1, "Milk"), (5, 1, "Ale")])
check("a heading beside a wrong one keeps its columns where the page shows it over one of them",
      _got == [(1, 1, "Hall"), (2, 2, "Tea"), (4, 1, "Milk"), (5, 2, "Ale")], _got)

from table_grid import spans_to_next  # noqa: E402
_heads2 = [cell(1, 2, "Trees", "header", 2), cell(2, 2, "Seeds", "header", 2), cell(1, 5, "Halls", "header")]
spans_to_next(_heads2, 5)
check("headings of two rows over the same columns both go on to the next one", [c["col_span"] for c in _heads2] == [3, 3, 1], _heads2)

_got = [(c["row"], c["col"]) for c in tagged_header([cell(1, 1, "Tree", "header"), cell(1, 2, "Seeds", "header"), cell(2, 2, "12"), cell(2, 1, "Oak"), cell(4, 1, "Fir"), cell(3, 1, "Elm")])]
check("the cells of a tagged table come in the order of their places, whatever the order of the tags",
      _got == [(1, 1), (1, 2), (2, 1), (2, 2), (3, 1), (4, 1)], _got)
_lines = [text_line("Tree", 50, 700, 8), text_line("Seeds", 150, 700, 8), text_line("Oak", 50, 688, 8), text_line("12", 150, 688, 8)]
for _n, _ln in enumerate(_lines):
    _ln.chars = [(*c[:5], _n) for c in _ln.chars]
_got = [c["row_span"] for c in cells_from_tags(_lines, [[dict(row=n // 2 + 1, col=n % 2 + 1, row_span=1000 if n == 2 else 1, col_span=1, head=n < 2, th=n < 2, mcids={n})
                                                         for n in range(4)]], list(range(4)))]
check("a tagged cell over more rows than the table has ends with it", _got == [1, 1, 1, 1], _got)

_two_rows = [text_line("Hall 1 is open", 50, 700, 8), text_line("Hall 2 is open", 50, 688, 8)]
_got = [ln.text for ln in split_notes(_two_rows + [text_line("a", 50, 666, 8), text_line(_note, 56, 663, 8)], [])[1]]
check("the mark of a note goes with it also under a table of two lines", _got == ["a", _note], _got)

# a text turned on its side says nothing about the highest line of the page
_lines = [text_line(_name3, 50, 700, 10), *(text_line(f"Hall {k}", 50, 690 - 12 * k, 8) for k in (1, 2, 3)), text_line("Journal of Halls", 50, 780, 8), text_line("Downloaded in May", 50, 900, 8)]
_lines[-1].angle = 90
_table = dict(at=0, end=1, table_lines=_lines[1:5], label=_name3, caption=_name3, top=700, bottom=690)
_taken = set(range(5))
lines_by_place(_lines, _lines, [_table], _taken, 10.0)
check("the running head of a page with a text on its side is one", 4 in _taken and [ln.text for ln in _table["table_lines"]] == _rows3, (_taken, _table["table_lines"]))

# the same caption twice on a page: another part of the table, or an overprint
_same_name = "Table 1. Readers of the towns"
_got = [len(table_page(*[("text", 72, y, 10, _same_name)] + [("text", x, y - 16 - 12 * k, 8, t) for k in range(rows) for x, t in ((72, f"Hall {k}"), (172, f"{k}5"), (272, f"{k}6"))],
                       caption=_same_name)[0]) for y, rows in ((790, 4), (700.5, 0))]
check("a caption that stands at two places of a page has two tables, one printed over itself has one", _got == [2, 1], _got)

# the page of the manuscript under the printed one: the same rows, a little higher, lower or wider
def _copied(shift_x, shift_y, rows):
    above = [("text", 72 + shift_x, 700 + shift_y, 10, _same_name)]
    above += [("text", x + shift_x, 680 + shift_y - 13 * k, 8, t) for k, row in enumerate(rows) for x, t in zip((72, 172, 272), row)]
    return [len(fl["cells"]) for fl in table_page(*above, caption=_same_name)[0]]


_its_rows = [("Town", "Readers", "Books")] + [(name, f"{k}1", f"{k}2") for k, name in enumerate(_towns, 1)]
_other_rows = [("Town", "Readers", "Books")] + [(f"Village {k}", f"{k}5", f"{k}6") for k in range(1, 6)]
_got = [_copied(5, 14, _its_rows), _copied(-6, -30, _its_rows)]
check("a caption with the same rows a little higher or lower is a copy of the table: its rows are there once", _got == [[18], [18]], _got)
_got = len(_copied(0, 110, _other_rows))
check("... with other rows under the same column headings it is another part", _got == 2, _got)
_got = len(_copied(0, 60, _other_rows[:2]))
check("... also when it is short: the rows after the next caption are not its own", _got == 2, _got)
_got = len(_copied(280, 0, _its_rows))
check("... and beside the table it is no copy, whatever its rows", _got == 2, _got)
_got = [is_copy(words_in_any_order([text_line("Oak 3 elm 4", 50, 700, 8)]), words_in_any_order([text_line(t, 50, 600, 8)]))
        for t in ("elm 4 OAK 3", "Oak 3 elm 5 ash", "Oak 3 ash 5")]
_got.append(is_copy(words_in_any_order([]), words_in_any_order([])))
check("is_copy: more than half of the words, in any order", _got == [True, True, False, False], _got)

# a value that stands beside its column makes no column of no width
_far = [[dict(left=0, right=30 + k, text=f"Town {k}"), dict(left=104, right=114, text=f"{k}.5")] for k in range(6)]
check("split_columns: each column has a width", all(a < b for a, b in split_columns([(0, 100), (120, 160)], _far, 10.0)), split_columns([(0, 100), (120, 160)], _far, 10.0))
# an empty cell before a label of the second column, written as a cell
_blank = [dict(row=r, col=c, col_span=2 if text == "Item" else 1, row_span=1, role="header" if r == 1 else "body", text=text)
          for r, c, text in ((1, 1, "Item"), (1, 3, "Group A"), (2, 1, "Sex"), (3, 1, ""), (3, 2, "Male"), (3, 3, "31"), (4, 1, ""), (4, 2, "Female"), (4, 3, "42"))]
_got = [(c["row"], c["col"]) for c in join_indent(_blank)]
check("join_indent: an empty cell before a label leaves one cell in a place", len(_got) == len(set(_got)) and [c["text"] for c in join_indent(_blank) if c["text"] == ""] == [], _got)

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
