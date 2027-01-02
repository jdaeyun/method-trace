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


def exact(k, n):
    """Clopper-Pearson 95% interval of k positives in n: never too narrow,
    also for a share close to 0 or 1, where wilson is."""
    def at_most(k, p):
        """The chance of k or fewer positives in n (0 < p < 1)."""
        logs = [math.lgamma(n + 1) - math.lgamma(j + 1) - math.lgamma(n - j + 1)
                + j * math.log(p) + (n - j) * math.log(1 - p) for j in range(k + 1)]
        return math.fsum(map(math.exp, logs))

    def upper(k):
        low, high = 0.0, 1.0
        while high - low > 1e-9:
            p = (low + high) / 2
            low, high = (p, high) if at_most(k, p) > 0.025 else (low, p)
        return high
    return (1 - upper(n - k) if k else 0.0), (upper(k) if k < n else 1.0)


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


def _between(w, means, total):
    """Covariance matrix of the weighted means of strata that their shares
    of the papers add. w: the shares; means: [tuple of a stratum's means];
    total: papers in all. The papers are a sample of the literature, so
    another one would have other shares: sum W (m_h - m)(m_h - m)' / total,
    0 for one stratum or equal means."""
    size = range(len(means[0]))
    middle = [sum(wi * m[j] for wi, m in zip(w, means)) for j in size]
    return [[sum(wi * (m[j] - middle[j]) * (m[k] - middle[k]) for wi, m in zip(w, means)) / total
             for k in size] for j in size]


