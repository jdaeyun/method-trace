"""Make the map of reporting from a paper x item table (src/batch.py).

Usage:
    python src/make_map.py TABLE.csv --out MAP_FOLDER
        [--accuracy RESULTS.csv] [--papers PAPERS.csv [--id-column NAME]] [--by COLUMN ...]
        [--items ITEMS.yaml] [--reference REFERENCE.csv] [--cooccurrence-by COLUMN ...]
        [--strict] [--seed N] [--draws N]

TABLE.csv is paper_item_table.csv from src/batch.py (1 / 0 per paper and
item; empty cells, papers that could not be read, are left out of that
item's counts).

--accuracy is the result of annotation/compare.py on an evaluation
sample (item_id, mode, TP, FP, FN, TN). Each item's sensitivity (Se) and
specificity (Sp) there give its tier and correct its rate. Without it,
only raw rates are written.

--items is the items file (default: annotation/items.yaml); items with
person_decides: true get tier "person" whatever their accuracy.

--papers is a CSV with paper_id and other columns (year, field, journal,
period ...). --by COLUMN gives rates for each value of that column. A
column of the table itself can be used too, e.g. --by other_braun_clarke
(rates in papers that cite Braun & Clarke or not).

Output (in MAP_FOLDER):

- rates.csv: for each item (and group): papers, papers where the tool
  found the item, the raw rate with a Wilson 95% interval, the item's
  tier, and for items in tier "auto" or "map" the rate corrected for the
  measured error (Rogan-Gladen: (raw + Sp - 1) / (Se + Sp - 1), kept
  within 0 to 1), with a 95% interval that includes the uncertainty of
  Se and Sp (Monte Carlo: raw rate, Se and Sp drawn from Jeffreys beta
  distributions, fixed seed, so the numbers repeat). Items in other tiers
  get no corrected rate: a person has to decide them.
- cooccurrence.csv: for each pair of items, how many papers report both,
  one, or neither, with the share of papers reporting both, the share of
  papers with item A that also report item B (and the reverse), Jaccard
  and phi. These are counts of what the tool found, not corrected.
- cooccurrence.svg: heat map of the share of papers in which the tool
  found both items (hover a cell for the counts).
- item_tiers.csv: each item's tier, Se, Sp, PPV and reference counts.
- With --accuracy, for pairs of items in tiers auto / map: the corrected
  co-occurrence in cooccurrence.csv (with Monte Carlo intervals) and
  cooccurrence_corrected.svg.

--reference is a paper x item table of reference values (1 / 0; from
annotation/compare.py --reference-table). Papers in it are counted by
their reference value and only the other papers are corrected, weighted
by their numbers. Use it when the map contains annotated papers, above
all tuning papers: the tool was tuned on them, so correcting them with
the Se of new papers would push their rates up.

- differences.csv (with --accuracy and --by): for items in tier auto /
  map, each group's corrected rate minus that of the first group, with a
  95% interval from draws in which both groups share Se and Sp. Use it
  to compare periods: the error common to the groups cancels in the
  difference, so overlapping rate intervals do not mean "no change".
- cooccurrence_phi.svg (and cooccurrence_phi_corrected.svg with
  --accuracy): phi on a diverging scale (blue = together more often than
  if independent, red = less). The share of both follows each item's own
  rate; phi shows the association.
- cooccurrence_by.csv (--cooccurrence-by COLUMN): the co-occurrence
  within each group. A batch papers.csv given as --papers adds the
  column methods_length (thirds of the Methods word count): longer
  Methods report more of everything, so check that an association holds
  within the length groups.
- Items decided by a person have no corrected co-occurrence. For pairs
  with such items, run make_map on the reference table of a random
  sample (compare.py --reference-table) as TABLE.csv: its co-occurrence
  is a direct estimate from the hand-judged papers.
- --by ITEM (an item of the table as the group) corrects only the
  rated item, not the grouping item. When both items are in tier auto /
  map, use corrected_b_given_a / corrected_a_given_b of cooccurrence.csv
  instead.
- The ppv column of rates.csv is the evaluation sample's PPV, repeated
  in every group; it is not the group's own PPV (PPV changes with the
  rate).

Assumptions to state when the numbers are reported: Se and Sp measured
on the evaluation sample hold for the papers mapped, and are the same in
every group (non-differential error). Tool items use the lenient columns
unless --strict is given (then ITEM_strict, with the strict accuracy).

The tier rules are the decisions in the evaluation notes:
- auto (a paper can be judged by the tool): Se >= 0.90, Sp >= 0.95,
  at least 30 reference positives;
- map (corrected rates only): Se >= 0.65, Sp >= 0.95, at least 20
  positives;
- not_estimable: fewer than 20 positives or fewer than 20 negatives;
- these counts assume an evaluation sample of about 80-100 papers (a
  warning is printed for a smaller one): with few papers, 20 negatives
  can belong to a common item, and one false positive in 20 (Sp 0.95)
  passes an item whose Sp may be 0.90;
- person: the rest, and every item marked `person_decides: true` in the
  items file (decision by the user: the tool shows the evidence, a
  person decides), whatever its measured accuracy.
"""
import argparse
import csv
import html
import math
import random
import sys
from collections import OrderedDict
from pathlib import Path

HERE = Path(__file__).resolve().parent
if __package__:                 # installed (pipx / pip): methodtrace.make_map
    from .paths import DEFAULT_ITEMS as _ITEMS
else:                           # run as a script: python src/make_map.py
    sys.path.insert(0, str(HERE))
    from paths import DEFAULT_ITEMS as _ITEMS  # noqa: E402
