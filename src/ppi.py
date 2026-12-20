"""Rates from the tool and a random sample of hand-judged papers:
prediction-powered inference (PPI++), and the input for design-based
supervised learning (DSL). Used by src/make_map.py; standard library only.

PPI (Angelopoulos et al. 2023, Science; PPI++, Angelopoulos, Duchi and
Zrnic 2023): the share of papers that report an item is estimated from
the tool's values on the papers nobody judged (U, N papers) and the
reference values of a random sample of papers (L, n papers) where the
tool's values are known too:

    rate = lam * mean_U(tool) + mean_L(reference - lam * tool)

The second term corrects the tool's error as measured on the sample
itself, so no Se / Sp has to hold for other papers; it only needs L to
be a random sample of the same papers as U. lam (power tuning, kept
within 0 and 1) makes the interval no wider than with L alone (lam = 0
is the sample's own rate); with a tool that agrees with the reference,
lam is near 1 and the interval is narrower. 95% interval: normal,

    var = lam^2 * var_U(tool) / N + var_L(reference - lam * tool) / n,

kept within 0 and 1; with no disagreement between tool and reference in
L, the second term is at least 1 / n^2 (one disagreement). When every
judged paper has the same reference value, the sample's Wilson interval.
The rate is that of the population the papers come from
(superpopulation), as the Rogan-Gladen rates of make_map.

DSL (Egami et al. 2023, NeurIPS): regressions on such data (rate by year,
by journal) need, for each paper, the tool's value, the reference value
where a person judged it, and the probability that the paper was chosen
to be judged. dsl_rows gives that table (one row per paper) for the
`dsl` R package or other tools; the tool itself fits no regression.
"""
import math

Z = 1.959963984540054
MIN_LABELLED = 10   # fewer judged papers in a group: no PPI rate
# Fewer judged papers than this with the item (or without it): the normal
# interval can be too narrow (coverage simulation, December 2026), noted
FEW_MINORITY = 5
# No judged paper where the tool and the reference disagree: the
# variance of the correction term is at least that of one disagreement
# among n papers, 1 / n^2 (see ppi_mean)


def _mean(xs):
    return sum(xs) / len(xs)


def _var(xs):
    """Sample variance (n - 1); 0 for fewer than 2 values."""
    if len(xs) < 2:
        return 0.0
    m = _mean(xs)
    return sum((x - m) ** 2 for x in xs) / (len(xs) - 1)


def _clip(x):
    return min(1.0, max(0.0, x))


def wilson(k, n):
    """Wilson 95% interval of k positives in n."""
    p = k / n
    d = 1 + Z * Z / n
    centre = (p + Z * Z / (2 * n)) / d
    half = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / d
    # exact ends for none or all (the formula leaves a rounding error)
    return (0.0 if k == 0 else _clip(centre - half)), (1.0 if k == n else _clip(centre + half))


def _cov(xs, ys):
    if len(xs) < 2:
        return 0.0
    mx, my = _mean(xs), _mean(ys)
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (len(xs) - 1)


