"""Put a sampling frame in a fixed random order within each stratum (year).

    python corpus/order_frame.py FRAME.csv OUT.csv --seed 2016 [--require aws=yes]

FRAME.csv is a list of works (for example from sample_openalex.py, with
the extra columns of an AWS check). Works are first sorted by openalex_id
(so the input order does not matter), then shuffled within each year with
a random generator seeded by "SEED-YEAR". The column `rank` becomes the
position within the year (1, 2, 3 ...), and the rows are written year by
year. Papers are then screened in this order until each year has its
target number of included papers; the order is fixed once written, so
the sample is random within each year.

--require COLUMN=VALUE keeps only rows with that value (for example
aws=yes: full text in the PMC AWS bucket). Rows left out are counted and
printed, so they can be reported in the flow diagram. Standard library
only.
"""
import argparse
import collections
import csv
import random
import sys
from pathlib import Path


def order(rows, seed):
    by_year = collections.defaultdict(list)
    for row in sorted(rows, key=lambda r: r.get("openalex_id", "")):
        by_year[str(row.get("year", ""))].append(row)
    out = []
    for year in sorted(by_year):
        group = by_year[year]
        random.Random(f"{seed}-{year}").shuffle(group)
        for i, row in enumerate(group, 1):
            out.append(dict(row, rank=i))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("frame", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--seed", required=True, help="random seed; write it down")
    ap.add_argument("--require", action="append", default=[],
                    help="COLUMN=VALUE: keep only rows with this value")
    args = ap.parse_args(argv)
    if args.out.exists():
        raise SystemExit(f"{args.out} exists: the order is fixed once written.")
    with open(args.frame, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        fields = reader.fieldnames
        rows = list(reader)
    for rule in args.require:
        column, _, value = rule.partition("=")
        left = [r for r in rows if r.get(column) != value]
        rows = [r for r in rows if r.get(column) == value]
        print(f"Left out ({column} != {value}): {len(left)}", file=sys.stderr)
    rows = order(rows, args.seed)
    if "rank" not in fields:
        fields = ["rank"] + list(fields)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    counts = collections.Counter(str(r.get("year", "")) for r in rows)
    print("Ordered:", ", ".join(f"{y} {n}" for y, n in sorted(counts.items())))


if __name__ == "__main__":
    main()
