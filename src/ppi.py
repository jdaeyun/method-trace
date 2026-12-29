"""Rates from the tool and a random sample of hand-judged papers:
prediction-powered inference (PPI++), and the input for design-based
supervised learning (DSL). Used by src/make_map.py; standard library only.

PPI (Angelopoulos et al. 2023, Science; PPI++, Angelopoulos, Duchi and
Zrnic 2026, Annals of Applied Statistics): the share of papers that
report an item is estimated from the tool's values on the papers nobody judged (U, N papers) and the
reference values of a random sample of papers (L, n papers) where the
tool's values are known too:

    rate = lam * mean_U(tool) + mean_L(reference - lam * tool)

The second term corrects the tool's error as measured on the sample
itself, so no Se / Sp has to hold for other papers; it only needs L to
be a random sample of the same papers as U. lam (power tuning, kept
within 0 and 1) says how far the tool is used: 0 gives the sample's own
rate; with a tool that agrees with the reference, lam is near 1 and the
interval is narrower than with L alone. With few judged papers and a tool
that agrees little it can be wider (gain below 1). The reference is 0 /
1; the tool's value may also be a score from 0 to 1, e.g. an LLM's
probability of "yes" or the share of "yes" in several runs (tool_value): nothing
above needs it to be 0 / 1 or to be a well calibrated probability. The
upper limit of lam is then 1 / (largest - smallest score), as if the
scores were first stretched to 0 to 1 (_limit). 95% interval: normal,

    var = lam^2 * var_U(tool) / N + var_L(reference - lam * tool) / n
          + 2 / n^2,

kept within 0 and 1. The last term is ours, not in the papers cited: a
small-sample correction for 0 / 1 values with few disagreements (see
PSEUDO). The interval of the sample alone, given for comparison, is
Wilson's.
The rate is that of the population the papers come from
(superpopulation), as the Rogan-Gladen rates of make_map; its interval
takes the papers as independent.

Cluster-Robust PPI++ (Broska and Howes 2026; ppi_cluster): the interval
when papers come in clusters (journals) whose papers resemble each
other. The errors are added up within each cluster, and the clusters,
not the papers, are taken as independent.

DSL (Egami et al. 2023, NeurIPS): regressions on such data (rate by year,
by journal) need, for each paper, the tool's value, the reference value
where a person judged it, and the probability that the paper was chosen
to be judged. dsl_rows gives that table (one row per paper) for the
`dsl` R package or other tools; the tool itself fits no regression.
"""
import math
from collections import Counter

Z = 1.959963984540054
MIN_LABELLED = 10   # fewer judged papers in a group: no PPI rate
# Added to the variance as PSEUDO / n^2: about what two more judged
# papers would add, one where only the reference and one where only the
# tool has the item (each adds 1 / n^2 at lam = 1; the idea of the
# Bonett-Price interval for paired proportions). Of order 1 / n^2 against
# a variance of order 1 / n, so large samples are unchanged. With clusters
# it is PSEUDO / (n x judged clusters), see ppi_cluster
PSEUDO = 2
# Clusters are counted as their effective number (see _effective): below
# MIN_CLUSTERS no cluster-robust interval is given. It is given with a
# warning where the rarer value (the item, or its absence) makes up fewer
# than MIN_RARE of them: effective number x the smaller of rate and 1 -
# rate (both chosen by simulation, docs/statistics.md)
MIN_CLUSTERS = 10
MIN_RARE = 5


def _mean(xs):
    """The mean; of equal values that value itself, not one that differs
    from it in the last digit (x - mean is then 0)."""
    return xs[0] if xs.count(xs[0]) == len(xs) else sum(xs) / len(xs)


def _var(xs):
    """Sample variance (n - 1); 0 for fewer than 2 values."""
    if len(xs) < 2:
        return 0.0
    m = _mean(xs)
    return sum((x - m) ** 2 for x in xs) / (len(xs) - 1)


def _var01(ones, n):
    """Sample variance (n - 1) of n values of which ones are 1, the
    others 0; 0 for fewer than 2 values."""
    return ones * (n - ones) / (n * (n - 1)) if n > 1 else 0.0