def ppi_stratified(strata):
    """PPI++ rate when the judged papers were drawn by strata (e.g. the
    same number per year): strata = [(labelled, unlabelled)], one pair
    per stratum. Each stratum is corrected by its own judged papers and
    the rate is the strata's mean weighted by their share of the papers,
    W_h = (n_h + N_h) / sum; variance sum W_h^2 var_h, and that of the
    shares W_h themselves (_between). A stratum whose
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
    # what the shares add, to the estimate and to the judged papers' own rate
    shares = _between(w, [(e["raw_rate"], e["sample_rate"]) for e in ests], total)
    var = sum(wi * wi * e["var"] for wi, e in zip(w, ests)) + shares[0][0]
    sample = sum(wi * e["sample_rate"] for wi, e in zip(w, ests))
    sample_var = sum(wi * wi * e["sample_var"] for wi, e in zip(w, ests)) + shares[1][1]
    half, s_half = Z * math.sqrt(var), Z * math.sqrt(sample_var)
    ends, alone = ((_clip(x - h), _clip(x + h)) for x, h in ((rate, half), (sample, s_half)))
    return dict(rate=_clip(rate), raw_rate=rate, ci_low=ends[0], ci_high=ends[1],
                var=var, sample_var=sample_var,
                clamped=not 0.0 <= rate <= 1.0, lam=lam,
                n=sum(e["n"] for e in ests), N=sum(e["N"] for e in ests),
                sample_rate=sample, sample_ci_low=alone[0], sample_ci_high=alone[1],
                gain=_gain(alone, ends), strata=len(ests))


UNEVEN = 3.09           # standard normal quantile of 0.999
MIN_EXPECTED = 5        # papers in each cell of the test, as usual for chi-square


def uneven(groups):
    """Whether the judged papers are not spread over the groups as all
    papers are, more than a simple random draw would give (p < 0.001,
    chi-square test; its tail by Wilson and Hilferty): a sign that they were
    drawn by these groups. groups: [(judged papers, papers)]. Groups are put
    together, from the largest on, until MIN_EXPECTED papers are expected
    among the judged and among the others: with fewer the test finds too much."""
    groups = [(k, n) for k, n in groups if n]
    judged, papers = (sum(x) for x in zip(*groups)) if groups else (0, 0)
    if not 0 < judged < papers:
        return False
    share, joined, now = judged / papers, [], (0, 0)
    for k, n in sorted(groups, key=lambda g: -g[1]):
        now = now[0] + k, now[1] + n
        if now[1] * min(share, 1 - share) >= MIN_EXPECTED:
            joined.append(now)
            now = (0, 0)
    if joined:      # what is left goes to the last one
        joined[-1] = joined[-1][0] + now[0], joined[-1][1] + now[1]
    groups, df = joined, len(joined) - 1
    if df < 1:
        return False
    x2 = sum((k - n * share) ** 2 / (n * share * (1 - share)) for k, n in groups)
    return (x2 / df) ** (1 / 3) > 1 - 2 / (9 * df) + UNEVEN * math.sqrt(2 / (9 * df))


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


def _cluster_interval(estimate, sums, small, effective, low, minus=()):
    """(variance, ci_low, ci_high) of an estimate whose error is the sum
    of the clusters' errors, sums = {cluster: error}: G / (G - 1) x sum of
    squares + small, with the t quantile of effective - 1 degrees of
    freedom; the ends kept within low and 1 (low None: no limits). For a difference, minus has
    the errors of the other group: each group's errors are multiplied by
    the root of its own G / (G - 1) before they are subtracted. (None,
    None, None) with fewer than MIN_CLUSTERS effective clusters."""
    if effective < MIN_CLUSTERS:
        return None, None, None
    errors = {}
    for sign, part in ((1, sums), (-1, minus)):
        for c in part:
            errors[c] = errors.get(c, 0.0) + sign * math.sqrt(len(part) / (len(part) - 1)) * part[c]
    var = sum(s * s for s in errors.values()) + small
    half = _t_quantile(effective - 1) * math.sqrt(var)
    if low is None:
        return var, estimate - half, estimate + half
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

    Not in the paper: for lam, e has the rate at lam = 0, not at 1; lam is
    kept within 0 and 1 (_limit); the small-sample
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
    limit = _limit(min(tool), max(tool))
    # e with the rate of the judged papers alone (lam 0), as for ppi_mean. With
    # the rate at a large lam, every e has the same part in it when the tool finds
    # more in the others than in the judged papers, and lam grows by itself
    _, sums = cluster_sums(0.0)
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
    _, low, high = _cluster_interval(d, est["sums"], est["small"] + base["small"],
                                     min(est["effective"], base["effective"]), -1.0, base["sums"])
    return min(1.0, max(-1.0, d)), low, high


def _cluster_ratio(strata, small, limits=True):
    """_among for papers in clusters: the ratio of two PPI++ means with
    Cluster-Robust PPI++ (ppi_cluster) for both. strata: [(labelled,
    unlabelled)], labelled: [((bottom, top), (tool's bottom, tool's top),
    cluster)], with None for a top that is not known (an eligible paper with an
    unclear item), unlabelled: [((tool's bottom, tool's top), cluster)]. small
    and limits: as in _among.

    Each of the two means has the cluster sums e - lam z of ppi_cluster, with
    the same lam: the one that makes the variance of top - ratio x bottom
    smallest, the ratio of the judged papers alone taken for it. Fieller's
    interval has the covariance matrix of the two sums over the clusters,
    times G / (G - 1), and the t quantile for the effective number of
    clusters: the smallest of those of all papers, of the judged ones and of
    those with a known top whose bottom is not 0, which are what the ratio is
    about.

    Judged papers without a top: the others with a bottom stand for them, in
    the mean and in its error. A paper's part of the error of a mean over m
    judged papers, k with a known top and u without one, is for the value x

        (x - centre) / m                                  bottom 0
        (x_k - centre) / m + (k + u) / m (x - x_k) / k    top known
        (x_k - centre) / m                                top not known

    with x_k the mean of the k papers."""
    strata = [(lab, unlab) for lab, unlab in strata if lab or unlab]
    total = sum(len(lab) + len(unlab) for lab, unlab in strata)
    parts = []
    for lab, unlab in strata:
        known = [x for x in lab if x[0][0] and x[0][1] is not None]
        rest = [x for x in lab if not x[0][0]]
        m, share = len(lab), 1 - len(rest) / len(lab)

        def mean(value):
            """(of the judged papers, of those with a known top)"""
            of_known = _mean([value(x) for x in known]) if known else 0.0
            return sum(value(x) for x in rest) / m + share * of_known, of_known
        # bottom and top of the reference, then of the tool
        values = [lambda x, j=j: x[0][j] if x[0][0] else 0.0 for j in (0, 1)] + [lambda x, j=j: x[1][j] for j in (0, 1)]
        means = [mean(v) for v in values]
        every = [x[1] for x in lab] + [x[0] for x in unlab]
        parts.append(dict(lab=lab, unlab=unlab, w=(m + len(unlab)) / total, m=m, k=len(known), share=share, values=values,
                          means=means, centre=[_mean([f[j] for f in every]) for j in (0, 1)],
                          shift=[_mean([f[j] for f, _ in unlab]) - means[2 + j][0] if unlab else 0.0 for j in (0, 1)]))

    def sums_at(lam):
        """([bottom, top], {cluster: [e and z of the bottom, e and z of the top]}) for this lam."""
        rates = [[p["means"][j][0] + lam * p["shift"][j] for j in (0, 1)] for p in parts]
        rate = [sum(p["w"] * r[j] for p, r in zip(parts, rates)) for j in (0, 1)]
        sums = {}
        for p, r in zip(parts, rates):
            between = [(r[j] - rate[j]) / total for j in (0, 1)]
            for x in p["lab"]:
                s = sums.setdefault(x[2], [0.0] * 4)
                for j in (0, 1):
                    for at, v, centre in ((2 * j, j, r[j]), (2 * j + 1, 2 + j, p["centre"][j])):
                        if at % 2 and not p["unlab"]:
                            continue        # nothing to correct with where every paper is judged
                        of_known = p["means"][v][1]
                        if not x[0][0]:
                            part = (p["values"][v](x) - centre) / p["m"]
                        else:
                            part = (of_known - centre) / p["m"]
                            if x[0][1] is not None:
                                part += p["share"] * (p["values"][v](x) - of_known) / p["k"]
                        s[at] += p["w"] * part
                    s[2 * j] += between[j]
            for f, c in p["unlab"]:
                s = sums.setdefault(c, [0.0] * 4)
                for j in (0, 1):
                    s[2 * j] += between[j]
                    s[2 * j + 1] -= p["w"] * (f[j] - p["centre"][j]) / len(p["unlab"])
        return rate, sums
    (bottom, top), sums = sums_at(0.0)      # as in ppi_cluster
    r = top / bottom
    tool = [f for lab, unlab in strata for f in [x[1] for x in lab] + [x[0] for x in unlab]]
    values = [f[1] - r * f[0] for f in tool]
    limit = _limit(min(values), max(values))
    if len({f[0] for f in tool}) > 1:       # as in _among
        limit = min(1.0, limit)
    along = [(s[2] - r * s[0], s[3] - r * s[1]) for s in sums.values()]
    square = sum(z * z for _, z in along)
    lam = _clip(sum(e * z for e, z in along) / square, limit) if square > 0 else 0.0
    rate, sums = sums_at(lam)
    if rate[0] <= 0:
        lam, (rate, sums) = 0.0, sums_at(0.0)
    bottom, top = rate
    sums = {c: (s[0] - lam * s[1], s[2] - lam * s[3]) for c, s in sums.items()}
    papers, judged, used = dict.fromkeys(sums, 0), {}, {}
    for p in parts:
        for x in p["lab"]:
            papers[x[2]] += 1
            judged[x[2]] = judged.get(x[2], 0.0) + p["w"] / p["m"]
            if x[0][0] and x[0][1] is not None:
                used[x[2]] = used.get(x[2], 0.0) + p["w"] * p["share"] / p["k"]
        for _, c in p["unlab"]:
            papers[c] += 1
    judged = _effective(judged.values())
    effective = round(min(_effective(papers.values()), judged, _effective(used.values())), 6)
    per_cluster = 1 / sum(p["w"] ** 2 / p["m"] for p in parts) / judged
    # relative to the papers with a known top, as "add" in _with_unclear
    weight = per_cluster * sum(p["w"] ** 3 * ((p["share"] / p["k"]) if p["k"] else 1 / p["m"]) ** 2 for p in parts)
    small = [[weight * x for x in row] for row in small]
    value = top / bottom
    out = dict(raw_rate=value, rate=_clip(value) if limits else value, clamped=limits and not 0.0 <= value <= 1.0, lam=lam,
               eligible=_clip(bottom), n=sum(p["m"] for p in parts), N=sum(len(p["unlab"]) for p in parts), clusters=len(sums),
               effective=effective, var=None, ci_low=None, ci_high=None,
               # for a difference: the errors of the ratio itself
               small=(small[1][1] - 2 * value * small[0][1] + value * value * small[0][0]) / bottom ** 2,
               sums={c: (t - value * b) / bottom for c, (b, t) in sums.items()})
    if effective < MIN_CLUSTERS:
        return out
    more = len(sums) / (len(sums) - 1)
    cov = [[more * sum(s[j] * s[k] for s in sums.values()) + small[j][k] for k in (0, 1)] for j in (0, 1)]
    low, high = _ratio_interval(top, bottom, cov[1][1], cov[0][0], cov[0][1], 0.0 if limits else None, _t_quantile(effective - 1))
    if limits:
        low, high = min(low, out["rate"]), max(high, out["rate"])
    return dict(out, ci_low=low, ci_high=high, var=(cov[1][1] - 2 * value * cov[0][1] + value * value * cov[0][0]) / bottom ** 2)


def ppi_cluster_among(strata):
    """ppi_among for papers in clusters: the same rate among the eligible
    papers, with Cluster-Robust PPI++ (_cluster_ratio). strata as there, each
    judged paper (eligible, item, tool eligible, tool item, cluster) and each
    other one (tool eligible, tool item, cluster). Returns the dict of
    ppi_cluster plus eligible; None where ppi_among gives None."""
    if ppi_among([([x[:4] for x in lab], [x[:2] for x in unlab]) for lab, unlab in strata]) is None:
        return None
    return _cluster_ratio([([((x[0], None if x[1] is None else x[0] * x[1]), (x[2], x[2] * x[3]), x[4]) for x in lab],
                            [((fa, fa * fb), c) for fa, fb, c in unlab]) for lab, unlab in strata],
                          ((PSEUDO, PSEUDO / 2), (PSEUDO / 2, PSEUDO)))


def ppi_cluster_number(strata):
    """ppi_number for papers in clusters (_cluster_ratio). strata as there,
    each judged paper (reference, tool, cluster) and each other one (tool,
    cluster). Returns dict(mean, ci_low, ci_high, lam, clusters, effective,
    small, sums); None where ppi_number gives None."""
    strata = [(lab, unlab) for lab, unlab in strata if lab or unlab]
    if ppi_number([([x[:2] for x in lab], [x[0] for x in unlab]) for lab, unlab in strata]) is None:
        return None
    low, width, small, varied = _number_scale([([x[:2] for x in lab], [x[0] for x in unlab]) for lab, unlab in strata])

    def scaled(x):
        return (0, 0.0) if x is None else (1, (x - low) / width)
    est = _cluster_ratio([([(scaled(y), scaled(f), c) for y, f, c in lab], [(scaled(f), c) for f, c in unlab])
                          for lab, unlab in strata], small, limits=False)
    ends = {k: low + width * est[k] if varied and est[k] is not None else None for k in ("ci_low", "ci_high")}
    return dict(mean=low + width * est["raw_rate"], **ends, small=est["small"] * width ** 2,
                sums={c: width * s for c, s in est["sums"].items()}, **{k: est[k] for k in ("lam", "clusters", "effective")})


def ppi_cluster_number_difference(est, base):
    """ppi_cluster_difference of two ppi_cluster_number estimates."""
    d = est["mean"] - base["mean"]
    if est["ci_low"] is None or base["ci_low"] is None:
        return d, None, None
    return (d, *_cluster_interval(d, est["sums"], est["small"] + base["small"], min(est["effective"], base["effective"]),
                                  None, base["sums"])[1:])


def _cov_counts(cells, xs, ys, size=3):
    """Sample covariances (n - 1) of the columns of xs and ys (lists of
    tuples with size values) over values given as counts: cells = [count];
    0 for fewer than 2 values. Returns a size x size list."""
    n = sum(cells)
    if n < 2:
        return [[0.0] * size for _ in range(size)]
    mx = [sum(c * x[j] for c, x in zip(cells, xs)) / n for j in range(size)]
    my = [sum(c * y[j] for c, y in zip(cells, ys)) / n for j in range(size)]
    return [[sum(c * (x[j] - mx[j]) * (y[k] - my[k]) for c, x, y in zip(cells, xs, ys))
             / (n - 1) for k in range(size)] for j in range(size)]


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
    lam (one per mean, for all strata), small-sample term and variance of
    the strata's shares as in ppi_stratified."""
    ms = [_pair_moments(lab, unlab) for lab, unlab in strata]
    total = sum(m["n"] + m["N"] for m in ms)
    w = [(m["n"] + m["N"]) / total for m in ms]
    tool = [x for m in ms for x in m["tool"]]
    common = [_tuning([m["yf"][j][j] for m in ms], [m["every"][j][j] for m in ms],
                      [m["n"] for m in ms], [m["N"] for m in ms], w,
                      _limit(min(x[j] for x in tool), max(x[j] for x in tool)))
              for j in range(3)]
    lams = [common if m["N"] else [0.0] * 3 for m in ms]
    means = [[lam[j] * (m["mean_u"][j] - m["mean_f"][j]) + m["mean_y"][j] for j in range(3)]
             for lam, m in zip(lams, ms)]
    est, cov = [sum(wi * m[j] for wi, m in zip(w, means)) for j in range(3)], _between(w, means, total)
    for wi, m, lam in zip(w, ms, lams):
        n, big_n = m["n"], m["N"]
        yy, yf, ff, uu = m["yy"], m["yf"], m["ff"], m["uu"]
        for j in range(3):
            for k in range(3):
                cov[j][k] += wi * wi * (
                    (lam[j] * lam[k] * uu[j][k] / big_n if big_n else 0.0)
                    + (yy[j][k] - lam[k] * yf[j][k] - lam[j] * yf[k][j]
                       + lam[j] * lam[k] * ff[j][k]) / n
                    + wi * _PAIR_PSEUDO[j][k] / (n * n))
    return est, cov