def ppi_mean(labelled, unlabelled):
    """PPI++ estimate of a mean. labelled: [(reference, tool)] for the
    judged papers; unlabelled: [tool] for the others. Returns dict(rate,
    ci_low, ci_high, clamped, lam, n, N, sample_rate, sample_ci_low,
    sample_ci_high, gain, wilson, floor) or None if there are fewer than MIN_LABELLED
    judged papers. sample_rate is the judged papers' own rate (normal
    interval, for comparison); wilson: every judged paper has the same
    reference value, so both intervals are the sample's Wilson interval;
    floor: no judged paper where tool and reference disagree, so the
    variance of the correction term was raised to 1 / n^2; gain = how many times more judged papers
    the sample alone would need for the same width (1 = no gain; None
    when both intervals are the sample's Wilson interval); clamped:
    the estimate fell outside 0 and 1 and was set to the nearer end."""
    n, big_n = len(labelled), len(unlabelled)
    if n < MIN_LABELLED:
        return None
    y = [float(a) for a, _ in labelled]
    f_l = [float(b) for _, b in labelled]
    f_u = [float(b) for b in unlabelled]
    if big_n:
        var_f = _var(f_l + f_u)
        lam = _cov(y, f_l) / ((1 + n / big_n) * var_f) if var_f > 0 else 0.0
        lam = min(1.0, max(0.0, lam))
    else:
        lam = 0.0
    rect = [a - lam * b for a, b in zip(y, f_l)]
    rate = (lam * _mean(f_u) if big_n else 0.0) + _mean(rect)
    # one unjudged paper has no variance of its own: use that of all the
    # tool's values (as for lam)
    var_u = (_var(f_u) if big_n >= 2 else var_f) if big_n else 0.0
    var_rect = _var(rect) / n
    # No disagreement in the judged sample: the tool's error there is
    # unseen, not known to be zero, and var_rect falls to about 0 (lam
    # near 1). It is raised to 1 / n^2, the value one disagreement gives
    # with lam = 1 (sample variance 1 / n of n - 1 zeros and one +-1,
    # divided by n), so 0 and 1 disagreements give about the same width.
    # A finite-sample floor of order 1/n^2: as n grows a tool with any
    # error rate has disagreements and the floor no longer applies
    floor = big_n > 0 and not any(a != b for a, b in zip(y, f_l)) and var_rect < 1 / (n * n)
    if floor:
        var_rect = 1 / (n * n)
    var = (lam * lam * var_u / big_n if big_n else 0.0) + var_rect
    half = Z * math.sqrt(var)
    sample = _mean(y)
    sample_var = _var(y) / n
    s_half = Z * math.sqrt(sample_var)
    # a rate (and so its interval) is kept within 0 and 1: the correction
    # term can push the estimate past them; clamped says so
    clamped = not 0.0 <= rate <= 1.0
    ci = (_clip(rate - half), _clip(rate + half))
    s_ci = (_clip(sample - s_half), _clip(sample + s_half))
    same = sum(y) in (0, n)
    if same:
        # every judged paper has the same reference value (none reports the
        # item, or all do): lam is 0, the rate is the sample's and both
        # normal intervals have no width. The sample's Wilson interval
        # instead (coverage simulation, December 2026: with a rare item
        # and few judged papers the zero-width intervals missed the rate)
        ci = s_ci = wilson(sum(y), n)
    return dict(rate=_clip(rate), ci_low=ci[0], ci_high=ci[1],
                clamped=clamped, wilson=same, floor=floor and not same,
                lam=lam, n=n, N=big_n, sample_rate=sample,
                sample_ci_low=s_ci[0], sample_ci_high=s_ci[1],
                # the Wilson interval is used for both: no gain to give
                gain=(sample_var / var) if (var > 0 and not same) else None)


def split_values(pids, rows_by_id, column, reference):
    """(labelled, unlabelled) of one column over the papers pids:
    labelled = [(reference, tool)] for papers with both values, unlabelled
    = [tool] for papers with only the tool's value. A judged paper the
    tool could not read is left out (its tool value is missing)."""
    labelled, unlabelled = [], []
    for p in pids:
        tool = rows_by_id[p].get(column)
        if tool not in ("0", "1"):
            continue
        ref = reference.get(p, {}).get(column)
        if ref in ("0", "1"):
            labelled.append((int(ref), int(tool)))
        else:
            unlabelled.append(int(tool))
    return labelled, unlabelled


def dsl_rows(table, columns, reference, meta=None, sample_prob=None, prob_column=None):
    """One row per paper: paper_id, labelled (1 / 0), sample_prob, for
    each column COL the reference value (COL, empty where nobody judged
    the paper) and the tool's value (COL_pred), then the --papers
    columns (but those named like one of ours). sample_prob: the probability a paper was chosen to be judged,
    from prob_column of meta, else the number sample_prob, else the
    judged share of the papers (simple random sample). Returns (rows,
    header, note)."""
    meta = meta or {}
    ids = [r["paper_id"] for r in table]
    judged = [p for p in ids if p in reference]
    if prob_column:
        note = f"sample_prob from the column {prob_column} of --papers"
    elif sample_prob is not None:
        note = f"sample_prob {sample_prob} for every paper (given)"
    else:
        sample_prob = len(judged) / len(ids) if ids else 0.0
        note = (f"sample_prob {sample_prob:.6g} for every paper: {len(judged)} judged of "
                f"{len(ids)} (assumes a simple random sample; give --sample-prob or "
                "--sample-prob-column otherwise)")
    # --papers columns with a name of our own (sample_prob, an item) are
    # left out: they would repeat a header and overwrite the value
    reserved = {"paper_id", "labelled", "sample_prob"} | {x for c in columns
                                                         for x in (c, c + "_pred")}
    extra = [c for c in (next(iter(meta.values())) if meta else {}) if c not in reserved]
    header = (["paper_id", "labelled", "sample_prob"]
              + [x for c in columns for x in (c, c + "_pred")] + extra)
    rows = []
    for r in table:
        p = r["paper_id"]
        m = meta.get(p, {})
        prob = m.get(prob_column, "") if prob_column else sample_prob
        row = dict(paper_id=p, labelled=1 if p in reference else 0, sample_prob=prob)
        for c in columns:
            ref = reference.get(p, {}).get(c, "")
            row[c] = ref if ref in ("0", "1") else ""
            row[c + "_pred"] = r.get(c, "") if r.get(c) in ("0", "1") else ""
        for c in extra:
            row[c] = m.get(c, "")
        rows.append(row)
    return rows, header, note