def _var_tool(xs):
    """_var of the tool's values: from their count when all are 0 or 1
    (exact: all equal gives 0, not a rounding error)."""
    if all(x in (0, 1) for x in xs):
        return _var01(sum(xs), len(xs))
    return _var(xs)


def _limit(low, high):
    """The largest lam for tool values from low to high: 1 for 0 / 1
    values; 1 / (high - low) for scores, so that a score and the same
    score stretched to 0 to 1 give the same rate; 0 when all values are
    equal (they say nothing about the papers)."""
    return 1.0 / (high - low) if high > low else 0.0


def tool_value(text):
    """The tool's value of a table cell: 0 or 1 (int), a score between
    them (float), or None (empty, or not a number from 0 to 1)."""
    if text in ("0", "1"):
        return int(text)
    try:
        x = float(text)
    except (TypeError, ValueError):
        return None
    return x if 0 <= x <= 1 else None


def _clip(x, high=1.0):
    return min(high, max(0.0, x))


def wilson(k, n):
    """Wilson 95% interval of k positives in n."""
    p = k / n
    d = 1 + Z * Z / n
    centre = (p + Z * Z / (2 * n)) / d
    half = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / d
    # exact ends for none or all (the formula leaves a rounding error)
    return (0.0 if k == 0 else _clip(centre - half)), (1.0 if k == n else _clip(centre + half))


def _gain(sample, est):
    """(width of the judged papers' own interval / width of the PPI++
    interval)^2, both as given (low, high): about how many times more
    judged papers the sample alone would need for the same width. Below 1
    the sample alone has the narrower interval. None when the PPI++
    interval has no width (an estimate far outside 0 and 1)."""
    width = est[1] - est[0]
    return ((sample[1] - sample[0]) / width) ** 2 if width > 0 else None


def _cov(xs, ys):
    if len(xs) < 2:
        return 0.0
    mx, my = _mean(xs), _mean(ys)
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (len(xs) - 1)


def ppi_mean(labelled, unlabelled):
    """PPI++ estimate of the rate of a 0 / 1 value. labelled:
    [(reference, tool)] for the judged papers; unlabelled: [tool] for the
    others (tool: 0 / 1 or a score, see tool_value). Returns dict(rate, ci_low, ci_high, clamped, lam, n, N,
    sample_rate, sample_ci_low, sample_ci_high, gain, var, sample_var,
    raw_rate) or None if there are fewer than MIN_LABELLED judged papers.
    sample_rate is the judged papers' own rate, for comparison, with the
    interval one would use without a tool (wilson); gain: see _gain; clamped: the estimate
    fell outside 0 and 1 and was set to the nearer end (raw_rate keeps
    the value before that)."""
    return _estimate(labelled, unlabelled)


def _estimate(labelled, unlabelled, lam=None, weight=1.0):
    """ppi_mean; lam and weight as in ppi_counts."""
    if len(labelled) < MIN_LABELLED:
        return None
    every = [f for _, f in labelled] + list(unlabelled)
    return _from_moments(labelled, len(unlabelled),
                         sum(unlabelled) / len(unlabelled) if unlabelled else 0.0,
                         _var_tool(unlabelled), _var_tool(every),
                         _limit(min(every), max(every)), lam, weight)


def _tuning(cov, var_f, n, big_n, w, limit=1.0):
    """lam (power tuning) for the weighted mean of strata (lists with one
    value per stratum; w = weights): the one value, for all strata, that
    makes the variance of the weighted mean smallest, kept within 0 and
    limit (1 for 0 / 1 values, see _limit):

        sum W^2 cov(reference, tool) / n
        / sum W^2 (1 / n + 1 / N) var(tool)

    With one stratum it is the lam of PPI++. Strata with no unjudged
    paper do not count (their estimate is the sample's own)."""
    use = [h for h in range(len(w)) if big_n[h]]
    top = sum(w[h] ** 2 * cov[h] / n[h] for h in use)
    bottom = sum(w[h] ** 2 * (1 / n[h] + 1 / big_n[h]) * var_f[h] for h in use)
    return _clip(top / bottom, limit) if bottom > 0 else 0.0