def _ratio_interval(top, bottom, v_top, v_bottom, cov, least=0.0, z=Z):
    """Fieller 95% interval of top / bottom within least and 1: the ratios
    r with (top - r bottom)^2 <= z^2 var(top - r bottom); least to 1 when
    the bottom is not clearly above 0 and nothing is ruled out. With least
    None there are no limits: (None, None) when the bottom is not clearly
    above 0, since the interval then has no end on one side or both."""
    a = bottom * bottom - z * z * v_bottom
    b = -2 * (top * bottom - z * z * cov)
    c = top * top - z * z * v_top
    if least is None:
        if a <= 0:
            return None, None
        half = math.sqrt(max(0.0, b * b - 4 * a * c))
        return (-b - half) / (2 * a), (-b + half) / (2 * a)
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


def ppi_among(strata):
    """PPI++ rate of an item among the eligible papers, when some of the
    papers are not eligible and only a person's judgement says which:
    share of papers that are eligible and have the item / share that are
    eligible. strata: [(labelled, unlabelled)] as in ppi_stratified, one
    pair for a simple random sample; labelled: [(eligible, item, tool
    eligible, tool item)], item None when the person gave no yes / no;
    unlabelled: [(tool eligible, tool item)]. A tool that says nothing
    about eligibility has 1 for every paper.

    The judged papers must be a sample of all these papers, also of those
    that a screening left out. Of a paper judged not eligible the item
    does not count (nobody has to judge it). Both shares have the same
    lam, the one that makes the variance of their ratio smallest (_among):
    with a lam for each, as in ppi_pair, the ratio can be worse than that
    of the judged papers alone. Interval: Fieller's.

    Returns the dict of ppi_stratified (n: judged papers used; strata
    only for more than one) plus eligible (the share of eligible papers) and n_eligible
    (the eligible papers among n), or None when a stratum has fewer than
    MIN_LABELLED judged papers, or all strata together fewer eligible
    ones, or a stratum has eligible papers but no yes / no for the item
    on any."""
    parts = []
    for lab, unlab in strata:
        if not lab and not unlab:
            continue
        eligible = sum(1 for x in lab if x[0])
        known = sum(1 for x in lab if x[0] and x[1] is not None)
        n = len(lab) - eligible + known
        if n < MIN_LABELLED or eligible and not known:
            return None
        # eligible papers without a yes / no: the others stand for them
        # (missing at random), so that they do not lower the share of
        # eligible papers. n stays the number of papers used
        cells = Counter((x[0], x[0] and x[1], x[2], x[2] * x[3]) for x in lab
                        if not x[0] or x[1] is not None)
        cells = {x: c * n / len(lab) * (eligible / known if x[0] else 1) for x, c in cells.items()}
        parts.append((n, known, len(lab) + len(unlab), cells,
                      Counter((fa, fa * fb) for fa, fb in unlab), eligible - known))
    if sum(p[1] for p in parts) < MIN_LABELLED:
        return None
    return _among(parts)


