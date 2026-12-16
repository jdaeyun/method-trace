"""Test the table cells: the grid rebuilt from PDF positions
(table_grid), the XML reader's cells, and tables.csv. All tables are
made up."""
import csv
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
from table_grid import build, continue_table  # noqa: E402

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

# 6. XML tables: thead, colspan and rowspan
from xml_text import extract_sentences_xml  # noqa: E402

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
    check("XML: the sentences are as before (table rows stay in the text)",
          any(s["sentence"] == "Pain | 1.4 | 30%" for s in sentences))

    # 7. tables.csv from the batch
    from batch import batch  # noqa: E402
    out = Path(tmp) / "out"
    batch("thematic_synthesis", [path], out, log=None, tables_too=True)
    with open(out / "tables.csv", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    check("batch --tables writes one row per cell",
          len(rows) == len(cells) and rows[0]["paper_id"] == "made_up"
          and {"header", "row_label", "text", "file_sha256"} <= set(rows[0]), rows[:1])
    out2 = Path(tmp) / "out2"
    batch("thematic_synthesis", [path], out2, log=None)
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

print(f"{sum(checks)}/{len(checks)} passed")
sys.exit(0 if all(checks) else 1)