def ppi_counts(labelled, ones, big_n, lam=None, weight=1.0):
    """ppi_mean with the unjudged papers given as counts: the tool found
    the item in ones of big_n papers. For a stratum (ppi_stratified): lam
    = the common lam of the strata, weight = the stratum's share of the
    papers, by which its small-sample term is multiplied."""
    n = len(labelled)
    if n < MIN_LABELLED:
        return None
    return _from_moments(labelled, big_n, ones / big_n if big_n else 0.0, _var01(ones, big_n),
                         _var01(sum(f for _, f in labelled) + ones, n + big_n), 1.0, lam, weight)


def _from_moments(labelled, big_n, mean_u, var_u, var_f, limit, lam, weight):
    """The estimate of ppi_mean from the judged papers and, of the tool's
    values, the mean and variance on the big_n unjudged papers, the
    variance on all papers (var_f) and the limit of lam (_limit)."""
    n = len(labelled)
    y = [float(a) for a, _ in labelled]
    f_l = [float(b) for _, b in labelled]
    if not big_n:
        lam = 0.0
    else:
        if lam is None:
            lam = _tuning([_cov(y, f_l)], [var_f], [n], [big_n], [1.0], limit)
        # one unjudged paper has no variance of its own: use that of all
        # the tool's values (as for lam)
        if big_n < 2:
            var_u = var_f
    rect = [a - lam * b for a, b in zip(y, f_l)]
    rate = lam * mean_u + _mean(rect)
    # The variance of a mean of n values of which nearly all are equal
    # (an accurate tool: 0 to a few disagreements; a rare item: 0 to a few
    # papers with it) is badly estimated, and is 0 when all are equal:
    # what the sample has not shown is not known to be absent. PSEUDO / n^2
    # is always added (see PSEUDO)
    small = PSEUDO * weight / (n * n)
    var = (lam * lam * var_u / big_n if big_n else 0.0) + _var(rect) / n + small
    sample, sample_var = _mean(y), _var(y) / n + small
    half = Z * math.sqrt(var)
    # a rate (and so its interval) is kept within 0 and 1: the correction
    # term can push the estimate past them; clamped says so
    ends, alone = (_clip(rate - half), _clip(rate + half)), wilson(sum(y), n)
    return dict(rate=_clip(rate), raw_rate=rate, ci_low=ends[0], ci_high=ends[1],
                var=var, sample_var=sample_var,
                clamped=not 0.0 <= rate <= 1.0, lam=lam, n=n, N=big_n,
                sample_rate=sample, sample_ci_low=alone[0], sample_ci_high=alone[1],
                gain=_gain(alone, ends))


def ppi_stratified(strata):
    """PPI++ rate when the judged papers were drawn by strata (e.g. the
    same number per year): strata = [(labelled, unlabelled)], one pair
    per stratum. Each stratum is corrected by its own judged papers and
    the rate is the strata's mean weighted by their share of the papers,
    W_h = (n_h + N_h) / sum; variance sum W_h^2 var_h. A stratum whose
    papers were drawn with another chance than the rest is so counted
    with its own weight, not with its share of the judged papers.
    The strata's own estimates are weighted before they are kept within 0
    and 1 (raw_rate), so that the errors of small strata near 0 or 1 can
    cancel; only the total is kept within 0 and 1 (clamped says so).
    A stratum with no paper (all its papers unread) has weight 0 and is
    left out; with one stratum left, the result is ppi_mean's.

    lam is one value for all strata (_tuning). Estimated in each stratum
    from its few judged papers, it would give each stratum's estimate a
    small bias, in the same direction in all of them, which does not
    average out over many strata. The small-sample term is that of one
    sample spread over the strata, sum W_h x (W_h / n_h)^2 x PSEUDO (2 /
    n^2 when the judged papers are spread as the papers are), not one
    whole term per stratum, which would grow with their number. The
    judged papers' own interval has the same term here: Wilson's is for
    one sample, not for a weighted mean of several.

    Returns the dict of ppi_mean plus strata, or None when a stratum has
    fewer than MIN_LABELLED judged papers."""
    strata = [(lab, unlab) for lab, unlab in strata if lab or unlab]
    if len(strata) == 1:
        return ppi_mean(*strata[0])
    if not strata or any(len(lab) < MIN_LABELLED for lab, _ in strata):
        return None
    sizes = [len(lab) + len(unlab) for lab, unlab in strata]
    total = sum(sizes)
    w = [s / total for s in sizes]
    tool = [[f for _, f in lab] + list(unlab) for lab, unlab in strata]
    lam = _tuning([_cov(*zip(*lab)) for lab, _ in strata], [_var_tool(fs) for fs in tool],
                  [len(lab) for lab, _ in strata], [len(unlab) for _, unlab in strata], w,
                  _limit(min(map(min, tool)), max(map(max, tool))))
    ests = [_estimate(lab, unlab, lam, wi) for (lab, unlab), wi in zip(strata, w)]
    rate = sum(wi * e["raw_rate"] for wi, e in zip(w, ests))
    var = sum(wi * wi * e["var"] for wi, e in zip(w, ests))
    sample = sum(wi * e["sample_rate"] for wi, e in zip(w, ests))
    sample_var = sum(wi * wi * e["sample_var"] for wi, e in zip(w, ests))
    half, s_half = Z * math.sqrt(var), Z * math.sqrt(sample_var)
    ends, alone = ((_clip(x - h), _clip(x + h)) for x, h in ((rate, half), (sample, s_half)))
    return dict(rate=_clip(rate), raw_rate=rate, ci_low=ends[0], ci_high=ends[1],
                var=var, sample_var=sample_var,
                clamped=not 0.0 <= rate <= 1.0, lam=lam,
                n=sum(e["n"] for e in ests), N=sum(e["N"] for e in ests),
                sample_rate=sample, sample_ci_low=alone[0], sample_ci_high=alone[1],
                gain=_gain(alone, ends), strata=len(ests))


