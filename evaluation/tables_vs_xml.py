"""Compare the table cells read from PDFs with those read from the XML of
the same papers (tables.csv of two batch runs with --tables).

Usage:
    python evaluation/tables_vs_xml.py XML_RUN/tables.csv PDF_RUN/tables.csv [--out DETAILS.csv]

Tables are matched by paper and table number ("Table 2", "Table 2
(continued)" are one table; "Table e1" and Roman numerals, "Table IV",
are numbers too). Texts are compared without case, spaces
and punctuation (NFKC, so a maths italic "N" is "N"). For each body cell
of the XML (the reference):
- found: a PDF body cell of the same table has the same text;
- placed: found, with the same column heading and row label;
- inside: not found, but its text is part of a PDF cell (cells joined
  in the PDF, or rows not split).
Also: PDF body cells whose text is no XML cell of that table. And,
because the comparison leaves out signs: of the XML body cells found
that have a minus before a number (or a plus-minus sign, or a "less
than", "at most" or "at least" sign), those whose PDF cell has none
(signs lost: a font that does not say which sign it is).

And, table by table, whether its grid is right whatever is a heading
(a publisher may tag a header row as body): the share of the XML's pairs
of neighbouring cells (side by side in a row, or one above the other in
a column) that are neighbours in the PDF too. A table of MIN_CELLS body
cells with less than WRONG of them is wrong, with RIGHT or more it is
right; the last lines say how many of each have a table_check in the
PDF run (the marks of table_grid.table_doubts).
"""
import argparse
import csv
import re
import unicodedata
from collections import Counter, defaultdict

NUMBER = re.compile(r"\b(?:table|tab\.?)\s*([a-z]?\d+|[ivx]{1,5}\b)", re.I)


DASHES = re.compile("[\u2010-\u2015\u2212\ufe63\uff0d]")
SIGNS = {"minus": re.compile(r"(?<![\w.)\]^])-\s?\.?\d"), "plus-minus": re.compile("\u00b1"),
         "comparison": re.compile("[<>\u2264\u2265\u2a7d\u2a7e]")}


def signs(text):
    """The kinds of sign (SIGNS) in a cell."""
    text = DASHES.sub("-", unicodedata.normalize("NFKC", text or ""))
    return {name for name, pattern in SIGNS.items() if pattern.search(text)}


MIN_CELLS, WRONG, RIGHT = 4, 0.6, 0.9


def norm(text):
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", text or "").lower())


def table_key(label):
    m = NUMBER.search(label or "")
    return m.group(1).upper() if m else None


