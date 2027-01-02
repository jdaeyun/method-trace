"""Fill a reference-standard workbook with the made-up values of
tests/ts_example/reference.yaml, as if a person had read the example papers.

    python tests/ts_example/fill_workbook.py WORKBOOK.xlsx [REFERENCE.yaml]

The workbook must have been made by `methodtrace workbook` (or
annotation/make_workbook.py) for the papers named in the YAML file.
Items not listed for a paper are set to "no". Only for the example: with
real papers, a person fills in the workbook.
"""
import argparse
from pathlib import Path

import yaml
from openpyxl import load_workbook

HERE = Path(__file__).resolve().parent


def fill(workbook, reference):
    values = yaml.safe_load(Path(reference).read_text(encoding="utf-8"))
    wb = load_workbook(workbook)
    ws = wb["Records"]
    col = {c.value: c.column for c in ws[1]}
    seen = set()
    for r in range(2, ws.max_row + 1):
        paper = ws.cell(row=r, column=col["paper_id"]).value
        item = ws.cell(row=r, column=col["item_id"]).value
        if paper not in values:
            continue
        seen.add(paper)
        value = (values[paper] or {}).get(item, "no")
        if value in ("stated", "context"):
            ws.cell(row=r, column=col["reported"], value="yes")
            ws.cell(row=r, column=col["use_basis"], value=value)
        else:
            ws.cell(row=r, column=col["reported"], value="yes" if value in (True, "yes") else "no")
    missing = sorted(set(values) - seen)
    if missing:
        raise SystemExit(f"Not in the workbook: {', '.join(missing)}")
    wb.save(workbook)
    return len(seen)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Fill the example workbook with made-up values.")
    ap.add_argument("workbook")
    ap.add_argument("reference", nargs="?", default=HERE / "reference.yaml")
    args = ap.parse_args(argv)
    n = fill(args.workbook, args.reference)
    print(f"Filled {n} papers in {args.workbook}.")


if __name__ == "__main__":
    main()