def ppi_difference(est, base):
    """(difference, ci_low, ci_high) of two groups' PPI++ estimates (est
    minus base; dicts of ppi_mean or ppi_stratified). The groups have no
    paper in common, so neither the judged nor the unjudged papers are
    shared and the variances add (each with its own small-sample term);
    nothing is assumed about the tool's error being the same in the two
    groups. The estimates are taken before they are kept within 0 and 1
    (raw_rate), as for strata; the result is kept within -1 and 1."""
    d = est["raw_rate"] - base["raw_rate"]
    half = Z * math.sqrt(est["var"] + base["var"])
    return tuple(min(1.0, max(-1.0, x)) for x in (d, d - half, d + half))


def _t_quantile(df):
    """97.5% quantile of Student's t (Fisher and Cornish's expansion from
    the normal; within 0.001 for the df >= 9 used here)."""
    z = Z
    return (z + (z ** 3 + z) / (4 * df)
            + (5 * z ** 5 + 16 * z ** 3 + 3 * z) / (96 * df ** 2)
            + (3 * z ** 7 + 19 * z ** 5 + 17 * z ** 3 - 15 * z) / (384 * df ** 3))


def _effective(weights):
    """Effective number of clusters, (sum w)^2 / sum w^2 of the clusters'
    total weights: their number when all are equal, near 1 when one
    cluster has nearly all the weight."""
    square = sum(w * w for w in weights)
    return sum(weights) ** 2 / square if square else 0.0


def _cluster_interval(estimate, sums, small, effective, low):
    """(variance, ci_low, ci_high) of an estimate whose error is the sum
    of the clusters' errors, sums = {cluster: error}: G / (G - 1) x sum of
    squares + small, with the t quantile of effective - 1 degrees of
    freedom; the ends kept within low and 1. (None, None, None) with
    fewer than MIN_CLUSTERS effective clusters."""
    if effective < MIN_CLUSTERS:
        return None, None, None
    g = len(sums)
    var = g / (g - 1) * sum(s * s for s in sums.values()) + small
    half = _t_quantile(effective - 1) * math.sqrt(var)
    return var, max(low, min(1.0, estimate - half)), max(low, min(1.0, estimate + half))


