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
    the estimate fell outside 0 and 1 and was set to the nearer end
    (raw_rate keeps the value before that); minority: the judged papers
    with the rarer reference value."""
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
    # the variance behind the interval (for strata, ppi_stratified): the
    # Wilson interval's half-width when it is used
    used_var = ((ci[1] - ci[0]) / (2 * Z)) ** 2 if same else var
    used_sample_var = ((s_ci[1] - s_ci[0]) / (2 * Z)) ** 2 if same else sample_var
    return dict(rate=_clip(rate), raw_rate=rate, ci_low=ci[0], ci_high=ci[1],
                var=used_var, sample_var=used_sample_var,
                minority=min(sum(y), n - sum(y)),
                clamped=clamped, wilson=same, floor=floor and not same,
                lam=lam, n=n, N=big_n, sample_rate=sample,
                sample_ci_low=s_ci[0], sample_ci_high=s_ci[1],
                # the Wilson interval is used for both: no gain to give
                gain=(sample_var / var) if (var > 0 and not same) else None)


def ppi_stratified(strata):
    """PPI++ rate when the judged papers were drawn by strata (e.g. the
    same number per year): strata = [(labelled, unlabelled)], one pair
    per stratum. Each stratum gets its own PPI++ estimate (ppi_mean) and
    the rate is their mean weighted by the stratum's share of the papers,
    W_h = (n_h + N_h) / sum; variance sum W_h^2 var_h. A stratum whose
    papers were drawn with another chance than the rest is so counted
    with its own weight, not with its share of the judged papers.
    The strata's own estimates are weighted before they are kept within 0
    and 1 (raw_rate), so that the errors of small strata near 0 or 1 can
    cancel; only the total is kept within 0 and 1 (clamped says so).
    A stratum with no paper (all its papers unread) has weight 0 and is
    left out; with one stratum left, the result is ppi_mean's. Returns
    the dict of ppi_mean (lam is None: one per stratum; wilson and floor:
    true for any stratum; minority: the smallest of the strata that do
    not use the Wilson interval, else 0) plus strata, or None when a
    stratum has fewer than MIN_LABELLED judged papers."""
    strata = [(lab, unlab) for lab, unlab in strata if lab or unlab]
    if len(strata) == 1:
        return ppi_mean(*strata[0])
    ests = [ppi_mean(lab, unlab) for lab, unlab in strata]
    if not ests or any(e is None for e in ests):
        return None
    sizes = [len(lab) + len(unlab) for lab, unlab in strata]
    total = sum(sizes)
    w = [s / total for s in sizes]
    rate = sum(wi * e["raw_rate"] for wi, e in zip(w, ests))
    var = sum(wi * wi * e["var"] for wi, e in zip(w, ests))
    sample = sum(wi * e["sample_rate"] for wi, e in zip(w, ests))
    sample_var = sum(wi * wi * e["sample_var"] for wi, e in zip(w, ests))
    half, s_half = Z * math.sqrt(var), Z * math.sqrt(sample_var)
    normal = [e["minority"] for e in ests if not e["wilson"]]
    return dict(rate=_clip(rate), raw_rate=rate, ci_low=_clip(rate - half),
                ci_high=_clip(rate + half), var=var, sample_var=sample_var,
                minority=min(normal) if normal else 0,
                clamped=not 0.0 <= rate <= 1.0, wilson=any(e["wilson"] for e in ests),
                floor=any(e["floor"] for e in ests), lam=None,
                n=sum(e["n"] for e in ests), N=sum(e["N"] for e in ests),
                sample_rate=sample, sample_ci_low=_clip(sample - s_half),
                sample_ci_high=_clip(sample + s_half),
                gain=(sample_var / var) if var > 0 else None, strata=len(ests))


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


def dsl_rows(table, columns, reference, meta=None, sample_prob=None, prob_column=None,
             strata=None):
    """One row per paper the tool could read (a paper with no tool value
    in any column is left out, as in the rates and PPI, so that the
    judged and unjudged papers come from the same population): paper_id,
    labelled (1 / 0: the paper was judged), sample_prob, for each column
    COL the reference value (COL, empty where nobody judged the paper or
    the judgement was unclear / n/a), COL_labelled (1 when COL has a
    reference value), COL_sample_prob and the tool's value (COL_pred),
    then the --papers columns (but those named like one of ours).
    sample_prob: the probability a paper was chosen to be judged, from
    prob_column of meta, else the number sample_prob, else per stratum
    (strata: {paper id: stratum}; judged / read papers of the stratum),
    else the judged share of the papers read (simple random sample).
    COL_sample_prob: the probability that COL has a reference value,
    sample_prob x the share of the judged papers (of the stratum, with
    strata) whose judgement of COL is yes or no; the unclear / n/a ones
    are taken as missing at random, as in the PPI rates. It equals
    sample_prob for a column judged yes / no on every judged paper, and
    is empty (with a note) where no judged paper has a yes / no. Raises
    ValueError when a stratum, or the papers read, have no judged paper
    (sample_prob 0: design-based estimators divide by it). Returns
    (rows, header, note)."""
    meta = meta or {}
    read = [r for r in table if any(r.get(c) in ("0", "1") for c in columns)]
    unread = len(table) - len(read)
    ids = [r["paper_id"] for r in read]
    judged = [p for p in ids if p in reference]
    by_stratum = {}
    if prob_column:
        note = f"sample_prob from the column {prob_column} of --papers"
    elif sample_prob is not None:
        note = f"sample_prob {sample_prob} for every paper (given)"
    elif strata is not None:
        counts = {}
        for p in ids:
            n_judged, n_all = counts.get(strata[p], (0, 0))
            counts[strata[p]] = (n_judged + (p in reference), n_all + 1)
        empty = sorted(s for s, (j, _) in counts.items() if j == 0)
        if empty:
            raise ValueError(f"no judged paper in the stratum {', '.join(map(str, empty))}: "
                             "its sample_prob would be 0")
        by_stratum = {s: j / a for s, (j, a) in counts.items()}
        note = ("sample_prob per stratum: judged / read papers of the stratum ("
                + ", ".join(f"{s} {j}/{a}" for s, (j, a) in sorted(counts.items())) + ")")
    else:
        if ids and not judged:
            raise ValueError("no judged paper among the papers read: sample_prob would be 0")
        sample_prob = len(judged) / len(ids) if ids else 0.0
        note = (f"sample_prob {sample_prob:.6g} for every paper: {len(judged)} judged of "
                f"{len(ids)} read (assumes a simple random sample; give --strata, "
                "--sample-prob or --sample-prob-column otherwise)")
    if unread:
        note += f"; {unread} papers the tool could not read left out"
    no_value = {c: sum(1 for p in judged if reference[p].get(c) not in ("0", "1"))
                for c in columns}
    # the share of the judged papers with a yes / no, per column (and
    # stratum): COL_sample_prob = sample_prob x that share
    group_of = (lambda p: strata[p]) if strata is not None else (lambda p: None)
    judged_in, valued_in = {}, {}
    for p in judged:
        g = group_of(p)
        judged_in[g] = judged_in.get(g, 0) + 1
        for c in columns:
            if reference[p].get(c) in ("0", "1"):
                valued_in[(c, g)] = valued_in.get((c, g), 0) + 1
    share = {(c, g): valued_in.get((c, g), 0) / n for c in columns for g, n in judged_in.items()}
    unusable = sorted({c for (c, g), s in share.items() if s == 0})
    if any(no_value.values()):
        worst = max(no_value, key=no_value.get)
        note += (f"; judged papers without a yes / no (unclear, n/a) have COL_labelled 0 "
                 f"(up to {no_value[worst]}, in {worst}): use COL_sample_prob as the "
                 "sample probability for such a column")
    if unusable:
        note += (f"; no judged paper with a yes / no{' in a stratum' if strata else ''} "
                 f"for {', '.join(unusable)}: COL_sample_prob left empty there")
    # --papers columns with a name of our own (sample_prob, an item) are
    # left out: they would repeat a header and overwrite the value
    reserved = {"paper_id", "labelled", "sample_prob"} | {x for c in columns
                                                         for x in (c, c + "_labelled",
                                                                   c + "_sample_prob",
                                                                   c + "_pred")}
    extra = [c for c in (next(iter(meta.values())) if meta else {}) if c not in reserved]
    header = (["paper_id", "labelled", "sample_prob"]
              + [x for c in columns
                 for x in (c, c + "_labelled", c + "_sample_prob", c + "_pred")] + extra)
    rows = []
    for r in read:
        p = r["paper_id"]
        m = meta.get(p, {})
        if prob_column:
            prob = m.get(prob_column, "")
        elif by_stratum:
            prob = by_stratum[strata[p]]
        else:
            prob = sample_prob
        row = dict(paper_id=p, labelled=1 if p in reference else 0, sample_prob=prob)
        for c in columns:
            ref = reference.get(p, {}).get(c, "")
            row[c] = ref if ref in ("0", "1") else ""
            row[c + "_labelled"] = 1 if ref in ("0", "1") else 0
            s = share.get((c, group_of(p)), 0)
            try:
                row[c + "_sample_prob"] = float(prob) * s if s else ""
            except (TypeError, ValueError):
                row[c + "_sample_prob"] = ""
            row[c + "_pred"] = r.get(c, "") if r.get(c) in ("0", "1") else ""
        for c in extra:
            row[c] = m.get(c, "")
        rows.append(row)
    return rows, header, note