def _with_unclear(m, judged, n, known, unclear, big_n):
    """The matrices m of a stratum (see _among) when unclear of its eligible
    judged papers have no yes / no for the item. judged: [(values, count)],
    the known eligible papers counted for the others too. That gives the
    right means but not their variance: the variance over n + unclear
    papers does not know that the item was seen on known of the eligible
    ones only. As for a sample of a sample (double sampling), it lacks

        W^2 cov(eligible papers) (1 / known - 1 / (known + unclear)),

    W = the share of eligible papers among the judged ones. Returned are
    matrices that give the full variance when divided by n, an "every"
    that does so for lam when multiplied by 1 / n + 1 / big_n, and as
    "add" what the small-sample term is multiplied by: a disagreement on a
    known eligible paper counts for the unclear ones too, 1 / papers
    x eligible / known in place of 1 / n."""
    eligible, papers = known + unclear, n + unclear
    mine = [(x, c) for x, c in judged if x[0]]
    each = known / sum(c for _, c in mine)
    cells, ref, own = [c * each for _, c in mine], [x[:2] for x, _ in mine], [x[2:] for x, _ in mine]
    more = (eligible / papers) ** 2 * (1 / known - 1 / eligible)

    def full(name, xs, ys):
        extra = _cov_counts(cells, xs, ys, 2)
        return [[n * (m[name][j][k] / papers + more * extra[j][k]) for k in (0, 1)] for j in (0, 1)]
    out = dict(m, yy=full("yy", ref, ref), yf=full("yf", ref, own), ff=full("ff", own, own),
               add=(n * eligible / (papers * known)) ** 2)
    if big_n:
        extra = full("every", own, own)
        out["every"] = [[(extra[j][k] / n + m["every"][j][k] / big_n) / (1 / n + 1 / big_n)
                         for k in (0, 1)] for j in (0, 1)]
    return out