def ppi_cluster(strata):
    """Cluster-Robust PPI++ (Broska and Howes 2026, arXiv:2610.09601,
    equations 6, 7, 9 and 12) for papers in clusters, e.g. journals.
    strata: [(labelled, unlabelled)], one pair per stratum (one in all for
    a simple random sample); labelled: [(reference, tool, cluster)],
    unlabelled: [(tool, cluster)]. A cluster may have judged and unjudged
    papers, and papers in several strata.

    The rate is that of PPI++, with the lam that makes the cluster-robust
    variance smallest. The error of the rate is written as a sum over the
    papers, e - lam z, added up within each cluster:

        judged paper:    e = (reference - rate) / n,  z = (tool - mean) / n
        unjudged paper:  e = 0,                       z = -(tool - mean) / N

    (mean: of the tool's values on all papers), and the variance is the sum
    of the squares of the clusters' sums. Papers of one cluster may so
    depend on each other in any way.

    Not in the paper: lam is kept within 0 and 1 (_limit); the small-sample
    term (PSEUDO), here PSEUDO / (n x effective number of judged clusters):
    what the judged papers have not shown may come a cluster at a time, not
    a paper at a time. It is PSEUDO / n^2 when every judged paper has a
    cluster of its own; G / (G - 1) and the t quantile for few clusters, with the
    effective number of clusters (_effective; the smaller of that of all
    papers and that of the judged ones); strata. With strata, each has its
    own rate and mean in e and z, both times its share W of the papers,
    and every paper's e gets (rate of its stratum - rate) / papers: which
    strata a new set of clusters would fill is not known either.

    Returns dict(rate, raw_rate, clamped, ci_low, ci_high, lam, n, N,
    clusters, effective, var, small, sums); ci_low, ci_high and var are
    None with fewer than MIN_CLUSTERS effective clusters. None when a
    stratum has fewer than MIN_LABELLED judged papers."""
    strata = [(lab, unlab) for lab, unlab in strata if lab or unlab]
    if not strata or any(len(lab) < MIN_LABELLED for lab, _ in strata):
        return None
    total = sum(len(lab) + len(unlab) for lab, unlab in strata)
    parts = []
    for lab, unlab in strata:
        judged, others = [f for _, f, _ in lab], [f for f, _ in unlab]
        parts.append((lab, unlab, len(judged + others) / total, _mean([y for y, _, _ in lab]),
                      _mean(others) - _mean(judged) if others else 0.0, _mean(judged + others)))

    def cluster_sums(lam):
        """(rate, {cluster: [sum of e, sum of z]}) for this lam."""
        rates = [y + lam * shift for _, _, _, y, shift, _ in parts]
        rate = sum(part[2] * r for part, r in zip(parts, rates))
        sums = {}
        for (lab, unlab, w, _, _, mean), r in zip(parts, rates):
            between = (r - rate) / total
            for y, f, c in lab:
                s = sums.setdefault(c, [0.0, 0.0])
                s[0] += w * (y - r) / len(lab) + between
                # nothing to correct with where every paper is judged
                s[1] += w * (f - mean) / len(lab) if unlab else 0.0
            for f, c in unlab:
                s = sums.setdefault(c, [0.0, 0.0])
                s[0] += between
                s[1] -= w * (f - mean) / len(unlab)
        return rate, sums
    tool = [f for lab, unlab in strata for f in [f for _, f, _ in lab] + [f for f, _ in unlab]]
    # e with the rate at the largest lam (1 for 0 / 1 values)
    limit = _limit(min(tool), max(tool))
    _, sums = cluster_sums(limit)
    square = sum(z * z for _, z in sums.values())
    lam = _clip(sum(e * z for e, z in sums.values()) / square, limit) if square > 0 else 0.0
    rate, sums = cluster_sums(lam)
    sums = {c: e - lam * z for c, (e, z) in sums.items()}
    papers, judged = dict.fromkeys(sums, 0), {}
    for lab, unlab, w, _, _, _ in parts:
        for *_, c in lab:
            papers[c] += 1
            judged[c] = judged.get(c, 0.0) + w / len(lab)
        for _, c in unlab:
            papers[c] += 1
    # rounded: 10 equal clusters are 10, not 9.999999999999998
    judged = _effective(judged.values())
    effective = round(min(_effective(papers.values()), judged), 6)
    # the term of ppi_stratified, times the judged papers per judged
    # cluster (both as effective numbers)
    per_cluster = 1 / sum(w * w / len(lab) for lab, _, w, _, _, _ in parts) / judged
    small = per_cluster * sum(w ** 3 * PSEUDO / len(lab) ** 2 for lab, _, w, _, _, _ in parts)
    var, low, high = _cluster_interval(rate, sums, small, effective, 0.0)
    return dict(rate=_clip(rate), raw_rate=rate, clamped=not 0.0 <= rate <= 1.0,
                ci_low=low, ci_high=high, lam=lam, n=sum(len(p[0]) for p in parts),
                N=sum(len(p[1]) for p in parts), clusters=len(sums), effective=effective,
                var=var, small=small, sums=sums)


