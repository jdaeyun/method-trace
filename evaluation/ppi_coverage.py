"""Coverage of the PPI++ rates (src/ppi.py) on a fully judged sample.

When every paper of a sample has a reference value, the true rate of an
item in that sample is known. This script plays out many studies that
judge only n of the papers at random (without replacement) and keep the
tool's value for the rest, and reports for each item and n:

- the true rate and the tool's own rate (all papers);
- coverage (share of repetitions whose 95% interval holds the true rate)
  and mean width of the judged sample's own (Wilson) interval and of the
  PPI++ interval; the mean bias of the PPI++ rate and its mean lam;
- the width ratio (PPI++ / sample alone).

    python evaluation/ppi_coverage.py TABLE REFERENCE [--items a,b]
        [--n 25,50,100,200] [--reps 2000] [--seed 1] [--corpus N]
        [--out coverage.csv]

TABLE: paper_item_table.csv from batch (or any CSV with paper_id and
0 / 1 item columns). REFERENCE: a CSV with paper_id and the same item
columns, 0 / 1 for every paper. Papers missing a value in either are
left out. The rates are for the sample itself (no finite-population
correction), so with n a large share of the sample coverage runs above
95%. The unjudged papers are then few, and their own variance hides a
correction term whose variance comes out too small. --corpus N plays out
a large corpus instead: the n judged papers and N unjudged ones are
drawn from the sample with replacement, so the sample's rate is the
population's (the tool's count among the N is drawn from the normal
approximation of the binomial). Standard library only.
"""
import argparse
import csv
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from ppi import ppi_counts  # noqa: E402


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows or "paper_id" not in rows[0]:
        sys.exit(f"{path}: needs a paper_id column")
    return {r["paper_id"]: r for r in rows}, list(rows[0])


def simulate(y, f, n, reps, rng, corpus=None):
    """Coverage and widths over reps repetitions judging n papers of the
    sample, or, with corpus, n papers of a population like the sample
    with corpus unjudged papers."""
    ids = sorted(y)
    true = sum(y.values()) / len(ids)
    pairs, ones = [(y[p], f[p]) for p in ids], sum(f.values())
    out = dict(cov_sample=0, cov_ppi=0, width_sample=0.0, width_ppi=0.0, bias=0.0, lam=0.0, runs=0)
    for _ in range(reps):
        if corpus:
            judged = rng.choices(pairs, k=n)
            q = ones / len(ids)
            found = round(rng.gauss(corpus * q, math.sqrt(corpus * q * (1 - q))))
            est = ppi_counts(judged, min(corpus, max(0, found)), corpus)
        else:
            judged = rng.sample(pairs, n)
            est = ppi_counts(judged, ones - sum(b for _, b in judged), len(ids) - n)
        if est is None:
            continue
        out["runs"] += 1
        out["cov_sample"] += est["sample_ci_low"] <= true <= est["sample_ci_high"]
        out["cov_ppi"] += est["ci_low"] <= true <= est["ci_high"]
        out["width_sample"] += est["sample_ci_high"] - est["sample_ci_low"]
        out["width_ppi"] += est["ci_high"] - est["ci_low"]
        out["bias"] += est["rate"] - true
        out["lam"] += est["lam"]
    k = out.pop("runs")
    return {key: (v / k if k else float("nan")) for key, v in out.items()}, k


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("table")
    ap.add_argument("reference")
    ap.add_argument("--items", help="comma-separated item columns (default: those in both files)")
    ap.add_argument("--n", default="25,50,100,200", help="numbers of judged papers")
    ap.add_argument("--reps", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--corpus", type=int,
                    help="unjudged papers of a large corpus (1000 or more), drawn like the sample")
    ap.add_argument("--out", help="also write the results to this CSV")
    a = ap.parse_args()
    tool, tool_cols = read(a.table)
    ref, ref_cols = read(a.reference)
    items = (a.items.split(",") if a.items
             else [c for c in ref_cols if c != "paper_id" and c in tool_cols])
    sizes = [int(x) for x in a.n.split(",")]
    if a.reps < 1 or any(n < 1 for n in sizes):
        sys.exit("--reps and --n must be 1 or more")
    if a.corpus is not None and a.corpus < 1000:
        sys.exit("--corpus must be 1000 or more")
    rows = []
    for item in items:
        pairs = {p: (int(ref[p][item]), int(tool[p][item])) for p in ref
                 if p in tool and ref[p].get(item) in ("0", "1") and tool[p].get(item) in ("0", "1")}
        if not pairs:
            print(f"{item}: no paper with both values", file=sys.stderr)
            continue
        y = {p: v[0] for p, v in pairs.items()}
        f = {p: v[1] for p, v in pairs.items()}
        for n in sizes:
            if n >= len(pairs) and not a.corpus:
                print(f"{item}: n={n} is not below the {len(pairs)} papers", file=sys.stderr)
                continue
            rng = random.Random(f"{a.seed}-{item}-{n}")
            res, runs = simulate(y, f, n, a.reps, rng, a.corpus)
            rows.append(dict(item=item, papers=len(pairs), n=n, reps=runs,
                             true_rate=sum(y.values()) / len(y), tool_rate=sum(f.values()) / len(f),
                             **res, width_ratio=res["width_ppi"] / res["width_sample"]
                             if res["width_sample"] else float("nan")))
    cols = ["item", "papers", "n", "reps", "true_rate", "tool_rate", "cov_sample", "width_sample",
            "cov_ppi", "width_ppi", "bias", "lam", "width_ratio"]
    print("  ".join(cols))
    for r in rows:
        print("  ".join(f"{r[c]:.3f}" if isinstance(r[c], float) else str(r[c]) for c in cols))
    if a.out:
        with open(a.out, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            w.writerows({c: (f"{r[c]:.4f}" if isinstance(r[c], float) else r[c]) for c in cols}
                        for r in rows)


if __name__ == "__main__":
    main()
