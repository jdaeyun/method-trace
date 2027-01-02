# /// script
# requires-python = ">=3.9"
# dependencies = ["openpyxl"]
# ///
"""Fill a workbook of the worked example with the truth about the made-up
papers, as a person would who had read each of them without a mistake.

    pipx run fill_workbook.py WORKBOOK.xlsx truth.csv

Only for the example: with real papers, a person fills in the workbook.
Needs openpyxl, which `pipx run` (1.4.2 or newer) installs for it, as the lines above say.
"""
import csv
import sys

from openpyxl import load_workbook


def fill(workbook, truth):
    """Write yes or no in every row of the workbook; the number of papers."""
    with open(truth, encoding="utf-8-sig", newline="") as f:
        values = {row["paper_id"]: row for row in csv.DictReader(f)}
    wb = load_workbook(workbook)
    ws = wb["Records"]
    col = {c.value: c.column for c in ws[1]}
    papers = set()
    for r in range(2, ws.max_row + 1):
        paper = ws.cell(row=r, column=col["paper_id"]).value
        item = ws.cell(row=r, column=col["item_id"]).value
        if not paper:
            continue
        if paper not in values or item not in values[paper]:
            raise SystemExit(f"Not in {truth}: {paper}, {item}")
        ws.cell(row=r, column=col["reported"], value="yes" if values[paper][item] == "1" else "no")
        papers.add(paper)
    wb.save(workbook)
    return len(papers)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    print(f"Filled {fill(*sys.argv[1:])} papers in {sys.argv[1]}.")