def ppi_cluster_difference(est, base):
    """(difference, ci_low, ci_high) of two groups' ppi_cluster estimates
    (est minus base). The groups have no paper in common, but a cluster
    can have papers in both (a journal in two years): its error in the
    difference is that in est minus that in base, so what the journal
    does the same way in both groups cancels. The degrees of freedom are
    those of the group with fewer effective clusters; the ends are None
    when it has fewer than MIN_CLUSTERS."""
    d = est["raw_rate"] - base["raw_rate"]
    sums = dict(est["sums"])
    for c, s in base["sums"].items():
        sums[c] = sums.get(c, 0.0) - s
    _, low, high = _cluster_interval(d, sums, est["small"] + base["small"],
                                     min(est["effective"], base["effective"]), -1.0)
    return min(1.0, max(-1.0, d)), low, high


def _cov_counts(cells, xs, ys):
    """Sample covariances (n - 1) of the columns of xs and ys (lists of
    3-tuples) over values given as counts: cells = [count]; 0 for fewer
    than 2 values. Returns a 3 x 3 list."""
    n = sum(cells)
    if n < 2:
        return [[0.0] * 3 for _ in range(3)]
    mx = [sum(c * x[j] for c, x in zip(cells, xs)) / n for j in range(3)]
    my = [sum(c * y[j] for c, y in zip(cells, ys)) / n for j in range(3)]
    return [[sum(c * (x[j] - mx[j]) * (y[k] - my[k]) for c, x, y in zip(cells, xs, ys))
             / (n - 1) for k in range(3)] for j in range(3)]


# the small-sample term of the three means as a covariance matrix (times
# 1 / n^2): PSEUDO for each mean, and half of it between "both" and each
# item, since a disagreement on "both" is a disagreement on an item too
_PAIR_PSEUDO = [[PSEUDO, 0, PSEUDO / 2], [0, PSEUDO, PSEUDO / 2],
                [PSEUDO / 2, PSEUDO / 2, PSEUDO]]


def _pair_moments(labelled, unlabelled):
    """What _pair_means needs of a stratum: means and covariances of (a,
    b, both) by reference and by tool, and the tool's values. labelled:
    [(reference a, reference b, tool a, tool b)]; unlabelled: [(tool a,
    tool b)]. The tool's "both" is the product of its two values, also of
    scores: as a prediction it may be any number."""
    n, big_n = len(labelled), len(unlabelled)
    # equal papers are counted once (0 / 1 values: at most 16 kinds)
    judged, others = sorted(Counter(labelled).items()), sorted(Counter(unlabelled).items())
    lab, unl = [c for _, c in judged], [c for _, c in others]
    ref = [(ya, yb, ya * yb) for (ya, yb, _, _), _ in judged]
    tool = [(fa, fb, fa * fb) for (_, _, fa, fb), _ in judged]
    rest = [(fa, fb, fa * fb) for (fa, fb), _ in others]

    def means(cells, xs, m):
        return [sum(c * x[j] for c, x in zip(cells, xs)) / m if m else 0.0 for j in range(3)]
    yy, yf, ff = (_cov_counts(lab, x, y) for x, y in ((ref, ref), (ref, tool), (tool, tool)))
    every = _cov_counts(lab + unl, tool + rest, tool + rest)
    return dict(n=n, N=big_n, yy=yy, yf=yf, ff=ff, every=every,
                uu=_cov_counts(unl, rest, rest) if big_n >= 2 else every,
                mean_y=means(lab, ref, n), mean_f=means(lab, tool, n),
                mean_u=means(unl, rest, big_n), tool=tool + rest)