def _among(parts, small=((PSEUDO, PSEUDO / 2), (PSEUDO / 2, PSEUDO)), z=Z, alone_interval=None, limits=True):
    """ppi_among from counts: parts = [(judged papers used, eligible ones
    of them, papers of the stratum, {(eligible, both, tool eligible, tool
    both): count}, {(tool eligible, tool both): count}, judged papers left
    out: eligible but unclear for the item)]. For ppi_number:
    small, the small-sample term of the two shares (times 1 / n^2); z, the
    quantile of the interval; alone_interval, that of the judged papers
    alone from its estimate (default: Wilson's for one stratum); limits
    False, the ratio is no rate, so it is not kept within 0 and 1."""
    total = sum(p[2] for p in parts)
    w = [p[2] / total for p in parts]
    ns, big_ns = [p[0] for p in parts], [sum(p[4].values()) for p in parts]
    ms, tool = [], []
    for (n, known, _, judged, others, unclear), big_n in zip(parts, big_ns):
        judged, others = sorted(judged.items()), sorted(others.items())
        lab, unl = [c for _, c in judged], [c for _, c in others]
        ref, own, rest = [x[:2] for x, _ in judged], [x[2:] for x, _ in judged], [x for x, _ in others]
        every = _cov_counts(lab + unl, own + rest, own + rest, 2)

        def mean(cells, xs, m):
            return [sum(c * x[j] for c, x in zip(cells, xs)) / m if m else 0.0 for j in (0, 1)]
        ms.append(dict(yy=_cov_counts(lab, ref, ref, 2), yf=_cov_counts(lab, ref, own, 2),
                       ff=_cov_counts(lab, own, own, 2), every=every,
                       uu=_cov_counts(unl, rest, rest, 2) if big_n >= 2 else every,
                       y=mean(lab, ref, n), f=mean(lab, own, n), u=mean(unl, rest, big_n), add=1))
        if unclear:
            ms[-1] = _with_unclear(ms[-1], judged, n, known, unclear, big_n)
        tool += own + rest

    def shares(lam):
        """(the two shares, their covariance matrix) with one lam."""
        lams = [lam if big_n else 0.0 for big_n in big_ns]
        means = [[x * (m["u"][j] - m["f"][j]) + m["y"][j] for j in (0, 1)] for x, m in zip(lams, ms)]
        est, cov = [sum(wi * m[j] for wi, m in zip(w, means)) for j in (0, 1)], _between(w, means, total)
        for wi, n, big_n, m, x in zip(w, ns, big_ns, ms, lams):
            for j in (0, 1):
                for k in (0, 1):
                    cov[j][k] += wi * wi * (
                        (x * x * m["uu"][j][k] / big_n if big_n else 0.0)
                        + (m["yy"][j][k] - x * (m["yf"][j][k] + m["yf"][k][j]) + x * x * m["ff"][j][k]) / n
                        + wi * m["add"] * small[j][k] / (n * n))
        return est, cov

    def ratio(lam):
        (eligible, both), v = shares(lam)
        if eligible <= 0:
            return None
        r = both / eligible
        low, high = _ratio_interval(both, eligible, v[1][1], v[0][0], v[0][1], 0.0 if limits else None, z)
        value = _clip(r) if limits else r
        if limits:
            low, high = min(low, value), max(high, value)
        return dict(rate=value, raw_rate=r, ci_low=low, ci_high=high,
                    var=(v[1][1] - 2 * r * v[0][1] + r * r * v[0][0]) / (eligible * eligible),
                    clamped=not 0.0 <= r <= 1.0, lam=lam, eligible=_clip(eligible))

    def along(m, r):
        """The (co)variance m of (eligible, both) for both - r eligible."""
        return m[1][1] - r * (m[0][1] + m[1][0]) + r * r * m[0][0]
    alone = ratio(0.0)
    r = alone["rate"]
    values = [x[1] - r * x[0] for x in tool]
    limit = _limit(min(values), max(values))
    # both - r eligible can lie in a narrow band, but the same lam also
    # weights the share of eligible papers, a 0 / 1 value: no more than 1
    # for it (when the tool has the same for all papers, lam does nothing there)
    if len({x[0] for x in tool}) > 1:
        limit = min(1.0, limit)
    lam = _tuning([along(m["yf"], r) for m in ms], [along(m["every"], r) for m in ms], ns, big_ns, w, limit)
    out = ratio(lam) or alone
    known = sum(p[1] for p in parts)
    if alone_interval:
        alone["ci_low"], alone["ci_high"] = alone_interval(alone)
    elif len(parts) == 1:
        alone["ci_low"], alone["ci_high"] = wilson(alone["rate"] * known, known)
    ends = [(x["ci_low"], x["ci_high"]) for x in (alone, out)]
    more = dict(strata=len(parts)) if len(parts) > 1 else {}
    return dict(out, **more, n=sum(ns), N=sum(big_ns), n_eligible=known,
                sample_rate=alone["rate"], sample_var=alone["var"], sample_ci_low=ends[0][0],
                sample_ci_high=ends[0][1], gain=None if None in ends[0] + ends[1] else _gain(*ends))