# None if no items file is there (person_decides items then unknown)
DEFAULT_ITEMS = _ITEMS if _ITEMS.exists() else None
TIERS = dict(auto=dict(se=0.90, sp=0.95, positives=30),
             map=dict(se=0.65, sp=0.95, positives=20))
MIN_POSITIVES, MIN_NEGATIVES = 20, 20
Z = 1.959963984540054
MIN_SAMPLE = 80   # evaluation sample size the tier rules were set for


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def wilson(found, n):
    """Wilson 95% interval of found / n."""
    if not n:
        return None, None
    p = found / n
    centre = (p + Z * Z / (2 * n)) / (1 + Z * Z / n)
    half = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / (1 + Z * Z / n)
    return max(0.0, centre - half), min(1.0, centre + half)


COUNTS = ("TP", "FP", "FN", "TN")


def accuracy_of(rows):
    """{table column: dict(TP, FP, FN, TN)} from compare.py results.
    Lines that are not result rows (the summary lines after the table)
    are left out."""
    out = {}
    for r in rows:
        if not (r.get("item_id") and r.get("mode") in ("lenient", "strict", "all")
                and all(str(r.get(k) or "").strip().isdigit() for k in COUNTS)):
            continue                     # summary lines
        column = r["item_id"] + ("_strict" if r["mode"] == "strict" else "")
        out[column] = {k: int(r[k]) for k in COUNTS}
    return out


def load_accuracy(path):
    """accuracy_of the file, or stop with a message if it holds no result
    rows (e.g. the disagreements file of compare.py --out was given)."""
    accuracy = accuracy_of(read_csv(path))
    size = max((sum(a.values()) for a in accuracy.values()), default=0)
    if accuracy and size < MIN_SAMPLE:
        # the minimum positive / negative counts were set for an evaluation
        # sample of about 80-100 papers: with 20 negatives out of 40 papers,
        # one FP in 20 (Sp 0.95) passes an item whose Sp may be 0.90
        print(f"Warning: {path} has at most {size} papers per item; the tier rules assume "
              f"an evaluation sample of about {MIN_SAMPLE}-100 papers (see the evaluation "
              "notes), so read the tiers with care.", file=sys.stderr)
    if not accuracy:
        raise SystemExit(
            f"{path}: no accuracy rows (columns item_id, mode, TP, FP, FN, TN). Give the "
            "results of annotation/compare.py (--results FILE, or its printed table), "
            "not the disagreements file (--out).")
    return accuracy


def person_items(items_path):
    """Ids of the items marked person_decides in the items file."""
    if not items_path:
        return set()
    import yaml
    with open(items_path, encoding="utf-8") as f:
        items = (yaml.safe_load(f) or {}).get("items") or []
    return {i["id"] for i in items if i.get("person_decides")}


def base_item(column):
    return column[:-len("_strict")] if column.endswith("_strict") else column


def tier(acc, person_decides=False):
    """(tier, Se, Sp, positives, negatives) of one item. An item marked
    person_decides is "person" whatever its accuracy."""
    if acc is None:
        return ("person" if person_decides else "not_measured"), None, None, 0, 0
    pos, neg = acc["TP"] + acc["FN"], acc["TN"] + acc["FP"]
    se = acc["TP"] / pos if pos else None
    sp = acc["TN"] / neg if neg else None
    if person_decides:
        return "person", se, sp, pos, neg
    if pos < MIN_POSITIVES or neg < MIN_NEGATIVES:
        return "not_estimable", se, sp, pos, neg
    for name in ("auto", "map"):
        t = TIERS[name]
        if se >= t["se"] and sp >= t["sp"] and pos >= t["positives"]:
            return name, se, sp, pos, neg
    return "person", se, sp, pos, neg


def item_tiers(columns, accuracy=None, person=frozenset()):
    """One row per table column: tier, Se, Sp, PPV and reference counts
    (from compare.py results), and whether the items file says a person
    decides. PPV is the share of the tool's "found" that were right in
    the evaluation sample: it depends on how common the item was there,
    so read it next to Se and Sp (decision by the user)."""
    out = []
    for column in columns:
        acc = accuracy.get(column) if accuracy else None
        decides = base_item(column) in person
        t, se, sp, pos, neg = tier(acc, decides)
        ppv = acc["TP"] / (acc["TP"] + acc["FP"]) if acc and acc["TP"] + acc["FP"] else None
        out.append(dict(column=column, item_id=base_item(column), tier=t, se=fmt(se),
                        sp=fmt(sp), ppv=fmt(ppv), ref_positives=pos, ref_negatives=neg,
                        person_decides="yes" if decides else "no"))
    return out


def corrected(raw, se, sp):
    """Rogan-Gladen corrected rate, kept within 0 to 1."""
    divisor = se + sp - 1
    if divisor <= 0:
        return None
    return min(1.0, max(0.0, (raw + sp - 1) / divisor))


def combined(known_pos, n_known, p, n, se, sp):
    """Rate in a group where n_known papers have a reference value (known_pos
    of them reported) and n others only the tool's value (raw rate p):
    the reference values are used as they are, the others are corrected
    (Rogan-Gladen), weighted by their numbers. Without reference values
    this is the corrected rate. A paper whose reference value is known is
    not corrected again (tuning papers would be corrected with an Se they
    do not have). None if it cannot be computed."""
    total = n_known + n
    if not total:
        return None
    if not n:
        return known_pos / n_known
    c = corrected(p, se, sp)
    if c is None:
        return None
    return (known_pos + n * c) / total