def _pair_means(strata):
    """PPI++ estimates of (rate of a, rate of b, share with both) and
    their covariance matrix over the strata (see _pair_moments): weights,
    lam (one per mean, for all strata) and small-sample term as in
    ppi_stratified."""
    ms = [_pair_moments(lab, unlab) for lab, unlab in strata]
    total = sum(m["n"] + m["N"] for m in ms)
    w = [(m["n"] + m["N"]) / total for m in ms]
    tool = [x for m in ms for x in m["tool"]]
    common = [_tuning([m["yf"][j][j] for m in ms], [m["every"][j][j] for m in ms],
                      [m["n"] for m in ms], [m["N"] for m in ms], w,
                      _limit(min(x[j] for x in tool), max(x[j] for x in tool)))
              for j in range(3)]
    est, cov = [0.0] * 3, [[0.0] * 3 for _ in range(3)]
    for wi, m in zip(w, ms):
        n, big_n = m["n"], m["N"]
        lam = common if big_n else [0.0] * 3
        yy, yf, ff, uu = m["yy"], m["yf"], m["ff"], m["uu"]
        for j in range(3):
            est[j] += wi * (lam[j] * (m["mean_u"][j] - m["mean_f"][j]) + m["mean_y"][j])
            for k in range(3):
                cov[j][k] += wi * wi * (
                    (lam[j] * lam[k] * uu[j][k] / big_n if big_n else 0.0)
                    + (yy[j][k] - lam[k] * yf[j][k] - lam[j] * yf[k][j]
                       + lam[j] * lam[k] * ff[j][k]) / n
                    + wi * _PAIR_PSEUDO[j][k] / (n * n))
    return est, cov


def _ratio_interval(top, bottom, v_top, v_bottom, cov, least=0.0):
    """Fieller 95% interval of top / bottom within least and 1: the ratios
    r with (top - r bottom)^2 <= z^2 var(top - r bottom); least to 1 when
    the bottom is not clearly above 0 and nothing is ruled out."""
    a = bottom * bottom - Z * Z * v_bottom
    b = -2 * (top * bottom - Z * Z * cov)
    c = top * top - Z * Z * v_top
    ends = [r for r in (least, 1.0) if a * r * r + b * r + c <= 0]
    disc = b * b - 4 * a * c
    if a and disc >= 0:
        ends += [r for r in ((-b - math.sqrt(disc)) / (2 * a), (-b + math.sqrt(disc)) / (2 * a))
                 if least <= r <= 1]
    elif not a and b and least <= -c / b <= 1:      # a line, with one end
        ends.append(-c / b)
    return (min(ends), max(ends)) if ends else (max(least, min(1.0, top / bottom)),) * 2


def ppi_pair(strata):
    """PPI++ co-occurrence of two items a and b. strata: [(labelled,
    unlabelled)] as in _pair_moments, one pair per stratum (one in all for a
    simple random sample). The rates of a and b and the share of papers
    with both are PPI++ means (share_both is ppi_mean of the product of
    the two values); strata are weighted as in ppi_stratified. From them:

    - share_both: normal interval;
    - b_given_a, a_given_b: ratio of two means, Fieller's interval;
    - phi: also a ratio, (both - a b) / sqrt(a (1 - a) b (1 - b)), so
      Fieller's interval within -1 and 1, with the delta method for the
      variances of its two parts. (Fisher's z scale divides by 1 -
      phi^2: near 1 its interval becomes -1 to 1.)

    Nothing is assumed about the tool's errors on the two items being
    independent (Rogan-Gladen's corrected_pair does). The point estimates
    use rates kept within 0 and 1 and a share of both within its Frechet
    bounds (clamped says when that changed it). Returns dict(n, N, strata,
    clamped, and for each measure its value, NAME_ci_low, NAME_ci_high;
    None where it is not defined: a condition with rate 0, phi of an item
    with rate 0 or 1), or None when a stratum has fewer than MIN_LABELLED
    judged papers."""
    strata = [(lab, unlab) for lab, unlab in strata if lab or unlab]
    if not strata or any(len(lab) < MIN_LABELLED for lab, _ in strata):
        return None
    raw, v = _pair_means(strata)
    a, b = _clip(raw[0]), _clip(raw[1])
    both = min(a, b, max(0.0, a + b - 1, raw[2]))
    half = Z * math.sqrt(v[2][2])
    out = dict(n=sum(len(x) for x, _ in strata), N=sum(len(x) for _, x in strata),
               strata=len(strata), clamped=abs(both - raw[2]) > 1e-12)

    def put(name, value, low, high):
        # the value is moved to its bounds, the interval is not: it is
        # widened to hold the value
        out.update({name: value, name + "_ci_low": None if value is None else min(low, value),
                    name + "_ci_high": None if value is None else max(high, value)})
    put("share_both", both, _clip(raw[2] - half), _clip(raw[2] + half))
    for name, j, rate in (("b_given_a", 0, a), ("a_given_b", 1, b)):
        if rate > 0:
            put(name, both / rate, *_ratio_interval(raw[2], raw[j], v[2][2], v[j][j], v[j][2]))
        else:
            put(name, None, None, None)
    if 0 < a < 1 and 0 < b < 1:
        d = math.sqrt(a * (1 - a) * b * (1 - b))
        # the gradients of both - a b and of d by (a, b, both)
        top = [-b, -a, 1.0]
        bottom = [(1 - 2 * a) * b * (1 - b) / (2 * d), (1 - 2 * b) * a * (1 - a) / (2 * d), 0.0]

        def cov(g, h):
            return sum(g[j] * h[k] * v[j][k] for j in range(3) for k in range(3))
        put("phi", (both - a * b) / d, *_ratio_interval(
            raw[2] - a * b, d, cov(top, top), cov(bottom, bottom), cov(top, bottom), -1.0))
    else:
        put("phi", None, None, None)
    return out