def _square_difference(xs):
    """The mean squared difference of two different values of xs (1 for 0 /
    1 values): how much a wrong value is off, when it is like that of
    another paper."""
    n, same = len(xs), sum(c * (c - 1) for c in Counter(xs).values())
    pairs = n * (n - 1) - same
    return 2 * _var(xs) * n * (n - 1) / pairs if pairs else 0.0


def _number_scale(strata):
    """(smallest number, largest - smallest, small-sample term of _among,
    whether the numbers differ) for ppi_number."""
    judged = [y for lab, _ in strata for y, _ in lab if y is not None]
    tool = [f for lab, unlab in strata for f in [f for _, f in lab] + list(unlab) if f is not None]
    low = min(judged + tool)
    width = max(judged + tool) - low or 1.0
    # a paper wrongly taken as one with a number adds a number like the mean
    # (that of the judged papers alone, with the strata weighted)
    weights = [((len(lab) + len(unlab)) / len(lab), [y for y, _ in lab if y is not None]) for lab, unlab in strata]
    r = (sum(w * (y - low) for w, ys in weights for y in ys)
         / sum(w * len(ys) for w, ys in weights) / width)
    # the tool's numbers only when the judged ones are all alike: one that it
    # misread by far must not widen the interval
    size = (_square_difference(judged) or _square_difference(judged + tool)) / width ** 2
    return low, width, ((PSEUDO, PSEUDO * r), (PSEUDO * r, PSEUDO * (size + r * r))), bool(size)


