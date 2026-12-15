"""What changed between two runs of evaluation/run_sets.py.

    python evaluation/diff_runs.py RUN_A RUN_B [--rows] [--dimension D]

Cells: every paper x item cell of paper_item_table.csv that differs,
with the disagreement with the reference standard before and after
(FP, FN or "-" for agreement; empty for sets without a workbook). This
is how a rule change is checked: count new false hits and lost hits on
the annotated sets and read the changes on the unannotated ones.

--rows: also the hit rows whose use, use_basis or negation changed, or
that are new or gone (matched by item and the start of the sentence).
--dimension: rows of one dimension only (tools, checking, ...).
"""
import argparse
import csv
from pathlib import Path


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def sets_of(run):
    """Set folders of a run, in the order of its summary.csv."""
    run = Path(run)
    summary = run / "summary.csv"
    if summary.is_file():
        return [r["set"] for r in read(summary)]
    return sorted(p.name for p in run.iterdir() if (p / "paper_item_table.csv").is_file())


def disagreements(run, name):
    """{(paper, item column): "FP" / "FN"} (lenient or all modes; strict
    columns get their own key), or None if the set was not compared."""
    path = Path(run) / f"{name}.disagreements.csv"
    if not path.is_file():
        return None
    out = {}
    for r in read(path):
        column = r["item_id"] + ("_strict" if r["mode"] == "strict" else "")
        out[(r["paper_id"], column)] = r["kind"]
    return out


def cell_changes(run_a, run_b, name):
    """[(set, paper, column, before, after, disagreement before, after)]."""
    a = {r["paper_id"]: r for r in read(Path(run_a) / name / "paper_item_table.csv")}
    b = {r["paper_id"]: r for r in read(Path(run_b) / name / "paper_item_table.csv")}
    da, db = disagreements(run_a, name), disagreements(run_b, name)
    out = []
    for pid in sorted(set(a) | set(b)):
        ra, rb = a.get(pid, {}), b.get(pid, {})
        for column in [c for c in dict.fromkeys(list(ra) + list(rb)) if c != "paper_id"]:
            if ra.get(column) != rb.get(column):
                kind = (lambda d: "" if d is None else d.get((pid, column), "-"))
                out.append((name, pid, column, ra.get(column), rb.get(column),
                            kind(da), kind(db)))
    return out


def row_changes(run_a, run_b, name, dimension=None):
    """[(set, paper, item, before, after, sentence)]; before / after are
    (use, use_basis, negation_suspected) or None for a row that is not
    there."""
    out = []
    folder_a, folder_b = Path(run_a) / name / "hits", Path(run_b) / name / "hits"
    papers = sorted({p.name for p in folder_a.glob("*.csv")}
                    | {p.name for p in folder_b.glob("*.csv")})
    for file in papers:
        def rows(folder):
            path = folder / file
            if not path.is_file():
                return {}
            # the whole sentence, and its count, so two rows of one item
            # in sentences with the same start (or the same sentence twice)
            # are kept apart
            found, seen = {}, {}
            for r in read(path):
                if dimension and r.get("dimension") != dimension:
                    continue
                base = (r.get("dimension", ""), r["item"], r["sentence"])
                seen[base] = seen.get(base, 0) + 1
                found[base + (seen[base],)] = r
            return found
        a, b = rows(folder_a), rows(folder_b)
        for key in sorted(set(a) | set(b)):
            ra, rb = a.get(key), b.get(key)
            value = (lambda r: (r.get("use", ""), r.get("use_basis", ""),
                                r.get("negation_suspected", "")) if r else None)
            if value(ra) != value(rb):
                out.append((name, file[:-4], key[1], value(ra), value(rb),
                            (rb or ra)["sentence"]))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Compare two runs of run_sets.py.")
    ap.add_argument("run_a")
    ap.add_argument("run_b")
    ap.add_argument("--rows", action="store_true", help="also list changed hit rows")
    ap.add_argument("--dimension", help="rows of this dimension only")
    args = ap.parse_args(argv)

    names = [n for n in sets_of(args.run_a) if n in set(sets_of(args.run_b))]
    if not names:
        raise SystemExit("The two runs have no set in common.")
    total = 0
    for name in names:
        changes = cell_changes(args.run_a, args.run_b, name)
        total += len(changes)
        for s, pid, column, before, after, kind_a, kind_b in changes:
            vs = f"  reference: {kind_a} -> {kind_b}" if kind_a or kind_b else ""
            print(f"[{s}] {pid} {column}: {before} -> {after}{vs}")
    print(f"Changed cells: {total} (sets: {', '.join(names)})")
    if args.rows:
        rows = [r for name in names for r in row_changes(args.run_a, args.run_b, name,
                                                         args.dimension)]
        for s, pid, item, before, after, sentence in rows:
            print(f"[{s}] {pid} {item}: {before} -> {after} | {sentence[:220]}")
        print(f"Changed rows: {len(rows)}")


if __name__ == "__main__":
    main()