def group_counts(pids, rows_by_id, column, reference):
    """(reference positives, papers with a reference value, tool positives,
    papers with only the tool's value) for one column in one group."""
    known = [reference[p][column] for p in pids
             if reference.get(p, {}).get(column) in ("0", "1")]
    tool = [rows_by_id[p][column] for p in pids
            if rows_by_id[p][column] in ("0", "1")
            and reference.get(p, {}).get(column) not in ("0", "1")]
    return known.count("1"), len(known), tool.count("1"), len(tool)


def known_draw(rng, known_pos, n_known):
    """A draw of the share of the papers with a reference value (Jeffreys
    beta); no draw (and 0) if there are none."""
    return rng.betavariate(known_pos + 0.5, n_known - known_pos + 0.5) if n_known else 0.0


def combined_interval(counts, acc, rng, draws):
    """95% interval of combined(): the raw rate of the papers without a
    reference value, Se and Sp drawn from Jeffreys beta distributions
    (counts + 0.5); draws with Se + Sp - 1 <= 0 are left out (their number
    is returned). The share of the papers with a reference value is drawn
    from its Jeffreys beta too (superpopulation; drawn last, so without
    reference values this is the interval of the corrected rate, with the
    same numbers as before)."""
    known_pos, n_known, found, n = counts
    values, dropped = [], 0
    for _ in range(draws):
        p = rng.betavariate(found + 0.5, n - found + 0.5) if n else 0.0
        se = rng.betavariate(acc["TP"] + 0.5, acc["FN"] + 0.5)
        sp = rng.betavariate(acc["TN"] + 0.5, acc["FP"] + 0.5)
        # papers with a reference value: their share is drawn too, so the
        # interval is for the papers behind the frame, as the Wilson
        # interval of the raw rate (decision by the user, sixth review)
        k = n_known * known_draw(rng, known_pos, n_known)
        c = combined(k, n_known, p, n, se, sp)
        if c is None:
            dropped += 1
        else:
            values.append(c)
    if not values:
        return None, None, dropped
    values.sort()
    pick = lambda q: values[min(len(values) - 1, int(q * len(values)))]  # noqa: E731
    return pick(0.025), pick(0.975), dropped


def differences(table, columns, groups, accuracy, reference=None, seed=2010, draws=4000,
                person=frozenset()):
    """For each --by column and each item in tier auto / map: the
    corrected rate of each group minus that of the first group, with a
    95% interval from draws in which both groups share the same Se and
    Sp (errors common to the groups cancel out in the difference, so the
    interval is narrower than the two rates' intervals suggest). Assumes
    Se and Sp are the same in every group (non-differential error)."""
    rows_by_id = {r["paper_id"]: r for r in table}
    reference = reference or {}
    by_column = OrderedDict()
    for (by, value), pids in groups.items():
        if by != "all":
            by_column.setdefault(by, []).append((value, pids))
    out = []
    for by, values in by_column.items():
        if len(values) < 2:
            continue
        for column in columns:
            acc = accuracy.get(column) if accuracy else None
            t, se, sp, _, _ = tier(acc, base_item(column) in person)
            if t not in ("auto", "map"):
                continue
            counts = [group_counts(pids, rows_by_id, column, reference) for _, pids in values]
            point = [combined(k, nk, f / n if n else 0.0, n, se, sp)
                     for k, nk, f, n in counts]
            rng = random.Random(f"{seed}:difference:{column}:{by}")
            sampled = [[] for _ in values]
            for _ in range(draws):
                se_d = rng.betavariate(acc["TP"] + 0.5, acc["FN"] + 0.5)
                sp_d = rng.betavariate(acc["TN"] + 0.5, acc["FP"] + 0.5)
                raw_d = [rng.betavariate(f + 0.5, n - f + 0.5) if n else 0.0
                         for k, nk, f, n in counts]
                rates_d = [combined(nk * known_draw(rng, k, nk), nk, r, n, se_d, sp_d)
                           for (k, nk, f, n), r in zip(counts, raw_d)]
                for g, r in enumerate(rates_d):
                    if r is not None and rates_d[0] is not None:
                        sampled[g].append(r - rates_d[0])
            base_value = values[0][0]
            for g in range(1, len(values)):
                diffs = sorted(sampled[g])
                pick = (lambda q, d=diffs: d[min(len(d) - 1, int(q * len(d)))]) if diffs else None
                diff = (point[g] - point[0]) if point[g] is not None and point[0] is not None \
                    else None
                out.append(dict(column=column, item_id=base_item(column), group_by=by,
                                group=values[g][0], compared_with=base_value,
                                rate=fmt(point[g]), rate_compared_with=fmt(point[0]),
                                difference=fmt(diff),
                                ci_low=fmt(pick(0.025)) if pick else "",
                                ci_high=fmt(pick(0.975)) if pick else "", tier=t,
                                note=("same Se and Sp drawn for both groups; assumes they "
                                      "are the same in every group")))
    return out


def fmt(x):
    return "" if x is None else f"{x:.4f}"


def item_columns(table, strict=False):
    """The table columns to map: tool items lenient (ITEM) or strict
    (ITEM_strict), never both."""
    names = [c for c in table[0] if c != "paper_id"] if table else []
    strict_of = {c[:-len("_strict")] for c in names if c.endswith("_strict")}
    out = []
    for c in names:
        if c.endswith("_strict"):
            if strict:
                out.append(c)
        elif not (strict and c in strict_of):
            out.append(c)
    return out


LENGTH_COLUMN = "methods_length"