def ppi_number(strata):
    """PPI++ mean of a number (such as I2) among the papers that give one.
    strata: [(labelled, unlabelled)] as in ppi_stratified; labelled:
    [(reference, tool)], unlabelled: [tool], each a number, or None for a
    paper that gives none. So the tool may be wrong in the number and in
    whether there is one.

    It is ppi_among with "gives a number" for "eligible" and the number,
    put on a scale from 0 (the smallest value) to 1 (the largest), for the
    item: the mean is the ratio of two means, both with the same lam.
    Different from there: the small-sample term. For 0 / 1 values a
    disagreement is always 1; here it is counted as large as the difference
    of two judged papers' numbers usually is (_square_difference, 1 for 0 / 1
    values). The t quantile with (judged papers with a number - 1) degrees
    of freedom, also for the judged papers alone. And no limits: the mean
    and its interval may lie beyond the numbers seen.

    Returns dict(mean, ci_low, ci_high (both None when the share of papers
    with a number is not clearly above 0, or all numbers, judged and the
    tool's, are equal), var, lam, n, N, n_number
    (judged papers with a number), share (of papers that give a number),
    sample_mean, sample_ci_low, sample_ci_high, gain (these three None when
    all judged numbers are equal), sd (of the judged numbers), strata), or
    None when a stratum has fewer than MIN_LABELLED
    judged papers, or all together fewer with a number."""
    strata = [(lab, unlab) for lab, unlab in strata if lab or unlab]
    judged = [y for lab, _ in strata for y, _ in lab if y is not None]
    if (not strata or any(len(lab) < MIN_LABELLED for lab, _ in strata)
            or len(judged) < MIN_LABELLED):
        return None
    low, width, small, varied = _number_scale(strata)

    def scaled(x):
        return (0, 0.0) if x is None else (1, (x - low) / width)
    parts = [(len(lab), sum(y is not None for y, _ in lab), len(lab) + len(unlab),
              Counter(scaled(y) + scaled(f) for y, f in lab), Counter(map(scaled, unlab)), 0)
             for lab, unlab in strata]
    t = _t_quantile(len(judged) - 1)

    def alone(e):
        # one sample: the usual t interval of a mean
        var = e["var"] if len(parts) > 1 else _var(judged) / width ** 2 / len(judged)
        half = t * math.sqrt(var)
        return e["raw_rate"] - half, e["raw_rate"] + half
    est = _among(parts, small, t, alone, limits=False)
    back = {k: None if est[k] is None else low + width * est[k]
            for k in ("rate", "ci_low", "ci_high", "sample_rate", "sample_ci_low", "sample_ci_high")}
    if not _var(judged):    # all alike: no interval from them alone, not one without a width
        back.update(sample_ci_low=None, sample_ci_high=None)
        est["gain"] = None
    if not varied:          # the tool's numbers too: none at all
        back.update(ci_low=None, ci_high=None)
    return dict(mean=back["rate"], ci_low=back["ci_low"], ci_high=back["ci_high"],
                var=est["var"] * width ** 2, lam=est["lam"], n=est["n"], N=est["N"], n_number=len(judged),
                share=est["eligible"], sample_mean=back["sample_rate"], sample_ci_low=back["sample_ci_low"],
                sample_ci_high=back["sample_ci_high"], gain=est["gain"], sd=math.sqrt(_var(judged)),
                strata=len(parts))