def load(path):
    tables = defaultdict(list)
    with open(path, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            key = table_key(row["table"])
            if key:
                tables[(row["paper_id"], key)].append(row)
    return tables


def neighbours(cells):
    """The pairs of neighbouring cells of a table (notes and empty cells
    left out), counted; the parts of a table ("Table 3" and "Table 3
    (continued)") apart, also on one page: the rows of each start at 1."""
    lines = defaultdict(list)
    part = last = 0
    for c in cells:
        page, row, col = c.get("page"), int(c.get("row") or 0), int(c.get("col") or 0)
        part += row < last
        last = row
        if c["role"] != "note" and norm(c["text"]):
            lines["row", page, part, row].append((col, norm(c["text"])))
            lines["col", page, part, col].append((row, norm(c["text"])))
    pairs = Counter()
    for (kind, *_), line in lines.items():
        texts = [text for _, text in sorted(line, key=lambda x: x[0])]
        pairs.update((kind, a, b) for a, b in zip(texts, texts[1:]))
    return pairs


def same_grid(xml_cells, pdf_cells):
    """Share of the XML's neighbouring cells that are neighbours in the PDF."""
    want = neighbours(xml_cells)
    return sum((want & neighbours(pdf_cells)).values()) / max(1, sum(want.values()))


def compare(xml_tables, pdf_tables):
    details, totals = [], defaultdict(int)
    for key in sorted(xml_tables):
        xml_cells = [c for c in xml_tables[key] if c["role"] == "body" and len(norm(c["text"])) >= 2]
        pdf_cells = [c for c in pdf_tables.get(key, []) if c["role"] == "body"]
        totals["xml_tables"] += 1
        totals["xml_cells"] += len(xml_cells)
        if key not in pdf_tables:
            totals["tables_missing"] += 1
            totals["cells_in_missing_tables"] += len(xml_cells)
            details.append(dict(paper_id=key[0], table=key[1], xml_cells=len(xml_cells),
                                pdf_cells=0, found=0, placed=0, inside=0, extra=0,
                                same_grid="", marked="",
                                note="table not found in the PDF"))
            continue
        totals["pdf_tables"] += 1
        by_text = defaultdict(list)
        for c in pdf_cells:
            by_text[norm(c["text"])].append(c)
        pdf_all = " ".join(norm(c["text"]) for c in pdf_tables[key])
        found = placed = inside = 0
        for c in xml_cells:
            t = norm(c["text"])
            same = by_text.get(t)
            if same:
                found += 1
                have = set().union(*(signs(p["text"]) for p in same))
                for name in signs(c["text"]):
                    totals[f"signs {name}"] += 1
                    totals[f"lost {name}"] += name not in have
                if any(norm(p["header"]) == norm(c["header"])
                       and norm(p["row_label"]) == norm(c["row_label"]) for p in same):
                    placed += 1
            elif t in pdf_all:
                inside += 1
        xml_texts = {norm(c["text"]) for c in xml_tables[key]}
        extra = sum(1 for c in pdf_cells if norm(c["text"]) not in xml_texts)
        for name, value in (("cells_compared", len(xml_cells)), ("found", found),
                            ("placed", placed), ("inside", inside),
                            ("pdf_cells", len(pdf_cells)), ("extra", extra)):
            totals[name] += value
        grid = same_grid(xml_tables[key], pdf_tables[key])
        marked = any(c.get("table_check") for c in pdf_tables[key])
        if sum(c["role"] == "body" for c in xml_tables[key]) >= MIN_CELLS:
            kind = "wrong" if grid < WRONG else "right" if grid >= RIGHT else "between"
            totals[f"{kind} tables"] += 1
            totals[f"{kind} marked"] += marked
        details.append(dict(paper_id=key[0], table=key[1], xml_cells=len(xml_cells),
                            same_grid=f"{grid:.2f}", marked="yes" if marked else "",
                            pdf_cells=len(pdf_cells), found=found, placed=placed,
                            inside=inside, extra=extra, note=""))
    return totals, details


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("xml_tables")
    ap.add_argument("pdf_tables")
    ap.add_argument("--out", help="per-table counts as CSV")
    args = ap.parse_args(argv)
    xml_tables, pdf_tables = load(args.xml_tables), load(args.pdf_tables)
    pdf_papers = {p for p, _ in pdf_tables}
    xml_tables = {k: v for k, v in xml_tables.items() if k[0] in pdf_papers}
    totals, details = compare(xml_tables, pdf_tables)
    n = totals["cells_compared"] or 1
    print(f"XML tables: {totals['xml_tables']}, found in the PDF: {totals['pdf_tables']} "
          f"({totals['cells_in_missing_tables']} XML cells in tables not found)")
    print(f"In the tables found: XML body cells {totals['cells_compared']}, "
          f"found {totals['found']} ({totals['found'] / n:.0%}), "
          f"placed {totals['placed']} ({totals['placed'] / n:.0%}), "
          f"inside a PDF cell {totals['inside']} ({totals['inside'] / n:.0%})")
    print(f"PDF body cells {totals['pdf_cells']}, not an XML cell {totals['extra']}")
    print("Signs lost in the cells found: " + ", ".join(
        f"{name} {totals[f'lost {name}']} of {totals[f'signs {name}']}" for name in SIGNS))
    print("Tables by their grid, with a table_check: " + ", ".join(
        f"{kind} {totals[f'{kind} marked']} of {totals[f'{kind} tables']}" for kind in ("wrong", "between", "right")))
    if args.out:
        with open(args.out, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(details[0]) if details else ["paper_id"])
            w.writeheader()
            w.writerows(details)


if __name__ == "__main__":
    main()
