"""Item accuracy, tiers and corrections for measured error (used by
src/make_map.py and src/batch.py; standard library only).

Each item's sensitivity (Se) and specificity (Sp) come from
annotation/compare.py results on an evaluation sample. They give the
item's tier (TIERS: user decisions; see make_map.py) and correct its rate
(Rogan-Gladen, `corrected`), alone or with reference values
(`combined`), and the co-occurrence of two items (`corrected_pair`).
Intervals are Monte Carlo with Jeffreys beta draws.
"""
import csv
import math
import sys

if __package__:                 # installed (pipx / pip)
    from .errors import MethodTraceError
else:                           # run as a script
    from errors import MethodTraceError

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
        raise MethodTraceError(
            f"{path}: no accuracy rows (columns item_id, mode, TP, FP, FN, TN). Give the "
            "results of annotation/compare.py (--results FILE, or its printed table), "
            "not the disagreements file (--out).")
    return accuracy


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


def fmt(x):
    return "" if x is None else f"{x:.4f}"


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
    # rounding can leave a cell a hair below 0 (-1e-17): keep it at 0, so
    # pair_measures does not take the root of a negative number
    return [max(0.0, x) for x in (both, a - both, b - both, 1 - a - b + both)]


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