def split_pairs(pids, rows_by_id, a, b, reference):
    """(labelled, unlabelled) of _pair_moments for the columns a and b over
    the papers pids, as split_values: a paper needs both reference values
    to count as judged, and both tool values to count at all."""
    labelled, unlabelled = [], []
    for p in pids:
        row, ref = rows_by_id[p], reference.get(p, {})
        tool = (tool_value(row.get(a)), tool_value(row.get(b)))
        if None in tool:
            continue
        if ref.get(a) in ("0", "1") and ref.get(b) in ("0", "1"):
            labelled.append((int(ref[a]), int(ref[b])) + tool)
        else:
            unlabelled.append(tool)
    return labelled, unlabelled


def split_values(pids, rows_by_id, column, reference):
    """(labelled, unlabelled) of one column over the papers pids:
    labelled = [(reference, tool)] for papers with both values, unlabelled
    = [tool] for papers with only the tool's value. A judged paper the
    tool could not read is left out (its tool value is missing)."""
    labelled, unlabelled = [], []
    for p in pids:
        tool = tool_value(rows_by_id[p].get(column))
        if tool is None:
            continue
        ref = reference.get(p, {}).get(column)
        if ref in ("0", "1"):
            labelled.append((int(ref), tool))
        else:
            unlabelled.append(tool)
    return labelled, unlabelled


def split_clusters(pids, rows_by_id, column, reference, clusters):
    """split_values for ppi_cluster: each value with the paper's cluster
    (clusters: {paper id: cluster})."""
    labelled, unlabelled = [], []
    for p in pids:
        lab, unlab = split_values([p], rows_by_id, column, reference)
        labelled += [v + (clusters[p],) for v in lab]
        unlabelled += [(v, clusters[p]) for v in unlab]
    return labelled, unlabelled


def dsl_rows(table, columns, reference, meta=None, sample_prob=None, prob_column=None,
             strata=None):
    """One row per paper the tool could read (a paper with no tool value
    in any column is left out, as in the rates and PPI, so that the
    judged and unjudged papers come from the same population): paper_id,
    labelled (1 / 0: the paper was judged), sample_prob, for each column
    COL the reference value (COL, empty where nobody judged the paper or
    the judgement was unclear / n/a), COL_labelled (1 when COL has a
    reference value), COL_sample_prob and the tool's value (COL_pred; 0 / 1
    or a score),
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
    read = [r for r in table if any(tool_value(r.get(c)) is not None for c in columns)]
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
            row[c + "_pred"] = r[c] if tool_value(r.get(c)) is not None else ""
        for c in extra:
            row[c] = m.get(c, "")
        rows.append(row)
    return rows, header, note
