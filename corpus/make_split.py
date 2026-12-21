"""Split the included papers into a tuning set and an evaluation set.

Usage:
    python corpus/make_split.py SCREENING.xlsx OUT.csv [--tuning N]
        [--workbook TUNING.xlsx] [--items ITEMS]
    python corpus/make_split.py --from-split SPLIT.csv --set evaluation
        --workbook EVALUATION.xlsx

SCREENING.xlsx is the filled full-text screening workbook (sheet "Full
text"). The papers with include = yes are taken in their random order
(column rank, from the sample's seed); the first N (default 20) are the
tuning set, the rest the evaluation set (decision by the user, December
2026). The split is fixed once written: if a paper is excluded later, it
leaves its set and no other paper moves in, so the sets never mix.

OUT.csv lists every included paper with its set. With --workbook, a
reference-standard workbook (annotation/make_workbook.py) is made for the
tuning set, with paper notes (rank, year, title, screening attributes).
Both hold titles of papers: keep them in corpus_data/ or annotation_data/,
which Git ignores.

With --from-split, nothing is split: the workbook is made for one set
(--set) of a split written earlier. Papers marked in the column
excluded_after_split are left out.

The workbook has the thematic synthesis items (items_ts) unless --items
names another items file (a bundled name or a path).
"""
import argparse
import csv
import sys
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "annotation"))
sys.path.insert(0, str(ROOT / "src"))
from make_workbook import make_workbook  # noqa: E402
from paths import items_file  # noqa: E402

FIELDS = ["rank", "pmcid", "year", "set", "title", "synthesised_data", "name_strength",
          "main_analysis", "name_where", "inclusion_basis", "excluded_after_split"]


def included(path):
    ws = load_workbook(path, data_only=True)["Full text"]
    head = [c.value for c in ws[1]]
    rows = [dict(zip(head, r)) for r in ws.iter_rows(min_row=2, values_only=True)]
    rows = [r for r in rows if str(r.get("include") or "").strip().lower() == "yes"]
    return sorted(rows, key=lambda r: int(r["rank"]))


def split(rows, n_tuning):
    """Return rows with a 'set' field: tuning for the first n_tuning by rank."""
    return [dict(r, set="tuning" if i < n_tuning else "evaluation")
            for i, r in enumerate(rows)]


def note_of(row):
    parts = [f"Rank {row.get('rank')}, {row.get('year')}: {row.get('title')}",
             f"synthesised_data: {row.get('synthesised_data') or '-'}",
             f"main analysis: {row.get('main_analysis') or '-'}",
             f"method named in: {row.get('name_where') or '-'}"]
    return ". ".join(parts) + "."


def from_split(path, which):
    """Papers of one set in a split CSV, without those excluded later."""
    # utf-8-sig: the file may have been saved from Excel
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    return [r for r in rows if r["set"] == which
            and not (r.get("excluded_after_split") or "").strip()]


def write_workbook(path, rows, items="items_ts"):
    n = make_workbook(path, [r["pmcid"] for r in rows], items_path=items_file(items),
                      notes={r["pmcid"]: note_of(r) for r in rows})
    print(f"Wrote {path}: {len(rows)} papers, {n} rows to fill.")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("screening", nargs="?")
    ap.add_argument("out", nargs="?")
    ap.add_argument("--tuning", type=int, default=20)
    ap.add_argument("--workbook")
    ap.add_argument("--items", default="items_ts",
                    help="items file of the workbook (default: %(default)s)")
    ap.add_argument("--from-split", help="a split CSV written earlier")
    ap.add_argument("--set", choices=["tuning", "evaluation"], default="tuning")
    a = ap.parse_args(argv)
    if a.from_split:
        if not a.workbook:
            ap.error("--from-split needs --workbook")
        rows = from_split(a.from_split, a.set)
        if not rows:
            sys.exit(f"No {a.set} papers in {a.from_split}.")
        write_workbook(a.workbook, rows, a.items)
        return
    if not (a.screening and a.out):
        ap.error("give SCREENING.xlsx and OUT.csv, or --from-split")
    if Path(a.out).exists():
        sys.exit(f"{a.out} exists: the split is fixed once written. Give another name "
                 "only if you mean to make a new split.")
    rows = split(included(a.screening), a.tuning)
    if not rows:
        sys.exit("No paper has include = yes: nothing to split.")
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    tuning = [r for r in rows if r["set"] == "tuning"]
    ranks = f" (tuning = ranks {tuning[0]['rank']}-{tuning[-1]['rank']})" if tuning else ""
    print(f"{len(rows)} included: {len(tuning)} tuning, "
          f"{len(rows) - len(tuning)} evaluation{ranks}.")
    if a.workbook and tuning:
        write_workbook(a.workbook, tuning, a.items)


if __name__ == "__main__":
    main()
