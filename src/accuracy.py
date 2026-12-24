"""Item accuracy and corrections for measured error (used by
src/make_map.py and src/batch.py; standard library only).

Each item's sensitivity (Se) and specificity (Sp) come from
annotation/compare.py results on an evaluation sample. They are listed
with their intervals (`item_accuracy`) and correct the item's rate
(Rogan-Gladen, `corrected`), alone or with papers whose value is known
(`combined`), and the co-occurrence of two items (`corrected_pair`).
Intervals are Monte Carlo with Jeffreys beta draws.
"""
import csv
import math

if __package__:                 # installed (pipx / pip)
    from .errors import MethodTraceError
else:                           # run as a script
    from errors import MethodTraceError

Z = 1.959963984540054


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
    if not accuracy:
        raise MethodTraceError(
            f"{path}: no accuracy rows (columns item_id, mode, TP, FP, FN, TN). Give the "
            "results of annotation/compare.py (--results FILE, or its printed table), "
            "not the disagreements file (--out).")
    return accuracy


def base_item(column):
    return column[:-len("_strict")] if column.endswith("_strict") else column


def measures(acc):
    """dict(se, sp, ppv, positives, negatives) of one item's counts; a
    measure with no case is None (all None without accuracy)."""
    if acc is None:
        return dict(se=None, sp=None, ppv=None, positives=0, negatives=0)
    pos, neg, found = acc["TP"] + acc["FN"], acc["TN"] + acc["FP"], acc["TP"] + acc["FP"]
    return dict(se=acc["TP"] / pos if pos else None, sp=acc["TN"] / neg if neg else None,
                ppv=acc["TP"] / found if found else None, positives=pos, negatives=neg)


def not_corrected(acc):
    """Why the Rogan-Gladen correction cannot be made with an item's
    accuracy, or "" if it can: it needs Se and Sp, and Se + Sp above 1 (a
    tool better than chance)."""
    if acc is None:
        return "item not in the accuracy file"
    m = measures(acc)
    if m["se"] is None or m["sp"] is None:
        return (f"Se or Sp not measured (positives {m['positives']}, "
                f"negatives {m['negatives']})")
    if m["se"] + m["sp"] <= 1:
        return "Se + Sp not above 1"
    return ""


ACCURACY_COLUMNS = ["column", "item_id", "se", "se_ci_low", "se_ci_high", "sp", "sp_ci_low",
                    "sp_ci_high", "ppv", "ppv_ci_low", "ppv_ci_high", "ref_positives",
                    "ref_negatives", "person_decides"]


def item_accuracy(columns, accuracy=None, person=frozenset()):
    """item_accuracy.csv: one row per table column with Se, Sp and PPV
    (Wilson 95% intervals) and the reference counts from compare.py
    results (empty without them), and whether the items file says a
    person decides. PPV is the share of the tool's "found" that were
    right in the evaluation sample: it depends on how common the item was
    there, so read it next to Se and Sp."""
    out = []
    for column in columns:
        acc = accuracy.get(column) if accuracy else None
        m = measures(acc)
        row = dict(column=column, item_id=base_item(column))
        right = {"se": ("TP", m["positives"]), "sp": ("TN", m["negatives"]),
                 "ppv": ("TP", acc["TP"] + acc["FP"] if acc else 0)}
        for name, (cell, n) in right.items():
            low, high = wilson(acc[cell] if acc else 0, n)
            row.update({name: fmt(m[name]), name + "_ci_low": fmt(low),
                        name + "_ci_high": fmt(high)})
        out.append(dict(row, ref_positives=m["positives"], ref_negatives=m["negatives"],
                        person_decides="yes" if base_item(column) in person else "no"))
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