def add_length_groups(meta):
    """If the papers file has methods_words (batch.py papers.csv), add
    methods_length: "1 short", "2 medium", "3 long" by thirds of the
    papers (ties go to the lower third). Longer Methods report more of
    everything, so two unrelated items look reported together; compare
    co-occurrence within these groups (--cooccurrence-by
    methods_length). Papers that could not be read (error) or have no
    Methods part (0 words, or methods_found "no") are left out of the
    thirds and get "0 no methods" or "" (not read)."""
    def usable(r):
        w = str(r.get("methods_words", ""))
        return (w.isdigit() and int(w) > 0 and not str(r.get("error", "")).strip()
                and r.get("methods_found", "yes") != "no")
    words = sorted(int(r["methods_words"]) for r in meta.values() if usable(r))
    if not words:
        return
    low, high = words[(len(words) - 1) // 3], words[(2 * len(words) - 1) // 3]
    for r in meta.values():
        w = str(r.get("methods_words", ""))
        if str(r.get("error", "")).strip() or not w.isdigit():
            r[LENGTH_COLUMN] = ""
        elif not usable(r):
            r[LENGTH_COLUMN] = "0 no methods"
        else:
            r[LENGTH_COLUMN] = ("1 short" if int(w) <= low
                                else "2 medium" if int(w) <= high else "3 long")


def groups_of(table, meta, by):
    """OrderedDict {(by, value): [paper ids]}; "all" first."""
    out = OrderedDict([(("all", "all"), [r["paper_id"] for r in table])])
    rows = {r["paper_id"]: r for r in table}
    meta_columns = set(next(iter(meta.values()))) if meta else set()
    for column in by:
        in_meta = column in meta_columns
        if not in_meta and column not in table[0]:
            raise SystemExit(f"--by {column}: not a column of --papers or of the table")
        values = {}
        for pid in rows:
            if in_meta:
                value = (meta.get(pid) or {}).get(column, "(not in the papers file)")
            else:
                value = rows[pid][column]
            values.setdefault(value if value != "" else "(empty)", []).append(pid)
        for value in sorted(values, key=_sort_key):
            out[(column, value)] = values[value]
    return out


def _sort_key(value):
    try:
        return (0, float(value), "")
    except ValueError:
        return (1, 0.0, value)


def rates(table, columns, groups, accuracy, seed=2010, draws=4000, person=frozenset(),
          reference=None):
    rows_by_id = {r["paper_id"]: r for r in table}
    reference = reference or {}
    out = []
    for (by, value), pids in groups.items():
        for column in columns:
            cells = [rows_by_id[p][column] for p in pids if rows_by_id[p][column] in ("0", "1")]
            n, found = len(cells), cells.count("1")
            raw = found / n if n else None
            low, high = wilson(found, n)
            acc = accuracy.get(column) if accuracy else None
            decides = base_item(column) in person
            t, se, sp, pos, neg = tier(acc, decides)
            ppv = acc["TP"] / (acc["TP"] + acc["FP"]) if acc and acc["TP"] + acc["FP"] else None
            row = dict(column=column, item_id=base_item(column), mode="strict" if column.endswith("_strict") else "lenient_or_all",
                       group_by=by, group=value, papers=n, found=found, raw_rate=fmt(raw),
                       raw_ci_low=fmt(low), raw_ci_high=fmt(high), tier=t, se=fmt(se), sp=fmt(sp),
                       ppv=fmt(ppv),
                       ref_positives=pos, ref_negatives=neg, reference_papers="",
                       corrected_rate="", corrected_ci_low="", corrected_ci_high="", note="")
            counts = group_counts(pids, rows_by_id, column, reference)
            if reference:
                row["reference_papers"] = counts[1]
            if decides:
                row["note"] = "person_decides in the items file: a person decides; raw rate only"
            elif not accuracy:
                row["note"] = "no accuracy given: raw rate only"
            elif t in ("auto", "map") and counts[1] + counts[3]:
                rng = random.Random(f"{seed}:{column}:{by}:{value}")
                c_low, c_high, dropped = combined_interval(counts, acc, rng, draws)
                k, nk, f, nu = counts
                row.update(corrected_rate=fmt(combined(k, nk, f / nu if nu else 0.0, nu, se, sp)),
                           corrected_ci_low=fmt(c_low), corrected_ci_high=fmt(c_high))
                notes = []
                if nk:
                    notes.append(f"{nk} papers counted by their reference value, "
                                 f"{nu} corrected")
                if dropped:
                    notes.append(f"{dropped} of {draws} draws had Se + Sp <= 1")
                row["note"] = "; ".join(notes)
            elif t in ("auto", "map"):
                row["note"] = "no paper with a value in this group"
            elif t == "not_measured":
                row["note"] = "item not in the accuracy file"
            elif t == "not_estimable":
                row["note"] = (f"too few reference cases (positives {pos}, negatives {neg}; "
                               f"need {MIN_POSITIVES} and {MIN_NEGATIVES}): a person decides; "
                               "raw rate only")
            else:
                row["note"] = "below the map tier: a person decides; raw rate only"
            out.append(row)
    return out


def pair_counts(table, a, b):
    """(both, a_only, b_only, neither) over papers with both cells filled."""
    pairs = [(r[a], r[b]) for r in table if r[a] in ("0", "1") and r[b] in ("0", "1")]
    both = sum(x == ("1", "1") for x in pairs)
    a_only = sum(x == ("1", "0") for x in pairs)
    b_only = sum(x == ("0", "1") for x in pairs)
    return both, a_only, b_only, len(pairs) - both - a_only - b_only


def pair_measures(both, a_only, b_only, neither):
    """share_both, B given A, A given B, Jaccard and phi from four counts
    or four shares."""
    n = both + a_only + b_only + neither
    union = both + a_only + b_only
    denom = math.sqrt((both + a_only) * (b_only + neither) * (both + b_only)
                      * (a_only + neither))
    return dict(share_both=both / n if n else None,
                b_given_a=both / (both + a_only) if both + a_only else None,
                a_given_b=both / (both + b_only) if both + b_only else None,
                jaccard=both / union if union else None,
                phi=(both * neither - a_only * b_only) / denom if denom else None)


def corrected_pair(shares, se_a, sp_a, se_b, sp_b):
    """True shares of (both, A only, B only, neither) from the observed
    shares, if the errors of the two items are independent given the true
    values (conditional independence): the observed table is the true
    table seen through each item's error matrix [[Se, 1 - Sp], [1 - Se,
    Sp]], so it is inverted item by item (Rogan-Gladen for two items).
    The margins of the inverted table are the single corrected rates;
    they are kept within 0 to 1 (as in rates.csv), and the share of both
    within its Frechet bounds (max(0, a + b - 1) to min(a, b)), so the
    table has no negative cell and its margins equal the corrected rates
    of rates.csv. None if Se + Sp <= 1 for an item."""
    def inverse(se, sp):
        d = se + sp - 1
        if d <= 0:
            return None
        return [[sp / d, -(1 - sp) / d], [-(1 - se) / d, se / d]]
    ia, ib = inverse(se_a, sp_a), inverse(se_b, sp_b)
    if ia is None or ib is None:
        return None
    q = [[shares[0], shares[1]], [shares[2], shares[3]]]   # rows: A 1/0; columns: B 1/0
    both = sum(ia[0][k] * q[k][m] * ib[0][m] for k in range(2) for m in range(2))
    a = corrected(shares[0] + shares[1], se_a, sp_a)
    b = corrected(shares[0] + shares[2], se_b, sp_b)
    both = min(min(a, b), max(max(0.0, a + b - 1), both))
    return [both, a - both, b - both, 1 - a - b + both]


def corrected_pair_interval(counts, acc_a, acc_b, rng, draws):
    """95% intervals of the corrected share_both and phi: observed shares
    drawn from a Dirichlet (counts + 0.5), Se and Sp of each item from
    Jeffreys beta distributions, as for single rates. Returns the two
    intervals, the draws left out (Se + Sp <= 1) and the draws where phi
    is not defined (an item's corrected rate 0 or 1; the phi interval is
    over the other draws, and the note says how many)."""
    shares_both, phis, dropped, no_phi = [], [], 0, 0
    for _ in range(draws):
        g = [rng.gammavariate(c + 0.5, 1.0) for c in counts]
        q = [x / sum(g) for x in g]
        draw = lambda acc: (rng.betavariate(acc["TP"] + 0.5, acc["FN"] + 0.5),  # noqa: E731
                            rng.betavariate(acc["TN"] + 0.5, acc["FP"] + 0.5))
        (se_a, sp_a), (se_b, sp_b) = draw(acc_a), draw(acc_b)
        true = corrected_pair(q, se_a, sp_a, se_b, sp_b)
        if true is None:
            dropped += 1
            continue
        m = pair_measures(*true)
        shares_both.append(m["share_both"])
        if m["phi"] is not None:
            phis.append(m["phi"])
        else:
            no_phi += 1          # an item's corrected rate is 0 or 1 in this draw

    def interval(values):
        if not values:
            return None, None
        values.sort()
        pick = lambda q: values[min(len(values) - 1, int(q * len(values)))]  # noqa: E731
        return pick(0.025), pick(0.975)
    return interval(shares_both), interval(phis), dropped, no_phi


def cooccurrence(table, columns, accuracy=None, seed=2010, draws=4000, person=frozenset()):
    """One row per pair of items: observed counts and measures; with
    accuracy, for pairs where both items are in tier auto or map, the
    corrected measures with 95% intervals (see corrected_pair)."""
    tiers = {c: tier(accuracy.get(c) if accuracy else None, base_item(c) in person)
             if accuracy or base_item(c) in person else ("not_measured",) for c in columns}
    out = []
    for i, a in enumerate(columns):
        for b in columns[i + 1:]:
            counts = pair_counts(table, a, b)
            n = sum(counts)
            m = pair_measures(*counts)
            row = dict(item_a=a, item_b=b, papers=n, both=counts[0], a_only=counts[1],
                       b_only=counts[2], neither=counts[3],
                       **{k: fmt(v) for k, v in m.items()},
                       tier_a=tiers[a][0], tier_b=tiers[b][0], corrected_share_both="",
                       corrected_share_both_ci_low="", corrected_share_both_ci_high="",
                       corrected_b_given_a="", corrected_a_given_b="", corrected_phi="",
                       corrected_phi_ci_low="", corrected_phi_ci_high="", note="")
            estimable = all(tiers[c][0] in ("auto", "map") for c in (a, b))
            if not accuracy:
                row["note"] = "no accuracy given: observed counts only"
            elif not estimable:
                row["note"] = "an item is not in tier auto or map: observed counts only"
            elif not n:
                row["note"] = "no paper with a value for both items"
            else:
                _, se_a, sp_a, _, _ = tiers[a]
                _, se_b, sp_b, _, _ = tiers[b]
                true = corrected_pair([c / n for c in counts], se_a, sp_a, se_b, sp_b)
                rng = random.Random(f"{seed}:{a}:{b}")
                (s_low, s_high), (p_low, p_high), dropped, no_phi = corrected_pair_interval(
                    counts, accuracy[a], accuracy[b], rng, draws)
                notes = []
                if true:
                    cm = pair_measures(*true)
                    if cm["phi"] is None:
                        # phi is not defined when an item's corrected rate
                        # is 0 or 1: no interval either
                        p_low = p_high = None
                        notes.append("corrected phi not defined (an item's corrected "
                                     "rate is 0 or 1)")
                    row.update(corrected_share_both=fmt(cm["share_both"]),
                               corrected_b_given_a=fmt(cm["b_given_a"]),
                               corrected_a_given_b=fmt(cm["a_given_b"]),
                               corrected_phi=fmt(cm["phi"]))
                row.update(corrected_share_both_ci_low=fmt(s_low),
                           corrected_share_both_ci_high=fmt(s_high),
                           corrected_phi_ci_low=fmt(p_low), corrected_phi_ci_high=fmt(p_high))
                if dropped:
                    notes.append(f"{dropped} of {draws} draws had Se + Sp <= 1")
                if no_phi and p_low is not None:
                    notes.append(f"phi not defined in {no_phi} of {draws} draws (an item's "
                                 "corrected rate 0 or 1); its interval is over the others")
                row["note"] = "; ".join(["assumes the two items' errors are independent "
                                         "given the true values"] + notes)
            out.append(row)
    return out


# Sequential blue ramp (light to dark) for the heat map.
RAMP = ["#cce3fd", "#b6d5f8", "#9dc8f7", "#84b9f3", "#6aabf1", "#519ced", "#338ced",
        "#257de0", "#2370cd", "#1b64be", "#1757ac", "#0f4a96", "#0e3d7e"]
TEXT, MUTED, SURFACE, EMPTY = "#1f1f1f", "#5f5f5f", "#ffffff", "#f2f2f2"
# Diverging scale for phi: blue arm (together more than if independent),
# red arm (less), grey midpoint; the arms have the same lightness steps
# (OKLab L 0.90 to 0.37)
BLUE_ARM = ["#cce3fd", "#84b9f3", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
RED_ARM = ["#fbd1d1", "#f69e9d", "#ec4647", "#c93132", "#a42425", "#771819"]
MIDPOINT = "#efefef"


def phi_color(v, vmax):
    """Color of a phi value on the diverging scale (|phi| up to vmax)."""
    if abs(v) < 0.005:
        return MIDPOINT
    arm = BLUE_ARM if v > 0 else RED_ARM
    return arm[min(len(arm) - 1, max(0, math.ceil(abs(v) / vmax * len(arm)) - 1))]


def heatmap_svg(columns, pairs, title, corrected=False, measure="share"):
    """Lower-triangle heat map, one cell per item pair, of the share of
    papers with both items: observed, or (corrected=True) corrected, with
    pairs that cannot be corrected left blank (hatched). Each cell has a
    tooltip (<title>) with the counts."""
    phi = measure == "phi"
    key = ("corrected_" if corrected else "") + ("phi" if phi else "share_both")
    cell, gap, top = 18, 2, 60
    n = len(columns)
    # room for the longest label (about 6.2 px a character at 11 px):
    # at the left, and below the grid, where labels are turned 60 degrees
    longest = max((len(c) for c in columns), default=10) * 6.2
    label_w = max(230, int(longest) + 16)
    height = top + n * cell + int(longest * 0.87) + 70
    by_pair = {(p["item_a"], p["item_b"]): p for p in pairs}
    values = [float(p[key]) for p in pairs if p[key]]
    if phi:
        vmax = max([abs(v) for v in values] + [0.05])
        what = ("Phi between two items, corrected for the measured error (pairs in tier "
                "auto or map)" if corrected else "Phi between the tool's findings of two items")
        subtitle = (f"{what}: blue = reported together more often than if independent, red = "
                    f"less often (-{vmax:.2f} to +{vmax:.2f}). Hover a cell for the counts.")
    else:
        vmax = max(values) if values and max(values) > 0 else 1.0
        what = ("Share of papers reporting both items, corrected for the measured error "
                "(pairs of items in tier auto or map)" if corrected else
                "Share of papers in which the tool found both items")
        subtitle = f"{what} (darker = more; 0 to {vmax:.0%}). Hover a cell for the counts."
    # wide enough for the grid, the subtitle and the legend (a small table
    # would cut them off); about 6.2 px a character at 11 px
    # the phi legend has both arms and the midpoint, and its end label
    # takes 50 px before the hatched box
    steps = 2 * len(BLUE_ARM) + 1 if phi else len(RAMP)
    note = (len("not corrected (a person decides an item)") if corrected else
            len("not defined") if phi else 0)
    legend_end = (50 + steps * 16 + 4 + (50 if phi else 0)
                  + (148 + note * 6.2 if corrected or phi else 130))
    width = int(max(label_w + n * cell + 40, 12 + len(subtitle) * 6.2 + 12,
                    len(title) * 8.5 + 24, legend_end + 12))
    out = [f"<svg xmlns='http://www.w3.org/2000/svg' width='{width}' height='{height}' "
           f"viewBox='0 0 {width} {height}' font-family='Arial, sans-serif' font-size='11'>",
           "<defs><pattern id='na' width='6' height='6' patternUnits='userSpaceOnUse' "
           "patternTransform='rotate(45)'><rect width='6' height='6' fill='#ffffff'/>"
           "<line x1='0' y1='0' x2='0' y2='6' stroke='#d0d0d0' stroke-width='2'/>"
           "</pattern></defs>",
           f"<rect width='100%' height='100%' fill='{SURFACE}'/>",
           f"<text x='12' y='22' font-size='14' font-weight='bold' fill='{TEXT}'>"
           f"{html.escape(title)}</text>",
           f"<text x='12' y='40' fill='{MUTED}'>{html.escape(subtitle)}</text>"]
    for i, a in enumerate(columns):
        y = top + i * cell
        out.append(f"<text x='{label_w - 6}' y='{y + cell / 2 + 4}' text-anchor='end' "
                   f"fill='{TEXT}'>{html.escape(a)}</text>")
        for j, b in enumerate(columns[:i]):
            p = by_pair.get((b, a)) or by_pair.get((a, b))
            x = label_w + j * cell
            if p is None or not p["papers"]:
                color, tip = EMPTY, f"{b} + {a}: no papers"
            else:
                a_only = p["b_only"] if (b, a) in by_pair else p["a_only"]
                b_only = p["a_only"] if (b, a) in by_pair else p["b_only"]
                tip = (f"{b} + {a}: tool found both in {p['both']} of {p['papers']} papers "
                       f"({float(p['share_both']):.0%}); {a} only {a_only}, {b} only {b_only}; "
                       f"phi {p['phi'] or '-'}")
                if corrected and p["corrected_share_both"]:
                    tip += (f". Corrected: both in {float(p['corrected_share_both']):.0%} "
                            f"(95% interval {p['corrected_share_both_ci_low'] or '-'} to "
                            f"{p['corrected_share_both_ci_high'] or '-'}), "
                            f"phi {p['corrected_phi'] or '-'} "
                            f"(95% interval {p['corrected_phi_ci_low'] or '-'} to "
                            f"{p['corrected_phi_ci_high'] or '-'})")
                if corrected and not p[key] and not p["corrected_share_both"]:
                    color = "url(#na)"
                    tip += ". Not corrected: an item is not in tier auto or map."
                elif phi and not p[key]:
                    color = "url(#na)"
                    tip += ". Phi not defined (an item found in all or no papers)."
                elif phi:
                    color = phi_color(float(p[key]), vmax)
                elif float(p[key]) > 0:
                    v = float(p[key])
                    color = RAMP[min(len(RAMP) - 1, int(v / vmax * (len(RAMP) - 1) + 0.5))]
                else:
                    color = EMPTY
            out.append(f"<rect x='{x + gap / 2}' y='{y + gap / 2}' width='{cell - gap}' "
                       f"height='{cell - gap}' rx='2' fill='{color}'><title>"
                       f"{html.escape(tip)}</title></rect>")
    base = top + n * cell + 6
    for j, b in enumerate(columns[:-1]):
        x = label_w + j * cell + cell / 2 + 4
        out.append(f"<text x='{x}' y='{base}' transform='rotate(-60 {x} {base})' "
                   f"text-anchor='end' fill='{TEXT}'>{html.escape(b)}</text>")
    # legend: grey = 0, then the ramp from light to dark; hatched = not corrected
    ly = height - 34
    if phi:
        out.append(f"<text x='12' y='{ly + 11}' fill='{MUTED}'>-{vmax:.2f}</text>")
        steps = list(reversed(RED_ARM)) + [MIDPOINT] + BLUE_ARM
        for k, color in enumerate(steps):
            out.append(f"<rect x='{50 + k * 16}' y='{ly}' width='14' height='14' rx='2' "
                       f"fill='{color}'/>")
        end = 50 + len(steps) * 16 + 4
        out.append(f"<text x='{end}' y='{ly + 11}' fill='{MUTED}'>+{vmax:.2f}</text>")
        end += 50
    else:
        out.append(f"<rect x='12' y='{ly}' width='14' height='14' rx='2' fill='{EMPTY}'/>"
                   f"<text x='30' y='{ly + 11}' fill='{MUTED}'>0</text>")
        for k, color in enumerate(RAMP):
            out.append(f"<rect x='{50 + k * 16}' y='{ly}' width='14' height='14' rx='2' "
                       f"fill='{color}'/>")
        end = 50 + len(RAMP) * 16 + 4
        out.append(f"<text x='{end}' y='{ly + 11}' fill='{MUTED}'>up to {vmax:.0%} of papers</text>")
    if corrected or phi:
        out.append(f"<rect x='{end + 130}' y='{ly}' width='14' height='14' rx='2' "
                   f"fill='url(#na)' stroke='{EMPTY}'/><text x='{end + 148}' y='{ly + 11}' "
                   f"fill='{MUTED}'>{'not corrected (a person decides an item)' if corrected else 'not defined'}</text>")
    out.append("</svg>")
    return "\n".join(out)


def write(path, rows, columns=None):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columns or (list(rows[0]) if rows else ["empty"]))
        w.writeheader()
        w.writerows(rows)


def link_reference(ref_rows, table_ids, path):
    """{table paper id: reference row}. Ids are linked as in
    annotation/compare.py read_hits: the same id, or else a table id that
    ends with "-" + the reference id ("run-PMC1" for "PMC1"), if only one
    does. No paper in common stops; some papers not linked give a
    warning with the counts."""
    ids = set(table_ids)
    out, unlinked = {}, 0
    for r in ref_rows:
        rid = r["paper_id"]
        found = [rid] if rid in ids else [t for t in ids if t.endswith("-" + rid)]
        if len(found) != 1:
            unlinked += 1
            continue
        if found[0] in out:
            raise SystemExit(f"{path}: two reference rows for paper {found[0]}")
        out[found[0]] = r
    if ref_rows and not out:
        raise SystemExit(f"{path}: no paper id matches a paper in the table "
                         f"({len(ref_rows)} reference rows, {len(ids)} papers)")
    if unlinked:
        print(f"Warning: {unlinked} of {len(ref_rows)} papers in {path} are not in the "
              f"table; {len(out)} papers counted by their reference value.", file=sys.stderr)
    return out


def make_map(table_path, out, accuracy_path=None, papers_path=None, by=(), strict=False,
             seed=2010, draws=4000, id_column="paper_id", items_path=DEFAULT_ITEMS,
             reference_path=None, cooccurrence_by=()):
    table = read_csv(table_path)
    if not table:
        raise SystemExit(f"{table_path} has no papers")
    meta = {}
    if papers_path:
        rows = read_csv(papers_path)
        if rows and id_column not in rows[0]:
            raise SystemExit(f"{papers_path} has no column {id_column!r} (use --id-column)")
        meta = {r[id_column]: r for r in rows}
        add_length_groups(meta)
        if accuracy_path and any(r.get("all_parts") == "yes" for r in rows):
            raise SystemExit("--accuracy cannot be used with a batch run made with "
                             "--all-parts (papers.csv all_parts = yes): the measured error "
                             "is for hits from the Methods part only")
    accuracy = load_accuracy(accuracy_path) if accuracy_path else None
    columns = item_columns(table, strict)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    person = person_items(items_path)
    reference = {}
    if reference_path:
        ref_rows = read_csv(reference_path)
        if ref_rows and "paper_id" not in ref_rows[0]:
            raise SystemExit(f"{reference_path} has no column 'paper_id'")
        reference = link_reference(ref_rows, [r["paper_id"] for r in table], reference_path)
    groups = groups_of(table, meta, by)
    rate_rows = rates(table, columns, groups, accuracy, seed, draws, person, reference)
    write(out / "rates.csv", rate_rows)
    if accuracy and by:
        write(out / "differences.csv",
              differences(table, columns, groups, accuracy, reference, seed, draws, person),
              ["column", "item_id", "group_by", "group", "compared_with", "rate",
               "rate_compared_with", "difference", "ci_low", "ci_high", "tier", "note"])
    write(out / "item_tiers.csv", item_tiers(columns, accuracy, person))
    pairs = cooccurrence(table, columns, accuracy, seed, draws, person)
    write(out / "cooccurrence.csv", pairs)
    title = f"Items reported together ({len(table)} papers)"
    (out / "cooccurrence.svg").write_text(heatmap_svg(columns, pairs, title), encoding="utf-8")
    (out / "cooccurrence_phi.svg").write_text(heatmap_svg(columns, pairs, title, measure="phi"),
                                              encoding="utf-8")
    if accuracy:
        (out / "cooccurrence_corrected.svg").write_text(
            heatmap_svg(columns, pairs, title + ", corrected", corrected=True),
            encoding="utf-8")
        (out / "cooccurrence_phi_corrected.svg").write_text(
            heatmap_svg(columns, pairs, title + ", corrected", corrected=True, measure="phi"),
            encoding="utf-8")
    if cooccurrence_by:
        by_rows = []
        for (column, value), pids in groups_of(table, meta, cooccurrence_by).items():
            if column == "all":
                continue
            ids = set(pids)
            sub = [r for r in table if r["paper_id"] in ids]
            for row in cooccurrence(sub, columns, accuracy, seed, draws, person):
                by_rows.append(dict(group_by=column, group=value, **row))
        write(out / "cooccurrence_by.csv", by_rows)
    return rate_rows, pairs


def main(argv=None):
    ap = argparse.ArgumentParser(description="Make the map of reporting from a paper x item table.")
    ap.add_argument("table", help="paper_item_table.csv from src/batch.py")
    ap.add_argument("--out", required=True, help="output folder")
    ap.add_argument("--accuracy", help="annotation/compare.py results on an evaluation sample")
    ap.add_argument("--papers", help="CSV with paper_id and group columns (year, field ...)")
    ap.add_argument("--id-column", default="paper_id",
                    help="the column of --papers with the paper id (default: %(default)s)")
    ap.add_argument("--by", action="append", default=[],
                    help="group rates by this column (of --papers or of the table); repeatable")
    ap.add_argument("--cooccurrence-by", action="append", default=[],
                    help="co-occurrence within each value of this column too "
                         "(cooccurrence_by.csv), e.g. methods_length (thirds of the Methods "
                         "word count, from a batch papers.csv); repeatable")
    ap.add_argument("--strict", action="store_true",
                    help="tool items: use the strict columns (use stated in the sentence)")
    ap.add_argument("--items", default=DEFAULT_ITEMS,
                    help="items file; items marked person_decides are never in tier auto or map "
                         "(default: %(default)s)")
    ap.add_argument("--reference",
                    help="paper x item table of reference values (annotation/compare.py "
                         "--reference-table): papers in it are counted by their reference "
                         "value, the others corrected")
    ap.add_argument("--seed", type=int, default=2010, help="seed of the Monte Carlo intervals")
    ap.add_argument("--draws", type=int, default=4000, help="Monte Carlo draws per rate")
    args = ap.parse_args(argv)
    rate_rows, pairs = make_map(args.table, args.out, args.accuracy, args.papers, args.by,
                                args.strict, args.seed, args.draws, args.id_column, args.items,
                                args.reference, args.cooccurrence_by)
    print(f"{len(rate_rows)} rates, {len(pairs)} item pairs. Output in {args.out}.")


if __name__ == "__main__":
    main()