def ppi_number_difference(est, base):
    """(difference, ci_low, ci_high) of two groups' ppi_number estimates
    (est minus base): the variances add, as in ppi_difference; the t
    quantile is that of the group with fewer judged numbers. No interval
    (None, None) when a group has none."""
    d = est["mean"] - base["mean"]
    if est["ci_low"] is None or base["ci_low"] is None:
        return d, None, None
    t = _t_quantile(min(est["n_number"], base["n_number"]) - 1)
    half = t * math.sqrt(est["var"] + base["var"])
    return d, d - half, d + half


def screening(kept, left_out):
    """What a screening (the tool's word on eligibility) did, from the
    papers judged in both of its parts: kept and left_out are (judged
    eligible, judged, all papers of the part), the judged ones a random
    sample of each part. Returns {name: (value, low, high)}:

    - kept_eligible, left_out_eligible: the share of eligible papers in
      each part, with exact's interval;
    - missed: the eligible papers among those left out, as a number;
    - found: of all eligible papers, the share that was kept, x = K / (K +
      M) with K and M the eligible papers of the two parts (None without
      any). Its interval holds the x for which 0 is in the interval of (1
      - x) K - x M, taken from those of the two shares (Zou and Donner
      2008, "MOVER");

    or None with fewer than MIN_LABELLED judged papers in a part."""
    if min(kept[1], left_out[1]) < MIN_LABELLED:
        return None
    (k1, n1, m1), (k0, n0, m0) = kept, left_out
    (p1, l1, u1), (p0, l0, u0) = (k1 / n1, *exact(k1, n1)), (k0 / n0, *exact(k0, n0))
    # the judged papers are known; only the others are estimated
    out = dict(kept_eligible=(p1, l1, u1), left_out_eligible=(p0, l0, u0),
               missed=tuple(k0 + (m0 - n0) * p for p in (p0, l0, u0)))

    def end(up):
        """Where that end of the interval of (1 - x) K - x M is 0."""
        low, high = 0.0, 1.0
        while high - low > 1e-9:
            x = (low + high) / 2
            a, b = (1 - x) * m1, x * m0
            off = math.hypot(a * (u1 - p1), b * (p0 - l0)) if up else -math.hypot(a * (p1 - l1), b * (u0 - p0))
            low, high = (x, high) if a * p1 - b * p0 + off > 0 else (low, x)
        return (low + high) / 2
    both = m1 * p1 + m0 * p0
    out["found"] = (m1 * p1 / both, end(False) if k1 else 0.0, end(True) if k0 else 1.0) if both else None
    return out


def split_among(pids, rows_by_id, eligible, column, reference, tool_eligible):
    """(labelled, unlabelled) of ppi_among over the papers pids:
    tool_eligible = {paper id: the tool's 1 / 0}. A paper without a yes /
    no on eligibility counts as not judged."""
    labelled, unlabelled = [], []
    for p in pids:
        tool = tool_value(rows_by_id[p].get(column))
        if tool is None:
            continue
        ref = reference.get(p, {})
        if ref.get(eligible) in ("0", "1"):
            item = ref.get(column)
            labelled.append((int(ref[eligible]), int(item) if item in ("0", "1") else None,
                             tool_eligible[p], tool))
        else:
            unlabelled.append((tool_eligible[p], tool))
    return labelled, unlabelled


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


def split_clusters(pids, rows_by_id, column, reference, clusters, among=None):
    """split_values for ppi_cluster, or split_among for ppi_cluster_among
    (among: its eligible column and the tool's answers), with each paper's
    cluster (clusters: {paper id: cluster})."""
    labelled, unlabelled = [], []
    for p in pids:
        if among:
            lab, unlab = split_among([p], rows_by_id, among["column"], column, reference, among["tool"])
        else:
            lab, unlab = split_values([p], rows_by_id, column, reference)
            unlab = [(v,) for v in unlab]
        labelled += [(*v, clusters[p]) for v in lab]
        unlabelled += [(*v, clusters[p]) for v in unlab]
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
