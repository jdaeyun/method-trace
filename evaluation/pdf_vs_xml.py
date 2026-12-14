"""PDF input against XML input on the same papers.

    python evaluation/pdf_vs_xml.py RUN_FOLDER SETS.yaml [-v]

For each pair in pdf_xml_pairs of SETS.yaml (a PDF set and the XML set
of the same papers), counts the paper x item cells found in both, only
from the PDF and only from the XML (strict columns and cells of papers
that could not be read are left out). -v lists the cells found by one
input only. The XML is the better text, so "xml_only" cells are mostly
what PDF reading loses and "pdf_only" cells mostly PDF noise; read them
before drawing conclusions.
"""
import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_sets import load_sets  # noqa: E402


def table(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return {r["paper_id"]: r for r in csv.DictReader(f)}


def compare_pair(run, pdf_set, xml_set):
    """(counts, cells): counts of both / pdf_only / xml_only / papers,
    and the one-input cells as (pdf set, paper, column, which)."""
    pdf, xml = table(Path(run) / pdf_set / "paper_item_table.csv"), \
        table(Path(run) / xml_set / "paper_item_table.csv")
    counts = dict(papers=0, both=0, pdf_only=0, xml_only=0)
    cells = []
    for pid, row in pdf.items():
        if pid not in xml:
            continue
        counts["papers"] += 1
        for column, a in row.items():
            if column == "paper_id" or column.endswith("_strict"):
                continue
            b = xml[pid].get(column)
            if a not in ("0", "1") or b not in ("0", "1"):
                continue
            if a == b == "1":
                counts["both"] += 1
            elif a == "1":
                counts["pdf_only"] += 1
                cells.append((pdf_set, pid, column, "pdf_only"))
            elif b == "1":
                counts["xml_only"] += 1
                cells.append((pdf_set, pid, column, "xml_only"))
    return counts, cells


def main(argv=None):
    ap = argparse.ArgumentParser(description="PDF vs XML cells of a run_sets.py run.")
    ap.add_argument("run")
    ap.add_argument("sets")
    ap.add_argument("-v", action="store_true", help="list the cells found by one input only")
    args = ap.parse_args(argv)
    _, pairs, _ = load_sets(args.sets)
    if not pairs:
        raise SystemExit(f"{args.sets} has no pdf_xml_pairs")
    total = dict(papers=0, both=0, pdf_only=0, xml_only=0)
    for pdf_set, xml_set in pairs:
        counts, cells = compare_pair(args.run, pdf_set, xml_set)
        print(f"{pdf_set} vs {xml_set}: {counts}")
        for k in total:
            total[k] += counts[k]
        if args.v:
            for cell in cells:
                print("   ", *cell)
    print(f"All pairs: {total}")


if __name__ == "__main__":
    main()
